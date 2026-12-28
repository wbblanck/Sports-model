"""The player-prop inputs for check 1 (docs/data_checks_preregistration.md), one row per (game_id, player_id) with a saved
prop price (the saved two-sided lines, plus anytime touchdown "yes" prices). Columns are named <family>:<table>:<input>; every one is built by the repo's own code.

    PYTHONPATH=src:scripts python scripts/data_checks_prop_inputs.py <nflverse dir> <game inputs.parquet> <out.parquet>

P-A engine feature table (and P-E, its h_* past values). P-B Engine B's derived inputs (B-1.1's share input built over
players who played, as it was; B-1.2's over the listed players), its own expected volume, and the game forecasts B-G reads.
P-C Market Hawk game columns from the player's side. P-D player-simulator inputs and the team numbers of both teams."""
from __future__ import annotations

import gzip
import pickle
import sys
from pathlib import Path

import numpy as np
import polars as pl

import allmodels_lib as AM
from nflbet.config import ROOT
from nflbet.engine import baselines as BL
from nflbet.engine.challenger import counts as C, design as D
from nflbet.engine.replication import efficiency as E, environment as V, model as EA
from nflbet.gamesim.teams import FRANCHISE as FR
from nflbet.props import sim as SIM

AUDIT = "/mnt/project-files/edge_audit_2026-12-23"
KEY = ["game_id", "player_id"]
OUTCOMES = {"played", "passing_yards", "rushing_yards", "receiving_yards", "passing_tds", "passing_interceptions", "rushing_tds",
            "receiving_tds", "special_teams_tds", "fumble_recovery_tds", "long_rec", "long_rush", "long_cmp", "attempts",
            "completions", "carries", "receptions"}
SIM_ACTUAL = {"targets", "receptions", "receiving_yards", "carries", "rushing_yards", "attempts", "completions", "passing_yards",
              "team_att", "team_car", "team_tgt", "t", "season", "week"}


def numeric(f: pl.DataFrame, skip) -> list[str]:
    return [c for c, t in f.schema.items() if c not in skip and (t.is_numeric() or t == pl.Boolean)]


def engine_table(frame: pl.DataFrame) -> pl.DataFrame:
    skip = {*KEY, "season", "week"} | OUTCOMES
    cols = [c for c in numeric(frame, skip) if not c.startswith("y_")]
    name = lambda c: f"{'P-E' if c.startswith('h_') else 'P-A'}:features:{c}"
    return frame.select(*KEY, *[pl.col(c).cast(pl.Float64).alias(name(c)) for c in cols])


def derived(frame: pl.DataFrame, b12: pl.DataFrame) -> list[pl.DataFrame]:
    out = []
    params = {v: pickle.load(gzip.open(ROOT / "data" / "backtests" / f"engine_{v}_params.pkl.gz")) for v in ("B-1.1", "B-1.2")}
    for vol, market in D.LIST_MARKET.items():
        for version, rows, list_share in (("B-1.1", frame.filter(pl.Series(BL.eligible(frame, market).to_numpy() & frame["played"].to_numpy())), False),
                                          ("B-1.2", b12, True)):
            X, names = D.matrix(rows, vol, True, list_share)
            cols = [pl.Series(f"P-B:{version}:{vol}:{n}", X[:, j]) for j, n in enumerate(names)
                    if version == "B-1.1" or n.startswith(AM.LEAKY)]
            P = params[version]["P"]
            Xm, got = D.matrix(rows, vol, "db_share_w3" in P["names"][vol], list_share)
            if got != P["names"][vol]:
                raise SystemExit(f"{version} {vol}: the inputs built here are not the ones the saved model was fitted on")
            inst = D.instability(rows, vol)
            mu, _ = C.nb_params(P["count"][vol], P["scaler"][vol](Xm), rows["position"].to_numpy(), inst)
            cols += [pl.Series(f"P-B:{version}:{vol}:instability", inst), pl.Series(f"P-B:{version}:{vol}:expected_volume", mu)]
            out.append(rows.select(KEY).with_columns(cols))
    return out


