"""Model probability against a price (docs/props_tabpfn_b12_price_preregistration.md): P(over) at a half-point line from a predictive
CDF or from simulated runs, the multiplicative de-vig, the pre-registered screens, log loss and the bet result at a price."""
from __future__ import annotations

import numpy as np

from nflbet.quant.odds import implied

CLIP = (0.001, 0.999)
SCREEN_P, SCREEN_HOLD = (0.35, 0.65), 0.10


def p_over_cdf(cdf_row: np.ndarray, line: float) -> float:
    """P(Y > line) for a half-point line from F[k] = P(Y <= k): 1 - F[floor(line)] (1 beyond the grid's end)."""
    k = int(np.floor(line))
    return float(1.0 - cdf_row[k]) if k < len(cdf_row) else 0.0


def p_over_runs(runs_row: np.ndarray, line: float) -> float:
    return float(np.mean(runs_row > line))


def quote(over: float, under: float) -> tuple[float, float]:
    """(de-vigged P(over), hold) of a two-sided American quote, multiplicative."""
    io, iu = implied(over), implied(under)
    return io / (io + iu), io + iu - 1


def passes_screens(line: float, over: float, under: float) -> str | None:
    """None when the quote is usable, else the drop reason."""
    if line % 1 != 0.5:
        return "whole-number line"
    p, hold = quote(over, under)
    if not (SCREEN_P[0] <= p <= SCREEN_P[1]) or hold >= SCREEN_HOLD:
        return "fails the price screens"
    return None


def log_loss(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(p, float), *CLIP)
    return -(y * np.log(p) + (1 - y) * np.log1p(-p))


def decimal(american: float) -> float:
    return 1 + (american / 100 if american > 0 else 100 / -american)


def side_result(p_model_over: float, over: float, under: float, y_over: float) -> tuple[float, float, float, float]:
    """The side with the larger model EV at the quoted price: (model EV, 1-unit result, won 0/1, implied win rate of the price).
    Push cannot occur on a half-point line."""
    d_o, d_u = decimal(over), decimal(under)
    ev_o, ev_u = p_model_over * d_o - 1, (1 - p_model_over) * d_u - 1
    if ev_o >= ev_u:
        return ev_o, (d_o - 1 if y_over else -1.0), float(y_over), 1 / d_o
    return ev_u, (d_u - 1 if not y_over else -1.0), float(not y_over), 1 / d_u
