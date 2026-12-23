# One Holm family across the 18 nfelo tests: amendment J1 (2026-12-17)

> **Corrected 2026-12-23 by Amendment J3 (section 13).** The family is 72 statistics, not 70: two tempo statistics were left out by mistake. Nine are rejected, not seven. The text of sections 1 to 12 is left as it was written on 2026-12-17: wherever it says 70, seven or weeks 1-14, read section 13. Bracketed notes mark the main places.

Requested by Will (2026-12-17 14:58 UTC): "All the nfelo tests run as one holm. So it can all be tested as once." This is a cross-test amendment. It changes how the 18 tests' confirmatory p-values are corrected together. It does not change any test's rules, samples, statistics, seeds or its own verdict rule, and it releases none of the gates on runs that wait for Will's go. **No outcome is predicted here.** "Nothing survives" is a valid result.

Test numbers follow Will's list of 18 candidate tests from the nfelo-family review (`audit/nfelo_repos_review_2026-12-16/`): 1 second close, 2 nfelo benchmark, 3 opening line, 4 opponent-adjusted factors, 5 special teams, 6 weather, 7 tempo, 8 kickoff time, 9 surface mismatch, 10 week-1 term, 11 home-field refit, 12 nfelohfa replication, 13 nfeloqb term, 14 starter probability, 15 rookie QB, 16 opponent-defense QB ratings, 17 win-total prior, 18 simulator by game state. Each lives in its own pull request (#43 to #61), read here and not edited.

## 1. Status and what was known when this was written

