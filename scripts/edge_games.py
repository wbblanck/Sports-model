"""The edge audit on spreads and totals: offers, model chances and strategies (docs/edge_audit/methodology_v1.md). `scripts/edge_run.py` runs them.

    python scripts/edge_games.py frame <schedules.parquet>    -> data/cache/edge_audit/offers_games.parquet and chances for every model
    python scripts/edge_games.py part2 <schedules.parquet>    -> chances_games_part2.parquet, the slow models, on the same offers

A model that gives a margin or a total becomes a chance through one fixed bell shape: normal around the forecast, times the key-number weights of
batch 5's margin model refitted on 1999-2013 closing lines (margins only), with the model's own spread of misses over ALL ITS EARLIER seasons
(200+ games; before that, the closing line's 1999-2013 spread). The chance is given that the bet does not push."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).parent))
from nflbet.ats import batch5 as B5, elo as E, tdfg as T  # noqa: E402
from nflbet.ats.rating import crosses_key  # noqa: E402
from nflbet.audit import core as C  # noqa: E402
from nflbet.config import ROOT  # noqa: E402

CACHE = ROOT / "data" / "cache" / "edge_audit"
M, TOT = B5.M, np.arange(0, 121)
MIN_GAMES = 200
NOT_BETTABLE = ("Pinnacle",)
MPH = 1.15078


def beats(pm: np.ndarray, support: np.ndarray, line: np.ndarray) -> np.ndarray:
    """P(outcome > line | outcome != line), one row of pm per line."""
    up, dn = (pm * (support[None] > line[:, None])).sum(1), (pm * (support[None] < line[:, None])).sum(1)
    return up / (up + dn)


def total_dist(mu: np.ndarray, sigma) -> np.ndarray:
    z = np.exp(-0.5 * ((TOT[None] - np.asarray(mu, float)[:, None]) / np.reshape(sigma, (-1, 1))) ** 2)
    return z / z.sum(1, keepdims=True)


class Mover:
    """Moves a fair chance from one number to a nearby one: finds the center at which the fixed 1999-2013 shape gives that chance, reads the shape at the
    other number. Used only for the secondary 'better number' fair price."""

    def __init__(self, k: dict, base_total: float):
        self.mu = {"spread": np.arange(-45, 45.01, 0.1), "total": np.arange(10, 90.01, 0.1)}
        self.pm = {"spread": B5.k1_dist(self.mu["spread"], k["sigma"], k["w"]), "total": total_dist(self.mu["total"], np.full(len(self.mu["total"]), base_total))}
        self.at: dict = {}

    def curve(self, market: str, line: float) -> np.ndarray:
        if (market, line) not in self.at:
            pm = self.pm[market]
            self.at[(market, line)] = beats(pm, M if market == "spread" else TOT, np.full(len(pm), line))
        return self.at[(market, line)]

    def __call__(self, market: str, l0: float, p0: float, l1: float) -> float:
        return float(np.interp(np.interp(p0, self.curve(market, l0), self.mu[market]), self.mu[market], self.curve(market, l1)))


def fixed_shape(sched: pl.DataFrame) -> tuple[dict, float]:
    old = sched.filter(pl.col("season").is_between(1999, 2013), pl.col("game_type") == "REG").drop_nulls(["spread_line", "result", "total_line", "total"])
    return B5.fit_k1(old["spread_line"].to_numpy(), old["result"].to_numpy()), float(np.sqrt(((old["total"] - old["total_line"]) ** 2).mean()))


def spreads_of_misses(f: pl.DataFrame, col: str, actual: str, base: float) -> dict:
    """{(model, season): standard deviation of the model's misses in earlier seasons}; `base` until it has 200 of them."""
    out = {}
    for (m,), d in f.drop_nulls([col, actual]).group_by(["model"]):
        e, s = (d[actual] - d[col]).to_numpy().astype(float), d["season"].to_numpy()
        for y in range(2014, 2027):
            past = e[s < y]
            out[(m, y)] = float(np.sqrt((past ** 2).mean())) if len(past) >= MIN_GAMES else base
    return out


def chances(offers: pl.DataFrame, sched: pl.DataFrame, models: str = "game_models.parquet") -> pl.DataFrame:
    """model, game_id, market, line, p (home side or over)."""
    k, base_total = fixed_shape(sched)
    print(f"1999-2013 closing lines: margin spread {k['sigma']:.2f}, weight on 3 {k['w'][3]:.2f}, on 7 {k['w'][7]:.2f}; total spread {base_total:.2f}")
    f = pl.read_parquet(CACHE / models).join(sched.select("game_id", "result", "total").rename({"total": "points"}), on="game_id", how="left")
    lines = offers.select("game_id", "season", "market", "line").unique().sort("game_id", "market", "line")
    out = []
    for market, col, actual, base in (("spread", "margin", "result", k["sigma"]), ("total", "total", "points", base_total)):
        sd = spreads_of_misses(f, col, actual, base)
        d = lines.filter(pl.col("market") == market).join(f.select("model", "game_id", col).drop_nulls(), on="game_id")
        s = np.array([sd[(m, y)] for m, y in zip(d["model"], d["season"])])
        mu, ln, p = d[col].to_numpy(), d["line"].to_numpy(), np.empty(d.height)
        for i in range(0, d.height, 20_000):
            j = slice(i, i + 20_000)
            pm = np.concatenate([B5.k1_dist(mu[j][s[j] == v], v, k["w"]) for v in np.unique(s[j])]) if market == "spread" else total_dist(mu[j], s[j])
            at = np.concatenate([np.flatnonzero(s[j] == v) for v in np.unique(s[j])]) if market == "spread" else np.arange(len(mu[j]))
            q = np.empty(len(at))
            q[at] = beats(pm, M if market == "spread" else TOT, ln[j][at])
            p[j] = q
        out.append(d.select("model", "game_id", "market", "line").with_columns(pl.Series("p", p), pl.Series("forecast", mu)))
    return pl.concat([*out, *([own_shapes(lines, sched)] if models == "game_models.parquet" else [])], how="diagonal")


def own_shapes(lines: pl.DataFrame, sched: pl.DataFrame) -> pl.DataFrame:
    """The three score models that carry their own distribution of margins, on Elo's gap: negative binomial scores, touchdowns and field goals, shared touchdowns."""
    J = lambda n: json.loads((ROOT / "data/backtests" / f"{n}.json").read_text())  # noqa: E731
    ek, k3, k5 = J("elo_constants"), J("batch3_constants"), J("batch5_constants")
    r = pl.read_parquet(CACHE / "game_ratings.parquet").filter(pl.col("model") == "elo").select("game_id", "d", "level")
    d = lines.filter(pl.col("market") == "spread").join(r, on="game_id")
    g = d.select("game_id", "d", "level").unique("game_id", maintain_order=True)
    dd, lv = g["d"].to_numpy(), g["level"].to_numpy()
    mh, ma = E.means(dd, lv, ek["b"])
    pm = {"score model: negative binomial": E.margin_dist(E.nb_pmf(mh, ek["theta"]), E.nb_pmf(ma, ek["theta"]))[1],
          "score model: touchdowns and field goals": E.margin_dist(*T.game_pmfs(dd, lv, k3))[1],
          "score model: shared touchdowns": np.concatenate([B5.s1_margin(dd[i:i + 200], lv[i:i + 200], k3, k5["s1"]["c0"]) for i in range(0, len(dd), 200)])}
    at = {x: i for i, x in enumerate(g["game_id"])}
    rows = [at[x] for x in d["game_id"]]
    n = next(iter(pm.values())).shape[1] // 2
    return pl.concat([d.select(pl.lit(name).alias("model"), "game_id", "market", "line").with_columns(
        pl.Series("p", beats(x[rows], np.arange(-n, n + 1), d["line"].to_numpy())), pl.Series("forecast", (x @ np.arange(-n, n + 1))[rows])) for name, x in pm.items()])


def results(sched: pl.DataFrame) -> pl.DataFrame:
    """Final margin (home minus away) and points of every finished game, for core.settle."""
    d = sched.drop_nulls(["result", "total"]).select("game_id", pl.lit("game").alias("player_id"), pl.col("result").cast(pl.Float64).alias("spread"), pl.col("total").cast(pl.Float64))
    return d.unpivot(on=["spread", "total"], index=["game_id", "player_id"], variable_name="market", value_name="y")


def facts(o: pl.DataFrame, sched: pl.DataFrame) -> pl.DataFrame:
    s = sched.select("game_id", "roof", "location", "home_rest", "away_rest", "div_game")
    w = pl.read_csv(ROOT / "data/weather/game_wind.csv").select("game_id", (pl.col("wind_kn")).alias("wind_kn"))
    x = pl.read_parquet("/tmp/mh_main/data/raw/nflverse_ext/game_weather.parquet").select("game_id", pl.col("weather").str.to_lowercase().str.contains("rain|snow|shower|sleet|drizzle").alias("wet"))
    asb = pl.read_csv(ROOT / "data/odds/asb_nfl_games.csv", infer_schema_length=None).select("game_id", pl.col("home_open").alias("open_spread"), pl.col("total_open").alias("open_total"))
    o = o.join(s, on="game_id", how="left").join(w, on="game_id", how="left").join(x.unique("game_id"), on="game_id", how="left").join(asb.unique("game_id"), on="game_id", how="left")
    return o.with_columns(pl.when(pl.col("market") == "spread").then(pl.col("open_spread")).otherwise(pl.col("open_total")).alias("open"))


def frame(path: str) -> None:
    sched = pl.read_parquet(path)
    q = pl.read_parquet(CACHE / "game_quotes.parquet").with_columns(pl.col("line").cast(pl.Float64))
    a, b = 1 / pl.col("over"), 1 / pl.col("under")
    q = q.filter((a + b - 1).is_between(-0.02, 0.10, closed="left"), (a / (a + b)).is_between(0.35, 0.65))
    o = facts(C.offers(q, Mover(*fixed_shape(sched)), reach=0.05), sched).with_columns((~pl.col("venue").is_in(NOT_BETTABLE)).alias("bettable"))
    o.write_parquet(CACHE / "offers_games.parquet")
    c = chances(o, sched)
    c.write_parquet(CACHE / "chances_games.parquet")
    two = o.filter(pl.col("n_ind") >= 1, pl.col("bettable"))
    print("offers", o.height, "| games with another book on the same number, by market:", two.group_by("market").agg(pl.col("game_id").n_unique()).rows(), "| models", c["model"].n_unique())
    print(two.group_by("season", "market").agg(pl.col("game_id").n_unique().alias("games"), pl.col("game_id").filter(pl.col("edge") > 0).n_unique().alias("with a price edge"),
          pl.col("game_id").filter(pl.col("edge_x") > 0).n_unique().alias("with a better-number edge")).sort("season", "market").write_csv())


over, under, spread, total = pl.col("side") == "over", pl.col("side") == "under", pl.col("market") == "spread", pl.col("market") == "total"
lean = pl.when(over).then(pl.col("forecast") - pl.col("line")).otherwise(pl.col("line") - pl.col("forecast"))     # points the model is past the line, for the side
moved = pl.when(over).then(pl.col("line") - pl.col("open")).otherwise(pl.col("open") - pl.col("line"))            # points the line moved toward the side since the open
outside = pl.col("roof").is_in(["outdoors", "open"]) & (pl.col("location") != "Neutral")
favorite = (over & (pl.col("line") > 0)) | (under & (pl.col("line") < 0))
dog = (over & (pl.col("line") < 0)) | (under & (pl.col("line") > 0))
STRATEGIES = {
    "All spreads": spread, "All totals": total,
    "Home sides": spread & over, "Road sides": spread & under, "Favorites": spread & favorite, "Underdogs": spread & dog,
    "Total overs": total & over, "Total unders": total & under,
    "Spread: model 1+ points past the line": spread & (lean >= 1), "Spread: model 1.5+ points past the line (T2, Elo, XGBoost, simulator rule)": spread & (lean >= 1.5),
    "Spread: model 2.5+ points past the line": spread & (lean >= 2.5), "Spread: model's side across 3 or 7 (K1's key-number rule at the close)": spread & pl.col("key"),
    "Spread: model 1+ points and across 3 or 7 (ATS Bet Now)": spread & (lean >= 1) & pl.col("key"),
    "Spread: line moved 1.5+ and the model agrees (ATS hybrid)": spread & (moved >= 1.5) & (lean > 0),
    "Spread: line moved 1+ toward the side": spread & (moved >= 1), "Spread: line moved 1+ away from the side": spread & (moved <= -1),
    "Total: line moved 1+ toward the side": total & (moved >= 1), "Total: line moved 1+ away from the side": total & (moved <= -1),
    "Total: model 1.5+ points past the line (simulator rule)": total & (lean >= 1.5), "Total: model 3+ points past the line": total & (lean >= 3),
    "Total unders, wind 8 to 15 knots": total & under & outside & pl.col("wind_kn").is_between(8, 15, closed="left"),
    "Total unders, wind 15+ mph (C1's wind half)": total & under & outside & (pl.col("wind_kn") * MPH >= 15),
    "Total unders, wind 15+ mph or rain or snow in the game report (stand-in for C1)": total & under & outside & ((pl.col("wind_kn") * MPH >= 15) | pl.col("wet")),
    "Spread, outlier price: 3%+ better than the other books": spread & (pl.col("next_gap") >= 0.03), "Total, outlier price: 3%+ better than the other books": total & (pl.col("next_gap") >= 0.03),
    "Spread, three or more other books": spread & (pl.col("n_ind") >= 3), "Total, three or more other books": total & (pl.col("n_ind") >= 3),
    "Spread, off-key numbers (not 3 or 7)": spread & ~pl.col("line").abs().is_in([3.0, 7.0]),
}
USES_MODEL = {k for k in STRATEGIES if "model" in k}


def with_model(o: pl.DataFrame, c: pl.DataFrame) -> pl.DataFrame:
    """Offers with one model's chance of the side, its forecast and the key-number flag."""
    d = o.join(c.select("game_id", "market", "line", "p", "forecast"), on=["game_id", "market", "line"], how="left", maintain_order="left")
    d = d.with_columns(pl.when(under).then(1 - pl.col("p")).otherwise(pl.col("p")).alias("p"))
    u = d.select("line", "forecast", "side", "market").unique()
    u = u.with_columns(pl.Series("key", [m == "spread" and f is not None and crosses_key(ln, f, s == "over") for ln, f, s, m in u.iter_rows()], dtype=pl.Boolean))
    return d.join(u, on=["line", "forecast", "side", "market"], how="left", nulls_equal=True, maintain_order="left")


if __name__ == "__main__":
    if sys.argv[1] == "frame":
        frame(sys.argv[2])
    else:
        chances(pl.read_parquet(CACHE / "offers_games.parquet"), pl.read_parquet(sys.argv[2]), "game_models_part2.parquet").write_parquet(CACHE / "chances_games_part2.parquet")
