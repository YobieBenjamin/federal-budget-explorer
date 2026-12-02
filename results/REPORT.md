# Federal Budget Explorer — index build report
Generated 2026-12-02 00:30 UTC

| metric | value |
|---|---|
| sources missing this run | none |
| omb budget year | 2027 |
| omb channel | seed |
| omb as of | 2026-12-01 |
| omb accounts | 4427 |
| omb accounts in index | 3194 |
| omb index by type | expenditure: 2,107, receipt: 1,021, allowance: 8, proposed: 58 |
| omb index linkable | 1924 |
| omb treasury code inferred | 92 accounts (not linked), e.g. 036-0139, 010-8123, 012-0113, 012-0123, 012-0503, 012-0705, 012-0706, 012-3800 |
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
| dod request discretionary usd | $1.100T |
| dod request mandatory usd | $350.0B |
| dod request discretionary excl c1 usd | $1.072T |
| c1 request total usd | $31.3B |
| c1 request mandatory omb usd | $2.7B |
| c1 fy estimate omb budget authority usd | $19.7B |
| dod exhibit tieout vs omb | C-1: 0.004, M-1: 0.001, O-1: 0.024, P-1: -0.057, R-1: -0.056, RF-1: 0.008 |
| dod enacted spend plan usd | $144.6B |
| dod request by exhibit usd | C-1: $31.3B, M-1: $205.1B, O-1: $430.8B, P-1: $413.1B, R-1: $343.7B, RF-1: $26.3B |
| dod split mismatches | 0 |
| dod unmapped accounts |  |
| dod displayed total mismatches |  |
| omb raw rows | 10888 |
| omb index share cgac or inferred | 0.0004 |
| omb index without treasury code in file | 118 |
| treasury mts outlays actual year usd | None |
| omb index rows without any amount | 0 |
| previous omb rows | 3194 |
| previous dod rows | 3080 |
| previous actual outlays usd | $7.011T |
| previous actual ba usd | $7.602T |
| previous omb raw rows | 10888 |
| previous build check | verified against SHA256SUMS |
| previous build verified | True |
| omb source sha256 | 960783918c87054b178091d0abb479d09c58de80d54e417d19808dfe2740b7b9 |
| omb duplicate source rows | 0 |
| previous omb sha256 | 960783918c87054b178091d0abb479d09c58de80d54e417d19808dfe2740b7b9 |
| anchor same source rows changed | None |
| anchor agency year moves | None |
| anchor same source agency changes | 0 |
| change accepted by owner | False |
| change accepted reason |  |
| index bytes | 3058420 |
| dod enacted discretionary usd | $843.7B |
| c1 request authorization usd | $38.2B |
| c1 request appropriation usd | $31.3B |
| omb combined rows | 37 |
| omb treasury code inferred count | 92 |
| edition partial | False |
| highest budget year recorded | 2027 |
| highest budget year evidence | editions.json: 2027; git history: 2027 |
| highest year ok | True |
| previous budget year | 2027 |
| previous same budget year | True |
| dod unmapped lines usd | 0 |
| dod unmapped max exhibit share | 0.0 |
| dod new gaps over 1b |  |
| current fiscal year | 2027 |
| omb last year column | 2031 |
| budget year ok | True |
| derived fixture mode | False |
|  review | [('derived measures', "derived 'hist10_1': offline build (sources not fetched); not available in this edition"), ('derived measures', "derived 'population': offline build (sources not fetched); not available in this edition"), ('derived measures', "derived 'households': offline build (sources not fetched); not available in this edition"), ('derived measures', 'derived program activity 012-3505: offline build; not available in this edition'), ('derived measures', 'derived program activity 075-1536: offline build; not available in this edition'), ('derived measures', 'derived program activity 091-0200: offline build; not available in this edition'), ('program registry', "program 'thaad': component R-1 0400D 0603881C: confirm against MDA's RDT&E budget justification (PE 0603881C) on the run with the real exhibits"), ('program registry', "program 'thaad': component R-1 0400D 0604876C: confirm against MDA's RDT&E budget justification (PE 0604876C) on the run with the real exhibits"), ('OMB vs DoD', '021-2032 Missile Procurement, Army: DoD lines differ from OMB budget authority by +5.76B (FY2027)'), ('OMB vs DoD', '097-0300 Procurement, Defense-wide: DoD lines differ from OMB budget authority by -5.76B (FY2027)'), ('sources', 'OMB database from the seed copy'), ('sources', 'defense exhibit R1 from: rebuilt from the published defense_lines.csv.gz of 2026-12-01 (comptroller files not reachable from this build host)'), ('sources', 'defense exhibit P1 from: rebuilt from the published defense_lines.csv.gz of 2026-12-01 (comptroller files not reachable from this build host)'), ('sources', 'defense exhibit O1 from: rebuilt from the published defense_lines.csv.gz of 2026-12-01 (comptroller files not reachable from this build host)'), ('sources', 'defense exhibit M1 from: rebuilt from the published defense_lines.csv.gz of 2026-12-01 (comptroller files not reachable from this build host)'), ('sources', 'defense exhibit C1 from: rebuilt from the published defense_lines.csv.gz of 2026-12-01 (comptroller files not reachable from this build host)'), ('sources', 'defense exhibit RF1 from: rebuilt from the published defense_lines.csv.gz of 2026-12-01 (comptroller files not reachable from this build host)'), ('Treasury codes', 'inferred codes: 92 accounts (not linked), e.g. 036-0139, 010-8123, 012-0113, 012-0123, 012-0503, 012-0705, 012-0706, 012-3800'), ('glossary', "glossary 'nominal-vs-real': example dropped (real:acct:070-0702.outlays[y.actual])"), ('glossary', "glossary 'percent-gdp': example dropped (pctgdp:fn:050.outlays[y.actual])"), ('glossary', "glossary 'per-capita': example dropped (percap:acct:012-3505.outlays[y.actual])")] |
| glossary lint problems |  |

