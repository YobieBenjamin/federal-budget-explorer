"""The three live figures (national debt, interest on the debt, Social Security trust fund projection) at build time.

The page computes them in the browser from the Treasury Fiscal Data API (counters.js). The build records the same
source rows here as a snapshot, so that the page can show the last official figures when the API cannot be
reached (marked as not live), and so that the static page and llms.txt can state them. summarize() is the
Python twin of counters.js (tests/counters.test.js checks that both give the same figures).

Fields and category values, checked against the API (api.fiscaldata.treasury.gov, December 2026):
  v2/accounting/od/debt_to_penny     record_date, tot_pub_debt_out_amt, debt_held_public_amt, intragov_hold_amt
  v2/accounting/od/interest_expense  record_date, expense_catg_desc, month_expense_amt, fytd_expense_amt; categories
      "INTEREST EXPENSE ON PUBLIC ISSUES" and "INTEREST EXPENSE ON GOVT ACCOUNT SERIES" (monthly)"""
from __future__ import annotations

import datetime as dt
import json
from collections import defaultdict
from pathlib import Path

API = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service"
PUBLIC, GAS = "INTEREST EXPENSE ON PUBLIC ISSUES", "INTEREST EXPENSE ON GOVT ACCOUNT SERIES"
ROOT = Path(__file__).resolve().parent
PROJECTIONS = ROOT / "data" / "projections.json"


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def fetch(session, offline=False):
    """-> snapshot dict, or None when the API cannot be reached (the page then has no fallback figures)."""
    if offline:
        return None
    try:
        s = session()
        g = lambda path, **p: s.get(f"{API}/{path}", params=p, timeout=30).json()["data"]  # noqa: E731
        latest = g("v2/accounting/od/debt_to_penny", sort="-record_date", **{"page[size]": "1"})[0]
        d = dt.date.fromisoformat(latest["record_date"])
        lo, hi = d - dt.timedelta(days=372), d - dt.timedelta(days=358)
        ago = g("v2/accounting/od/debt_to_penny", filter=f"record_date:gte:{lo},record_date:lte:{hi}", sort="-record_date",
                **{"page[size]": "30"})
        rows = g("v2/accounting/od/interest_expense", sort="-record_date", fields="record_date,expense_catg_desc,month_expense_amt,fytd_expense_amt",
                 **{"page[size]": "1000"})
        keep = ("record_date", "tot_pub_debt_out_amt", "debt_held_public_amt", "intragov_hold_amt")
        return {"fetched_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M"),
                "debt_latest": {k: latest.get(k) for k in keep},
                "debt_year_ago": [{k: r.get(k) for k in keep} for r in ago],
                "interest": aggregate_interest(rows)}
    except Exception:  # noqa: BLE001
        return None


def aggregate_interest(rows):
    """Interest rows of the 12 latest months, summed by month and category (what counters.js needs)."""
    dates = sorted({r["record_date"] for r in rows}, reverse=True)[:12]
    agg = defaultdict(lambda: [0.0, 0.0])
    for r in rows:
        if r["record_date"] in dates:
            a = agg[(r["record_date"], r["expense_catg_desc"])]
            a[0] += _num(r["month_expense_amt"]) or 0.0
            a[1] += _num(r["fytd_expense_amt"]) or 0.0
    return [{"record_date": d, "expense_catg_desc": c, "month_expense_amt": f"{m:.2f}", "fytd_expense_amt": f"{y:.2f}"}
            for (d, c), (m, y) in sorted(agg.items(), reverse=True)]


def _end_of_day(s):
    """00:00 Eastern time on the day after s, as a UTC datetime (same rule as counters.js)."""
    d = dt.date.fromisoformat(s) + dt.timedelta(days=1)
    return _et_midnight(d.year, d.month, d.day)


