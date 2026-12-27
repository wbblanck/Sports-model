"""Anytime touchdown for the edge audit's models: the gap found on 2026-12-23 (docs/edge_audit/anytime_td.md).

The audit dropped every price without a "no" side, so no model was asked about anytime touchdown. Here the audit's own programs (edge_chances.py,
edge_sims.py, edge_slow.py, all locked and unchanged) make the same models' chance of one or more touchdowns, for every player-game of 2023-2026 they cover.
Nothing here reads a price or prints a score.

    python scripts/edge_td.py prepare                              data/cache/edge_td/: the player-games asked about, and links to the audit's tables
    python scripts/edge_td.py priced                               for the slow models: asks only about the player-games two or more books priced (needs edge_td_test.py offers)
    python scripts/edge_td.py <old|2026> <stage> [arg]             mh | mh35 | proj | a10 [season] | b12 | bg12 | arms <name> | slow <name> | blends
    python scripts/edge_td.py sims <2025|2026>                     the two player simulators, touchdowns added as in scripts/sim_events.py
    python scripts/edge_td.py tabpfn | tft                         forecasts of 2019-2026 for the models that learn their spread from their own misses
    python scripts/edge_td.py combine                              data/cache/edge_td/chances.parquet
"""
from __future__ import annotations

import json
import os
import sys

os.environ["EDGE_MARKETS"] = "tds"
os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")

import numpy as np  # noqa: E402
import polars as pl  # noqa: E402

import edge_chances as EC  # noqa: E402
from nflbet.config import ROOT  # noqa: E402

AUDIT, HERE = ROOT / "data" / "cache" / "edge_audit", ROOT / "data" / "cache" / "edge_td"
LINKS = ("frame.parquet", "engine_frame_B-1.2_B-1.2.parquet", "game_ridge_v2_forecasts_2018_2026.csv", "mh_game_inputs_2026.parquet")
SEASONS, SIM_FIRST = (2023, 2024, 2025, 2026), 2025                    # the simulators' touchdown constants were chosen on 2024
EC.HERE = HERE
EC.INPUTS = {"old": EC.INPUTS["old"], "2026": HERE / "mh_game_inputs_2026.parquet"}


def prepare() -> None:
    import allmodels_explore as E1
    HERE.mkdir(parents=True, exist_ok=True)
    for n in LINKS:
        (HERE / n).unlink(missing_ok=True)
        (HERE / n).symlink_to(AUDIT / n)
    f = pl.read_parquet(HERE / "frame.parquet").filter(pl.col("season").is_in(SEASONS))
    d = E1.rows_of(f, "tds")[0].select("season", "week", "game_id", "player_id")
    d.with_columns(pl.lit("tds").alias("market"), pl.lit(0.5).alias("line")).write_parquet(HERE / "lines.parquet")
    print(d.group_by("season").len().sort("season").rows())


def priced() -> None:
    """The slow models take minutes per thousand rows, and only priced player-games are ever judged. Asked for fewer players, T-props-1 moves no more than it does
    from one run to the next (docs/edge_audit/anytime_td.md)."""
    o = pl.read_parquet(HERE / "offers.parquet").select("game_id", "player_id").unique()
    d = pl.read_parquet(HERE / "lines.parquet").join(o, on=["game_id", "player_id"], how="semi")
    d.write_parquet(HERE / "lines.parquet")
    print(d.group_by("season").len().sort("season").rows())


def only_touchdowns() -> None:
    """The audit's stages also run the six main stats together and the other event stats; only touchdowns are wanted here."""
    import line_plus_model as L
    setup = EC.setup

    def one(era):
        A, L_, E1, AM = setup(era)
        L_.HEADS = L_.MARKETS = ("tds",)
        return A, L_, E1, AM
    EC.setup = one
    L.joint_runs = lambda *a, **k: []


def sims(season: int) -> None:
    """player_sim and game_sim_props as in edge_sims.chances (fitted on the season before), touchdowns drawn from each player's rate over his last 8 games."""
    import sim_events as SE
    from nflbet.gamesim import mix_live as ML, props as GP
    from nflbet.gamesim.teams import FRANCHISE
    from nflbet.props import sim as PS
    assert season >= SIM_FIRST
    want = {(p, w): g for p, w, g in pl.read_parquet(HERE / "lines.parquet").filter(pl.col("season") == season).select("player_id", "week", "game_id").iter_rows()}
    k = json.loads(SE.CONFIG.read_text())["chosen_k"]
    sim = PS.Simulator(fit_season=season - 1, seasons=[season - 1, season])
    stats = SE.td_stats([season - 1, season])
    # a player with no stat row that week has no rate here, as in the simulators themselves (docs/edge_audit/methodology_v1.md, section 8)
    rush, rec = (SE.rates(stats, season - 1, k[n]) for n in ("rush", "rec"))
    rng, rows = np.random.default_rng([season, 1]), []

    def add(model, r, smp):
        key = (r["player_id"], season, r["week"])
        if key in rush:
            t = SE.add_events(smp, r, {**rec[key], "rush": rush[key]["rush"]}, sim.pools, rng)["tds"]
            rows.append((model, "tds", want[(key[0], key[2])], key[0], 0.5, float((t > 0).mean())))
    runs = sim.run(season, keep=set(want))
    z = np.load(AUDIT / "sims" / f"volumes_{season}.npz", allow_pickle=True)
    idx = {}
    for i, (w, h, a) in enumerate(zip(z["week"], z["home"], z["away"])):
        idx[(int(w), FRANCHISE.get(h, h))], idx[(int(w), FRANCHISE.get(a, a))] = (i, 0), (i, 1)
    att, car, size, draw = z["att"], z["car"], ML.nb_size(), np.random.default_rng(31)
    for r in PS.inputs(sim.pg, sim.sched, season, sim.pos_mean, sim.dfac).iter_rows(named=True):
        key = (r["player_id"], r["week"])
        if key not in want:
            continue
        add("player_sim", r, runs[key])
        gi = idx.get((r["week"], FRANCHISE.get(r["team"], r["team"])))
        if gi:
            add("game_sim_props", r, GP.simulate_row_vol(r, att[gi[0], :, gi[1]].astype(np.int64), car[gi[0], :, gi[1]].astype(np.int64), sim.pools, draw, "nb", size))
    d = pl.DataFrame(rows, schema=["model", "market", "game_id", "player_id", "line", "p"], orient="row")
    (HERE / "sims").mkdir(exist_ok=True)
    d.write_parquet(HERE / "sims" / f"{season}.parquet")
    print(d.group_by("model").len().rows())


