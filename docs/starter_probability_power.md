# Starter probability: power (explore seasons, before the confirm run)

Explore: 1217 games, 623 in U (51.2%). Scaled to the 1,023 confirm games the expected U is about 524; the prospective sample is about 45 games with its U share applying the same proportion.

Smallest difference with 80% power, one-sided, = (z_level + 0.842) x SE at the confirm U size (explore SD / sqrt(n)); level 0.05 and the smallest Holm level 0.0125.

| Test | SD of per-game difference (explore U) | SE at confirm U | smallest at 0.05 | smallest at 0.0125 |
|---|---|---|---|---|
| T1 | 0.6855 | 0.0300 | 0.0745 | 0.0923 |
| T2 | 11.8361 | 0.5172 | 1.2863 | 1.5946 |
| T3 | 0.0328 | 0.0014 | 0.0036 | 0.0044 |
| T4 | 0.0258 | 0.0011 | 0.0028 | 0.0035 |

In-sample mean difference on explore U (not a test): {'T1': 0.1665, 'T2': -0.2133, 'T3': -0.0006, 'T4': -0.0014}
T1 is cross-entropy (nats per game, two team-games summed), T2 squared points, T3 log density, T4 win log loss.
Prospective: about 45 games at the U share gives about 23 games in U; descriptive only.
