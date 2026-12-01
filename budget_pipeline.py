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
        RF-1 revolving funds; actuals, enacted and requested amounts per program line

One command:  ./run.sh            (venv + deps + download + build + validate)
Self-test:    ./run.sh --selftest (offline, synthetic data)
Output:       results/index.json (what the site loads), budget_accounts.csv.gz, defense_lines.csv.gz,
              REPORT.md, stats.json
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("BUDGET_DATA_DIR") or (ROOT / "data"))
RAW = DATA / "raw"
OUT = Path(os.environ.get("BUDGET_OUTPUT_DIR") or (ROOT / "output"))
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
# DoD account suffix -> Treasury agency code (for USAspending federal-account links)
DOD_ORG = {"A": "021", "N": "017", "M": "017", "F": "057", "S": "057", "D": "097"}
FIRST_YEAR = 2000      # history kept in the index (the CSV keeps every year)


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


def fetch(s, url, dest: Path, min_bytes=5000) -> bool:
    try:
        r = s.get(url, timeout=180)
        if r.status_code != 200 or len(r.content) < min_bytes or r.content[:2] != b"PK":
            log(f"  {r.status_code} {len(r.content):,} bytes: {url}")
            return False
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(r.content)
        return True
    except Exception as e:  # noqa: BLE001
        log(f"  failed {url}: {type(e).__name__}: {e}"[:200])
        return False


def budget_years(today=None):
    """Budget years to try, newest first (the President's budget for FY N comes out in early N-1)."""
    t = today or dt.date.today()
    fy = t.year + (1 if t.month >= 10 else 0)
    return [fy + 1, fy, fy - 1, fy - 2]


# --------------------------------------------------------------------------------------
# Stages: download
# --------------------------------------------------------------------------------------
def stage_omb(s):
    d = RAW / "omb"
    for y in budget_years():
        ok = all(fetch(s, OMB_XLSX.format(y=y, g=g), d / f"BUDGET-{y}-DB-{g}.xlsx", 100_000) for g in (1, 2))
        if ok:
            log(f"omb: budget FY{y} database downloaded")
            for f in d.glob("BUDGET-*-DB-*.xlsx"):
                if not f.name.startswith(f"BUDGET-{y}-"):
                    f.unlink()
            return y
    cached = sorted(d.glob("BUDGET-*-DB-1.xlsx")) if d.exists() else []
    if cached:
        y = int(re.search(r"BUDGET-(\d{4})", cached[-1].name).group(1))
        log(f"omb: WARNING download failed; using cached FY{y}")
        return y
    return seed("omb", d, r"BUDGET-(\d{4})-DB-\d\.xlsx")


def stage_dod(s):
    """Each exhibit separately: comptroller site (both domains), then the Internet Archive.
    A year is used if at least 4 of the 6 exhibits are found; missing ones are reported, never
    replaced by a stale file from an earlier run."""
    d = RAW / "dod"
    d.mkdir(parents=True, exist_ok=True)
    for y in budget_years():
        got, via = [], {}
        for e in EXHIBITS:
            dest = d / f"FY{y}_{e}.xlsx"
            dest.unlink(missing_ok=True)
            for h in DOD_HOSTS:
                if fetch(s, h + DOD_XLSX.format(y=y, e=e), dest, 5000):
                    got.append(e); via[e] = h
                    break
                time.sleep(1)
        missing = [e for e in EXHIBITS if e not in got]
        if missing and (got or y <= budget_years()[1]):
            for e in wayback_exhibits(s, y, d, only=missing):
                got.append(e); via[e] = "web.archive.org"
        if len(got) >= 4:
            missing = [e for e in EXHIBITS if e not in got]
            log(f"dod: FY{y} exhibits: " + ", ".join(f"{e} ({via[e]})" for e in EXHIBITS if e in got)
                + (f"; MISSING: {', '.join(missing)}" if missing else ""))
            (d / "SOURCE").write_text(json.dumps({"year": y, "host": DOD_HOSTS[0], "exhibits": got,
                                                  "via": via, "missing": missing}))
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
    """Latest archived copy of each exhibit; if the year is archived but some exhibits are not,
    ask the Archive to capture them (Save Page Now) and try again."""
    got, missing = [], []
    for e in (only or list(EXHIBITS)):
        hit = None
        for h in DOD_HOSTS:
            hit = wayback_latest(s, h + DOD_XLSX.format(y=y, e=e))
            if hit:
                break
        if hit and fetch(s, WAYBACK_GET.format(ts=hit[0], url=hit[1]), d / f"FY{y}_{e}.xlsx", 5000):
            got.append(e)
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
                got.append(e)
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
    for f in files:
        if str(y) in f.name:
            shutil.copy2(f, d / f.name)
    if kind == "dod":
        (d / "SOURCE").write_text(json.dumps({"year": y, "host": DOD_HOSTS[0], "exhibits": [], "seed": True}))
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