def combine() -> None:
    """One table of chances. The two averages are the audit's: of the 42 quick models (20 or more needed) and of every quick model (30 or more)."""
    import line_plus_model as L
    cols = ["model", "market", "game_id", "player_id", "line", "p"]
    files = [f for e in ("old", "2026") for f in sorted((HERE / e / "scores").glob("*.parquet"))]
    quick, slow = ([f for f in files if f.name.startswith("slow_") == s] for s in (False, True))
    d = pl.concat([pl.read_parquet(f).select(cols) for f in [*quick, *sorted((HERE / "sims").glob("*.parquet"))]]).filter(pl.col("market") == "tds", pl.col("p").is_finite())
    assert d.unique(cols[:5]).height == d.height and d["p"].is_between(0, 1).all()
    x = d.with_columns(pl.col("p").clip(L.CLIP, 1 - L.CLIP).alias("q")).with_columns((pl.col("q") / (1 - pl.col("q"))).log().alias("z"))
    for name, who, least in ((L.BUNDLE, list(L.MODELS), EC.FORTY_TWO_MIN), ("average of every model", d["model"].unique().to_list(), EC.EVERY_MIN)):
        g = x.filter(pl.col("model").is_in(who)).group_by(cols[1:5]).agg(pl.len(), pl.col("z").mean()).filter(pl.col("len") >= least)
        d = pl.concat([d, g.select(pl.lit(name).alias("model"), *cols[1:5], (1 / (1 + (-pl.col("z")).exp())).alias("p"))])
    d = pl.concat([d, *[pl.read_parquet(f).select(cols).filter(pl.col("market") == "tds", pl.col("p").is_finite()) for f in slow]])
    assert d.unique(cols[:5]).height == d.height
    d.write_parquet(HERE / "chances.parquet")
    n = d.with_columns(pl.col("game_id").str.slice(0, 4).alias("season")).group_by("model", "season").len().pivot(on="season", index="model", values="len").sort("model")
    with pl.Config(tbl_rows=80, fmt_str_lengths=40):
        print(n)


def main() -> int:
    a = sys.argv[1:]
    if a[0] in ("prepare", "priced", "combine"):
        globals()[a[0]]()
        return 0
    if a[0] == "sims":
        sims(int(a[1]))
        return 0
    if a[0] in ("tabpfn", "tft"):
        import edge_slow as SL
        SL.STATS, sys.argv = ("tds",), ["edge_slow.py", a[0]]
        getattr(SL, a[0])()
        return 0
    era, stage = a[0], a[1]
    only_touchdowns()
    if a[1:] == ["slow", "TabICLv2"]:                                 # its eight copies one after another, not side by side: same answers, an eighth of the memory
        from nflbet.propsml import bakeoff as B
        make = B.TabICLDist.__init__

        def one_by_one(self, *x, **k):
            make(self, *x, **k)
            self.model.batch_size = 1
        B.TabICLDist.__init__ = one_by_one
    if stage in ("mh", "mh35"):
        import xgboost
        assert xgboost.__version__ == ("3.5.0" if stage == "mh35" else "3.4.1"), f"xgboost {xgboost.__version__}: these fits differ between versions"
        EC.mh(era, stage == "mh35")
    elif stage in ("proj", "b12", "bg12"):
        getattr(EC, stage)(era)
    elif stage == "a10":
        if len(a) > 2:
            EC.ERA[era] = (int(a[2]),)
        EC.a10(era)
    elif stage == "arms":
        EC.setup(era)[1].stage_arms(a[2])
    elif stage in ("slow", "blends"):
        import edge_slow as SL
        SL.STATS = ("tds",)
        if stage == "blends":
            SL.blends(era)
        else:
            sys.argv = ["edge_slow.py", "arms", era, a[2], "tds"]
            SL.arms(era, a[2])
    else:
        raise SystemExit(f"no stage {stage}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