## Warnings
- OMB database came from the seed copy (as of 2026-12-01), not a live download
- Treasury's Monthly Treasury Statement not reachable (or offline build): the outlays anchor was not checked
- Treasury agency code inferred (blank in OMB's file): 92 accounts (not linked), e.g. 036-0139, 010-8123, 012-0113, 012-0123, 012-0503, 012-0705, 012-0706, 012-3800

## Review items (21; publishing continues, see REVIEW.md)
- [derived measures] derived 'hist10_1': offline build (sources not fetched); not available in this edition
- [derived measures] derived 'population': offline build (sources not fetched); not available in this edition
- [derived measures] derived 'households': offline build (sources not fetched); not available in this edition
- [derived measures] derived program activity 012-3505: offline build; not available in this edition
- [derived measures] derived program activity 075-1536: offline build; not available in this edition
- [derived measures] derived program activity 091-0200: offline build; not available in this edition
- [program registry] program 'thaad': component R-1 0400D 0603881C: confirm against MDA's RDT&E budget justification (PE 0603881C) on the run with the real exhibits
- [program registry] program 'thaad': component R-1 0400D 0604876C: confirm against MDA's RDT&E budget justification (PE 0604876C) on the run with the real exhibits
- [OMB vs DoD] 021-2032 Missile Procurement, Army: DoD lines differ from OMB budget authority by +5.76B (FY2027)
- [OMB vs DoD] 097-0300 Procurement, Defense-wide: DoD lines differ from OMB budget authority by -5.76B (FY2027)
- [sources] OMB database from the seed copy
- [sources] defense exhibit R1 from: rebuilt from the published defense_lines.csv.gz of 2026-12-01 (comptroller files not reachable from this build host)
- [sources] defense exhibit P1 from: rebuilt from the published defense_lines.csv.gz of 2026-12-01 (comptroller files not reachable from this build host)
- [sources] defense exhibit O1 from: rebuilt from the published defense_lines.csv.gz of 2026-12-01 (comptroller files not reachable from this build host)
- [sources] defense exhibit M1 from: rebuilt from the published defense_lines.csv.gz of 2026-12-01 (comptroller files not reachable from this build host)
- [sources] defense exhibit C1 from: rebuilt from the published defense_lines.csv.gz of 2026-12-01 (comptroller files not reachable from this build host)
- [sources] defense exhibit RF1 from: rebuilt from the published defense_lines.csv.gz of 2026-12-01 (comptroller files not reachable from this build host)
- [Treasury codes] inferred codes: 92 accounts (not linked), e.g. 036-0139, 010-8123, 012-0113, 012-0123, 012-0503, 012-0705, 012-0706, 012-3800
- [glossary] glossary 'nominal-vs-real': example dropped (real:acct:070-0702.outlays[y.actual])
- [glossary] glossary 'percent-gdp': example dropped (pctgdp:fn:050.outlays[y.actual])
- [glossary] glossary 'per-capita': example dropped (percap:acct:012-3505.outlays[y.actual])

## Validation
- [x] previous publish verified against its SHA256SUMS (fails closed; explicit first build excepted)
- [x] OMB budget database loaded
- [x] total outlays in a plausible range ($3T-$15T)
- [x] index outlays FY2025 within 0.1% of the database total
- [x] defense program lines present (fresh, or kept from the last publish)
- [x] defense request total plausible ($300B-$2T)
- [x] every defense exhibit has a non-zero request
- [x] defense discretionary + mandatory + spend plan = exhibit total on every line
- [x] defense 'Total of Displayed Rows' matches the lines (where the file carries one)
- [x] index small enough for phones (< 8 MB)
- [x] no all-zero accounts in the index
- [x] account rows did not drop more than 10% since the last publish of the same budget year
- [x] defense rows did not drop more than 10% since the last publish of the same budget year
- [x] previous publish is not older than the highest budget year ever published (and neither is this build)
- [x] budget year is at most the current fiscal year + 1, and OMB's last year column is the budget year + 4
- [x] defense lines with no OMB account total at most $100M and 0.1% of their exhibit in each of the three years (smaller ones are review items)
- [x] no new account-level DoD-vs-OMB gap over $1B since the last publish of the same budget year
- [x] FY2025 outlays within 1% of the last published build (same budget year)
- [x] FY2025 budget authority within 1% of the last published build (same budget year)
- [x] OMB source row count did not drop more than 2% since the last build
- [x] FY2025 outlays within 1% of the Treasury's Monthly Treasury Statement (when reachable)
- [x] same OMB source file as the last build: every account and year identical (same pipeline code)
- [x] same OMB source file, changed pipeline code: every agency total in every year identical
- [x] same budget year, new OMB file: no agency moved >0.5% or >$1B in any year (or the change is accepted)
- [x] no duplicated rows in the OMB source files
- [x] at most 1% of active accounts use a CGAC or inferred Treasury code (OMB's code column is filled)
- [x] each defense exhibit's request within 1% of OMB budget authority for its accounts (same budget year)
- [x] glossary text passes lint (required entries, no digits or dollar amounts typed by hand, no judgment words)

PASSED
