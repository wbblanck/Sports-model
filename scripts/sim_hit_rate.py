"""How often each simulator is right about a player prop (docs/sim_hit_rate_preregistration.md).

    PYTHONPATH=src:scripts python scripts/sim_hit_rate.py selftest
    PYTHONPATH=src:scripts python scripts/sim_hit_rate.py build <cache> <ftn> <win_totals.csv> <out> 2024 2025
    PYTHONPATH=src:scripts python scripts/sim_hit_rate.py explore <out>      # writes groups.json
    PYTHONPATH=src:scripts python scripts/sim_hit_rate.py build <cache> <ftn> <win_totals.csv> <out> 2026
    PYTHONPATH=src:scripts python scripts/sim_hit_rate.py check <out>

<cache> = scripts/gamesim_cache.py files plus pbp_2026 and schedules cut at 2026 week 13."""
from __future__ import annotations

import datetime as dt
import gzip
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import polars as pl
from scipy.stats import binom

from nflbet import config
from nflbet.gamesim import next_version as NV, players as PL, props as GP
from nflbet.gamesim.teams import FRANCHISE
from nflbet.props import core as PC, live as Lv
from nflbet.props.sim import Simulator, inputs, simulate_row, POS, ROLL
from nflbet.quant.odds import american_to_decimal
from nflbet.sources import parlay as Pa
from nflbet.sources.ids import TEAM_FIX, norm_name

SIMS = 10000
LAST_2026 = 13                                   # weeks 14-18 of 2026 are held out for the January simulator check
NAMES = {"standalone": "Standalone prop simulator", "old_split": "Older game simulator, team split",
         "old_named": "Older game simulator, named players", "next_split": "Next version, team split",
         "next_named": "Next version, named players"}
MARKETS = ["rec", "rec_yds", "rush_att", "rush_yds", "rush_rec_yds", "pass_att", "pass_cmp", "pass_yds", "pass_rush_yds",
           "pass_td", "pass_int", "anytime_td"]
LEVELS = (0.5, 0.6, 0.7)
KEY = ["player_id", "week", "market"]
# Found in review 2026-12-30: props/core.join's last-name + first-initial fallback graded these on a different player
# (book name, nflverse name it was given). Their rows are left out of the scoring. The shared join is not changed here.
WRONG_MATCH = {("Brian Robinson", "Bijan Robinson"), ("Brian Thomas", "Bryan Thomas Jr."), ("Carlos Washington", "Casey Washington"),
               ("Connor Heyward", "Cameron Heyward"), ("Devontez Walker", "Deone Walker"), ("Jason Brownlee", "Jarvis Brownlee Jr."),
               ("Javon Baker", "Jerome Baker"), ("Jaycee Horn", "Jimmy Horn Jr."), ("Jimmy Horn", "Jaycee Horn"),
               ("Jeff Wilson", "Jared Wilson"), ("Justin Watson", "Jaylen Watson"), ("Trishton Jackson", "Theo Jackson"),
               ("Tyler Scott", "Trent Scott")}


# ------------------------------------------------------------------------------------------- lines

def stamp(path: Path) -> dt.datetime:
    m = re.match(r"(\d{8}T\d{4})(\d{2})?Z", path.name)
    return dt.datetime.strptime(m.group(1), "%Y%m%dT%H%M").replace(tzinfo=dt.timezone.utc)


def parse_ts(s: str) -> dt.datetime:
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def lines_2026(sched: pl.DataFrame, tmp: Path) -> pl.DataFrame:
    """The last DraftKings quote saved before kickoff: Action Network files for week 4, ParlayAPI snapshots for weeks 5-13."""
    keep: dict = {}
    for f in sorted((Lv.LIVE / "lines").glob("*_w4.csv.gz"), key=stamp):
        for r in pl.read_csv(gzip.open(f).read(), infer_schema_length=0).filter(pl.col("book") == "DK NJ").iter_rows(named=True):
            if stamp(f) < parse_ts(r["start_time"]):
                keep[(r["an_game_id"], r["an_player_id"], r["market"])] = r
    files = [pl.DataFrame(list(keep.values()), infer_schema_length=None)]
    from zoneinfo import ZoneInfo
    for week in range(5, LAST_2026 + 1):
        kick = {}
        for r in sched.filter(pl.col("season") == 2026, pl.col("week") == week, pl.col("game_type") == "REG").iter_rows(named=True):
            t = dt.datetime.fromisoformat(f"{r['gameday']}T{r['gametime']}").replace(tzinfo=ZoneInfo("America/New_York"))
            kick[Pa.game_key(r["home_team"], r["away_team"])] = t
        last: dict = {}
        for f in sorted((Lv.LIVE / "parlay").glob(f"*_w{week}.json.gz"), key=stamp):
            d = Pa.parse(json.loads(gzip.decompress(f.read_bytes()))).filter(pl.col("book") == "dk")
            for r in d.iter_rows(named=True):
                if r["game"] in kick and stamp(f) < kick[r["game"]]:
                    last[(r["game"], r["nkey"], r["market"])] = r
        if last:
            out = tmp / f"pa_w{week}.csv"
            Pa.to_an_csv(pl.DataFrame(list(last.values()), schema=Pa.SCHEMA), 2026, week, out)
            files.append(pl.read_csv(out, infer_schema_length=0))
    return pl.concat([x.select(files[0].columns) for x in files], how="vertical_relaxed")