def load_omb(year):
    """-> list of accounts with BA and outlays by year (thousands of dollars)."""
    d = RAW / "omb"
    acc = {}
    years_all = set()
    for g, kind in ((1, "ba"), (2, "outlays")):
        wb, rows = rows_of(d / f"BUDGET-{year}-DB-{g}.xlsx")
        hi = next(i for i, r in enumerate(rows[:10]) if any(str(v or "").strip().lower() == "account name" for v in r))
        hdr = [str(v or "").strip() for v in rows[hi]]
        ix = {h.lower(): i for i, h in enumerate(hdr)}
        ycols = [(int(h), i) for i, h in enumerate(hdr) if re.fullmatch(r"(19|20)\d\d", h)]
        years_all.update(y for y, _ in ycols)

        def g_(r, name):
            i = ix.get(name.lower())
            return "" if i is None or i >= len(r) or r[i] is None else str(r[i]).strip()
        for r in rows[hi + 1:]:
            if not any(r):
                continue
            tac = g_(r, "Treasury Agency Code")
            code = g_(r, "Account Code")
            name = g_(r, "Account Name")
            key = (g_(r, "Agency Code"), g_(r, "Bureau Code"), code, name)
            a = acc.setdefault(key, {
                "agency": g_(r, "Agency Name"), "bureau": g_(r, "Bureau Name"), "account": name,
                "account_code": code, "federal_account": f"{tac.zfill(3)}-{code}" if tac and code else "",
                "subfunctions": set(), "bea": set(), "ba": {}, "outlays": {}})
            a["subfunctions"].add(f"{g_(r, 'Subfunction Code')} {g_(r, 'Subfunction Title')}".strip())
            a["bea"].add(g_(r, "BEA Category"))
            for y, i in ycols:
                v = num(r[i]) if i < len(r) else 0.0
                if v:
                    a[kind][y] = a[kind].get(y, 0.0) + v
        wb.close()
    out = []
    for a in acc.values():
        if not a["ba"] and not a["outlays"]:
            continue
        a["subfunctions"] = "|".join(sorted(x for x in a["subfunctions"] if x))
        a["bea"] = "|".join(sorted(x for x in a["bea"] if x))
        # receipt and transfer accounts (6-digit codes such as 075-800410: trust-fund interest, premiums,
        # negative subsidies) are not spending programs and have no USAspending account page
        a["receipts_line"] = (a["account"].lower().startswith("receipts") or not a["federal_account"]
                              or not re.fullmatch(r"\d{4}", a["account_code"]))
        out.append(a)
    log(f"omb: {len(out):,} accounts, years {min(years_all)}-{max(years_all)}")
    return out, sorted(years_all)


# --------------------------------------------------------------------------------------
# Build: DoD program lines
# --------------------------------------------------------------------------------------
def fed_account_from_dod(acct):
    m = re.match(r"^(\d{4})\d{0,2}([A-Z])$", str(acct or "").strip())
    if not m:
        return ""
    org = DOD_ORG.get(m.group(2))
    return f"{org}-{m.group(1)}" if org else ""


