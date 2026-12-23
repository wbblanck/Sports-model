"""The edge audit's arithmetic (docs/edge_audit/methodology_v1.md): fair prices from other books, the two edges, the four groups,
settlement and statistics. Pure functions: no files, no network. Odds are decimal; a break-even chance is 1 / odds."""
from __future__ import annotations

import numpy as np
import polars as pl
from scipy.stats import t as student

METHODS = ("proportional", "additive", "power", "shin")
PROP = ["season", "week", "game_id", "player_id", "market"]
STAKE = 5.0


# ------------------------------------------------------------------------------------------------ fair prices

def fair_first(a, b) -> np.ndarray:
    """Fair chance of the first side from the two sides' break-even chances: [4 methods, n], in the order of METHODS. On two-way prices additive and
    Shin are the same number when a + b >= 1; under 1 there is no cut to explain and Shin divides like proportional."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    prop = a / (a + b)
    add = np.clip(a - (a + b - 1) / 2, 1e-6, 1 - 1e-6)
    lo, hi = np.full(a.shape, 0.01), np.full(a.shape, 100.0)
    for _ in range(60):                                            # a^k + b^k = 1, falling in k
        k = (lo + hi) / 2
        up = a ** k + b ** k > 1
        lo, hi = np.where(up, k, lo), np.where(up, hi, k)
    return np.stack([prop, add, a ** ((lo + hi) / 2), np.where(a + b >= 1, add, prop)])


def screen(q: pl.DataFrame, lo: float = 0.35, hi: float = 0.65, hold: tuple = (-0.02, 0.10)) -> pl.DataFrame:
    """Two-sided quotes with a believable house cut and a chance near even (the repo's junk-quote screen)."""
    a, b = 1 / pl.col("over"), 1 / pl.col("under")
    return q.filter((a + b - 1).is_between(*hold, closed="left"), (a / (a + b)).is_between(lo, hi), pl.col("line") % 1 == 0.5)


def one_moment(q: pl.DataFrame, minutes: float = 15.0, first: bool = False) -> pl.DataFrame:
    """Stamped quotes -> the quotes of one moment per prop: the latest time at which three or more venues had priced one same line in the last
    `minutes`; if there is none, the latest with two; each venue's newest quote per line in that window. first: the earliest moment with two instead."""
    out = []
    for _, d in q.group_by(PROP):
        t = d["t"].dt.epoch("s").to_numpy()
        order = np.argsort(t, kind="stable")
        t, line, venue = t[order], d["line"].to_numpy()[order], d["venue"].to_numpy()[order]
        best = {}
        for i in (range(len(t)) if first else range(len(t) - 1, -1, -1)):
            if i + 1 < len(t) and t[i + 1] == t[i]:
                continue
            j = np.searchsorted(t, t[i] - 60 * minutes)
            if i + 1 - j < 2:
                continue
            count = {}
            for ln, v in zip(line[j:i + 1], venue[j:i + 1]):
                count.setdefault(ln, set()).add(v)
            n = max(len(v) for v in count.values())
            if n >= 2 and min(n, 3) not in best:
                best[min(n, 3)] = (j, i)
            if 3 in best or (first and best):
                break
        if best:
            j, i = best[max(best)]
            out.append(d[order[j:i + 1]].sort("t").unique(["venue", "line"], keep="last", maintain_order=True))
    return pl.concat(out) if out else q.clear()


def offers(q: pl.DataFrame, shape=None, reach: float = 0.25) -> pl.DataFrame:
    """One row per venue, line and side of each prop, with the break-even chance `be`, and from the OTHER venues only:
      n_ind, fair_<method>, edge (fair minus break-even, the smallest of the four methods): venues on the same line;
      nx, edge_x, fair_x: every other venue, its nearest line within `reach` of this one moved to it by `shape(market, line0, p0, line1)`;
      next_gap: how much more this price pays than the next best on the same line and side (relative payout); nan if it is the only one."""
    q = q.unique([*PROP, "venue", "line"], keep="first", maintain_order=True).sort(*PROP, "line", "venue")
    a, b = 1 / q["over"].to_numpy(), 1 / q["under"].to_numpy()
    F = fair_first(a, b)
    q = q.with_columns([pl.Series(f"f_{m}", F[i]) for i, m in enumerate(METHODS)])
    g = [*PROP, "line"]
    q = q.with_columns(pl.len().over(g).alias("_n"), *[pl.col(f"f_{m}").sum().over(g).alias(f"s_{m}") for m in METHODS])
    n = q["_n"].to_numpy() - 1
    with np.errstate(divide="ignore", invalid="ignore"):
        loo = np.stack([np.where(n > 0, (q[f"s_{m}"].to_numpy() - q[f"f_{m}"].to_numpy()) / n, np.nan) for m in METHODS])
    nx, fx = np.zeros(q.height, int), np.full(q.height, np.nan)
    if shape is not None:
        lines, venues, fairs, market = q["line"].to_numpy(), q["venue"].to_numpy(), F[0], q["market"].to_numpy()
        start = np.flatnonzero(np.r_[True, (q.select(pl.struct(PROP).rle_id())[:, 0].to_numpy()[1:] != q.select(pl.struct(PROP).rle_id())[:, 0].to_numpy()[:-1])])
        for s, e in zip(start, np.r_[start[1:], q.height]):
            for i in range(s, e):
                got = {}
                for j in range(s, e):
                    if venues[j] != venues[i]:
                        d = abs(lines[j] - lines[i])
                        if d <= max(1.0, reach * lines[i]) and (venues[j] not in got or d < got[venues[j]][0]):
                            got[venues[j]] = (d, j)
                if got:
                    p = [fairs[j] if d == 0 else shape(market[i], lines[j], fairs[j], lines[i]) for d, j in got.values()]
                    nx[i], fx[i] = len(p), float(np.mean(p))
    rows = []
    for side, be, sign in (("over", a, 1), ("under", b, 0)):
        f = loo if sign else 1 - loo
        rows.append(q.select(*PROP, "line", "venue").with_columns(
            pl.lit(side).alias("side"), pl.Series("be", be), pl.Series("n_ind", n), *[pl.Series(f"fair_{m}", f[i]) for i, m in enumerate(METHODS)],
            pl.Series("edge", (f - be).min(0)), pl.Series("nx", nx), pl.Series("fair_x", fx if sign else 1 - fx),
            pl.Series("edge_x", (fx if sign else 1 - fx) - be)))
    d = pl.concat(rows).with_columns(pl.col("edge", "edge_x", "fair_x", *[f"fair_{m}" for m in METHODS]).fill_nan(None))   # nan > 0 is true in polars
    k = [*PROP, "line", "side"]
    d = d.with_columns(pl.col("be").rank("ordinal").over(k).alias("_r"), pl.col("be").sort().slice(1, 1).first().over(k).alias("_second"))
    return d.with_columns(pl.when(pl.col("_r") == 1).then(pl.col("_second") / pl.col("be") - 1).alias("next_gap")).drop("_r", "_second")


# ------------------------------------------------------------------------------------------------ the four groups

GROUPS = ("BOTH", "PRICE ONLY", "MODEL ONLY", "NEITHER")


def coin(d: pl.DataFrame) -> pl.Series:
    """A side per prop that knows nothing: the parity of a hash of its key."""
    import hashlib
    keys = d.select(pl.concat_str([pl.col(c).cast(pl.Utf8) for c in ("game_id", "player_id", "market")], separator="|"))[:, 0]
    seen: dict = {}
    for k in keys.unique():
        seen[k] = "over" if hashlib.sha256(k.encode()).digest()[0] % 2 else "under"
    return keys.replace_strict(seen)


def pick(o: pl.DataFrame, group: str, price: float = 0.0, model: float = 0.0, edge: str = "edge") -> pl.DataFrame:
    """At most one bet per player, stat and game. o: offers with `p`, the model's chance of the side (null if it has none).
    BOTH and PRICE ONLY take the offer with the largest price edge, MODEL ONLY the largest model edge, NEITHER a coin's side of the line most venues
    post, at its best price. Ties: more venues, then line, venue and side in alphabetical order."""
    o = o.with_columns((pl.col("p") - pl.col("be")).alias("m_edge"))
    if group == "BOTH":
        d, by = o.filter(pl.col(edge) > price, pl.col("m_edge") > model), edge
    elif group == "PRICE ONLY":
        d, by = o.filter(pl.col(edge) > price), edge
    elif group == "MODEL ONLY":
        d, by = o.filter(pl.col("m_edge") > model), "m_edge"
    elif group == "NEITHER":
        d = o.filter(pl.Series(coin(o)) == pl.col("side"))
        d = d.sort([*PROP, "n_ind", "line", "be", "venue"], descending=[False] * 5 + [True, False, False, False])
        return d.unique(PROP, keep="first", maintain_order=True)
    else:
        raise ValueError(group)
    return d.sort([*PROP, by, "n_ind", "line", "venue", "side"], descending=[False] * 5 + [True, True, False, False, False]).unique(PROP, keep="first", maintain_order=True)


# ------------------------------------------------------------------------------------------------ settlement and money

def settle(d: pl.DataFrame, results: pl.DataFrame) -> pl.DataFrame:
    """Adds y, result (win, loss, push, void) and profit per unit staked. results: game_id, player_id, market, y (absent = did not play = void)."""
    d = d.join(results.select("game_id", "player_id", "market", "y"), on=["game_id", "player_id", "market"], how="left", maintain_order="left")
    over = pl.col("y") > pl.col("line")
    won = pl.when(pl.col("side") == "over").then(over).otherwise(pl.col("y") < pl.col("line"))
    res = pl.when(pl.col("y").is_null()).then(pl.lit("void")).when(pl.col("y") == pl.col("line")).then(pl.lit("push")).when(won).then(pl.lit("win")).otherwise(pl.lit("loss"))
    d = d.with_columns(res.alias("result"))
    return d.with_columns(pl.when(pl.col("result") == "win").then(1 / pl.col("be") - 1).when(pl.col("result") == "loss").then(-1.0).otherwise(0.0).alias("profit"))


def american(be: float) -> float:
    dec = 1 / be
    return 100 * (dec - 1) if dec >= 2 else -100 / (dec - 1)


def cluster_t(profit: np.ndarray, week: np.ndarray) -> dict:
    """Mean profit per unit, its week-clustered standard error, a one-sided p (above zero) and a 95% interval, t with weeks - 1 degrees of freedom."""
    n = len(profit)
    wk, at = np.unique(week, return_inverse=True)
    G, mean = len(wk), float(np.mean(profit)) if n else float("nan")
    if G < 2:
        return {"roi": mean, "se": float("nan"), "p": float("nan"), "lo": float("nan"), "hi": float("nan"), "weeks": G}
    s = np.bincount(at, weights=profit - mean)
    se = float(np.sqrt(G / (G - 1) * (s ** 2).sum()) / n)
    if se == 0:
        return {"roi": mean, "se": 0.0, "p": float("nan"), "lo": float("nan"), "hi": float("nan"), "weeks": G}
    q = student.ppf(0.975, G - 1)
    return {"roi": mean, "se": se, "p": float(student.sf(mean / se, G - 1)), "lo": mean - q * se, "hi": mean + q * se, "weeks": G}


def bootstrap(profit: np.ndarray, week: np.ndarray, draws: int = 10_000, seed: int = 0) -> tuple[float, float]:
    """95% percentile interval, whole weeks resampled together."""
    wk, at = np.unique(week, return_inverse=True)
    if len(wk) < 2:
        return float("nan"), float("nan")
    s, n = np.bincount(at, weights=profit), np.bincount(at)
    w = np.random.default_rng(seed).multinomial(len(wk), np.full(len(wk), 1 / len(wk)), size=draws)
    r = (w @ s) / np.maximum(w @ n, 1)
    lo, hi = np.quantile(r, [0.025, 0.975])
    return float(lo), float(hi)


def summary(b: pl.DataFrame, boot: bool = True) -> dict:
    """The report line of a set of settled bets. Voids are counted and leave the stake; pushes stay in the stake and return it."""
    void = int((b["result"] == "void").sum())
    b = b.filter(pl.col("result") != "void")
    n = b.height
    out = {"bets": n, "wins": int((b["result"] == "win").sum()), "losses": int((b["result"] == "loss").sum()), "pushes": int((b["result"] == "push").sum()), "voids": void}
    if not n:
        return out
    profit, week = b["profit"].to_numpy(), (b["season"] * 100 + b["week"]).to_numpy()
    c = cluster_t(profit, week)
    dec = 1 - out["pushes"] / n
    m = b["p"].cast(pl.Float64) if "p" in b.columns else pl.Series([None] * n, dtype=pl.Float64)
    ok = m.is_not_null()
    out.update({"win_pct": out["wins"] / max(out["wins"] + out["losses"], 1), "break_even": float(b["be"].mean()), "avg_odds": american(float(b["be"].mean())),
                "price_edge": _mean(b["edge"]), "model_edge": _mean((m - b["be"]).filter(ok)), "ev_market": _mean((b["fair_proportional"] + b["fair_additive"] + b["fair_power"] + b["fair_shin"]) / 4 / b["be"] - 1),
                "ev_model": _mean((m / b["be"] - 1).filter(ok)), "units": float(profit.sum()), "roi": c["roi"], "wagered_usd": STAKE * n, "net_usd": STAKE * float(profit.sum()),
                "returned_usd": STAKE * (n + float(profit.sum())), "p": c["p"], "lo": c["lo"], "hi": c["hi"], "se": c["se"], "weeks": c["weeks"], "avg_books": _mean(b["n_ind"].cast(pl.Float64)), "_dec": dec})
    out.pop("_dec")
    if boot:
        out["boot_lo"], out["boot_hi"] = bootstrap(profit, week)
    return out


def _mean(s: pl.Series) -> float | None:
    s = s.drop_nulls().drop_nans() if s.dtype.is_float() else s.drop_nulls()
    return float(s.mean()) if len(s) else None


def contrast(profit: np.ndarray, liked: np.ndarray, week: np.ndarray) -> dict:
    """Among good prices: profit per unit where the model likes the side minus where it does not, week-clustered."""
    a, b = int(liked.sum()), int((~liked).sum())
    wk, at = np.unique(week, return_inverse=True)
    if min(a, b) < 2 or len(wk) < 3:
        return {"liked": a, "not_liked": b}
    ma, mb = profit[liked].mean(), profit[~liked].mean()
    u = np.where(liked, (profit - ma) / a, -(profit - mb) / b)
    s, G = np.bincount(at, weights=u), len(wk)
    se = float(np.sqrt(G / (G - 1) * (s ** 2).sum()))
    d, q = float(ma - mb), student.ppf(0.975, G - 1)
    return {"liked": a, "not_liked": b, "roi_liked": float(ma), "roi_not": float(mb), "diff": d, "se": se, "p": float(student.sf(d / se, G - 1)) if se > 0 else float("nan"), "lo": d - q * se, "hi": d + q * se}


# ------------------------------------------------------------------------------------------------ many tests

def holm(p: dict) -> dict:
    out, top, m = {}, 0.0, len(p)
    for i, k in enumerate(sorted(p, key=p.get)):
        top = max(top, min(1.0, (m - i) * p[k]))
        out[k] = top
    return out


def bh(p: dict) -> dict:
    """Benjamini-Hochberg adjusted p (false discovery rate)."""
    ks, out, low = sorted(p, key=p.get, reverse=True), {}, 1.0
    m = len(p)
    for i, k in enumerate(ks):
        low = min(low, p[k] * m / (m - i))
        out[k] = low
    return out


# ------------------------------------------------------------------------------------------------ the locked labels

CANT = "CAN'T TELL — INSUFFICIENT EVIDENCE"
MIN_BETS, MIN_WEEKS = 100, 10


def label(b: pl.DataFrame) -> str:
    """The label of a set of settled bets by the locked rules. 'Validated candidate' cannot come from past games and is never returned."""
    b = b.filter(pl.col("result") != "void")
    week = (b["season"] * 100 + b["week"]).to_numpy()
    if b.height < MIN_BETS or len(np.unique(week)) < MIN_WEEKS:
        return CANT
    profit = b["profit"].to_numpy()
    c = cluster_t(profit, week)
    if c["hi"] < 0:
        return "Negative evidence"
    if c["roi"] > 0 and c["p"] <= 0.10 and robust(b):
        return "Promising"
    return "Inconclusive"


def promising_many(profit: np.ndarray, week: np.ndarray, market: np.ndarray, season: np.ndarray) -> np.ndarray:
    """For each row of profit [runs, bets]: would `label` say Promising? The same rules as label and robust, for the luck check."""
    R, n = profit.shape
    wk, at = np.unique(week, return_inverse=True)
    G = len(wk)
    if n < MIN_BETS or G < MIN_WEEKS:
        return np.zeros(R, bool)
    total = profit.sum(1)
    by = lambda key: (lambda u, i: np.stack([profit[:, i == k].sum(1) for k in range(len(u))], 1))(*np.unique(key, return_inverse=True))  # noqa: E731
    count = np.bincount(at)
    s = by(week) - total[:, None] / n * count
    se = np.sqrt(G / (G - 1) * (s ** 2).sum(1)) / n
    ok = (total > 0) & (total / n >= student.ppf(0.90, G - 1) * se)
    ok &= total - np.partition(profit, n - 5, axis=1)[:, -5:].sum(1) > 0
    m = by(market)
    if m.shape[1] > 1:
        ok &= total - m.max(1) > 0
    big = np.bincount(np.unique(season, return_inverse=True)[1]) >= 30
    seasons = by(season)[:, big]
    return ok & ((seasons <= 0).sum(1) <= (1 if seasons.shape[1] > 1 else 0))


def robust(b: pl.DataFrame) -> bool:
    """Still ahead without its five biggest wins, without its best market, and in every season with 30+ bets but at most one."""
    profit = b["profit"].to_numpy()
    if np.sort(profit)[:-5].sum() <= 0:
        return False
    by = b.group_by("market").agg(pl.col("profit").sum())
    if by.height > 1 and profit.sum() - float(by["profit"].max()) <= 0:
        return False
    s = b.group_by("season").agg(pl.len(), pl.col("profit").mean()).filter(pl.col("len") >= 30)
    return int((s["profit"] <= 0).sum()) <= (1 if s.height > 1 else 0)
