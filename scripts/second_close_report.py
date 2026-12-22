"""Render docs/second_close_results.md from data/backtests/second_close.json (no data access, no per-game numbers)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
r = json.loads((ROOT / "data/backtests/second_close.json").read_text())
pc = lambda v: "n/a" if v is None else f"{100 * v:.1f}%"
f3 = lambda v: "n/a" if v is None else f"{v:.3f}"
ci = lambda lo, hi, p=pc: f"{p(lo)} to {p(hi)}"
L = []
w = L.append
P = r["primary"]
w("# Simulator against a second closing line, 2022-2025 (run 2026-12-17)\n")
w("Pre-registration: `docs/second_close_preregistration.md` (with Amendment 1). Runner `scripts/second_close_run.py`, tests `tests/test_second_close.py`, numbers `data/backtests/second_close.json`. "
  f"Second close: nfelomarket_data `Data/lines.csv` at commit `{r['nfelomarket_data_commit']}`, sha256 `{r['lines_sha256']}`. 1,023 games, weeks 2-18, saved simulator frames (1,000 simulations, seed 101), 4,000 season-week cluster resamples shared by both closes (seed 7). "
  "**Repeat look at 2022-2025: no new simulator pass or fail is claimed.** 2026 rows were dropped at load and never read.\n")
pre = r["preconditions"]
w(f"Preconditions held: join 1,023 of 1,023; spread closes identical on {pre['spread_identical']} and different on {pre['spread_different']} (max gap {pre['max_abs_spread_gap']}); "
  f"totals identical on {pre['total_identical']} and different on {pre['total_different']} (max gap {pre['max_abs_total_gap']}); margin MAE against the result {pre['lines_spread_mae']:.4f} (`lines.csv`) vs {pre['nflverse_spread_mae']:.4f} (nflverse); "
  f"all eight registered rows reproduced within tolerance; {pre['pre5_count_gap_ge_3']} games with a gap of 3.0 or more (ids in session scratch only). "
  f"Quoted-price fallbacks to -110 in the `lines.csv` table: {r['fallbacks']['spread_price_missing']} games for spreads, {r['fallbacks']['total_price_missing']} for totals.\n")
w("## Primary: paired differences, G3, t = 1.5, flat -110 (alternate close minus nflverse close)\n")
w("| | Statistic | nflverse close | `lines.csv` close | Difference (95%) | SE | Smallest difference with 80% power at 0.0125 | p | Holm level | Bets (nflverse / `lines.csv`) | Rejected |\n|---|---|---|---|---|---|---|---|---|---|---|")
for k in ("H1", "H2", "H3", "H4"):
    v = P[k]
    roi = k in ("H1", "H2")
    fm = pc if roi else f3
    bets = f"{v['n_first']} / {v['n_alt']}" if roi else "n/a"
    w(f"| {k} | {v['stat']} | {fm(v['first'])} | {fm(v['alt'])} | {fm(v['diff'])} ({fm(v['lo'])} to {fm(v['hi'])}) | {fm(v['se'])} | {fm(v['mdd_80'])} | {v['p']:.4f} | {v['holm_level']:.4f} | {bets} | {'yes' if v['reject'] else 'no'} |")
w("\nHolm step-down at family alpha 0.05 over the four p-values, with at least 30 bets and 20 per season under each close for H1 and H2 (all met). Smallest-difference column = 2.2414 + 0.8416 standard errors.\n")
w("## Sensitivity (same four differences; descriptive, no Holm)\n")
w("| Subset | Games | H1 diff (95%) | H2 diff (95%) | H3 diff (95%) | H4 diff (95%) |\n|---|---|---|---|---|---|")
w(f"| all games | 1023 | " + " | ".join(f"{(pc if k in ('H1','H2') else f3)(P[k]['diff'])} ({(pc if k in ('H1','H2') else f3)(P[k]['lo'])} to {(pc if k in ('H1','H2') else f3)(P[k]['hi'])})" for k in ("H1", "H2", "H3", "H4")) + " |")
for n, v in r["sensitivity"].items():
    w(f"| {n} | {v['games']} | " + " | ".join(f"{(pc if k in ('H1','H2') else f3)(v[k]['diff'])} ({(pc if k in ('H1','H2') else f3)(v[k]['lo'])} to {(pc if k in ('H1','H2') else f3)(v[k]['hi'])})" for k in ("H1", "H2", "H3", "H4")) + " |")
w("\n(a) drops games where the spread or total last timestamp is more than 6 hours before kickoff (untimed games stay); (b) drops games with a `legacy` spread or total source, which removes all of 2022-2023 (no timestamps), so the per-season bet condition cannot be met there.\n")
w("## All rows, both closes (t = 1.5 shown; every threshold is in the JSON)\n")
w("| Row | Close | Spread MAE sim / close | Spread T1 (95%) | Spread t=1.5: bets, cover, ROI (95%) | Total MAE sim / close | Total T1 (95%) | Total t=1.5: bets, win, ROI (95%) |\n|---|---|---|---|---|---|---|---|")
for row, v in r["rows"].items():
    for lab, key in (("nflverse, quoted prices", "first_quoted"), ("nflverse, flat -110", "first_flat"), ("`lines.csv`, quoted prices", "alt_quoted"), ("`lines.csv`, flat -110", "alt_flat")):
        s, t = v[key]["spread"], v[key]["total"]
        bs, bt = s["bets"]["1.5"], t["bets"]["1.5"]
        w(f"| {row} | {lab} | {s['mae_sim']:.3f} / {s['mae_close']:.3f} | {f3(s['t1']['coef'])} ({f3(s['t1']['lo'])} to {f3(s['t1']['hi'])}) | {bs['n']}, {pc(bs.get('win_rate'))}, {pc(bs.get('roi'))} ({ci(bs.get('roi_lo'), bs.get('roi_hi'))}) | "
          f"{t['mae_sim']:.3f} / {t['mae_close']:.3f} | {f3(t['t1']['coef'])} ({f3(t['t1']['lo'])} to {f3(t['t1']['hi'])}) | {bt['n']}, {pc(bt.get('win_rate'))}, {pc(bt.get('roi'))} ({ci(bt.get('roi_lo'), bt.get('roi_hi'))}) |")
w("\nAbsolute G3 intervals at t = 1.5 against zero are the `nflverse` and `lines.csv` flat -110 rows above (former H1-H4 form).\n")
w("## Fixed bet sets, G3, flat -110 (bets chosen at one close, graded at the other)\n")
w("| Market, t | Bets at nflverse / at `lines.csv` | Same side at both | Chosen nflverse, graded nflverse: n, ROI | Chosen nflverse, graded `lines.csv`: n, ROI | Chosen `lines.csv`, graded nflverse: n, ROI | Chosen `lines.csv`, graded `lines.csv`: n, ROI |\n|---|---|---|---|---|---|---|")
for k, v in r["fixed_bet_sets_G3"].items():
    cell = lambda d: f"{d['n']}, {pc(d.get('roi'))}" if d["n"] else "0"
    w(f"| {k} | {v['bets_first']} / {v['bets_alt']} | {v['same_side_both']} | {cell(v['chosen_first_graded_first'])} | {cell(v['chosen_first_graded_alt'])} | {cell(v['chosen_alt_graded_first'])} | {cell(v['chosen_alt_graded_alt'])} |")
w("\n## Which close carries the information (G3): result on close1 and (close2 - close1)\n")
w("| Fit | Games | Intercept (95%) | close1 (95%) | close2 - close1 (95%) |\n|---|---|---|---|---|")
for k, v in r["regression_G3"].items():
    w(f"| {k} | {v['games']} | " + " | ".join(f"{v['coef'][i]:.3f} ({v['lo'][i]:.3f} to {v['hi'][i]:.3f})" for i in range(3)) + " |")
w("\n## Splits, G3, flat -110, t = 1.5\n")
w("| Subset | Market | Close | Games | MAE sim / close | Bets, win rate, ROI (95%) |\n|---|---|---|---|---|---|")
for name, v in r["splits_G3"].items():
    for mk in ("spread", "total"):
        for cl in ("first", "alt"):
            d = v[mk][cl]
            if not d.get("games"):
                continue
            t3 = d["t3"]
            w(f"| {name} | {mk} | {'nflverse' if cl == 'first' else '`lines.csv`'} | {d['games']} | {d['mae_sim']:.3f} / {d['mae_close']:.3f} | {t3.get('n', 0)}, {pc(t3.get('win_rate'))}, {pc(t3.get('roi'))} ({ci(t3.get('roi_lo'), t3.get('roi_hi'))}) |")
w("\n## Timing of the `lines.csv` last-set timestamp (hours before kickoff, nflverse `gametime`)\n")
for mk, d in r["staleness_hours_before_kickoff"].items():
    w(f"- {mk}: " + ", ".join(f"{a} {b}" for a, b in d.items()))
w("\nThe nflverse close has no timestamp, so neither close is called the true close.\n")
w("## Gap between the two closes (`lines.csv` minus nflverse, rounded to 0.5)\n")
for mk, d in r["gap_distribution"].items():
    w(f"- {mk}: " + ", ".join(f"{a}: {b}" for a, b in d.items()))
(ROOT / "docs/second_close_results.md").write_text("\n".join(L) + "\n")
print("wrote docs/second_close_results.md")
