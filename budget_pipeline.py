#!/usr/bin/env python3
"""
Federal Budget Explorer — weekly program index.

The explorer queries USAspending.gov and the Treasury live from the browser. What those APIs
cannot answer is "where is <program> in the budget?", because budget accounts have formal names
and the Pentagon's program lines live in spreadsheets. This pipeline builds a small index that
answers it, and links every row back to its official source:

  omb   OMB Public Budget Database (govinfo.gov BUDGET-<year>-DB): every federal account, budget
        authority and outlays for every year since 1976 (outlays since 1962) through the
        projection years, in thousands of dollars
  dod   Department of Defense budget line items for the latest request (comptroller): R-1 research,
        P-1 procurement, O-1 operation & maintenance, M-1 military personnel, C-1 construction,
        RF-1 revolving funds; prior-year, current-year and requested amounts per program line,
        split into discretionary, mandatory/reconciliation and P.L. 119-21 spend-plan money

One command:  ./run.sh             (venv + deps + download + build + validate)
Offline:      ./run.sh --offline   (rebuild from the files already in data/raw)
Self-test:    ./run.sh --selftest  (offline, synthetic data with the real layouts)
Output:       output/index.json (what the site loads), budget_accounts.csv.gz, defense_lines.csv.gz,
              REPORT.md, stats.json
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import io
import json
import os
import re
import shutil
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("BUDGET_DATA_DIR") or (ROOT / "data"))
RAW = DATA / "raw"
OUT = Path(os.environ.get("BUDGET_OUTPUT_DIR") or (ROOT / "output"))
# the index currently published (used to keep the defense block if a run cannot fetch it, and to
# refuse a build whose row counts collapse)
PREVIOUS = Path(os.environ.get("BUDGET_PREVIOUS_INDEX") or (ROOT / "results" / "index.json"))
SCHEMA = 2
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0 Safari/537.36 federal-budget-explorer (+https://github.com/YobieBenjamin/federal-budget-explorer)")

OMB_XLSX = "https://www.govinfo.gov/content/pkg/BUDGET-{y}-DB/xls/BUDGET-{y}-DB-{g}.xlsx"   # g: 1 BA, 2 outlays
OMB_PAGE = "https://www.govinfo.gov/app/details/BUDGET-{y}-DB"
DOD_HOSTS = ["https://comptroller.war.gov", "https://comptroller.defense.gov"]
DOD_XLSX = "/Portals/45/Documents/defbudget/FY{y}/{e}_display.xlsx"
DOD_PAGE = "{h}/Budget-Materials/Budget{y}/"
EXHIBITS = {"r1": "R-1 Research, development, test & evaluation", "p1": "P-1 Procurement",
            "o1": "O-1 Operation & maintenance", "m1": "M-1 Military personnel",
            "c1": "C-1 Military construction & family housing", "rf1": "RF-1 Revolving & management funds"}
FIRST_YEAR = 2000      # history kept in the index (the CSV keeps every year)
MAX_ROW_DROP = 0.10    # a build may not lose more than 10% of the published rows

# DoD account suffix -> Treasury agency code (for USAspending federal-account links)
DOD_ORG = {"A": "021", "N": "017", "M": "017", "F": "057", "S": "057", "D": "097"}
# accounts the services execute but Treasury (and OMB) hold under one defense-wide account
DOD_CROSSWALK = {
    "4930": ("097", "Defense Working Capital Funds are one Treasury account, 097-4930"),
    "0516": ("097", "Base Realignment and Closure is one defense-wide Treasury account, 097-0516"),
    "0810": ("097", "Environmental Restoration (Army, Navy, Air Force) is one Treasury account, 097-0810"),
}
# DoD accounts known not to exist in OMB's database, with the reason (the build fails on any other)
DOD_FA_EXCEPTIONS: dict[str, str] = {}

# accounts whose outlays are payments to other federal accounts: their money is counted again
# when the receiving fund spends it, so adding them to the receiving account double counts
INTRAGOV = {
    "075-0580": "Payments to the Medicare trust funds; also counted when the Hospital Insurance (075-8005) "
                "and Supplementary Medical Insurance (075-8004) trust funds pay benefits",
    "097-0040": "Payment to the Military Retirement Fund; also counted when the fund (097-8097) pays retirees",
    "097-0041": "Concurrent-receipt accrual payment to the Military Retirement Fund; also counted in 097-8097",
    "097-0850": "Payment to the Medicare-Eligible Retiree Health Care Fund; also counted in 097-5472",
    "028-0404": "General-fund payment to the Social Security trust funds; also counted in 028-8006 and 028-8007",
    "024-0200": "Payment to the Civil Service Retirement and Disability Fund; also counted in 024-8135",
    "024-0206": "Government payment for annuitants' health benefits; also counted in the Employees Health Benefits Fund",
    "020-0555": "Interest credited to trust funds; part of gross interest (020-0550), offset by receipts, not cash spent",
    "020-0556": "Interest credited to expenditure accounts; part of gross interest (020-0550), not cash spent",
    "020-0557": "Interest credited to federal funds; part of gross interest (020-0550), not cash spent",
}
FUNCTIONS = {
    "050": "National Defense", "150": "International Affairs", "250": "General Science, Space, and Technology",
    "270": "Energy", "300": "Natural Resources and Environment", "350": "Agriculture",
    "370": "Commerce and Housing Credit", "400": "Transportation", "450": "Community and Regional Development",
    "500": "Education, Training, Employment, and Social Services", "550": "Health", "570": "Medicare",
    "600": "Income Security", "650": "Social Security", "700": "Veterans Benefits and Services",
    "750": "Administration of Justice", "800": "General Government", "900": "Net Interest",
    "920": "Allowances", "950": "Undistributed Offsetting Receipts",
}


def log(m):
    print(f"[{dt.datetime.now():%H:%M:%S}] {m}", flush=True)


def session():
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept": "*/*", "Accept-Language": "en-US,en;q=0.9"})
    s.mount("https://", HTTPAdapter(max_retries=Retry(total=4, backoff_factor=3,
                                                      status_forcelist=(429, 500, 502, 503, 504))))
    return s


def fetch(s, url, dest: Path, min_bytes=5000):
    """Download a spreadsheet; returns the server's Last-Modified date (or today) on success, else None."""
    try:
        r = s.get(url, timeout=180)
        if r.status_code != 200 or len(r.content) < min_bytes or r.content[:2] != b"PK":
            log(f"  {r.status_code} {len(r.content):,} bytes: {url}")
            return None
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(r.content)
        lm = r.headers.get("Last-Modified")
        try:
            from email.utils import parsedate_to_datetime
            return parsedate_to_datetime(lm).date().isoformat() if lm else dt.date.today().isoformat()
        except (TypeError, ValueError):
            return dt.date.today().isoformat()
    except Exception as e:  # noqa: BLE001
        log(f"  failed {url}: {type(e).__name__}: {e}"[:200])
        return None


def budget_years(today=None):
    """Budget years to try, newest first (the President's budget for FY N comes out in early N-1)."""
    t = today or dt.date.today()
    fy = t.year + (1 if t.month >= 10 else 0)
    return [fy + 1, fy, fy - 1, fy - 2]


def write_source(kind, info):
    d = RAW / kind
    d.mkdir(parents=True, exist_ok=True)
    (d / "SOURCE").write_text(json.dumps(info))


def read_source(kind):
    p = RAW / kind / "SOURCE"
    return json.loads(p.read_text()) if p.exists() else {}


# --------------------------------------------------------------------------------------
# Stages: download
# --------------------------------------------------------------------------------------
def stage_omb(s):
    d = RAW / "omb"
    for y in budget_years():
        dates = [fetch(s, OMB_XLSX.format(y=y, g=g), d / f"BUDGET-{y}-DB-{g}.xlsx", 100_000) for g in (1, 2)]
        if all(dates):
            log(f"omb: budget FY{y} database downloaded")
            for f in d.glob("BUDGET-*-DB-*.xlsx"):
                if not f.name.startswith(f"BUDGET-{y}-"):
                    f.unlink()
            write_source("omb", {"year": y, "channel": "live", "as_of": max(dates), "url": OMB_PAGE.format(y=y)})
            return y
    cached = sorted(d.glob("BUDGET-*-DB-1.xlsx")) if d.exists() else []
    if cached:
        y = int(re.search(r"BUDGET-(\d{4})", cached[-1].name).group(1))
        log(f"omb: WARNING download failed; using cached FY{y}")
        info = read_source("omb")
        write_source("omb", {**info, "year": y, "channel": "cache"})
        return y
    return seed("omb", d, r"BUDGET-(\d{4})-DB-\d\.xlsx")


