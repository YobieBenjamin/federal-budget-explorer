# FY2027 edition: notes

Edition-specific explanations for the FY2027 edition (OMB's FY2027 Public Budget Database and the
Pentagon's FY2027 exhibits). Figures are as published in this edition; the generated table in the
[README](../../README.md#figures-for-the-current-edition) has the current edition's headline figures.

## Search example

Lines whose request moved to another account carry a note. THAAD: MDA's line MD07 in Procurement, Defense-Wide
has $0 requested for FY2027 after $955M and $823M; the request is in Missile Procurement, Army, line
8046C20200, $11.44B.

## Gross vs net

- Gross vs net: spending accounts alone add to about **$8.83T** of FY2025 outlays against the official
  **$7.01T**; the difference is offsetting receipts (recorded as negative spending, hidden by default) and
  intragovernmental payments.

Military Retirement Fund payments, 097-0041: $22.59B in FY2025, $31.55B requested for FY2027.

## OMB and the Pentagon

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

## Interest

- Interest: gross interest on Treasury debt securities (subfunction 901) was **$1,215.6B** in FY2025 =
  020-0550 Interest on Treasury Debt Securities (gross) **$983.3B** + 020-0555 **$187.4B** + 020-0556 **$22.1B**
  + 020-0557 **$22.8B**. The three 055x accounts credit interest to government accounts (trust funds and
  others), which comes back to them as receipts; net interest (function 900) was **$970.1B** and is the figure
  to quote. The “interest on the debt” search returns 020-0550 first.

## Data in this edition

- The index published on 2026-12-01 was rebuilt from an earlier defense-lines CSV without P-1 quantities and
  cost types; they are populated from the real P-1 by the weekly build.
- On the FY2027 data every exhibit is within 0.06% of OMB's budget authority for the accounts it covers.
- 92 accounts have no Treasury agency code in OMB's file (inferred, shown with ≈).

## THAAD in the program registry

The registry total for THAAD adds MDA's development and test program elements 0603881C and 0604876C ("BMD
Terminal Defense Segment", $287M and $25M in FY2025, $465M and $38M in FY2026, $0 in FY2027) to MDA's
procurement line MD07 and the Army's lines 8046C20200 and 0605058A, which take over in FY2027. Totals: FY2025
$1.27B, FY2026 $1.33B, FY2027 $12.5B (CRS R49023: $12.49B). The two MDA elements are to be confirmed against
MDA's budget justification on the run with the real exhibits (listed in REVIEW.md).
