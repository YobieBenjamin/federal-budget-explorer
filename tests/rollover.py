#!/usr/bin/env python3
"""Fiscal-year rollover simulation (docs/COMPARE_METHOD.md, Part 2).

From the current edition's sources, make a fake NEXT-year OMB database: every year column shifted by one, one
account renamed, one new account added. The Pentagon's exhibits stay at the current year, so the new edition
is partial. Then, in a scratch copy of results/:
  1. the build must PASS (warnings, not blocks) and list the partial edition and the rename in REVIEW.md;
  2. publishing must create results/FY<next>/, make it current, mark the current edition archived, and leave
     every file of the current edition byte-identical;
  3. a build that compares against the now-older edition must FAIL (never backwards), and publishing the
     older edition again must be refused.

  python3 tests/rollover.py --data <dir with raw/omb/BUDGET-<y>-DB-{1,2}.xlsx and raw/dod/FY<y>_*.xlsx> [--results results]
Exit 1 when any step fails. Takes a few minutes (two full builds)."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import openpyxl  # noqa: E402

import editions  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--data", required=True)
ap.add_argument("--results", default=str(ROOT / "results"))
ap.add_argument("--keep", action="store_true")
a = ap.parse_args()
fails = 0


def ok(name, cond, extra=""):
    global fails
    fails += 0 if cond else 1
    print(f"  [{'ok' if cond else 'FAIL'}] {name}{'' if cond or not extra else ' — ' + str(extra)[:300]}")


src = Path(a.data) / "raw"
omb = sorted((src / "omb").glob("BUDGET-*-DB-1.xlsx"))
if not omb:
    sys.exit(f"no OMB database under {src / 'omb'}")
Y = int(omb[-1].name.split("-")[1])
N = Y + 1
tmp = Path(tempfile.mkdtemp(prefix="rollover_"))
res = tmp / "results"
shutil.copytree(a.results, res)
led = editions.ledger(res)
if not (res / f"FY{Y}" / "index.json").exists():
    sys.exit(f"{a.results} has no published FY{Y} edition to roll over from")
print(f"ROLLOVER SIMULATION: FY{Y} edition -> fake FY{N} OMB database with FY{Y} Pentagon exhibits (scratch: {tmp})")
before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (res / f"FY{Y}").iterdir()}

# fake next-year OMB database
data = tmp / "data"
(data / "raw" / "omb").mkdir(parents=True)
shutil.copytree(src / "dod", data / "raw" / "dod")
RENAME_FROM, RENAMED, NEW = None, None, "Rollover Test New Account"
for g in (1, 2):
    wb = openpyxl.load_workbook(src / "omb" / f"BUDGET-{Y}-DB-{g}.xlsx")
    ws = wb.worksheets[0]
    hdr = [c.value for c in ws[1]]
    for c in ws[1]:
        if isinstance(c.value, str) and c.value.isdigit():
            c.value = str(int(c.value) + 1)
    col = {str(h): i for i, h in enumerate(hdr)}
    rows = list(ws.iter_rows(min_row=2))
    if RENAME_FROM is None:          # the first Department of Energy spending account with a Treasury code
        r = next(r for r in rows if r[col["Agency Name"]].value == "Department of Energy" and r[col["Treasury Agency Code"]].value
                 and len(str(r[col["Account Code"]].value or "")) == 4 and not str(r[col["Account Name"]].value).startswith("Receipts"))
        RENAME_FROM = (r[col["Account Code"]].value, r[col["Account Name"]].value)
        RENAMED = RENAME_FROM[1] + " and Modernization"
    for r in rows:
        if (r[col["Account Code"]].value, r[col["Account Name"]].value) == RENAME_FROM:
            r[col["Account Name"]].value = RENAMED
    proto = next(r for r in rows if (r[col["Account Code"]].value, r[col["Account Name"]].value) == (RENAME_FROM[0], RENAMED))
    new = [c.value for c in proto]
    new[col["Account Code"]], new[col["Account Name"]] = "9998", NEW
    for h, i in col.items():
        if h.isdigit() or h == "TQ":
            new[i] = 0
    yrs = sorted(int(h) for h in col if h.isdigit())
    for y in yrs[-6:]:               # money from the (shifted) estimate year on
        new[col[str(y)]] = 1000
    ws.append(new)
    wb.save(data / "raw" / "omb" / f"BUDGET-{N}-DB-{g}.xlsx")
print(f"  fake FY{N} database: years shifted +1; renamed {RENAME_FROM[1]!r} -> {RENAMED!r}; added {NEW!r}")

env = {**os.environ, "BUDGET_DATA_DIR": str(data), "BUDGET_OUTPUT_DIR": str(tmp / "out"), "BUDGET_RESULTS_DIR": str(res)}
for k in ("BUDGET_PREVIOUS_INDEX", "BUDGET_FIRST_BUILD", "BUDGET_DERIVED_FIXTURES"):
    env.pop(k, None)
py = sys.executable
b = subprocess.run([py, str(ROOT / "budget_pipeline.py"), "--offline"], env=env, capture_output=True, text=True)
report = (tmp / "out" / "REPORT.md").read_text() if (tmp / "out" / "REPORT.md").exists() else ""
review = (tmp / "out" / "REVIEW.md").read_text() if (tmp / "out" / "REVIEW.md").exists() else ""
ok(f"FY{N} build passes (exit {b.returncode})", b.returncode == 0 and "\nPASSED" in report, (b.stdout + b.stderr)[-1500:])
ok("REVIEW.md lists the partial edition", "partial" in review.lower(), review[:400])
ok("REVIEW.md lists the renamed account for curation", RENAMED in review and "renamed since the previous publish" in review, review[:600])
ok("REVIEW.md lists the new account", NEW in review)
n_review = sum(1 for line in review.splitlines() if line.startswith("- "))
print(f"  FY{N} build: {n_review} review items (warnings)")

# publish into the scratch results/
try:
    year, _ = editions.publish(tmp / "out", res)
    led2 = editions.ledger(res)
    eds = {e["year"]: e for e in led2["editions"]}
    ok(f"published FY{year}: current, partial, FY{Y} archived",
       year == N and led2["current"] == N and eds[N]["partial"] and eds[N]["dod_budget"] == Y and eds[Y]["status"] == "archived", json.dumps(led2)[:400])
    after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (res / f"FY{Y}").iterdir()}
    ok(f"FY{Y} edition untouched ({len(before)} files byte-identical)", before == after, set(before.items()) ^ set(after.items()))
    top = json.loads((res / "index.json").read_text())
    ok("top-level results/index.json is the new edition", top["omb"]["budget"] == N)
except SystemExit as e:
    ok("publish", False, e)

# never backwards
env2 = {**env, "BUDGET_OUTPUT_DIR": str(tmp / "out2"), "BUDGET_PREVIOUS_INDEX": str(res / f"FY{Y}" / "index.json")}
b2 = subprocess.run([py, str(ROOT / "budget_pipeline.py"), "--offline"], env=env2, capture_output=True, text=True)
rep2 = (tmp / "out2" / "REPORT.md").read_text() if (tmp / "out2" / "REPORT.md").exists() else ""
ok(f"a build compared against the older FY{Y} edition fails", b2.returncode != 0 and "highest budget year" in rep2, rep2[:300])
old = tmp / "old"
shutil.copytree(res / f"FY{Y}", old)
(old / "REPORT.md").write_text("PASSED\n" + (old / "REPORT.md").read_text())
try:
    editions.publish(old, res)
    ok(f"publishing FY{Y} again after FY{N} is refused", False)
except SystemExit as e:
    ok(f"publishing FY{Y} again after FY{N} is refused", "Refusing" in str(e), e)

if not a.keep:
    shutil.rmtree(tmp)
print(f"\nROLLOVER SIMULATION {'FAILED (' + str(fails) + ')' if fails else 'PASSED'}")
sys.exit(1 if fails else 0)
