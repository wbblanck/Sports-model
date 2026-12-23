# Test N: baselines chosen on 2022-2023, and power

Written by `scripts/engine_test_new.py --baselines`. Constants fitted on 2018-2021. No 2024-2025 row and no price
was read. Engine accounting violations on 2022-2023: none; six original Engine A markets unchanged with the
event layer on: yes.

## Every candidate tried (mean score on 2022-2023, lower is better; the lowest is frozen)

| Engine | Market | Rows | B1 | B2 | B3 | BS | B5 | E3 | E5 | Chosen |
|---|---|---|---|---|---|---|---|---|---|---|
| Engine A-1.0 (events-0.1) | anytime TD | 5,992 | 0.6243 | 0.6836 | 0.6255 | 0.5577 | 0.5562 | 0.5596 | 0.5556 | **E5** |
| Engine A-1.0 (events-0.1) | passing TDs | 1,088 | 0.6042 | 0.6156 | 0.5847 | 0.5704 | 0.5926 | 0.5710 | 0.5965 | **BS** |
| Engine A-1.0 (events-0.1) | interceptions thrown | 1,088 | 0.4669 | 0.4918 | 0.4611 | 0.4387 | 0.4250 | 0.4274 | 0.4256 | **B5** |
| Engine A-1.0 (events-0.1) | longest reception | 4,738 | 7.8724 | 7.5944 | 7.3160 | 7.1388 | 7.2063 | 7.0299 | 7.0736 | **E3** |
| Engine A-1.0 (events-0.1) | longest rush | 2,029 | 6.3714 | 6.1471 | 6.0991 | 5.9264 | 5.9072 | 5.8805 | 5.8485 | **E5** |
| Engine A-1.0 (events-0.1) | longest completion | 1,088 | 11.1422 | 9.8455 | 9.3491 | 9.0143 | 8.8878 | 8.7796 | 8.7338 | **E5** |
| Engine A-1.0 (events-0.1) | passing + rushing yards | 1,088 | 120.1635 | 76.3914 | 55.6328 | 55.2869 | 56.5099 | 48.7618 | 51.3440 | **E3** |
| Engine A-1.0 (events-0.1) | rushing + receiving yards | 5,721 | 23.3989 | 20.8178 | 20.1218 | 19.8726 | 20.3507 | 19.3404 | 19.7830 | **E3** |
| Engine B-1.1 | passing + rushing yards | 266 | 123.8263 | 51.8408 | 50.1323 | 50.4878 | 51.7928 | 51.2270 | 50.8780 | **B3** |
| Engine B-1.1 | rushing + receiving yards | 775 | 27.2370 | 23.9619 | 23.3098 | 23.3173 | 24.0014 | 22.8524 | 23.7772 | **E3** |

## Power (engine against the chosen baseline on 2022-2023; descriptive, not the test)

Smallest true difference detected 8 times in 10, from the week-clustered standard error on 2022-2023 (36 weeks, as
2024-2025 has). Strict = the first Holm step, 0.05 / 10 = 0.0050; 0.05 = the last step.

| Engine | Market | Rows | Score | Baseline | Engine | Engine minus baseline | Detectable, strict | Detectable, 0.05 |
|---|---|---|---|---|---|---|---|---|
| Engine A-1.0 (events-0.1) | anytime TD | 5,992 | log loss | 0.5556 | 0.5469 | -0.0087 | 0.0063 (1.1%) | 0.0048 (0.9%) |
| Engine A-1.0 (events-0.1) | passing TDs | 1,088 | CRPS | 0.5704 | 0.5622 | -0.0082 | 0.0292 (5.1%) | 0.0224 (3.9%) |
| Engine A-1.0 (events-0.1) | interceptions thrown | 1,088 | CRPS | 0.4250 | 0.4296 | +0.0047 | 0.0184 (4.3%) | 0.0141 (3.3%) |
| Engine A-1.0 (events-0.1) | longest reception | 4,738 | CRPS | 7.0299 | 6.8906 | -0.1393 | 0.0778 (1.1%) | 0.0597 (0.8%) |
| Engine A-1.0 (events-0.1) | longest rush | 2,029 | CRPS | 5.8485 | 5.7555 | -0.0931 | 0.1641 (2.8%) | 0.1260 (2.2%) |
| Engine A-1.0 (events-0.1) | longest completion | 1,088 | CRPS | 8.7338 | 8.4085 | -0.3253 | 0.5128 (5.9%) | 0.3937 (4.5%) |
| Engine A-1.0 (events-0.1) | passing + rushing yards | 1,088 | CRPS | 48.7618 | 47.4058 | -1.3560 | 4.1120 (8.4%) | 3.1573 (6.5%) |
| Engine A-1.0 (events-0.1) | rushing + receiving yards | 5,721 | CRPS | 19.3404 | 18.8823 | -0.4581 | 0.3212 (1.7%) | 0.2466 (1.3%) |
| Engine B-1.1 | passing + rushing yards | 266 | CRPS | 50.1323 | 44.4101 | -5.7222 | 4.1845 (8.3%) | 3.2130 (6.4%) |
| Engine B-1.1 | rushing + receiving yards | 775 | CRPS | 22.8524 | 22.0236 | -0.8288 | 0.8222 (3.6%) | 0.6313 (2.8%) |
