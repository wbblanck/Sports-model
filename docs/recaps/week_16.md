# Week 16 recap: S1 tracker

Official picks: 4 (2-2), -0.61 units. Written from the committed tracker files and nflverse. The split is descriptive: with this few picks it can suggest causes, not establish them, and nothing here changes rule S1.

How to read it: each result is compared with what the player usually does (usage baseline). 'Toward the pick' means the part moved the stat in the direction the pick needed (smaller for an under, larger for an over), in units of the stat. Efficiency (catch or completion rate) is the part closest to luck.

| Pick | Result | Actual vs line | Model | Usage baseline | Volume | Role | Efficiency | Largest part |
|---|---|---|---|---|---|---|---|---|
| Brevyn Spann-Ford receptions under 2.5 | L | 6 vs 2.5 | 1.5 | 1.6 | -0.48 | -2.67 | -1.30 | role |
| Savion Williams receptions under 3.5 | L | 6 vs 3.5 | 2.3 | 2.4 | -0.38 | -3.07 | -0.12 | role |
| Sam LaPorta receptions under 4.5 | W | 3 vs 4.5 | 3.7 | 3.9 | +0.08 | +1.27 | -0.47 | role |
| Samaje Perine receptions under 3.5 | W | 3 vs 3.5 | 1.4 | 1.2 | +1.03 | -2.88 | +0.06 | role |

## Across the week

Average part per pick, relative to the line (toward-the-pick is +):

| Group | Picks | Volume | Role | Efficiency | Model minus baseline |
|---|---|---|---|---|---|
| Won | 2 | +0.16 | -0.27 | -0.04 | -0.00 |
| Lost | 2 | -0.15 | -0.97 | -0.28 | +0.02 |
| All | 4 | +0.00 | -0.62 | -0.16 | +0.01 |

Largest part by pick: role 4.
'Model minus baseline' is how far the model's projection sat from the usage baseline, toward the pick: a positive number means the model was leaning into the pick more than the player's own recent usage did.

## Picks

### Brevyn Spann-Ford (): receptions under 2.5 at -158, L, actual 6

- Team pass attempts: usual 35.7, this week 41 (-0.48 toward the pick)
- Targets per team attempt: usual 0.064, this week 0.146 (-2.67)
- Catch rate: usual 0.68, this week 1.00 (-1.30)
- Line 2.5; model projected 1.5; usage baseline 1.6 (from 14 prior games); actual 6, +3.5 against the line
- Largest part: **role** (-2.67 toward the pick, in receptions)
- Game: 
- Next Gen Stats: separation 4.26 yds (weeks 1-3: 3.76); cushion 4.47 yds (weeks 1-3: 3.77)

### Savion Williams (): receptions under 3.5 at -155, L, actual 6

- Team pass attempts: usual 34.7, this week 38 (-0.38 toward the pick)
- Targets per team attempt: usual 0.096, this week 0.211 (-3.07)
- Catch rate: usual 0.73, this week 0.75 (-0.12)
- Line 3.5; model projected 2.3; usage baseline 2.4 (from 9 prior games); actual 6, +2.5 against the line
- Largest part: **role** (-3.07 toward the pick, in receptions)
- Game: 
- Next Gen Stats: separation 3.23 yds (weeks 1-3: 3.98); cushion 5.20 yds (weeks 1-3: 5.56)

### Sam LaPorta (): receptions under 4.5 at -158, W, actual 3

- Team pass attempts: usual 32.8, this week 32 (+0.08 toward the pick)
- Targets per team attempt: usual 0.181, this week 0.125 (+1.27)
- Catch rate: usual 0.65, this week 0.75 (-0.47)
- Line 4.5; model projected 3.7; usage baseline 3.9 (from 14 prior games); actual 3, -1.5 against the line
- Largest part: **role** (+1.27 toward the pick, in receptions)
- Game: 

### Samaje Perine (): receptions under 3.5 at -132, W, actual 3

- Team pass attempts: usual 36.9, this week 24 (+1.03 toward the pick)
- Targets per team attempt: usual 0.043, this week 0.167 (-2.88)
- Catch rate: usual 0.77, this week 0.75 (+0.06)
- Line 3.5; model projected 1.4; usage baseline 1.2 (from 14 prior games); actual 3, -0.5 against the line
- Largest part: **role** (-2.88 toward the pick, in receptions) · decided by half a count or less
- Game: 

## Limits

- Baseline is the player's own games this season before the week (in games he played; padded with 2025 games when fewer than 2). Catch and completion rates are shrunk toward the league rate. A different baseline would move the split.
- Coverage numbers come from the newest hand-transcribed season-to-date table (`data/external/`), which includes this game when it runs through this week, and omit some coverage types.
- Not measured: man or zone coverage faced by this player, routes run, personnel, and anything in the game's film.
