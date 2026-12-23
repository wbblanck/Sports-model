"""What makers earned on Novig NFL props, from Novig's public trade files. Rules: docs/maker_preregistration.md, Part A."""
import numpy as np
import polars as pl

CLOSE_MIN = 30          # minutes before kickoff
CAP = 10.0              # contracts, the small-bettor weighting


def closes(tr: pl.DataFrame) -> pl.DataFrame:
    """Contract-weighted P(outcome) over the last 30 pregame minutes, per market and side. Both sides of a trade say the same
    thing (a maker's Under at 40c is an Over at 60c), so TAKER rows are turned into P(over) and used once."""
    t = tr.filter(pl.col("side") == "TAKER", pl.col("mins") <= CLOSE_MIN, pl.col("mins") > 0)
    p = pl.when(pl.col("held") == "Over").then(pl.col("price")).otherwise(1 - pl.col("price"))
    def vwap(who):
        return (p * pl.col("qty")).filter(who).sum() / pl.col("qty").filter(who).sum()
    over = pl.col("held") == "Over"
    both = over.any() & (~over).any()
    return t.group_by("marketId").agg(close_over=vwap(pl.lit(True)), close_qty=pl.col("qty").sum(),
                                      close_mid=pl.when(both).then((vwap(over) + vwap(~over)) / 2))


def prepare(tr: pl.DataFrame) -> pl.DataFrame:
    """tr: marketId, side, held (Over/Under), cost, qty, mins (minutes to kickoff), over (1/0, null = void or unknown).
    Returns pregame MAKER rows with profit per contract and, for trades before the closing window, the move to the close."""
    tr = tr.filter(pl.col("mins") > 0, pl.col("qty") > 0).with_columns(price=pl.col("cost") / pl.col("qty"))
    m = tr.filter(pl.col("side") == "MAKER").join(closes(tr), on="marketId", how="left")
    is_over = pl.col("held") == "Over"
    win = pl.when(is_over).then(pl.col("over")).otherwise(1 - pl.col("over"))
    close = pl.when(is_over).then(pl.col("close_over")).otherwise(1 - pl.col("close_over"))
    mid = pl.when(is_over).then(pl.col("close_mid")).otherwise(1 - pl.col("close_mid"))
    return m.with_columns(profit=win - pl.col("price"),
                          move_mid=pl.when(pl.col("mins") > CLOSE_MIN).then(mid - pl.col("price")),
                          move=pl.when(pl.col("mins") > CLOSE_MIN).then(close - pl.col("price")),
                          w_all=pl.col("qty"), w_small=pl.min_horizontal(pl.col("qty"), pl.lit(CAP)))


def summary(m: pl.DataFrame, value: str, weight: str, n=10_000, seed=0) -> dict | None:
    """Weighted mean of `value` in cents per contract, and per $100 staked, with 95% ranges from resampling games."""
    d = m.filter(pl.col(value).is_not_null())
    if d.is_empty():
        return None
    g = d.group_by("game_id").agg(num=(pl.col(value) * pl.col(weight)).sum(), w=pl.col(weight).sum(),
                                  stake=(pl.col("price") * pl.col(weight)).sum()).sort("game_id")
    num, w, stake = (g[c].to_numpy() for c in ("num", "w", "stake"))
    out = {"rows": d.height, "props": d["marketId"].n_unique(), "games": len(w), "contracts": float(d[weight].sum()),
           "cents": 100 * num.sum() / w.sum(), "per100": 100 * num.sum() / stake.sum()}
    if len(w) > 1:
        ix = np.random.default_rng(seed).integers(0, len(w), (n, len(w)))
        s = num[ix].sum(1)
        out["cents_ci"] = tuple(np.percentile(100 * s / w[ix].sum(1), [2.5, 97.5]))
        out["per100_ci"] = tuple(np.percentile(100 * s / stake[ix].sum(1), [2.5, 97.5]))
    return out