def graded_lines(season: int, sched: pl.DataFrame, tmp: Path) -> pl.DataFrame:
    """DraftKings props of a season with the player's id and real stat. Over/under: both prices, the repo's screen.
    Anytime TD: the yes price."""
    import nflreadpy as nfl

    path = None
    if season == 2026:
        path = tmp / "lines_2026.csv"
        lines_2026(sched, tmp).write_csv(path)
    lines = PC.load_lines(season, path=path).filter(pl.col("book") == "DK NJ")
    stats, snaps = PC.load_stats(season), PC.load_snaps(season)
    if season == 2026:
        lines, stats, snaps = (x.filter(pl.col("week") <= LAST_2026) for x in (lines, stats, snaps))
    d = PC.join(lines, stats, snaps)
    # a player who played but has no stat row is graded 0; find his id from this season's and last season's names
    known = pl.concat([PC.load_stats(season - 1), stats], how="diagonal_relaxed").select("player_id", "player_display_name", "team").unique()
    by_team, by_name = {}, {}
    for pid, name, team in known.iter_rows():
        by_team.setdefault((team, norm_name(name)), set()).add(pid)
        by_name.setdefault(norm_name(name), set()).add(pid)
    ids = []
    for r in d.iter_rows(named=True):
        pid = r["player_id"]
        if pid is None and r["match"] == "snaps_zero":
            teams = [r["team"]] if r["team"] else [TEAM_FIX.get(r["home"], r["home"]), TEAM_FIX.get(r["away"], r["away"])]
            hit = set().union(*(by_team.get((t, norm_name(r["player"])), set()) for t in teams)) or by_name.get(norm_name(r["player"]), set())
            pid = next(iter(hit)) if len(hit) == 1 else None
        ids.append(pid)
    d = d.with_columns(pl.Series("player_id", ids, dtype=pl.Utf8)).filter(pl.col("player_id").is_not_null(), pl.col("actual").is_not_null())
    ou = PC.graded(d).filter(pl.col("p_over").is_between(0.35, 0.65), pl.col("hold") < 0.10, pl.col("result") != "push")
    ou = ou.with_columns((pl.col("result") == "over").alias("over_hit"))
    td = d.filter(pl.col("market") == "anytime_td", pl.col("yes_odds").is_not_null()).with_columns(
        pl.lit(0.5).alias("line"), pl.col("yes_odds").alias("over_odds"), pl.lit(None, pl.Float64).alias("under_odds"),
        pl.lit(None, pl.Float64).alias("p_over"), (pl.col("actual") >= 1).alias("over_hit"))
    cols = ["season", "week", "player_id", "player", "market", "line", "over_odds", "under_odds", "p_over", "over_hit"]
    x = pl.concat([ou.select(cols), td.select(cols)], how="vertical_relaxed").filter(pl.col("market").is_in(MARKETS))
    # team that week, for players with no stat row (needed to simulate them)
    return x.unique(KEY, keep="first", maintain_order=True)


# ------------------------------------------------------------------------------------------- simulators

