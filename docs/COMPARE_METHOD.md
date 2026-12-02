# Compare and fiscal-year rollover: methodology spec

Status: design spec for implementation. Owner of the method: budget analyst review. Applies from the FY2027 edition
onward and must survive the FY2028 rollover without hand edits.

Principles, in order: (1) never compare unlike measures silently; (2) every number shows measure, fiscal year,
status (actual / enacted / estimate / request) and source; (3) the site states facts and ratios, never judgments;
(4) curated lists may go stale, so they warn, while data-integrity checks block.

---

## Part 1. Compare

### 1.1 What can be compared

2 to 4 items, each one of:

| item type | identity | measures available |
|---|---|---|
| account | federal account (OMB row) | BA, outlays (all years); mandatory part |
| defense line | exhibit + account + line ID (+ budget activity) | TOA for actual / enacted / request year only; split disc / mand / spend plan |
| program | entry in the program registry (1.3) | whatever all its components share |
| agency | OMB agency, net (all accounts incl. offsetting receipts) | BA, outlays |
| function / subfunction | OMB function code, net | BA, outlays |

### 1.2 Default measure (the "common measure" rule)

The compare view computes the set of measures that **every** item has for the chosen year, and uses the first
available in this order:

1. **Outlays, latest actual year** (FY2025 in the FY2027 edition), if every item has outlays. Outlays are
   cash spent in the year, the measure CBO and Treasury report, and the only one that is comparable between
   one-time purchases and recurring benefits *in that year*.
2. **Budget authority, same fiscal year and same status**, if any item is a defense line or program made of
   lines (lines have no outlays). Defense line TOA is treated as BA (TOA = BA plus/minus transfers and
   prior-year adjustments; differences are small and noted in the caveat).
3. Nothing else is defaulted. The user may switch measure; the switch is refused for items lacking it.

Rules:
- **Same status.** Default year: the **latest year that is "actual" for every item, in both sources**
  (FY2025 in the FY2027 edition: the Pentagon's actual column and OMB's actual year). Revised after review:
  an earlier draft defaulted to the latest enacted year (FY2026), which set the Pentagon's enacted figures
  beside OMB's estimates. Enacted, estimate and request years stay selectable; the year selector and every
  number carry their status ("enacted", "estimate", "request (proposed)").
- **Discretionary vs mandatory.** Default is the **total** (disc + mand). The split is always shown under the
  total. Proposed mandatory/reconciliation money is never included in a "request" default without the
  "proposed, needs new law" label.
- **Which kind of mandatory money** (revised after review). The caveat names the kind that dominates the item's
  non-discretionary money in the chosen year. For Pentagon lines it follows the exhibit's column names: a
  "Reconciliation" column in a past year (the FY2025 column on the R-1, P-1 and O-1) and the "PL 119-21 Spend
  Plan" column are "money provided by the 2025 reconciliation act (P.L. 119-21)"; a "Mandatory Request" or
  "Reconciliation Request" column in the request year is "proposed mandatory funding requiring new law"; any
  other mandatory column is permanent law. For OMB accounts it is permanent law, worded "mandatory: the amount
  is set by eligibility rules in permanent law" for benefit programs (functions 550, 570, 600, 650, 700, and
  registry benefit programs), which may be funded through annual appropriation acts.
- **P.L. 119-21 timing.** "P.L. 119-21 money enacted in FY2025 is counted by OMB in FY2025 and by the Pentagon in
  FY2026" is added when a Pentagon item holds money from an exhibit column that names it (the past-year
  "Reconciliation" column or the "PL 119-21 Spend Plan" column). OMB's database does not label that money, so on
  the OMB side it is detected, and the caveat is hedged: "This account received one-time mandatory money in FY2025
  (largely from the 2025 reconciliation act, P.L. 119-21). OMB counts such money in FY2025; the Pentagon counts its
  P.L. 119-21 money in FY2026." Detection (revised after review), on the jump over the year before: FY2025
  mandatory budget authority minus FY2024's is at least $100M and at least twice FY2024's, and FY2026's is at most
  50% of FY2025's. In the FY2027 edition this flags 86 OMB account rows, among them NASA's Exploration (080-0124),
  the Golden Dome for America Fund (097-3007) and DHS Operations and Support (070-0530: $1.92B, $10.04B, $2.71B),
  and not SNAP, Medicaid, WIC, Medicare or Social Security (tested in tests/editions/FY2027/compare_content.json).
  Some flagged accounts were funded by other laws of that year, hence "largely".
