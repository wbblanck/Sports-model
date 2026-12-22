# nfelohfa replicated out of time: pre-registration (v2, 2026-12-17)

Requested by Will (2026-12-17: "All of them", "Each test should have its own thread"; this is nfelo candidate test 12). **v2 (same day, before any data were read):** Will asked how an expert in the repo and the field would draft it and chose the full expert design on a decision card (2026-12-17 06:30 UTC). v1 (PR #55's first commit) used nfelo's qbelo ratings, one margin family and one confirm era; v2 replaces it.
**Status: nothing below has been run and no outcome data were read to write it.** The test runs only after Will says so. Analysis only: no pick list, no betting claim. Numbers quoted come from committed files or from the review `audit/nfelo_repos_review_2026-12-16/nfelohfa.md` (project files, not in this repo) and are marked.

## Question
nfelohfa fits its weights on random splits of all seasons, so its published lift is in-sample. With every fitted number refit on earlier seasons only, and ratings that are strictly pre-game, (a) does its home-field estimate predict the margin better than a plain constant, and (b) does it explain what the closing line misses?

## Licence and files
nfelohfa and nfeloqb have no licence file: methods may be read, code may not be copied. Everything is re-implemented from the written description (review sections 2-3). No nfelo file is committed. `estimated_hfa.csv` and `qb_elos.csv` (qbelo) are read at run time into scratch for known answer 4 and a descriptive arm only; only aggregates are saved. Team codes OAK/SD/STL/LAR are mapped to ours before joining.

## Ratings (our own, strictly pre-game)
Plain Elo from `src/nflbet/ats/elo.py` (`run`), constants frozen in `data/backtests/elo_constants.json` (K 25, H 35, c 0.5, fitted on 2016-2020), ratings from 1999 using only earlier games. Rating-based margin `m_g` = fair home margin of the frozen score model (`means`, frozen b, league scoring level) at gap d = R_home - R_away **with H = 0**, so no home-field term enters `m_g`. Residual `e_g = result - m_g`. Frozen H (35) and K shape the ratings themselves; this circularity is disclosed. Descriptive arm Rq: the same tests with nfelo's qbelo ratings ((qbelo_pre + qb_adj - 1505)/25) loaded at run time; qbelo is fit by its author on 2009 onward in one pass, so Rq is not out of time and is never in the family.

## Arms (only the home-field term differs; projection = m_g + HFA_g)
- **C (control, the null):** HFA = mean of `e_g` over the five seasons before S (regular season, non-neutral, 2020 dropped). Same window convention as test 11 (home-field constant). Descriptive controls: plug 2.5; mean of all earlier seasons.
- **L (ridge flags):** HFA_g = h0 + sum_k w_k x flag_k,g, with h0 free and the six flags penalised, fit on all earlier seasons by weighted ridge (`sum w^2` penalty lambda). Flags standardised to unit SD on the training set. One hyperparameter lambda, chosen in {10, 30, 100, 300, 1000} x (training games / 1000) by rolling-origin squared error on 2016-2020 and then frozen.
- **R (faithful nfelohfa):** the repository's pipeline, all parameters refit on earlier seasons, run on our Elo `e_g`.
  *Base path:* weekly mean of `e_g` (regular season, non-neutral, 2020 dropped); for week index i below `kick_in x reg_weeks` the path sits at `level`; after that an OLS trend of the previous `reg_weeks` weekly means (current week excluded) is blended into an EMA with weight 2/(level_weeks+1) scaled by min(i/reg_weeks, 1); path lagged one more week; 2020 = 0.25; playoffs carry forward. *Base refit:* grid kick_in {.25,.5,.75,1} x level 2.15-2.60 step .05 x level_weeks 1-20 x reg_weeks 225-299, objective MAE of `m_g + base` against the result on the training frame.
  *Flags and combiner:* as C below, `HFA = base x (1 + F_pos - F_neg)`, contribution `c_i = flag_i x weight_i`, `F_pos = 2 x (1 - prod(1 - min(c_i/2, 1)))`, `F_neg = 1 x (1 - prod(1 - min(|c_i|, 1)))` (the published constants c_pos 2.0, c_neg 1.0, origin undocumented, not refit).
  *Weights:* bounded [-1, 1], RMSE objective, SLSQP (ftol 1e-9, maxiter 500) started at 0; the repo's reduction of many fits to one vector is undocumented, so: median over 200 random 60/40 splits of the training games (seed 20261217), all six flags always in.

**The six flags (same in L and R, all known before kickoff):** `home_bye`, `away_bye` (week more than one after the team's previous game; week 1 = 0); `home_time_advantage` (round of |kickoff - away team's optimal hour| - |kickoff - home team's optimal hour|, optimal = 14:00 ET + zone offset ET 0, CT 1, MT 2, PT 3); `dif_surface` (home and away usual surfaces differ and the game is on the home team's usual surface); `div_game`; `week_1`.
Choices where the repository is silent (fixed now): (1) zone by franchise and season. ET: BUF MIA NE NYJ NYG PHI WAS BAL PIT CLE CIN DET IND JAX TB CAR ATL. CT: CHI GB MIN KC DAL HOU TEN NO and the Rams through 2015. MT: DEN ARI. PT: SF SEA LV/OAK LAC/SD and the Rams from 2016. Kickoff `gametime` is read as Eastern, verified in known answer 3. (2) natural = grass, dessograss; any other listed value = artificial (list: grass, dessograss, fieldturf, astroturf, sportturf, a_turf, matrixturf, astroplay; anything else stops the run); missing = flag 0. Usual surface = most-played home surface that season (a schedule fact); a team-season without home games takes the previous season's value, never a later one. (3) Fit and score frame: regular season, non-neutral, played, 2020 dropped, weeks 1-18 (week 1 is in, because a week-1 flag needs it). Descriptive variant: unfiltered fit frame as the repo did. (4) Schedule fields and closing spread (`spread_line`, home perspective) come from the frozen snapshot `schedules.parquet` (`/mnt/project-files/data_snapshots/nflverse_cache_2026-12-10/`, hashes in `SHA256SUMS.txt`); only seasons 2025 and earlier are read.

## Walk-forward and seasons
For scored season S, every fitted number (base grid, weights, ridge, control window) uses games with season < S only; base-path weeks inside S use only earlier weeks. Expanding window from 1999. Nothing is tuned on a confirm season.

| Role | Seasons | Use |
|---|---|---|
| Elo warm-up | 1999-2004 | Ratings only |
| Choose lambda (rolling origin) | 2016-2020 | L's lambda only; descriptive otherwise |
| Explore | 2016-2020 and 2021 | Scored, descriptive; also the code dry run |
| Confirm A | 2010-2015 | One look |
| Confirm B | 2022-2025 | One look; repeat look for the project (simulator confirm, nfelohfa review) |
| 2026 | none read | Declared descriptive fresh look after week 18 and after the 2027-01-13 simulator check, with weights fit through 2025; not in the family |

## Hypotheses: four, Holm at 0.05 family-wise, one-sided
For X in {L, R}:
- **HM(X):** X's projection has lower squared error than C's. Paired per-game difference d = (result - m_g - HFA_C)^2 - (result - m_g - HFA_X)^2, mean over games, interval above 0 = X better.
- **HQ(X):** X's deviation from the control explains what the close misses. OLS of (result - spread_line) on delta_g = HFA_X,g - HFA_C,g (with intercept); pass if the coefficient interval is above 0. (Isolates the home-field term from the ratings, which carry their own information against the close.)

Each hypothesis passes only if **both** confirm samples (A and B) pass: hypothesis p-value = larger of the two sample p-values (intersection-union). Holm over the four p-values: smallest at 0.0125, then 0.0167, 0.025, 0.05, stop at the first failure. Interval: percentile bootstrap, 10,000 resamples of whole season-week clusters, seed 20261217 (`engine.scoring.paired_bootstrap`, `quant.stats.holm_levels`). One sample passing and not the other is reported "did not replicate". "Nothing passes" is a valid result.

**Descriptive (reported, never selected on):** RMSE/MAE of C, L, R, Rq, plug 2.5, by season, explore and both confirm eras; R versus L head to head; **per-flag out-of-time effects**: for each flag, L's fold coefficients and the on/off difference in `e_g - HFA_C` with week-cluster 95% intervals and n_on per sample; published `estimated_hfa.csv` scored on the same games (in-sample weights, shows the in-sample versus out-of-time gap); base-only R versus C; variants: one SLSQP on all training games instead of the median of 200 splits, unfiltered fit frame; slope of the margin on (R_home - R_away) over 25 as a scale check.

## Known answers first (before any real-data fit is used)
1. **Planted signal / noise (L and R):** synthetic league, rating gap, true HFA 2.0 + 1.0 x flag, noise SD 13. Refit recovers the flag's sign and size; HM(L) passes at large effect and n about 1,000; with the flag effect 0, a pass occurs in no more than the nominal share of 200 replications. Planted close test: synthetic close = rating + 2; result = close + beta x delta + noise; HQ passes at beta 2, not at 0 (same replication rule). The bootstrap helper returns the known interval on a hand case.
2. **Hand cases:** Bliss combiner (away_bye alone gives HFA 0; two contributions of 1.0 give factor 2.5; cap at c_pos); bye flag on a three-team toy schedule; Elo hand case and no-look-ahead already in `tests/test_elo.py` are rerun, and `m_g` at gap 0 equals 0.
3. **Data checks that read no outcomes:** the qbelo join covers 100% of regular-season games 1999-2025 after code mapping (else Rq is dropped, the family unaffected); `gametime` is Eastern (Pacific-time late games show 16:05-16:25); surface values are all in the listed set.
4. **Reproduction of the published file** (qbelo ratings, published parameters level 2.45, level_weeks 3, reg_weeks 276, kick_in 1.0, weights 0.408 / -1.000 / 0.173 / 0.345 / -0.405 / -0.635, Bliss 2.0/1.0): my `hfa_base` and `hfa_adj` for 2015-2019 match the published `estimated_hfa.csv` within 0.005. If not, stop and report; arm R is not run on a pipeline that does not reproduce the published one.
If 1-4 fail, nothing is run and the failure is reported.

## Power (computed 2026-12-17; planted-effect arithmetic, not a forecast)
Stand-ins, not new data: residual SD 12.5 (Elo margin MAE 9.964 / 0.798, committed batch figure), SD of margin minus close 11.95 (close MAE 9.54 / 0.798), n_A about 1,500 (6 seasons, about 250 non-neutral games each, recounted at run), n_B about 1,064 (review count). Level one-sided 0.0125 (first Holm step). The margin test has SE = 2 x 12.5 x RMS(delta) / sqrt(n), delta = HFA_X - HFA_C; RMS(delta) is not known before the fit, so three values are shown. D = true mean gain in points squared. Joint = power in A times power in B.

| D | RMS 0.5 A / B / joint | RMS 0.7 A / B / joint | RMS 1.0 A / B / joint |
|---|---|---|---|
| 0.25 | 7% / 6% / 0.4% | 5% / 4% / 0.2% | 3% / 3% / 0.1% |
| 0.5 | 24% / 17% / 4% | 13% / 10% / 1% | 7% / 6% / 0.4% |
| 1.0 | 80% / 64% / 52% | 49% / 35% / 17% | 24% / 17% / 4% |
| 2.0 | 100% / 100% / 100% | 99% / 93% / 92% | 80% / 64% / 52% |

Smallest D at 80% power per sample: RMS 0.5: 1.00 (A), 1.18 (B); RMS 0.7: 1.39, 1.65; RMS 1.0: 1.99, 2.36. For scale, a gain of 1.0 points squared is about 0.04 RMSE points.
Close test: SE of the coefficient = 11.95 / (sqrt(n) x SD(delta)). With SD(delta) 0.7: SE 0.44 (A), 0.52 (B), smallest coefficient at 80% power 1.36 (A), 1.61 (B); coefficient 1.0 (the close misses the whole home-field deviation) gives A 51%, B 37%, joint 19%; coefficient 2.0 gives joint 93%. With SD(delta) 0.4: smallest coefficient 2.38 (A), 2.82 (B); coefficient 1.0 gives joint 2%.
Reading: the design cannot resolve small gains. "Indistinguishable" below these sizes is by design and is not evidence of no effect; the per-flag descriptive estimates are the other output. The two samples are tested separately because pooling would hide an era change.

## Disclosures
- **Seen before this pre-registration** (review, agent run on published in-sample weights): 2022-2025 RMSE 12.7166 (adjusted), 12.7287 (base), 12.7215 (static 2.5), and 2022-2025 on/off flag differences. Nothing from the out-of-time refits, our Elo, or 2010-2015 has been seen for this test. Confirm B is also a repeat look for the project.
- Elo constants (K, H, c, b) were fit on 2016-2020 and are applied to 2010-2015: era risk disclosed (rules and scoring changed).
- Our Elo includes no quarterback term; nfelo's qbelo does (arm Rq). A gap between R and Rq mixes the ratings and the data vintage.
- The 2020 value 0.25, the base grid ranges and c_pos/c_neg come from the repository and may have been set with later data; left as published.
- My implementation of R may differ from the original where the description is silent (ties, initial values, the reduction rule); known answer 4 checks this on 2015-2019 only.
- Not read for this design: the home-field / time-zone studies the article cites (Foreman 2013 thesis on byes, two PubMed/PMC papers on circadian performance). The nfelo article itself was read on 2026-12-17, see Amendment 1.
- Not in this test: the simulator, nfelo's other repos, betting claims, 2026 outcomes.

## Order of work (after Will says go)
1. Known answers 1-4. 2. Explore 2016-2021: choose lambda, score, report (changes no rule). 3. Fit folds for 2010-2015 and 2022-2025 (reads outcomes before each scored season only); write `data/backtests/nfelohfa_wf_frozen.json` (parameters, weights, lambda, seeds, snapshot hash) and commit it before scoring. 4. Score confirm A and B once; write `docs/nfelohfa_walkforward_results.md`. Files to be added when run: `scripts/nfelohfa_walkforward.py`, `tests/test_nfelohfa_walkforward.py`. A bug found after this commit gets a dated amendment here, with its effect shown, before the confirm run.

## Amendment 1 (2026-12-17, before any data were read): the nfelo article
Read through Firecrawl (the sandbox blocks nfeloapp.com; Will approved access). "A Further Exploration of Home Field Advantage in the NFL", nfelo, 2021-12-20, text only (its tables and weight charts are images and were not read). **No rule above changes.** What it settles and adds:
- **Weight reduction (was undocumented):** the article trains 20,000 models on random train/test splits and says averaging the weights is effectively training on 100% of the data; the published weight is therefore a central value of that distribution. My median over 200 splits is the same kind of summary; kept as written, and variant V1 (one fit on all training games) is the other reading.
- **Their evidence and comparators:** target is margin minus an opponent-adjusted neutral-field expected margin (our `m_g` plays that role), loss RMSE, comparators a flat 2.5 and the rolling base alone, 1999-2020 data, test sets random subsets of the same seasons (in-sample in time). They state the lift is small and positive in a majority of test sets and call the overfitting risk acceptable. Plug 2.5 and base-only R stay descriptive here; the primary null is C (the stronger, recent constant).
- **Drift the article itself reports:** the surface effect "inverted briefly in 2010 and in 2020", bye value fell over time and turned negative for home teams in recent seasons, HFA declined over time. This supports testing the two eras separately; it is not used to choose any rule.
- **Cited studies not read:** Foreman 2013, and the circadian-performance papers the article links. Not needed for any rule here, which uses the repository's flag definitions.

## Amendment 2 (2026-12-17, after Will's go and before any real outcome was read): implementation details fixed
Written while building the code, before the first real-data run. These close gaps in the text above; none changes a hypothesis, sample, level or pass rule.
- **Training frames start in 2005** (Elo warm-up 1999-2004 is ratings only, as the table says); the line "expanding window from 1999" is read that way. Confirm A's first fold (2010) therefore trains on 2005-2009, and R's base grid (reg_weeks 225-299) sits at its level there because fewer weeks exist.
- **Library and files:** code is `src/nflbet/ats/hfa_wf.py`, driver `scripts/nfelohfa_walkforward.py`, tests `tests/test_nfelohfa_walkforward.py` (known answers 1-2 synthetic, 9 tests pass before any real data).
- **Surface strings:** the snapshot holds `grass ` (trailing space) and empty strings. Values are stripped and lower-cased; empty = missing (flag 0). Anything else outside the listed set stops the run. (Counts of the strings were read; no outcome.)
- **L:** unweighted ridge on flags standardised by training mean and SD, intercept unpenalised; lambda_eff = lambda x training games / 1000.
- **R grid:** first minimum in the order kick_in, level_weeks, level (within each reg_weeks, reg_weeks ascending, strict improvement needed to replace).
- **Tests:** one-sided p = share of 10,000 cluster resamples with mean (or slope) <= 0; same seed 20261217 for every test; intervals reported at 95% two-sided and at the first Holm level 0.0125 (one-sided lower bound). The closing-line response is `result - spread_line` (nflverse `spread_line`, positive = home favoured; the sign is checked in known answer 5).
- **Known answers on real data (added):** (5) on 2016-2020 the correlation of `spread_line` with `result` is positive (above 0.3), which fixes the sign; (6) the published flag columns in `estimated_hfa.csv` are compared with mine on 2015-2019 regular-season games (reported share equal per flag; description of any disagreement, no rule changes); (7) the share of Pacific-team home games in `gametime` at 16:00 or later is above 60% (shows the clock is Eastern).
- **V2 (unfiltered fit frame) is not run:** the repository's treatment of neutral sites and playoffs inside the fit is not specified well enough to implement without guessing. V1 (single fit on all training games) is run as described.
- **Rq (qbelo ratings, descriptive):** rating margin = (qbelo_home_pre + qb_home_adj - qbelo_away_pre - qb_away_adj)/25, joined to the schedule on season, week and franchise-mapped team pair; same arms C, L, R, same folds, reported only if the join covers every regular-season game 1999-2025.
- **Plan if known answer 4 fails:** arm R is not run, the family has the two hypotheses for L only (Holm levels 0.025 and 0.05), and this is stated first in the results.
