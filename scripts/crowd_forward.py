"""The paper record of how many models agree with a prop side (docs/crowd_forward_rules.md). Record only: no orders, no stakes.

    python scripts/crowd_forward.py save 2026 16 [by_model.parquet]   every quick model's chance at every line of the week, before kickoff (after edge_week.py save)
    python scripts/crowd_forward.py record 2026                       rebuilds data/live/crowd_forward/bets_2026.csv from the saved prices and chances, closes and grades
                                                                      finished games, writes docs/crowd_forward.md
    python scripts/crowd_forward.py judge                             the one judgement, after week 18 of 2027; refuses before

Prices, grading, closes and the check that no earlier row changes are edge_forward.py's."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).parent))
import edge_forward as EF  # noqa: E402
from nflbet.audit import core as C  # noqa: E402
from nflbet.audit import crowd as K  # noqa: E402
from nflbet.audit import forward as FW  # noqa: E402
from nflbet.config import ROOT  # noqa: E402

HOME, DOC = ROOT / "data/live/crowd_forward", ROOT / "docs/crowd_forward.md"
CLOSED = HOME / "graded_games.json"


def schedule(season: int) -> pl.DataFrame:
    import nflreadpy as nr
    return nr.load_schedules([season]).filter(pl.col("game_type") == "REG")


def kickoffs(season: int) -> dict:
    from nflbet.fairprice import core as F
    return F.Schedule(schedule(season), (1, 18)).kick


def save(season: int, week: int, file: str | None = None) -> int:
    """Refuses unless averaging the chances gives back the average edge_week.py saved for F1 and F2 exactly. A game that has started is left out."""
    import edge_week as EW
    src = sorted((EF.HOME / f"{season}_w{week:02d}").glob("manifest_*.json"))[-1]
    man = json.loads(src.read_text())
    old = pl.read_parquet(src.with_name(src.name.replace("manifest_", "chances_").replace(".json", ".parquet")))
    d = (pl.read_parquet(file) if file else EW.gathered(season, week)).join(old.select(K.KEY), on=K.KEY, how="semi")
    have = old.filter(pl.col("p_average").is_not_null())
    back = have.join(EW.average(d).with_columns(pl.col("p_average").cast(pl.Float32).alias("again")).select(*K.KEY, "again"), on=K.KEY, how="left", maintain_order="left")
    assert back["again"].equals(have["p_average"], null_equal=False), "these are not the chances behind the committed average"
    t = old.filter(pl.col("p_tprops1").is_not_null()).join(d.filter(pl.col("model") == "T-props-1").select(*K.KEY, pl.col("p").cast(pl.Float32).alias("again")), on=K.KEY, how="left", maintain_order="left")
    assert t["again"].equals(t["p_tprops1"], null_equal=False), "not the T-props-1 chances of the committed file"
    named = {(m, x) for m, xs in man["models"].items() for x in xs}
    assert set(d.select("market", "model").unique().rows()) == named, "not the models the week's manifest names"
    now, kick = dt.datetime.now(dt.timezone.utc), kickoffs(season)
    games = sorted(g for g in d["game_id"].unique() if kick[g] > now + dt.timedelta(minutes=10))
    assert games, "every game has started"
    w = K.pack(d.filter(pl.col("game_id").is_in(games)))
    home, stamp = HOME / f"{season}_w{week:02d}", now.strftime("%Y%m%dT%H%MZ")
    home.mkdir(parents=True, exist_ok=True)
    f = home / f"chances_{stamp}.parquet"
    assert not f.exists()
    w.write_parquet(f, compression="zstd", compression_level=19)
    (home / f"manifest_{stamp}.json").write_text(json.dumps({
        "season": season, "week": week, "saved_utc": now.isoformat(timespec="seconds"), "forecast_utc": man["saved_utc"], "from": str(src.relative_to(ROOT)), "from_sha256": man["sha256"], "games": games, "rows": w.height,
        "models": sorted({x for _, x in named}), "models_by_stat": {m: len(x) for m, x in sorted(man["models"].items())}, "sha256": hashlib.sha256(f.read_bytes()).hexdigest()}, indent=1) + "\n")
    print(f"{len(games)} games, {w.height} lines, {len({x for _, x in named})} models, {f.stat().st_size / 1e6:.2f} MB")
    return 0


def forecasts(season: int) -> list:
    out = []
    for m in sorted(HOME.glob(f"{season}_w*/manifest_*.json")):
        man, p = json.loads(m.read_text()), m.with_name(m.name.replace("manifest_", "chances_").replace(".json", ".parquet"))
        assert hashlib.sha256(p.read_bytes()).hexdigest() == man["sha256"], f"{p.name} is not the file its manifest describes"
        out.append((dt.datetime.fromisoformat(man["saved_utc"]), pl.read_parquet(p)))
    return out


def missing(now: dt.datetime) -> list[str]:
    """Counted weeks that are over and have no saved chances."""
    out = []
    for season, first in EF.FIRST.items():
        if season <= now.year:
            for w, last in schedule(season).filter(pl.col("week") >= first).group_by("week").agg(pl.col("gameday").max()).sort("week").iter_rows():
                if last < now.date().isoformat() and not list(HOME.glob(f"{season}_w{w:02d}/manifest_*.json")):
                    out.append(f"week {w} of {season}")
    return out


def record(season: int) -> int:
    import nflreadpy as nr
    if season != 2026:
        raise SystemExit("only 2026: the price reader reads that season; 2027 needs the amendment named in docs/crowd_forward_rules.md")
    sched, players, saved = schedule(season), nr.load_players(), forecasts(season)
    q = EF.prices(season, sched, players, saved) if saved else pl.DataFrame()
    assert not saved or q.height, "chances are saved but no price was read"
    kick, now = kickoffs(season), dt.datetime.now(dt.timezone.utc)
    if saved:
        q = q.filter(pl.col("t") < pl.col("game_id").replace_strict(kick))          # nothing after kickoff can be a bet or a close
    b = K.bets(K.with_counts(FW.offers(FW.moments(q)), saved)) if saved else None
    if b is None or not b.height:
        print(f"nothing to record yet: {len(saved)} saved weeks, {q.height} prices")
        return 0
    b = FW.closing(b, q, kick, FW.Moves(np.load(EF.SHAPES)))
    b = b.with_columns([pl.when(pl.col("game_id").replace_strict(kick) <= now).then(pl.col(c)).alias(c) for c in ("clv", "clv_all", "clv_pinnacle", "close_utc", *[f"close_{m}" for m in C.METHODS])])
    b = EF.grade(b, season, sched, players).join(players.select(pl.col("gsis_id").alias("player_id"), pl.col("display_name").alias("player")).unique("player_id"), on="player_id", how="left")
    b = b.with_columns(pl.col("moment", "forecast_utc", "close_utc").dt.strftime("%Y-%m-%dT%H:%M:%SZ"), pl.selectors.float().round(6)).sort("season", "week", "game_id", "player_id", "market", "rule")
    f = HOME / f"bets_{season}.csv"
    if f.exists():
        EF.unchanged(b, pl.read_csv(f, schema_overrides=dict(b.schema)), set(json.loads(CLOSED.read_text())))
    b.write_csv(f)
    CLOSED.write_text(json.dumps(sorted({*EF.finished(sched, season), *(json.loads(CLOSED.read_text()) if CLOSED.exists() else [])}), indent=0) + "\n")
    report()
    print(b.group_by("rule", "band").agg(pl.len(), pl.col("result").is_not_null().sum().alias("graded"), pl.col("clv").is_not_null().sum().alias("with a close")).sort("rule", "band"))
    return 0


def ledger() -> pl.DataFrame:
    b = pl.concat([pl.read_csv(f, infer_schema_length=None) for f in sorted(HOME.glob("bets_*.csv"))], how="diagonal_relaxed")
    return b.with_columns(pl.col([c for c in b.columns if c in ("y", "profit") or c.startswith("clv")]).cast(pl.Float64))


def report(final: dict | None = None) -> None:
    b = ledger()
    pct = lambda x: "none yet" if not x else f"{100 * x['mean']:+.1f}%" + (f" ({100 * x['lo']:+.1f}% to {100 * x['hi']:+.1f}%)" if x["weeks"] > 1 else "")  # noqa: E731
    L = ["# How many models agree, and what happened", "", "Rules: [crowd_forward_rules.md](crowd_forward_rules.md). Paper only, $5 a side, no orders. **Unvalidated.** " +
         ("Judged once, below." if final else "Interim numbers are descriptive; the one judgement comes after week 18 of 2027."), ""]
    for rule, head in (("good", "A price better than the other venues' fair price"), ("any", "Every priced prop, on the side most models like (never judged)")):
        L += [f"## {head}", "", "| Models that agree | Sides | Won-lost | Void | Open | Net | Return (95% range) | Closing-line value (95% range) | With a close |", "|---|---|---|---|---|---|---|---|---|"]
        for k, name in K.BANDS.items():
            t = FW.tally(b.filter(pl.col("rule") == rule, pl.col("band") == k))
            L.append(f"| {name} | {t['bets']} | {t['wins']}-{t['losses']} | {t['voids']} | {t['open']} | {'-' if t['net_usd'] < 0 else '+'}${abs(t['net_usd']):,.2f} | {pct(t.get('roi'))} | {pct(t.get('clv'))} | {t['with_close']} |")
        L.append("")
    L += [f"Weeks without saved chances, so without a record: {', '.join(missing(dt.datetime.now(dt.timezone.utc))) or 'none'}.", ""]
    if final:
        L += [f"- {r}: {x['verdict']} (Holm {x['holm']:.3f})" for r, x in final.items()]
    DOC.write_text("\n".join(L) + "\n")


def proven(b: pl.DataFrame) -> pl.DataFrame:
    """Only rows whose chances were committed before their game's kickoff."""
    assert subprocess.run(["git", "rev-parse", "--is-shallow-repository"], capture_output=True, text=True, cwd=ROOT).stdout.strip() == "false", "needs the full history"
    at = {}
    for m in HOME.glob("*_w*/manifest_*.json"):
        t = dt.datetime.fromisoformat(json.loads(m.read_text())["saved_utc"]).strftime("%Y-%m-%dT%H:%M:%SZ")
        at[t] = EF.committed(m.with_name(m.name.replace("manifest_", "chances_").replace(".json", ".parquet")))
    kick = {g: k for s in EF.FIRST for g, k in kickoffs(s).items()}
    ok = [bool(at.get(f)) and at[f] < kick[g] for f, g in b.select("forecast_utc", "game_id").iter_rows()]
    print(f"{len(ok) - sum(ok)} rows left out: their chances were not committed before kickoff")
    return b.filter(pl.Series(ok, dtype=pl.Boolean))


