"""Check 1 of docs/data_checks_preregistration.md: does any pre-game input line up with what the closing line missed?

    PYTHONPATH=src python scripts/data_checks_leak.py <nflverse dir> <G-B.parquet> <qb_mkt.parquet> <G-C/D.parquet> <props.parquet> <extra inputs dir> <out dir>

Writes <out dir>/tests.parquet (every test) and <out dir>/summary.json (flags, power, controls)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

from nflbet.audit import datachecks as C
from nflbet.gamesim.teams import FRANCHISE as FR

AUDIT = "/mnt/project-files/edge_audit_2026-12-23"
GAME_TABLE = "/mnt/project-files/mh_training_2026-12-24/inputs.parquet"
HOLDOUT = 2025                         # Market Hawk's locked season: left out of its game tables (amendment 1)
ACTUAL = {"pass_att": "attempts", "pass_cmp": "completions", "pass_yds": "passing_yards", "pass_td": "passing_tds",
          "pass_int": "passing_interceptions", "rush_att": "carries", "rush_yds": "rushing_yards", "rec": "receptions",
          "rec_yds": "receiving_yards", "long_cmp": "long_cmp", "long_rec": "long_rec", "long_rush": "long_rush",
          "pass_rush_yds": ("passing_yards", "rushing_yards"), "rush_rec_yds": ("rushing_yards", "receiving_yards"), "tds": "y_tds"}
NO_L = ("tds", "pass_td", "pass_int")
ID_COLS = {"game_id", "season", "week", "game_week", "player_id", "home_team", "away_team", "tweaks_commit", "mh_commit"}


def numeric(f: pl.DataFrame) -> list[str]:
    return [c for c, t in f.schema.items() if c not in ID_COLS and (t.is_numeric() or t == pl.Boolean)]


def arr(s: pl.Series) -> np.ndarray:
    return s.cast(pl.Float64).to_numpy().astype(float)


# ------------------------------------------------------------------------------------------- games

def game_rows(d: str) -> pl.DataFrame:
    s = pl.read_parquet(f"{d}/schedules.parquet").filter(pl.col("season") >= 2010, pl.col("result").is_not_null())
    return s.select("game_id", "season", "week", (pl.col("result") - pl.col("spread_line")).alias("spread"),
                    (pl.col("total") - pl.col("total_line")).alias("total_miss"),
                    pl.col("home_team").replace(FR).alias("home"), pl.col("away_team").replace(FR).alias("away"),
                    pl.col("result").cast(pl.Float64).alias("margin")).sort("season", "week", "game_id")


def game_tables(g_b: str, qb: str, g_cd: str, extra: str) -> list[tuple[str, pl.DataFrame, bool]]:
    """(table, frame keyed by game_id, is a Market Hawk table)."""
    a = pl.read_parquet(GAME_TABLE)
    a = a.select("game_id", *[pl.col(c).alias(f"G-A:game_table:{c}") for c in numeric(a)])
    old = pl.read_parquet(f"{AUDIT}/mh_game_inputs_2026.parquet")
    both = old.join(pl.read_parquet(GAME_TABLE), on="game_id", how="inner", suffix="_new")
    differs = [c for c in numeric(old) if f"{c}_new" in both.columns and not both[c].cast(pl.Float64).equals(both[f"{c}_new"].cast(pl.Float64))]
    first = old.select("game_id", *[pl.col(c).alias(f"G-A:first_version:{c}") for c in differs])
    b = pl.read_parquet(g_b)
    b = b.select("game_id", *[pl.col(c).alias(f"G-B:{c.split(':')[0]}:{c.split(':', 1)[1]}") for c in numeric(b)])
    q = pl.read_parquet(qb)
    q = q.select("game_id", *[pl.col(c).alias(f"G-B:qb_market:{c}") for c in numeric(q)])
    cd = pl.read_parquet(g_cd)
    cd = cd.select("game_id", *[pl.col(c).alias(("G-C:" + c[2:]) if c.startswith("C:") else ("G-D:" + c[2:])) for c in numeric(cd)])
    e = pl.read_parquet(f"{extra}/game_extra.parquet")            # Market Hawk's team sequences (amendment 2)
    return [("G-A", a, True), ("G-A first version", first, True), ("G-B", b, True), ("G-B quarterback", q, True), ("G-C/D", cd, False),
            ("G-E", e, True)]


def game_tests(d: str, g_b: str, qb: str, g_cd: str, extra: str) -> list[dict]:
    games, out = game_rows(d), []
    cluster = arr(games["season"]) * 100 + arr(games["week"])
    for _, table, mh in game_tables(g_b, qb, g_cd, extra):
        rows = games.join(table.unique("game_id", keep="first", maintain_order=True), on="game_id", how="left", maintain_order="left")
        assert rows.height == games.height
        allowed = arr(rows["season"]) != HOLDOUT if mh else np.ones(rows.height, bool)
        for col in table.columns[1:]:
            x = np.where(allowed, arr(rows[col]), np.nan)
            used = allowed & np.isfinite(x)
            for market, miss in (("spread", "spread"), ("total", "total_miss")):
                a = C.association(x, np.where(allowed, arr(rows[miss]), np.nan), cluster)
                out.append({"family": "game", "input": col, "market": market, "measure": "line", "tested": a is not None,
                            "first": int(rows["season"].to_numpy()[used].min()) if used.any() else None,
                            "last": int(rows["season"].to_numpy()[used].max()) if used.any() else None, **(a or {})})
    return out


def game_planted(d: str) -> list[dict]:
    """A leak put in on purpose: each home team's average margin over its last 5 games INCLUDING this one."""
    games = game_rows(d)
    hist: dict[str, list] = {}
    x = []
    for r in games.iter_rows(named=True):
        hist.setdefault(r["home"], []).append(r["margin"])
        hist.setdefault(r["away"], []).append(-r["margin"])
        x.append(float(np.mean(hist[r["home"]][-5:])))
    a = C.association(np.array(x), arr(games["spread"]), arr(games["season"]) * 100 + arr(games["week"]))
    return [{"control": "planted: home team's last-5 margin including this game", "market": "spread", "measure": "line", **a}]