- **Context.** When the measure is budget authority, each item's outlays in the same year are shown beside it
  (Pentagon lines have none).
- **Gross vs net.** Accounts and lines are gross (no offsetting receipts); agencies and functions are net.
  A compare mixing a gross item with a net item shows the warning in 1.7.

### 1.3 Program registry (`programs.json`)

A small curated file mapping a public program name to its budget components. Each entry:

```
{ "id": "thaad", "name": "THAAD (Terminal High Altitude Area Defense)",
  "kind": "weapon system" | "benefit program" | "grant program" | "agency program",
  "components": [ { "type": "line", "exhibit": "P-1", "account": "2032A", "line_id": "8046C20200" },
                  { "type": "line", "exhibit": "P-1", "account": "0300D", "line_id": "MD07" },
                  { "type": "line", "exhibit": "R-1", "account": "2040A", "line_id": "0605058A" },
                  { "type": "line", "exhibit": "R-1", "account": "0400D", "line_id": "<MDA THAAD PE: verify>" } ],
  "program_activity": null,               // for accounts that hold several programs (see SNAP, Head Start)
  "excludes": "Operation & support (in O&M, not separable by line); military personnel; MilCon",
  "measure_note": "Procurement and R&D only; one-time and multi-year funding",
  "sources": ["FY2027 P-1, R-1 (comptroller.war.gov)", "CRS R49023 (cross-check; https://www.everycrsreport.com/files/2026-09-03_R49023_c5b46e7b1fc53a3458223b3cb0e736973b0a9a95.pdf, a third-party mirror of the CRS report)"],
  "cross_check": { "FY2027_request_total_usd": 12489000000, "source": "CRS R49023: $10.53B mand + $1.96B disc" },
  "reviewed_for_budget_year": 2027 }
```

Initial registry (components to be confirmed against the edition's data at build; anything marked "verify"
must be resolved before the entry is published):

| program | components | caveat to display |
|---|---|---|
| THAAD | Army P-1 8046C20200 (FY2027 on), MDA P-1 MD07 (to FY2026), Army R-1 0605058A, MDA R-1 THAAD element (verify PE) | Moved from MDA to Army in FY2027; O&S not included |
| F-35 | P-1 ATA000, 0147, 0152, mods F03500/0592/0593; R-1 0604840F/N/M, 0207142F | Procurement + development only; sustainment (largest life-cycle cost) is in O&M and not line-visible |
| Columbia-class | P-1 BLI 1045 in 1611N and 1612N; R-1 Columbia PE (verify) | Full funding + advance procurement for several boats; not a per-boat cost |
| Sentinel ICBM | R-1 0605238F, 0603851F; P-1 MGBSD0; C-1 projects titled "Sentinel" | Army "Sentinel" radar (P-1 0125WK5057) excluded by design |
| Golden Dome | account 097-3007 (all its R-1 lines) + other lines titled "Golden Dome" | Mostly proposed mandatory in FY2027 |
| SNAP | account 012-3505; benefit-only via program activity (1.4) | Includes state admin matching, E&T unless benefit-only measure chosen |
| Medicaid | 075-0512 | Federal share only; excludes CHIP (075-0515) |
| Pell Grants | 091-0200, program activity "Pell Grants" (disc + mandatory add-on) | Account also holds other aid |
| Head Start | 075-1536, program activity "Head Start" | Account holds many ACF programs |
| WIC | 012-3510 | |
| NIH | bureau total, National Institutes of Health, **excluding** presentation account 075-9915 and the CURES transfer (075-0147) to avoid double counting | Program level differs from BA (PHS evaluation tap) |
| NASA | agency total (net) | |
| Social Security (OASDI) | 028-8006 + 028-8007 | Off-budget; benefits + admin |
| Medicare | function 570 (net) | Net of premiums and offsetting receipts |
| Interest on the debt | function 900 (net) | Gross interest (subfunction 901) shown as secondary |