def build_sim(season: int, lines: pl.DataFrame, sched: pl.DataFrame) -> Simulator:
    """The player layer's history, with a row added for every prop player who has no stat row that week."""
    import nflreadpy as nfl

    sim = Simulator(fit_season=2024, seasons=sorted({2023, 2024, season - 1, season}))
    have = set(zip(sim.pg.filter(pl.col("season") == season)["player_id"].to_list(), sim.pg.filter(pl.col("season") == season)["week"].to_list()))
    missing = [(p, w) for p, w in lines.select("player_id", "week").unique().iter_rows() if (p, w) not in have]
    ros = nfl.load_rosters_weekly(seasons=[season]).filter(pl.col("gsis_id").is_not_null())
    team = {(r["gsis_id"], r["week"]): (r["team"], r["position"]) for r in ros.iter_rows(named=True)}
    opp = {}
    for r in sched.filter(pl.col("season") == season, pl.col("game_type") == "REG").iter_rows(named=True):
        opp[(r["week"], r["home_team"])], opp[(r["week"], r["away_team"])] = r["away_team"], r["home_team"]
    extra = []
    for p, w in missing:
        t, pos = team.get((p, w), (None, None))
        if t and (w, t) in opp and pos in POS:
            extra.append({"player_id": p, "season": season, "week": w, "team": t, "opp": opp[(w, t)], "pos": POS[pos]})
    if extra:
        x = pl.DataFrame(extra).with_columns(pl.col("season").cast(pl.Int32), pl.col("week").cast(pl.Int32),
                                             (pl.col("season") * 100 + pl.col("week")).cast(pl.Int64).alias("t"))
        sim.pg = pl.concat([sim.pg, x], how="diagonal_relaxed").sort("t")
    print(f"{season}: {len(missing)} prop player-weeks without a stat row, {len(extra)} placed", flush=True)
    return sim


def derived(s: dict) -> dict:
    if "rush_yds" in s and "rec_yds" in s:
        s["rush_rec_yds"] = s["rush_yds"] + s["rec_yds"]
    if "pass_yds" in s:
        s["pass_rush_yds"] = s["pass_yds"] + s["rush_yds"]
    return s


def prob(samples: dict, market: str, line: float) -> float | None:
    if market == "anytime_td":
        return float(np.mean(samples["tds"] >= 1)) if "tds" in samples else None
    return GP.p_over(samples[market], line) if market in samples else None