# ------------------------------------------------------------------------------------------- props

def main_line(lines: pl.DataFrame, fair_at: pl.DataFrame) -> pl.DataFrame:
    """One consensus line per prop (the saved table also holds alternate lines): the one the most venues had priced before
    kickoff; among equals, the one whose no-vig chance is closest to even."""
    key = ["game_id", "player_id", "market"]
    x = lines.join(fair_at, on=[*key, "line"], how="left")
    x = x.with_columns(pl.col("venues").fill_null(0), (pl.col("p") - 0.5).abs().fill_null(1.0).alias("off"))
    return x.sort(*key, "venues", "off", "line", descending=[False, False, False, True, False, False], maintain_order=True) \
        .unique(key, keep="first", maintain_order=True).drop("venues", "p", "off")


def actual_expr(spec) -> pl.Expr:
    if isinstance(spec, tuple):
        return (pl.col(spec[0]).fill_null(0) + pl.col(spec[1]).fill_null(0)).cast(pl.Float64)
    return pl.col(spec).cast(pl.Float64)


def prop_rows(frame: pl.DataFrame, td: pl.DataFrame) -> pl.DataFrame:
    """One row per (game, player, market) for players who played: the over indicator minus the fair chance (P) and the
    actual minus the consensus line (L)."""
    lines = pl.read_parquet(f"{AUDIT}/lines.parquet").select("season", "week", "game_id", "player_id", "market", "line")
    kick = frame.select("game_id", "player_id", pl.col("kickoff").str.to_datetime("%Y-%m-%d %H:%M", time_zone="America/New_York")
                        .dt.convert_time_zone("UTC").alias("kickoff_utc"))
    q = pl.read_parquet(f"{AUDIT}/quotes.parquet").join(lines.drop("season", "week"), on=["game_id", "player_id", "market", "line"], how="inner")
    q = q.join(kick, on=["game_id", "player_id"], how="left").filter(pl.col("t").is_null() | (pl.col("t") < pl.col("kickoff_utc")))
    q = q.filter(pl.col("over") > 1, pl.col("under") > 1).sort("t", nulls_last=False, maintain_order=True)
    last = q.group_by("game_id", "player_id", "market", "line", "venue").agg(pl.col("over").last(), pl.col("under").last())
    fair_at = last.with_columns(((1 / pl.col("over")) / (1 / pl.col("over") + 1 / pl.col("under"))).alias("p")) \
        .group_by("game_id", "player_id", "market", "line").agg(pl.col("p").median(), pl.len().alias("venues"))
    act = pl.concat([frame.filter(pl.col("played")).select("game_id", "player_id", pl.lit(m).alias("market"), actual_expr(s).alias("actual"))
                     for m, s in ACTUAL.items()])
    yes = td.select("season", "week", "game_id", "player_id", pl.lit("tds").alias("market"), pl.lit(0.5).alias("line"))
    lines = pl.concat([main_line(lines.filter(pl.col("market") != "tds"), fair_at), yes], how="vertical_relaxed")
    fair = pl.concat([fair_at.filter(pl.col("market") != "tds"),
                      td.select("game_id", "player_id", pl.lit("tds").alias("market"), pl.lit(0.5).alias("line"), "p",
                                pl.col("venues").cast(fair_at.schema["venues"]))], how="diagonal_relaxed")
    x = lines.join(act, on=["game_id", "player_id", "market"], how="inner").join(fair, on=["game_id", "player_id", "market", "line"], how="left")
    x = x.filter(pl.col("actual").is_not_null(), pl.col("actual") != pl.col("line"))
    return x.with_columns(((pl.col("actual") > pl.col("line")).cast(pl.Float64) - pl.col("p")).alias("P"),
                          pl.when(~pl.col("market").is_in(list(NO_L))).then(pl.col("actual") - pl.col("line")).alias("L")) \
        .sort("market", "season", "week", "game_id", "player_id")


