"""Agreement tracker (docs/agreement_rules.md; CLAUDE.md seventh exception). Record only, unvalidated.

  python scripts/agreement_live.py build            rebuild the ledger from the committed tracker records, grade it,
                                                    write data/live/agreement/ (ledger, current, summary, unmatched)
  python scripts/agreement_live.py build --no-grade the same without nflverse (no results; CLV still computed)

Nothing here fetches a price, a forecast or a Pinnacle quote and nothing runs by itself: it joins files the other trackers
already committed. The ledger is derived, so rerunning it on the same files gives the same rows; each build is committed.
"""
from __future__ import annotations

import datetime as dt
import gzip
import json
import re
import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from nflbet.props import agreement as AG  # noqa: E402
from nflbet.props import agreement_added as AD  # noqa: E402
from nflbet.sources import parlay as P  # noqa: E402
from nflbet.sources.ids import TEAMS, game_key, norm_name  # noqa: E402

LIVE = ROOT / "data" / "live"
OUT = LIVE / "agreement"


def read(p: Path, **kw) -> pl.DataFrame:
    return pl.read_csv(p, infer_schema_length=0, **kw) if p.exists() and p.stat().st_size else pl.DataFrame()


def engine_frames() -> tuple[pl.DataFrame, pl.DataFrame]:
    sch = {"player_id": pl.Utf8, "market_id": pl.Utf8}
    f = [pl.read_csv(p, schema_overrides=sch) for p in sorted((LIVE / "engine_paper").glob("2026_w*/fills.csv"))]
    v = [pl.read_csv(p, schema_overrides=sch) for p in sorted((LIVE / "engine_paper").glob("2026_w*/preview.csv"))]
    fz = pl.concat([x for x in f if x.height], how="diagonal_relaxed") if any(x.height for x in f) else pl.DataFrame()
    vz = pl.concat([x for x in v if x.height], how="diagonal_relaxed") if any(x.height for x in v) else pl.DataFrame()
    return fz, vz


def roster_pool(players: pl.DataFrame) -> dict:
    """week -> pool rows {'player_id', 'name', 'team'}: the newest committed roster file's team for each player at or before
    that week, with the nflverse display name."""
    files = sorted((LIVE / "engine_forecasts").glob("2026_w*/inputs/rosters.parquet"))
    if not files:
        return {}
    ros = pl.read_parquet(files[-1]).filter(pl.col("season") == 2026)
    names = players.select(pl.col("gsis_id").alias("player_id"), pl.col("display_name").alias("name")).drop_nulls().unique("player_id")
    pools = {}
    for w in sorted(set(ros["week"].to_list())):
        r = (ros.filter(pl.col("week") <= w).sort("week").group_by("gsis_id").agg(pl.col("team").last())
             .rename({"gsis_id": "player_id"}).join(names, on="player_id"))
        pools[int(w)] = r.to_dicts()
    return pools


def pinnacle_table(out_rec: pl.DataFrame) -> pl.DataFrame:
    """Every Pinnacle quote the repo saved for props (the close job's snapshots and polls) plus the outliers tracker's
    own last Pinnacle quote on each of its prop rows, in one shape. find_close applies the 30-minute and line rules."""
    cols = ["snap_utc", "game", "kickoff", "nkey", "player", "market", "line", "over_dec", "under_dec"]
    parts = []
    for name in ("pinnacle_2026.csv", "pinnacle_runs_2026.csv"):
        d = read(LIVE / "close" / name)
        if d.height:
            parts.append(d.select(cols).with_columns(pl.col("line", "over_dec", "under_dec").cast(pl.Float64)))
    rows = []
    for r in out_rec.iter_rows(named=True) if out_rec.height else []:
        p = AG.parse_outlier_side(r["kind"], r["game"], r["side"])
        if p is None or not r.get("last_pin_utc") or not r.get("last_pin_price") or not r.get("last_pin_other"):
            continue
        a, h = TEAMS.get(p["away"]), TEAMS.get(p["home"])
        if not a or not h:
            continue
        this, other = float(r["last_pin_price"]), float(r["last_pin_other"])
        over, under = (this, other) if p["side"] == "Over" else (other, this)
        rows.append({"snap_utc": r["last_pin_utc"], "game": game_key(a, h), "kickoff": r["starts"], "nkey": norm_name(p["name"]),
                     "player": p["name"], "market": p["market"], "line": p["line"], "over_dec": over, "under_dec": under})
    if rows:
        parts.append(pl.DataFrame(rows).select(cols))
    return pl.concat(parts, how="vertical_relaxed") if parts else pl.DataFrame(schema={c: pl.Utf8 for c in cols})


