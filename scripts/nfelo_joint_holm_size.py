"""How often the percentile bootstrap and a t-test reject at the joint cutoff when there is no effect (Amendment J3).

    python3 scripts/nfelo_joint_holm_size.py

One-sided test of a regression slope above 0, games grouped in week clusters, clusters resampled with replacement. Each
case copies its statistic: weeks, draws, intercept or not, zero-count rule and joint cutoff at M = 72. Synthetic
independent normal data only; reads no file and writes none."""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy import stats

GAMES = 15                                                # games per week cluster
BATCH = 50                                                # data sets that share one set of bootstrap draws
# name, weeks, draws, intercept in the regression, add-one p-value, cutoff (0.05 / 68, / 67, / 64)
CASES = (("T3.O2-spread", 13, 10000, True, True, 0.05 / 68), ("T13.E3(A)", 64, 2000, False, False, 0.05 / 67),
         ("T13.E3(B)", 17, 2000, False, False, 0.05 / 64))
REPS = 60000


def rates(case) -> tuple[str, float, float]:
    name, weeks, draws, icpt, add_one, cutoff = case
    rng = np.random.default_rng([20261223, weeks])
    n, boot, tt = weeks * GAMES, 0, 0
    for _ in range(REPS // BATCH):
        x, y = rng.standard_normal((2, BATCH, weeks, GAMES))
        w = rng.multinomial(weeks, np.ones(weeks) / weeks, size=draws).astype(float)
        sx, sy, sxx, sxy = (w @ v.sum(2).T for v in (x, y, x * x, x * y))      # draws x data sets
        b = (sxy - sx * sy / n) / (sxx - sx ** 2 / n) if icpt else sxy / sxx
        k = (b <= 0).sum(0)
        p = (k + 1) / (draws + 1) if add_one else np.maximum(k / draws, 1 / (draws + 1))
        boot += int((p <= cutoff).sum())
        if icpt:
            x, y = x - x.mean((1, 2), keepdims=True), y - y.mean((1, 2), keepdims=True)
        ss = (x * x).sum((1, 2))
        slope = (x * y).sum((1, 2)) / ss
        score = (x * (y - slope[:, None, None] * x)).sum(2)
        se = np.sqrt((score ** 2).sum(1) * weeks / (weeks - 1)) / ss
        tt += int((stats.t.sf(slope / se, weeks - 1) <= cutoff).sum())
    return name, boot / REPS, tt / REPS


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as ex:
        for (name, weeks, *_, cutoff), (_, b, t) in zip(CASES, ex.map(rates, CASES)):
            print(f"{name} ({weeks} weeks): bootstrap {b:.3%}, t-test {t:.3%}, cutoff {cutoff:.3%} ({REPS} data sets)")
