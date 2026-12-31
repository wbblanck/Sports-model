# Paper record of how many models agree on a prop side

Will, 2026-12-24: "Yes" to "live tracking of how many of the 47 models agree on each prop". Thirteenth exception in CLAUDE.md. **Unvalidated.** Record only: no orders, no stakes, $5 on paper. Locked before the first game that
counts: HOU at PHI, 2026-12-24, 8:15 PM ET. Changes only by dated amendment below. Prices, fair price, closes, grading, voids and weeks are those of [edge_forward_rules.md](edge_forward_rules.md) (F1), unless said here.

## The count
- **The 47 models:** the 46 quick models of the audit's part 1 plus T-props-1 (TabPFN). The list by stat is in each week's manifest: 43 to 47 have a chance for a given stat.
- **A model agrees with a side** when its chance at that exact line is above the chance the price needs to break even. A model can agree with both sides if both prices are generous, and with neither.
- **Share** = models that agree / models with a chance at that line. 30 or more models are needed. Three groups, fixed now: two thirds or more; half to two thirds; under half.
- **Not counted, because their weekly forecasts are not made:** T-props-2, TabICLv2, tabpfn_v2, tft_v1, c1, c2, c3, c6, r_tft and r_lgbm_tft. The props mix is not counted either: it starts from DraftKings' own price.
- Many of the 47 share inputs and methods, so 40 that agree are not 40 separate opinions.

## What is recorded
| List | Which side | Model needed? | Judged? |
|---|---|---|---|
| Good price | At the first moment any side of the player's stat has F1's good price (two or more other venues, better than fair under all four methods): the side with the largest price edge | No. The models are not looked at when the side is chosen; the share is written beside it | Yes |
| Every prop | At the first moment two venues price the same line: among the lines two venues price then, the side, line and venue with the largest share of models; ties go to the better price | The share is the whole choice; the price need not be good | No, reported only |

One side per list, player, stat and game. The good-price list has both of Will's conditions, a good price AND models that like the side, only in its "two thirds or more" group; the other two groups are there to compare with.
The chances are the newest saved before the moment. They are saved with their time and fingerprint, committed before kickoff and never rewritten; the judgement leaves out any row whose chances were not. Chances are rounded to a tenth of a
point and the count is taken on the rounded chance, which can move it by a model or so. On a line where every model is below 25% or every model is above 75%, one word is stored instead of the chances: no price that passes the screen needs a chance out there, and the program stops if one does.

## How it is judged (once, after week 18 of 2027: `python scripts/crowd_forward.py judge`)
Both questions use the good-price list and closing-line value measured as for F1, one-sided, by whole weeks, Holm-corrected together.
- **T1.** Is the closing-line value above zero where two thirds or more agree? Pass: corrected p at or below 0.05 AND a return above zero.
- **T2.** Is it higher where two thirds or more agree than on the rest of the good prices? Pass: corrected p at or below 0.05 AND a higher return than the rest. A T2 pass alone does not mean those bets make money: only T1 asks that.
- Fewer than 100 bets with a close or fewer than 10 weeks: CAN'T TELL (for T2, in either group; T2 also needs enough for T1). Otherwise FAIL.
- The three groups, the every-prop list, single stats and single models are descriptive. Numbers before the judgement are descriptive.

**Chance of seeing an edge** (the recorder run on the saved prices of 2026 weeks 5-15 with the audit's chances; only counts and spread were read, no average, win rate or return): 1,028 good-price sides, of which 500 / 75 / 453 had two thirds
or more / half to two thirds / under half; 268 / 46 / 231 had a close. At that pace 21 weeks give about 512 closes for T1 against 529 for the rest, and the test would find a true value of about +0.6% (T1) or a true difference of about 1.2
points (T2) 80% of the time. Week 11 had many more price runs than a normal week; without it: 319 and 344 closes, +0.9% and 2.0 points. These use the strictest Holm step. A pass also needs the return condition, so a full pass is less likely.
The every-prop list had 4,277 sides, 2,903 with two thirds or more.

## Known limits
- **T1 is close to F1, not a second proof of it.** Both start from the same good prices; F1 asks what the average of 46 models says, T1 how many of 47 agree. In week 16 this record starts a day later than F1's (chances saved 2026-12-24 13:20 UTC), so early prices count
  there and not here. They are judged in separate families, so read them together.
- The audit already tested "two thirds of the models" on past games, with a price better than the fair price of one or more other venues (here two or more are needed) ([report_tables.md](edge_audit/report_tables.md)): +0.9% on 321 bets in 2026 (range -10.6% to +12.5%) and +1.3% on 509 in 2024-25 (-7.2% to +9.8%), both
  inconclusive. The two-thirds mark comes from there, chosen before those results; it counted the 46 quick models with 10 or more needed. None of those bets count here.
- The limits of F1's record apply: most games have a single price run and so no close; a lasting disagreement between one venue and the rest scores as closing value; news after the weekly forecast is not in it; the models' average sits below
  posted lines, so most sides will be unders.
- *Added 2026-12-24, before the first game; no rule changes:* week 16's outdoor games were forecast without wind. In 2026 weeks 5-15 missing wind left the 35 Market Hawk models among the 47 4.7% too low on passing touchdowns outdoors on average, and
  under 2% off on each other stat counted here (measured in `docs/mh_training.md`, not yet on main). Week 16 itself was not measured. F1's average has the same gap.
- 2027 waits for the same amendment as F1 (models refitted with 2026, a price reader for 2027). The recorder refuses 2027 until then.

## How it runs
`python scripts/crowd_forward.py save 2026 <week>` by hand once a week, right after `edge_week.py save` and before the week's first kickoff; it refuses unless averaging the chances gives F1's committed average back exactly.
`python scripts/crowd_forward.py record 2026` is an after-week job of Refresh all: it rebuilds [the record](crowd_forward.md) from saved files and stops if an earlier row would change. No new download, trigger or order.

## Amendment 2026-12-30 (Will approved): a short name alone no longer matches a player
Prices are still matched to players by full name, else last name and first initial, but the second now also needs the first names to be able to be one
person's (`nflbet.sources.ids.same_first`), so one player's price can no longer be recorded as another's.

## Amendment 2026-12-31 (Will: "yes at every refresh"): the record is rebuilt at every Refresh all
`crowd_forward.py record 2026` moves from the after-week jobs to the agreement stage, so bets, closes and grades show after each run instead of once a week. No rule changes: the bets are still worked out from
saved files only, and the run still stops if an earlier bet would change. Checked by rebuilding the record as of each of the 12 full runs from 2026-12-24 15:32 to 2026-12-31 05:05 UTC: no bet of one run was missing or different in the next.
A bet can now show before its game starts. A sportsbook's price that first arrives in a later run with an earlier time of its own could still move a bet; that stops the job, as before.

Same day, a repair: when one venue had two lines equally near the bet's line (or two prices of one line) at the same minute, which one counted as its close depended on the order the rows happened to come in, so the closing-line value
of a few bets could differ from one rebuild to the next. The prices are F1's. They are now put in one fixed order first: the higher line counts, then the higher over price. This was fixed without looking at which choice gives better values.
