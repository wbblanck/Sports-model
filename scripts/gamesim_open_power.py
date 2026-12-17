"""Power analysis for docs/gamesim_open_preregistration.md. Uses no game data: every input below is an assumption
declared in the pre-registration, taken from committed documents (sources named there).

Usage: python scripts/gamesim_open_power.py [--check]   (--check runs the known-answer tests only)"""
from __future__ import annotations

import sys
from math import sqrt

import numpy as np
from statistics import NormalDist

_N = NormalDist()


class norm:  # minimal stand-in so scipy is not required
    cdf = staticmethod(_N.cdf)
    ppf = staticmethod(_N.inv_cdf)

ALPHA_HOLM_FIRST = 0.05 / 6  # strictest Holm step for a family of 6, one-sided
ALPHA_PLAIN = 0.05
SD_MARGIN = 9.7129 * sqrt(np.pi / 2)  # MAE 9.7129 (open vs result, audit report) -> normal sd
SD_TOTAL = 10.162 * sqrt(np.pi / 2)  # MAE 10.162 (closing total vs actual, docs/gamesim_close_compare.md) -> normal sd
T2_RATIO = 0.0331 * sqrt(767)  # sd(resid)/sd(x) implied by the registered T2 interval (n 767, level 0.05/6/2)
N_HELD, N_2025 = (int(sys.argv[sys.argv.index('--n') + 1]) if '--n' in sys.argv else 80), 242
SD_X = (3.5, 4.5)  # sd of (sim - open), games: assumption grid


def se_t1(n, sd_x, sd_res):
    return sd_res / (sd_x * sqrt(n))


def se_t2(n):
    return T2_RATIO / sqrt(n)


def power_b(b, se, alpha):
    """one-sided test of b > 0 at level alpha, normal approximation"""
    return float(norm.cdf(b / se - norm.ppf(1 - alpha)))


def min_detectable_b(se, alpha, power=0.8):
    return float((norm.ppf(1 - alpha) + norm.ppf(power)) * se)


def roi_of_cover(p, price=-110.0):
    win = 100.0 / abs(price)
    return p * win - (1 - p)


def sd_bet(p, price=-110.0):
    win = 100.0 / abs(price)
    m = roi_of_cover(p, price)
    return sqrt(p * (win - m) ** 2 + (1 - p) * (-1 - m) ** 2)


def power_roi(p, nbets, alpha):
    se = sd_bet(0.5) / sqrt(nbets)
    return float(norm.cdf(roi_of_cover(p) / se - norm.ppf(1 - alpha)))


def mc_check(b, se_target_n, sd_x, sd_res, alpha, reps=20000, seed=1):
    """Monte Carlo of OLS slope t-test; used by the known-answer tests."""
    rng = np.random.default_rng(seed)
    hits = 0
    for _ in range(reps):
        x = rng.normal(0, sd_x, se_target_n)
        y = b * x + rng.normal(0, sd_res, se_target_n)
        xc = x - x.mean()
        bh = (xc * y).sum() / (xc**2).sum()
        se = sd_res / sqrt((xc**2).sum())
        hits += bh / se > norm.ppf(1 - alpha)
    return hits / reps


def check():
    # 1. size: with b = 0 the rejection rate equals alpha (normal approximation, large n)
    r0 = mc_check(0.0, 200, 3.5, 12.0, 0.05, reps=6000)
    assert abs(r0 - 0.05) < 0.012, r0
    # 2. power formula agrees with simulation at b = 0.5
    se = se_t1(200, 3.5, 12.0)
    pf, pm = power_b(0.5, se, 0.05), mc_check(0.5, 200, 3.5, 12.0, 0.05, reps=6000)
    assert abs(pf - pm) < 0.03, (pf, pm)
    # 3. hand case: -110 break-even cover rate is 110/210
    assert abs(roi_of_cover(110 / 210)) < 1e-12 and abs(roi_of_cover(0.6) - (0.6 * 100 / 110 - 0.4)) < 1e-12
    # 4. min detectable effect has 80% power
    assert abs(power_b(min_detectable_b(0.2, 0.05), 0.2, 0.05) - 0.8) < 1e-9
    print("known-answer checks passed")


def main():
    check()
    if "--check" in sys.argv:
        return
    L = ["# Power analysis for the opening-line test (no game data used)", "",
         f"Assumptions: normal approximation, one-sided, week clustering ignored. sd(margin residual) {SD_MARGIN:.2f}, sd(total residual) "
         f"{SD_TOTAL:.2f}, T2 residual/x ratio {T2_RATIO:.3f}. Held-out n = {N_HELD} games, 2025 n = {N_2025}.", "",
         "## Minimum true coefficient detected with 80% power", "",
         "| test | sd(sim-open) | n | alpha 0.05/6 | alpha 0.05 |", "|---|---|---|---|---|"]
    for n in (N_HELD, N_2025):
        for sx in SD_X:
            for name, sd in (("O1 spread", SD_MARGIN), ("O1 total", SD_TOTAL)):
                se = se_t1(n, sx, sd)
                L.append(f"| {name} | {sx} | {n} | {min_detectable_b(se, ALPHA_HOLM_FIRST):.2f} | {min_detectable_b(se, ALPHA_PLAIN):.2f} |")
        se = se_t2(n)
        L.append(f"| O2 (spread and total) | any | {n} | {min_detectable_b(se, ALPHA_HOLM_FIRST):.2f} | {min_detectable_b(se, ALPHA_PLAIN):.2f} |")
    L += ["", "## Power for a stated true coefficient (held-out n = 80)", "", "| true b | O1 spread (sd_x 3.5) | O2 |", "|---|---|---|"]
    for b in (0.1, 0.2, 0.3, 0.5, 1.0):
        L.append(f"| {b} | {power_b(b, se_t1(N_HELD, 3.5, SD_MARGIN), ALPHA_HOLM_FIRST):.2f} | {power_b(b, se_t2(N_HELD), ALPHA_HOLM_FIRST):.2f} |")
    L += ["", "## O3 betting at -110: power for a stated true cover rate (break-even 52.38%)", "",
          "| bets | cover 55% | cover 57% | cover 60% | min cover for 80% power (alpha 0.05/6) |", "|---|---|---|---|---|"]
    for nb in (30, 56, 80, 170):
        se = sd_bet(0.5) / sqrt(nb)
        roi_min = (norm.ppf(1 - ALPHA_HOLM_FIRST) + norm.ppf(0.8)) * se
        pmin = (roi_min + 1) / (100 / 110 + 1)
        L.append(f"| {nb} | " + " | ".join(f"{power_roi(p, nb, ALPHA_HOLM_FIRST):.2f}" for p in (0.55, 0.57, 0.60)) + f" | {pmin:.1%} |")
    out = "\n".join(L) + "\n"
    print(out)
    open("docs/gamesim_open_power.md" if N_HELD == 80 else f"docs/gamesim_open_power_n{N_HELD}.md", "w").write(out)


if __name__ == "__main__":
    main()
