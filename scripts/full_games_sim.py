"""Exploration of docs/full_games_preregistration.md with the props simulator (props/sim.py, the props mix's player
rates) on 2022-2023, and the weighted projection (props/player_proj.py). Rows: those Engine B was scored on.

    python scripts/full_games_sim.py"""
from __future__ import annotations

import sys

import numpy as np
import polars as pl

from nflbet.engine import scoring as S
from nflbet.engine.data import nflverse as N
from nflbet.engine.features import full_games as FG
from nflbet.props import sim as SIM
import full_games_explore as E

MARKETS = ("pass_att", "pass_yds", "rush_att", "rush_yds", "rec", "rec_yds")
RULES = ("K0", "K1", "K5", "K6", "K8")
SEASONS = (2022, 2023)


def dropped(pg: pl.DataFrame, rule: str, pw: pl.DataFrame) -> pl.Series:
    """True for a past game the rule leaves out of a player's history (by week, as this module's rows are)."""
    floor = FG.RULES[rule][0]
    pct = pw.select("player_id", "season", "week", "offense_pct").unique(["player_id", "season", "week"])
    j = pg.select("player_id", "season", "week", "pos").join(pct, on=["player_id", "season", "week"], how="left", maintain_order="left")
    out = j["offense_pct"].fill_null(1.0) < floor
    return out & (j["pos"] == "QB") if FG.RULES[rule][2] in ("qb", "expected_qb") else out


def rates(pg: pl.DataFrame, pos_mean: pl.DataFrame, rule: str, pw: pl.DataFrame, expected: pl.DataFrame) -> pl.DataFrame:
    """sim.rates, with the rule's games left out of the history for the rows the rule applies to."""
    old = SIM.rates(pg, pos_mean)
    if rule == "K0":
        return old
    d = pg.with_columns(dropped(pg, rule, pw).alias("_drop"))
    keep = d.filter(~pl.col("_drop")).drop("_drop")
    # history as it stood after each qualifying game, read back onto every row strictly after it
    cols = ["targets", "receptions", "receiving_yards", "carries", "rushing_yards", "attempts", "completions", "passing_yards", "team_att", "team_car", "team_tgt"]
    after = keep.sort("t").with_columns([pl.col(c).rolling_sum(SIM.ROLL, min_samples=1).over("player_id").alias(f"n_{c}") for c in cols]).select("player_id", "t", *[f"n_{c}" for c in cols])
    j = old.sort("t").join_asof(after.sort("t"), on="t", by="player_id", strategy="backward", allow_exact_matches=False, check_sortedness=False)

    def shrunk(num, den, mean, k):
        return (pl.col(num).fill_null(0) + k * pl.col(mean).fill_nan(0).fill_null(0)) / (pl.col(den).fill_null(0) + k)
    who = FG.RULES[rule][2]
    if who == "expected_qb":
        use = expected.with_columns(pl.lit(True).alias("_use"))
        j = j.join(use, on=["player_id", "season", "week"], how="left").with_columns(pl.col("_use").fill_null(False))
    elif who == "now_starter":
        pct = pw.select("player_id", "season", "week", "offense_pct").unique(["player_id", "season", "week"]).with_columns((pl.col("season") * 100 + pl.col("week")).alias("t")).sort("t")
        pct = pct.with_columns(pl.col("offense_pct").rolling_mean(3, min_samples=1).over("player_id").alias("recent")).select("player_id", "t", "recent")
        j = j.join_asof(pct, on="t", by="player_id", strategy="backward", allow_exact_matches=False, check_sortedness=False).with_columns((pl.col("recent").fill_null(0) >= 0.5).alias("_use"))
    else:
        j = j.with_columns((pl.col("pos") == "QB" if who == "qb" else pl.lit(True)).alias("_use"))
    j = j.with_columns((pl.col("_use") & pl.col("n_team_att").is_not_null()).alias("_use"))
    j = j.with_columns([pl.when("_use").then(pl.col(f"n_{c}")).otherwise(pl.col(f"p_{c}")).alias(f"p_{c}") for c in cols])
    return j.with_columns(
        (pl.col("p_targets") / pl.col("p_team_att").clip(lower_bound=1)).alias("tgt_share"),
        (pl.col("p_carries") / pl.col("p_team_car").clip(lower_bound=1)).alias("car_share"),
        (pl.col("p_attempts") / pl.col("p_team_att").clip(lower_bound=1)).alias("att_share"),
        shrunk("p_receptions", "p_targets", "m_catch", SIM.SHRINK["catch"]).alias("catch"),
        shrunk("p_receiving_yards", "p_receptions", "m_ypr", SIM.SHRINK["ypr"]).alias("ypr"),
        shrunk("p_rushing_yards", "p_carries", "m_ypc", SIM.SHRINK["ypc"]).alias("ypc"),
        shrunk("p_completions", "p_attempts", "m_cmp", SIM.SHRINK["cmp"]).alias("cmp"),
        shrunk("p_passing_yards", "p_completions", "m_ypcmp", SIM.SHRINK["ypcmp"]).alias("ypcmp"))


def main() -> int:
    pw, _ = E.inputs(range(2010, max(SEASONS) + 1))
    listed = pl.read_parquet(N.DIR / "features" / E.TABLE["B-1.2"]).filter(pl.col("listed") == 1)
    expected = FG.expected_qbs(listed).join(listed.select("player_id", "game_id", "season", "week"), on=["player_id", "game_id"]).select("player_id", "season", "week")
    rows = pl.read_parquet(E.OUT / "B-1.1__K0.parquet").select("market", "player_id", "season", "week", "position", "y")
    res = []
    for season in SEASONS:
        sim = SIM.Simulator(fit_season=season - 1, seasons=[season - 1, season])
        for rule in RULES:
            x = rates(sim.pg, sim.pos_mean, rule, pw, expected).filter(pl.col("season") == season).join(sim.sched, on=["season", "week", "team"], how="inner")
            by = {(r["player_id"], r["week"]): r for r in x.iter_rows(named=True)}
            for i, m in enumerate(MARKETS):
                want = rows.filter(pl.col("market") == m, pl.col("season") == season)
                for r in want.iter_rows(named=True):
                    k = (r["player_id"], r["week"])
                    if k not in by:
                        continue
                    rng = np.random.default_rng([season, i, r["week"], int(r["player_id"][-5:])])
                    d = SIM.simulate_row(by[k], sim.vol, sim.pools, rng).get(m)
                    if d is None:                       # the simulator lists him at another position
                        continue
                    res.append((rule, m, r["player_id"], season, r["week"], float(S.crps_samples(d[None, :], np.array([r["y"]]))[0]), float(d.mean()), float(r["y"])))
            print(season, rule, flush=True)
    t = pl.DataFrame(res, schema=["rule", "market", "player_id", "season", "week", "crps", "mean", "y"], orient="row")
    (E.OUT / "sim").mkdir(exist_ok=True)
    t.write_parquet(E.OUT / "sim" / "rows.parquet")
    key = ["market", "player_id", "season", "week"]
    j = t.join(t.filter(pl.col("rule") == "K0").select(*key, pl.col("crps").alias("k0"), pl.col("mean").alias("m0")), on=key)
    per = j.group_by("rule", "market").agg((pl.col("crps").mean() / pl.col("k0").mean()).alias("ratio"), ((pl.col("mean") - pl.col("m0")).abs() > 0.05 * pl.col("m0")).sum().alias("moved"), pl.len().alias("rows"))
    pl.Config.set_tbl_rows(60)
    print(per.sort("market", "rule"))
    print(per.group_by("rule").agg(pl.col("ratio").mean().alias("score")).sort("score"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
