# Federal Budget Explorer

**Search it:** https://yobiebenjamin.github.io/federal-budget-explorer/

Yobie Benjamin | yobie AT ieee DOT org | [linkedin.com/in/yobie](https://www.linkedin.com/in/yobie)

## Contents

1. [What it is and who it's for](#what-it-is-and-who-its-for)
2. [Quick start for users](#quick-start-for-users)
3. [What's in the data](#whats-in-the-data)
4. [Sources](#sources)
5. [How each figure is computed](#how-each-figure-is-computed)
6. [The live counters: debt, interest, Social Security](#the-live-counters-debt-interest-social-security)
7. [Compare and programs](#compare-and-programs)
8. [Glossary and “how to read a budget number”](#glossary-and-how-to-read-a-budget-number)
9. [Editions and the yearly rollover](#editions-and-the-yearly-rollover)
10. [Integrity and anti-tampering controls](#integrity-and-anti-tampering-controls)
11. [Findability: search engines and AI assistants](#findability-search-engines-and-ai-assistants)
12. [Running it yourself](#running-it-yourself)
13. [Tests](#tests)
14. [Known problems, limitations and risks](#known-problems-limitations-and-risks)
15. [Citation](#citation)
16. [License](#license)
17. [Contact](#contact)

## What it is and who it's for

One search box for the U.S. federal budget. Type a program, agency, account, code or contractor (“F-35”,
“ICBM”, “Medicaid”, “057-3010”, “0604840F”) and see, side by side:

- **In the budget**: every federal budget account with money since FY2000 (budget authority and outlays
  through the latest request and projections), and every Pentagon program line (R-1 research, P-1 procurement,
  O-1 operations, M-1 personnel, C-1 construction, RF-1 revolving funds) with its prior-year, current-year and
  requested amounts, split into discretionary, mandatory/reconciliation and P.L. 119-21 spend-plan money.
- **Contracts and grants**: the largest matching awards for any fiscal year, live from USAspending.gov.
- **Government totals**: receipts, outlays, deficit or surplus and debt, live from the Treasury.
- **Three live figures**: the national debt and the interest on the debt (official Treasury figures, then an
  estimate at the past twelve months' average rate, updated each second), and a countdown to the start of the quarter
  in which the Social Security Trustees project the retirement trust fund reserves to be depleted (`counters.js`;
  the Trustees' figures are in `data/projections.json`, reviewed with each new report).
- **Agencies**: every agency's budget authority and outlays, and for each one its budget functions and largest
  accounts, live from USAspending.gov.

- **Compare**: put 2–4 accounts, defense lines, registry programs, agencies or functions side by side on one
  measure and year, with plain sentences that carry their caveats and sources.
- **Glossary**: a “?” next to every labelled number explains the term, with an example from the current data,
  and “How to read a budget number” walks through a real line step by step ([GLOSSARY.md](GLOSSARY.md)).

**This is an independent research tool, not an official source.** Every row links to the official record it
came from where one exists; check figures there before relying on them. See
[Known problems, limitations and risks](#known-problems-limitations-and-risks) before using a number in print.

It is meant for reporters, researchers, students, congressional and agency staff, and anyone who wants to find a
budget figure, see where it comes from and check it against the official record. It is not an accounting system
and it does not forecast.

## Quick start for users


**Search.** The search box matches whole words in names, codes, organizations, account titles, agencies,
bureaus, budget activities and budget functions. It understands:

- *Codes*: federal accounts with or without the dash (`057-3010`, `0573010`), program elements (`0604840F`),
  budget line items (`ATA000`), account symbols (`3010F`). An exact code match ranks first.
- *Spellings*: `F-35` = `F35` = `f 35`; plurals match singulars (`submarines` finds “Submarine”); common words
  (“the”, “of”, “and”…) and years (“navy shipbuilding &lt;year&gt;”) are ignored for matching.
- *Aliases* (in [`synonyms.json`](synonyms.json)): an alias **adds** phrases to the search, and the words you
  typed are always searched too. For example `ICBM` also searches “Ground Based Strategic Deterrent” and
  “Intercontinental Ballistic Missile”; `JSF` also searches “F-35” and “Joint Strike Fighter”; `DHP` and
  “defense health” also search “Combat and Operational Medicine” and “Private Sector Care”; `NNSA`, `Pell`,
  `SNAP`/“food stamps”, `TANF`, “Head Start”, “border wall” and the main agency acronyms are covered.
- *Organizations*: Pentagon organization codes and names are searchable (`SOCOM`, `MDA`, `DARPA`, `DHA`…).

**Ranking.** Results are ordered by match quality first:
3 = the query is the item's code or exactly its name; 2 = the words appear together in its name,
organization, account title, agency or bureau; 1 = every word appears somewhere. Within a quality level,
items are ordered by size (log scale) with a bonus for a match in the name, so a $580B trust fund found through
its bureau outranks a $3B account that merely has the word in its name. **Size** is one measure throughout:
an account's outlays in the latest actual year (budget authority if it has no outlays), a defense line's
largest total of its three years (actual, enacted, request). Offsetting receipts never rank by size, and defense
lines with no money in any year rank below funded lines. Among exact matches (the query is the code or the
whole name) the larger request comes first. Lines whose request moved to another account carry a note (an
example is in the [edition notes](editions/)). F-35A/CTOL, F-35B/STOVL and F-35C are exact aliases:
they return only the Air Force, STOVL or carrier-variant lines.

**Filters.** All / Budget accounts / Defense program lines; agency; DoD organization; exhibit; budget
activity; discretionary / mandatory / both; budget function. Each filter shows how many results it would
leave. Offsetting-receipt accounts and accounts with no money in the last five actual years are hidden unless you
tick them.

**Sort.** Relevance, size, request, change in request (dollars or percent: the request vs the year before),
name.

**Defense amounts.** “Discretionary only” (default) shows each line's discretionary money, with the proposed
mandatory/reconciliation part and the P.L. 119-21 spend-plan part as separate chips; “Including mandatory,
reconciliation & spend plan” shows the exhibit's totals. Construction projects (C-1) have no split and always
show their total obligational authority.

**Programs in several budget activities** (for example the F-35 line in “Combat aircraft” and in “Aircraft
spares”) are shown as one program with a sub-row per activity.

**Details.** Select a row for its history (accounts: chart and year-by-year table with the mandatory part
where an account mixes both; defense lines: a year-by-year split with status labels), its parent account,
net agency and budget-function totals for context, and links to the official records.

**Programs.** A query that names a program in the registry ([`programs.json`](programs.json): THAAD, F-35,
Columbia, Sentinel, Golden Dome, SNAP, Medicaid, Pell, Head Start, WIC, NIH, NASA, Social Security, Medicare, net
interest) shows a PROGRAM row first: the registry's total of the program's lines or accounts, with its components,
what it leaves out, and a cross-check where one exists.

**Compare.** “+ compare” on any row or detail adds it to the tray at the bottom (2–4 items); see
[Compare, programs and the glossary](#compare-and-programs).

**Editions.** The selector at the top switches between budget-year editions; older ones stay as published.

**Share and export.** The address bar holds the whole view (query, award year and type, filters, sort,
amount mode, open detail, edition, compared items and their measure, year and unit, open glossary entry):
copy it, or use “Copy link”. “Export CSV” downloads every result of the current
view (not just the visible page), in dollars, with blank cells for amounts that are not reported.

**About the data.** The panel at the bottom of the page lists where each source came from this week (live
download, Internet Archive copy or committed seed copy, and its date), the OMB-vs-Pentagon timing note, the
gross-vs-net reconciliation, every account where the Pentagon's lines and OMB's account differ by more than
2%, and the intragovernmental payment accounts.

**Numbers.** `$0` means the source reports zero. `n/a` means the source does not report that amount (for
example the C-1 exhibit lists only the request year). Negative values are shown with a minus sign and charted
below a labelled zero line.

## What's in the data

The published data is one edition per budget year under `results/` (see [Editions](#editions-and-the-yearly-rollover)). Its headline figures, regenerated by every publish:

<!-- GENERATED: edition figures (budget_pipeline.py --gen-docs); do not edit by hand -->
### Figures for the current edition (FY2027)

| figure | value |
|---|---|
| Edition | FY2027 budget (OMB database FY2027, Pentagon exhibits FY2027) |
| Total outlays FY2025 (official, net) | $7.01T |
| Spending accounts only FY2025 (gross) | $8.83T |
| Offsetting receipts FY2025 | −$1.82T |
| Total outlays FY2026 (OMB estimate) | $7.54T |
| Defense request FY2027 (exhibit totals, memo lines excluded) | $1.45T |
|   of which discretionary (C-1 split from OMB at account level) | $1.10T |
|   of which mandatory or reconciliation (proposed) | $350B |
|   discretionary excluding military construction | $1.07T |
| P.L. 119-21 spend plan in the FY2026 column | $145B |
| Military construction (C-1) request; mandatory part per OMB | $31.3B; $2.68B |
| Accounts in the index / combined rows / inferred Treasury codes | 3194 / 37 / 92 |
| Defense lines / memo / all-zero dropped | 3080 / 15 / 132 |

Accounts where the Pentagon's lines and OMB's budget authority differ by more than 2% (FY2027 request):

- 021-2032 Missile Procurement, Army: Pentagon $36.6B, OMB $30.9B, difference $5.76B
- 097-0300 Procurement, Defense-wide: Pentagon $49.7B, OMB $55.5B, difference −$5.76B

Cross-checks against published figures (everycrsreport.com is a third-party mirror of Congressional Research Service reports):

- Congressional Research Service (CRS) R49023, “FY2027 Defense Budget: Funding for Selected Weapon Systems” (updated September 3, 2026), https://www.everycrsreport.com/files/2026-09-03_R49023_c5b46e7b1fc53a3458223b3cb0e736973b0a9a95.pdf: “included $1.1 trillion in discretionary funding and $350.0 billion in mandatory funding”; “the Administration requested a total of $1.45 trillion for DOD”. Checks the defense request total and its mandatory part (edition figures above).
- Congressional Research Service (CRS Insight) IN12755, “FY2027 Proposed Military Construction Appropriations: A Summary” (November 6, 2026), https://www.everycrsreport.com/reports/IN12755.html: $19.737 billion enacted in P.L. 119-37 for FY2026 military construction. Checks the enacted FY2026 military construction (C-1) column.
- Congressional Research Service (CRS) R48891, “FY2026 Department of Defense Appropriations: In Brief” (April 2, 2026), https://www.everycrsreport.com/reports/R48891.html: “FY2025 mandatory appropriations with a five-year period of availability”. Checks P.L. 119-21 Title II money: counted by OMB in FY2025, allocated by DoD in its FY2026 spend plan (the Pentagon's spend-plan column).

Sources: OMB Public Budget Database, FY2027 (https://www.govinfo.gov/app/details/BUDGET-2027-DB); Department of Defense budget exhibits, FY2027 (https://comptroller.war.gov/Budget-Materials/Budget2027/); totals computed by this build (`results/FY2027/REPORT.md`).

Edition-specific notes: [editions/FY2027/NOTES.md](editions/FY2027/NOTES.md).
<!-- END GENERATED -->

### The index: every field


`results/index.json` (about 2.8 MB, 0.4 MB compressed). Amounts are **thousands of dollars**. Rows are arrays;
each block's `fields` list gives the positions.

Top level: `schema` (2), `built_utc`, `omb`, `dod`, `sources`, `reconciliation`, `derived` (GDP, price index,
population, households, program activities: `{status, values, source, vintage, fetched, stale}` each),
`programs` (the resolved registry: `items` with components, measures by year, split, contributors, caveats),
`notes` (edition-specific text for the site, from `editions/FY<year>/site_notes.json`).

`omb`: `budget` (request year), `years` (FY2000 to the last projection year), `actual_through`,
`estimate_year`, `units`, `source`, `functions` (code → budget function name), `totals_by_agency` and
`totals_by_function`, `totals_by_subfunction`, `totals_by_on_off_budget`, `totals_by_bea`,
`totals_by_subfunction_bea` (net of every row in the database, offsetting receipts included: `{ba: [...],
outlays: [...]}` aligned with `years`), `gross_by_agency` (spending accounts only), and `rows` with these fields:

| field | meaning |
|---|---|
| `agency`, `bureau`, `account` | OMB names |
| `federal_account` | Treasury agency code + main account (`057-3010`); receipts keep their 6-digit code (`075-800410`); working capital funds map to `097-4930` |
| `agency_code`, `bureau_code`, `account_code` | OMB codes |
| `tac_source` | `treasury` (Treasury agency code in the file), `cgac` (CGAC code used), `inferred` (neither in the file; the agency's usual code) |
| `account_type` | `expenditure`, `receipt`, `allowance`, `proposed` |
| `linkable` | 1 when USAspending.gov has an account page for `federal_account` |
| `subfunctions` | `code title` entries joined by `|` |
| `bea` | `Discretionary`, `Mandatory` or `Discretionary|Mandatory` |
| `on_off_budget` | `On-budget`, `Off-budget` or both |
| `last_active_year` | last fiscal year with any budget authority or outlays (projections included) |
| `intragov` | text when the account's outlays are a payment to another federal account (counted again there) |
| `ba`, `outlays` | per year, aligned with `years` |
| `ba_mandatory`, `outlays_mandatory` | per year, only for accounts that mix discretionary and mandatory rows (else `null`) |
| `subfunction_codes` | list of subfunction codes (`["051"]`) |
| `note` | text when rows were combined (e.g. the account moved between bureaus) |

`dod`: `budget`, `columns` (labels of the three years), `parts` (`total`, `disc`, `mand`, `plan`),
`part_labels`, `source_columns` (the exhibit columns each exhibit had), `source`, `stale` (true when the
exhibits could not be downloaded and the previously published lines were kept; then `stale_note` says
since when), `c1_accounts` (military construction by Treasury account: OMB budget authority and its mandatory
part for the three years, and the C-1 projects' request total), `has_quantities`, `has_cost_types`, and `rows`:

| field | meaning |
|---|---|
| `exhibit` | R-1, P-1, O-1, M-1, C-1, RF-1 |
| `account`, `account_title` | DoD account symbol (`3010F`) and title |
| `organization` | DoD organization code (A, N, F, OSD, SOCOM, MDA, DARPA, DHA …; names in `synonyms.json` `dod_orgs`) |
| `budget_activity` | budget activity title |
| `line_id`, `title` | program element / budget line item / SAG / project and its title (C-1: project — location — state or country) |
| `federal_account`, `linkable` | Treasury account (see crosswalk) and whether USAspending has a page for it |
| `memo` | text when the line duplicates another exhibit's line and is left out of totals |
| `classification` | as in the exhibit (U = unclassified) |
| `amounts` | three years × `[total, discretionary, mandatory/reconciliation, P.L. 119-21 spend plan]`; `null` where the exhibit has no such column for that year |
| `quantities` | P-1 total quantities for the three years, or `null` when the exhibit file has no quantity columns |
| `note` | e.g. that a C-1 project's split exists only at account level |

`sources`: `omb` `{year, channel, as_of, url}`; `dod` `{year, exhibits, via: {exhibit: channel}, as_of: {exhibit: date}, missing}`.

`reconciliation`: `omb` (outlays for the latest actual year: official total, every index row, spending
accounts only, receipts, allowances, proposed, intragovernmental payments; the estimate year's and request
year's totals) and
`dod_vs_omb` (accounts where the Pentagon's lines and OMB's budget authority differ by more than 2% and
$100M in the request year).

### The CSV downloads: every column


`results/budget_accounts.csv.gz`: every account in OMB's database (dormant ones and receipts included), one
row per measure: `budget authority`, `outlays`, and for accounts mixing both BEA categories also the
`mandatory part` of each. Columns: `agency, agency_code, bureau, bureau_code, account, account_code,
treasury_agency_code, treasury_code_source, cgac_agency_code, federal_account, account_type,
usaspending_linkable, intragovernmental_note, subfunctions, bea_category, on_off_budget, last_active_year,
measure`, then one column per year (1962–). Units: thousands of dollars. A blank cell means the measure does
not cover that year (budget authority starts in 1976); the 1976 transition quarter (TQ) is not included.

`results/defense_lines.csv.gz`: every program line, all-zero placeholders included. Columns: `exhibit,
account, account_title, organization, budget_activity, subactivity, line_number, line_id, title (as in the
source), display_title, classification, federal_account, memo, all_zero, cost_type_parts`, then every source amount column in its
normalised spelling (blank where the exhibit has no such column), the P-1 cost-type totals per year (`full
funding`, `advance procurement`, `less prior-year advance procurement`), and the P-1 quantity columns. Cost-type
and quantity cells are blank (never 0) when the exhibit file lacks them (see the edition notes for whether the
current edition has them). Units: thousands of dollars.

Both files are written deterministically (no timestamp inside the gzip), so unchanged data gives identical
bytes and the same checksum.

## Sources

Every figure on the site and in this README comes from one of these. “Checked” means the address was fetched
when this README was written (December 2026); `tests/check_links.py` re-checks every address in the
documentation at each build and lists broken ones in a review issue.

| source | publisher | dataset page | API or download address used | what is taken | updated | used in |
|---|---|---|---|---|---|---|
| Public Budget Database | Office of Management and Budget, via GPO govinfo | `https://www.govinfo.gov/app/details/BUDGET-<year>-DB` (current: https://www.govinfo.gov/app/details/BUDGET-2027-DB) | `https://www.govinfo.gov/content/pkg/BUDGET-<year>-DB/xls/BUDGET-<year>-DB-1.xlsx` (budget authority) and `…-DB-2.xlsx` (outlays), for the newest budget year available | every account's budget authority and outlays by year, BEA category, on/off-budget, subfunction | once a year, with the President's budget (the current database was issued April 3, 2026, per its govinfo page) | weekly build: accounts, agencies, functions, the edition figures |
| Defense budget exhibits R-1, P-1, O-1, M-1, C-1, RF-1 | Under Secretary of Defense (Comptroller) | `https://comptroller.war.gov/Budget-Materials/Budget<year>/` | `https://comptroller.war.gov/Portals/45/Documents/defbudget/FY<year>/<e>_display.xlsx` for `<e>` = `r1`, `p1`, `o1`, `m1`, `c1`, `rf1` (also tried on `comptroller.defense.gov`); fallback: the latest Internet Archive capture, found with `https://web.archive.org/cdx/search/cdx?url=<file address>&filter=statuscode:200&output=json` and fetched from `https://web.archive.org/web/<timestamp>id_/<file address>` | every Pentagon program line with its prior, current and requested amounts | once a year, with the budget | weekly build: defense lines, programs |
| Monthly Treasury Statement, Table 1 | Bureau of the Fiscal Service, U.S. Treasury | https://fiscaldata.treasury.gov/datasets/monthly-treasury-statement/ | https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/mts/mts_table_1 | receipts and outlays (year to date) | monthly | the live headline; the build's outlays anchor |
| Debt to the Penny | Bureau of the Fiscal Service | https://fiscaldata.treasury.gov/datasets/debt-to-the-penny/ | https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/debt_to_penny | total public debt outstanding, debt held by the public, intragovernmental holdings | each business day | the debt counter; the headline's debt figure |
| Interest Expense on the Debt Outstanding | Bureau of the Fiscal Service | https://fiscaldata.treasury.gov/datasets/interest-expense-debt-outstanding/ | https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/interest_expense | monthly and fiscal-year-to-date interest expense by category | monthly | the interest counter |
| Fiscal Data API documentation | Bureau of the Fiscal Service | https://fiscaldata.treasury.gov/api-documentation/ | | request syntax (filter, sort, fields, paging) | | all Treasury requests |
| USAspending.gov API | Bureau of the Fiscal Service | https://api.usaspending.gov/docs/endpoints | https://api.usaspending.gov/api/v2/references/toptier_agencies/; `https://api.usaspending.gov/api/v2/agency/<code>/budget_function/`; `https://api.usaspending.gov/api/v2/agency/<code>/federal_account/`; https://api.usaspending.gov/api/v2/search/spending_by_award/ (POST); `https://api.usaspending.gov/api/v2/federal_accounts/<account>/program_activities/` | agency budgets, account obligations and outlays, contracts and grants, program-activity obligations | daily to monthly, by agency reporting | live in the browser; program activities at build time |
| Historical Tables, Table 10.1 (GDP and deflators) | Office of Management and Budget, via GPO govinfo | `https://www.govinfo.gov/app/details/BUDGET-<year>-TAB` (current: https://www.govinfo.gov/app/details/BUDGET-2027-TAB) | the build tries `https://www.govinfo.gov/content/pkg/BUDGET-<year>-TAB/xls/hist10z1.xlsx`, then `…/BUDGET-<year>-TAB-11-1.xlsx` (for the current budget the first address returns “Page Not Found” and the second, https://www.govinfo.gov/content/pkg/BUDGET-2027-TAB/xls/BUDGET-2027-TAB-11-1.xlsx, returns a file) | GDP and the chained price index by fiscal year | once a year | Compare: real dollars, % of GDP |
| Population estimates (July 1), 2020–2024 and 2010–2019 | U.S. Census Bureau | | https://www2.census.gov/programs-surveys/popest/datasets/2020-2024/state/totals/NST-EST2024-ALLDATA.csv, https://www2.census.gov/programs-surveys/popest/datasets/2010-2019/national/totals/nst-est2019-alldata.csv | resident population | once a year | Compare: per person |
| Population projections, 2023 (middle series) | U.S. Census Bureau | | https://www2.census.gov/programs-surveys/popproj/datasets/2023/2023-popproj/np2023_d1_mid.csv | projected population for request and projection years | occasional | Compare: per person (future years) |
| Households, Table HH-1 | U.S. Census Bureau (Current Population Survey) | | https://www2.census.gov/programs-surveys/demo/tables/families/time-series/households/hh1.xls | number of households | once a year | Compare: per household |
| 2026 Social Security Trustees Report | Board of Trustees, OASI and DI Trust Funds (Social Security Administration) | https://www.ssa.gov/OACT/TRSUM/index.html (summary); https://www.ssa.gov/OACT/TR/2026/ (report) | section II.D, Projections of Future Financial Status: https://www.ssa.gov/OACT/TR/2026/II_D_project.html; full PDF: https://www.ssa.gov/OACT/TR/2026/tr2026.pdf | projected trust fund depletion dates and payable percentages (intermediate assumptions) | once a year | the Social Security countdown (`data/projections.json`) |
| Congressional Research Service reports on the current budget | Congressional Research Service, read via everycrsreport.com (a third-party mirror of CRS reports) | listed per edition in `editions/<year>/cross_checks.json` and in the generated list below | | figures used as cross-checks (defense request totals, enacted military construction, how P.L. 119-21 money is counted), quoted with the report number and date | as CRS updates its reports | README cross-checks; not used in any computed figure |
| Public Law 119-21 (the 2025 reconciliation act, approved July 4, 2025) | U.S. Congress, via GPO govinfo | https://www.govinfo.gov/app/details/PLAW-119publ21 | https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf | the law behind the Pentagon's “PL 119-21” columns and the one-time mandatory money OMB counts in the fiscal year the act was passed | | defense line splits, caveats |

<!-- GENERATED: edition sources (budget_pipeline.py --gen-docs); do not edit by hand -->
#### Addresses for the current edition (OMB FY2027, Pentagon FY2027)

- OMB Public Budget Database: https://www.govinfo.gov/app/details/BUDGET-2027-DB; files https://www.govinfo.gov/content/pkg/BUDGET-2027-DB/xls/BUDGET-2027-DB-1.xlsx (budget authority) and https://www.govinfo.gov/content/pkg/BUDGET-2027-DB/xls/BUDGET-2027-DB-2.xlsx (outlays); channel live, as of 2026-04-02; SHA-256 of the files in `index.json` (`sources.omb.file_sha256`).
- OMB Historical Tables: https://www.govinfo.gov/app/details/BUDGET-2027-TAB.
- Pentagon exhibits, page `https://comptroller.war.gov/Budget-Materials/Budget2027/`; files (channel and date of the copy used):
  - `https://comptroller.war.gov/Portals/45/Documents/defbudget/FY2027/r1_display.xlsx`: archive, 2026-11-22
  - `https://comptroller.war.gov/Portals/45/Documents/defbudget/FY2027/p1_display.xlsx`: archive, 2026-10-01
  - `https://comptroller.war.gov/Portals/45/Documents/defbudget/FY2027/o1_display.xlsx`: archive, 2026-10-01
  - `https://comptroller.war.gov/Portals/45/Documents/defbudget/FY2027/m1_display.xlsx`: archive, 2026-10-01
  - `https://comptroller.war.gov/Portals/45/Documents/defbudget/FY2027/rf1_display.xlsx`: archive, 2026-04-13
  - `https://comptroller.war.gov/Portals/45/Documents/defbudget/FY2027/c1_display.xlsx`: archive, 2026-11-22
- Congressional Research Service reports used as cross-checks (via everycrsreport.com, a third-party mirror):
  - R49023, “FY2027 Defense Budget: Funding for Selected Weapon Systems” (updated September 3, 2026): https://www.everycrsreport.com/files/2026-09-03_R49023_c5b46e7b1fc53a3458223b3cb0e736973b0a9a95.pdf
  - IN12755, “FY2027 Proposed Military Construction Appropriations: A Summary” (November 6, 2026): https://www.everycrsreport.com/reports/IN12755.html
  - R48891, “FY2026 Department of Defense Appropriations: In Brief” (April 2, 2026): https://www.everycrsreport.com/reports/R48891.html
<!-- END GENERATED: edition sources -->

Notes on this table:

- The comptroller's site refuses automated requests from many cloud servers, including the environment used to
  check this README, so its addresses are written as patterns, not links. The current edition's six exhibits
  came from Internet Archive captures of those exact file addresses (channel and date of each, above; also
  `sources.dod` in the edition's `index.json`).
- Addresses in `code` contain placeholders (`<year>`, `<code>`, `<account>`) and are filled in by the build or
  the page. The live requests, with their query parameters, are in
  [The live counters](#the-live-counters-debt-interest-social-security).
- The derived sources (Table 10.1, Census, program activities) are listed in [`derived_sources.json`](derived_sources.json).
- Other addresses in the code are links shown to users, not data sources: USAspending account, agency and award
  pages (`https://www.usaspending.gov/federal_account/<account>`), and the program pages in `programs.json`.

## How each figure is computed


The site is static: `index.html`, `app.js`, `search.js`, `compare.js`, `synonyms.json` and `results/`. It runs entirely in
the visitor's browser and talks only to its own origin, `api.usaspending.gov` and
`api.fiscaldata.treasury.gov`, and loads one image from `hits.sh` (enforced by a Content-Security-Policy). There
is no server, no cookies and no third-party code or fonts.

**Page-load count.** Each page, the app and every static page, loads one small image from [hits.sh](https://hits.sh/), an open-source hit
counter ([github.com/silentsoft/hits](https://github.com/silentsoft/hits)), at the very bottom of the page. Each
load of the image adds one to this site's count, and the image shows the site's running total. It counts page loads,
not people, and bots are included; it loads with the page, so every page load is counted. Like any image request, it sends hits.sh the visitor's IP address and browser details; the image is
requested without a referrer. The site sets no cookies and runs no analytics script. The per-day counts are public
at https://hits.sh/yobiebenjamin.github.io/federal-budget-explorer/. The counter is set in `site.config.json`
(`hits`); an empty value removes the image and `https://hits.sh` from the Content-Security-Policy.

OMB's database and the Pentagon's exhibits are spreadsheets with no search API, so a GitHub Actions job
([`.github/workflows/build.yml`](.github/workflows/build.yml)) runs every Monday:

1. **build** (read-only token): verifies the attestations of the previously published files
   (`verify_previous.sh`), installs hash-pinned dependencies, runs the offline self-test and the lint,
   downloads the sources (`budget_pipeline.py`), builds `output/index.json` and the CSVs, validates them (the build fails on any failed check), runs the
   structural search tests (blocking) and the edition's golden queries (warnings), and simulates the next
   fiscal-year rollover.
2. **publish** (write token): publishes a validated build as an edition (`publish.sh`: `results/FY<year>/`,
   `results/editions.json`, the regenerated README figures and GLOSSARY.md), writes `SHA256SUMS`, commits,
   signs a build-provenance attestation for each file, and opens or updates one review issue for the edition.

`budget_pipeline.py` in outline:

- **Download.** OMB: the newest budget year available (tries FY+1, FY, FY−1, FY−2), else a cached copy, else
  `seed/omb/`. DoD: each exhibit from the comptroller site, else the latest Internet Archive capture (tried for
  every candidate year, including a newly released budget), else `seed/dod/`; a year is used when at least 4 of
  the 6 exhibits are found. The channel (live/archive/seed/cache) and source date of each file are recorded and
  published.
- **Accounts.** Rows are combined per account (OMB agency, account code and name): an account OMB lists under
  more than one bureau after a reorganisation (075-0321 MIECHV, 075-8175 Vaccine Injury, 075-0946 WTC Health,
  014-1700 BSEE, 014-1917 BOEM …) becomes one row with a continuous history and a note (the count is in the
  [generated figures](#whats-in-the-data)). Rows are combined only when their Treasury codes are equal or one is blank: the
  same code and name can be two different accounts (the Congressional Budget Office's and the Tax Court's
  “Salaries and Expenses”, 008-0100 and 023-0100). Accounts that moved to a successor code are combined only when
  listed with the reason in `MERGE_SUCCESSORS` (three USAID credit accounts transferred to the Development Finance
  Corporation, 072 → 077). Renamed accounts are combined only when listed in `RENAMES` and their Treasury codes
  agree (014-1125: “Wildland Fire Management” became “Wildland Fire Service Operations”). The Treasury agency code is the first non-blank one on
  any row, else the CGAC code (shown, never linked), else the agency's usual
  code — only when that code covers at least 90% of the agency's rows and does not collide with a real account
  (shown as “≈ 036-0139 (inferred)”, never linked); otherwise the code is left blank. Each account is typed `expenditure`, `receipt` (6-digit Treasury receipt
  symbols and OMB's “Receipts, …” lines, except the Defense Working Capital Funds 097-4930.01–.05, which are
  spending accounts and link to 097-4930, so five index rows share that code), `allowance` (OMB's government-wide placeholders) or `proposed` (no
  actual amount since FY2000). A USAspending link is offered only for expenditure accounts with a real Treasury
  code, not in the legislative branch (000-) or allowances (099-), and not OMB presentation accounts (99xx main
  account, e.g. 075-9915 National Institutes of Health).
- **Defense lines.** Non-add rows are dropped; P-1 cost types (full funding, advance procurement, less
  prior-year advance procurement) are summed into one line, as the official totals are, and kept separately in
  the CSV with quantities — when the exhibit file carries them (blank, never zero, when it does not).
  Column spellings are normalised (`PL119-21` → `PL 119-21`; P-1's `FY <year> Mandatory` → `FY <year> Mandatory
  Request`). M-1 lines titled only with a service or personnel-account name (“Navy”) get a descriptive title
  (“Medicare-Eligible Retiree Health Fund Contribution, Navy — Health care contribution - Enlisted”); the CSV keeps
  the source title. The C-1 exhibit has no discretionary/mandatory columns: a project is discretionary where OMB
  shows no mandatory money in its account that year; where OMB does (family housing), the split is
  published at account level from OMB and the projects' parts stay null. Each year's source columns are classified as total, discretionary, mandatory or
  reconciliation, or P.L. 119-21 spend plan, and checked to add up. Lines with zero in every year are dropped
  from the index (kept, flagged, in the CSV). R-1 copies of research activities that O-1 or P-1 already carry
  (Defense Health Program 0130D, Chemical Demilitarization 0390D) are flagged *memo* when the amounts match
  year by year, and left out of every total. DoD account symbols map to Treasury accounts by suffix
  (A→021, N/M→017, F/S→057, D→097) with an explicit crosswalk for accounts Treasury holds defense-wide
  (4930 working capital funds, 0516 BRAC, 0810 environmental restoration → 097).


### The Treasury headline: receipts, outlays, deficit or surplus

The sentence above the counters (“In fiscal <year> the federal government spent … and took in …, a deficit of
…”) is computed in the browser (`figures()` in [`app.js`](app.js)) from the Monthly Treasury Statement, Table 1
(https://fiscaldata.treasury.gov/datasets/monthly-treasury-statement/):

1. Request: `https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/mts/mts_table_1?filter=classification_desc:eq:Year-to-Date&sort=-record_date&page[size]=10`.
2. Row selection by date and line, never by position: the current fiscal year to date is the row with the
   highest `src_line_nbr` among the rows of the latest `record_date`; the last complete fiscal year is the same
   line of the September statement (`…&filter=classification_desc:eq:Year-to-Date,record_date:eq:<year>-09-30`).
3. Fields: `current_month_gross_rcpt_amt` (receipts), `current_month_gross_outly_amt` (outlays),
   `current_month_dfct_sur_amt` (Treasury's deficit/surplus field).
4. Balance = receipts − outlays from the same row. Negative is a deficit, positive a surplus. The sign of
   Treasury's field is never used (in that field a deficit is positive); its size must agree with the computed
   balance within 0.5%, otherwise the page shows receipts and outlays only, with no deficit or surplus wording.
   `tests/treasury.test.js` tests this on real-shaped rows.

## The live counters: debt, interest, Social Security

Three figures sit under the headline. They are computed in the visitor's browser by [`counters.js`](counters.js)
(pure functions, tested by `tests/counters.test.js`) and drawn by [`app.js`](app.js); the build computes the same
figures in Python ([`live_figures.py`](live_figures.py)) for the static page `budget/live-figures/`, this README
and llms.txt, and a test checks that both give the same numbers. The digits update once a second (once a minute
with “reduce motion”); screen readers get a static summary instead of the ticking digits.

Each counter starts from an official figure and moves at a stated average rate. Nothing else is estimated.

### National debt

- Source: Debt to the Penny (https://fiscaldata.treasury.gov/datasets/debt-to-the-penny/), updated each business day.
- Requests:
  `https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/debt_to_penny?sort=-record_date&page[size]=1` (the latest row), then
  `https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/debt_to_penny?filter=record_date:gte:<D−372 days>,record_date:lte:<D−358 days>&sort=-record_date&page[size]=30`
  (the rows around one year earlier).
- Fields: `record_date`, `tot_pub_debt_out_amt` (total public debt outstanding), `debt_held_public_amt`,
  `intragov_hold_amt`.
- Formula. Let D0 be the latest total on record date d0 and t0 the end of that day (00:00 Eastern time the next
  day); let D−365 be the total on the record date nearest to 365 days earlier, ending at t−365. Then

  r = (D0 − D−365) / (t0 − t−365)  (dollars per second, the trailing-12-month average)

  estimate(t) = D0 + r · (t − t0)

  The day-to-day change is not used: it swings around tax dates and debt-limit periods.
- Rules: no estimate (the official figure only, with a note) when r is not positive, when the latest figure is
  more than 10 days old, or when no row lies within 10 days of one year earlier.
- What it is not: total public debt outstanding includes intragovernmental holdings (debt owed to federal trust
  funds and other accounts). Debt held by the public, shown under it, is the part owed outside the government.

### Gross interest on the debt

- Source: Interest Expense on the Debt Outstanding (https://fiscaldata.treasury.gov/datasets/interest-expense-debt-outstanding/), monthly.
- Request: `https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/interest_expense?sort=-record_date&page[size]=1000&fields=record_date,expense_catg_desc,month_expense_amt,fytd_expense_amt`.
- Fields: `record_date` (month end), `expense_catg_desc`, `month_expense_amt`, `fytd_expense_amt`. The API has
  two categories, checked when this was written: `INTEREST EXPENSE ON PUBLIC ISSUES` and
  `INTEREST EXPENSE ON GOVT ACCOUNT SERIES` (interest credited to federal trust funds and other government
  accounts). Any other category stops the counter (the split would not add up).
- Formula. Let M be the latest month, F the sum of `fytd_expense_amt` over its rows (= public + Government
  Account Series), S12 the sum of `month_expense_amt` over the 12 latest months, and T12 the seconds from the
  start of the first of those months to the end of M (Eastern time). Then

  r = S12 / T12

  estimate(t) = F + r · (t − end of M)

  In October, before Treasury publishes a month of the new fiscal year, the estimate starts from zero on
  October 1 and says so. A check compares the year's monthly figures with F.
- Rules: no estimate when the latest month is more than 75 days old; fewer than 12 months of data: official
  figure only.
- What it is not: this is gross interest. It includes interest credited to federal trust funds, a payment from
  one part of the government to another. OMB's and CBO's net interest subtracts that and interest the
  government receives (glossary: net interest). Interest accrues on the outstanding debt; more debt or higher
  rates raise future interest.

### Social Security trust fund countdown

- Source: the 2026 Trustees Report, intermediate assumptions, stored in [`data/projections.json`](data/projections.json)
  with the quotes below. Summary: https://www.ssa.gov/OACT/TRSUM/index.html. The summary says:
  - “The Old-Age and Survivors Insurance (OASI) Trust Fund will be able to pay 100 percent of total scheduled
    benefits until the fourth quarter of 2032, one quarter earlier than projected last year. At that time, the
    fund’s reserves will become depleted and continuing program income will be sufficient to pay 78 percent of
    total scheduled benefits.”
  - “If these two legally separate trust funds were combined, then the OASDI reserves would be projected to
    become depleted in the third quarter of 2034 and 83 percent of scheduled Social Security benefits would be
    payable at that time”
  - “The Disability Insurance (DI) Trust Fund is projected to be able to pay 100 percent of total scheduled
    benefits through at least 2100, the last year of this report’s projection period.”

  The report's section II.D (https://www.ssa.gov/OACT/TR/2026/II_D_project.html) gives the same quarters.
- Formula: the countdown runs to the first day of the projected quarter, 00:00 Eastern time
  (2032-10-01 for the fourth quarter of 2032): days, hours, minutes and seconds until then. The Trustees
  project a quarter, not a date; the page says so under the digits.
- What it is not: depletion does not mean benefits stop; continuing income would pay the stated share of
  scheduled benefits unless the law changes. It is a projection that changes with each annual report. The
  build warns from October 1 of the year after the report year, and the edition's review issue lists the item
  every year.

### When the Treasury API is not reachable

The build records the Treasury rows behind the counters in `results/live_snapshot.json` (refreshed at every
publish) and in `index.json` (`live_snapshot`). When the live requests fail, the page shows those recorded
figures as official figures only, with no estimate, under a note that they are not live and when they were
recorded. With no recorded figures it says the figures are unavailable. It never computes an estimate from
recorded data.

<!-- GENERATED: live figures (budget_pipeline.py --gen-docs); do not edit by hand -->
#### Worked example with the figures recorded by the last build

Recorded 2026-12-07 23:58 UTC from the Treasury Fiscal Data API (`results/live_snapshot.json`).

**National debt** ([Debt to the Penny](https://fiscaldata.treasury.gov/datasets/debt-to-the-penny/)):

- D0 = $40,807,695,225,550 on 2026-12-04 (`tot_pub_debt_out_amt`); held by the public $33,053,363,393,258, intragovernmental holdings $7,754,331,832,293.
- D−365 = $38,389,369,875,885 on 2025-12-04 (the record date nearest to 365 days earlier).
- r = ($40,807,695,225,550 − $38,389,369,875,885) / 31,536,000 s = $76,685 per second ($6,625,548,903 per day).
- One day after the end of 2026-12-04 the page shows D0 + r × 86,400 s = $40,814,320,774,454.

**Gross interest on the debt** ([Interest Expense on the Debt Outstanding](https://fiscaldata.treasury.gov/datasets/interest-expense-debt-outstanding/)):

- Fiscal-year-to-date through 2026-11-30 (FY2027): $245,204,998,431 = $202,402,128,825 public issues + $42,802,869,606 Government Account Series (`fytd_expense_amt`).
- Past 12 months (2025-12-31 to 2026-11-30, `month_expense_amt`): $1,404,943,602,574; r = $44,550 per second ($3,849,160,555 per day).

**Social Security** ([2026 Trustees Report summary](https://www.ssa.gov/OACT/TRSUM/index.html)): OASI reserves projected depleted in the fourth quarter of 2032, then 78% of scheduled benefits payable; combined OASDI (hypothetical) third quarter of 2034, 83%. The countdown runs to 2032-10-01 00:00 Eastern time.

<!-- END GENERATED: live figures -->

## Compare and programs


Rules in [`docs/COMPARE_METHOD.md`](docs/COMPARE_METHOD.md), Part 1 and Part 3; implementation in
[`compare.js`](compare.js), [`programs.py`](programs.py), [`glossary.py`](glossary.py).

- **What can be compared.** Accounts, defense lines (all budget activities of the line), registry programs, agency
  totals and function totals; 2 to 4 at a time. Offsetting-receipt accounts, allowances, presentation accounts
  and proposed accounts with no history are refused with the reason.
- **One measure, one year.** Outlays when every item has outlays, otherwise budget authority (TOA for Pentagon
  lines). The default year is the latest year that is *actual* for every item in both sources; enacted,
  estimate and request years can be chosen and are labelled with their status everywhere. The unit (dollars,
  real dollars, % of total, % of GDP, per person, per household) can be changed; units whose data is missing
  are disabled.
- **Programs without program-only figures.** When the program-activity figures that isolate a program inside
  its account (Pell, Head Start, SNAP benefits) are not available, the item is named and compared as the
  account ("Children and Families Services Programs (075-1536, which includes Head Start)") with an "account
  total, not program-only" caveat; no sentence gives the program's own amount.
- **Overlaps are refused.** A line inside its account, an account inside its agency or function, a program and
  its own components, two programs sharing a component, and an intragovernmental payment and the fund that
  receives it get no ratio, with the reason shown. Mixing gross items with net totals is flagged.
- **Sentences.** Only the templates in `compare.js` are used (“A = N × B”, “A = P% of B”, “A ≈ D days of B”);
  each comes with automatic caveats (one-time vs recurring money, budget authority vs outlays, TOA, proposed vs
  enacted, mandatory vs discretionary — eligibility rules in permanent law, the 2025 reconciliation act, or a
  proposal needing new law — the different years in which OMB and the Pentagon count P.L. 119-21 money, net vs
  gross, different statuses, account totals; rules in the spec, 1.2) and its sources, and can be copied or
  exported as CSV. The lint rejects judgment words (“only”, “just”, “massive”, …) in templates and glossary.
- **Program registry.** `programs.json` lists each program's components by exact identifier (exhibit, account
  and line; Treasury account; agency; function) with what it excludes and a cross-check; every component is
  resolved at build time and one that is missing becomes a review item, never a guess.

## Glossary and “how to read a budget number”

- **Glossary.** `glossary.json` has the definition, why it matters, the common mistake and an example for each
  term; examples are tokens filled from the edition's data at build time (an example whose data is missing is
  dropped with a warning), and the lint rejects literal dollar amounts in them. `GLOSSARY.md` is generated.
- **How to read a budget number.** Eight questions to ask of any figure (which measure, which year and status,
  gross or net, what it includes), with a worked example from the current edition: in the app (the “How to read
  a budget number” link at the top) and as a static page, `budget/how-to-read/`.
- The terms for the live counters (debt held by the public, intragovernmental holdings, interest on the debt,
  trust fund depletion) are in the glossary from the edition built after they were added.

## Editions and the yearly rollover


Each budget year is published as an **edition** and never rewritten once a newer one exists
([`docs/COMPARE_METHOD.md`](docs/COMPARE_METHOD.md), Part 2):

```
results/editions.json     {"current": <year>, "highest_budget_year": <year>, "editions": [{year, path, omb_budget,
                           dod_budget, partial, dod_stale, built_utc, omb_as_of, dod_as_of, review_items, status}]}
results/FY<year>/         index.json, both CSVs, REPORT.md, stats.json, glossary.json, programs.json, REVIEW.md, SHA256SUMS
results/index.json, …     copies of the current edition, so links made before editions keep working
```

- **Rollover.** When OMB publishes a new budget the build produces a new edition; the previous one becomes
  *archived* and is still selectable on the site (`#e=<year>`). If the Pentagon's exhibits for the new year are
  not out yet, the edition is **partial** (OMB's new year with the latest exhibits, labelled on the site).
- **Block vs warn.** A build is refused only when the data is wrong or unverifiable (the checks under
  [Validation](#integrity-and-anti-tampering-controls)). Things a new year legitimately changes are warnings
  collected in the edition's `REVIEW.md`: a defense account with no OMB match, an account renamed or new, a
  program component not found, a golden query whose expected result moved, a derived source that could not be
  fetched. The publish job opens (or updates) **one GitHub issue per edition**, “Review FY&lt;year&gt; edition”,
  with that list; nothing waits on it.
- **Never backwards.** An edition older than the highest budget year ever published (from `editions.json`, the
  edition folders and the git history of the ledger and the index) is refused, both by the build (the previous
  publish it compares against may not be older) and by the publish step.
- **Tests.** Structural search tests (ranking rules, codes, filters) block a build; each edition's content tests
  ([`tests/editions/FY<year>/golden_content.json`](tests/editions/)) only warn.
  `tests/rollover.py` builds a fake next-year OMB database from the current one (years shifted by one, one
  account renamed, one added) and checks that it publishes as a partial edition with warnings and leaves the
  current edition's files byte-identical. Edition-specific prose lives in `editions/FY<year>/` (NOTES.md for
  readers, site_notes.json for the site), never in the code.

## Integrity and anti-tampering controls

[SECURITY.md](SECURITY.md) explains how to verify the published files (SHA-256 checksums and signed build-provenance attestations), how to report a vulnerability privately, and the data-integrity design. The checks each build runs:


Every build writes `REPORT.md` and `stats.json` and **fails** (nothing is published) unless all of these hold:

- OMB's database loaded with at least 1,500 accounts; total outlays between $3T and $15T.
- The index's outlays for the latest actual year are within 0.1% of the database's own total (every row,
  offsetting receipts included).
- Defense lines are present: fresh, or the previously published lines kept and marked stale. A build with no
  defense lines and nothing published before fails.
- The defense request total is between $300B and $2T, and every exhibit has a non-zero request.
- On every defense line, discretionary + mandatory/reconciliation + spend plan = the exhibit's total.
- Where an exhibit file carries a “Total of Displayed Rows” line, its numbers match the lines.
- No all-zero accounts in the index; index under 8 MB.
- Neither the account rows nor the defense rows dropped more than 10% since the last publish of the same
  budget year.
- **Never backwards.** The previous publish is not older than the highest budget year ever published
  (`editions.json`, edition folders, git history), and neither is this build. In CI the previously published
  files must also pass `gh attestation verify` (files listed in `results/ATTESTATION_BASELINE` are accepted by
  their exact SHA-256 once, for the first build after editions were introduced).
- The budget year is at most the current fiscal year + 1, and OMB's file ends at the budget year + 4.
- Defense lines with no OMB account total at most $100M and 0.1% of their exhibit in each of the three years
  (smaller ones are review items), and no account-level gap of more than $1B between the Pentagon's lines and OMB appeared since the last
  publish of the same budget year.
- The glossary passes its lint (no literal dollar amounts in examples, no judgment words, all required terms).
- Anchors: for the same budget year, the latest actual year's total outlays and budget authority are within 1%
  of the last published build, and OMB's source row count did not drop more than 2%; the actual year's outlays
  are within 1% of the Treasury's Monthly Treasury Statement (checked when the Treasury API is reachable; a
  warning otherwise).
- At most 1% of active accounts rely on a CGAC or inferred Treasury code (catches a blanked code column).
- No row of OMB's source files appears twice (a duplicated row double counts).
- **The previous publish is verified first, failing closed.** The comparisons below use the last published
  `index.json` and `stats.json` only after they match `results/SHA256SUMS`. The build fails if the checksums do
  not match, if any of the three files is missing while the others exist, if no previous publish exists at all
  (only the very first build may run without one, explicitly: `BUDGET_FIRST_BUILD=1`), or if the previous index
  and stats disagree on the budget year.
- **Anti-tampering anchors on the OMB source.** Each build records the SHA-256 of OMB's two source files
  (REPORT.md, `sources.omb.sha256` in the index). If the file is the same as last time, every account's budget
  authority and outlays in every year must be identical to the last published build (when the pipeline code,
  whose SHA-256 is also recorded, has changed, every agency's totals in every year must be identical instead,
  since accounts may be grouped differently). If the budget year is the
  same but the file differs (OMB re-posted it, or someone altered it), no agency may move by more than 0.5% or
  $1B in any year, estimates and request included. A legitimate change is released only by the owner:
  commit `data/ACCEPT_CHANGE.txt` containing the new SHA-256 (copy it from the failed build's REPORT.md) and a
  one-line reason; the build then accepts it, waives the agency, total and row-count anchors for that file, and
  records the acceptance and the reason in REPORT.md. Remove the file once the change has been published.
- Each exhibit's request total is within 1% of OMB's budget authority for the accounts it covers (accounts
  shared between exhibits left out), which catches a mis-summed exhibit such as P-1 cost types counted twice.

Warnings (published in the report and in the edition's `REVIEW.md`, not fatal): sources taken from a seed,
cache or Internet Archive copy; missing exhibits; Treasury codes that had to be inferred; small defense accounts
with no OMB match; Pentagon lines and OMB accounts differing by more than 2%; program components not found or a
program total moving by more than half; derived sources that could not be fetched; glossary examples dropped;
rename and intragovernmental candidates for curation.

## Findability: search engines and AI assistants


The interactive app is a JavaScript page, which crawlers and AI assistants read poorly. So every publish also
generates, from the validated edition, a static layer that needs no JavaScript ([`findability_pages.py`](findability_pages.py),
renderer in [`findability.py`](findability.py)); nothing in it is written by hand:

| pages | URL | JSON |
|---|---|---|
| hub with key figures | `budget/` | `api/index.json` |
| account (money since FY2015; receipts and allowances excluded) | `budget/account/<federal-account>/` | `api/account/<federal-account>.json` |
| agency (net totals and all its accounts) | `budget/agency/<agency>/` | `api/agency/<agency>.json` |
| budget function and subfunction | `budget/function/<code>/`, `budget/subfunction/<code>/` | `api/function/<code>.json`, `api/subfunction/<code>.json` |
| registry program | `budget/program/<id>/` | `api/program/<id>.json` |
| Pentagon program line with money (budget activities grouped) | `budget/defense/<exhibit>/<account>-<line>/` | `api/defense/<exhibit>/<account>-<line>.json` |
| glossary term, how to read a budget number | `budget/glossary/<id>/`, `budget/how-to-read/` | `api/glossary/<id>.json` |
| edition | `budget/edition/fy<year>/` | `api/edition/fy<year>.json` |

Each page has one H1, a summary sentence from neutral templates (the lint rejects judgment words), a figures
table with measure, year and status, an inline SVG chart, sources, related pages, the date of the data, a citation
line and a deep link into the app. The head carries a unique title and description, a canonical URL, Open Graph
and Twitter tags with one generated share image, and JSON-LD: `BreadcrumbList` everywhere and schema.org
`Dataset` on the data pages and the app's home (creator, licence, CSV/JSON distributions, temporal and spatial
coverage, measured variables, the official sources it is based on, date modified, citation) for Google Dataset
Search. JSON-LD is data, not script, so the strict Content-Security-Policy is unchanged; the static pages have
no script at all.

Crawl files: `sitemap.xml` (an index of sitemaps of at most 50,000 URLs, `lastmod` = date of the data),
`robots.txt` (every crawler allowed, AI crawlers named), `llms.txt` and `llms-full.txt` (what the database is, key
figures of the current edition, how to cite, URL patterns), `CITATION.cff` (GitHub's "Cite this repository").
`findability-manifest.txt` lists the SHA-256 of every generated file; the publish job signs it with the other
published files, and the next build checks every generated file against it.

- **Base URL.** One place: `base_url` in [`site.config.json`](site.config.json). For a custom domain, set it
  there; canonical URLs, sitemaps and llms.txt follow, and a `CNAME` file is written, on the next build.
- **IndexNow.** After a successful publish the workflow sends the URLs of changed pages to `api.indexnow.org`
  (Bing, and through it DuckDuckGo, Yandex and others). The key is public by design (`<key>.txt`). A failed ping
  only warns.
- **Google and Bing.** The owner's public verification tokens are in `site.config.json`: the generator writes
  `google4b4aac9a83330270.html` and `BingSiteAuth.xml` at the site root and the `google-site-verification` and
  `msvalidate.01` meta tags on the home page (copies of the two files are committed, so they are served before the
  first generated publish; a test checks that they match). Once they are live, click Verify in Google Search
  Console (URL-prefix property for the base URL) and in Bing Webmaster Tools, then submit `sitemap.xml` in both.
- **Host root.** Crawlers read `robots.txt` and `llms.txt` at the root of the host. On a GitHub Pages project
  site the host root belongs to the owner's `<user>.github.io` repository: everything is allowed there by
  default, and the sitemap is submitted directly. With a custom domain the generated files are at the root.

Run locally: `python3 findability_pages.py` (writes into this folder), `python3 findability.py check .`,
`python3 tests/findability_test.py` (scratch copy; part of `./run.sh --selftest`).

## Running it yourself


```bash
./run.sh              # download the sources, build into output/, validate (exit 1 if any check fails)
./run.sh --offline    # rebuild from the files already in data/raw
./run.sh --selftest   # offline tests (pipeline, lint, search, compare, derived fixtures, rollover, golden queries)
./run.sh --publish    # build, then publish as an edition (results/FY<year>/), commit and push
node tests/search.test.js output/index.json   # golden queries against a fresh build
python3 -m http.server 8000                    # then open http://localhost:8000/
```

Requirements: Python 3.10+, and Node.js for the search tests. `requirements.txt` pins exact versions;
`requirements-ci.txt` pins them with hashes for the CI build. Environment variables: `BUDGET_DATA_DIR`,
`BUDGET_OUTPUT_DIR`, `BUDGET_RESULTS_DIR` (default `results/`), `BUDGET_PREVIOUS_INDEX` (the published index the
build compares against; default: the same budget year's edition, else the current edition),
`BUDGET_DERIVED_FIXTURES` (tests only: read derived sources from a fixture folder), `BUDGET_NO_PUSH=1`
(publish.sh commits without pushing).

`setup_on_mac.sh` creates the GitHub repository, saves seed copies of the source spreadsheets from a normal
connection (the Pentagon's site often refuses cloud servers), turns on GitHub Pages and starts the first build.

## Tests

Tests: `./run.sh --selftest` runs the pipeline on synthetic spreadsheets with the real column layouts
(including the source-file anchors, the owner's acceptance file, duplicated rows, the fail-closed check of the
previous publish, the never-backwards check, the stale-defense fallback, editions and the failure when nothing
was published), the lint (`tests/lint.py`), the search-engine and compare unit tests, the structural search
tests, the derived-source parsers on recorded fixtures (`tests/fixtures/derived/`, synthetic values), the
rollover simulation (`tests/rollover.py`), and the current edition's golden queries (warnings).

| test | what it checks | runs |
|---|---|---|
| `./run.sh --selftest` (`budget_pipeline.py --selftest`) | the pipeline on synthetic spreadsheets with the real layouts | CI build, blocking |
| `tests/lint.py` | glossary, template wording (judgment words), fiscal years typed into code | CI, blocking |
| `tests/derived_test.py` | derived-source parsers on recorded fixtures | CI, blocking |
| `tests/search.test.js`, `tests/compare.test.js` | search ranking and golden queries; compare rules | CI (golden content: warnings) |
| `tests/treasury.test.js` | the headline's deficit or surplus from receipts − outlays (`--render`: in a browser, Treasury API stubbed) | CI, blocking |
| `tests/counters.test.js` | the three live counters on real-shaped rows, the Python twin, the projections warning (`--render`: ticking, reduced motion, CSP, 390 px, API failure) | CI, blocking |
| `tests/findability_test.py` | the static pages: structure, links, determinism, verification files, the live-figures page | CI, blocking |
| `tests/assets_test.py` | every script in `index.html` carries its current content hash | CI, blocking |
| `tests/publish_race_test.sh` | concurrent publishers, re-runs of old commits, conflicts outside generated files | CI, blocking |
| `tests/rollover.py` | the fiscal-year rollover on a fake next-year database | CI build (needs downloaded sources) |
| `tests/hits.test.js` | the page-load counter image: on the app and static pages, fixed size, one load per view, no policy violations, no script on static pages, 390 px (needs Playwright; hits.sh stubbed) | by hand: `node tests/hits.test.js <folder with generated pages>` |
| `tests/check_links_test.py` | the link checker: which addresses it reads, how answers are judged (local server) | CI, blocking |
| `tests/check_links.py` | every address in README.md, SECURITY.md, GLOSSARY.md, docs/, llms.txt and data/projections.json answers | CI publish, warning only (review issue) |

## Known problems, limitations and risks


Read these before quoting a number.

**Not an official source.** This is an independent tool that reorganises official data. It can be wrong in
ways the checks do not catch. Every figure should be verified against the linked OMB, Pentagon,
USAspending.gov or Treasury record before it is published or used for a decision.

**Search results must never be added up.**
- Accounts contain program lines: an account and its own defense lines both appear.
- Gross vs net: spending accounts alone add to more than the official total of outlays (figures for the current
  edition in the [edition notes](editions/)); the difference is offsetting receipts (recorded as
  negative spending, hidden by default) and intragovernmental payments.
- Intragovernmental payments are counted twice if added to the funds that receive them: 075-0580 Payments to
  the Medicare trust funds; 097-0040 and 097-0041 payments to the Military Retirement Fund; 097-0850 and the 14 Medicare-eligible retiree health
  fund contribution accounts (Army, Navy, Marine Corps, Air Force, Space Force, reserve and guard components,
  Coast Guard, NOAA, HHS) paying into 097-5472; 028-0404 Social Security trust funds; 024-0200 Civil Service
  Retirement; 024-0206 annuitants' health benefits; Foreign Service, Railroad, judiciary and DC pension and
  retirement funds; the Unemployment Trust Fund (016-0178); the Postal Service Fund; Superfund and other trust
  funds; and 020-0555/0556/0557 and 020-1880 (interest credited to government accounts). These carry an
  INTRAGOVERNMENTAL tag. The list (`INTRAGOV` in `budget_pipeline.py`) was made by reviewing every spending
  account titled “Payment(s) to”, “Contribution(s) to/for”, “Federal/General Fund payment”, “… Retiree Health
  Fund Contribution” or “Interest paid to”; payments to states, international organisations, bodies outside
  the budget and bond issuers are real spending and are not tagged. Accounts with other titles may still be
  intragovernmental.
- Net agency and function totals in the detail view come from the whole database and are the right figures to
  quote; budget authority by agency on the live agency chart (USAspending) includes trust funds and offsetting
  collections and sums to more than total outlays.

**OMB and the Pentagon disagree, and the reasons are timing and classification, not error.** The Pentagon's
“enacted” column can include reconciliation spend-plan money that OMB scores in an earlier year; the request
can include proposed mandatory money that needs new law; the two sources can place the same money in different
accounts; and a program's total is rarely one line. The current edition's cases, with figures, are in the
[edition notes](editions/); the About panel lists every account where the two differ by more than
2%. Do not quote a program total from a single line: use the registry program, and read its components. Published
figures from the Congressional Research Service that the current edition's totals can be checked against
(the request split, enacted military construction, how P.L. 119-21 money is counted), with their addresses,
are listed under the [edition figures](#whats-in-the-data).

**What is not in the data.**
- Continuing resolutions, appropriations acts, rescissions and supplementals enacted after the budget was
  printed are in neither source until the next budget. The Pentagon's “enacted” column is what its exhibit
  calls enacted when the budget was printed.
- OMB's figures for the year before the request are the budget's **estimate**, not actuals; those actuals
  arrive with the next OMB database. The headline and the About panel show the Treasury's actual total outlays
  (September Monthly Treasury Statement) beside OMB's estimate. For linkable accounts the detail view shows live
  USAspending.gov obligations and outlays for that year when available (best effort; not shown when
  USAspending does not return the account).
- P-1 quantities and cost types are carried when the exhibit file has them (blank, never zero, when it does
  not). Unit costs are not computed: quantities and amounts often cover different things (advance procurement,
  modifications, spares).
- Interest: gross interest on Treasury debt securities (subfunction 901) includes interest credited to government
  accounts, which comes back to them as receipts; net interest (function 900) is the figure to quote (the
  registry program “net interest”). The “interest on the debt” search returns 020-0550 first.
- Classified programs appear only as top-line totals (“Classified Programs”) or not at all.
- The 1976 transition quarter (TQ) is not in the CSV.
- Some accounts have no Treasury agency code in OMB's file (the count is in the generated figures); their code is
  inferred from the agency (shown with ≈, not linked; listed in REPORT.md). A few more have none at all, where the agency mixes codes or
  the inferred code would belong to another account.
- Accounts dormant since FY2000 are in the CSV only. Accounts with nothing in the last five actual years are
  hidden in search unless “inactive” is ticked.

**Sources and freshness.**
- The Pentagon's site often refuses automated downloads from cloud servers. The build then uses the latest
  Internet Archive capture of each exhibit, and the committed seed copies after that. An Archive copy can be
  older than the file on the comptroller's site if the Pentagon revises an exhibit; the About panel and
  REPORT.md give the channel and date of every file. If no defense exhibits can be fetched at all, the
  previously published lines are kept and marked **stale** on the site.
- When OMB's database comes from the seed copy, the data is as old as that copy (REPORT.md says so). The seed
  copies are refreshed only by running `setup_on_mac.sh` again.
- A new budget's OMB database and Pentagon exhibits can arrive weeks apart. Until both are in, accounts and
  defense lines are from different budget years; the site shows a banner when that happens.
- The Treasury headline and agency chart are live: if those APIs change or are down, the page says so and the
  rest still works. The Treasury headline picks rows by statement date and line number and computes the
  balance as receipts − outlays ([how](#the-treasury-headline-receipts-outlays-deficit-or-surplus)).
- The live counters are estimates between official figures: the debt moves at the past year's average rate,
  not the actual daily change, and the interest counter at the past twelve months' average. Real borrowing and
  interest arrive in steps (auctions, tax dates, debt-limit periods, monthly accruals), so the estimate can be
  above or below the next official figure. The interest counter is gross interest, not net interest.
- The Social Security countdown is to the start of a projected quarter under the Trustees' intermediate
  assumptions; the quarter moves with each annual report, and `data/projections.json` is updated by hand.
- The Fiscal Data category names and fields used by the counters were checked against the API in December
  2026; if Treasury renames a category, the interest counter stops rather than showing a wrong split.
- USAspending account links can still 404 for accounts USAspending has not loaded; they are offered only where
  the account is a real Treasury spending account, but this is not checked against USAspending at build time.
- Contract and grant search needs at least 3 characters and searches USAspending's keyword index (award
  descriptions, recipients), not the budget.

**Compare and the registry.** Program totals are the registry's sum of named lines or accounts, not an official
program total; each says what it excludes (usually operation and support, personnel, construction). The derived
units depend on OMB's and the Census Bureau's files being reachable at build time; when they are not, the
previous values are kept and marked stale, or the unit is disabled. The download addresses and parsers for these
sources have been tested only on recorded fixtures, not against the live files.

**Search.** Aliases are hand-maintained and cover common acronyms only; an acronym or nickname that is not in
`synonyms.json` and not in any official title will not be found (add it, and a golden query). Matching is by
whole words, so very short abbreviations inside titles (“AMD”, “EW”) match only as whole words.

**Security and integrity risks.** See [SECURITY.md](SECURITY.md). In short: the published files are signed with
build-provenance attestations and listed in `SHA256SUMS`; the downloaded spreadsheets are parsed with
`openpyxl` and `defusedxml` but are still untrusted input; the build depends on GitHub Actions and PyPI
packages pinned by commit and hash.

## Citation

Please cite the underlying official sources (see [Sources](#sources)) and, if useful, this tool:
[`CITATION.cff`](CITATION.cff). Each static page carries its own citation line with the edition and the date of
its data.

## License

Code: MIT ([`LICENSE`](LICENSE)). Data: U.S. Government works (public domain).

## Contact

Yobie Benjamin | yobie AT ieee DOT org | [linkedin.com/in/yobie](https://www.linkedin.com/in/yobie)

Security issues: see [SECURITY.md](SECURITY.md) (private reporting).