def engine_a(frame: pl.DataFrame) -> pl.DataFrame:
    """Engine A's own derived numbers, with its saved settings: its team volume inputs and expected volume, each
    player's expected target and carry share, his yards and catch factors, and his chance of playing."""
    P = pickle.load(gzip.open(ROOT / "data" / "backtests" / "engine_A-1.0_params.pkl.gz"))
    P = P.get("P", P)
    f = frame.sort("game_id", "team", "player_id")
    first = f.group_by("game_id", "team", maintain_order=True).first()
    X = V.design(first, P["env"]["league"])[:, 1:]                       # without the constant
    exp = V.mean(P["env"], first)
    names = [f"{c}_{w}" for c, _ in V.PAIRS for w in ("own_w8", "own_std", "own_prev", "allowed_w8")] + ["expected_margin", "expected_total"]
    team = first.select("game_id", "team").with_columns([pl.Series(f"P-B:A-1.0:env:{n}", X[:, j]) for j, n in enumerate(names)]
                                                        + [pl.Series(f"P-B:A-1.0:env:expected_{c}", exp[:, j]) for j, (c, _) in enumerate(V.PAIRS)])
    pos = EA._pos(f)
    cols = [pl.Series("P-B:A-1.0:play_chance", EA.play_prob(P, f))]
    for kind, (col, tcol) in EA.KINDS.items():
        o = P["opp"][kind]
        prior = np.array([o["prior"].get(p, 0.0) for p in pos])
        share = (f[f"p_{col}_{o['window']}"].to_numpy().astype(float) + o["m"] * prior) / (f[f"p_{tcol}_{o['window']}"].to_numpy().astype(float) + o["m"])
        cols.append(pl.Series(f"P-B:A-1.0:{kind}_share", share))
    rate = np.array([P["eff"]["catch_rate"].get(p, P["eff"]["catch_rate"]["OTH"]) for p in pos])
    c = P["eff"]["c"]["catch"]
    cols.append(pl.Series("P-B:A-1.0:catch_rate", (EA._hist(f, "receptions") + c * rate) / (EA._hist(f, "targets") + c)))
    for kind, n_col, y_col in (("rec", "receptions", "receiving_yards"), ("rush", "carries", "rushing_yards")):
        mu = np.array([P["eff"]["mu"][kind].get(p, np.nan) for p in pos])
        cols.append(pl.Series(f"P-B:A-1.0:{kind}_yards_factor", E.factor(EA._hist(f, y_col), EA._hist(f, n_col), mu, P["eff"]["c"][kind])))
    return f.select("game_id", "player_id", "team").with_columns(cols).join(team, on=["game_id", "team"], how="left").drop("team")


def history_rates(frame: pl.DataFrame) -> pl.DataFrame:
    """The all-models inputs built from the players' past values of the newer markets: total / games."""
    cols = []
    for m in AM.MARKETS:
        for k in ("w8", "std", "prev"):
            if f"h_y_{m}_{k}" in frame.columns:
                cols.append((pl.col(f"h_y_{m}_{k}").fill_null(0) / pl.max_horizontal(pl.col(f"h_n_{k}").fill_null(0), pl.lit(1))).alias(f"P-E:history_rate:{m}_{k}"))
    return frame.select(*KEY, *cols)


def game_side(base: pl.DataFrame, games: pl.DataFrame) -> list[pl.DataFrame]:
    """Market Hawk's game columns and the B-G game forecasts, from the player's side."""
    out = []
    table = pl.read_parquet("/mnt/project-files/mh_training_2026-12-24/inputs.parquet")
    j = base.join(table.drop("season", "game_week", "home_team", "away_team", strict=False), on="game_id", how="left", maintain_order="left")
    for key, (X, names) in AM.game_inputs(j, j["is_home"].to_numpy()).items():
        out.append(base.select(KEY).with_columns([pl.Series(f"P-C:{key}:{n}", X[:, k]) for k, n in enumerate(names)]))
    old = pl.read_parquet(f"{AUDIT}/mh_game_inputs_2026.parquet")          # the first version: weather gaps not yet filled
    j = base.join(old.drop("season", "game_week", "home_team", "away_team", strict=False), on="game_id", how="left", maintain_order="left")
    X, names = AM.game_inputs(j, j["is_home"].to_numpy())["W"]
    out.append(base.select(KEY).with_columns([pl.Series(f"P-C:W_unfilled:{n}", X[:, k]) for k, n in enumerate(names)]))
    ridge = pl.read_csv(ROOT / "data" / "backtests" / "game_ridge_v2_forecasts_2018_2025.csv")
    cols = [c for c in ("pred_margin", "pred_total", "margin", "total") if c in ridge.columns]
    j = base.join(ridge.select("game_id", *cols), on="game_id", how="left", maintain_order="left")
    out.append(j.select(*KEY, *[pl.when(pl.col("is_home") | ~pl.lit(c.endswith("margin"))).then(pl.col(c)).otherwise(-pl.col(c))
                                .cast(pl.Float64).alias(f"P-B:B-G:{c}") for c in cols]))
    return out