def stage_dod(s):
    """Each exhibit separately: comptroller site (both domains), then the Internet Archive.
    A year is used if at least 4 of the 6 exhibits are found; missing ones are reported, never
    replaced by a stale file from an earlier run."""
    d = RAW / "dod"
    d.mkdir(parents=True, exist_ok=True)
    for y in budget_years():
        got, via, as_of = [], {}, {}
        for e in EXHIBITS:
            dest = d / f"FY{y}_{e}.xlsx"
            dest.unlink(missing_ok=True)
            for h in DOD_HOSTS:
                day = fetch(s, h + DOD_XLSX.format(y=y, e=e), dest, 5000)
                if day:
                    got.append(e); via[e] = "live"; as_of[e] = day
                    break
                time.sleep(1)
        missing = [e for e in EXHIBITS if e not in got]
        if missing:
            # the Archive is tried for every candidate year, including a newly released one: if the
            # comptroller refuses this runner, a new budget still arrives once the Archive has a copy
            for e, ts in wayback_exhibits(s, y, d, only=missing).items():
                got.append(e); via[e] = "archive"; as_of[e] = f"{ts[:4]}-{ts[4:6]}-{ts[6:8]}"
        if len(got) >= 4:
            missing = [e for e in EXHIBITS if e not in got]
            log(f"dod: FY{y} exhibits: " + ", ".join(f"{e} ({via[e]})" for e in EXHIBITS if e in got)
                + (f"; MISSING: {', '.join(missing)}" if missing else ""))
            write_source("dod", {"year": y, "host": DOD_HOSTS[0], "exhibits": got, "via": via,
                                 "as_of": as_of, "missing": missing})
            for f in d.glob("FY*_*.xlsx"):
                if not f.name.startswith(f"FY{y}_") or not any(f.name == f"FY{y}_{e}.xlsx" for e in got):
                    f.unlink()
            return y
        for e in got:
            (d / f"FY{y}_{e}.xlsx").unlink(missing_ok=True)
    return seed("dod", d, r"FY(\d{4})_(\w+)\.xlsx")


WAYBACK_CDX = "https://web.archive.org/cdx/search/cdx"
WAYBACK_GET = "https://web.archive.org/web/{ts}id_/{url}"
WAYBACK_SAVE = "https://web.archive.org/save/{url}"


def wayback_latest(s, url):
    try:
        r = s.get(WAYBACK_CDX, params={"url": url, "filter": "statuscode:200", "output": "json",
                                       "fl": "timestamp,original", "limit": "-1"}, timeout=60)
        rows = r.json() if r.status_code == 200 and r.text.strip() else []
        return rows[-1] if len(rows) > 1 else None
    except Exception:  # noqa: BLE001
        return None


def wayback_exhibits(s, y, d: Path, only=None):
    """Latest archived copy of each exhibit -> {exhibit: capture timestamp}. If the year is archived
    but some exhibits are not, ask the Archive to capture them (Save Page Now) and try again."""
    got, missing = {}, []
    for e in (only or list(EXHIBITS)):
        hit = None
        for h in DOD_HOSTS:
            hit = wayback_latest(s, h + DOD_XLSX.format(y=y, e=e))
            if hit:
                break
        if hit and fetch(s, WAYBACK_GET.format(ts=hit[0], url=hit[1]), d / f"FY{y}_{e}.xlsx", 5000):
            got[e] = hit[0]
        else:
            missing.append(e)
        time.sleep(2)
    if got and missing:
        for e in list(missing):
            url = DOD_HOSTS[0] + DOD_XLSX.format(y=y, e=e)
            try:
                s.get(WAYBACK_SAVE.format(url=url), timeout=180)
            except Exception:  # noqa: BLE001
                pass
            time.sleep(20)
            hit = wayback_latest(s, url)
            if hit and fetch(s, WAYBACK_GET.format(ts=hit[0], url=hit[1]), d / f"FY{y}_{e}.xlsx", 5000):
                got[e] = hit[0]
                missing.remove(e)
    if got:
        log(f"dod: FY{y} Internet Archive copies: {', '.join(got)}" + (f"; not archived: {', '.join(missing)}" if missing else ""))
    return got


def seed(kind, d: Path, rx):
    """Fallback: copies committed under seed/<kind>/ (downloaded by setup_on_mac.sh from a normal browser IP)."""
    src = ROOT / "seed" / kind
    files = sorted(src.glob("*.xlsx")) if src.exists() else []
    years = sorted({int(re.search(rx, f.name).group(1)) for f in files if re.search(rx, f.name)})
    if not years:
        return None
    y = years[-1]
    d.mkdir(parents=True, exist_ok=True)
    used = []
    for f in files:
        if str(y) in f.name:
            shutil.copy2(f, d / f.name)
            used.append(f.name)
    as_of = dt.date.fromtimestamp(max((src / n).stat().st_mtime for n in used)).isoformat()
    if kind == "dod":
        ex = [m.group(2) for n in used if (m := re.search(rx, n))]
        write_source("dod", {"year": y, "host": DOD_HOSTS[0], "exhibits": ex, "via": {e: "seed" for e in ex},
                             "as_of": {e: as_of for e in ex}, "missing": [e for e in EXHIBITS if e not in ex]})
    else:
        write_source("omb", {"year": y, "channel": "seed", "as_of": as_of, "url": OMB_PAGE.format(y=y)})
    log(f"{kind}: WARNING live download failed; using the committed seed copy (FY{y})")
    return y


