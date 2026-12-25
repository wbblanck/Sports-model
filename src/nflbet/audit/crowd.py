"""How many models agree with a prop side, and what happened to it (docs/crowd_forward_rules.md): the count, the two lists, the judgement.
Pure functions: no files, no network. Prices, moments, closes and grades are nflbet.audit.forward's and nflbet.audit.core's."""
from __future__ import annotations

import datetime as dt

import polars as pl

from nflbet.audit import core as C
from nflbet.audit import forward as FW

MIN_MODELS = 30
KEY = ["market", "game_id", "player_id", "line"]
FAR = (0.25, 0.75)                                 # a line where every model is outside these is stored as one word: no screened price needs a chance beyond them
LISTS = ("good", "any")                            # a good price, whatever the models say; every prop, on the side most models like
BANDS = {"most": "Two thirds or more", "half": "Half to two thirds", "few": "Under half"}
SCALE = 1000


def pack(d: pl.DataFrame) -> pl.DataFrame:
    """One row a line, one column a model with its chance of the over in thousandths. d: KEY, model, p. `every` is "over" or "under" where all models are on
    one far side; their chances are then left empty, and `models` still says how many there are."""
    w = d.with_columns((pl.col("p") * SCALE).round(0).cast(pl.UInt16)).pivot(on="model", index=KEY, values="p", aggregate_function=None)
    ms = sorted(c for c in w.columns if c not in KEY)
    w = w.with_columns(pl.sum_horizontal(pl.col(m).is_not_null() for m in ms).cast(pl.UInt32).alias("models")).filter(pl.col("models") >= MIN_MODELS)
    w = w.with_columns(pl.when(pl.max_horizontal(ms) < FAR[0] * SCALE).then(pl.lit("under")).when(pl.min_horizontal(ms) > FAR[1] * SCALE).then(pl.lit("over")).alias("every"))
    return w.select(*KEY, "models", "every", *[pl.when(pl.col("every").is_null()).then(pl.col(m)).alias(m) for m in ms]).sort(KEY)


def likes(o: pl.DataFrame, chances: pl.DataFrame) -> pl.DataFrame:
    """Adds `models` (how many have a chance at this exact line) and `likes` (how many give the side a better chance than its price needs). o: KEY, side, be."""
    ms = [c for c in chances.columns if c not in (*KEY, "models", "every")]
    o = o.join(chances, on=KEY, how="left", maintain_order="left")
    assert o.filter(pl.col("every").is_not_null(), ~pl.col("be").is_between(*FAR)).height == 0, "a price needs a chance beyond the stored range"
    over, need = pl.col("side") == "over", pl.col("be") * SCALE
    n = pl.sum_horizontal(pl.when(over).then(pl.col(m) > need).otherwise(SCALE - pl.col(m).cast(pl.Int32) > need).fill_null(False).cast(pl.UInt32) for m in ms)
    return o.with_columns(pl.when(pl.col("every").is_null()).then(n).when(pl.col("every") == pl.col("side")).then(pl.col("models")).otherwise(0).alias("likes")).with_columns(
        pl.when(pl.col("models").is_not_null()).then(pl.col("likes")).cast(pl.UInt32).alias("likes")).drop(*ms, "every")


def band(models: pl.Expr = pl.col("models"), n: pl.Expr = pl.col("likes")) -> pl.Expr:
    m, n = models.cast(pl.Int64), n.cast(pl.Int64)
    return pl.when(3 * n >= 2 * m).then(pl.lit("most")).when(2 * n >= m).then(pl.lit("half")).otherwise(pl.lit("few"))