def tabpfn_part() -> pl.DataFrame:
    folders = sorted((LIVE / "tabpfn_forecasts").glob("2026_w*"))
    stamps = sorted(re.match(r"(\d{8}T\d{4}Z)", p.name).group(1) for p in (LIVE / "parlay").glob("*.json.gz"))
    parts = []
    for fo in folders:
        if not (fo / "forecasts.parquet").exists() or not (fo / "manifest.json").exists():
            continue
        fc = pl.read_parquet(fo / "forecasts.parquet")
        man = json.loads((fo / "manifest.json").read_text())["games"]
        ko = {g: AG.et_to_utc(v["kickoff_et"]) for g, v in man.items()}
        need = sorted({max((s for s in stamps if AG.utc(AG._stamp_iso(s)) < AG.utc(k)), default=None, key=lambda s: s) for k in ko.values()} - {None})
        snaps = []
        for s in need:
            f = next(LIVE.glob(f"parlay/{s}_w*.json.gz"))
            snaps.append((s, P.parse(json.load(gzip.open(f, "rt")))))
        parts.append(AG.tabpfn_sides(fc, ko, snaps))
    return pl.concat(parts, how="vertical_relaxed") if parts else AG.empty()


def added_sides(now: dt.datetime, pool_of) -> tuple[pl.DataFrame, list[dict]]:
    """Rule S1, D1 and D2 (amendment 2026-12-24), from their own records and code. D1 uses its test's projection for a game with stats, and the S1 run's projection of a coming week before that."""
    import dkfd_rules as DK
    import nflreadpy as nr

    from nflbet.props import live as LV
    sched = nr.load_schedules([2026]).filter(pl.col("game_type") == "REG", pl.col("week") >= AG.FIRST_WEEK)
    ko = {(r["week"], game_key(AG.fix(r["home_team"]), AG.fix(r["away_team"]))): AG.et_to_utc(f'{r["gameday"]} {r["gametime"]}') for r in sched.iter_rows(named=True)}
    parts, miss = [AD.s1_sides(read(LIVE / "s1_record_2026.csv"))], []
    p = DK.pairs(range(AG.FIRST_WEEK, 19))
    if p.height:
        done = DK.projections()
        have = set(done.select("week", "team").unique().iter_rows())
        ahead = []
        for w in sorted({w for w, g in p.select("week", "game").unique().iter_rows() if not any((w, t) in have for t in g.split("|"))}):
            up = LV.upcoming_rows(2026, w)
            names = up.select("player_id", pl.col("player_display_name").map_elements(norm_name, return_dtype=pl.Utf8).alias("nkey"))
            x = LV._projections_with_upcoming(2026, up).filter(pl.col("week") == w).join(names, on="player_id").select(pl.col("week").cast(pl.Int32), "nkey", "market", "team", "proj")
            ahead.append(x.filter(~pl.struct("week", "team").map_elements(lambda r: (r["week"], r["team"]) in have, return_dtype=pl.Boolean)))
        proj = pl.concat([done, *ahead], how="vertical_relaxed").with_columns(pl.col("week").cast(p.schema["week"]))
        for src, bets in (("D1", DK.rule_d1(p, proj)), ("D2", DK.rule_d2(p))):
            x, m = AD.dkfd_sides(src, bets, ko, pool_of)
            parts.append(x)
            miss += m
    return pl.concat(parts), miss


