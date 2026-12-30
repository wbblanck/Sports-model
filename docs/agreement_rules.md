# Agreement tracker: rules and pre-registration (frozen 2026-12-04, before any sample game is played)

Will asked for this on 2026-12-04 ("is there a tab where any of the props mix, engine and TabPFN picks are also outliers?
that cross-model indication might prove interesting", then "yes and yes" to a record-only tracker). CLAUDE.md carries the
seventh exception. **It is a record, not a test of any model and not advice: no order, no stake, nothing here sets a bet.
Everything on it says "unvalidated".** The plan it grows from is the Nov 24 guide (project file
`research/agreement_signal_tracker_guide_2026-11-24.md`); where the two differ, this file rules.

## What it records
The sides that other trackers already record, joined on the **exact contract**: same game, player, stat, line and side
(Over or Under). Prop sides only: game lines (spreads, totals, moneylines) stay in the outliers tracker and cannot overlap
a player model. Each contract-side gets a label from the sources that flagged it:

| Flag | Source | What counts (each source's own frozen rules apply, unchanged) |
|---|---|---|
| M | props mix | an official 55%+ pick in `data/live/mix_record_2026.csv` (docs/mix_live_rules.md). Entry = its recorded best price |
| A | Engine A-1.0 | a paper fill (docs/engine/paper_rules.md): the official fill once the week is run, the pre-game view before. Entry = all-in Novig cost |
| B | Engine B-1.1 | the same, for B |
| T | TabPFN rule | defined below; the only side this tracker creates itself |
| O | outliers | a prop row in `data/live/outliers/records_2026.csv` (docs/outliers_live_rules.md). Entry = its recorded best price |

A label is the flags joined by `+` in the order M, A, B, T, O, for example `A`, `A+B`, `A+O`, `M+A+B+O`. The ledger
(`data/live/agreement/ledger_2026.csv`) has one row per contract-side with each flag's own entry price, venue and time.
It is **derived**: rebuilt by `python scripts/agreement_live.py build` from files the other trackers committed before
kickoff, so rerunning it adds nothing new and cannot be tuned after a result. Each build is committed, so git history shows any
change. It is not in the seal ledger: it is rebuilt from scratch, and an engine side can move from the pre-game view to the
official fill, so its rows are not append-only. The records it reads are protected where they already are (the mix records are
sealed by `scripts/seal_records.py`; engine fills have their own ledger).

Conventions:
- **Week** comes from the kickoff (US Eastern date, weeks run Tuesday to Monday, week 11 began Tue 2026-11-17), not from
  any source's own label: the outliers tracker labeled some Thanksgiving-week rows as week 11.
- **Players** are matched by full normalized name, else last name + first initial, among the game's two teams. A tie or a miss
  is left out and listed in `unmatched_2026.csv` with the reason; nothing is guessed.
- **Opposite sides.** If another source took the other side of the same player, stat and line, the row carries it in `opp`.
  Those rows stay in their label (a source's own record is not edited) and `opp` is reported, not tested.
- **Deferred, not built:** same side at a different line ("directional"), several stats for one player ("cross-market"),
  and the guide's advanced signals (edge size, independence of A and B). Each needs its own pre-registration.

## The TabPFN side rule (T)
TabPFN's forecasts (docs/props_tabpfn_price_preregistration.md, saved once before kickoff) have no price, so by themselves
they flag nothing. For the two stats it forecasts (pass_att, rush_att, full game), a prop gets a T side when:
1. its forecast is saved and the game has not started; and
2. in the newest ParlayAPI snapshot saved **before kickoff** (the S1 run's file in `data/live/parlay/`, no extra request),
   DraftKings or FanDuel has a two-sided half-point quote with de-vigged P(over) between 0.35 and 0.65 and hold under 10%;
3. for each such line, cost = the book's all-in price (American odds as break-even probability), the cheaper of DK and FD
   per side; model EV = P_T(side) / cost - 1 with P_T(over) = 1 - F(floor(line)) from the forecast's CDF, raw;
4. the side and line with the largest model EV (ties: lower line, then Over) is kept **if EV is at least 0.03**.

The 0.03 cutoff is the T1 cutoff already frozen for TabPFN's own price test; nothing was tuned. **This is not that test.**
The TabPFN price test, its sample, its prices (which include exchange venues) and its verdict (test I, then A, then T1,
O1, TO) are untouched, and nothing here may be used to change them, to pick a TabPFN version, or to decide whether its test
is run. T flags here use DK/FD only, are record-only, and count toward nothing in that file. Forecasts are read, never
written, by this tracker.

*Disclosure.* The T rule was run once, on 2026-12-04, on the week-13 forecasts saved that day and the 2026-12-03 23:00 UTC
snapshot, to check the code: 37 sides (12 pass_att, 25 rush_att). No result or close exists for them. The week-13 forecasts
and the tracker records that feed flags M, A, B and O already existed before this file was written; what did not exist is any
outcome, any close, and any grading of agreement.

## Price and close (one definition for every group)
- **Entry price** of a flag is that source's own recorded cost per $1 of payout (table above). A comparison always keeps the
  price basis fixed by using one source's price on both sides of it (see "The one look").
- **Close** = Pinnacle's last quote for the same game, player, stat and line taken at most 30 minutes before kickoff, hold
  under 10%. A moved line is "no close": nothing is converted between lines. Quotes come from the props-close snapshots and
  polls (`data/live/close/`) and from the outliers tracker's own last Pinnacle quote on its rows.
- **CLV** of a flag = Pinnacle closing fair chance of the side (power de-vig, as the outliers tracker computes it) divided by
  that flag's entry cost, minus 1. A row without a close has no CLV; it is counted and shown, never dropped or filled.
- **Result** per row from nflverse: win, loss, push, void (no stat row and no offensive snap), or pending until the game is in
  nflverse. Touchdown props count rushing plus receiving touchdowns. Profit per 1u at cost c: win (1-c)/c, loss -1, push or
  void 0. ROI is descriptive and is never part of the verdict.

## Sample and phases
- **Sample:** games kicking off on or after **2026-12-06 00:00 UTC** through week 18 (Sunday and Monday of week 13, then weeks
  14-18). Weeks 11 and 12 and the Thursday game of week 13 are the **descriptive** phase: they were visible before this file
  existed. They are shown and never counted in the one look.
- **Operations.** Nothing runs by itself and no timer or outside pinger may be added. The ledger is rebuilt when someone
  starts the Agreement workflow by hand. A row only gets a CLV if the Pinnacle close job (`props-close.yml`) and the
  outliers job were started 30 minutes or less before that game's kickoff: in weeks 11-12, 508 of 3,745 ledger rows (14%)
  had a close, and the engines' rows had the fewest. So most comparisons below will probably fail their row condition, and
  then the answer is **inconclusive**, not "no effect".

## The one look (once, after week 18)
Question: when a second source flags the same side, does the first source's own price beat the Pinnacle close by more than
when it stands alone? Each comparison holds the price basis fixed because both arms use the same source's price.

For each reference source R in {M, A, B, T} and each agreement kind, plus O against models:

| Comparison | Agree arm | Alone arm |
|---|---|---|
| R : model (R = M, A, B, T) | R's sides also flagged by at least one other model source (M, A, B or T) and not by O | sides flagged by R only |
| R : O (R = M, A, B, T) | R's sides also flagged by O (other flags allowed) | sides flagged by R only |
| O : model | O's sides also flagged by at least one of M, A, B, T | sides flagged by O only |

Nine comparisons. **Statistic:** mean CLV of R's own entry price, agree arm minus alone arm, rows with a close only, whole
games resampled with replacement (the same resampled games for both arms), 10,000 resamples, seed 7. **Family:** the
comparisons with at least 30 rows with a CLV in each arm and agree-arm rows from at least 5 sample weeks. The family is
chosen from counts alone, before any CLV is looked at. **Pass:** Holm step-down over that family at one-sided family level
0.025 (`nflbet.quant.stats.holm_levels`), p = share of resamples with a difference at or below 0. A comparison outside the
family is reported as "too few rows" and is inconclusive. "Nothing passes" is a valid result, and a pass says only that the
agreement carried a better price than standing alone, not that any side wins money.

**Power, stated before any sample data** (normal approximation; CLV standard deviation taken as 0.045, the top of what weeks
11-12 show: O 0.042 on 136 rows, A 0.040 on 323, B 0.036 on 183, M 0.023 on 90; 80% power; one-sided). Smallest difference
detectable, for one comparison alone and for one of four sharing the Holm level: 30 rows against 30, 3.3 and 3.9 points; 60
against 200, 1.9 and 2.2 points; 100 against 300, 1.5 and 1.7 points. The weeks 11-12 means, which are descriptive, are O +1.7%,
M -0.9%, B -2.2%, A -2.5%. A real difference of one or two points, the size of the whole O mean, will mostly be undetectable
in 2026.

## Reported, not tested (all labeled unvalidated)
- Per label and per week: rows, results, rows with a close, and for each flag in the label its mean CLV, share of CLV above
  zero and ROI at that flag's own cost. A label is a partition, so labels do not overlap.
- Rows with an opposite-side flag, rows with no close, unmatched outlier players, sides outside any engine market.
- The same nine comparisons on the descriptive weeks, with the interval and no verdict.
- Only dated additions are allowed (below), made before the games they touch.

## Validation (done before any live use)
- **Known answer.** On week 11 the ledger reproduces the independent hand analysis of 2026-11-25
  (`grading/outliers_week11_vs_engines`): 166 graded prop outliers (81 W, 85 L), A+O 28 graded (12 W), B+O 13 (3 W), A+B+O 19
  (12 W), and the engines' fills that are also outliers 47 (A, 24 W) and 32 (B, 15 W). The counts match exactly.
- **Unit tests** (`tests/test_agreement.py`): hand cases for the matcher, week from kickoff, grading, CLV, the TabPFN rule,
  labels and opposite sides; a planted signal (agree arm +3 points) is found, and pure noise is not.

## Not allowed
Changing a flag's rule, a cutoff, the sample start, the close definition or a comparison after reading a sample result;
adding a source or a comparison without a dated section here made before it applies; using this tracker to alter the
engines, the mix, the outliers tracker or TabPFN's own test; any timer, cron or outside pinger; any list that suggests a
bet. Only the TabPFN side is new, and only under the rule above.

## Amendments
None.

## Amendment 2026-12-18 (before any game it touches): the engines' new markets
Will asked on 2026-12-18 that the Agreement tab show every market the engines now fill (docs/engine/paper_rules_events.md, tenth exception).
- Engine A and B sides in the eight new markets enter the ledger. Engine keys are renamed to this ledger's names: `tds` becomes `td`,
  `pass_int` becomes `int`; `pass_td`, `long_rec`, `long_rush`, `long_cmp`, `pass_rush_yds` and `rush_rec_yds` keep their names.
- Grading: `pass_rush_yds` and `rush_rec_yds` are sums of the player-week columns; the three longest-play markets come from
  play-by-play (`engine.outcomes.longest`). A longest-play side on a player with no such play is a void, because how a book grades it
  is not confirmed. `td` here stays rushing + receiving touchdowns, as before; the engine's own fill grading also counts special-teams
  and fumble-recovery touchdowns, so a side can differ between the two records on those rare plays.
- **The one look does not change.** Rows in a market only the engines flag (the five above) and rows on `td`, `int` or `pass_td` that
  carry an Engine A or B flag get the phase `new_markets`: shown on the tab with their own label board, never counted in the nine
  comparisons. Outliers-only rows on `td`, `int` and `pass_td` stay in the sample as registered.

## Note 2026-12-22 (before any week-16 game): the B flag stays on Engine B-1.1
From week 16 the live Engine B paper record takes passing attempts and passing yards from Engine B-1.2 (docs/engine/paper_rules.md, amendment
2026-12-22). This tracker's B flag is defined as Engine B-1.1 and sample results have already been seen, so the flag does not move: in those two
markets the ledger skips the live `B` row and reads B-1.1's own side, which the paper record keeps beside it as `B11`. No rule, cutoff, market
or comparison here changes.

## Amendment (2026-12-23): who starts the runs
This replaces the first two sentences of "Operations" above. Since 2026-12-22 the ledger is rebuilt inside Refresh all, which
is started by hand or by the owner's cron-job.org jobs, one run per game window (docs/scheduler.md). From week 16 the same run
also saves the TabPFN forecasts the TabPFN side rule reads, on GitHub (docs/props_tracking_rules.md, amendment 2026-12-23).
The rules, the flags, the sample and the one look are unchanged.

## Amendment 2026-12-23 (Will approved: "Fix the grading only"): results of a player the stats list at another position
nflverse's stats list Travis Hunter as a cornerback while the snap counts list him at receiver. The table results are graded on dropped his stat
row and then added him back with zeros, so every prop of his was graded as if he had no catch. Results now come from `player_week.graded`, which takes
the position from the snap counts in a week he took offensive snaps at QB, RB, WR or TE. The engines' inputs still come from `player_week.build`:
nothing in a frozen engine or its forecasts changes. In 2026 he is the only player whose stats had been replaced by zeros.
*A second mistake of the same kind, found by the reviewer of this fix and corrected with it:* the table had no row for a fullback, so a fullback who played was graded
void, against the rule that only a player without an offensive snap is void. He now counts as a running back in the grading table.
- **What it changed here.** The ledger is graded afresh at each rebuild, so the first Refresh all after this change reaches `main` corrects it: the same week-11 side
  (receptions under 0.5) turns from a win into a loss, and the fullbacks' sides get a result instead of void. No flag, cost, closing-line value, sample or comparison changes.

## Amendment 2026-12-24 (written before HOU at PHI; weeks 11-15 shown for the past): rule S1, D1 and D2 are shown beside the five flags
Will, 2026-12-24: "D1 and D2, player props, prop mix should be added to the agreement". The props mix is already flag M. "Player props" is the dashboard's name for rule S1. Three flags are added, **shown and never judged here**:

| Flag | Source | What counts (each source's own frozen rule, unchanged) | Entry price |
|---|---|---|---|
| S1 | rule S1 (docs/s1_live_rules.md) | an official pick in `data/live/s1_record_2026.csv` | its recorded DraftKings price |
| D1 | rule D1 (docs/dkfd_rules_preregistration.md) | the under at DraftKings' line when it is above FanDuel's and the projection is at least 10% under it: (line - projection) / line | DraftKings' under |
| D2 | rule D2 (same file) | the under at the higher of the two books' lines when priced below -120 | that book's under |

- **What they need.** S1 needs four signals together: the books disagree, the projection, the simulator, and the price. D1 needs a line gap and a projection. D2 needs only a line gap and a price, no model.
- **The locked test does not change.** The ledger, its labels, the nine comparisons and their arms are built from M, A, B, T and O only, as registered: "flagged by A only" there still means alone among those five. The added sides are kept in
  their own file, `data/live/agreement/extra_2026.csv`, which the one look never reads.
- **D1 and D2** come from the code of their own test (`scripts/dkfd_rules.py`) on the saved DraftKings and FanDuel snapshots: the last one before kickoff that has both books. D1 uses that test's projection once the week's stats are out; before that,
  the projection the S1 run makes for a coming week, so an open D1 side is provisional, as the engines' pre-game sides are.
  An open D2 side is too: a later snapshot replaces its line and price. After the game that test has no projection for a player without a stat line, so his D1 side drops out, even if he played and the under won. In weeks 11-15 that
  left out three sides (one would have won, two were void). Their own one-time verdict after week 18 stays in their own report.
- **Same join and grading** as the other flags: exact player, stat, line and side; names matched or left out, never guessed; Pinnacle close; results from nflverse.
- **Weeks 11-15 are shown too.** Their results already existed when this was written, so every combination with these flags is descriptive, in-sample, and proves nothing.
- **They are not independent.** D1 and D2 often fire on the same line gap, S1 uses that kind of gap as one of its four signals, S1 and the props mix share the simulator, and S1 and D1 share the projection. "Two agree" can be one idea counted twice.
- They are not in the count of the 47 models (docs/crowd_forward_rules.md): that count needs a chance for every line, and D1 and D2 give none.

## Amendment 2026-12-30 (Will approved): a short name alone no longer matches a player
Where the full name misses, last name and first initial now match only if the first names can be one person's: equal, an initial or three or more letters
that begin the other, or a listed short form (`nflbet.sources.ids.same_first`), so Jermar Jefferson is no longer Justin Jefferson. This holds for the player match and for finding the
Pinnacle close. Every name already in the saved records still matches the same player.
