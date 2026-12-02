#!/usr/bin/env python3
"""Derived sources (derived.py) on recorded fixtures: parsers, the stale fallback, and the publish guard.

The fixtures are synthetic values in the real layouts (tests/fixtures/derived/); the two spreadsheets are
written here in the layouts of OMB Historical Table 10.1 and Census Table HH-1. Run: python3 tests/derived_test.py"""
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import openpyxl  # noqa: E402

fails = 0


def ok(name, cond, extra=""):
    global fails
    fails += 0 if cond else 1
    print(f"  [{'ok' if cond else 'FAIL'}] {name}{'' if cond or not extra else ' — ' + str(extra)}")


tmp = Path(tempfile.mkdtemp(prefix="derived_test_"))
fx = tmp / "fixtures"
shutil.copytree(ROOT / "tests" / "fixtures" / "derived", fx)

# Table 10.1: title rows, a header spread over three rows, then fiscal years (estimates marked)
wb = openpyxl.Workbook()
ws = wb.active
ws.append(["Table 10.1—GROSS DOMESTIC PRODUCT AND DEFLATORS USED IN THE HISTORICAL TABLES: 1940–2031"])
ws.append([None])
ws.append(["Fiscal Year", "Gross Domestic", "GDP (Chained)", "Composite", None])
ws.append([None, "Product (GDP)", "Price Index", "Outlay Deflator", None])
ws.append([None, "(in billions of dollars)", "(FY 2017 = 1.000)", "(FY 2017 = 1.000)", None])
for y in range(2000, 2032):
    label = f"{y} estimate" if y >= 2026 else str(y)
    ws.append([label, 10000 + (y - 2000) * 700, round(0.75 + (y - 2000) * 0.02, 3), round(0.74 + (y - 2000) * 0.021, 3), None])
wb.save(fx / "hist10z1.xlsx")
# HH-1: households in thousands, most recent year first, a footnoted year
wb = openpyxl.Workbook()
ws = wb.active
ws.append(["Table HH-1. Households by Type: 1940 to Present"])
ws.append(["(Numbers in thousands)"])
ws.append(["Year", "Total households", "Family households", "Nonfamily"])
for y in range(2025, 2009, -1):
    ws.append([f"{y} (38)" if y == 2014 else str(y), 120000 + (y - 2010) * 900, 80000, 40000])
wb.save(fx / "hh1.xlsx")

import derived  # noqa: E402

print("DERIVED SOURCES (fixtures)")
os.environ["BUDGET_DERIVED_FIXTURES"] = str(fx)
out, warns = derived.fetch(2027, prev={}, offline=True, program_accounts=["012-3505", "091-0200", "075-1536"], tmp=tmp)
h = out["hist10_1"]
ok("Table 10.1 parsed: GDP, chained price index, composite deflator", h["status"] == "ok" and h["values"]["gdp_billions"]["2025"] == 27500
   and h["values"]["chained_price_index"]["2027"] == 1.29 and h["values"]["composite_outlay_deflator"]["2000"] == 0.74, h.get("values", {}).get("gdp_billions", {}).get("2025"))
ok("Table 10.1: first estimate year recorded", h["values"]["projected_from"] == 2026)
ok("fixture values are labelled as fixtures", h.get("fixture") is True and "TEST FIXTURE" in h["source"])
p = out["population"]
ok("population: estimates 2010-2024 from both files, projections after", p["status"] == "ok" and p["values"]["2015"] == 330000000
   and p["values"]["2024"] == 348000000 and p["values"]["2030"] == 360001234 and "2030" in p["projected_years"] and "2024" not in p["projected_years"])
hh = out["households"]
ok("households: thousands converted to households, footnoted year read", hh["status"] == "ok" and hh["values"]["2025"] == 133500000 and hh["values"]["2014"] == 123600000)
pa = out["program_activity"]
ok("program activities parsed (thousands of dollars)", pa["012-3505"]["activities"][0] == {"name": "Benefits", "obligations": 99000000.0} and pa["012-3505"]["fiscal_year"] == 2025)
ok("no warnings when every fixture is present", not warns, warns)

# a source that cannot be read keeps the previous values, marked stale (warning, not a block)
(fx / "hh1.xlsx").unlink()
prev = {"households": {"status": "ok", "values": {"2024": 1.0}, "vintage": "hh1.xls", "fetched": "2026-01-05"}}
out2, warns2 = derived.fetch(2027, prev=prev, offline=True, program_accounts=[], tmp=tmp)
ok("unreadable source: previous values kept and marked stale", out2["households"]["status"] == "stale" and out2["households"]["values"] == {"2024": 1.0} and out2["households"]["stale"])
ok("unreadable source: a warning names it", any("households" in w and "stale" in w for w in warns2), warns2)
out3, _ = derived.fetch(2027, prev={}, offline=True, program_accounts=[], tmp=tmp)
ok("unreadable source with nothing published before: unavailable", out3["households"]["status"] == "unavailable")
del os.environ["BUDGET_DERIVED_FIXTURES"]
out4, warns4 = derived.fetch(2027, prev={"hist10_1": h}, offline=True, program_accounts=["012-3505"], tmp=tmp)
ok("offline build: previous values kept (stale), never fetched", out4["hist10_1"]["status"] == "stale" and out4["population"]["status"] == "unavailable" and len(warns4) == 4, warns4)

# fixture values are never published
import editions  # noqa: E402
o = tmp / "out"
o.mkdir()
(o / "REPORT.md").write_text("PASSED\n")
(o / "stats.json").write_text("{}")
(o / "index.json").write_text(json.dumps({"schema": 2, "omb": {"budget": 2027}, "derived": {"hist10_1": h}}))
try:
    editions.publish(o, tmp / "results")
    ok("an index with fixture values is refused at publish", False)
except SystemExit as e:
    ok("an index with fixture values is refused at publish", "fixture" in str(e).lower(), e)

shutil.rmtree(tmp)
print(f"\nDERIVED TESTS {'FAILED (' + str(fails) + ')' if fails else 'PASSED'}")
sys.exit(1 if fails else 0)
