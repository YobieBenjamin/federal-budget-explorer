# Federal Budget Explorer

**Search it:** https://yobiebenjamin.github.io/federal-budget-explorer/

Yobie Benjamin | yobie AT ieee DOT org | [linkedin.com/in/yobie](https://www.linkedin.com/in/yobie)

One search box for the U.S. federal budget. Type a program, agency, account, code or contractor (“F-35”,
“ICBM”, “Medicaid”, “057-3010”, “0604840F”) and see, side by side:

- **In the budget**: every federal budget account with money since FY2000 (budget authority and outlays
  through the latest request and projections), and every Pentagon program line (R-1 research, P-1 procurement,
  O-1 operations, M-1 personnel, C-1 construction, RF-1 revolving funds) with its prior-year, current-year and
  requested amounts, split into discretionary, mandatory/reconciliation and P.L. 119-21 spend-plan money.
- **Contracts and grants**: the largest matching awards for any fiscal year, live from USAspending.gov.
- **Government totals**: receipts, outlays, deficit or surplus and debt, live from the Treasury.
- **Agencies**: every agency's budget authority and outlays, and for each one its budget functions and largest
  accounts, live from USAspending.gov.

**This is an independent research tool, not an official source.** Every row links to the official record it
came from where one exists; check figures there before relying on them. See
[Known problems, limitations and risks](#known-problems-limitations-and-risks) before using a number in print.

---

## Contents

1. [Using the site](#using-the-site)
2. [Sources](#sources)
3. [How it works](#how-it-works)
4. [The index: every field](#the-index-every-field)
5. [The CSV downloads: every column](#the-csv-downloads-every-column)
6. [Validation and data-integrity checks](#validation-and-data-integrity-checks)
7. [Running it yourself](#running-it-yourself)
8. [Known problems, limitations and risks](#known-problems-limitations-and-risks)
9. [Security](#security)
10. [Licence and citation](#licence-and-citation)

---

## Using the site

**Search.** The search box matches whole words in names, codes, organizations, account titles, agencies,
bureaus, budget activities and budget functions. It understands:

- *Codes*: federal accounts with or without the dash (`057-3010`, `0573010`), program elements (`0604840F`),
  budget line items (`ATA000`), account symbols (`3010F`). An exact code match ranks first.
- *Spellings*: `F-35` = `F35` = `f 35`; plurals match singulars (`submarines` finds “Submarine”); common words
  (“the”, “of”, “and”…) and years (“navy shipbuilding 2027”) are ignored for matching.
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
whole name) the larger request comes first. Lines whose request moved to another account carry a note (THAAD:
MDA's line MD07 in Procurement, Defense-Wide has $0 requested for FY2027 after $955M and $823M; the request is
in Missile Procurement, Army, line 8046C20200, $11.44B). F-35A/CTOL, F-35B/STOVL and F-35C are exact aliases:
they return only the Air Force, STOVL or carrier-variant lines.

**Filters.** All / Budget accounts / Defense program lines; agency; DoD organization; exhibit; budget
activity; discretionary / mandatory / both; budget function. Each filter shows how many results it would
leave. Offsetting-receipt accounts and accounts inactive since FY2021 are hidden unless you tick them.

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

**Share and export.** The address bar holds the whole view (query, award year and type, filters, sort,
amount mode, open detail): copy it, or use “Copy link”. “Export CSV” downloads every result of the current
view (not just the visible page), in dollars, with blank cells for amounts that are not reported.

**About the data.** The panel at the bottom of the page lists where each source came from this week (live
download, Internet Archive copy or committed seed copy, and its date), the OMB-vs-Pentagon timing note, the
gross-vs-net reconciliation, every account where the Pentagon's lines and OMB's account differ by more than
2%, and the intragovernmental payment accounts.

**Numbers.** `$0` means the source reports zero. `n/a` means the source does not report that amount (for
example the C-1 exhibit lists only the request year). Negative values are shown with a minus sign and charted
below a labelled zero line.

## Sources

| source | what | how the site gets it |
|---|---|---|
| [OMB Public Budget Database](https://www.govinfo.gov/app/collection/budget) (govinfo.gov, `BUDGET-<year>-DB-1.xlsx` budget authority and `-2.xlsx` outlays) | every account, BA since 1976 and outlays since 1962, by year through the projection years, with BEA category, on/off-budget status and subfunction | weekly build |
| [Under Secretary of Defense (Comptroller) budget materials](https://comptroller.war.gov/Budget-Materials/) (`r1/p1/o1/m1/c1/rf1_display.xlsx`) | Pentagon program lines | weekly build: comptroller site (both domains), else the latest Internet Archive copy, else committed seed copies |
| [USAspending.gov API](https://api.usaspending.gov/) | contracts, grants, agency budgets, account obligations and outlays | live, from the visitor's browser |
| [Treasury Fiscal Data API](https://fiscaldata.treasury.gov/api-documentation/) | Monthly Treasury Statement (Table 1), Debt to the Penny | live, from the visitor's browser |

## How it works

The site is static: `index.html`, `app.js`, `search.js`, `synonyms.json` and `results/`. It runs entirely in
the visitor's browser and talks only to its own origin, `api.usaspending.gov` and
`api.fiscaldata.treasury.gov` (enforced by a Content-Security-Policy). There is no server, no tracking, no
cookies and no third-party code or fonts.

OMB's database and the Pentagon's exhibits are spreadsheets with no search API, so a GitHub Actions job
([`.github/workflows/build.yml`](.github/workflows/build.yml)) runs every Monday:

1. **build** (read-only token): installs hash-pinned dependencies, runs the offline self-test, downloads the
   sources (`budget_pipeline.py`), builds `output/index.json` and the CSVs, validates them (the build fails on
   any failed check), and runs the golden search queries on the new index.
2. **publish** (write token): copies a validated build into `results/` (`publish.sh`), writes `SHA256SUMS`
   over every published file, commits, and signs a build-provenance attestation for each file.

`budget_pipeline.py` in outline:

- **Download.** OMB: the newest budget year available (tries FY+1, FY, FY−1, FY−2), else a cached copy, else
  `seed/omb/`. DoD: each exhibit from the comptroller site, else the latest Internet Archive capture (tried for
  every candidate year, including a newly released budget), else `seed/dod/`; a year is used when at least 4 of
  the 6 exhibits are found. The channel (live/archive/seed/cache) and source date of each file are recorded and
  published.
- **Accounts.** Rows are combined per account (OMB agency, account code and name): an account OMB lists under
  more than one bureau after a reorganisation (075-0321 MIECHV, 075-8175 Vaccine Injury, 075-0946 WTC Health,
  014-1700 BSEE, 014-1917 BOEM …) becomes one row with a continuous history and a note; 37 rows in the FY2027
  index are combined this way (absorbing 33 other rows with money since FY2000). Rows are combined only when their Treasury codes are equal or one is blank: the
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
  Column spellings are normalised (`PL119-21` → `PL 119-21`; P-1's `FY 2027 Mandatory` → `FY 2027 Mandatory
  Request`). M-1 lines titled only with a service or personnel-account name (“Navy”) get a descriptive title
  (“Medicare-Eligible Retiree Health Fund Contribution, Navy — Health care contribution - Enlisted”); the CSV keeps
  the source title. The C-1 exhibit has no discretionary/mandatory columns: a project is discretionary where OMB
  shows no mandatory money in its account that year; where OMB does (FY2027 family housing, $2.68B), the split is
  published at account level from OMB and the projects' parts stay null. Each year's source columns are classified as total, discretionary, mandatory or
  reconciliation, or P.L. 119-21 spend plan, and checked to add up. Lines with zero in every year are dropped
  from the index (kept, flagged, in the CSV). R-1 copies of research activities that O-1 or P-1 already carry
  (Defense Health Program 0130D, Chemical Demilitarization 0390D) are flagged *memo* when the amounts match
  year by year, and left out of every total. DoD account symbols map to Treasury accounts by suffix
  (A→021, N/M→017, F/S→057, D→097) with an explicit crosswalk for accounts Treasury holds defense-wide
  (4930 working capital funds, 0516 BRAC, 0810 environmental restoration → 097).

## The index: every field

`results/index.json` (about 2.8 MB, 0.4 MB compressed). Amounts are **thousands of dollars**. Rows are arrays;
each block's `fields` list gives the positions.

Top level: `schema` (2), `built_utc`, `omb`, `dod`, `sources`, `reconciliation`.

`omb`: `budget` (request year), `years` (FY2000 to the last projection year), `actual_through`,
`estimate_year`, `units`, `source`, `functions` (code → budget function name), `totals_by_agency` and
`totals_by_function` (net of every row in the database, offsetting receipts included: `{ba: [...], outlays:
[...]}` aligned with `years`), and `rows` with these fields:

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

## The CSV downloads: every column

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
and quantity cells are blank (never 0) when the exhibit file lacks them; the index published on 2026-12-01 was
rebuilt from an earlier CSV without them, and they are populated from the real P-1 by the weekly build. Units:
thousands of dollars.

Both files are written deterministically (no timestamp inside the gzip), so unchanged data gives identical
bytes and the same checksum.

## Validation and data-integrity checks

Every build writes `REPORT.md` and `stats.json` and **fails** (nothing is published) unless all of these hold:

- OMB's database loaded with at least 1,500 accounts; total outlays between $3T and $15T.
- The index's outlays for the latest actual year are within 0.1% of the database's own total (every row,
  offsetting receipts included).
- Defense lines are present: fresh, or the previously published lines kept and marked stale. A build with no
  defense lines and nothing published before fails.
- The defense request total is between $300B and $2T, and every exhibit has a non-zero request.
- On every defense line, discretionary + mandatory/reconciliation + spend plan = the exhibit's total.
- Where an exhibit file carries a “Total of Displayed Rows” line, its numbers match the lines.
- Every defense account maps to an OMB account (or an exception listed, with its reason, in
  `DOD_FA_EXCEPTIONS`).
- No all-zero accounts in the index; index under 8 MB.
- Neither the account rows nor the defense rows dropped more than 10% since the last publish.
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
  On the FY2027 data every exhibit is within 0.06%.

Warnings (published in the report, not fatal): sources taken from a seed, cache or Internet Archive copy;
missing exhibits; Treasury codes that had to be inferred.

Tests: `./run.sh --selftest` runs the pipeline on synthetic spreadsheets with the real column layouts (65
checks, including the source-file anchors, the owner's acceptance file, duplicated rows, the fail-closed check of the previous publish, the stale-defense fallback and the failure when nothing was published), the search-engine
unit tests, and the golden queries in [`tests/golden.json`](tests/golden.json) against the published index.
The build job also runs the golden queries against each new index before publishing.

## Running it yourself

```bash
./run.sh              # download the sources, build into output/, validate (exit 1 if any check fails)
./run.sh --offline    # rebuild from the files already in data/raw
./run.sh --selftest   # offline tests (pipeline, search engine, golden queries)
./run.sh --publish    # build, then copy into results/, commit and push
node tests/search.test.js output/index.json   # golden queries against a fresh build
python3 -m http.server 8000                    # then open http://localhost:8000/
```

Requirements: Python 3.10+, and Node.js for the search tests. `requirements.txt` pins exact versions;
`requirements-ci.txt` pins them with hashes for the CI build. Environment variables: `BUDGET_DATA_DIR`,
`BUDGET_OUTPUT_DIR`, `BUDGET_PREVIOUS_INDEX` (the published index the build compares against; default
`results/index.json`), `BUDGET_NO_PUSH=1` (publish.sh commits without pushing).

`setup_on_mac.sh` creates the GitHub repository, saves seed copies of the source spreadsheets from a normal
connection (the Pentagon's site often refuses cloud servers), turns on GitHub Pages and starts the first build.

## Known problems, limitations and risks

Read these before quoting a number.

**Not an official source.** This is an independent tool that reorganises official data. It can be wrong in
ways the checks do not catch. Every figure should be verified against the linked OMB, Pentagon,
USAspending.gov or Treasury record before it is published or used for a decision.

**Search results must never be added up.**
- Accounts contain program lines: an account and its own defense lines both appear.
- Gross vs net: spending accounts alone add to about **$8.83T** of FY2025 outlays against the official
  **$7.01T**; the difference is offsetting receipts (recorded as negative spending, hidden by default) and
  intragovernmental payments.
- Intragovernmental payments are counted twice if added to the funds that receive them: 075-0580 Payments to
  the Medicare trust funds; 097-0040 and 097-0041 payments to the Military Retirement Fund (097-0041:
  **$22.59B in FY2025, $31.55B requested for FY2027**); 097-0850 and the 14 Medicare-eligible retiree health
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

**OMB and the Pentagon disagree, and the reasons are timing and classification, not error.**
- *Reconciliation timing.* The Pentagon's “FY2026 enacted” column includes **$144.6B** of P.L. 119-21
  (reconciliation act) spend-plan money; OMB scores that money in FY2025. Prior-year columns of the two sources
  therefore differ by roughly that amount in opposite directions. The site shows the spend plan as a separate
  part and labels the column accordingly.
- *Proposed mandatory money.* The FY2027 defense request totals **$1.450T** in the exhibits. Excluding
  military construction, **$1.072T** is discretionary and **$347.3B** proposed mandatory or reconciliation
  funding that requires new legislation. Military construction (C-1, **$31.3B**) has no split in the exhibit;
  OMB's database puts **$2.68B** of it (family housing) in mandatory. Counting C-1 that way, the request is
  **$1.100T** discretionary and **$350.0B** mandatory (counting all of C-1 as discretionary would give $1.103T).
  For FY2026, OMB shows **$19.7B** of military-construction budget authority in the same accounts (OMB's
  FY2026 estimate column; the C-1 exhibit has no FY2026 amounts). The site shows discretionary by default.
- *RF-1 FY2026 “Mandatory Enacted”.* The RF-1 exhibit shows $2.05B of FY2026 mandatory enacted money:
  $2.0B for the National Defense Stockpile, which matches P.L. 119-21 §20004(a)(40) (“$2,000,000,000 … through
  the National Defense Stockpile Transaction Fund”) exactly, and $52.4M for Air Force working-capital-fund
  transportation, whose legal source the exhibit does not state. It is shown as mandatory, not as spend plan.
- *Account placement.* In the FY2027 releases about **$5.76B** of missile defense (THAAD and others) sits in
  Army missile procurement (021-2032) in the Pentagon's P-1 but in Procurement, Defense-wide (097-0300) in
  OMB's database (+$5.76B / −$5.76B). Both are shown as published; the About panel lists every account where
  the two differ by more than 2%. A full line-by-line OMB↔DoD reconciliation is not attempted.
- *Defense Health Program.* In FY2027 account 0130D is titled “Combat and Operational Medicine Program”, and
  Private Sector Care ($22.2B requested) moves to a proposed new account 097-0146; the 0130D O-1 line for
  Private Sector Care shows $0 in the request. Search for “defense health” or “DHP” finds both.
- *Unresolved: Columbia-class and F-35 totals.* The P-1 COLUMBIA Class Submarine line (Shipbuilding and
  Conversion, Navy) shows **$15.20B** for FY2027 (exhibit total) against **$16.04B** in CRS reporting; the
  Columbia program also appears in the National Sea-Based Deterrence Fund, and the F-35 appears in several
  lines, services and budget activities (and as “Joint Strike Fighter CV” / “JSF STOVL” in the Navy). The gap
  is most likely the cost-type basis (full funding vs advance procurement vs prior-year advance procurement,
  shown separately in the CSV) and which accounts are counted; it has not been reconciled. Do not quote a
  program total from a single line.

**What is not in the data.**
- Continuing resolutions, appropriations acts, rescissions and supplementals enacted after the budget was
  printed are in neither source until the next budget. The “FY2026 enacted” column is what the Pentagon's
  exhibit calls enacted when the budget was printed.
- OMB's FY2026 figures are the budget's **estimate**, not actuals; FY2026 actuals arrive with the next OMB
  database. The headline and the About panel show the Treasury's actual FY2026 total outlays (September
  Monthly Treasury Statement) beside OMB's estimate. For linkable accounts the detail view shows live
  USAspending.gov obligations and outlays for FY2026 (a closed year) when available (best effort; not shown when
  USAspending does not return the account).
- P-1 quantities and cost types are carried when the exhibit file has them (blank, never zero, when it does
  not; the index published on 2026-12-01 has none, see above). Unit costs are not computed: quantities and
  amounts often cover different things (advance procurement, modifications, spares).
- Interest: gross interest on Treasury debt securities (subfunction 901) was **$1,215.6B** in FY2025 =
  020-0550 Interest on Treasury Debt Securities (gross) **$983.3B** + 020-0555 **$187.4B** + 020-0556 **$22.1B**
  + 020-0557 **$22.8B**. The three 055x accounts credit interest to government accounts (trust funds and
  others), which comes back to them as receipts; net interest (function 900) was **$970.1B** and is the figure
  to quote. The “interest on the debt” search returns 020-0550 first.
- Classified programs appear only as top-line totals (“Classified Programs”) or not at all.
- The 1976 transition quarter (TQ) is not in the CSV.
- 92 accounts in the index have no Treasury agency code in OMB's file; their code is inferred from the agency
  (shown with ≈, not linked; listed in REPORT.md). A few more have none at all, where the agency mixes codes or
  the inferred code would belong to another account.
- Accounts dormant since FY2000 are in the CSV only. Accounts with nothing since FY2021 are hidden in search
  unless “inactive” is ticked.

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
  rest still works. The Treasury headline picks rows by statement date and line number (current year-to-date =
  the last Year-to-Date line of the latest statement; full year = the same line of the September statement) and
  shows deficits and surpluses as positive amounts with the right word.
- USAspending account links can still 404 for accounts USAspending has not loaded; they are offered only where
  the account is a real Treasury spending account, but this is not checked against USAspending at build time.
- Contract and grant search needs at least 3 characters and searches USAspending's keyword index (award
  descriptions, recipients), not the budget.

**Search.** Aliases are hand-maintained and cover common acronyms only; an acronym or nickname that is not in
`synonyms.json` and not in any official title will not be found (add it, and a golden query). Matching is by
whole words, so very short abbreviations inside titles (“AMD”, “EW”) match only as whole words.

**Security and integrity risks.** See [SECURITY.md](SECURITY.md). In short: the published files are signed with
build-provenance attestations and listed in `SHA256SUMS`; the downloaded spreadsheets are parsed with
`openpyxl` and `defusedxml` but are still untrusted input; the build depends on GitHub Actions and PyPI
packages pinned by commit and hash.

## Security

See [SECURITY.md](SECURITY.md) for how to verify the published files, how to report a vulnerability privately,
and the data-integrity design.

## Licence and citation

Code: MIT. Data: U.S. Government works (public domain). Please cite the underlying official sources and, if
useful, this tool ([`CITATION.cff`](CITATION.cff)).