Rules: a component may belong to only one program unless the entry says "shared" with a stated share (no
guessed shares; if a share is not published, the component is excluded and the caveat says so). A program's
amount for a year is the sum of its components that report that year, and the view lists which components
contributed.

### 1.4 Benefit-only and program-activity figures

Some programs are a part of an account. The program-activity amount comes from, in order:
1. **USAspending.gov program activity obligations** for the account (File B, `program_activity` by federal
   account, fiscal year), fetched at build time and cached in the index with fetch date. Measure: obligations
   (state this; obligations ≠ outlays).
2. **Agency program data** as cross-check, cited by URL (SNAP: USDA FNS "SNAP Data Tables", annual summary
   "Benefits" column, https://www.fns.usda.gov/pd/supplemental-nutrition-assistance-program-snap).
If (1) and (2) differ by more than 3%, show (1), cite (2), and add a warning. Never hand-type a benefit figure.

### 1.5 Multi-year, real dollars, shares, per person

- **Years.** Same-year view (default) and multi-year table/chart (accounts, agencies, functions: FY2000 to the
  last projection year; defense lines: 3 years only). Actual, estimate, request and projection years are
  styled differently, as now.
- **Real dollars.** Default **nominal**. Real option uses **OMB Historical Table 10.1, "Chained Price Index
  for GDP" (fiscal-year)**, rebased to the edition's request year, downloaded at build time from the same
  budget's Historical Tables (govinfo `BUDGET-<year>-TAB`, `hist10z1.xlsx`), cited with year. The composite
  outlay deflator (same table) is offered as an alternative, never the default. Years beyond the table use
  OMB's projected index from the same table; label them "projected deflator".
- **% of total outlays**: item / total outlays of the same year from the OMB database (official total).
- **% of GDP**: fiscal-year GDP from Historical Table 10.1 (same file).
- **Per capita**: U.S. Census Bureau resident population, July 1 national estimate (Population Estimates
  Program, latest vintage, via api.census.gov). Fiscal year N uses the July 1, N estimate (July 1 falls inside
  FY N). Request and out-years use Census national projections, labelled "projected population".
- **Per household**: Census CPS/ASEC Table HH-1 households for the same year. Show "per household" only for
  actual years.
- Every derived figure states its denominator source and vintage in a footnote.

### 1.6 Equivalence statements

Format, fixed templates only:
- "A = N.N × B" or "A = N.N% of B"
- "A ≈ N days of B" (N = A / (B / 365)), only when B is a recurring annual flow.

A statement is generated only if **all** hold:
1. same measure (both outlays, or both BA/TOA);
2. same fiscal year, or the years are printed in the sentence;
3. same status, or both statuses printed ("FY2027 request (proposed)" vs "FY2025 actual");
4. no overlap between the items (1.7);
5. both amounts positive.

Always-attached caveats (auto-selected):
- one item is procurement/R&D (one-time or multi-year funding) and the other a recurring benefit: "Procurement
  is funded up front for items delivered over several years; benefits are paid as they occur.";
- BA compared: "Budget authority is what may be spent; outlays are what was spent.";
- proposed amount involved: "Proposed in the President's budget; not enacted.";
- mandatory vs discretionary: "X is mandatory (set by law, not annual appropriations); Y is discretionary.";
- a program total vs a unit: never generate per-unit statements unless quantities are in the source and
  cover the same cost basis.

Wording rules: no adjectives or adverbs of size or value ("only", "just", "massive", "wasteful", "bloated",
"huge"); no verbs of judgment ("costs taxpayers", "squanders"); sentence always includes measure, year,
status and source short-name; rounding to 3 significant figures; units always "$". The sentence is
copyable with its citation line.

### 1.7 Refuse or warn

| condition | action |
|---|---|
| overlap: an item contains another (line in account, account in agency/function, program component in another item, intragovernmental payment + receiving fund e.g. 075-0580 + Medicare/HHS) | **refuse** the sum/equivalence; show both side by side with "overlapping: X is part of Y" |
| gross (account/line/program) vs net (agency/function) | warn; equivalence allowed only with the caveat "net of offsetting receipts" on the net side |
| proposed vs actual | allowed side by side; equivalence only with both statuses in the sentence |
| no common measure (1.2) | refuse equivalence; show each item in its own measure |
| item is a receipt, allowance, presentation (99xx) or proposed-with-no-history account | refuse as compare item (receipts may be shown as context only) |
| negative or zero amount | no ratio; show values |
| defense line split across budget activities or accounts | compare uses the grouped program total and lists parts |
| real dollars across editions with different deflator vintages | use one vintage (the current edition's) and say so |

### 1.8 Explanations

See Part 3 (glossary and "How to read a budget number"). Every compare number carries the "?" link of its
measure, and every equivalence statement links the glossary entries of the caveats it attaches.

---

## Part 2. Fiscal-year rollover (FY2028 budget, expected ~Feb 2027)

### 2.1 Editions

- Each budget year is an **edition**: `results/FY2027/`, `results/FY2028/` (index.json, CSVs, REPORT.md,
  programs.json snapshot, golden results). `results/editions.json` lists editions, their status
  (`current`, `archived`, `partial`) and source dates; `results/index.json` stays as a pointer/copy of the
  current edition for old links.
- A new edition never overwrites an older one. Archived editions are immutable (SHA256SUMS kept), and the site
  has an edition selector; deep links carry the edition.
- **Partial edition**: OMB database and DoD exhibits arrive weeks apart. The new edition is published when its
  OMB database passes; defense lines come from the previous edition, flagged "FY2027 exhibits (FY2028 not yet
  released)" until the new exhibits pass. Never mix years in one compare without labels.

### 2.2 What changes and how it is handled

| item | at rollover | mechanism |
|---|---|---|
| column labels, year ranges, actual/estimate/request | derived from the edition's budget year | already code-derived; test asserts no hard-coded years in UI/README templates |
| README and About figures (totals, $144.6B spend plan, $5.76B placement, C-1 split …) | regenerated | README year-specific numbers move to a generated section filled from stats.json; prose that only applies to one edition lives in that edition's notes file |
| crosswalk DoD account → Treasury | new/renamed accounts | unmapped account → line published with `linkable=false` + warning; review item opened |
| account moves (e.g. THAAD MDA→Army), renamed lines, new PEs/BLIs | detected | "moves" report: line IDs that vanish, IDs that appear, same/similar titles across accounts, and OMB↔DoD account differences > 2% |
| program registry | components may vanish or move | per component: found / zero / missing; per program: total vs previous edition and vs cross-check; anything missing or a >50% swing opens a review item; entry published with a "not reviewed for FY2028" badge until `reviewed_for_budget_year` is updated |
| intragovernmental tags | new payment accounts | title-pattern scan ("Payment(s) to", "Contribution", "Interest paid to", "Retiree Health Fund Contribution") lists untagged candidates → review item |
| synonyms / aliases | targets may disappear | each alias phrase must still match ≥1 item; dead aliases → warning |
| golden queries | content goes stale | split in two tiers: **structural** (code search, normalisation, alias mechanics, exact-name ranking) = blocking; **content** (named programs expected at top) = per-edition file, failures warn |
| memo-line rules (R-1 copies of O-1/P-1 lines) | may change | detected by identical amounts in two exhibits under one account; new candidates warn |
| bureau merges | new reorganisations | merge only when Treasury codes match or one is blank; cross-code successors only via allowlist; new candidates warn |
| glossary examples and worked example | references may move | regenerated from tokens; unresolved tokens → entry without example + warning (Part 3.3) |
| deflator, GDP, population | new vintages | downloaded from the new budget's Historical Tables and Census; vintage recorded |

### 2.3 Block vs warn

**Block publishing (data integrity; the edition is not published, the previous stays live):**
- source files missing, unreadable, or failing the SHA-256 anchor rules (unless the owner's acceptance file
  covers the new hash);
- index totals ≠ source totals (BA and outlays, every year) beyond rounding;
- actual-year total outlays differ from the Treasury MTS by > 1% (when reachable);
- any DoD line where discretionary + mandatory + spend plan ≠ total; any exhibit's "Total of Displayed Rows"
  mismatch; any exhibit request total > 1% from OMB BA for its accounts;
- duplicated source rows; schema violation; index > 8 MB; structural golden tests failing;
- a row count drop > 10% versus the previous edition of the same budget year (not across years).

**Warn and open one review issue for the owner (publishing continues):**
- unmapped DoD accounts, line moves, OMB↔DoD account differences > 2%;
- program registry components missing/zero, cross-check differences > 3%, entries not reviewed for the edition;
- intragovernmental, merge and memo candidates; dead aliases; content golden failures;
- seed/archive/cache channel used; inferred Treasury codes.

The review issue is generated by CI (one GitHub issue per edition, a checklist with links to the evidence in
REPORT.md), so the owner reviews once instead of fixing a broken build. Nothing on that list may silently
change published numbers: curated items that are not reviewed carry a visible badge.

### 2.4 Acceptance for an edition

An edition is marked `current` when: all blocking checks pass; the review issue exists; the README generated
section is rebuilt; the previous edition is archived and still loads. The owner closes the review issue when
curated items are updated (registry `reviewed_for_budget_year`, tags, aliases, content golden queries).

---

## Part 3. Glossary and "How to read a budget number"

### 3.1 Audience and wording

Written for a smart non-specialist (journalist, student, citizen). Rules:
- No jargon inside a definition. If another term is unavoidable, it is a link to its own entry.
- Neutral wording only: no adjectives of size or value, no judgment, no party or policy framing.
- Short sentences; each entry fits on a phone screen.

### 3.2 Where it ships

- **Site:** a Glossary panel (its own deep-linkable view, `#glossary/<term-id>`). Every labelled number on the
  site (search rows, detail views, compare, About, Treasury headline) has a small "?" next to its label that
  opens the entry for that measure or status (e.g. "FY2027 request, budget authority ?" opens *budget
  authority*; the "not enacted" pill opens *request vs enacted vs actual vs estimate*).
- **Repo:** `GLOSSARY.md`, generated by the build from the same source.
- **Single source:** `glossary.json` (hand-written text) + example **templates** whose numbers are filled from
  the edition's data at build time. No example number is typed by hand.

### 3.3 Entry format (`glossary.json`)

```
{ "id": "budget-authority",
  "term": "Budget authority (BA)",
  "definition": "The legal permission Congress gives an agency to commit money, which it can then spend over one or more years.",
  "why": "It shows what lawmakers made available, not what was spent in the year; spending can lag by years.",
  "example": "In FY{{y.actual}}, the {{acct:070-0702.name}} ({{acct:070-0702.fa}}) received {{acct:070-0702.ba[y.actual]}} of budget authority and spent {{acct:070-0702.outlays[y.actual]}} in outlays.",
  "mistake": "Comparing one item's budget authority with another item's outlays.",
  "see_also": ["outlays", "obligations", "total-obligation-authority"],
  "requires": ["acct:070-0702"] }
```

Template tokens resolve against the edition's index (accounts by federal account, defense lines by
exhibit/account/line ID, functions, agencies, stats, reconciliation block, edition years `y.actual`,
`y.estimate`, `y.enacted`, `y.request`). Live tokens (`live:mts.*`, `live:debt.*`, `live:usaspending.*`) are
filled in the browser and show "loading / unavailable" text, never a stale number. Money is formatted by the
site's money formatter with measure, year and status in the sentence.

