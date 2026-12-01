# Federal Budget Explorer — index build report
Generated 2026-12-01 22:42 UTC

| metric | value |
|---|---|
| sources missing this run | none |
| omb budget year | 2027 |
| omb channel | seed |
| omb as of | 2026-12-01 |
| omb accounts | 4470 |
| omb accounts in index | 3227 |
| omb index by type | expenditure: 2,139, receipt: 1,022, allowance: 8, proposed: 58 |
| omb index linkable | 1927 |
| omb treasury code inferred | 145 accounts (not linked), e.g. 036-0139, 000-0174, 000-0474, 000-0110, 010-8123, 012-0113, 012-0123, 012-0503 |
| total outlays fy2025 usd | $7.011T |
| index outlays fy2025 usd | $7.011T |
| total budget authority fy2025 usd | $7.602T |
| total outlays fy2027 requested usd | $8.093T |
| dod budget year | 2027 |
| dod stale | False |
| dod channels | r1: rebuilt from the published defense_lines.csv.gz of 2026-12-01 (comptroller files not reachable from this build host), p1: rebuilt from the published defense_lines.csv.gz of 2026-12-01 (comptroller files not reachable from this build host), o1: rebuilt from the published defense_lines.csv.gz of 2026-12-01 (comptroller files not reachable from this build host), m1: rebuilt from the published defense_lines.csv.gz of 2026-12-01 (comptroller files not reachable from this build host), c1: rebuilt from the published defense_lines.csv.gz of 2026-12-01 (comptroller files not reachable from this build host), rf1: rebuilt from the published defense_lines.csv.gz of 2026-12-01 (comptroller files not reachable from this build host) |
| dod lines | 3080 |
| dod lines all zero dropped | 132 |
| dod lines memo | 15 |
| dod exhibits missing |  |
| dod lines by exhibit | C-1: 318, M-1: 290, O-1: 394, P-1: 903, R-1: 1,163, RF-1: 12 |
| dod request total usd | $1.450T |
| dod request discretionary usd | $1.072T |
| dod request mandatory usd | $347.3B |
| dod enacted spend plan usd | $144.6B |
| dod request by exhibit usd | C-1: $31.3B, M-1: $205.1B, O-1: $430.8B, P-1: $413.1B, R-1: $343.7B, RF-1: $26.3B |
| dod split mismatches | 0 |
| dod unmapped accounts |  |
| dod displayed total mismatches |  |
| omb index rows without any amount | 0 |
| previous omb rows | 3060 |
| previous dod rows | 3212 |
| index bytes | 2759578 |

## Warnings
- OMB database came from the seed copy (as of 2026-12-01), not a live download
- Treasury agency code inferred (blank in OMB's file): 145 accounts (not linked), e.g. 036-0139, 000-0174, 000-0474, 000-0110, 010-8123, 012-0113, 012-0123, 012-0503

## Validation
- [x] OMB budget database loaded
- [x] total outlays in a plausible range ($3T-$15T)
- [x] index outlays FY2025 within 0.1% of the database total
- [x] defense program lines present (fresh, or kept from the last publish)
- [x] defense request total plausible ($300B-$2T)
- [x] every defense exhibit has a non-zero request
- [x] defense discretionary + mandatory + spend plan = exhibit total on every line
- [x] defense 'Total of Displayed Rows' matches the lines (where the file carries one)
- [x] every defense account maps to an OMB account (or a listed exception)
- [x] index small enough for phones (< 8 MB)
- [x] no all-zero accounts in the index
- [x] account rows did not drop more than 10% since the last publish
- [x] defense rows did not drop more than 10% since the last publish

PASSED
