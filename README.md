# Federal Budget Explorer

**Search it:** https://yobiebenjamin.github.io/federal-budget-explorer/

Yobie Benjamin | yobie AT ieee DOT org | [linkedin.com/in/yobie](https://www.linkedin.com/in/yobie)

One search box for the U.S. federal budget. Type a program, agency, account or contractor (“F-35”,
“hypersonic”, “Medicaid”, “wildfire”) and see, side by side:

- **In the budget** — every federal budget account (budget authority and outlays from 2000 through the
  latest request and projections) and every Pentagon program line (R-1 research, P-1 procurement,
  O-1 operations, M-1 personnel, C-1 construction, RF-1 revolving funds) with actuals, enacted and requested amounts.
- **Contracts and grants** — the largest matching awards for any fiscal year, live from USAspending.gov.
- **Government totals** — receipts, outlays, deficit and debt, live from the Treasury.
- **Agencies** — every agency's budget, and for each one its budget functions and largest accounts, live from USAspending.gov.

Every row links to its official record. Nothing is hosted except a small search index (about 2 MB).

## How it works

The page runs entirely in the visitor's browser. Contracts, grants, agency budgets and Treasury figures are
fetched live from the official APIs (both allow requests from other sites). Two sources have no search
API — OMB's Public Budget Database and the Pentagon's budget exhibits are spreadsheets — so a GitHub
Actions job downloads them every Monday, builds `results/index.json`, checks it, and publishes it.

```bash
./run.sh              # download sources, build the index into output/, validate (exit 1 if it fails)
./run.sh --selftest   # offline test on synthetic files with the real column layouts
./run.sh --publish    # build, then copy the index into results/ and push
```

Validation checks that thousands of accounts and program lines were read, that total federal outlays come to
$3–15 trillion and the defense request to $0.3–2 trillion, and that the index stays small enough for phones.

If the Pentagon's site refuses the automated download, the build falls back to the copies in `seed/`
(saved by `setup_on_mac.sh` from a normal connection).

## Reading the numbers

- OMB figures are budget authority and outlays by account, in nominal dollars; the years after the latest
  actual year are estimates, the President's request, and projections.
- Defense program lines show the exhibit's totals: base plus reconciliation (PL 119-21) funding, and for
  procurement the sum of cost types (weapon system cost, advance procurement, prior-year adjustments);
  “memo, non-add” rows are excluded, as in the official totals.
- The search index holds **expenditure accounts** (4-digit codes such as `057-3010`). OMB's receipt and transfer
  accounts (6-digit codes such as `075-800410`: trust-fund interest, premiums, negative subsidies) are not spending
  programs and have no USAspending page; they stay in `budget_accounts.csv.gz` (`account_type` column) but not in search.
- Many accounts have negative years (offsetting collections, credit reestimates); charts and tables show them as negative.
- **OMB and the Pentagon do not always agree.** Summing the Pentagon's program lines by account matches OMB's budget
  authority within 2% for most accounts, but not all: in the FY2027 releases about $5.8B (THAAD and other missile
  defense) sits in Army missile procurement (021-2032) in the Pentagon's P-1 but in Procurement, Defense-Wide
  (097-0300) in OMB's database. Both figures are shown as published; neither is adjusted.
- Classified programs appear only as top-line totals or not at all, as in the official sources.
- Budget authority by agency includes trust funds and offsetting collections, so agencies sum to more than total outlays.

## Sources

| source | what |
|---|---|
| [OMB Public Budget Database](https://www.govinfo.gov/app/collection/budget) (govinfo.gov) | every account, BA and outlays by year |
| [Under Secretary of Defense (Comptroller) budget materials](https://comptroller.war.gov/Budget-Materials/) | R-1, P-1, O-1, M-1, C-1, RF-1 exhibits |
| [USAspending.gov API](https://api.usaspending.gov/) | contracts, grants, agency budgets, account spending (live) |
| [Treasury Fiscal Data API](https://fiscaldata.treasury.gov/api-documentation/) | Monthly Treasury Statement, Debt to the Penny (live) |

Code: MIT. Data: U.S. Government works (public domain).
