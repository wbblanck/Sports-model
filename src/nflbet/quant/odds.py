"""Odds arithmetic shared by every record and backtest. American odds are floats (-110, +150); probabilities are the
cost of a share paying 1. Pure functions: no data, no I/O."""
import math

import numpy as np


def implied(a: float) -> float:
    """American odds -> implied probability including the vig, i.e. the break-even win rate for that price."""
    return -a / (-a + 100) if a < 0 else 100 / (a + 100)


def no_vig_over(over: float, under: float) -> float:
    """De-vigged P(over) from a two-sided American quote (multiplicative: each side's implied over their sum)."""
    io, iu = implied(over), implied(under)
    return io / (io + iu)


DEVIG = ("proportional", "additive", "power", "shin")


def devig_over(a: float, b: float, method: str = "proportional") -> float:
    """Fair P(over) from the two sides' costs a (over) and b (under), by one of the four house-cut methods in DEVIG. On a two-way price additive and
    Shin give the same number whenever a + b >= 1; below 1 there is no cut for Shin to explain, so it divides like proportional."""
    if method == "proportional":
        return a / (a + b)
    if method == "additive":
        return min(max(a - (a + b - 1) / 2, 1e-6), 1 - 1e-6)
    if method == "power":                       # a^k + b^k = 1
        k = _falling_root(lambda k: a ** k + b ** k - 1, 0.01, 100.0)
        return a ** k
    if method == "shin":
        t = a + b
        if t <= 1:
            return a / t

        def fair(z, q):
            return (math.sqrt(z * z + 4 * (1 - z) * q * q / t) - z) / (2 * (1 - z))
        return fair(_falling_root(lambda z: fair(z, a) + fair(z, b) - 1, 0.0, 0.5), a)
    raise ValueError(method)


def _falling_root(f, lo: float, hi: float) -> float:
    for _ in range(100):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) > 0 else (lo, mid)
    return (lo + hi) / 2


def american_from_prob(p: float) -> float:
    """Price as a probability -> American odds (not rounded)."""
    return -100 * p / (1 - p) if p >= 0.5 else 100 * (1 - p) / p


def american_to_decimal(a: float) -> float:
    return 1 + (a / 100 if a > 0 else 100 / -a)


def decimal_to_american(d: float) -> int | None:
    """Decimal odds -> American, rounded to whole points; None for prices at or below 1."""
    if d <= 1:
        return None
    return round((d - 1) * 100) if d >= 2 else round(-100 / (d - 1))


def profit(odds: np.ndarray, won: np.ndarray) -> np.ndarray:
    """Profit per 1 unit staked at American odds; won is 1 (win), 0 (loss) or nan (push -> 0)."""
    dec = np.where(odds > 0, 1 + odds / 100, 1 + 100 / -odds)
    return np.where(np.isnan(won), 0.0, np.where(won == 1, dec - 1, -1.0))