def load_dod(year):
    d = RAW / "dod"
    lines, cols_seen, ex_kc = [], [], {}
    for e, label in EXHIBITS.items():
        f = d / f"FY{year}_{e}.xlsx"
        if not f.exists():
            continue
        import openpyxl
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
            i_org, i_ba = col(r"^organization"), col(r"budget activity title")
            i_line = col(r"^line number", r"construction project$")
            i_id = col(r"^pe/bli", r"^budget line item$", r"^sag/bli", r"^bsa$", r"^construction project$")
            i_title = col(r"program element.*title", r"\(bli\) title", r"sag/budget line item", r"budget subactivity.*title",
                          r"construction project title")
            i_sub = col(r"budget subactivity \(bsa\) title", r"ag/budget subactivity")
            i_loc = col(r"location title")
            i_ctry = col(r"state country title")
            i_add = col(r"add/non-add")
            i_cls = col(r"^classification")
            amt = [(h, i) for i, h in enumerate(hdr) if re.match(r"fy ?20\d\d", h.lower()) and "quantity" not in h.lower()]
            amt = [(re.sub(r"\s+Amount$", "", h).replace("FY2", "FY 2").replace("  ", " "), i) for h, i in amt]
            for h, _ in amt:
                if h not in cols_seen:
                    cols_seen.append(h)
            # headline columns are chosen per exhibit: C-1 calls its total "Total Obligation Authority"
            ex_kc[e.upper().replace("1", "-1")] = key_cols([h for h, _ in amt], year)
            for r in rows[hi + 1:]:
                if not r or not str(r[i_acct] or "").strip() or str(r[i_acct]).strip() == "Account":
                    continue
                if i_add is not None and str(r[i_add] or "").strip().lower() == "non-add":
                    continue
                val = lambda i: "" if i is None or i >= len(r) or r[i] is None else str(r[i]).strip()  # noqa: E731
                title = val(i_title)
                if e == "c1":
                    title = " — ".join(x for x in (val(i_title), val(i_loc), val(i_ctry)) if x)
                lines.append({
                    "exhibit": e.upper().replace("1", "-1"), "exhibit_title": label,
                    "account": val(i_acct), "account_title": val(i_atitle), "organization": val(i_org),
                    "budget_activity": val(i_ba), "subactivity": val(i_sub), "line_number": val(i_line),
                    "line_id": val(i_id), "title": title, "classification": val(i_cls),
                    "federal_account": fed_account_from_dod(val(i_acct)),
                    "amounts": {h: num(r[i]) for h, i in amt if i < len(r)},
                })
        wb.close()
        log(f"dod: {e.upper()} {len(lines) - n0:,} rows")
    # one line per program: P-1 splits a budget line into cost types (weapon system cost, advance
    # procurement, less prior-year AP ...); sum them, as the official totals do
    merged = {}
    for l in lines:
        k = (l["exhibit"], l["account"], l["organization"], l["budget_activity"], l["line_id"], l["title"])
        m = merged.get(k)
        if m is None:
            merged[k] = l
            l["n_parts"] = 1
        else:
            m["n_parts"] += 1
            for c, v in l["amounts"].items():
                m["amounts"][c] = m["amounts"].get(c, 0) + v
    lines = list(merged.values())
    log(f"dod: {len(lines):,} program lines after combining cost types")
    return lines, cols_seen, ex_kc


def key_cols(cols, year):
    """Pick the headline columns: actuals (year-2), enacted (year-1), request (year) — the 'Total' ones."""
    def pick(y, *words):
        for w in words:
            for c in cols:
                if c.startswith(f"FY {y}") and w in c.lower():
                    return c
        return None
    picked = [(f"FY{year - 2} actual", pick(year - 2, "total", "actual")),
              (f"FY{year - 1} enacted", pick(year - 1, "total", "enacted")),
              (f"FY{year} request", pick(year, "total", "request"))]
    return picked   # (label, source column or None) — always three, so every exhibit lines up


