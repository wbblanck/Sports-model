"""Multiple-test and exact-count arithmetic shared by every pre-registered test. Pure functions: no data, no I/O.

Holm step-down: sort the p-values, give the k-th smallest (k from 0) the level alpha / (m - k), reject while each
p-value is at or under its level, and stop at the first failure (every later one fails too)."""
from math import comb


def holm_levels(p: dict, alpha: float = 0.05, ok: dict | None = None, strict: bool = False) -> dict:
    """{name: (level, reject)} in Holm order. `ok[name] = False` adds a side condition (such as a minimum number of
    bets) that must also hold; failing it counts as a failure and stops the chain. `strict` uses p < level."""
    order = sorted(p, key=p.get)
    m, out, going = len(order), {}, True
    for k, name in enumerate(order):
        level = alpha / (m - k)
        passed = p[name] < level if strict else p[name] <= level
        going = going and passed and (ok is None or ok.get(name, True))
        out[name] = (level, going)
    return out


def holm(p: dict, alpha: float = 0.05) -> dict:
    """{name: reject} under Holm step-down."""
    return {n: r for n, (_, r) in holm_levels(p, alpha).items()}


def binom_upper(k: int, n: int, p: float = 0.5) -> float:
    """Exact P(X >= k) for X ~ Binomial(n, p). Integer arithmetic when p = 0.5, so it is exact at any n."""
    if k <= 0:
        return 1.0
    if k > n:
        return 0.0
    if p == 0.5:
        return sum(comb(n, i) for i in range(k, n + 1)) / 2 ** n
    return float(sum(comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1)))


def sign_test_upper(wins: int, losses: int) -> float:
    """One-sided exact sign test p-value: P(at least `wins` wins in wins + losses fair trials). Pushes are dropped
    before calling this, not counted for either side."""
    return binom_upper(wins, wins + losses, 0.5)