def build(grade: bool = True, now: dt.datetime | None = None) -> dict:
    now = now or dt.datetime.now(dt.timezone.utc)
    mix = AG.load_mix(read(LIVE / "mix_record_2026.csv"))
    fills, prev = engine_frames()
    eng = AG.load_engines(fills, prev) if fills.height or prev.height else AG.empty()
    out_rec = read(LIVE / "outliers" / "records_2026.csv")
    pw = None
    pools = {}
    if grade:
        import nflreadpy as nr
        from nflbet.engine import outcomes as OC
        from nflbet.engine.data import player_week as PW
        players = nr.load_players()
        pools = roster_pool(players)
        pw, _ = PW.graded(nr.load_player_stats([2026]), nr.load_snap_counts([2026]), players)
        try:                                 # longest-play markets are graded from play-by-play; without it they stay pending
            pw = OC.with_longest(pw, nr.load_pbp([2026]))
        except Exception as e:               # noqa: BLE001 - a failed fetch must not stop the other markets being graded
            print(f"play-by-play unavailable, longest-play sides stay pending: {type(e).__name__}")
    elif (LIVE / "engine_forecasts").exists():
        pools = {}
    # outliers need a roster pool per week; the nearest earlier (or the latest) pool is used for a week with none
    def pool_of(w: int) -> list[dict]:
        ks = sorted(pools)
        return pools[max([k for k in ks if k <= w], default=ks[-1])] if ks else []
    o_rows, miss = [], []
    if out_rec.height:
        for w in sorted({int(x) for x in out_rec["week"].to_list() if x}):
            r, m = AG.load_outliers(out_rec.filter(pl.col("week") == str(w)), pool_of(w))
            o_rows.append(r)
            miss += m
    out = pl.concat(o_rows, how="vertical_relaxed") if o_rows else AG.empty()
    tab = tabpfn_part()
    led = AG.build_ledger([mix, eng, out, tab])
    pin = pinnacle_table(out_rec)
    led = AG.enrich(led, pin, pw, now)
    summary = AG.summarize(led, len(miss))
    summary["built_utc"] = AG.iso(now)
    summary["graded"] = grade
    OUT.mkdir(parents=True, exist_ok=True)
    led.write_csv(OUT / "ledger_2026.csv")
    pl.DataFrame(miss, schema={"side_id": pl.Utf8, "why": pl.Utf8}).write_csv(OUT / "unmatched_2026.csv")
    cur = led.filter(pl.col("n_src") >= 2, pl.col("kickoff") > AG.iso(now)) if led.height else led
    cur.write_csv(OUT / "current.csv")
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    if grade:                                # the added flags need nflverse; if they fail, the ledger above is already written and theirs stays as it was
        try:
            sides, left_out = added_sides(now, pool_of)
            AD.graded(sides, pin, pw, now).write_csv(OUT / "extra_2026.csv")
            pl.DataFrame(left_out, schema={"side_id": pl.Utf8, "why": pl.Utf8}).write_csv(OUT / "extra_unmatched_2026.csv")
        except Exception as e:               # noqa: BLE001
            print(f"::warning::rule S1, D1 and D2 were not added to Agreement this time: {type(e).__name__}: {e}")
    return summary


if __name__ == "__main__":
    if sys.argv[1:2] != ["build"]:
        print(__doc__)
        sys.exit(2)
    s = build(grade="--no-grade" not in sys.argv)
    print(json.dumps({k: v for k, v in s.items() if k != "phases"}, indent=1))
    for p, x in s["phases"].items():
        print(p, x["rows"], "rows,", x["with_close"], "with a close, weeks", x["weeks"])