# --------------------------------------------------------------------------------------
# Build: OMB accounts
# --------------------------------------------------------------------------------------
def rows_of(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    return wb, [list(r) for r in wb.worksheets[0].iter_rows(values_only=True)]


def num(v):
    if v in (None, ""):
        return 0.0
    try:
        return float(str(v).replace(",", ""))
    except ValueError:
        return 0.0


def function_of(subf_code):
    c = str(subf_code or "").strip()
    return (c[:2] + "0") if re.fullmatch(r"\d{3}", c) else ""


def load_omb(year):
    """-> (accounts, years, measure_years, totals). Amounts in thousands of dollars.
    totals holds the net sums of every row of the database (receipts included) by agency and by
    budget function, and the raw grand totals used by the validation tie-out."""
    d = RAW / "omb"
    acc = {}
    years_all, measure_years = set(), {}
    raw_total = {"ba": defaultdict(float), "outlays": defaultdict(float)}
    by_agency = {"ba": defaultdict(lambda: defaultdict(float)), "outlays": defaultdict(lambda: defaultdict(float))}
    by_function = {"ba": defaultdict(lambda: defaultdict(float)), "outlays": defaultdict(lambda: defaultdict(float))}
    tac_by_agency = defaultdict(lambda: defaultdict(int))
    for g, kind in ((1, "ba"), (2, "outlays")):
        wb, rows = rows_of(d / f"BUDGET-{year}-DB-{g}.xlsx")
        hi = next((i for i, r in enumerate(rows[:10]) if any(str(v or "").strip().lower() == "account name" for v in r)), None)
        if hi is None:
            raise SystemExit(f"omb: no 'Account Name' header in BUDGET-{year}-DB-{g}.xlsx; the layout has changed")
        hdr = [str(v or "").strip() for v in rows[hi]]
        ix = {h.lower(): i for i, h in enumerate(hdr)}
        ycols = [(int(h), i) for i, h in enumerate(hdr) if re.fullmatch(r"(19|20)\d\d", h)]   # 'TQ' (1976 transition quarter) is skipped
        years_all.update(y for y, _ in ycols)
        measure_years[kind] = {y for y, _ in ycols}

        def g_(r, name):
            i = ix.get(name.lower())
            return "" if i is None or i >= len(r) or r[i] is None else str(r[i]).strip()
        for r in rows[hi + 1:]:
            if not any(r):
                continue
            code, name, agency = g_(r, "Account Code"), g_(r, "Account Name"), g_(r, "Agency Name")
            tac, cgac = g_(r, "Treasury Agency Code"), g_(r, "CGAC Agency Code")
            sub_code, bea = g_(r, "Subfunction Code"), g_(r, "BEA Category")
            fn = function_of(sub_code)
            key = (g_(r, "Agency Code"), g_(r, "Bureau Code"), code, name)
            a = acc.setdefault(key, {
                "agency": agency, "bureau": g_(r, "Bureau Name"), "account": name, "account_code": code,
                "agency_code": key[0], "bureau_code": key[1], "tac": "", "cgac": "",
                "subfunctions": set(), "bea": set(), "onoff": set(),
                "ba": {}, "outlays": {}, "ba_mand": {}, "outlays_mand": {}})
            # the first NON-BLANK Treasury agency code (some accounts leave it empty on their first row)
            if tac and not a["tac"]:
                a["tac"] = tac.zfill(3)
            if cgac and not a["cgac"]:
                a["cgac"] = cgac.zfill(3)
            if tac:
                tac_by_agency[key[0]][tac.zfill(3)] += 1
            a["subfunctions"].add(f"{sub_code} {g_(r, 'Subfunction Title')}".strip())
            a["bea"].add(bea)
            a["onoff"].add(g_(r, "On- or Off- Budget"))
            for y, i in ycols:
                v = num(r[i]) if i < len(r) else 0.0
                if not v:
                    continue
                raw_total[kind][y] += v
                a[kind][y] = a[kind].get(y, 0.0) + v
                if bea == "Mandatory":
                    a[kind + "_mand"][y] = a[kind + "_mand"].get(y, 0.0) + v
                by_agency[kind][agency][y] += v
                by_function[kind][fn][y] += v
        wb.close()
    actual = year - 2
    modal_tac = {ag: max(c, key=c.get) for ag, c in tac_by_agency.items()}
    out = []
    for a in acc.values():
        if not a["ba"] and not a["outlays"]:
            continue
        code = a["account_code"]
        if a["tac"]:
            a["tac_source"] = "treasury"
        elif a["cgac"]:
            a["tac"], a["tac_source"] = a["cgac"], "cgac"
        elif a["agency_code"] in modal_tac:
            # neither code is filled on any row (e.g. VA Burial benefits): use the agency's usual code
            a["tac"], a["tac_source"] = modal_tac[a["agency_code"]], "inferred"
        else:
            a["tac_source"] = ""
        a["account_type"] = classify_account(a, actual)
        main = code[:4] if a["account_type"] == "expenditure" and len(code) == 6 else code   # 4930xx -> 4930
        a["federal_account"] = f"{a['tac']}-{main}" if a["tac"] and main else ""
        a["linkable"] = (a["account_type"] == "expenditure" and a["tac_source"] in ("treasury", "cgac")
                         and re.fullmatch(r"\d{3}-\d{4}", a["federal_account"]) is not None
                         and a["tac"] not in ("000", "099") and not main.startswith("99"))
        a["intragov"] = INTRAGOV.get(a["federal_account"], "")
        active = [y for y in set(a["ba"]) | set(a["outlays"]) if a["ba"].get(y) or a["outlays"].get(y)]
        a["last_active_year"] = max(active) if active else None
        a["subfunctions"] = "|".join(sorted(x for x in a["subfunctions"] if x))
        a["bea"] = "|".join(sorted(x for x in a["bea"] if x))
        a["onoff"] = "|".join(sorted(x for x in a["onoff"] if x))
        out.append(a)
    log(f"omb: {len(out):,} accounts, years {min(years_all)}-{max(years_all)}")
    totals = {"raw": raw_total, "by_agency": by_agency, "by_function": by_function}
    return out, sorted(years_all), measure_years, totals


def classify_account(a, actual_year):
    """expenditure | receipt | allowance | proposed.
    Receipt accounts carry 6-digit Treasury receipt symbols (e.g. 075-800410) or are OMB's
    'Receipts, ...' lines; their amounts are offsets (mostly negative). The Defense Working Capital
    Funds (097-4930.01 to .05) also have 6-digit codes but are spending accounts."""
    code, name = a["account_code"], a["account"].lower()
    if len(code) == 6 and code.startswith("4930") and a["agency"].startswith("Department of Defense"):
        return "expenditure"
    if not code or len(code) == 6 or name.startswith("receipts"):
        return "receipt"
    if a["agency"] == "Allowances" or a["bureau"] == "Allowances":
        return "allowance"
    if not any(a["ba"].get(y) or a["outlays"].get(y) for y in set(a["ba"]) | set(a["outlays"]) if FIRST_YEAR <= y <= actual_year):
        return "proposed"
    return "expenditure"


# --------------------------------------------------------------------------------------
# Build: DoD program lines
# --------------------------------------------------------------------------------------
def fed_account_from_dod(acct):
    m = re.match(r"^(\d{4})\d{0,2}([A-Z])$", str(acct or "").strip())
    if not m:
        return ""
    main = m.group(1)
    if main in DOD_CROSSWALK:
        return f"{DOD_CROSSWALK[main][0]}-{main}"
    org = DOD_ORG.get(m.group(2))
    return f"{org}-{main}" if org else ""


def norm_col(h):
    """'FY2026 PL119-21 Spend Plan Amount' -> 'FY 2026 PL 119-21 Spend Plan' (one spelling per column)."""
    h = re.sub(r"\s+", " ", str(h or "")).strip()
    h = re.sub(r"^FY ?(\d{4})", r"FY \1", h)
    h = re.sub(r"\bP\.?L\.? ?(\d)", r"PL \1", h)
    return re.sub(r"\s+Amount$", "", h)


def col_kind(h):
    """Which part of a year's money a source column holds."""
    low = h.lower()
    if "total" in low:
        return "total"
    if "spend plan" in low:
        return "plan"
    if "mandatory" in low or "reconciliation" in low:
        return "mand"
    if "discretionary" in low or re.search(r"\bactuals?\b", low):
        return "disc"
    return "other"          # C-1 authorization / appropriation columns


def cost_category(title):
    t = (title or "").lower()
    if "advance procurement" in t and ("prior" in t or "less" in t or "py" in t):
        return "less_py_ap"
    if "advance procurement" in t:
        return "ap"
    return "full_funding"


def load_dod(year):
    d = RAW / "dod"
    lines, cols_seen, ex_cols, displayed = [], [], {}, {}
    import openpyxl
    for e, label in EXHIBITS.items():
        f = d / f"FY{year}_{e}.xlsx"
        if not f.exists():
            continue
        ex = e.upper().replace("1", "-1")
        wb = openpyxl.load_workbook(f, read_only=True, data_only=True)
        if e == "c1":   # one sheet per fiscal year: keep the request year's projects
            sheets = [ws for ws in wb.worksheets if re.fullmatch(rf"FY ?{year}", ws.title.strip())] or [wb.worksheets[-1]]
        else:
            sheets = [wb.worksheets[0]]
        n0 = len(lines)
        for ws in sheets:
            rows = [list(r) for r in ws.iter_rows(values_only=True)]
            hi = next((i for i, r in enumerate(rows[:12]) if r and str(r[0] or "").strip() == "Account"), None)
            if hi is None:
                continue
            hdr = [re.sub(r"\s+", " ", str(v or "")).strip() for v in rows[hi]]
            low = [h.lower() for h in hdr]

            def col(*pats):
                for p in pats:
                    for i, h in enumerate(low):
                        if re.search(p, h):
                            return i
                return None
            i_acct, i_atitle = col(r"^account$"), col(r"^account title")
            if i_acct is None:
                raise SystemExit(f"dod: {ex} has no 'Account' column; the layout has changed")
            i_org, i_ba = col(r"^organization"), col(r"budget activity title")
            i_line = col(r"^line number", r"construction project$")
            i_id = col(r"^pe/bli", r"^budget line item$", r"^sag/bli", r"^bsa$", r"^construction project$")
            i_title = col(r"program element.*title", r"\(bli\) title", r"sag/budget line item", r"budget subactivity.*title",
                          r"construction project title")
            i_sub = col(r"budget subactivity \(bsa\) title", r"ag/budget subactivity")
            i_loc, i_ctry = col(r"location title"), col(r"state country title")
            i_add, i_cls = col(r"add/non-add"), col(r"^classification")
            i_ct = col(r"^cost type title")
            amt, qty = [], []
            for i, h in enumerate(hdr):
                if re.match(r"fy ?20\d\d", h.lower()):
                    (qty if "quantity" in h.lower() else amt).append((norm_col(h), i))
            for h, _ in amt:
                if h not in cols_seen:
                    cols_seen.append(h)
            ex_cols[ex] = [h for h, _ in amt]
            # the 'Total of Displayed Rows' line above the header, when the file carries numbers in it
            for r in rows[:hi]:
                if r and any(str(v or "").strip() == "Total of Displayed Rows" for v in r):
                    tot = {h: num(r[i]) for h, i in amt if i < len(r) and isinstance(r[i], (int, float))}
                    if tot:
                        displayed[ex] = {"total": tot, "lines": defaultdict(float), "lines_with_nonadd": defaultdict(float)}
            for r in rows[hi + 1:]:
                if not r or not str(r[i_acct] or "").strip() or str(r[i_acct]).strip() == "Account":
                    continue
                val = lambda i: "" if i is None or i >= len(r) or r[i] is None else str(r[i]).strip()  # noqa: E731
                amounts = {h: num(r[i]) for h, i in amt if i < len(r)}
                if ex in displayed:
                    for h, v in amounts.items():
                        displayed[ex]["lines_with_nonadd"][h] += v
                if i_add is not None and val(i_add).lower() == "non-add":
                    continue
                if ex in displayed:
                    for h, v in amounts.items():
                        displayed[ex]["lines"][h] += v
                title = val(i_title)
                if e == "c1":
                    title = " — ".join(x for x in (val(i_title), val(i_loc), val(i_ctry)) if x)
                cat = cost_category(val(i_ct)) if i_ct is not None else None
                lines.append({
                    "exhibit": ex, "exhibit_title": label,
                    "account": val(i_acct), "account_title": val(i_atitle), "organization": val(i_org),
                    "budget_activity": val(i_ba), "subactivity": val(i_sub), "line_number": val(i_line),
                    "line_id": val(i_id), "title": title, "classification": val(i_cls),
                    "federal_account": fed_account_from_dod(val(i_acct)),
                    "amounts": amounts,
                    "quantities": {h: num(r[i]) for h, i in qty if i < len(r) and r[i] not in (None, "")},
                    "cost": {cat: dict(amounts)} if cat else {},
                })
        wb.close()
        log(f"dod: {ex} {len(lines) - n0:,} rows")
    # one line per program: P-1 splits a budget line into cost types (weapon system cost, advance
    # procurement, less prior-year AP ...); sum them, as the official totals do, and keep each type
    merged = {}
    for l in lines:
        k = (l["exhibit"], l["account"], l["organization"], l["budget_activity"], l["line_id"], l["title"])
        m = merged.get(k)
        if m is None:
            merged[k] = l
            l["n_parts"] = 1
            continue
        m["n_parts"] += 1
        for c, v in l["amounts"].items():
            m["amounts"][c] = m["amounts"].get(c, 0) + v
        for c, v in l["quantities"].items():
            m["quantities"][c] = m["quantities"].get(c, 0) + v
        for cat, am in l["cost"].items():
            tgt = m["cost"].setdefault(cat, {})
            for c, v in am.items():
                tgt[c] = tgt.get(c, 0) + v
    lines = list(merged.values())
    for l in lines:
        l["split"] = split_amounts(l, ex_cols.get(l["exhibit"], []), year)
        l["zero"] = all(not v for part in l["split"] for v in part if v is not None)
    mark_memo(lines, year)
    log(f"dod: {len(lines):,} program lines after combining cost types "
        f"({sum(l['zero'] for l in lines)} all-zero, {sum(bool(l['memo']) for l in lines)} memo)")
    return lines, cols_seen, ex_cols, displayed


SPLIT_PARTS = ("total", "disc", "mand", "plan")


def split_amounts(l, cols, year):
    """For FY year-2, year-1, year: [total, discretionary, mandatory/reconciliation, P.L. 119-21 spend plan],
    None where the exhibit has no column for that part of that year (e.g. C-1 before the request year)."""
    out = []
    for y in (year - 2, year - 1, year):
        by = defaultdict(list)
        for c in cols:
            if c.startswith(f"FY {y}"):
                by[col_kind(c)].append(c)
        row = []
        for p in SPLIT_PARTS:
            cs = by.get(p)
            if p == "total" and cs and len(cs) > 1:
                cs = [c for c in cs if c.lower().endswith("total") or "obligation authority" in c.lower()][:1] or cs[:1]
            row.append(round(sum(l["amounts"].get(c, 0) for c in cs)) if cs else None)
        out.append(row)
    return out


def mark_memo(lines, year):
    """R-1 repeats the research lines of a few non-RDT&E accounts (Defense Health Program 0130D, Chemical
    Demilitarization 0390D) that O-1 or P-1 already carry as a 'Research, Development, Test, and Evaluation'
    activity. When the amounts match year by year, the R-1 copies are memo entries: shown, but not added."""
    for l in lines:
        l["memo"] = ""
    r1 = defaultdict(list)
    for l in lines:
        if l["exhibit"] == "R-1" and "research" not in l["account_title"].lower():
            r1[l["account"]].append(l)
    for acct, rl in r1.items():
        other = [l for l in lines if l["account"] == acct and l["exhibit"] != "R-1"
                 and "research" in (l["budget_activity"] + " " + l["title"]).lower()]
        if not other:
            continue
        ex = sorted({l["exhibit"] for l in other})
        ok = True
        for yi in range(3):
            a = sum(l["split"][yi][0] or 0 for l in rl)
            b = sum(l["split"][yi][0] or 0 for l in other)
            if abs(a - b) > max(1, abs(b) * 0.005):
                ok = False
        if ok:
            for l in rl:
                l["memo"] = f"Also in {'/'.join(ex)} under account {acct} (research activity); not added to totals"


def headline_total(l, yi=2):
    v = l["split"][yi][0]
    return v or 0


# --------------------------------------------------------------------------------------
# Output + validation
# --------------------------------------------------------------------------------------
def gz_csv(path, header, rows):
    """Deterministic .csv.gz (no timestamp in the gzip header) so unchanged data gives identical bytes."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    with open(path, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0, filename="") as gz:
        gz.write(buf.getvalue().encode("utf-8"))


def previous_index():
    try:
        return json.loads(PREVIOUS.read_text())
    except Exception:  # noqa: BLE001
        return None


def write_outputs(accounts, years, measure_years, totals, omb_year, lines, dod_cols, ex_cols, displayed,
                  dod_year, missing, dod_host):
    OUT.mkdir(parents=True, exist_ok=True)
    idx_years = [y for y in years if y >= FIRST_YEAR]
    built = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M")
    actual = (omb_year - 2) if omb_year else None
    size = lambda a: abs(a["outlays"].get(actual, 0) or a["ba"].get(actual, 0))  # noqa: E731
    accounts.sort(key=lambda a: (a["account_type"] == "receipt", -size(a)))
    omb_src, dod_src = read_source("omb"), read_source("dod")
    prev = previous_index()
    idx = {"schema": SCHEMA, "built_utc": built, "omb": None, "dod": None, "sources": {}, "reconciliation": {}}
    in_index = [a for a in accounts if any(a["ba"].get(y) or a["outlays"].get(y) for y in idx_years)]
    # DoD lines map to spending accounts, including accounts newly proposed in this budget (e.g. 097-0146)
    fa_omb = {a["federal_account"]: a for a in accounts if a["account_type"] in ("expenditure", "proposed") and a["federal_account"]}

    def mixed(a, m):
        if a["bea"] != "Discretionary|Mandatory":
            return None
        return [round(a[m + "_mand"].get(y, 0)) for y in idx_years]
    if accounts:
        rows = []
        for a in in_index:
            rows.append([a["agency"], a["bureau"], a["account"], a["federal_account"], a["agency_code"], a["bureau_code"],
                         a["account_code"], a["tac_source"], a["account_type"], int(a["linkable"]), a["subfunctions"],
                         a["bea"], a["onoff"], a["last_active_year"], a["intragov"],
                         [round(a["ba"].get(y, 0)) for y in idx_years], [round(a["outlays"].get(y, 0)) for y in idx_years],
                         mixed(a, "ba"), mixed(a, "outlays")])
        sel = [actual, omb_year - 1, omb_year]

        def tot(src):
            return {k: {"ba": [round(src["ba"][k].get(y, 0)) for y in idx_years],
                        "outlays": [round(src["outlays"][k].get(y, 0)) for y in idx_years]}
                    for k in sorted(set(src["ba"]) | set(src["outlays"]))}
        idx["omb"] = {
            "budget": omb_year, "years": idx_years, "actual_through": actual, "estimate_year": omb_year - 1,
            "units": "thousands of dollars", "source": OMB_PAGE.format(y=omb_year),
            "fields": ["agency", "bureau", "account", "federal_account", "agency_code", "bureau_code", "account_code",
                       "tac_source", "account_type", "linkable", "subfunctions", "bea", "on_off_budget",
                       "last_active_year", "intragov", "ba", "outlays", "ba_mandatory", "outlays_mandatory"],
            "rows": rows,
            "functions": FUNCTIONS,
            # net of everything in the database (offsetting receipts included): the official totals
            "totals_by_agency": tot(totals["by_agency"]),
            "totals_by_function": {k: v for k, v in tot(totals["by_function"]).items() if k},
        }
        out_all = sum(a["outlays"].get(actual, 0) for a in accounts)
        rec = {"year": actual, "units": "thousands of dollars",
               "outlays_official_total": round(totals["raw"]["outlays"].get(actual, 0)),
               "outlays_all_index_rows": round(sum(a["outlays"].get(actual, 0) for a in in_index)),
               "outlays_all_accounts": round(out_all)}
        for t in ("expenditure", "receipt", "allowance", "proposed"):
            rec[f"outlays_{t}_rows"] = round(sum(a["outlays"].get(actual, 0) for a in accounts if a["account_type"] == t))
        rec["outlays_intragovernmental_payment_rows"] = round(sum(a["outlays"].get(actual, 0) for a in accounts if a["intragov"]))
        rec["request_year"] = omb_year
        rec["outlays_official_total_request_year"] = round(totals["raw"]["outlays"].get(omb_year, 0))
        rec["outlays_expenditure_rows_request_year"] = round(sum(a["outlays"].get(omb_year, 0) for a in accounts if a["account_type"] == "expenditure"))
        idx["reconciliation"]["omb"] = rec
        idx["sources"]["omb"] = {**omb_src, "selected_years": sel}

    stale_dod = False
    if lines:
        labels = [f"FY{dod_year - 2} actual", f"FY{dod_year - 1} enacted", f"FY{dod_year} request"]
        drows = []
        for l in lines:
            if l["zero"]:
                continue
            qty = [round(sum(v for c, v in l["quantities"].items() if c.startswith(f"FY {y}") and "total" in c.lower()))
                   if any(c.startswith(f"FY {y}") and "total" in c.lower() for c in l["quantities"]) else None
                   for y in (dod_year - 2, dod_year - 1, dod_year)]
            fa = l["federal_account"]
            drows.append([l["exhibit"], l["account"], l["account_title"], l["organization"], l["budget_activity"],
                          l["line_id"], l["title"], fa, int(bool(fa in fa_omb and fa_omb[fa]["linkable"])),
                          l["memo"], l["classification"], l["split"], qty if any(q is not None for q in qty) else None])
        idx["dod"] = {
            "budget": dod_year, "units": "thousands of dollars", "columns": labels,
            "parts": list(SPLIT_PARTS),
            "part_labels": {"total": "total", "disc": "discretionary", "mand": "mandatory / reconciliation",
                            "plan": "P.L. 119-21 spend plan"},
            "source_columns": ex_cols, "source": DOD_PAGE.format(h=dod_host, y=dod_year), "stale": False,
            "fields": ["exhibit", "account", "account_title", "organization", "budget_activity", "line_id", "title",
                       "federal_account", "linkable", "memo", "classification", "amounts", "quantities"],
            "rows": drows,
        }
        idx["sources"]["dod"] = dod_src
        idx["reconciliation"]["dod_vs_omb"] = tieout(lines, accounts, dod_year, omb_year)
    elif prev and prev.get("dod") and (prev.get("schema") == SCHEMA or upgrade_dod_block(prev)):
        # FS-1: never publish an index without the defense lines because one run could not fetch them
        idx["dod"] = {**prev["dod"], "stale": True,
                      "stale_note": f"Defense exhibits could not be downloaded on {built[:10]}; these are the lines "
                                    f"published on {prev.get('built_utc', '?')[:10]}"}
        idx["sources"]["dod"] = {**prev.get("sources", {}).get("dod", {}), "stale": True}
        idx["reconciliation"]["dod_vs_omb"] = prev.get("reconciliation", {}).get("dod_vs_omb", [])
        stale_dod = True
        log("dod: WARNING exhibits unavailable; keeping the previously published defense lines (marked stale)")
    (OUT / "index.json").write_text(json.dumps(idx, separators=(",", ":")))

    gz_csv(OUT / "budget_accounts.csv.gz",
           ["agency", "agency_code", "bureau", "bureau_code", "account", "account_code", "treasury_agency_code",
            "treasury_code_source", "cgac_agency_code", "federal_account", "account_type", "usaspending_linkable",
            "intragovernmental_note", "subfunctions", "bea_category", "on_off_budget", "last_active_year", "measure"]
           + [str(y) for y in years],
           [[a["agency"], a["agency_code"], a["bureau"], a["bureau_code"], a["account"], a["account_code"], a["tac"],
             a["tac_source"], a["cgac"], a["federal_account"], a["account_type"], int(a["linkable"]), a["intragov"],
             a["subfunctions"], a["bea"], a["onoff"], a["last_active_year"] or "", label]
            # blank, not 0, for years a measure does not cover (budget authority starts in 1976)
            + [round(a[m].get(y, 0)) if y in measure_years.get(m.replace("_mand", ""), ()) else "" for y in years]
            for a in accounts
            for m, label in (("ba", "budget authority"), ("outlays", "outlays"),
                             ("ba_mand", "budget authority, mandatory part"), ("outlays_mand", "outlays, mandatory part"))
            if not m.endswith("_mand") or a["bea"] == "Discretionary|Mandatory"])
    cost_cols = [f"FY {y} {c}" for y in (dod_year - 2, dod_year - 1, dod_year) for c in ("full funding", "advance procurement", "less prior-year advance procurement")] if dod_year else []
    qty_cols = sorted({c for l in lines for c in l["quantities"]})
    gz_csv(OUT / "defense_lines.csv.gz",
           ["exhibit", "account", "account_title", "organization", "budget_activity", "subactivity", "line_number",
            "line_id", "title", "classification", "federal_account", "memo", "all_zero", "cost_type_parts"]
           + dod_cols + cost_cols + qty_cols,
           [[l[k] for k in ("exhibit", "account", "account_title", "organization", "budget_activity", "subactivity",
                            "line_number", "line_id", "title", "classification", "federal_account", "memo")]
            + [int(l["zero"]), l["n_parts"]]
            + [round(l["amounts"][c]) if c in l["amounts"] else "" for c in dod_cols]
            + [cost_value(l, y, c) for y in (dod_year - 2, dod_year - 1, dod_year)
               for c in ("full_funding", "ap", "less_py_ap")]
            + [round(l["quantities"][c]) if c in l["quantities"] else "" for c in qty_cols]
            for l in lines])

    live = [l for l in lines if not l["zero"]]
    counted = [l for l in live if not l["memo"]]
    dod_rows = len(idx["dod"]["rows"]) if idx["dod"] else 0
    stats = {
        "built_utc": built, "sources_missing_this_run": ", ".join(missing) or "none",
        "omb_budget_year": omb_year, "omb_channel": omb_src.get("channel", ""), "omb_as_of": omb_src.get("as_of", ""),
        "omb_accounts": len(accounts), "omb_accounts_in_index": len(in_index),
        "omb_index_by_type": {t: sum(a["account_type"] == t for a in in_index) for t in ("expenditure", "receipt", "allowance", "proposed")},
        "omb_index_linkable": sum(a["linkable"] for a in in_index),
        "omb_treasury_code_inferred": (lambda xs: f"{len(xs)} accounts (not linked), e.g. " + ", ".join(xs[:8]) if xs else "")(
            [a["federal_account"] for a in in_index if a["tac_source"] == "inferred"]),
        f"total_outlays_fy{actual}_usd": round(totals["raw"]["outlays"].get(actual, 0) * 1000) if accounts else 0,
        f"index_outlays_fy{actual}_usd": round(sum(a["outlays"].get(actual, 0) for a in in_index) * 1000) if accounts else 0,
        f"total_budget_authority_fy{actual}_usd": round(totals["raw"]["ba"].get(actual, 0) * 1000) if accounts else 0,
        f"total_outlays_fy{omb_year}_requested_usd": round(totals["raw"]["outlays"].get(omb_year, 0) * 1000) if accounts else 0,
        "dod_budget_year": dod_year if lines else (idx["dod"] or {}).get("budget"), "dod_stale": stale_dod,
        "dod_channels": ", ".join(f"{e}: {v}" for e, v in (dod_src.get("via") or {}).items()),
        "dod_lines": dod_rows, "dod_lines_all_zero_dropped": sum(l["zero"] for l in lines),
        "dod_lines_memo": sum(bool(l["memo"]) for l in live),
        "dod_exhibits_missing": ", ".join(dod_src.get("missing", [])),
        "dod_lines_by_exhibit": {e: sum(l["exhibit"] == e for l in live) for e in sorted({l["exhibit"] for l in live})},
        "dod_request_total_usd": round(sum(headline_total(l) for l in counted) * 1000),
        "dod_request_discretionary_usd": round(sum(l["split"][2][1] or 0 for l in counted) * 1000),
        "dod_request_mandatory_usd": round(sum(l["split"][2][2] or 0 for l in counted) * 1000),
        "dod_enacted_spend_plan_usd": round(sum(l["split"][1][3] or 0 for l in counted) * 1000),
        "dod_request_by_exhibit_usd": {e: round(sum(headline_total(l) for l in counted if l["exhibit"] == e) * 1000)
                                       for e in sorted({l["exhibit"] for l in counted})},
        "dod_split_mismatches": split_mismatches(live),
        "dod_unmapped_accounts": ", ".join(sorted({f"{l['account']}->{l['federal_account'] or '?'}" for l in live
                                                   if l["federal_account"] not in fa_omb and l["federal_account"] not in DOD_FA_EXCEPTIONS})),
        "dod_displayed_total_mismatches": displayed_mismatches(displayed),
        "omb_index_rows_without_any_amount": sum(1 for a in in_index if not any(a["ba"].get(y) for y in idx_years)
                                                 and not any(a["outlays"].get(y) for y in idx_years)),
        "previous_omb_rows": len(((prev or {}).get("omb") or {}).get("rows", [])),
        "previous_dod_rows": len(((prev or {}).get("dod") or {}).get("rows", [])),
        "index_bytes": (OUT / "index.json").stat().st_size,
    }
    return stats


def upgrade_dod_block(prev):
    """An index published before schema 2 carries totals only: convert its defense block (in place) so it can be
    kept as the stale fallback. Splits become null (not reported), links are not offered."""
    d = prev["dod"]
    try:
        if prev.get("schema") or d["fields"][-1] != "amounts":
            return False
        d["rows"] = [[ex, acct, at, org, ba, lid, title, fa, 0, "", "", [[v, None, None, None] for v in vals], None]
                     for ex, acct, at, org, ba, lid, title, fa, vals in d["rows"]]
    except (KeyError, ValueError, TypeError):
        return False
    d["fields"] = ["exhibit", "account", "account_title", "organization", "budget_activity", "line_id", "title",
                   "federal_account", "linkable", "memo", "classification", "amounts", "quantities"]
    d["parts"] = list(SPLIT_PARTS)
    d["part_labels"] = {"total": "total", "disc": "discretionary", "mand": "mandatory / reconciliation",
                        "plan": "P.L. 119-21 spend plan"}
    prev["schema"] = SCHEMA
    return True


def cost_value(l, y, cat):
    if not l["cost"]:
        return ""
    am = l["cost"].get(cat, {})
    tot = [c for c in am if c.startswith(f"FY {y}") and col_kind(c) == "total"]
    return round(am[tot[0]]) if tot else ""


def split_mismatches(lines):
    """Lines whose discretionary + mandatory + spend-plan parts do not add up to the exhibit's total."""
    n = 0
    for l in lines:
        for t, dsc, mnd, pln in l["split"]:
            parts = [x for x in (dsc, mnd, pln) if x is not None]
            if t is not None and parts and abs(sum(parts) - t) > 1:
                n += 1
                break
    return n


def displayed_mismatches(displayed):
    bad = []
    for ex, dd in displayed.items():
        for h, t in dd["total"].items():
            a, b = dd["lines"].get(h, 0), dd["lines_with_nonadd"].get(h, 0)
            if abs(a - t) > max(1, abs(t) * 0.005) and abs(b - t) > max(1, abs(t) * 0.005):
                bad.append(f"{ex} {h}")
    return ", ".join(bad)


def tieout(lines, accounts, dod_year, omb_year):
    """DoD program lines summed by Treasury account vs OMB budget authority for the same account and year."""
    if dod_year != omb_year:
        return []
    fa_omb = {}
    for a in accounts:   # several OMB accounts can share one Treasury account (the working capital funds)
        if a["account_type"] in ("expenditure", "proposed") and a["federal_account"]:
            m = fa_omb.setdefault(a["federal_account"], {"account": a["account"], "ba": defaultdict(float)})
            for y, v in a["ba"].items():
                m["ba"][y] += v
    by = defaultdict(lambda: [0.0, 0.0])
    for l in lines:
        if l["memo"] or l["zero"] or l["federal_account"] not in fa_omb:
            continue
        by[l["federal_account"]][1] += l["split"][2][0] or 0
    # request year only: the prior years differ by design (DoD counts P.L. 119-21 money in the year of its
    # spend plan, OMB in FY2025; supplementals and transfers are in OMB's actuals, not in the exhibits)
    out = []
    for fa, (_, req) in sorted(by.items()):
        a = fa_omb[fa]
        for label, y, dod in (("request", dod_year, req),):
            omb = a["ba"].get(y, 0)
            if abs(dod - omb) > max(100_000, abs(omb) * 0.02):
                out.append({"federal_account": fa, "account": a["account"], "year": y, "basis": label,
                            "dod_lines": round(dod), "omb_budget_authority": round(omb), "difference": round(dod - omb)})
    out.sort(key=lambda r: -abs(r["difference"]))
    return out


def validate(stats, selftest=False):
    y = stats["omb_budget_year"]
    a = (y - 2) if y else None
    off_t, off_i = stats.get(f"total_outlays_fy{a}_usd", 0), stats.get(f"index_outlays_fy{a}_usd", 0)
    prev_o, prev_d = stats["previous_omb_rows"], stats["previous_dod_rows"]
    checks = {
        "OMB budget database loaded": bool(y) and stats["omb_accounts"] >= (3 if selftest else 1500),
        "total outlays in a plausible range ($3T-$15T)": selftest or 3e12 <= off_t <= 15e12,
        # the index holds every account with money since 2000, receipts included, so it must add up to the database
        f"index outlays FY{a} within 0.1% of the database total": off_t != 0 and abs(off_i - off_t) <= abs(off_t) * 0.001,
        "defense program lines present (fresh, or kept from the last publish)": stats["dod_lines"] >= (3 if selftest else 1500),
        "defense request total plausible ($300B-$2T)": selftest or stats["dod_stale"]
            or 3e11 <= stats["dod_request_total_usd"] <= 2e12,
        "every defense exhibit has a non-zero request": stats["dod_stale"] or (bool(stats["dod_request_by_exhibit_usd"])
            and all(v > 0 for v in stats["dod_request_by_exhibit_usd"].values())),
        "defense discretionary + mandatory + spend plan = exhibit total on every line": stats["dod_split_mismatches"] == 0,
        "defense 'Total of Displayed Rows' matches the lines (where the file carries one)": stats["dod_displayed_total_mismatches"] == "",
        "every defense account maps to an OMB account (or a listed exception)": stats["dod_unmapped_accounts"] == "",
        "index small enough for phones (< 8 MB)": stats["index_bytes"] < 8e6,
        "no all-zero accounts in the index": stats["omb_index_rows_without_any_amount"] == 0,
        f"account rows did not drop more than {MAX_ROW_DROP:.0%} since the last publish":
            not prev_o or stats["omb_accounts_in_index"] >= prev_o * (1 - MAX_ROW_DROP),
        f"defense rows did not drop more than {MAX_ROW_DROP:.0%} since the last publish":
            not prev_d or stats["dod_lines"] >= prev_d * (1 - MAX_ROW_DROP),
    }
    return checks


def write_report(stats, checks):
    ok = all(checks.values())
    lines = ["# Federal Budget Explorer — index build report", f"Generated {stats['built_utc']} UTC", "",
             "| metric | value |", "|---|---|"]
    for k, v in stats.items():
        if k == "built_utc":
            continue
        if isinstance(v, dict):
            v = ", ".join(f"{a}: " + (f"${b / 1e9:,.1f}B" if k.endswith("_usd") else f"{b:,}") for a, b in v.items())
        elif k.endswith("_usd") and v:
            v = f"${v / 1e12:,.3f}T" if abs(v) >= 1e12 else f"${v / 1e9:,.1f}B"
        lines.append(f"| {k.replace('_', ' ')} | {v} |")
    warn = []
    if stats.get("omb_channel") in ("seed", "cache"):
        warn.append(f"- OMB database came from the {stats['omb_channel']} copy (as of {stats.get('omb_as_of')}), not a live download")
    if stats.get("dod_stale"):
        warn.append("- Defense exhibits could not be downloaded; the previously published defense lines are kept and marked stale")
    if "archive" in stats.get("dod_channels", "") or "seed" in stats.get("dod_channels", ""):
        warn.append(f"- Some defense exhibits came from the Internet Archive or the seed copy: {stats['dod_channels']}")
    if stats.get("dod_exhibits_missing"):
        warn.append(f"- Defense exhibits not available this run: {stats['dod_exhibits_missing']} (their lines are absent)")
    if stats.get("sources_missing_this_run", "none") != "none":
        warn.append(f"- Sources missing this run: {stats['sources_missing_this_run']}")
    if stats.get("omb_treasury_code_inferred"):
        warn.append(f"- Treasury agency code inferred (blank in OMB's file): {stats['omb_treasury_code_inferred']}")
    if warn:
        lines += ["", "## Warnings"] + warn
    lines += ["", "## Validation"] + [f"- [{'x' if v else ' '}] {k}" for k, v in checks.items()] + ["", "PASSED" if ok else "FAILED"]
    (OUT / "REPORT.md").write_text("\n".join(lines) + "\n")
    (OUT / "stats.json").write_text(json.dumps(stats, indent=2))
    print((OUT / "REPORT.md").read_text())
    return ok


def build(omb_year, dod_year, missing, dod_host, selftest=False):
    accounts, years, measure_years, totals = load_omb(omb_year) if omb_year else ([], [], {}, {"raw": {"ba": {}, "outlays": {}}})
    lines, cols, ex_cols, displayed = load_dod(dod_year) if dod_year else ([], [], {}, {})
    stats = write_outputs(accounts, years, measure_years, totals, omb_year, lines, cols, ex_cols, displayed,
                          dod_year, missing, dod_host)
    return write_report(stats, validate(stats, selftest))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--skip-omb", action="store_true")
    ap.add_argument("--skip-dod", action="store_true")
    ap.add_argument("--offline", action="store_true", help="rebuild from the files already in data/raw (no downloads)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    missing = []
    if a.offline:
        o = sorted((RAW / "omb").glob("BUDGET-*-DB-1.xlsx"))
        omb = int(re.search(r"BUDGET-(\d{4})", o[-1].name).group(1)) if o and not a.skip_omb else None
        dd = sorted((RAW / "dod").glob("FY*_*.xlsx"))
        dod = max(int(re.search(r"FY(\d{4})", f.name).group(1)) for f in dd) if dd and not a.skip_dod else None
    else:
        s = session()
        omb = None if a.skip_omb else stage_omb(s)
        dod = None if a.skip_dod else stage_dod(s)
    if omb is None:
        missing.append("OMB budget database")
    if dod is None:
        missing.append("DoD budget exhibits")
    host = read_source("dod").get("host", DOD_HOSTS[0])
    sys.exit(0 if build(omb, dod, missing, host) else 1)


# --------------------------------------------------------------------------------------
# Self-test: synthetic files with the real layouts (headers copied from the FY2027 releases)
# --------------------------------------------------------------------------------------
def selftest():
    global DATA, RAW, OUT, PREVIOUS
    import tempfile
    import openpyxl
    tmp = Path(tempfile.mkdtemp(prefix="budget_selftest_"))
    DATA, RAW, OUT, PREVIOUS = tmp / "data", tmp / "data" / "raw", tmp / "output", tmp / "none.json"
    y = 2027
    (RAW / "omb").mkdir(parents=True)
    (RAW / "dod").mkdir(parents=True)
    write_source("omb", {"year": y, "channel": "seed", "as_of": "2026-02-02"})
    yrs = ["1976", "TQ"] + [str(x) for x in range(1977, 2032)]
    base = ["Agency Code", "Agency Name", "Bureau Code", "Bureau Name", "Account Code", "Account Name",
            "Treasury Agency Code", "CGAC Agency Code", "Subfunction Code", "Subfunction Title", "BEA Category"]

    def series(v, start=2000, end=2031):
        return [0, 0] + [v if start <= int(x) <= end else 0 for x in yrs[2:]]
    DOD = "Department of Defense--Military Programs"
    HHS = "Department of Health and Human Services"
    omb_rows = [
        ["007", DOD, "15", "Procurement", "3010", "Aircraft Procurement, Air Force", "57", "057", "051", "Department of Defense-Military", "Discretionary", series(20000000)],
        ["007", DOD, "15", "Procurement", "1611", "Shipbuilding and Conversion, Navy", "17", "017", "051", "Department of Defense-Military", "Discretionary", series(30000000)],
        ["007", DOD, "20", "RDT&E", "3600", "Research, Development, Test, and Evaluation, Air Force", "57", "057", "051", "Department of Defense-Military", "Discretionary", series(1000)],
        ["007", DOD, "10", "Operation and Maintenance", "0130", "Defense Health Program", "97", "097", "051", "Department of Defense-Military", "Discretionary", series(40000000)],
        ["007", DOD, "20", "RDT&E", "0400", "Research, Development, Test, and Evaluation, Defense-wide", "97", "097", "051", "Department of Defense-Military", "Discretionary", series(860000)],
        ["007", DOD, "40", "Revolving and Management Funds", "493005", "Working Capital Fund, Defense-wide", "97", "097", "051", "Department of Defense-Military", "Mandatory", series(9958000)],
        ["007", DOD, "30", "Military Construction", "0810", "Environmental Restoration, Army", "97", "097", "051", "Department of Defense-Military", "Discretionary", series(5000)],
        ["007", DOD, "30", "Military Construction", "2050", "Military Construction, Army", "21", "021", "051", "Department of Defense-Military", "Discretionary", series(60000)],
        ["009", HHS, "38", "Centers for Medicare and Medicaid Services", "0512", "Grants to States for Medicaid", "75", "075", "551", "Health care services", "Mandatory", series(600000000)],
        ["009", HHS, "38", "Centers for Medicare and Medicaid Services", "0512", "Grants to States for Medicaid", "75", "075", "551", "Health care services", "Discretionary", series(1000000)],
        ["009", HHS, "38", "Centers for Medicare and Medicaid Services", "0580", "Payments to Health Care Trust Funds", "75", "075", "571", "Medicare", "Mandatory", series(500000)],
        ["009", HHS, "38", "Centers for Medicare and Medicaid Services", "800410", "Federal Contributions, FSMI Fund", "75", "075", "571", "Medicare", "Mandatory", series(-90000000)],
        ["009", HHS, "25", "National Institutes of Health", "9915", "National Institutes of Health", "75", "075", "552", "Health research and training", "Discretionary", series(45000000)],
        ["001", "Legislative Branch", "00", "Legislative Branch", "", "Receipts, Central fiscal operations", "", "", "803", "Central fiscal operations", "Mandatory", series(-287)],
        ["015", "Department of Justice", "10", "FBI", "0200", "Salaries and Expenses, FBI", "15", "015", "751", "Federal law enforcement", "Discretionary", series(11000000)],
        ["029", "Department of Veterans Affairs", "25", "Benefits Programs", "0102", "Compensation and pensions", "36", "036", "701", "Income security for veterans", "Mandatory", series(190000000)],
        ["029", "Department of Veterans Affairs", "25", "Benefits Programs", "0139", "Burial benefits", "", "", "701", "Income security for veterans", "Mandatory", series(386000)],
        ["184", "International Assistance Programs", "10", "Multilateral Assistance", "0082", "Contribution to the African Development Bank", "", "", "151", "International development", "Discretionary", series(0)],
        ["184", "International Assistance Programs", "10", "Multilateral Assistance", "0082", "Contribution to the African Development Bank", "20", "020", "151", "International development", "Discretionary", series(252000)],
        ["999", "Allowances", "00", "Allowances", "9034", "Adjustment to Certain Accounts", "99", "099", "920", "Allowances", "Discretionary", series(-8000000, 2027)],
        ["024", "Department of Energy", "05", "Office of Science", "2399", "New Energy Program", "89", "089", "271", "Energy supply", "Discretionary", series(500000, 2027)],
        ["024", "Department of Energy", "05", "Office of Science", "0101", "Old dormant program", "89", "089", "271", "Energy supply", "Discretionary", series(5, 1980, 1990)],
    ]
    for g, extra in ((1, ["On- or Off- Budget"]), (2, ["Grant/non-grant split", "On- or Off- Budget"])):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(base + extra + (yrs if g == 1 else ["1962"] + [str(x) for x in range(1963, 1976)] + yrs))
        pad = ["On-budget"] if g == 1 else ["Nongrant", "On-budget"]
        for r in omb_rows:
            ws.append(r[:-1] + pad + (r[-1] if g == 1 else [3] * 14 + r[-1]))
        wb.save(RAW / "omb" / f"BUDGET-{y}-DB-{g}.xlsx")
    r1h = ["Account", "Account Title", "Organization", "Budget Activity", "Budget Activity Title", "Line Number",
           "PE/BLI", "Program Element/Budget Line Item (BLI) Title", "Include In TOA", "FY 2025 Actuals",
           "FY 2025 Reconciliation", "FY 2025 Total", "FY 2026 Discretionary Enacted", "FY 2026 PL 119-21 Spend Plan",
           "FY 2026 Total", "FY 2027 Discretionary Request", "FY 2027 Mandatory Request", "FY 2027 Total", "Classification"]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Exhibit R-1"
    ws.append([None] * 6 + ["Total of Displayed Rows"])
    ws.append(r1h)
    ws.append(["3600F", "Research, Development, Test and Evaluation, Air Force", "F", "07", "Operational systems development",
               "200", "0207142F", "F-35 C2D2", "Y", 900000, None, 900000, 1000000, None, 1000000, 1100000, None, 1100000, "U"])
    ws.append(["3600F", "Research, Development, Test and Evaluation, Air Force", "F", "05", "System development and demonstration",
               "92", "0604288F", "Survivable Airborne Operations Center (SAOC)", "Y", 10, None, 10, 20, None, 20, 30, None, 30, "U"])
    ws.append(["3600F", "Research, Development, Test and Evaluation, Air Force", "F", "04", "Advanced component development",
               "51", "0604288F", "Survivable Airborne Operations Center (SAOC)", "Y", 1, None, 1, 2, None, 2, 3, None, 3, "U"])
    ws.append(["0400D", "Research, Development, Test and Evaluation, Defense-Wide", "D", "04", "Advanced component development",
               "100", "0604250D8Z", "Hypersonic defense", "Y", 300000, None, 300000, 350000, 50000, 400000, 450000, 100000, 550000, "U"])
    ws.append(["0130D", "Defense Health Program", "DHA", "02", "Applied Research", "5", "0602115DHA", "Applied Biomedical Technology",
               "Y", 187036, None, 187036, 228841, None, 228841, 183565, None, 183565, "U"])
    ws.append(["0400D", "Research, Development, Test and Evaluation, Defense-Wide", "D", "07", "Operational systems development",
               "300", "0999999D8Z", "Undistributed placeholder", "Y", 0, None, 0, 0, None, 0, 0, None, 0, "U"])
    wb.save(RAW / "dod" / f"FY{y}_r1.xlsx")
    o1h = ["Account", "Account Title", "Organization", "Budget Activity", "Budget Activity Title", "Line Number", "AG/BSA",
           "AG/Budget SubActivity (BSA) Title", "SAG/BLI", "SAG/Budget Line Item (BLI) Title", "FY 2025 Actuals",
           "FY 2025 Reconciliation", "FY 2025 Total", "FY 2026 Discretionary Enacted", "FY 2026 PL 119-21 Spend Plan",
           "FY 2026 Total", "FY 2027 Discretionary Request", "FY 2027 Mandatory Request", "FY 2027 Total", "Classification"]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Exhibit O-1"
    ws.append(o1h)
    ws.append(["0130D", "Defense Health Program", "DHA", "02", "Research, Development, Test, and Evaluation", "0602", "", "",
               "0602", "R&D Exploratry Development", 187036, None, 187036, 228841, None, 228841, 183565, None, 183565, "U"])
    ws.append(["0130D", "Defense Health Program", "DHA", "01", "Operation and Maintenance", "1", "", "",
               "1", "In-House Care", 10294476, None, 10294476, 11435135, None, 11435135, 10863317, None, 10863317, "U"])
    wb.save(RAW / "dod" / f"FY{y}_o1.xlsx")
    p1h = ["Account", "Account Title", "Organization", "Budget Activity", "Budget Activity Title", "Line Number", "BSA",
           "Budget SubActivity (BSA) Title", "Budget Line Item", "Budget Line Item (BLI) Title", "Cost Type",
           "Cost Type Title", "Add/Non-Add", "FY 2025 Actuals Quantity", "FY 2025 Actuals Amount",
           "FY 2025 Total Quantity", "FY 2025 Total Amount", "FY 2026 Discretionary Enacted Quantity",
           "FY 2026 Discretionary Enacted Amount", "FY2026 PL119-21 Spend Plan Amount", "FY 2026 Total Quantity", "FY 2026 Total Amount",
           "FY 2027 Discretionary Request Quantity", "FY 2027 Discretionary Request Amount", "FY 2027 Mandatory Amount",
           "FY 2027 Total Quantity", "FY 2027 Total Amount", "Classification"]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Exhibit P-1"
    ws.append([None] * 10 + ["Total of Displayed Rows"] + [None] * 5 + [5000100, None, 4500100, 0, None, 4500100, None, 3500100, 400000, None, 3900100])
    ws.append(p1h)
    ws.append(["3010F", "Aircraft Procurement, Air Force", "F", "01", "Combat Aircraft", "1", "10", "Tactical Forces",
               "F035A0", "F-35", "A", "Weapon System Cost", "Add", 48, 4500000, 48, 4500000, 42, 4200000, 0, 42, 4200000,
               24, 3500000, 0, 24, 3500000, "U"])
    ws.append(["3010F", "Aircraft Procurement, Air Force", "F", "01", "Combat Aircraft", "1", "10", "Tactical Forces",
               "F035A0", "F-35", "B", "Advance Procurement", "Non-Add", None, 100, None, 100, None, 100, 0, None, 100,
               None, 100, 0, None, 100, "U"])
    ws.append(["3010F", "Aircraft Procurement, Air Force", "F", "01", "Combat Aircraft", "1", "10", "Tactical Forces",
               "F035A0", "F-35", "C", "Advance Procurement (CY)", "Add", None, 500000, None, 500000, None, 300000, 0, None,
               300000, None, 0, 400000, None, 400000, "U"])
    wb.save(RAW / "dod" / f"FY{y}_p1.xlsx")
    rfh = ["Account", "Account Title", "Organization", "Budget Activity", "Budget Activity Title", "Line Number",
           "Budget Line Item", "Budget Line Item (BLI) Title", "FY 2025 Actuals", "FY 2025 Total", "FY 2026 Discretionary Enacted",
           "FY 2026 Mandatory Enacted", "FY 2026 Total", "FY 2027 Discretionary Request", "FY 2027 Reconciliation Request", "FY 2027 Total"]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(rfh)
    ws.append(["493005D", "Working Capital Fund, Defense-Wide", "DLA", "01", "Supply", "1", "WC01", "Working Capital Fund, DLA",
               1000, 1000, 2000, 500, 2500, 3000, 700, 3700])
    wb.save(RAW / "dod" / f"FY{y}_rf1.xlsx")
    c1h = ["Account", "Account Title", "Budget Activity", "Budget Activity Title", "Organization", "State Country",
           "State Country Title", "Fiscal Year", "Facility Category Title", "Location Title", "Construction Project",
           "Construction Project Title", "Classification", "FY2027 Authorization Amount", "FY2027 Appropriation Amount",
           "FY2027 Total Obligation Authority"]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "FY 2026"
    ws.append(c1h)
    ws.append(["0720A", "Family Housing Construction, Army", "01", "New Construction", "A", "BE", "Belgium", "2026",
               "Family Housing", "Chievres AB", "1", "Old project", "U", 1, 1, 1])
    ws2 = wb.create_sheet("FY 2027")
    ws2.append([None] * 9 + ["Total of Displayed Rows"])
    ws2.append(c1h)
    ws2.append(["2050A", "Military Construction, Army", "01", "Major Construction", "A", "GY", "Germany", "2027",
                "Training", "Grafenwoehr", "09324100", "Range control facility", "U", 60000, 60000, 60000])
    ws2.append(["0810A", "Environmental Restoration, Army", "01", "Restoration", "A", "US", "United States", "2027",
                "Other", "Various", "ER001", "Environmental restoration projects", "U", 5000, 5000, 5000])
    wb.save(RAW / "dod" / f"FY{y}_c1.xlsx")
    write_source("dod", {"year": y, "host": DOD_HOSTS[0], "exhibits": ["r1", "o1", "p1", "c1", "rf1"],
                         "via": {"r1": "live", "o1": "live", "p1": "archive", "c1": "live", "rf1": "seed"},
                         "as_of": {}, "missing": ["m1"]})
    ok = build(y, y, [], DOD_HOSTS[0], selftest=True)
    idx = json.loads((OUT / "index.json").read_text())
    om, dd = idx["omb"], idx["dod"]
    F = {f: i for i, f in enumerate(om["fields"])}
    D = {f: i for i, f in enumerate(dd["fields"])}
    by_name = {r[F["account"]]: r for r in om["rows"]}
    yi = om["years"].index(2025)
    lines = {r[D["title"]]: r for r in dd["rows"]}
    acsv = list(csv.reader(io.TextIOWrapper(gzip.open(OUT / "budget_accounts.csv.gz"), encoding="utf-8")))
    dcsv = list(csv.DictReader(io.TextIOWrapper(gzip.open(OUT / "defense_lines.csv.gz"), encoding="utf-8")))
    ahdr = acsv[0]
    t = lambda title, yi_, part: lines[title][D["amounts"]][yi_][SPLIT_PARTS.index(part)]  # noqa: E731
    tests = {
        "report passed": ok,
        "receipt accounts kept in the index, typed 'receipt', without a link":
            by_name["Federal Contributions, FSMI Fund"][F["account_type"]] == "receipt"
            and by_name["Federal Contributions, FSMI Fund"][F["linkable"]] == 0,
        "OMB 'Receipts, ...' line typed as receipt": by_name["Receipts, Central fiscal operations"][F["account_type"]] == "receipt",
        "Defense Working Capital Fund 493005 is an expenditure account linked as 097-4930":
            by_name["Working Capital Fund, Defense-wide"][F["account_type"]] == "expenditure"
            and by_name["Working Capital Fund, Defense-wide"][F["federal_account"]] == "097-4930",
        "first non-blank Treasury code used (African Development Bank -> 020-0082)":
            by_name["Contribution to the African Development Bank"][F["federal_account"]] == "020-0082",
        "Treasury code inferred when blank on every row (Burial benefits -> 036-0139, not linked)":
            by_name["Burial benefits"][F["federal_account"]] == "036-0139" and by_name["Burial benefits"][F["tac_source"]] == "inferred"
            and by_name["Burial benefits"][F["linkable"]] == 0,
        "allowances typed and not linked": by_name["Adjustment to Certain Accounts"][F["account_type"]] == "allowance"
            and by_name["Adjustment to Certain Accounts"][F["linkable"]] == 0,
        "account with no actuals typed 'proposed'": by_name["New Energy Program"][F["account_type"]] == "proposed",
        "99xx presentation account not linked": by_name["National Institutes of Health"][F["linkable"]] == 0,
        "ordinary account linked": by_name["Aircraft Procurement, Air Force"][F["linkable"]] == 1,
        "intragovernmental payment tagged": "075-8004" in by_name["Payments to Health Care Trust Funds"][F["intragov"]],
        "rows of one account summed across BEA categories": by_name["Grants to States for Medicaid"][F["ba"]][yi] == 601000000,
        "mandatory part kept for mixed accounts": by_name["Grants to States for Medicaid"][F["ba_mandatory"]][yi] == 600000000,
        "last active year recorded": by_name["Aircraft Procurement, Air Force"][F["last_active_year"]] == 2031,
        "dormant accounts (nothing since 2000) stay out of the index, in the CSV": "Old dormant program" not in by_name
            and any(r[4] == "Old dormant program" for r in acsv[1:]),
        "federal account code built": by_name["Aircraft Procurement, Air Force"][F["federal_account"]] == "057-3010",
        "years trimmed to 2000+": om["years"][0] == 2000 and om["years"][-1] == 2031,
        "CSV: budget authority blank (not 0) before 1976, outlays filled":
            acsv[[r[17] for r in acsv].index("budget authority")][ahdr.index("1970")] == ""
            and acsv[[r[17] for r in acsv].index("outlays")][ahdr.index("1970")] not in ("", "0"),
        "CSV carries agency/bureau/account codes": ahdr[:6] == ["agency", "agency_code", "bureau", "bureau_code", "account", "account_code"],
        "net totals by agency and function (receipts included)": om["totals_by_function"]["570"]["ba"][yi] == 500000 - 90000000,
        "reconciliation: official outlays = all index rows":
            idx["reconciliation"]["omb"]["outlays_official_total"] == idx["reconciliation"]["omb"]["outlays_all_index_rows"],
        "defense key columns labelled": dd["columns"] == ["FY2025 actual", "FY2026 enacted", "FY2027 request"],
        "non-add rows dropped": sum(r[D["title"]] == "F-35" for r in dd["rows"]) == 1,
        "P-1 cost types summed, amounts not quantities": [t("F-35", i, "total") for i in range(3)] == [5000000, 4500000, 3900000],
        "P-1 request split: discretionary 3.5B + mandatory 0.4B": t("F-35", 2, "disc") == 3500000 and t("F-35", 2, "mand") == 400000,
        "P-1 quantities kept": lines["F-35"][D["quantities"]] == [48, 42, 24],
        "P-1 cost types in the CSV": next(r for r in dcsv if r["title"] == "F-35")["FY 2027 advance procurement"] == "400000",
        "column spellings normalised (PL119-21 -> PL 119-21)": "FY 2026 PL 119-21 Spend Plan" in dd["source_columns"]["P-1"],
        "R-1 split: total, discretionary, mandatory, spend plan": lines["Hypersonic defense"][D["amounts"]][1] == [400000, 350000, None, 50000]
            and lines["Hypersonic defense"][D["amounts"]][2] == [550000, 450000, 100000, None],
        "RF-1 mandatory enacted and reconciliation request are 'mandatory'": t("Working Capital Fund, DLA", 1, "mand") == 500
            and t("Working Capital Fund, DLA", 2, "mand") == 700,
        "C-1: null (not 0) for years the exhibit does not report, no invented split":
            next(r for r in dd["rows"] if "Grafenwoehr" in r[D["title"]])[D["amounts"]] == [[None] * 4, [None] * 4, [60000, None, None, None]],
        "C-1 request-year sheet only, with location": any("Grafenwoehr" in x for x in lines) and not any("Old project" in x for x in lines),
        "DoD account mapped to federal account": lines["F-35"][D["federal_account"]] == "057-3010" and lines["F-35 C2D2"][D["federal_account"]] == "057-3600",
        "crosswalk: 0810A -> 097-0810, 493005D -> 097-4930":
            next(r for r in dd["rows"] if "Environmental restoration" in r[D["title"]])[D["federal_account"]] == "097-0810"
            and lines["Working Capital Fund, DLA"][D["federal_account"]] == "097-4930",
        "R-1 copy of an O-1 research activity flagged memo": lines["Applied Biomedical Technology"][D["memo"]] != ""
            and lines["F-35 C2D2"][D["memo"]] == "",
        "all-zero placeholder lines dropped from the index, flagged in the CSV": "Undistributed placeholder" not in lines
            and next(r for r in dcsv if r["title"] == "Undistributed placeholder")["all_zero"] == "1",
        "same program in two budget activities stays two lines": sum(r[D["title"]].startswith("Survivable") for r in dd["rows"]) == 2,
        "source channels recorded": idx["sources"]["dod"]["via"]["p1"] == "archive" and idx["sources"]["omb"]["channel"] == "seed",
        "CSV downloads written": (OUT / "budget_accounts.csv.gz").stat().st_size > 100 and (OUT / "defense_lines.csv.gz").exists(),
    }
    # FS-1: a run without defense exhibits keeps the published defense block (marked stale) ...
    shutil.copy(OUT / "index.json", tmp / "published.json")
    PREVIOUS = tmp / "published.json"
    for f in (RAW / "dod").glob("*.xlsx"):
        f.unlink()
    ok_stale = build(y, None, ["DoD budget exhibits"], DOD_HOSTS[0], selftest=True)
    idx2 = json.loads((OUT / "index.json").read_text())
    tests["defense block kept and marked stale when a run cannot fetch it"] = ok_stale and idx2["dod"]["stale"] is True \
        and len(idx2["dod"]["rows"]) == len(dd["rows"])
    # ... and with no published block to fall back on, the build fails instead of publishing without it
    PREVIOUS = tmp / "none.json"
    tests["build fails when the defense lines are missing and nothing was published before"] = \
        not build(y, None, ["DoD budget exhibits"], DOD_HOSTS[0], selftest=True)
    print("\nSELF-TEST")
    for k, v in tests.items():
        print(f"  [{'ok' if v else 'FAIL'}] {k}")
    good = all(tests.values())
    print("SELF-TEST PASSED" if good else "SELF-TEST FAILED")
    keep = os.environ.get("BUDGET_SELFTEST_KEEP")
    if keep:
        shutil.copytree(OUT, keep, dirs_exist_ok=True)
    shutil.rmtree(tmp, ignore_errors=True)
    sys.exit(0 if good else 1)


if __name__ == "__main__":
    main()