def team_side(base: pl.DataFrame, games: pl.DataFrame) -> pl.DataFrame:
    """The simulator's team numbers and game terms (check 1's G-D columns): home_/away_ pairs as own_/opp_ from the
    player's side, columns with no pair as they are."""
    j = base.join(games, on="game_id", how="left", maintain_order="left")
    have, cols = set(games.columns), []
    for c in games.columns:
        if not c.startswith("D:"):
            continue
        _, tag, name = c.split(":", 2)
        if name.startswith("home_") and f"D:{tag}:away_{name[5:]}" in have:
            stem, away = name[5:], f"D:{tag}:away_{name[5:]}"
            cols.append(pl.when(pl.col("is_home")).then(pl.col(c)).otherwise(pl.col(away)).alias(f"P-D:{tag}:own_{stem}"))
            cols.append(pl.when(pl.col("is_home")).then(pl.col(away)).otherwise(pl.col(c)).alias(f"P-D:{tag}:opp_{stem}"))
        elif not (name.startswith("away_") and f"D:{tag}:home_{name[5:]}" in have):
            cols.append(pl.col(c).alias(f"P-D:{tag}:{name}"))
    return j.select(*KEY, *cols)


def blank_games(history: pl.DataFrame, base: pl.DataFrame, sched: pl.DataFrame, opp: str, groups: dict):
    """The history builders read stat rows only, so a priced player who recorded nothing has no row and would get no value: a
    blank decided by the outcome. Yields `history` with one empty row added per such player-game, one per player at a time, so
    that no added row is ever inside another's window. Only the added rows' values are to be kept."""
    g = sched.select("game_id", "home_team", "away_team")
    want = base.join(g, on="game_id", how="left", maintain_order="left") \
        .select("player_id", "season", "week", pl.col("position").replace_strict(groups, default=None).alias("listed"), pl.when(pl.col("is_home")).then("home_team").otherwise("away_team").alias("team"),
                pl.when(pl.col("is_home")).then("away_team").otherwise("home_team").alias(opp)) \
        .with_columns(pl.col("season", "week").cast(history.schema["season"]), t=(pl.col("season") * 100 + pl.col("week")))
    want = want.with_columns(pl.col("t").cast(history.schema["t"])).join(history.select("player_id", "t"), on=["player_id", "t"], how="anti")
    last = history.select("player_id", "t", "pos").sort("t")
    want = want.sort("t").join_asof(last, on="t", by="player_id", strategy="backward") \
        .with_columns(pl.col("pos").fill_null(pl.col("listed"))).drop("listed").filter(pl.col("pos").is_not_null()) \
        .with_columns(pl.col("player_id").cum_count().over("player_id").alias("nth"))
    for (n,), part in want.sort("nth").group_by("nth", maintain_order=True):
        yield part.select("player_id", "season", "week"), pl.concat([history, part.drop("nth")], how="diagonal_relaxed").sort("t")


def player_sim(base: pl.DataFrame, sched_full: pl.DataFrame) -> pl.DataFrame:
    seasons = list(range(2021, 2027))
    pg = SIM.player_games(seasons)
    sched = SIM.schedule_features(seasons)
    parts = []
    for season in range(2023, 2027):                   # fitted on the season before, as a forecast would be
        pos_mean = SIM.position_means(pg.filter(pl.col("season") == season - 1))
        dfac = SIM.defense_factors(pg, pos_mean, pg.filter(pl.col("season") == season - 1))
        x = SIM.inputs(pg, sched, season, pos_mean, dfac)
        cols = numeric(x, SIM_ACTUAL | {"player_id"})
        keep = lambda f: f.select("player_id", "season", "week", *[pl.col(c).cast(pl.Float64).alias(f"P-D:player_sim:{c}") for c in cols])  # noqa: E731
        parts.append(keep(x))
        for keys, padded in blank_games(pg, base.filter(pl.col("season") == season), sched_full, "opp", SIM.POS):
            parts.append(keep(SIM.inputs(padded, sched, season, pos_mean, dfac).join(keys, on=["player_id", "season", "week"], how="semi")))
    x = pl.concat(parts, how="diagonal_relaxed").unique(["player_id", "season", "week"])
    return base.select(*KEY, "season", "week").join(x, on=["player_id", "season", "week"], how="left").drop("season", "week")


