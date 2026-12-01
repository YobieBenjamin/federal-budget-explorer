# Federal Budget Explorer — index build report
Generated 2026-12-01 22:05 UTC

| metric | value |
|---|---|
| sources missing this run | none |
| omb budget year | 2027 |
| omb accounts | 4470 |
| omb accounts in index | 2054 |
| total outlays fy2025 usd | $7.011T |
| total budget authority fy2025 usd | $7.602T |
| total outlays fy2027 requested usd | $8.093T |
| dod budget year | 2027 |
| dod lines | 3212 |
| dod exhibits missing |  |
| omb index nonstandard account codes | 0 |
| dod lines by exhibit | C-1: 319, M-1: 421, O-1: 394, P-1: 903, R-1: 1,163, RF-1: 12 |
| dod request total usd | $1.451T |
| dod request by exhibit usd | C-1: $31.3B, M-1: $205.1B, O-1: $430.8B, P-1: $413.1B, R-1: $344.8B, RF-1: $26.3B |
| omb index rows without any amount | 0 |
| index bytes | 1520606 |

## Validation
- [x] OMB budget database loaded
- [x] total outlays in a plausible range ($3T-$15T)
- [x] defense program lines plausible (or reported missing)
- [x] defense request total plausible ($300B-$2T)
- [x] index small enough for phones (< 8 MB)
- [x] every defense exhibit has a non-zero request
- [x] no all-zero accounts in the index
- [x] every indexed account has a linkable federal account code

PASSED