This amendment was written **after** some per-test results existed, so it is not a blind pre-registration for those. Sixteen of the seventy statistics already had p-values when I chose the family (tests 1, 7, 9, 10, 14, 15), and I knew them. Fifty-four more (tests 2, 3, 4, 5, 6, 8, 11, 12, 13, 16, 17 and 18) were added to the ledger afterward, from confirm runs that finished between 15:12 and 20:15 UTC the same day, after the family and its rules were written and committed; they are entered under the rules as written and did not shape them. What keeps the choice from depending on them: the inclusion rule in section 2 is mechanical (it reads each registration's own text, not a p-value), the family is **stricter** than the per-test families (section 6 proves no new rejection can arise), and nothing about the pending tests was read. The remaining statistics were unrun when this was written, or their run had not finished: their runs happen after this commit, or are recorded here with the time they ran if a thread finishes first (git timestamps decide).

## 2. The family

**Inclusion rule.** A statistic enters if its own pre-registration, with its amendments as they stand on the pull-request branches fetched 2026-12-17, puts it in a Holm family and gives it a pass rule. Everything labeled descriptive, interim, second-look, explore, placebo, oracle or "reported, not tested" stays out. Statistic names below are the ledger ids (`T<test>.<id>`).

| Test | Statistics that enter | Count |
|---|---|---|
| 1 | H1, H2, H3, H4 (paired differences between the two closes) | 4 |
| 2 | H1 to H5 on sample A (2026 point in time, weeks 1-14 under Amendment J2 [J3: weeks 2-14 were used]; was judged once after week 18); sample B (2024-2025) and the interim run are descriptive | 5 |
| 3 | O1, O2, O3 for spreads and for totals on 2026 weeks 1-14 (Amendment J2 [J3: weeks 2-14 were used]; was the held-out weeks 14-18) | 6 |
| 4 | P1, P2 | 2 |
| 5 | FG, PUNT, KO (Part A), margin MAE and slope b (Part B), as Amendment 1 made the family 5 | 5 |
| 6 | P1, P2 | 2 |
| 7 | S1, S2 | 2 |
| 8 | P1 (East-West replication), P2 (continuous time-zone term) | 2 |
| 9 | the surface-mismatch statistic | 1 |
| 10 | the week-1 statistic | 1 |
| 11 | Test B only (Amendment 1 moved Test A out of the family) | 1 |
| 12 | HM(L), HM(R), HQ(L), HQ(R) | 4 |
| 13 | E1, E2, E3 on samples A and B | 6 |
| 14 | T1 to T4 on the uncertain subset | 4 |
| 15 | H1 to H4 | 4 |
| 16 | M1 to M4 and Q1 to Q4 | 8 |
| 17 | PA-A, PA-B, EM-A, EM-B | 4 |
| 18 | H1 to H5 (outcome family) and the four rule-behavior counts (Family B) | 9 |
| | **Total M** [J3: 72, with two statistics from tempo Amendment 4] | **70** |

Family B in test 18 enters because its registration puts those four counts in a Holm family with a stated mismatch rule. The ledger is `data/backtests/nfelo_joint_holm_inputs.csv`, one row per statistic, with its sidedness, resample count, sample, source document and status.

**Alpha 0.05, family-wise, for all 70.** A statistic's pass rule in its own registration still applies. Being rejected in this family is an additional condition for calling a result confirmed across the nfelo program, and each test's own verdict text stays as written (for example test 14's "not shown" needs T1 and T2).

## 3. How each p-value enters

1. **As registered, with its sidedness.** The p-value is the one the test's own registration or report defines: one-sided where the registration is one-sided (tests 3, 5, 12, 13, 14, 15, 16), two-sided otherwise. The ledger records which. I do not convert one into the other, since that would change a registered test.
2. **Interval-only registrations.** Tests 4 and 17 state Holm only as an interval at a tail level. Their entering p is twice the share of resamples on the wrong side (the non-improvement side), with the smoothing (count + 1) / (B + 1), capped at 1. Test 4's report prints its two-sided p, which is entered as printed; test 17's report prints the one-sided share, so its ledger rows carry `p_rule = double` and the code enters min(1, 2 x printed). "Interval excludes zero at the Holm level" and "this p is at or below the Holm level" are the same event.
3. **Conjunctions.** Test 8 P1 passes only if two registered intervals both sit above zero: its entering p is the larger of the two. Test 12's four hypotheses each pass only if both confirm samples pass: the entering p is the larger of the two sample p-values (as registered).
4. **A reported zero** (no resample on the wrong side) enters as 1 / (B + 1).
5. **Not run, gated, or untestable.** The statistic stays in the family with p = 1 (ledger status `pending` or `untestable`; an untestable statistic is left out of its own test's family only where that test's registration says so, as for test 2 H2). The family never shrinks: when a registration says "Holm uses 4 tests" because a gate failed (test 2 H2 or H5), or a test is "untestable" (test 3 O3 with too few bets), this family still counts it. That is stricter and is chosen so the number of tests cannot be reduced after results are seen.
6. **No recomputation.** Entered p-values are the ones in each test's own report, to the digits reported. Spent confirms are not rerun. Resample counts differ between tests (2,000 to 100,000); the ledger lists them, and a p-value at its resample floor is read as "at the floor", not as zero, and a p-value that rests on 10 or fewer resamples is flagged resolution-limited in the table (descriptive; it changes no decision).

## 4. Procedure

Sort the entering p-values ascending, ties by ledger order (test number, then the statistic's order in its registration). The k-th smallest (k from 1) is rejected if every p-value up to and including it is at or below alpha / (M - k + 1), with M = 70 (`nflbet.quant.stats.holm_levels`, via `nflbet.quant.joint_holm`). The table is `docs/nfelo_joint_holm_table.md`, produced by `scripts/nfelo_joint_holm.py` from the ledger alone.

**Pending statistics enter with p = 1.** Holm is monotone: lowering any p-value never turns a rejection into a non-rejection. So a rejection made now stays a rejection when pending p-values arrive, and arrivals can only add rejections. A "not rejected" for a statistic with a p-value is provisional until every pending statistic has run, because a later small p-value can lift its level. The table is **final** when every one of the 70 has a p-value or a declared untestable status. (All 70 had p-values by 2026-12-17 20:22 UTC.) Under Amendment J2 (section 12) tests 2 and 3 use 2026 weeks 1-14, whose results exist, so nothing in the family now has to wait for week 18 or for 2027-01-13. It is complete once every test's registered run has finished; all 70 have now finished, so the table is final. Interim tables are labeled as such.

## 5. Updating the ledger

A p-value goes into the ledger only from a test's own registered run, in a dated change that cites the report and commit it came from, and that regenerates the table. Nothing else may change a row: not a changed statistic, a changed p-value, or a removed row. A statistic added to a test's family by a later amendment is a dated amendment here too, before the data it uses are read, and raises M. Threads that finish a run can report their p-value in their own report in the form this ledger needs (statistic id, sidedness, resamples, p to the reported digits); I did not edit their pull requests.

## 6. Why this is stricter and not looser

For a statistic with own-family size m_i, own rank k_i, joint rank k and M = 70: the statistics with smaller p in other families add to k, so k - k_i is at most M - m_i. Then M - k + 1 is at least m_i - k_i + 1, so the joint level alpha / (M - k + 1) is never above the own level alpha / (m_i - k_i + 1). The chain condition adds statistics, never removes one. So **a statistic rejected in the joint family is also rejected in its own family**, and nothing newly passes. `tests/test_joint_holm.py` checks this on 300 random ledgers, checks that pending p-values never un-reject, finds three planted signals among 70 and, under pure noise, keeps the family-wise rejection rate at or under 0.075 over 2,000 runs (nominal 0.05 plus Monte Carlo slack), and checks the ledger against the registered family sizes and the two own-family rejections the reports state (test 1 H2 and test 14 T1).

## 7. Dependence and repeat looks

Holm is valid under any dependence between the p-values, and it does not use the dependence, so with strongly overlapping data it is conservative. Tests 1, 4, 5, 6, 7, 9, 10, 11, 14 and 17 use the 2022-2025 games (or a subset, such as week 1) that earlier registered simulator tests already used, so they are repeat looks, as each registration says. Test 18 confirms on 2023-2024 (or 2019, 2021, 2023, 2024 by its power rule), test 15 on 2016-2025 first-time starters, test 16 on 2005-2015 and 2022-2025, test 8 P1 on 2012-2025, tests 12 and 13 on the samples their registrations name, and tests 2 and 3 on 2026 weeks 1-14 (Amendment J2). The joint table does not turn a repeat look into fresh data.

## 8. What the joint level does

`docs/nfelo_joint_holm_table.md` lists, for each test, the strictest level in its own family, the strictest joint level (0.05 / 70 = 0.000714), and the ratio of the smallest effect detectable at 80% power at the two levels (1.21 to 1.51 depending on the test's family size and sidedness). That is arithmetic on levels, worst case for the statistic with the smallest p of all 70; no effect size is assumed and no result is implied. Where a test's registered power analysis reported a smallest detectable effect at its own first Holm step, the joint family's version is that figure times the ratio.

## 9. Where it stands today

The combined table (as of the ledger's last entry, 2026-12-17) has **all 70 p-values**. The last one, test 2 H2 (simulator G3 vs nfelo; p 0.0694, not rejected jointly or in its own family), was run after its three-decimal G3 gate missed (9.980 against 9.983): test 2's thread diagnosed the miss as simulation noise and amended the gate in its own Amendment 3 *after* the miss, with Will's yes. That is a loosening of that test's own rule made after a result, disclosed here; H2 was already in the joint family at p = 1, so M did not change, and its p can only add a rejection, which it did not. At M = 70 **seven statistics are rejected jointly** (p as entered; joint level at its rank):
1. test 14 T1, who-plays cross-entropy: p reported 0.0, entered as 1/10,001; level 0.000714;
2. test 18 H4, cover log loss of the rules-on simulator below the state reference, all marks: p 0.00025 (the bootstrap floor, 1 draw); level 0.000725;
3. test 18 Family B, spikes: simulated minus real -0.046, p 0.00025 (floor); level 0.000735. Its own registration calls it "not a mismatch", since the size is under 0.05 events per state;
4. test 18 Family B, timeouts called: simulated minus real -0.312 (the simulator calls fewer timeouts than real games), p 0.00025 (floor); level 0.000746;
5. test 3 O2-spread, the line moved toward the simulator between open and close: p 0.0003; level 0.000758;
6. test 13 E3(A), nfeloqb's term adds to no term, 2005-2008: p printed 0.0000, entered as 1/2,001 = 0.0004998; level 0.000769;
7. test 13 E3(B), same, 2025: p 0.0005; level 0.000781.

Every one of these seven p-values rests on 10 or fewer resamples (0 of 10,000, 1 of 4,000 three times, about 3 of 10,000, 0 of 2,000, 1 of 2,000), so its Monte Carlo noise is as large as the p-value itself, and the gap between 0.0001 to 0.0005 and the 0.0007 to 0.0008 levels is not resolved by those draws. They are rejected by the rule as written; the table marks them **resolution-limited**, a descriptive flag that changes no decision. Higher-draw reruns of the same bootstraps (same inputs and statistics, more draws) would settle them; that is a new computation on spent data, so it needs a dated amendment and Will's go before it runs. [J3: the draw counts and the "would settle them" claim in this paragraph are wrong; see section 13.]

Own verdicts differ from the joint one: test 14's own verdict stays "not shown" (its pass rule needs T1 and T2, and T2 is not rejected); test 13's is "neither adds" (E1 and E2 are not rejected; E3 answers a separate question); test 3's O2 says the line moved toward the simulator, which its registration says is not a statement about betting at the open (O1 and O3 are not rejected: p 0.3248, 0.5351, 0.7008, 0.7926; O2-total 0.6021); test 18's H4 is a pass of "R1 lower cover log loss than Ref-1" and its H3 (win log loss against the same reference, +0.0069) is not rejected. Test 3's weeks 2-12 had been read descriptively before the window was moved (amendment J2), so only weeks 13-14 are new to it.

Eight more statistics rejected in their own families are not rejected jointly: test 18 H5 (the rules-on simulator's win log loss is **higher** than nflverse's `vegas_home_wp`; p 0.001, own level 0.0125, joint level 0.000794; this rejection is in the worse direction), test 18 H1 (p 0.0135, own level 0.0167), test 18 Family B kneels (p 0.009, own level 0.025), test 5 PUNT (p 0.00100, own level 0.01; also resolution-limited), test 17 PA-B (printed one-sided share 0.0020, entered 0.0040 under J1 rule 2; own level 0.0125), test 4 P1 (p 0.0030, own level 0.025), test 1 H2 (p 0.0070, own level 0.0125) and test 2 H3 (nfelo adds beyond Elo; p 0.0079, own level 0.01 in the family of five test 2 now has). The other 55 with p-values are not rejected at either level, including test 11 B (0.315; the refit constant is indistinguishable from the old one), test 2's H2 (0.0694), H1, H4 and H5 (0.7955, 0.6188, 0.7197), test 12's four hypotheses (p used 0.366, 0.5327, 0.4188, 0.4130), test 16's eight (smallest p 0.0125), test 6's two (0.283, 0.326), test 8's two (0.498, 0.562), test 17's EM-B, EM-A and PA-A (entered 0.0200, 0.0294, 1) and test 4 P2 (0.159). These sentences read the table and nothing more.

## 10. What this does not do

This document runs no test and rereads no outcome data; the runs happen in each test's own thread under its own registered rules, once each. Will gave the go for all pending confirms on 2026-12-17 at 15:49 UTC (Amendment J2), and the coordinator was asked to relay it. Spent confirms are not rerun.

## 11. Known limits

- The ledger p-values were transcribed by me from the reports named in each row, to their reported digits (three or four digits for most). The reports of tests 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18 are on open pull requests (#44/#61, #43, #52, #47, #48, #49, #50, #54, #60, #53, #59, #51, #45, #55, #57, #58, #56, #46); each thread owner can check its rows. Tests 2, 3, 4, 5, 6, 8, 11, 12, 13, 16, 17 and 18 were checked against their result documents at the heads fetched 2026-12-17 15:18 to 20:15 UTC.
- Test 15's four p-values are sign-flip p-values from a sample of 92 first-time starters, as registered.
- Test 18 and test 2 have registrations whose families were amended after their first drafts; the counts here are from the versions fetched 2026-12-17. A later amendment that changes a count needs a dated amendment here, before its data are read.
- Mixed one-sided and two-sided p-values share one alpha. A two-sided statistic at a given p is harder to reject than a one-sided one at the same p. That was each registration's own choice and is kept.

## 12. Amendment J2 (2026-12-17, 15:49 UTC): go for all pending confirms, and 2026 weeks 1-14 instead of 14-18

Will (2026-12-17 15:49 UTC): "Test weeks 1-14 not 14-18. Go for all." Reading used here, since the message is short: (a) every pending confirm run in the 18 tests is released; (b) the two tests whose sample is 2026 games, test 2 (nfelo benchmark, sample A) and test 3 (opening line), use 2026 weeks 1-14 where each test's own point-in-time rule allows week 1, in place of week 2-18 and weeks 14-18.

- **Not fresh data.** 2026 weeks 2-12 were already read descriptively for both tests (test 3's descriptive run and test 2's interim run, both 2026-12-17), so only weeks 13-14 are new to them. The change was made at Will's request after those descriptive looks. The two threads own the dated amendments to their own registrations, to be committed before they read any week 13 or 14 outcome; this amendment only records the change and the family's accounting.
- **The family does not change.** Same 70 statistics, same alpha, same rules. Only the sample label of tests 2 and 3 changes, in the ledger too.
- **Finality.** The table no longer waits for week 18 or 2027-01-13; it is final: all 70 have a p-value (test 2 H2 arrived last, at 20:22 UTC).
- **Other 2026 weeks 14-18 reservations** (the frozen simulator held-out check and the descriptive looks that other registrations leave untouched) are not changed by this amendment, since none of those is in this family; Will's message is not read as lifting them.

## 13. Amendment J3 (2026-12-23): corrections after an independent review

Will asked for a fresh review on 2026-12-22. A reviewer that had not seen the earlier conclusions checked the ledger, the arithmetic and the 18 registrations. **This amendment is written after every p-value was known.** All 70 ledger p-values matched the tests' raw output files, and a separate Holm implementation (statsmodels) gave the same seven rejections. The published table is kept unchanged in `docs/nfelo_joint_holm_table_2026-12-17.md`. No registered test was rerun and no p-value already in the ledger was changed.

**1. Two statistics were left out; M is 72.** Tempo Amendment 4 (`docs/gamesim_tempo_preregistration.md`, committed 14:56 UTC on 2026-12-17) registered the V1c backtest on 2012-2015 with two statistics, S1 and S2, "Holm over the two at 0.05" and a pass rule. J1 was committed at 15:06 and its inclusion rule admits any statistic that an amendment puts in a Holm family with a pass rule. J1 does not mention the backtest, not even as an exclusion: that was a mistake. Its results were committed at 15:39 (both p 0.0005). They enter as `T7.V1c-S1` and `T7.V1c-S2`, own family `7b`.
- Their p-values were known when they were added, so section 5's rule (a late addition comes before its data are read) is not met. The reason to add them anyway is that the inclusion rule already covered them.
- The seven earlier rejections stay and these two are rejected as well: nine at M = 72.
- V1c was chosen after its 2022-2025 result was seen; 2012-2015 is the check on other seasons. Its status in the tempo registration stays "hypothesis", and whether it enters the simulator is Will's decision.

**2. The bootstrap is too generous this far into the tail when there are few weeks.** The review simulated data with no effect and counted how often each method rejects at the joint cutoff. An exact method would match the last column:

| Statistic copied | Weeks | Percentile bootstrap rejects | t-test rejects | Joint cutoff at M = 72 |
|---|---|---|---|---|
| T3.O2-spread | 13 | 0.578% | 0.097% | 0.074% |
| T13.E3(B) | 17 | 0.457% | 0.085% | 0.078% |
| T13.E3(A) | 64 | 0.130% | 0.063% | 0.075% |

(60,000 simulated data sets per row, 15 games per week, independent normal data, each row with its own test's regression form, draw count and zero rule; `scripts/nfelo_joint_holm_size.py`. The excess is large at 13 and 17 weeks and small at 64.)
- The table now shows a second, t-test p-value ("check p") for every statistic with an entered p of 0.001 or less, from `scripts/nfelo_joint_holm_checks.py`. Where only a published interval or standard deviation exists, it is approximate and probably a little generous, because the interval comes from the same bootstrap. It is a sensitivity reading made after the results were known: the registered p-values still decide.
- With the check p-values, T3.O2-spread, T13.E3(A) and T13.E3(B) miss the joint cutoff and T18.H5 passes it (in the worse direction). All four are rejected inside their own families either way.
- Section 9 said more bootstrap draws "would settle" the resolution-limited statistics. More draws remove random noise only, not this bias, so they would not settle T3.O2-spread or T13.E3(B). No higher-draw rerun is planned.

**3. What some rejections mean.**
- **T18.H4:** the reference it beat (Ref-1, cover) uses score difference minus the *full* spread at every point of the game. Refitted on the same 2016-2018 states with the spread scaled to the share of the game played, and the same number of parameters, the simulator's advantage over all marks goes from -0.0143 (p 0.0003) to -0.0045 (p 0.32), no longer distinguishable from zero. Split after the fact, the last five minutes keep an advantage (-0.0174, p 0.002, the same size as against Ref-1) and the earlier marks do not (+0.0051, p 0.36). The registered p-value answers the registered question. These are descriptive checks made after the results were known, not new findings; a corrected reference for any future test needs its own registration.
- **T18.H5:** the simulator's live win chances are worse than nflverse's (`vegas_home_wp`), whose model was trained on seasons including these. Its registered p of 0.001 rests on 2 draws of 4,000.
- **T18.B-timeouts and T18.B-spikes** compare the simulator with real games, so a rejection is a difference from reality, not a win. Timeouts (-0.312 per late state) is a mismatch under the registered rule. Spikes (-0.046) is under the registered 0.05 size, so it is not called a mismatch.
- **T3.O2-spread:** 163 of its 192 games (weeks 2-12) had been read before; the 29 unread games give slope 0.030, p 0.245. The information-matched version of the simulator (G2) gives 0.041, p 0.033, against 0.097 for the registered version (G3).
- **T13.E3** asks only whether a quarterback rating adds to having none, and **T14.T1** compares a fitted model with one fixed hit rate.
- None of the nine is evidence of a betting edge.

**4. Text corrections.**
- T18 p-values of 0.00025 mean **0** extreme draws of 4,000, not 1 (the code floors p at 1/4,000; one draw would print 0.0005).
- T3.O2-spread's 0.0003 is (2 + 1)/10,001, so 2 draws, not about 3.
- T8.P1 is a t-test p-value; the ledger listed 4,000 resamples.
- Tests 2 and 3 used 2026 weeks 2-14; sections 2, 4, 7 and 12 say weeks 1-14.
- "Its Monte Carlo noise is as large as the p-value itself" holds for p-values resting on 0 or 1 draw. For 10 draws the noise is about a third of p. The flag and its cutoff are unchanged.

**5. Not checked by the review.** Tests 3, 5 (Part A), 13 and 14 have no committed per-game data, so their check p-values lean on published intervals or standard deviations. No simulation was rerun and upstream data were not re-examined for leakage. Test 18's Amendment 3 is in the same commit as its results, so git history cannot show that it was written first.

## 14. Note J4 (2026-12-23): T18.B-timeouts rests on a counting gap
The simulator's timeout counter left out timeouts taken after kneel-downs, while the real count includes them. Recounted on the same runs, the difference is -0.003 per late situation (p 0.95), not -0.312. The registered p-value, the family size and every decision in the table stay as registered, because a p-value is not replaced after the fact; but **this rejection should be read as an error in the test, not as a finding about the simulator**. With its p-value set to 1, the other eight rejections stand and nothing new enters (checked in `tests/test_joint_holm.py`).