def td_yes(d: str) -> pl.DataFrame:
    """Anytime touchdown "yes" prices (most have no "no" side, so they are not in the saved prop lines), built by the same
    functions as scripts/edge_td_test.py, without the book-weeks found there to be another bet's prices. One chance per player
    and game: the median over venues of each venue's implied chance (no-vig where the venue shows both sides)."""
    import edge_td_test as TD
    from nflbet.engine.data import nflverse as N
    players, read = pl.read_parquet(f"{d}/players.parquet"), N.read
    N.read = lambda table, seasons=None: players if table == "players" else read(table, seasons)     # no engine cache here
    TD.AUDIT = Path(AUDIT)
    sched = pl.read_parquet(f"{d}/schedules.parquet").filter(pl.col("game_type") == "REG")
    feats = pl.read_parquet(f"{AUDIT}/frame.parquet", columns=["game_id", "player_id"])
    parts = [TD.quotes_2023(sched, feats)[0], TD.old_quotes(2024, sched, feats, players)[0], TD.old_quotes(2025, sched, feats, players)[0],
             TD.new_quotes(sched)[0]]
    cols = ["season", "week", "game_id", "player_id", "venue", "over", "t"]
    q = pl.concat([x.select(cols) for x in parts], how="vertical_relaxed")
    for (venue, season), weeks in TD.WRONG_PRICES.items():
        q = q.filter(~((pl.col("venue") == venue) & (pl.col("season") == season) & pl.col("week").is_in(list(weeks))))
    both = pl.read_parquet(f"{AUDIT}/quotes.parquet").filter(pl.col("market") == "tds", pl.col("line") == 0.5, pl.col("under") > 1) \
        .sort("t").group_by("game_id", "player_id", "venue").agg(pl.col("over").last().alias("o2"), pl.col("under").last().alias("u2"))
    kick = pl.read_parquet(f"{AUDIT}/frame.parquet", columns=["game_id", "player_id", "kickoff"]).with_columns(
        pl.col("kickoff").str.to_datetime("%Y-%m-%d %H:%M", time_zone="America/New_York").dt.convert_time_zone("UTC"))
    q = q.join(kick, on=["game_id", "player_id"], how="inner").filter(pl.col("t").is_null() | (pl.col("t") < pl.col("kickoff")), pl.col("over") > 1)
    q = q.sort("t", nulls_last=False, maintain_order=True).group_by("season", "week", "game_id", "player_id", "venue", maintain_order=True) \
        .agg(pl.col("over").last())
    q = q.join(both, on=["game_id", "player_id", "venue"], how="left").with_columns(
        pl.when(pl.col("o2").is_not_null()).then((1 / pl.col("o2")) / (1 / pl.col("o2") + 1 / pl.col("u2"))).otherwise(1 / pl.col("over")).alias("p"))
    return q.group_by("season", "week", "game_id", "player_id").agg(pl.col("p").median(), pl.len().alias("venues")) \
        .sort("season", "week", "game_id", "player_id")


def main(d: str, games_path: str, out_path: str) -> None:
    lines = pl.read_parquet(f"{AUDIT}/lines.parquet")
    td = td_yes(d)
    td.write_parquet(f"{out_path}.td_yes")
    lines = pl.concat([lines.select(*KEY, "season", "week"), td.select(*KEY, "season", "week")], how="vertical_relaxed")
    frame = pl.read_parquet(f"{AUDIT}/frame.parquet")
    b12 = pl.read_parquet(f"{AUDIT}/engine_frame_B-1.2_B-1.2.parquet")
    games = pl.read_parquet(games_path)
    full = pl.read_parquet(f"{d}/schedules.parquet")
    sched = full.select("game_id", pl.col("home_team").replace(FR).alias("home"))
    base = lines.select(*KEY, "season", "week").unique(KEY).join(frame.select(*KEY, "team", "position"), on=KEY, how="inner") \
        .join(sched, on="game_id", how="left").with_columns((pl.col("team").replace(FR) == pl.col("home")).alias("is_home")) \
        .sort("season", "week", "game_id", "player_id")
    print("player-games with a line:", lines.select(KEY).unique().height, "in the feature table:", base.height)
    out = base.select(*KEY, "season", "week")
    parts = [engine_table(frame), *derived(frame, b12), engine_a(frame), history_rates(frame), *game_side(base, games), team_side(base, games), player_sim(base, full)]
    for f in parts:
        out = out.join(f, on=KEY, how="left", maintain_order="left")
    out.write_parquet(out_path)
    print(out.shape)


if __name__ == "__main__":
    main(*sys.argv[1:])
