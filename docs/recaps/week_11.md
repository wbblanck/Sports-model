# Week 11 recap: S1 tracker

Official picks: 1 (1-0), +0.70 units. Written from the committed tracker files and nflverse. The split is descriptive: with this few picks it can suggest causes, not establish them, and nothing here changes rule S1.

How to read it: each result is compared with what the player usually does (usage baseline). 'Toward the pick' means the part moved the stat in the direction the pick needed (smaller for an under, larger for an over), in units of the stat. Efficiency (catch or completion rate) is the part closest to luck.

| Pick | Result | Actual vs line | Model | Usage baseline | Volume | Role | Efficiency | Largest part |
|---|---|---|---|---|---|---|---|---|
| Justin Jefferson receptions under 7.5 | W | 7 vs 7.5 | 5.2 | 5.1 | -2.75 | +2.08 | -1.24 | volume |

## Across the week

Average part per pick, relative to the line (toward-the-pick is +):

| Group | Picks | Volume | Role | Efficiency | Model minus baseline |
|---|---|---|---|---|---|
| Won | 1 | -0.37 | +0.28 | -0.16 | -0.01 |
| All | 1 | -0.37 | +0.28 | -0.16 | -0.01 |

Largest part by pick: volume 1.
'Model minus baseline' is how far the model's projection sat from the usage baseline, toward the pick: a positive number means the model was leaning into the pick more than the player's own recent usage did.

## Picks

### Justin Jefferson (): receptions under 7.5 at -142, W, actual 7

- Team pass attempts: usual 27.4, this week 43 (-2.75 toward the pick)
- Targets per team attempt: usual 0.292, this week 0.209 (+2.08)
- Catch rate: usual 0.64, this week 0.78 (-1.24)
- Line 7.5; model projected 5.2; usage baseline 5.1 (from 8 prior games); actual 7, -0.5 against the line
- Largest part: **volume** (-2.75 toward the pick, in receptions) · decided by half a count or less
- Game: 
- Next Gen Stats: separation 2.51 yds (weeks 1-3: 2.70); cushion 7.16 yds (weeks 1-3: 5.37)

## Limits

- Baseline is the player's own games this season before the week (in games he played; padded with 2025 games when fewer than 2). Catch and completion rates are shrunk toward the league rate. A different baseline would move the split.
- Coverage numbers come from the newest hand-transcribed season-to-date table (`data/external/`), which includes this game when it runs through this week, and omit some coverage types.
- Not measured: man or zone coverage faced by this player, routes run, personnel, and anything in the game's film.
