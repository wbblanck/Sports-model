# Week 14 recap: S1 tracker

Official picks: 5 (2-3), -1.71 units. Written from the committed tracker files and nflverse. The split is descriptive: with this few picks it can suggest causes, not establish them, and nothing here changes rule S1.

How to read it: each result is compared with what the player usually does (usage baseline). 'Toward the pick' means the part moved the stat in the direction the pick needed (smaller for an under, larger for an over), in units of the stat. Efficiency (catch or completion rate) is the part closest to luck.

| Pick | Result | Actual vs line | Model | Usage baseline | Volume | Role | Efficiency | Largest part |
|---|---|---|---|---|---|---|---|---|
| Jameson Williams receptions under 4.5 | L | 6 vs 4.5 | 3.6 | 3.6 | -0.11 | -2.58 | +0.32 | role |
| Josh Cameron receptions under 3.5 | L | 5 vs 3.5 | 2.3 | 1.9 | +0.40 | -2.59 | -0.92 | role |
| Ty Johnson receptions over 1.5 | L | 1 vs 1.5 | 2.5 | 2.5 | +0.26 | -2.10 | +0.36 | role |
| Mitchell Evans receptions under 2.5 | W | 1 vs 2.5 | 2.1 | 1.7 | +0.27 | +0.76 | -0.36 | role |
| Zay Flowers receptions under 6.5 | W | 4 vs 6.5 | 5.4 | 5.6 | +0.15 | -0.67 | +2.11 | efficiency |

## Across the week

Average part per pick, relative to the line (toward-the-pick is +):

| Group | Picks | Volume | Role | Efficiency | Model minus baseline |
|---|---|---|---|---|---|
| Won | 2 | +0.07 | +0.10 | +0.09 | -0.06 |
| Lost | 3 | +0.09 | -0.90 | +0.01 | -0.03 |
| All | 5 | +0.08 | -0.50 | +0.04 | -0.04 |

Largest part by pick: role 4, efficiency 1.
'Model minus baseline' is how far the model's projection sat from the usage baseline, toward the pick: a positive number means the model was leaning into the pick more than the player's own recent usage did.

## Picks

### Jameson Williams (): receptions under 4.5 at -160, L, actual 6

- Team pass attempts: usual 33.2, this week 34 (-0.11 toward the pick)
- Targets per team attempt: usual 0.170, this week 0.294 (-2.58)
- Catch rate: usual 0.64, this week 0.60 (+0.32)
- Line 4.5; model projected 3.6; usage baseline 3.6 (from 12 prior games); actual 6, +1.5 against the line
- Largest part: **role** (-2.58 toward the pick, in receptions)
- Game: 
- Next Gen Stats: separation 2.98 yds (weeks 1-3: 2.85); cushion 7.18 yds (weeks 1-3: 6.85)

### Josh Cameron (): receptions under 3.5 at -172, L, actual 5

- Team pass attempts: usual 31.5, this week 28 (+0.40 toward the pick)
- Targets per team attempt: usual 0.095, this week 0.214 (-2.59)
- Catch rate: usual 0.63, this week 0.83 (-0.92)
- Line 3.5; model projected 2.3; usage baseline 1.9 (from 12 prior games); actual 5, +1.5 against the line
- Largest part: **role** (-2.59 toward the pick, in receptions)
- Game: 
- Next Gen Stats: separation 3.03 yds (weeks 1-3: 2.49); cushion 6.79 yds (weeks 1-3: 5.91)

### Ty Johnson (): receptions over 1.5 at -171, L, actual 1

- Team pass attempts: usual 29.5, this week 34 (+0.26 toward the pick)
- Targets per team attempt: usual 0.102, this week 0.029 (-2.10)
- Catch rate: usual 0.83, this week 1.00 (+0.36)
- Line 1.5; model projected 2.5; usage baseline 2.5 (from 10 prior games); actual 1, -0.5 against the line
- Largest part: **role** (-2.10 toward the pick, in receptions) · decided by half a count or less
- Game: 

### Mitchell Evans (): receptions under 2.5 at -194, W, actual 1

- Team pass attempts: usual 36.7, this week 30 (+0.27 toward the pick)
- Targets per team attempt: usual 0.059, this week 0.033 (+0.76)
- Catch rate: usual 0.77, this week 1.00 (-0.36)
- Line 2.5; model projected 2.1; usage baseline 1.7 (from 12 prior games); actual 1, -1.5 against the line
- Largest part: **role** (+0.76 toward the pick, in receptions)
- Game: 

### Zay Flowers (): receptions under 6.5 at -129, W, actual 4

- Team pass attempts: usual 29.9, this week 29 (+0.15 toward the pick)
- Targets per team attempt: usual 0.271, this week 0.310 (-0.67)
- Catch rate: usual 0.69, this week 0.44 (+2.11)
- Line 6.5; model projected 5.4; usage baseline 5.6 (from 11 prior games); actual 4, -2.5 against the line
- Largest part: **efficiency** (+2.11 toward the pick, in receptions)
- Game: 
- Next Gen Stats: separation 4.15 yds (weeks 1-3: 3.16); cushion 5.59 yds (weeks 1-3: 6.62)

## Limits

- Baseline is the player's own games this season before the week (in games he played; padded with 2025 games when fewer than 2). Catch and completion rates are shrunk toward the league rate. A different baseline would move the split.
- Coverage numbers come from the newest hand-transcribed season-to-date table (`data/external/`), which includes this game when it runs through this week, and omit some coverage types.
- Not measured: man or zone coverage faced by this player, routes run, personnel, and anything in the game's film.
