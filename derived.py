"""Derived measures fetched at BUILD time (docs/COMPARE_METHOD.md, 1.4 and 1.5): GDP and price indexes (OMB
Historical Table 10.1), resident population and households (Census), and program-activity obligations
(USAspending.gov). The browser never calls these sources, so the site's Content-Security-Policy is unchanged.

If a source cannot be reached, the values published in the previous build are kept and marked stale (a
warning, never a block); with nothing published before, the measure is 'unavailable' and the site disables it.
BUDGET_DERIVED_FIXTURES=<dir> reads recorded test files instead of the network (tests only: the values are
labelled as fixtures and must never be published)."""
from __future__ import annotations

import csv
import datetime as dt
import io
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCES = json.loads((ROOT / "derived_sources.json").read_text())


def _today():
    return dt.date.today().isoformat()


def _rows_from_sheet(path: Path):
    """Rows of the first sheet of an .xlsx (openpyxl) or .xls (xlrd) file."""
    if path.suffix.lower() == ".xls":
        import xlrd
        sh = xlrd.open_workbook(str(path)).sheet_by_index(0)
        return [[sh.cell_value(r, c) for c in range(sh.ncols)] for r in range(sh.nrows)]
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    rows = [list(r) for r in wb.worksheets[0].iter_rows(values_only=True)]
    wb.close()
    return rows


def _year(v):
    m = re.match(r"^\s*((19|20)\d\d)(\.0)?\b", str(v if v is not None else ""))
    return int(m.group(1)) if m else None