def _et_midnight(y, m, d):
    def nth_sunday(mm, n):
        first = dt.date(y, mm, 1).weekday()        # Monday 0 .. Sunday 6
        return 1 + (6 - first) % 7 + 7 * (n - 1)
    after = lambda mm, dd: m > mm or (m == mm and d >= dd)  # noqa: E731
    off = 4 if after(3, nth_sunday(3, 2)) and not after(11, nth_sunday(11, 1)) else 5
    return dt.datetime(y, m, d, off, tzinfo=dt.timezone.utc)


def summarize(snap):
    """Official figures and average rates from a snapshot -> dict (None parts when the data do not allow them)."""
    if not snap:
        return None
    out = {"fetched_utc": snap.get("fetched_utc")}
    L = snap["debt_latest"]
    tl = _end_of_day(L["record_date"])
    target = tl - dt.timedelta(days=365)
    ago = sorted((r for r in snap.get("debt_year_ago", []) if _num(r["tot_pub_debt_out_amt"]) is not None),
                 key=lambda r: (abs((_end_of_day(r["record_date"]) - target).total_seconds()), r["record_date"]))
    debt = {"date": L["record_date"], "total": _num(L["tot_pub_debt_out_amt"]), "held_by_public": _num(L["debt_held_public_amt"]),
            "intragovernmental": _num(L["intragov_hold_amt"]), "rate_per_second": None}
    if ago and abs((_end_of_day(ago[0]["record_date"]) - target).total_seconds()) <= 10 * 86400:
        a = ago[0]
        debt["year_ago_date"], debt["year_ago_total"] = a["record_date"], _num(a["tot_pub_debt_out_amt"])
        debt["rate_per_second"] = (debt["total"] - debt["year_ago_total"]) / (tl - _end_of_day(a["record_date"])).total_seconds()
    out["debt"] = debt
    rows = snap.get("interest") or []
    dates = sorted({r["record_date"] for r in rows}, reverse=True)
    if dates:
        Lm = dates[0]
        fy = lambda s: int(s[:4]) + (1 if int(s[5:7]) >= 10 else 0)  # noqa: E731
        tot = lambda d, f, c=None: sum(_num(r[f]) or 0 for r in rows if r["record_date"] == d and (c is None or r["expense_catg_desc"] == c))  # noqa: E731
        cats = {r["expense_catg_desc"] for r in rows if r["record_date"] == Lm}
        it = {"month": Lm, "fiscal_year": fy(Lm), "fytd": tot(Lm, "fytd_expense_amt"), "public": tot(Lm, "fytd_expense_amt", PUBLIC),
              "intragovernmental": tot(Lm, "fytd_expense_amt", GAS), "categories_known": cats <= {PUBLIC, GAS},
              "past_12_months": None, "rate_per_second": None}
        if len(dates) >= 12:
            last12 = dates[:12]
            y0, m0 = int(last12[11][:4]), int(last12[11][5:7])
            secs = (_end_of_day(Lm) - _et_midnight(y0, m0, 1)).total_seconds()
            it["past_12_months"] = sum(tot(d, "month_expense_amt") for d in last12)
            it["first_month"] = last12[11]
            it["rate_per_second"] = it["past_12_months"] / secs
        out["interest"] = it
    return out


def projections():
    return json.loads(PROJECTIONS.read_text())


def projections_warnings(today=None):
    """Build warnings: a projection whose report is more than 15 months old (counted from July 1 of its year)."""
    today = today or dt.date.today()
    out = []
    for k, p in projections().items():
        if k.startswith("_"):
            continue
        y = int(p["report_year"])
        if today >= dt.date(y + 1, 10, 1):          # 15 months after July 1 of the report year
            m = (today.year - y) * 12 + today.month - 7
            out.append(f"{k}: the {y} report in data/projections.json is about {m} months old; check for a newer report ({p['source_url']})")
    return out


def review_items():
    """Items the edition's review issue lists every year."""
    return [f"{k} ({p['report_year']} report, data/projections.json): {p['review']}" for k, p in projections().items() if not k.startswith("_")]


README_START = "<!-- GENERATED: live figures (budget_pipeline.py --gen-docs); do not edit by hand -->"
README_END = "<!-- END GENERATED: live figures -->"


