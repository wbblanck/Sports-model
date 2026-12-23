"""One Holm family across the 18 nfelo candidate tests (docs/nfelo_joint_holm_preregistration.md).

Pure functions over a ledger of rows (data/backtests/nfelo_joint_holm_inputs.csv): one row per pre-registered
confirmatory statistic. A statistic whose run has not happened enters with p = 1, so it counts toward the family size
and cannot be rejected; Holm is monotone, so every rejection made while some runs are pending stays a rejection when
their real p-values arrive. The family size never shrinks: a statistic that cannot be run stays in with p = 1."""
import csv
from collections import defaultdict
from pathlib import Path

from nflbet.quant.stats import holm_levels

ALPHA = 0.05
LEDGER = Path(__file__).resolve().parents[3] / "data" / "backtests" / "nfelo_joint_holm_inputs.csv"


def load_ledger(path: Path | str = LEDGER) -> list[dict]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def entering_p(row: dict) -> float:
    """p that enters the family. Pending: 1. A reported 0 (no resample on the wrong side) enters as 1/(B + 1)."""
    if row["status"] != "done":
        return 1.0
    p = float(row["p_reported"])
    if p <= 0.0:
        p = 1.0 / (int(row["resamples"]) + 1)
    if row.get("p_rule") == "double":     # interval-only registration: p printed as a one-sided share, entered as 2 x share
        p = min(1.0, 2.0 * p)
    return p


def joint_holm(rows: list[dict], alpha: float = ALPHA) -> list[dict]:
    """Holm step-down over every row. Ties in p go in ledger order (test number, then statistic order). Returns the
    rows in Holm order with `rank` (1-based), `p`, `level` and `reject` added."""
    p = {r["id"]: entering_p(r) for r in rows}
    lv = holm_levels(p, alpha)
    order = sorted(range(len(rows)), key=lambda i: (p[rows[i]["id"]], i))
    out = []
    for k, i in enumerate(order, 1):
        r = dict(rows[i])
        level, reject = lv[r["id"]]
        r.update(rank=k, p=p[r["id"]], level=level, reject=bool(reject))
        out.append(r)
    return out


def own_family_holm(rows: list[dict], alpha: float = ALPHA) -> dict:
    """Each test's own registered Holm, for the families whose p-values all exist: {id: (level, reject)}. Families with
    a pending statistic are left out (their own verdict is not yet defined). A statistic marked `untestable` (its own
    registration drops it, for example a failed gate) is left out of the test's own family but stays in the joint one."""
    fams = defaultdict(list)
    for r in rows:
        if r["status"] != "untestable":
            fams[r["family"]].append(r)
    out = {}
    for members in fams.values():
        if all(m["status"] == "done" for m in members):
            lv = holm_levels({m["id"]: entering_p(m) for m in members}, alpha)
            out.update(lv)
    return out


def family_sizes(rows: list[dict]) -> dict:
    sizes = defaultdict(int)
    for r in rows:
        sizes[int(r["test"])] += 1
    return dict(sorted(sizes.items()))


def resolution_limited(row: dict, max_draws: int = 10) -> bool:
    """True when a done row's p-value rests on `max_draws` or fewer resamples (p x B <= max_draws), so Monte Carlo noise
    in p is roughly a third of p or more. A descriptive flag only: it never changes who is rejected. Rows with a non-numeric
    resample count (sign-flip, exact) are never flagged."""
    if row["status"] != "done":
        return False
    try:
        b = int(row["resamples"])
    except ValueError:
        return False
    return float(row["p_reported"]) * b <= max_draws