def headline(l, ex_kc):
    return [round(l["amounts"].get(c, 0)) if c else 0 for _, c in ex_kc.get(l["exhibit"], [])] or [0, 0, 0]


# --------------------------------------------------------------------------------------
# Output + validation
# --------------------------------------------------------------------------------------
def write_outputs(accounts, years, omb_year, lines, dod_cols, dod_year, missing, dod_host, ex_kc=None):
    ex_kc = ex_kc or {}
    OUT.mkdir(parents=True, exist_ok=True)
    idx_years = [y for y in years if y >= FIRST_YEAR]
    built = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M")
    accounts.sort(key=lambda a: -abs(a["ba"].get(omb_year, 0) or a["outlays"].get(omb_year, 0)))
    idx = {
        "built_utc": built,
        "omb": None, "dod": None,
    }
    if accounts:
        idx["omb"] = {
            "budget": omb_year, "years": idx_years, "actual_through": omb_year - 2, "estimate_year": omb_year - 1,
            "units": "thousands of dollars", "source": OMB_PAGE.format(y=omb_year),
            "fields": ["agency", "bureau", "account", "federal_account", "subfunctions", "bea", "ba", "outlays"],
            "rows": [[a["agency"], a["bureau"], a["account"], a["federal_account"], a["subfunctions"], a["bea"],
                      [round(a["ba"].get(y, 0)) for y in idx_years], [round(a["outlays"].get(y, 0)) for y in idx_years]]
                     for a in accounts if not a["receipts_line"]
                     and any(a["ba"].get(y) or a["outlays"].get(y) for y in idx_years)],   # skip accounts dormant since 2000
        }
    if lines:
        labels = [lbl for lbl, _ in key_cols([], dod_year)]
        idx["dod"] = {
            "budget": dod_year, "units": "thousands of dollars", "columns": labels,
            "source_columns": {e: [c for _, c in kc] for e, kc in ex_kc.items()}, "source": DOD_PAGE.format(h=dod_host, y=dod_year),
            "fields": ["exhibit", "account", "account_title", "organization", "budget_activity", "line_id", "title",
                       "federal_account", "amounts"],
            "rows": [[l["exhibit"], l["account"], l["account_title"], l["organization"], l["budget_activity"],
                      l["line_id"], l["title"], l["federal_account"], headline(l, ex_kc)]
                     for l in lines],
        }
    (OUT / "index.json").write_text(json.dumps(idx, separators=(",", ":")))

    with gzip.open(OUT / "budget_accounts.csv.gz", "wt", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["agency", "bureau", "account", "federal_account", "account_type", "subfunctions", "bea_category", "measure"]
                   + [str(y) for y in years])
        for a in accounts:
            for m in ("ba", "outlays"):
                w.writerow([a["agency"], a["bureau"], a["account"], a["federal_account"],
                            "receipt/transfer" if a["receipts_line"] else "expenditure", a["subfunctions"], a["bea"],
                            "budget authority" if m == "ba" else "outlays"] + [round(a[m].get(y, 0)) for y in years])
    with gzip.open(OUT / "defense_lines.csv.gz", "wt", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["exhibit", "account", "account_title", "organization", "budget_activity", "subactivity",
                    "line_number", "line_id", "title", "classification", "federal_account"] + dod_cols)
        for l in lines:
            w.writerow([l[k] for k in ("exhibit", "account", "account_title", "organization", "budget_activity",
                                       "subactivity", "line_number", "line_id", "title", "classification",
                                       "federal_account")] + [round(l["amounts"].get(c, 0)) for c in dod_cols])

    ba = lambda y: sum(a["ba"].get(y, 0) for a in accounts) * 1000  # noqa: E731
    out_ = lambda y: sum(a["outlays"].get(y, 0) for a in accounts) * 1000  # noqa: E731
    stats = {
        "built_utc": built, "sources_missing_this_run": ", ".join(missing) or "none",
        "omb_budget_year": omb_year, "omb_accounts": len(accounts),
        "omb_accounts_in_index": len(idx["omb"]["rows"]) if idx["omb"] else 0,
        f"total_outlays_fy{omb_year - 2}_usd": round(out_(omb_year - 2)) if accounts else 0,
        f"total_budget_authority_fy{omb_year - 2}_usd": round(ba(omb_year - 2)) if accounts else 0,
        f"total_outlays_fy{omb_year}_requested_usd": round(out_(omb_year)) if accounts else 0,
        "dod_budget_year": dod_year, "dod_lines": len(lines),
        "dod_exhibits_missing": ", ".join(json.loads((RAW / "dod" / "SOURCE").read_text()).get("missing", []))
                                if (RAW / "dod" / "SOURCE").exists() else "",
        "omb_index_nonstandard_account_codes": sum(1 for r in (idx["omb"] or {}).get("rows", [])
                                                   if not re.fullmatch(r"\d{3}-\d{4}", r[3])),
        "dod_lines_by_exhibit": {e: sum(l["exhibit"] == e for l in lines) for e in sorted({l["exhibit"] for l in lines})},
        "dod_request_total_usd": round(sum(headline(l, ex_kc)[-1] for l in lines) * 1000) if lines else 0,
        "dod_request_by_exhibit_usd": {e: round(sum(headline(l, ex_kc)[-1] for l in lines if l["exhibit"] == e) * 1000)
                                       for e in sorted({l["exhibit"] for l in lines})},
        "omb_index_rows_without_any_amount": sum(1 for r in (idx["omb"] or {}).get("rows", []) if not any(r[6]) and not any(r[7])),
        "index_bytes": (OUT / "index.json").stat().st_size,
    }
    return stats