def forecasts(season: int, lines: pl.DataFrame, cache: str, ftn_dir: str, csv: str, out_dir: Path) -> pl.DataFrame:
    import gamesim_players as GPL
    import gamesim_props_eval as G
    import mix_v2_check as V2
    import sim_events as SE

    bt = config.ROOT / "data" / "backtests"
    sched = pl.read_parquet(f"{cache}/schedules.parquet")
    sim = build_sim(season, lines, sched)
    rows = list(inputs(sim.pg, sim.sched, season, sim.pos_mean, sim.dfac).iter_rows(named=True))
    want: dict = {}
    for r in lines.iter_rows(named=True):
        want.setdefault((r["player_id"], r["week"]), []).append(r)
    stats = SE.td_stats(sorted({2023, 2024, season}))
    k = json.loads(SE.CONFIG.read_text())["chosen_k"]
    by_k = {v: SE.rates(stats, 2024, v) for v in set(k.values())}
    fit24 = {pos[0]: g for pos, g in stats.filter(pl.col("season") == 2024).group_by("pos")}

    def rates_of(pid, week, pos):
        key = (pid, season, week)
        if key in by_k[k["rush"]]:
            return {n: by_k[v][key][n] for n, v in k.items()}
        h = stats.filter((pl.col("player_id") == pid) & ((pl.col("season") < season) | (pl.col("week") < week))).sort("season", "week").tail(ROLL)
        g = fit24[pos]                              # no stat row that week: the same formula on his earlier games
        return {n: float((h[a].sum() + k[n] * g[a].sum() / max(g[b].sum(), 1.0)) / (h[b].sum() + k[n])) for n, (a, b) in SE.RATES.items()}

    out: list = []
    part = lambda name: out_dir / f"fc_{season}_{name}.parquet"                        # one file per simulator: a rerun resumes

    def flush(name):
        pl.DataFrame([x for x in out if x["sim"] == name], infer_schema_length=None).write_parquet(part(name))
        print(name, "done", time.strftime("%H:%M:%S"), flush=True)

    def record(name, key, smp):
        smp = derived(smp)
        for r in want.get(key, []):
            p = prob(smp, r["market"], r["line"])
            if p is not None:
                out.append({**r, "sim": name, "p_sim": p})

    # 1. standalone
    rng, erng = np.random.default_rng(11), np.random.default_rng([20261230, 1])
    for r in [] if part("standalone").exists() else rows:
        key = (r["player_id"], r["week"])
        if key not in want:
            continue
        smp = simulate_row(r, sim.vol, sim.pools, rng, w=sim.w)
        smp.update(SE.add_events(smp, r, rates_of(*key, r["pos"]), sim.pools, erng))
        record("standalone", key, smp)
    if not part("standalone").exists():
        flush("standalone")

    # 2 and 4. team volumes from a game simulator, split among players
    size = json.loads((bt / "gamesim_props_dist.json").read_text())["chosen"]
    for name, volumes in (("old_split", lambda: G.game_volumes(cache, [season])),
                          ("next_split", lambda: V2.next_volumes(cache, ftn_dir, csv, [season], SIMS, 101))):
        if part(name).exists():
            continue
        games, att, car = volumes()
        idx = {}
        for i, (w, h, a) in enumerate(zip(games["week"], games["home_team"], games["away_team"])):
            idx[(w, h)], idx[(w, a)] = (i, 0), (i, 1)
        rng, erng = np.random.default_rng(31), np.random.default_rng([20261230, 2])
        for r in rows:
            key = (r["player_id"], r["week"])
            gi = idx.get((r["week"], FRANCHISE.get(r["team"], r["team"])))
            if key not in want or gi is None:
                continue
            smp = GP.simulate_row_vol(r, att[gi[0], :, gi[1]], car[gi[0], :, gi[1]], sim.pools, rng, "nb", size)
            smp.update(SE.add_events(smp, r, rates_of(*key, r["pos"]), sim.pools, erng))
            record(name, key, smp)
        flush(name)

    # 3 and 5. a named player on every play
    c = float(json.loads((bt / "gamesim_players_c.json").read_text())["chosen"])
    S = GPL.setup(cache, [season])
    table = pl.DataFrame(rows, infer_schema_length=None)
    ros = PL.rosters(table, S["f_scr"])
    team = {(r["player_id"], r["week"]): FRANCHISE.get(r["team"], r["team"]) for r in rows}
    weeks = sorted(set(lines["week"].to_list()))
    games = S["games"].filter(pl.col("week").is_in(weeks))

    def named(name, gr, res, pairs):
        where = {}
        for i, (w, h, a) in enumerate(zip(gr["week"], gr["home_team"], gr["away_team"])):
            where[(w, h)], where[(w, a)] = (i, 0), (i, 1)
        for key in want:
            gi = where.get((key[1], team.get(key)))
            if gi is None:
                continue
            smp = PL.player_samples(res[gi[0]], pairs[gi[0]], gi[1], key[0])
            if smp:
                smp.update(SE.play_events(res[gi[0]], pairs[gi[0]], gi[1], key[0]))
                record(name, key, smp)

    if not part("old_named").exists():
        for wk in weeks:                                                                  # week by week to bound memory
            gr, res, pairs, _, _ = PL.simulate(games.filter(pl.col("week") == wk), S["fac"], S["tb"], S["kicks"], S["xps"], S["k"]["hfa"], ros,
                                               SIMS, c, seed=505 + wk, shift=S["shift"])
            named("old_named", gr, res, pairs)
        flush("old_named")
    if part("next_named").exists():
        return pl.concat([pl.read_parquet(part(n)) for n in NAMES], how="diagonal_relaxed")

    pbp = pl.concat([pl.read_parquet(f"{cache}/pbp_{s}.parquet") for s in range(2015, season + 1)], how="diagonal_relaxed")
    ftn = pl.concat([pl.read_parquet(f"{ftn_dir}/ftn_charting_{s}.parquet") for s in range(2022, season + 1)], how="diagonal_relaxed")
    inj, snaps, players = (pl.read_parquet(f"{cache}/{n}.parquet") for n in ("injuries", "snaps", "players"))
    qb = NV.qb_injury_shift(pbp, sched, inj, snaps, players)
    pa = NV.play_action_shift(pbp.filter(pl.col("season") >= 2022), ftn)
    from nflbet.gamesim import package as PK, wintotal as WT
    inp = PK.build(pbp.filter(pl.col("season") <= season), season - 1, WT.z_values(WT.load_win_totals(csv), "zp"))
    nv_games = sched.filter(pl.col("game_type") == "REG", pl.col("season") == season, pl.col("week").is_in(weeks)).select(
        "season", "week", "game_id", "home_team", "away_team", (pl.col("location") == "Neutral").alias("neutral")).sort("week", "game_id")
    for i in range(nv_games.height):
        g = nv_games[i]
        r0 = g.row(0, named=True)
        hk, ak = (r0["season"], r0["week"], r0["home_team"]), (r0["season"], r0["week"], r0["away_team"])
        if hk not in ros or ak not in ros:
            continue
        roster = PL.draw([(ros[hk], ros[ak])], SIMS, c, np.random.default_rng(303 + i))
        NV.simulate(g, inp, pa, qb, sims=SIMS, seed=303 + i, roster=roster)
        named("next_named", g, [roster["out"]], [(ros[hk], ros[ak])])
        if i % 25 == 0:
            print("next_named", i, "of", nv_games.height, time.strftime("%H:%M:%S"), flush=True)
    flush("next_named")
    return pl.concat([pl.read_parquet(part(n)) for n in NAMES], how="diagonal_relaxed")


