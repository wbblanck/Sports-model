"""Descriptive what-if: the props-mix K and Mo rules (docs/ev_rules_2026_preregistration.md) with Novig's 0.03 pregame
taker fee (from 2026-12-01, docs/novig_pregame_fee.md) added to every Novig price in the recorded venue lists.

Reads the committed records, changes nothing, and tests nothing: the registered rules stay judged on the record as taken.
Weeks 11-12 predate the fee, so this shows how much the fee WOULD have moved the inputs, not what weeks 13-18 will do.
Usage: python scripts/novig_fee_counterfactual.py            (prints a markdown block)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from nflbet.props import market_ev as M  # noqa: E402
from nflbet.props.bestprice import MIN_SIZE  # noqa: E402
from nflbet.quant.fees import taker_fee  # noqa: E402
from nflbet.sources.venues import NV_PREGAME_COEF  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
KEYS = ["run_utc", "an_game_id", "player_id", "market", "side"]


def add_fee(venues: str | None, coef: float) -> dict:
    d = json.loads(venues or "{}")
    if "Novig" in d and coef:
        c, s = d["Novig"]
        d["Novig"] = [c + taker_fee(coef, c), s]
    return d


def best_of(d: dict) -> tuple[str | None, float | None]:
    el = {k: v for k, v in d.items() if v[1] is None or float(v[1]) >= MIN_SIZE}
    if not el:
        return None, None
    k = min(el, key=lambda x: el[x][0])
    return k, el[k][0]


def rerun(rec: pl.DataFrame, best: pl.DataFrame, coef: float) -> pl.DataFrame:
    b = best.unique(KEYS, keep="last")
    rows = []
    for r in b.iter_rows(named=True):
        v, vo = add_fee(r["venues"], coef), add_fee(r["venues_opp"], coef)
        bv, bc = best_of(v)
        rows.append({**{k: r[k] for k in KEYS}, "venues": json.dumps(v), "venues_opp": json.dumps(vo),
                     "best_venue": bv, "best_cost": None if bc is None else round(bc, 5)})
    nb = pl.DataFrame(rows, schema_overrides={"best_cost": pl.Float64}, infer_schema_length=None)
    r2 = rec.drop([c for c in ("best_venue", "best_cost", "best_odds", "units_best") if c in rec.columns])
    return M.forward_rows(r2.join(nb.select(*KEYS, "best_venue", "best_cost"), on=KEYS, how="left"),
                          nb.select(*KEYS, "venues", "venues_opp"))


def summary(g: pl.DataFrame) -> str:
    out = []
    for rule, col in M.FORWARD_RULES.items():
        s = g.filter(pl.col(col) > 0)
        n = s.height
        out.append(f"{rule}: {n} bets, {int((s['units'] > 0).sum())}-{n - int((s['units'] > 0).sum())}, "
                   f"{float(s['units'].sum()):+.2f}u, ROI {float(s['units'].sum()) / n * 100 if n else 0:+.1f}%")
    return "; ".join(out)


def main() -> None:
    rec = pl.read_csv(ROOT / "data/live/mix_record_2026.csv", infer_schema_length=0)
    best = pl.read_csv(ROOT / "data/live/mix_bestprice_2026.csv", infer_schema_length=0)
    base = M.forward_rows(rec, best)
    zero = rerun(rec, best, 0.0)           # sanity: with no fee the rebuilt record must equal the recorded one
    fee = rerun(rec, best, NV_PREGAME_COEF)
    print(f"Graded weeks {sorted(base['week'].unique().to_list())}, {base.height} picks\n")
    print("As recorded:        ", summary(base))
    print("Rebuilt, fee 0:     ", summary(zero), "(sanity: must equal the line above)")
    print("With Novig fee 0.03:", summary(fee))
    rb = rec.filter(pl.col("week").cast(pl.Int64).is_between(*M.WEEKS_2026), pl.col("result").is_in(["W", "L"]))
    j = rb.join(best.unique(KEYS, keep="last").select(*KEYS, "venues"), on=KEYS, how="left")
    nv, moved, cheaper = 0, 0, []
    for r in j.iter_rows(named=True):
        v = json.loads(r["venues"] or "{}")
        bv, bc = best_of(v)
        if bv == "Novig":
            nv += 1
            bv2, bc2 = best_of(add_fee(r["venues"], NV_PREGAME_COEF))
            moved += bv2 != "Novig"
            cheaper.append((bc2 - bc) * 100)
    cheaper.sort()
    print(f"\nNovig is the best price on {nv} of {j.height} graded picks; with the fee another venue is best on {moved}.")
    if cheaper:
        print(f"Best-cost change on those picks (cents per $1 of payout): median {cheaper[len(cheaper) // 2]:.2f}, "
              f"max {cheaper[-1]:.2f}")


if __name__ == "__main__":
    main()
