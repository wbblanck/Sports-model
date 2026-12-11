# Anchored test (test A) for T-props-2 and B-1.2: pre-registration (2026-12-10)

Requested by Will (2026-12-10: "Yes", to a fit-on-2024, score-on-2025 test of whether a model adds anything on top of DraftKings' price).
Written and committed **before any anchored model is fitted or scored**. This is "test A" of `docs/props_tabpfn_price_preregistration.md`,
applied to the two list-share models; it **amends** `docs/props_tabpfn_b12_price_preregistration.md`, whose "not allowed" list forbids
recalibration or blending *after* a number is seen: here the blend is registered first, with its weights fixed by the rule below.
No price is an input to T-props-2 or B-1.2 themselves (the layer sits outside `engine/`); no pick list, no stakes, nothing live changes.

## Question
Phase 1 showed both raw models lose to DraftKings and are over-confident. Two explanations remain: the models carry no information beyond the
price, or they carry some but their raw probabilities are too extreme. A model allowed to see the price answers it.

## Anchored model (one rule, three numbers per arm, no tuning)
For arm X in {T-props-2, B-1.2}: `logit P_A(over) = a + b * logit(P_DK) + c * logit(P_X)`, where P_DK is DraftKings' multiplicative no-vig
P(over) and P_X the model's raw P(over) (clipped to 0.001-0.999), both from `data/backtests/props_price_phase1.csv` (phase 1a Action Network DK NJ,
2024-2025, and phase 1b ParlayAPI DK, 2026 weeks 5-13). **One set of (a, b, c) per arm, pooled over all six markets,** fitted by unpenalized
logistic regression of the over outcome (`y > line`). Nothing else is fitted: no per-market weights, no interaction, no EV threshold.
Reference points: (a, b, c) = (0, 1, 0) is DraftKings itself; c = 0 means the model adds nothing to the price.

## Steps and what is read
1. **Primary (descriptive, held-out):** fit on 2024 weeks 2-18, score on 2025 weeks 2-18.
2. **Second out-of-time check:** fit on 2024-2025, score on 2026 weeks 5-13 (timestamped ParlayAPI prices).
3. **Frozen weights:** the 2024-2025 fit of step 2 (same fit) is the weight set a prospective test would use; it is hashed and committed
   before any prospective forecast is scored, whether or not step 1 or 2 passes (so the choice does not depend on them).

## Statistic
Per prop, log loss of P_A minus log loss of DraftKings' no-vig P(over) (clipped 0.001-0.999); mean pooled over the six markets; week-clustered
bootstrap (season-week clusters), 10,000 resamples, seed 7, two-sided. Also: the fitted b and c with 95% week-clustered intervals from refitting
2,000 bootstrap samples of the fit weeks (seed 7); per-market gaps and the number of props and weeks (reported); the gap of the raw model for
reference. A non-significant result is read with the standard error and the smallest difference detectable at 80% power.

## Decision rule
**An arm "adds information" (is carried to the prospective test) if the step-1 interval lies entirely below 0 at level 0.05 / 2** (two arms),
**and** the step-2 mean difference is below 0. Otherwise it is not carried. Both outcomes are valid. Carrying an arm forward changes nothing
live: a prospective test A needs forecasts and prices saved before kickoff, the frozen weights above, 2,000+ props over 8+ weeks (so it is
judged in 2027), and any live record of anchored sides would need its own CLAUDE.md exception from Will. Reported, not gated: selection rules
(T1, O1, TO) are **not** run here; per the earlier plan they are judged only after test I or test A passes prospectively.

## Validation on known answers (committed before the real run, `tests/test_props_anchor.py`)
1. Planted information: outcomes drawn from a known P; "market" = P plus noise; "model" = P plus independent noise. The fit recovers b and c both
   positive and the anchored model beats the market out of sample (interval below 0).
2. Planted noise: the "model" is independent noise. c is near 0 (interval contains 0) and the anchored model is level with the market.
3. Planted over-confidence: the "model" is the truth stretched away from 0.5; the fit shrinks it (c below 1 in the implied total slope) and beats the
   raw model.
4. Hand cases: logit and its inverse, the fit on a tiny separable-free set against the closed-form two-parameter case.

## Not allowed
Changing the form, the pooling, the arms, the threshold, the seasons or the level after a number is seen; adding features (market, line size,
week, injury flags); tuning anything on 2025 or 2026; using the 2026 weeks 11-13 results from the earlier B-1.2 work for any choice; any
cron or polling job.

## Disclosure
Read before this file: the phase 1 tables (`docs/props_tabpfn_b12_price_phase1.md`), including calibration bins and disagreement buckets on the same
2024-2025 and 2026 data now used to fit and score. So 2025 is not a clean unseen season for the raw models, but the anchored fit has not been
seen; the information-timing caveat stands (Action Network lines have no timestamps; DraftKings' near-close lines carry late injury news the models
cannot see), and a pass here would not remove it.

## Amendment 2026-12-10 (before any real fit): a market-only comparator
While validating on planted data, a noisy "market" plus an unrelated "model" still showed the anchored model beating the market, because
the fit re-scaled the market's own over-confidence (b below 1). So "anchored beats DraftKings" alone could credit the model for what is only a
recalibration of DraftKings. Added, fixed before any real number exists:
- **Comparator M:** `logit P_M = a + b * logit(P_DK)` (the same fit with c held at 0), fitted on the same rows.
- **Decision rule (replaces the one above):** an arm "adds information" if, at level 0.05 / 2, the step-1 interval for **anchored minus DraftKings**
  lies entirely below 0 **and** the interval for **anchored minus comparator M** lies entirely below 0 (the model adds something beyond
  re-scaling the market), **and** the step-2 mean of anchored minus M is below 0. Reported: M minus DraftKings, so a recalibration-only gain is visible.
- Validation 2 now also requires: with an unrelated model, anchored minus M is about 0 although anchored minus the market is negative.

## Result (2026-12-10; `docs/props_anchored_results.md`)
Run once by `scripts/props_anchor.py`, committed before it ran; no change to the form, arms or rule.
- **Neither model adds information on top of the price.** Step 1 (fit 2024, score 2025): the weight on the model is c = 0.002 for T-props-2
  (95% interval -0.13 to +0.13) and 0.023 for B-1.2 (-0.11 to +0.14). Anchored minus market-only is +0.0000 for both (intervals include 0). Step 2 (fit 2024-2025,
  score 2026 weeks 5-13): c = -0.012 and +0.012; anchored minus market-only +0.0001 and -0.0000. **Neither arm is carried.**
- Anchored minus DraftKings itself is -0.0020 (-0.0029 to -0.0012) in both arms on 2025 and -0.0027/-0.0028 on 2026, but the market-only re-scaling
  gives the same gain (-0.0020 and -0.0028): the whole gain is DraftKings' own probabilities re-scaled (a = -0.075, b = 1.197 on 2024; b above 1 means
  stretching them away from 50/50, a below 0 means fewer overs than priced), not anything from the models.
- Not a test and not pursued: the re-scaling gain was found in this data after the run was registered, so it is a hypothesis only. It would need its own
  pre-registration and a prospective test, and it is a statement about DraftKings' prices, not about the models.
- The frozen weight set (2024-2025 fit) is saved in `data/backtests/props_anchor_weights_2024_25.json` per step 3; nothing prospective is scored with it.
