"""Editions (docs/COMPARE_METHOD.md, Part 2): one folder per budget year under results/, an editions.json ledger,
the choice of the previous publish to compare against, publishing an edition without touching older ones, and
the generated parts of the README.

results/
  editions.json            {"current": 2027, "highest_budget_year": 2027, "editions": [ {...}, ... ]}
  FY2027/                  index.json, CSVs, REPORT.md, stats.json, glossary.json, programs.json, REVIEW.md, SHA256SUMS
  index.json, ... SHA256SUMS   copies of the current edition, so links made before editions keep working"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

EDITION_FILES = ["index.json", "budget_accounts.csv.gz", "defense_lines.csv.gz", "REPORT.md", "stats.json",
                 "glossary.json", "programs.json", "REVIEW.md"]
TOP_FILES = ["index.json", "budget_accounts.csv.gz", "defense_lines.csv.gz", "REPORT.md", "stats.json", "glossary.json"]


def ledger(results: Path):
    p = results / "editions.json"
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return {"current": None, "highest_budget_year": None, "editions": []}


def current_fiscal_year(today=None):
    today = today or dt.datetime.now(dt.timezone.utc).date()
    return today.year + (1 if today.month >= 10 else 0)


def retracted_years(root: Path):
    """Owner recovery for a bogus future budget year that was published (SECURITY.md): years listed in
    data/RETRACT_BUDGET_YEARS.txt ('<year> <reason>' per line) are ignored as evidence of the highest year, but
    only while they are still impossible (later than the current fiscal year + 1), so a real year can never be
    retracted to allow an older publish."""
    p = root / "data" / "RETRACT_BUDGET_YEARS.txt"
    out = set()
    try:
        for line in p.read_text().splitlines():
            m = re.match(r"\s*(\d{4})\b", line)
            if m and int(m.group(1)) > current_fiscal_year() + 1:
                out.add(int(m.group(1)))
    except OSError:
        pass
    return out


def highest_recorded_year(root: Path, results: Path):
    """The highest budget year ever published: the ledger, the edition folders, and git history of the ledger and
    of results/index.json (so rewriting the files in place cannot lower it). -> (year or None, evidence)"""
    years, ev = [], []
    retracted = retracted_years(root)
    led = ledger(results)
    for e in led.get("editions", []):
        years.append(int(e["year"]))
    if led.get("highest_budget_year"):
        years.append(int(led["highest_budget_year"]))
    if years:
        ev.append(f"editions.json: {max(years)}")
    for d in results.glob("FY*"):
        m = re.fullmatch(r"FY(\d{4})", d.name)
        if m and (d / "index.json").exists():
            years.append(int(m.group(1)))
    try:
        rel = results.resolve().relative_to(root.resolve())
        log = subprocess.run(["git", "-C", str(root), "log", "--format=%H", "-n", "200", "--",
                              f"{rel}/editions.json", f"{rel}/index.json"], capture_output=True, text=True, timeout=60)
        gy = []
        for h in log.stdout.split():
            for f in (f"{rel}/editions.json", f"{rel}/index.json"):
                blob = subprocess.run(["git", "-C", str(root), "show", f"{h}:{f}"], capture_output=True, timeout=60)
                head = blob.stdout[:4000].decode("utf-8", "replace")
                m = re.search(r'"highest_budget_year":\s*(\d{4})', head) or re.search(r'"omb":\{"budget":(\d{4})', head)
                if m:
                    gy.append(int(m.group(1)))
        if gy:
            years += gy
            ev.append(f"git history: {max(gy)}")
    except (ValueError, OSError, subprocess.SubprocessError):
        pass
    years = [y for y in years if y not in retracted]
    if retracted:
        ev.append(f"retracted by the owner: {', '.join(map(str, sorted(retracted)))}")
    return (max(years) if years else None), "; ".join(ev)


def choose_previous(results: Path, omb_year: int | None):
    """Same budget year's edition if published; else the current edition; else the legacy top-level files."""
    if omb_year and (results / f"FY{omb_year}" / "index.json").exists():
        return results / f"FY{omb_year}" / "index.json"
    led = ledger(results)
    if led.get("current") and (results / f"FY{led['current']}" / "index.json").exists():
        return results / f"FY{led['current']}" / "index.json"
    return results / "index.json"