def with_counts(o: pl.DataFrame, saved: list[tuple[dt.datetime, pl.DataFrame]]) -> pl.DataFrame:
    """The counts of the newest forecast of the game saved before the moment, and its time."""
    at = pl.DataFrame([(g, t) for t, f in saved for g in f["game_id"].unique()], schema={"game_id": pl.Utf8, "forecast_utc": pl.Datetime("us", "UTC")}, orient="row")
    j = o.select("game_id", "moment").unique().join(at, on="game_id").filter(pl.col("forecast_utc") < pl.col("moment")).group_by("game_id", "moment").agg(pl.col("forecast_utc").max())
    o = o.join(j, on=["game_id", "moment"], how="inner")
    parts = [likes(d, f) for t, f in saved if (d := o.filter(pl.col("forecast_utc") == t)).height]
    return pl.concat(parts).filter(pl.col("models").is_not_null()) if parts else o.with_columns(pl.lit(None, dtype=pl.UInt32).alias("models"), pl.lit(None, dtype=pl.UInt32).alias("likes")).clear()


def bets(o: pl.DataFrame) -> pl.DataFrame:
    """At most one side per list, player, stat and game. good: the first moment with a price better than the fair price of two or more other venues, at the largest
    price edge, chosen without looking at the models. any: the first moment two venues price one line, the side the largest share of models likes."""
    o = o.filter(~pl.col("venue").is_in(FW.NOT_BETTABLE)).with_columns((pl.col("likes") / pl.col("models")).alias("p"))
    first = pl.col("moment") == pl.col("moment").min().over(C.PROP)
    good = C.pick(o.filter(pl.col("n_ind") >= 2, pl.col("edge") > 0).filter(first), "PRICE ONLY")
    some = o.filter(pl.col("n_ind") >= 1).filter(first).sort([*C.PROP, "p", "be", "n_ind", "line", "venue", "side"], descending=[False] * 5 + [True, False, True, False, False, False]).unique(C.PROP, keep="first", maintain_order=True)
    keep = ["rule", *C.PROP, "line", "side", "venue", "moment", "forecast_utc", "be", "n_ind", *FW.FAIR4, "edge", "models", "likes", "p", "band"]
    return pl.concat([d.with_columns(pl.lit(n).alias("rule"), band().alias("band")).select(keep) for n, d in (("good", good), ("any", some))]).sort("season", "week", "game_id", "player_id", "market", "rule")


def judged(b: pl.DataFrame) -> dict:
    """The two questions, both on good prices and closing-line value. T1: is it above zero where two thirds or more agree? T2: is it higher there than on the rest?
    Holm over the two, one-sided, whole weeks. T1 also needs a return above zero, T2 a higher return than the rest."""
    g = b.filter(pl.col("rule") == "good", pl.col("result").is_in(["win", "loss", "push"]))
    most = g.filter(pl.col("band") == "most")
    rest, c = g.filter(pl.col("band") != "most"), g.filter(pl.col("clv").is_not_null())
    weeks = lambda d: d.select(pl.struct("season", "week").n_unique()).item()  # noqa: E731
    a, z = c.filter(pl.col("band") == "most"), c.filter(pl.col("band") != "most")
    ok1 = a.height >= C.MIN_BETS and weeks(a) >= C.MIN_WEEKS
    ok2 = ok1 and z.height >= C.MIN_BETS and weeks(z) >= C.MIN_WEEKS
    wk = lambda d: (d["season"] * 100 + d["week"]).to_numpy()  # noqa: E731
    t1 = C.cluster_t(a["clv"].to_numpy(), wk(a)) if ok1 else {}
    t2 = C.contrast(c["clv"].to_numpy(), (c["band"] == "most").to_numpy(), wk(c)) if ok2 else {}
    h = C.holm({"T1": t1.get("p", 1.0), "T2": t2.get("p", 1.0)})
    roi = lambda d: float(d["profit"].mean()) if d.height else 0.0  # noqa: E731
    say = lambda ok, p, more: "CAN'T TELL" if not ok else "PASS" if p <= 0.05 and more else "FAIL"  # noqa: E731
    return {"T1": {"holm": h["T1"], "verdict": say(ok1, h["T1"], roi(most) > 0), "clv": t1, "return": roi(most)},
            "T2": {"holm": h["T2"], "verdict": say(ok2, h["T2"], roi(most) > roi(rest)), "clv": t2, "return": roi(most) - roi(rest)}}