# ------------------------------------------------------------------------------------------- scoring

def calls(f: pl.DataFrame) -> pl.DataFrame:
    """One row per called prop: side, the simulator's chance for that side, whether it landed, DraftKings' favored side,
    and the return of 1 unit at DraftKings' price (none for an anytime TD "no", which DraftKings does not price)."""
    d = f.filter(pl.col("p_sim") != 0.5).with_columns((pl.col("p_sim") > 0.5).alias("over"))
    d = d.with_columns(pl.max_horizontal(pl.col("p_sim"), 1 - pl.col("p_sim")).alias("conf"), (pl.col("over") == pl.col("over_hit")).alias("right"),
                       pl.when(pl.col("p_over").is_null() | (pl.col("p_over") == 0.5)).then(None).otherwise((pl.col("p_over") > 0.5) == pl.col("over_hit")).alias("dk_right"),
                       pl.when(pl.col("over")).then(pl.col("over_odds")).otherwise(pl.col("under_odds")).alias("odds"))
    dec = [None if o is None else american_to_decimal(o) for o in d["odds"].to_list()]
    d = d.with_columns(pl.Series("dec", dec, dtype=pl.Float64))
    d = d.with_columns(pl.when(pl.col("dec").is_null()).then(None).when(pl.col("right")).then(pl.col("dec") - 1).otherwise(-1.0).alias("ret"))
    # anytime TD: the two calls are different questions, so they are separate props
    return d.with_columns(pl.when(pl.col("market") == "anytime_td").then(pl.when(pl.col("over")).then(pl.lit("anytime_td yes")).otherwise(pl.lit("anytime_td no")))
                          .otherwise(pl.col("market")).alias("prop"))


def summarise(d: pl.DataFrame, level: float) -> pl.DataFrame:
    return d.filter(pl.col("conf") >= level).group_by("sim", "prop", "season").agg(
        pl.len().alias("n"), pl.col("right").sum().alias("wins"), pl.col("right").mean().alias("hit"),
        pl.col("dk_right").mean().alias("dk_hit"), (~pl.col("over_hit")).mean().alias("under_rate"),
        pl.col("ret").mean().alias("roi"), pl.col("conf").mean().alias("said")).with_columns(pl.lit(level).alias("level"))


def all_cells(f: pl.DataFrame) -> pl.DataFrame:
    d = calls(f)
    return pl.concat([summarise(d, lv) for lv in LEVELS], how="vertical_relaxed").sort("sim", "prop", "level", "season")


def chosen(cells: pl.DataFrame) -> list[dict]:
    """Right more than 60% in 2024 and in 2025, with 30+ calls in each."""
    ok = cells.filter(pl.col("season").is_in([2024, 2025]), pl.col("n") >= 30, pl.col("hit") > 0.60)
    g = ok.group_by("sim", "prop", "level").len().filter(pl.col("len") == 2)
    return g.drop("len").sort("sim", "prop", "level").to_dicts()


def holm(p: list[float]) -> list[float]:
    order, out, run = np.argsort(p), [1.0] * len(p), 0.0
    for rank, i in enumerate(order):
        run = max(run, (len(p) - rank) * p[i])
        out[i] = min(1.0, run)
    return out


def verdicts(cells: pl.DataFrame, groups: list[dict], season: int = 2026) -> list[dict]:
    rows = []
    for g in groups:
        c = cells.filter(pl.col("sim") == g["sim"], pl.col("prop") == g["prop"], pl.col("level") == g["level"], pl.col("season") == season)
        x = c.row(0, named=True) if c.height else {"n": 0, "wins": 0, "hit": None, "dk_hit": None, "under_rate": None, "roi": None}
        p = float(binom.sf(x["wins"] - 1, x["n"], 0.60)) if x["n"] else 1.0
        rows.append({**g, **{k: x[k] for k in ("n", "wins", "hit", "dk_hit", "under_rate", "roi")}, "p": p})
    for r, q in zip(rows, holm([r["p"] for r in rows])):
        r["p_holm"] = q
        r["verdict"] = "no calls" if not r["n"] else "did not hold" if r["hit"] <= 0.60 else "held, more than luck" if q < 0.05 else "held, could be luck"
    return rows