def judge() -> int:
    f = HOME / "judgement.json"
    if f.exists():
        print("REFUSED: already judged once")
        return 1
    now = dt.datetime.now(dt.timezone.utc)
    s = schedule(EF.LAST[0]).filter(pl.col("week") <= EF.LAST[1])
    if s.height == 0 or s.filter(pl.col("home_score").is_null(), pl.col("gameday") >= (now - dt.timedelta(days=21)).date().isoformat()).height:
        print("REFUSED: the 2027 regular season is not over")
        return 1
    for season in EF.FIRST:
        record(season)
    b = ledger()
    assert set(b["season"].unique()) == set(EF.FIRST), "a season has no record"
    assert b["result"].null_count() == 0, "ungraded rows"
    v = K.judged(proven(b))
    f.write_text(json.dumps({"judged_utc": now.isoformat(timespec="seconds"), "weeks_without_chances": missing(now), "verdict": v}, indent=1) + "\n")
    report(v)
    print(json.dumps(v, indent=1))
    return 0


def main() -> int:
    a = sys.argv[1:]
    if a[:1] == ["save"] and len(a) in (3, 4):
        return save(int(a[1]), int(a[2]), *a[3:])
    if a[:1] == ["record"] and len(a) == 2:
        return record(int(a[1]))
    if a == ["judge"]:
        return judge()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