**Build rules.**
- A token that does not resolve (account renamed, line moved) → that entry is published **without its
  example** plus a WARN item in the edition's review issue naming the entry and the missing reference. Never
  blocks publishing.
- Lint (blocking, it is cheap and mechanical): `definition`, `why` and `mistake` contain no digits except
  fiscal-year labels and codes; `example` contains no literal dollar amounts (all from tokens); every
  `see_also` id exists; every term in 3.4 is present.

### 3.4 Required entries, with the example each must generate

Figures below are what the FY2027 edition's data produces today (to check the templates against); the
shipped text uses tokens.

| id | term | example (data reference → FY2027-edition value) | common mistake |
|---|---|---|---|
| budget-authority | Budget authority | FEMA Disaster Relief Fund 070-0702, FY2025: BA $51.7B, outlays $48.2B | comparing BA with outlays |
| outlays | Outlays | same account; plus total outlays FY2025 $7.011T (reconciliation block) | treating outlays of a multi-year purchase as its cost |
| obligations | Obligations | live USAspending obligations for 070-0702 in the latest closed year | adding obligations to outlays |
| toa | Total obligation authority (TOA) | Shipbuilding and Conversion, Navy: DoD lines FY2027 $65.83B vs OMB BA $65.82B | treating TOA as cash spent |
| appropriation | Appropriation | DoD FY2026 discretionary enacted (non-memo lines) $843.7B | — |
| authorization-vs-appropriation | Authorization vs appropriation | C-1 FY2027: authorization $38.2B vs appropriation request $31.25B | quoting an authorization as money provided |
| discretionary | Discretionary | Subfunction 051, FY2027 request: discretionary BA $1,100.0B | — |
| mandatory | Mandatory | SNAP 012-3505, FY2027: mandatory BA of total BA (both from `ba_mandatory`) | assuming mandatory means "cannot change" |
| reconciliation | Reconciliation (P.L. 119-21) | DoD "FY2026 enacted" includes the $144.6B spend plan; OMB records it as FY2025 budget authority | double counting it in two years |
| continuing-resolution | Continuing resolution (CR) | no number in the data: entry states that CRs are in neither source and that request figures are not enacted | treating a request as current funding under a CR |
| supplemental | Supplemental appropriation | no number in the data: entry states supplementals after the budget was printed are not included | — |
| status | Request vs enacted vs actual vs estimate | Shipbuilding: FY2025 actual $29.44B, FY2026 enacted $45.08B, FY2027 request $65.83B; OMB total outlays FY2026 estimate $7.540T vs live Treasury actual | comparing a request to an actual |
| fiscal-year | Fiscal year | FY{{y.estimate}} ran 1 October {{y.estimate−1}} to 30 September {{y.estimate}} | using calendar years |
| offsetting-receipts | Offsetting receipts | Medicare premiums (075-800450), FY2025: −$133.0B | leaving them out of a total |
| gross-vs-net | Gross vs net | spending accounts alone $8.826T vs official total $7.011T (FY2025); Education gross $187.7B vs net $34.7B | adding search results |
| intragovernmental | Intragovernmental transfers | 075-0580 Payments to Health Care Trust Funds $592.0B (FY2025) → paid on by 075-8004/075-8005 | counting both payer and recipient |
| trust-fund | Trust fund | Old-Age and Survivors Insurance Trust Fund 028-8006, FY2025 outlays $1,421.6B | reading a trust-fund balance as spending |
| on-off-budget | On-budget / off-budget | FY2025 outlays: on-budget $5,579.5B, off-budget $1,431.6B | quoting on-budget totals as total spending |
| federal-account | Federal account / Treasury account symbol | 057-3010 = agency 057 (Air Force) + main account 3010 (Aircraft Procurement, Air Force) | confusing it with an OMB account code |
| budget-function | Budget function / subfunction | Function 050 FY2025 outlays $916.1B = 051 + 053 + 054 (each from data) | equating 050 with DoD |
| bea-category | BEA category | FY2025 BA: discretionary $1,854.5B, mandatory $4,776.6B, net interest $970.7B | — |
| pe-bli | Program element / budget line item | R-1 PE 0605238F (Sentinel EMD) FY2027 $4.52B; P-1 BLI ATA000 (F-35, Air Force) $5.47B | taking one line for the whole program |
| exhibits | P-1, R-1, O-1, M-1, C-1, RF-1 | each exhibit's FY2027 request total (stats: $413.1B, $343.7B, $430.8B, $205.1B, $31.25B, $26.3B) | adding exhibits without removing memo lines |
| advance-procurement | Advance procurement | generated only when the edition has cost types (`has_cost_types`); otherwise text-only with "not available in this edition" | reading a line total as one year's purchase |
| working-capital-fund | Working capital fund | RF-1 Working Capital Fund, Air Force, FY2027 request $4.44B (account 097-4930) | adding fund purchases to the appropriations that pay for them |
| nominal-vs-real | Nominal vs real | an account's FY2000 and FY{{y.actual}} outlays in nominal and real {{y.request}} dollars (deflator from Historical Table 10.1) | comparing decades in nominal dollars |
| percent-gdp | Percent of GDP | function 050 outlays FY{{y.actual}} as % of GDP (Table 10.1) | mixing calendar-year and fiscal-year GDP |
| deficit-vs-debt | Deficit vs debt | live Treasury: last full-year deficit and debt outstanding | using the two terms interchangeably |
| net-interest | Net interest | function 900 FY2025 $970.1B vs gross interest (subfunction 901) $1,215.6B vs 020-0550 $983.3B | quoting gross interest as the cost of the debt |