def selftest() -> None:
    rng = np.random.default_rng(1)
    n = 4000
    base = {"season": [2024] * n, "week": [1] * n, "player_id": [str(i) for i in range(n)], "market": ["rec"] * n,
            "line": [3.5] * n, "over_odds": [-110.0] * n, "under_odds": [-110.0] * n, "p_over": [0.52] * n, "sim": ["x"] * n}
    truth = rng.random(n) < 0.5
    planted = np.where(truth, 0.75, 0.25)
    flip = rng.random(n) < 0.3                      # right 70% of the time
    planted = np.where(flip, 1 - planted, planted)
    hi = summarise(calls(pl.DataFrame({**base, "over_hit": truth, "p_sim": planted})), 0.5).row(0, named=True)
    lo = summarise(calls(pl.DataFrame({**base, "over_hit": truth, "p_sim": rng.random(n)})), 0.5).row(0, named=True)
    assert abs(hi["hit"] - 0.70) < 0.02 and abs(lo["hit"] - 0.50) < 0.025, (hi["hit"], lo["hit"])
    # hand case: over 3.5 called and hit, under called and missed, -110 both
    two = pl.DataFrame({**{k: v[:2] for k, v in base.items()}, "over_hit": [True, True], "p_sim": [0.8, 0.3]})
    s = summarise(calls(two), 0.5).row(0, named=True)
    assert (s["n"], s["wins"]) == (2, 1) and abs(s["roi"] - (100 / 110 - 1) / 2) < 1e-9, s
    assert np.allclose(holm([0.01, 0.04, 0.03]), [0.03, 0.06, 0.06])
    assert prob({"tds": np.array([0, 1, 2, 0])}, "anytime_td", 0.5) == 0.5
    assert prob({"rec": np.array([3, 4, 5, 2])}, "rec", 3.0) == 2 / 3      # the run on the line is a push
    print(f"selftest ok: planted 70% -> {hi['hit']:.3f}, noise -> {lo['hit']:.3f}")


def main(argv) -> None:
    if argv[0] == "selftest":
        return selftest()
    if argv[0] == "build":
        cache, ftn_dir, csv, out = argv[1], argv[2], argv[3], Path(argv[4])
        out.mkdir(parents=True, exist_ok=True)
        sched = pl.read_parquet(f"{cache}/schedules.parquet")
        assert not sched.filter(pl.col("season") == 2026, pl.col("week") > LAST_2026).height, "held-out weeks in the cache"
        for season in map(int, argv[5:]):
            lines = pl.read_parquet(out / f"lines_{season}.parquet") if (out / f"lines_{season}.parquet").exists() else graded_lines(season, sched, out)
            print(f"{season}: {lines.height} graded DraftKings props", flush=True)
            lines.write_parquet(out / f"lines_{season}.parquet")
            forecasts(season, lines, cache, ftn_dir, csv, out).write_parquet(out / f"forecasts_{season}.parquet")
        return
    out = Path(argv[1])
    seasons = [2024, 2025] if argv[0] == "explore" else [2024, 2025, 2026]
    f = pl.concat([pl.read_parquet(out / f"forecasts_{s}.parquet") for s in seasons], how="diagonal_relaxed")
    import nflreadpy as nfl
    name = dict(nfl.load_players().select("gsis_id", "display_name").iter_rows())
    wrong = pl.Series([(p, name.get(i)) in WRONG_MATCH for p, i in f.select("player", "player_id").iter_rows()], dtype=pl.Boolean)
    print(f"{int(wrong.sum())} forecast rows left out: graded on the wrong player")
    cells = all_cells(f.filter(~wrong))
    cells.write_csv(out / f"cells_{argv[0]}.csv")
    if argv[0] == "explore":
        g = chosen(cells)
        (out / "groups.json").write_text(json.dumps(g, indent=1) + "\n")
        print(f"{len(g)} groups right more than 60% in both seasons")
    else:
        res = verdicts(cells, json.loads((out / "groups.json").read_text()))
        (out / "verdicts.json").write_text(json.dumps(res, indent=1) + "\n")
        for r in res:
            print(r)


if __name__ == "__main__":
    main(sys.argv[1:])