def sha(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write_sums(folder: Path, names):
    (folder / "SHA256SUMS").write_text("".join(f"{sha(folder / n)}  {n}\n" for n in names if (folder / n).exists()))


def publish(out: Path, results: Path):
    """Copy a validated build into results/FY<year>/ and refresh the ledger and the top-level copies.
    Refuses to publish an edition older than the highest one ever published, and never writes into an
    archived (older) edition's folder. -> (year, changed: bool)"""
    if not (out / "REPORT.md").exists() or not re.search(r"^PASSED", (out / "REPORT.md").read_text(), re.M):
        raise SystemExit("No validated build; not publishing.")
    idx = json.loads((out / "index.json").read_text())
    st0 = json.loads((out / "stats.json").read_text()) if (out / "stats.json").exists() else {}
    if st0.get("derived_fixture_mode") or _has_fixture(idx):
        raise SystemExit("Refusing to publish: the build used test fixture values (BUDGET_DERIVED_FIXTURES was set).")
    year = (idx.get("omb") or idx.get("dod"))["budget"]
    led = ledger(results)
    if year > current_fiscal_year() + 1:
        raise SystemExit(f"Refusing to publish FY{year}: later than the current fiscal year + 1 ({current_fiscal_year() + 1}).")
    gone = retracted_years(results.resolve().parent)
    high = max([int(e["year"]) for e in led.get("editions", []) if int(e["year"]) not in gone]
               + [h for h in [led.get("highest_budget_year") or 0] if h not in gone] + [0])
    if high and year < high:
        raise SystemExit(f"Refusing to publish FY{year}: FY{high} has already been published (editions are never rebuilt backwards).")
    folder = results / f"FY{year}"
    folder.mkdir(parents=True, exist_ok=True)
    changed = False
    for n in EDITION_FILES:
        src = out / n
        if not src.exists():
            continue
        dst = folder / n
        if n in ("REPORT.md", "stats.json", "REVIEW.md") or not dst.exists() or not _same(src, dst, n):
            shutil.copy(src, dst)
            changed = changed or n not in ("REPORT.md", "stats.json", "REVIEW.md")
    write_sums(folder, [n for n in EDITION_FILES if (folder / n).exists()])
    d = idx.get("dod") or {}
    st = json.loads((out / "stats.json").read_text())
    entry = {"year": year, "path": f"results/FY{year}/", "omb_budget": (idx.get("omb") or {}).get("budget"),
             "dod_budget": d.get("budget"), "partial": bool(d) and d.get("budget") != year,
             "dod_stale": bool(d.get("stale")), "built_utc": idx.get("built_utc"),
             "omb_as_of": ((idx.get("sources") or {}).get("omb") or {}).get("as_of"),
             "dod_as_of": ((idx.get("sources") or {}).get("dod") or {}).get("as_of"),
             "review_items": st.get("review_item_count", 0)}
    entry["status"] = "partial" if entry["partial"] else "current"
    eds = [e for e in led.get("editions", []) if int(e["year"]) != year and int(e["year"]) not in gone]
    for e in eds:
        if int(e["year"]) < year:
            e["status"] = "archived"
    eds.append(entry)
    eds.sort(key=lambda e: -int(e["year"]))
    led = {"current": year, "highest_budget_year": max(year, high or 0), "editions": eds}
    (results / "editions.json").write_text(json.dumps(led, indent=2) + "\n")
    for n in TOP_FILES:
        if (folder / n).exists():
            shutil.copy(folder / n, results / n)
    # the snapshot of the live figures (live_figures.py) is refreshed at every publish, data change or not
    if (out / "live_snapshot.json").exists():
        shutil.copy(out / "live_snapshot.json", results / "live_snapshot.json")
    write_sums(results, TOP_FILES + ["editions.json"] + (["live_snapshot.json"] if (results / "live_snapshot.json").exists() else []))
    return year, changed


def _has_fixture(o):
    """Any 'fixture' flag anywhere in the index, at any depth."""
    if isinstance(o, dict):
        return bool(o.get("fixture")) or any(_has_fixture(v) for v in o.values())
    if isinstance(o, list):
        return any(_has_fixture(v) for v in o)
    return False


def _same(a: Path, b: Path, name):
    if name == "index.json":
        x, y = json.loads(a.read_text()), json.loads(b.read_text())
        for k in ("built_utc", "live_snapshot"):     # the live-figures snapshot changes every build; it alone is no new data
            x.pop(k, None)
            y.pop(k, None)
        return x == y
    return a.read_bytes() == b.read_bytes()


def generated_readme_block(idx, stats):
    """README section regenerated from the current edition's stats (no year or dollar figure typed by hand)."""
    from glossary import money
    o, d = idx.get("omb") or {}, idx.get("dod") or {}
    rec = (idx.get("reconciliation") or {}).get("omb") or {}
    y = o.get("budget") or d.get("budget")
    a = o.get("actual_through")
    k = lambda v: money(v * 1000) if v is not None else "n/a"  # noqa: E731
    rows = [
        ("Edition", f"FY{y} budget (OMB database FY{o.get('budget')}, Pentagon exhibits FY{d.get('budget')})"),
        (f"Total outlays FY{a} (official, net)", k(rec.get("outlays_official_total"))),
        (f"Spending accounts only FY{a} (gross)", k(rec.get("outlays_expenditure_rows"))),
        (f"Offsetting receipts FY{a}", k(rec.get("outlays_receipt_rows"))),
        (f"Total outlays FY{rec.get('estimate_year')} (OMB estimate)", k(rec.get("outlays_official_total_estimate_year"))),
        (f"Defense request FY{d.get('budget')} (exhibit totals, memo lines excluded)", money(stats.get("dod_request_total_usd"))),
        ("  of which discretionary (C-1 split from OMB at account level)", money(stats.get("dod_request_discretionary_usd"))),
        ("  of which mandatory or reconciliation (proposed)", money(stats.get("dod_request_mandatory_usd"))),
        ("  discretionary excluding military construction", money(stats.get("dod_request_discretionary_excl_c1_usd"))),
        (f"P.L. 119-21 spend plan in the FY{(d.get('budget') or 0) - 1} column", money(stats.get("dod_enacted_spend_plan_usd"))),
        ("Military construction (C-1) request; mandatory part per OMB", f"{money(stats.get('c1_request_total_usd'))}; {money(stats.get('c1_request_mandatory_omb_usd'))}"),
        ("Accounts in the index / combined rows / inferred Treasury codes",
         f"{stats.get('omb_accounts_in_index')} / {stats.get('omb_combined_rows')} / {stats.get('omb_treasury_code_inferred_count')}"),
        ("Defense lines / memo / all-zero dropped", f"{stats.get('dod_lines')} / {stats.get('dod_lines_memo')} / {stats.get('dod_lines_all_zero_dropped')}"),
    ]
    tie = (idx.get("reconciliation") or {}).get("dod_vs_omb") or []
    lines = ["<!-- GENERATED: edition figures (budget_pipeline.py --gen-docs); do not edit by hand -->",
             f"### Figures for the current edition (FY{y})", "", "| figure | value |", "|---|---|"]
    lines += [f"| {r[0]} | {r[1]} |" for r in rows]
    if tie:
        lines += ["", f"Accounts where the Pentagon's lines and OMB's budget authority differ by more than 2% (FY{d.get('budget')} request):", ""]
        lines += [f"- {t['federal_account']} {t['account']}: Pentagon {k(t['dod_lines'])}, OMB {k(t['omb_budget_authority'])}, difference {k(t['difference'])}" for t in tie]
    cc = cross_checks(y)
    if cc:
        lines += ["", "Cross-checks against published figures (everycrsreport.com is a third-party mirror of Congressional Research Service reports):", ""]
        lines += [f"- {c['publisher']} {c['id']}, “{c['title']}” ({c['date']}), {c['url']}: "
                  + "; ".join([f"“{q}”" for q in c.get("quotes", [])] + ([c["figure"]] if c.get("figure") else []))
                  + f". Checks {c['checks']}." for c in cc]
    src = ((idx.get("sources") or {}).get("omb") or {}).get("url")
    lines += ["", f"Sources: OMB Public Budget Database, FY{o.get('budget')} ({src or 'govinfo.gov'}); Department of Defense budget exhibits, "
              f"FY{d.get('budget')} ({d.get('source') or 'comptroller.war.gov'}); totals computed by this build (`results/FY{y}/REPORT.md`).",
              "", f"Edition-specific notes: [editions/FY{y}/NOTES.md](editions/FY{y}/NOTES.md).",
              "<!-- END GENERATED -->"]
    return "\n".join(lines)


def cross_checks(year):
    """editions/FY<year>/cross_checks.json -> list of external sources the edition's figures can be checked against."""
    p = Path(__file__).resolve().parent / "editions" / f"FY{year}" / "cross_checks.json"
    try:
        return json.loads(p.read_text()).get("sources", [])
    except (OSError, ValueError):
        return []


SOURCES_START = "<!-- GENERATED: edition sources (budget_pipeline.py --gen-docs); do not edit by hand -->"
SOURCES_END = "<!-- END GENERATED: edition sources -->"


def sources_block(idx):
    """README: the exact source addresses of the current edition (the Sources table gives the patterns)."""
    o, d = idx.get("omb") or {}, idx.get("dod") or {}
    so, sd = (idx.get("sources") or {}).get("omb") or {}, (idx.get("sources") or {}).get("dod") or {}
    yo, yd = o.get("budget"), d.get("budget")
    lines = [SOURCES_START, f"#### Addresses for the current edition (OMB FY{yo}, Pentagon FY{yd})", ""]
    if yo:
        lines += [f"- OMB Public Budget Database: https://www.govinfo.gov/app/details/BUDGET-{yo}-DB; files "
                  f"https://www.govinfo.gov/content/pkg/BUDGET-{yo}-DB/xls/BUDGET-{yo}-DB-1.xlsx (budget authority) and "
                  f"https://www.govinfo.gov/content/pkg/BUDGET-{yo}-DB/xls/BUDGET-{yo}-DB-2.xlsx (outlays); "
                  f"channel {so.get('channel', 'n/a')}, as of {so.get('as_of', 'n/a')}; SHA-256 of the files in `index.json` (`sources.omb.file_sha256`).",
                  f"- OMB Historical Tables: https://www.govinfo.gov/app/details/BUDGET-{yo}-TAB."]
    if yd:
        via, asof = sd.get("via") or {}, sd.get("as_of") or {}
        lines += [f"- Pentagon exhibits, page `{d.get('source') or ''}`; files (channel and date of the copy used):"]
        lines += [f"  - `{sd.get('host', 'https://comptroller.war.gov')}/Portals/45/Documents/defbudget/FY{yd}/{e}_display.xlsx`: "
                  f"{via.get(e, 'missing')}, {asof.get(e, 'n/a')}" for e in sd.get("exhibits") or []]
    cc = cross_checks(yo or yd)
    if cc:
        lines += ["- Congressional Research Service reports used as cross-checks (via everycrsreport.com, a third-party mirror):"]
        lines += [f"  - {c['id']}, “{c['title']}” ({c['date']}): {c['url']}" for c in cc]
    lines.append(SOURCES_END)
    return "\n".join(lines)


def replace_block(text, start, end, block):
    i, j = text.find(start), text.find(end)
    if i < 0 or j < i:
        raise SystemExit(f"README has no block {start[:40]}")
    return text[:i] + block + text[j + len(end):]


def replace_generated(readme_text, block):
    pat = re.compile(r"<!-- GENERATED: edition figures.*?<!-- END GENERATED -->", re.S)
    if not pat.search(readme_text):
        raise SystemExit("README has no generated block")
    return pat.sub(lambda m: block, readme_text)


def today():
    return dt.date.today().isoformat()
