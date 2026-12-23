"""How a chance at one line moves to a nearby line (docs/edge_audit/methodology_v1.md, "Better number"). Fitted on 2019-2022 only: before every priced season.
Counts follow a negative binomial around their mean, with the spread seen at that level; yards follow the outcomes, as a share of the forecast, of the
player-games whose forecast was most like the one in question."""
from __future__ import annotations

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.stats import nbinom

COUNTS = {"rec", "rush_att", "pass_att", "pass_cmp", "pass_td", "pass_int", "tds"}


class Shape:
    def __init__(self, market: str, mean: np.ndarray, y: np.ndarray):
        ok = np.isfinite(mean) & np.isfinite(y) & (mean > 0)
        self.market, mean, y = market, mean[ok], y[ok]
        self.grid = np.geomspace(max(np.quantile(mean, 0.01), 0.05), np.quantile(mean, 0.999) * 1.6, 160)
        self.table: dict = {}
        if market in COUNTS:
            # the forecast is moved to the outcomes' average, so the size measures spread and not a level miss
            mean = mean * y.mean() / mean.mean()
            node = np.geomspace(np.quantile(mean, 0.05), np.quantile(mean, 0.99), 8)
            size = []
            for c in node:                                               # the spread near each level: a starter's attempts vary less than all passers'
                w = np.exp(-0.5 * (np.log(mean / c) / 0.25) ** 2)
                w, v, mu = w[w > 0.01], y[w > 0.01], mean[w > 0.01]
                f = lambda a: -(w * nbinom.logpmf(v, np.exp(a), np.exp(a) / (np.exp(a) + mu))).sum()  # noqa: B023, E731
                size.append(minimize_scalar(f, bounds=(-1, 7), method="bounded").x)
            self.size = np.exp(np.interp(np.log(self.grid), np.log(node), size))
        else:
            self.size, self.ratio, self.logm = None, y / mean, np.log(mean)

    def over(self, line: float) -> np.ndarray:
        """Chance of passing `line` at each mean of the grid (rising)."""
        if line not in self.table:
            if self.size is not None:
                p = nbinom.sf(np.floor(line), self.size, self.size / (self.size + self.grid))
            else:
                w = np.exp(-0.5 * ((np.log(self.grid)[:, None] - self.logm[None]) / 0.25) ** 2)
                p = (w * (self.ratio[None] * self.grid[:, None] > line)).sum(1) / w.sum(1)
            self.table[line] = np.maximum.accumulate(np.clip(p, 1e-6, 1 - 1e-6) + 1e-9 * np.arange(len(p)))
        return self.table[line]

    def move(self, line0: float, p0: float, line1: float) -> float:
        g = np.interp(p0, self.over(line0), np.log(self.grid))
        return float(np.interp(g, np.log(self.grid), self.over(line1)))


def fit(frames: dict) -> dict:
    """{market: (mean, y)} -> {market: Shape}"""
    return {m: Shape(m, np.asarray(a, float), np.asarray(b, float)) for m, (a, b) in frames.items()}
