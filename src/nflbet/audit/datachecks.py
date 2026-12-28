"""The two data checks of docs/data_checks_preregistration.md: does a pre-game input line up with what the closing line
missed, and does the simulator read play-by-play the way the official box score does. Pure functions."""
from __future__ import annotations

import numpy as np
from scipy import stats as S

FLAG_T, MIN_ROWS, MIN_OTHER = 4.0, 200, 20
POWER_Z = 0.8416                                     # 80% power


def eligible(x: np.ndarray) -> bool:
    """200+ rows and 20+ rows that differ from the most common value."""
    if x.size < MIN_ROWS:
        return False
    _, n = np.unique(x, return_counts=True)
    return bool(x.size - n.max() >= MIN_OTHER)


def association(x, r, cluster) -> dict | None:
    """Pearson r of input x with residual r, and the slope's t-value with errors clustered on `cluster`.
    Rows where either is missing are dropped. None when the test is not run."""
    x, r, cluster = np.asarray(x, float), np.asarray(r, float), np.asarray(cluster)
    ok = np.isfinite(x) & np.isfinite(r)
    x, r, cluster = x[ok], r[ok], cluster[ok]
    if not eligible(x) or r.std() == 0:
        return None
    dx, dr = x - x.mean(), r - r.mean()
    sxx = float(dx @ dx)
    b = float(dx @ dr) / sxx
    score = dx * (dr - b * dx)
    _, g = np.unique(cluster, return_inverse=True)
    G = int(g.max()) + 1
    tot = np.bincount(g, weights=score, minlength=G)
    se = float(np.sqrt(G / (G - 1) * (tot @ tot))) / sxx
    if se == 0:                                      # an exact linear copy of the residual
        t = float("inf") if b else 0.0
    else:
        t = b / se
    corr = float(dx @ dr / np.sqrt(sxx * (dr @ dr)))
    return {"n": int(x.size), "clusters": G, "r": corr, "t": float(t), "p": float(2 * S.t.sf(abs(t), G - 1)),
            # smallest |r| flagged with 80% power, using this test's own clustered standard error
            "min_r": float(min(1.0, (FLAG_T + POWER_Z) * se * np.sqrt(sxx / (dr @ dr))))}


def holm_adjusted(p) -> np.ndarray:
    """Holm step-down adjusted p-values, in the order given."""
    p = np.asarray(p, float)
    order = np.argsort(p, kind="stable")
    adj = np.minimum(1.0, np.maximum.accumulate(p[order] * (p.size - np.arange(p.size))))
    out = np.empty_like(p)
    out[order] = adj
    return out


def agreement(ours, official) -> dict:
    """Exact agreement of two aligned per-team-game counts. A missing official value is not compared (and not passed)."""
    a, b = np.asarray(ours, float), np.asarray(official, float)
    ok = np.isfinite(a) & np.isfinite(b)
    a, b = a[ok], b[ok]
    n, same = int(a.size), int((a == b).sum())
    total = float(b.sum())
    diff = float(a.sum() - b.sum())
    share = same / n if n else float("nan")
    rel = abs(diff) / abs(total) if total else (0.0 if diff == 0 else float("inf"))
    return {"n": n, "agree": same, "share": share, "ours_minus_official": diff, "relative": rel,
            "passes": bool(n and share >= 0.995 and rel < 0.001)}