def prop_tests(rows: pl.DataFrame, inputs: pl.DataFrame) -> list[dict]:
    cols, out = numeric(inputs), []
    joined = rows.join(inputs.drop("season", "week"), on=["game_id", "player_id"], how="left", maintain_order="left")
    assert joined.height == rows.height
    for (market,), part in joined.group_by("market", maintain_order=True):
        _, cluster = np.unique(part["game_id"].to_numpy(), return_inverse=True)
        miss = {m: arr(part[m]) for m in (("P",) if market in NO_L else ("P", "L"))}
        season = part["season"].to_numpy()
        for col in cols:
            x = arr(part[col])
            used = np.isfinite(x)
            for measure, r in miss.items():
                a = C.association(x, r, cluster)
                out.append({"family": "prop", "input": col, "market": market, "measure": measure, "tested": a is not None,
                            "first": int(season[used].min()) if used.any() else None,
                            "last": int(season[used].max()) if used.any() else None, **(a or {})})
    return out


def prop_planted(rows: pl.DataFrame, frame: pl.DataFrame) -> list[dict]:
    """A leak put in on purpose: the player's average of the market's own stat over 5 games INCLUDING this one."""
    out = []
    played = frame.filter(pl.col("played")).sort("player_id", "season", "week")
    for market, spec in ACTUAL.items():
        x = played.with_columns(actual_expr(spec).alias("v")).with_columns(
            pl.col("v").rolling_mean(5, min_samples=1).over("player_id").alias("leak")).select("game_id", "player_id", "leak")
        part = rows.filter(pl.col("market") == market).join(x, on=["game_id", "player_id"], how="left", maintain_order="left")
        _, cluster = np.unique(part["game_id"].to_numpy(), return_inverse=True)
        for measure in ("P",) if market in NO_L else ("P", "L"):
            a = C.association(arr(part["leak"]), arr(part[measure]), cluster)
            out.append({"control": "planted: last-5 average including this game", "market": market, "measure": measure, **(a or {"t": None})})
    return out


def main(d: str, g_b: str, qb: str, g_cd: str, props: str, extra: str, out_dir: str) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    frame = pl.read_parquet(f"{AUDIT}/frame.parquet")
    rows = prop_rows(frame, pl.read_parquet(f"{props}.td_yes"))
    more = pl.read_parquet(f"{extra}/prop_extra.parquet")
    inputs = pl.read_parquet(props).join(more.drop("season", "week"), on=["game_id", "player_id"], how="left", maintain_order="left")
    tests = game_tests(d, g_b, qb, g_cd, extra) + prop_tests(rows, inputs)
    t = pl.DataFrame(tests, infer_schema_length=None)
    parts = []
    for family in ("game", "prop"):
        f = t.filter(pl.col("family") == family)
        ran = f.filter(pl.col("tested"))
        ran = ran.with_columns(pl.Series("p_holm", C.holm_adjusted(ran["p"].to_numpy())), (pl.col("t").abs() >= C.FLAG_T).alias("flag"))
        parts += [ran, f.filter(~pl.col("tested"))]
    t = pl.concat(parts, how="diagonal_relaxed")
    t.write_parquet(out / "tests.parquet")
    flags = t.filter(pl.col("flag")).sort("family", "input", "market", "measure")
    ran = t.filter(pl.col("tested"))
    power = ran.group_by("family", "market", "measure").agg(pl.col("n").median(), pl.col("min_r").median().alias("median_min_r"),
                                                             pl.col("min_r").max().alias("max_min_r"), pl.len().alias("tests")) \
        .sort("family", "market", "measure")
    controls = game_planted(d) + prop_planted(rows, frame)
    never = t.group_by("family", "input").agg(pl.col("tested").any()).filter(~pl.col("tested")).sort("family", "input")
    summary = {"tests_run": {f: int(ran.filter(pl.col("family") == f).height) for f in ("game", "prop")},
               "inputs_tested": {f: int(ran.filter(pl.col("family") == f)["input"].n_unique()) for f in ("game", "prop")},
               "inputs_never_tested": never.select("family", "input").to_dicts(),
               "prop_rows": rows.group_by("market").agg(pl.len(), pl.col("venues").is_null().sum().alias("no_price")).sort("market").to_dicts(),
               "power": power.to_dicts(), "controls": controls,
               "flags": flags.select("family", "input", "market", "measure", "n", "r", "t", "p_holm", "first", "last").to_dicts()}
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    print("tests", summary["tests_run"], "inputs", summary["inputs_tested"], "flags", flags.height)


if __name__ == "__main__":
    main(*sys.argv[1:])