def _usd(v):
    return "n/a" if v is None else ("−" if v < 0 else "") + f"${abs(v):,.0f}"


def readme_block(snap):
    """The worked example of the live figures in README.md, from the snapshot recorded by the last build."""
    p = projections()["social_security"]
    o, c = p["oasi"], p["oasdi_combined"]
    out = [README_START, "#### Worked example with the figures recorded by the last build", ""]
    sm = summarize(snap)
    if not sm:
        out += ["No build has recorded the Treasury figures yet (the API was not reachable, or this is an offline build);",
                "the next build that reaches `api.fiscaldata.treasury.gov` fills in this example.", ""]
    else:
        d, it = sm["debt"], sm.get("interest") or {}
        out += [f"Recorded {sm['fetched_utc']} UTC from the Treasury Fiscal Data API (`results/live_snapshot.json`).", ""]
        if d.get("rate_per_second") is not None:
            secs = (_end_of_day(d["date"]) - _end_of_day(d["year_ago_date"])).total_seconds()
            out += ["**National debt** ([Debt to the Penny](https://fiscaldata.treasury.gov/datasets/debt-to-the-penny/)):", "",
                    f"- D0 = {_usd(d['total'])} on {d['date']} (`tot_pub_debt_out_amt`); held by the public {_usd(d['held_by_public'])}, "
                    f"intragovernmental holdings {_usd(d['intragovernmental'])}.",
                    f"- D−365 = {_usd(d['year_ago_total'])} on {d['year_ago_date']} (the record date nearest to 365 days earlier).",
                    f"- r = ({_usd(d['total'])} − {_usd(d['year_ago_total'])}) / {secs:,.0f} s = {_usd(d['rate_per_second'])} per second "
                    f"({_usd(d['rate_per_second'] * 86400)} per day).",
                    f"- One day after the end of {d['date']} the page shows D0 + r × 86,400 s = {_usd(d['total'] + d['rate_per_second'] * 86400)}.", ""]
        if it.get("rate_per_second") is not None:
            out += ["**Gross interest on the debt** ([Interest Expense on the Debt Outstanding](https://fiscaldata.treasury.gov/datasets/interest-expense-debt-outstanding/)):", "",
                    f"- Fiscal-year-to-date through {it['month']} (FY{it['fiscal_year']}): {_usd(it['fytd'])} = {_usd(it['public'])} public issues "
                    f"+ {_usd(it['intragovernmental'])} Government Account Series (`fytd_expense_amt`).",
                    f"- Past 12 months ({it['first_month']} to {it['month']}, `month_expense_amt`): {_usd(it['past_12_months'])}; "
                    f"r = {_usd(it['rate_per_second'])} per second ({_usd(it['rate_per_second'] * 86400)} per day).", ""]
    q = {1: "first", 2: "second", 3: "third", 4: "fourth"}
    out += [f"**Social Security** ([{p['report_year']} Trustees Report summary]({p['source_url']})): OASI reserves projected depleted in the "
            f"{q[o['depletion_quarter']]} quarter of {o['depletion_year']}, then {o['payable_percent_after']}% of scheduled benefits payable; "
            f"combined OASDI (hypothetical) {q[c['depletion_quarter']]} quarter of {c['depletion_year']}, {c['payable_percent_after']}%. "
            f"The countdown runs to {o['depletion_year']}-{3 * (o['depletion_quarter'] - 1) + 1:02d}-01 00:00 Eastern time.", "", README_END]
    return "\n".join(out)


def replace_readme_block(text, block):
    i, j = text.find(README_START), text.find(README_END)
    if i < 0 or j < i:
        raise SystemExit("README has no live-figures generated block")
    return text[:i] + block + text[j + len(README_END):]


def snapshot_from(results: Path):
    p = results / "live_snapshot.json"
    if p.exists():
        return json.loads(p.read_text())
    idx = results / "index.json"
    return json.loads(idx.read_text()).get("live_snapshot") if idx.exists() else None
