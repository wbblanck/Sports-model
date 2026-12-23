# House-cut (de-vig) methods compared on saved prices

DraftKings, FanDuel and Pinnacle two-way prop prices, 2026 weeks 10-15 (scripts/devig_compare.py). Prices only: no method was scored against results. Difference in P(over), percentage points.

```
venues in store: {'dk': 3128, 'fd': 2655, 'pinn': 1352} distinct quotes: 1233
quotes 1233 median house cut 5.85
proportional  vs proportional: mean 0.000 pts, 95th pct 0.000, max 0.000; favorites over 60% (n=369): mean 0.000
additive      vs proportional: mean 0.433 pts, 95th pct 0.938, max 1.478; favorites over 60% (n=369): mean 0.794
Shin          vs proportional: mean 0.433 pts, 95th pct 0.938, max 1.478; favorites over 60% (n=369): mean 0.794
power         vs proportional: mean 0.667 pts, 95th pct 1.446, max 2.334; favorites over 60% (n=369): mean 1.225
odds ratio    vs proportional: mean 0.463 pts, 95th pct 1.002, max 1.617; favorites over 60% (n=369): mean 0.850
probit        vs proportional: mean 0.457 pts, 95th pct 0.989, max 1.589; favorites over 60% (n=369): mean 0.838
largest Shin - additive difference: 2.7755575615628914e-16
largest odds ratio - probit difference, pts: 0.029
worst case (lowest of the six for the over) vs proportional, mean pts: 0.371
```