def validate(stats, selftest=False):
    y = stats["omb_budget_year"]
    outl = stats.get(f"total_outlays_fy{y - 2}_usd", 0) if y else 0
    checks = {
        "OMB budget database loaded": bool(y) and stats["omb_accounts"] >= (3 if selftest else 1500),
        "total outlays in a plausible range ($3T-$15T)": selftest or 3e12 <= outl <= 15e12,
        # defense lines are checked when present; if the Pentagon refuses every download and no seed copy
        # exists, the build still publishes the accounts and the report says the defense lines are missing
        "defense program lines plausible (or reported missing)": stats["dod_lines"] == 0 and not selftest
            or stats["dod_lines"] >= (3 if selftest else 1500),
        "defense request total plausible ($300B-$2T)": selftest or stats["dod_lines"] == 0
            or 3e11 <= stats["dod_request_total_usd"] <= 2e12,
        "index small enough for phones (< 8 MB)": stats["index_bytes"] < 8e6,
        # every exhibit that loaded must carry money in its request column (catches a column-name change,
        # like C-1 calling its total "Total Obligation Authority")
        "every defense exhibit has a non-zero request": all(v > 0 for v in stats["dod_request_by_exhibit_usd"].values()),
        "no all-zero accounts in the index": stats["omb_index_rows_without_any_amount"] == 0,
        "every indexed account has a linkable federal account code": stats["omb_index_nonstandard_account_codes"] == 0,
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
            v = f"${v / 1e12:,.3f}T" if v >= 1e12 else f"${v / 1e9:,.1f}B"
        lines.append(f"| {k.replace('_', ' ')} | {v} |")
    if stats.get("dod_exhibits_missing") or stats.get("sources_missing_this_run", "none") != "none":
        lines += ["", "## Warnings"]
        if stats.get("dod_exhibits_missing"):
            lines.append(f"- Defense exhibits not available this run: {stats['dod_exhibits_missing']} (their lines are absent)")
        if stats.get("sources_missing_this_run", "none") != "none":
            lines.append(f"- Sources missing this run: {stats['sources_missing_this_run']}")
    lines += ["", "## Validation"] + [f"- [{'x' if v else ' '}] {k}" for k, v in checks.items()] + ["", "PASSED" if ok else "FAILED"]
    (OUT / "REPORT.md").write_text("\n".join(lines) + "\n")
    (OUT / "stats.json").write_text(json.dumps(stats, indent=2))
    print((OUT / "REPORT.md").read_text())
    return ok


def build(omb_year, dod_year, missing, dod_host, selftest=False):
    accounts, years = load_omb(omb_year) if omb_year else ([], [])
    lines, cols, ex_kc = load_dod(dod_year) if dod_year else ([], [], {})
    stats = write_outputs(accounts, years, omb_year, lines, cols, dod_year, missing, dod_host, ex_kc)
    return write_report(stats, validate(stats, selftest))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--skip-omb", action="store_true")
    ap.add_argument("--skip-dod", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    s = session()
    missing = []
    omb = None if a.skip_omb else stage_omb(s)
    if omb is None:
        missing.append("OMB budget database")
    dod = None if a.skip_dod else stage_dod(s)
    if dod is None:
        missing.append("DoD budget exhibits")
    src = RAW / "dod" / "SOURCE"
    host = json.loads(src.read_text())["host"] if src.exists() else DOD_HOSTS[0]
    sys.exit(0 if build(omb, dod, missing, host) else 1)


# --------------------------------------------------------------------------------------
# Self-test: synthetic files with the real layouts (headers copied from the FY2027 releases)
# --------------------------------------------------------------------------------------
def selftest():
    global DATA, RAW, OUT
    import tempfile
    import openpyxl
    tmp = Path(tempfile.mkdtemp(prefix="budget_selftest_"))
    DATA, RAW, OUT = tmp / "data", tmp / "data" / "raw", tmp / "output"
    y = 2027
    (RAW / "omb").mkdir(parents=True)
    (RAW / "dod").mkdir(parents=True)
    yrs = ["1976", "TQ"] + [str(x) for x in range(1977, 2032)]
    base = ["Agency Code", "Agency Name", "Bureau Code", "Bureau Name", "Account Code", "Account Name",
            "Treasury Agency Code", "CGAC Agency Code", "Subfunction Code", "Subfunction Title", "BEA Category"]

    def series(v):
        return [0, 0] + [v if int(x) >= 2000 else 0 for x in yrs[2:]]
    for g, extra in ((1, ["On- or Off- Budget"]), (2, ["Grant/non-grant split", "On- or Off- Budget"])):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(base + extra + yrs)
        pad = ["On-budget"] if g == 1 else ["Nongrant", "On-budget"]
        ws.append(["007", "Department of Defense--Military Programs", "15", "Procurement", "3010",
                   "Aircraft Procurement, Air Force", "57", "057", "051", "Department of Defense-Military",
                   "Discretionary"] + pad + series(20000000))
        ws.append(["009", "Department of Health and Human Services", "38", "Centers for Medicare and Medicaid Services",
                   "0512", "Grants to States for Medicaid", "75", "075", "551", "Health care services",
                   "Mandatory"] + pad + series(600000000))
        ws.append(["009", "Department of Health and Human Services", "38", "Centers for Medicare and Medicaid Services",
                   "0512", "Grants to States for Medicaid", "75", "075", "551", "Health care services",
                   "Discretionary"] + pad + series(1000000))
        ws.append(["001", "Legislative Branch", "00", "Legislative Branch", "", "Receipts, Central fiscal operations",
                   "", "", "803", "Central fiscal operations", "Mandatory"] + pad + series(-287))
        ws.append(["009", "Department of Health and Human Services", "38", "Centers for Medicare and Medicaid Services",
                   "800410", "Federal Contributions, FSMI Fund", "75", "075", "571", "Medicare", "Mandatory"] + pad + series(-90000000))
        ws.append(["015", "Department of Justice", "10", "FBI", "0200", "Salaries and Expenses, FBI", "15", "015",
                   "751", "Federal law enforcement", "Discretionary"] + pad + series(11000000))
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
    wb.save(RAW / "dod" / f"FY{y}_r1.xlsx")
    p1h = ["Account", "Account Title", "Organization", "Budget Activity", "Budget Activity Title", "Line Number", "BSA",
           "Budget SubActivity (BSA) Title", "Budget Line Item", "Budget Line Item (BLI) Title", "Cost Type",
           "Cost Type Title", "Add/Non-Add", "FY 2025 Actuals Quantity", "FY 2025 Actuals Amount",
           "FY 2025 Total Quantity", "FY 2025 Total Amount", "FY 2026 Discretionary Enacted Quantity",
           "FY 2026 Discretionary Enacted Amount", "FY 2026 Total Quantity", "FY 2026 Total Amount",
           "FY 2027 Discretionary Request Quantity", "FY 2027 Discretionary Request Amount", "FY 2027 Total Quantity",
           "FY 2027 Total Amount", "Classification"]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Exhibit P-1"
    ws.append([None] * 10 + ["Total of Displayed Rows"])
    ws.append(p1h)
    ws.append(["3010F", "Aircraft Procurement, Air Force", "F", "01", "Combat Aircraft", "1", "10", "Tactical Forces",
               "F035A0", "F-35", "A", "Weapon System Cost", "Add", 48, 4500000, 48, 4500000, 42, 4200000, 42, 4200000,
               24, 3500000, 24, 3500000, "U"])
    ws.append(["3010F", "Aircraft Procurement, Air Force", "F", "01", "Combat Aircraft", "1", "10", "Tactical Forces",
               "F035A0", "F-35", "B", "Advance Procurement", "Non-Add", None, 100, None, 100, None, 100, None, 100,
               None, 100, None, 100, "U"])
    ws.append(["3010F", "Aircraft Procurement, Air Force", "F", "01", "Combat Aircraft", "1", "10", "Tactical Forces",
               "F035A0", "F-35", "C", "Advance Procurement (CY)", "Add", None, 500000, None, 500000, None, 300000, None,
               300000, None, 400000, None, 400000, "U"])
    wb.save(RAW / "dod" / f"FY{y}_p1.xlsx")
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
    wb.save(RAW / "dod" / f"FY{y}_c1.xlsx")
    ok = build(y, y, [], DOD_HOSTS[0], selftest=True)
    idx = json.loads((OUT / "index.json").read_text())
    om, dd = idx["omb"], idx["dod"]
    by_name = {r[2]: r for r in om["rows"]}
    yi = om["years"].index(2025)
    lines = {r[6]: r for r in dd["rows"]}
    tests = {
        "report passed": ok,
        "receipts lines kept out of the index": not any(r[2].startswith("Receipts") for r in om["rows"]),
        "6-digit receipt/transfer accounts kept out of the index": not any(r[3] == "075-800410" for r in om["rows"]),
        "rows of one account summed across BEA categories": by_name["Grants to States for Medicaid"][6][yi] == 601000000,
        "federal account code built": by_name["Aircraft Procurement, Air Force"][3] == "057-3010",
        "years trimmed to 2000+": om["years"][0] == 2000 and om["years"][-1] == 2031,
        "defense key columns picked": dd["columns"] == ["FY2025 actual", "FY2026 enacted", "FY2027 request"],
        "non-add rows dropped": sum(r[6] == "F-35" for r in dd["rows"]) == 1,
        "P-1 cost types summed, amounts not quantities": lines["F-35"][8] == [5000000, 4500000, 3900000],
        "R-1 total columns used": lines["Hypersonic defense"][8] == [300000, 400000, 550000],
        "DoD account mapped to federal account": lines["F-35"][7] == "057-3010" and lines["F-35 C2D2"][7] == "057-3600",
        "C-1 request-year sheet only, with location": any("Grafenwoehr" in t for t in lines) and not any("Old project" in t for t in lines),
        "C-1 request uses Total Obligation Authority": next(r for r in dd["rows"] if "Grafenwoehr" in r[6])[8][-1] == 60000,
        "same program in two budget activities stays two lines": sum(r[6].startswith("Survivable") for r in dd["rows"]) == 2,
        "CSV downloads written": (OUT / "budget_accounts.csv.gz").stat().st_size > 100 and (OUT / "defense_lines.csv.gz").exists(),
    }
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