def _num(v):
    try:
        return float(str(v).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def parse_hist10(path: Path):
    """OMB Historical Table 10.1: fiscal-year GDP (billions of dollars), chained price index for GDP and the
    composite outlay deflator. The header spans several rows, so each column's label is the text of all header
    rows above the first data row."""
    rows = _rows_from_sheet(path)
    first = next(i for i, r in enumerate(rows) if r and _year(r[0]) and any(_num(x) for x in r[1:]))
    labels = [" ".join(str(rows[j][c] or "") for j in range(max(0, first - 6), first) if c < len(rows[j])).lower()
              for c in range(max(len(r) for r in rows))]

    def col(*words):
        for c, lab in enumerate(labels):
            if all(w in lab for w in words):
                return c
        return None
    c_gdp = col("gdp", "billions") or col("gross domestic product")
    c_chain = col("chained") or col("gdp", "price index")
    c_comp = col("composite")
    if c_gdp is None or c_chain is None:
        raise ValueError("Table 10.1 layout not recognised (GDP or chained price index column missing)")
    out = {"gdp_billions": {}, "chained_price_index": {}, "composite_outlay_deflator": {}, "projected_from": None}
    for r in rows[first:]:
        y = _year(r[0] if r else None)
        if not y:
            continue
        if "estimate" in str(r[0]).lower() and out["projected_from"] is None:
            out["projected_from"] = y
        for key, c in (("gdp_billions", c_gdp), ("chained_price_index", c_chain), ("composite_outlay_deflator", c_comp)):
            if c is not None and c < len(r) and _num(r[c]) is not None:
                out[key].setdefault(str(y), _num(r[c]))
    return out


def parse_popest_csv(text: str):
    """Census Population Estimates national/state totals file: the 'United States' row's POPESTIMATE<year>
    columns (July 1 resident population)."""
    out = {}
    for row in csv.DictReader(io.StringIO(text)):
        if row.get("NAME") == "United States" or row.get("SUMLEV") in ("010", "10"):
            for k, v in row.items():
                m = re.fullmatch(r"POPESTIMATE(\d{4})", k or "")
                if m and _num(v):
                    out[m.group(1)] = _num(v)
            break
    return out


def parse_popproj_csv(text: str):
    """Census national projections: total resident population by year (all sexes, origins and races)."""
    out = {}
    for row in csv.DictReader(io.StringIO(text)):
        if all(row.get(k, "0") in ("0", "") for k in ("SEX", "ORIGIN", "RACE")) and row.get("YEAR") and row.get("TOTAL_POP"):
            out[str(int(_num(row["YEAR"])))] = _num(row["TOTAL_POP"])
    return out


def parse_hh1(path: Path):
    """Census CPS/ASEC Table HH-1: total households by year, in thousands (first value after the year)."""
    out = {}
    for r in _rows_from_sheet(path):
        y = _year(r[0] if r else None)
        if not y:
            continue
        vals = [_num(x) for x in r[1:] if _num(x) is not None]
        if vals and str(y) not in out:
            out[str(y)] = vals[0] * 1000
    return out


def parse_program_activity(obj, fiscal_year):
    items = obj.get("results") or obj.get("data") or []
    acts = []
    for a in items:
        name = a.get("name") or a.get("program_activity_name") or a.get("title")
        amt = next((_num(a[k]) for k in ("obligated_amount", "obligations", "obligation", "amount") if k in a), None)
        if name and amt is not None:
            acts.append({"name": name, "obligations": amt / 1000})   # thousands of dollars, as in the index
    return {"fiscal_year": fiscal_year, "activities": acts}


def _get(url, binary=False):
    import requests
    r = requests.get(url, timeout=60, headers={"User-Agent": "federal-budget-explorer build"})
    r.raise_for_status()
    return r.content if binary else r.text


def _fixture(name):
    d = os.environ.get("BUDGET_DERIVED_FIXTURES")
    if not d:
        return None
    p = Path(d) / name
    if not p.exists():
        raise FileNotFoundError(f"fixture {name} missing")
    return p


def fetch(budget_year, prev=None, offline=False, program_accounts=(), tmp=None):
    """-> (derived block, warnings)."""
    prev = prev or {}
    warns = []
    fixtures = bool(os.environ.get("BUDGET_DERIVED_FIXTURES"))
    tmp = Path(tmp or "/tmp")
    actual = budget_year - 2
    out = {}

    def keep_previous(key, why):
        old = prev.get(key)
        if old and old.get("values"):
            out[key] = {**old, "stale": True, "status": "stale", "stale_reason": why}
            warns.append(f"derived '{key}': {why}; kept the values published before (vintage {old.get('vintage')}, fetched {old.get('fetched')}) and marked them stale")
        else:
            out[key] = {"status": "unavailable", "reason": why}
            warns.append(f"derived '{key}': {why}; not available in this edition")

    def attempt(key, fn):
        if offline and not fixtures:
            return keep_previous(key, "offline build (sources not fetched)")
        try:
            out[key] = {**fn(), "status": "ok", "stale": False, "fetched": _today(),
                        **({"fixture": True, "source": "TEST FIXTURE (synthetic values, not for publication)"} if fixtures else {})}
        except Exception as e:  # noqa: BLE001
            keep_previous(key, f"source unreachable or unreadable ({type(e).__name__}: {str(e)[:120]})")

    def hist10():
        cfg = SOURCES["hist10_1"]
        last = None
        for url in [u.format(y=budget_year) for u in cfg["urls"]]:
            try:
                p = _fixture("hist10z1.xlsx")
                if p is None:
                    p = tmp / f"hist10z1_{budget_year}.xlsx"
                    p.write_bytes(_get(url, binary=True))
                t = parse_hist10(p)
                return {"values": t, "source": cfg["source"], "vintage": f"Budget of the U.S. Government, FY{budget_year}, Historical Tables", "url": url}
            except Exception as e:  # noqa: BLE001
                last = e
                if os.environ.get("BUDGET_DERIVED_FIXTURES"):
                    raise
        raise last or RuntimeError("no URL")

    def population():
        cfg = SOURCES["population"]
        vals, vint = {}, []
        for url in cfg["urls"]:
            p = _fixture(Path(url).name)
            text = p.read_text() if p else _get(url)
            got = parse_popest_csv(text)
            for y, v in got.items():
                vals.setdefault(y, v)
            vint.append(Path(url).stem)
        proj = {}
        for url in cfg.get("projection_urls", []):
            try:
                p = _fixture(Path(url).name)
                proj.update(parse_popproj_csv(p.read_text() if p else _get(url)))
            except Exception as e:  # noqa: BLE001
                warns.append(f"derived 'population': projections unavailable ({type(e).__name__})")
        projected = {y: v for y, v in proj.items() if y not in vals}
        return {"values": {**vals, **projected}, "projected_years": sorted(projected), "source": cfg["source"],
                "vintage": ", ".join(vint), "note": "Fiscal year N uses the July 1, N estimate."}

    def households():
        cfg = SOURCES["households"]
        url = cfg["urls"][0]
        p = _fixture(Path(url).name.replace(".xls", ".xlsx")) or _fixture(Path(url).name)
        if p is None:
            p = tmp / Path(url).name
            p.write_bytes(_get(url, binary=True))
        return {"values": parse_hh1(p), "source": cfg["source"], "vintage": Path(url).name,
                "note": "Shown for actual years only."}

    attempt("hist10_1", hist10)
    attempt("population", population)
    attempt("households", households)

    pa = {}
    old_pa = prev.get("program_activity") or {}
    for fa in program_accounts:
        if offline and not fixtures:
            if old_pa.get(fa):
                pa[fa] = {**old_pa[fa], "stale": True}
                warns.append(f"derived program activity {fa}: offline build; kept the previous values (stale)")
            else:
                warns.append(f"derived program activity {fa}: offline build; not available in this edition")
            continue
        try:
            cfg = SOURCES["program_activity"]
            p = _fixture(f"program_activity_{fa}.json")
            obj = json.loads(p.read_text()) if p else json.loads(_get(cfg["url"].format(fa=fa, fy=actual)))
            pa[fa] = {**parse_program_activity(obj, actual), "source": cfg["source"], "fetched": _today(), "stale": False,
                      **({"fixture": True} if fixtures else {})}
        except Exception as e:  # noqa: BLE001
            if old_pa.get(fa):
                pa[fa] = {**old_pa[fa], "stale": True}
                warns.append(f"derived program activity {fa}: unreachable ({type(e).__name__}); kept the previous values (stale)")
            else:
                warns.append(f"derived program activity {fa}: unreachable ({type(e).__name__}); not available in this edition")
    out["program_activity"] = pa
    return out, warns