Additional entries allowed (advance appropriation, memo line, spend plan, presentation account, receipt
account); each follows the same format.

### 3.5 "How to read a budget number" (checklist panel + section of GLOSSARY.md)

Run on any figure before quoting it:
1. **Which measure?** Budget authority, outlays, obligations or TOA.
2. **Which year and status?** Fiscal year; request, enacted, actual, estimate or projection.
3. **Gross or net?** Is it an account or line (gross), or an agency or function total (net)?
4. **Discretionary or mandatory?** And for a request: is any part proposed mandatory that needs a new law?
5. **Nominal or real?** If real, which deflator and base year.
6. **Whose classification?** OMB's database or the Pentagon's exhibits (they can place the same money in
   different accounts or years).
7. **Does it overlap with something else I am adding?** Line inside account, account inside agency or
   function, payment to a trust fund plus the trust fund's spending.
8. **One year or multi-year money?** Procurement and construction are funded up front for work spread over
   years.

**Worked example (generated from data; FY2027 edition values shown):** the THAAD line, $11.44B.
1. Measure: TOA in the P-1 (Army, Missile Procurement, line 8046C20200), close to budget authority; not outlays.
2. Year and status: FY2027 **request**, not enacted.
3. Gross: one line, no offsetting receipts involved.
4. Split: $0.91B discretionary + $10.53B **proposed mandatory** that requires a reconciliation law.
5. Nominal dollars.
6. Classification: the Pentagon's P-1 places it in Army missile procurement (021-2032); OMB's database keeps
   about $5.76B of missile-defense money in Procurement, Defense-wide (097-0300) instead.
7. Overlap: the line is part of account 021-2032 ($36.61B FY2027 request); do not add both. THAAD also has an
   R-1 development line ($1.05B) and, before FY2027, an MDA procurement line (MD07); the registry total for
   FY2027 is $12.49B.
8. Multi-year: procurement funding for interceptors delivered over several years.
Resulting neutral sentence: "THAAD, FY2027 request (proposed; $10.53B of it mandatory, requiring new law):
$11.44B in Army procurement TOA plus $1.05B in development, $12.49B total. Source: DoD FY2027 P-1, R-1."

Every number in the worked example comes from tokens (registry `thaad`, its components, and the
`dod_vs_omb` reconciliation row); if any component is missing in a new edition, the example is regenerated
for the program registry's designated example program for that edition (`programs.json: glossary_example`)
or, failing that, published without numbers and flagged in the review issue.
