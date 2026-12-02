#!/usr/bin/env python3
"""Static pages for search engines and AI assistants, generated from the published, validated editions.

  python3 findability_pages.py [--root DIR]     DIR holds results/ and index.html (default: this repository)

Pages (all under budget/): the hub, one per edition, agency, budget function and subfunction, registry program,
account (active since FY2015, receipts and allowances excluded), defense program line with money (budget
activities of one line grouped), glossary term, and "How to read a budget number". Each page has a JSON twin
under api/. Every sentence comes from the TEMPLATES below (tests/lint.py and the findability check reject
judgment words). See findability.py for the shared renderer, sitemaps, robots.txt, llms.txt and IndexNow."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import findability as F  # noqa: E402
import live_figures  # noqa: E402

DEFAULTS = {
    "base_url": "https://yobiebenjamin.github.io/federal-budget-explorer/",
    "name": "Federal Budget Explorer",
    "repo_url": "https://github.com/YobieBenjamin/federal-budget-explorer",
    "byline": "Yobie Benjamin | yobie AT ieee DOT org | linkedin.com/in/yobie",
    "disclaimer": "An independent research tool, not an official source: check figures against the linked records.",
    "license": "https://creativecommons.org/publicdomain/zero/1.0/",
    "google_site_verification": "", "bing_msvalidate": "", "indexnow_key": "",
}
ACTIVE_SINCE = 2015
# every sentence on the generated pages; lint: no judgment words
TEMPLATES = {
    "hub": "The {name} indexes {accounts} active federal budget accounts and {lines} Pentagon program lines from the FY{budget} President's budget, with actual spending through FY{actual}.",
    "edition": "The FY{year} edition combines OMB's FY{omb} Public Budget Database with the Pentagon's FY{dod} budget exhibits; it was built on {date}.",
    "agency": "{name} had {ol} in net outlays in FY{actual} (actual). The President's FY{budget} budget requests {ba} in budget authority for {name} (proposed){mand}.",
    "function": "Budget function {code}, {name}, had {ol} in net outlays in FY{actual} (actual). The President's FY{budget} budget requests {ba} in budget authority for {name} (proposed){mand}.",
    "subfunction": "Subfunction {code}, {name}, had {ol} in net outlays in FY{actual} (actual). The President's FY{budget} budget requests {ba} in budget authority for {name} (proposed){mand}.",
    "mand_part": ", of which {m} is mandatory budget authority, including any proposed mandatory or reconciliation funding that requires new law",
    "dod_split": "The Pentagon's FY{budget} exhibits request {total} (exhibit totals, memo lines excluded), of which {prop} is proposed mandatory or reconciliation funding that requires new law.",
    "line_prop": " Of the FY{y} request, {v} is proposed mandatory funding that requires new law.",
    "line_plan": " The FY{y} amount includes {v} of P.L. 119-21 spend-plan money (2025 law).",
    "line_rec": " The FY{y} amount includes {v} provided by the 2025 reconciliation act (P.L. 119-21).",
    "line_moved": "FY{y} funding for line {line} is in {acct} ({acct_title}): {v}.",
    "c1_line": "{title} is a C-1 military construction project ({line}) in {acct_title}{org}. The C-1 exhibit lists the FY{y2} request alone: {a2} (proposed).",
    "pl11921": "This {what} received one-time mandatory money in FY{y} (largely from the 2025 reconciliation act, P.L. 119-21). OMB counts such money in FY{y}; the Pentagon counts its P.L. 119-21 money in FY{z}.",
    "pl11921_other": "This {what} received one-time mandatory money in FY{y} (largely from the 2025 reconciliation act, P.L. 119-21). OMB counts such money in FY{y}. The money is available for several years.",
    "negative_ba": "Budget authority is negative in {n} {n?year:years} ({years}): downward re-estimates of loan subsidies and offsetting collections can make budget authority negative.",
    "gross_interest": "This account records gross interest; net interest (function 900), the figure to quote for the cost of the debt, was {net} in FY{actual}, against {gross} of gross interest on Treasury debt securities (subfunction 901).",
    "account": "{name} ({code}) is a {bea} account of the {agency}. It had {ol} in outlays and {ba} in budget authority in FY{actual} (actual); the President's FY{budget} budget requests {rba} in budget authority (proposed).",
    "account_no_request": "{name} ({code}) is a {bea} account of the {agency}. It had {ol} in outlays and {ba} in budget authority in FY{actual} (actual).",
    "line": "{title} is a {exhibit} line ({line}) in {acct_title}{org}. Its total obligation authority was {a0} in FY{y0} (actual) and {a1} in FY{y1} (enacted); the FY{y2} request is {a2} (proposed).",
    "program": "{name} is a registry program made of {n} {n?component:components} from {basis}. Its total is {v} ({when}).",
    "program_account": "{label} is an account total; program-only figures were not available for this edition. The account had {v} ({when}).",
    "glossary": "{term}: {definition}",
    "live": "National debt, interest on the debt and the Social Security trust fund projection, as recorded when the site was last built ({fetched} UTC). The interactive app shows them live from the Treasury, with estimates between official figures.",
    "live_debt": "Total public debt outstanding was {total} on {date} (Treasury, Debt to the Penny): {held} held by the public and {intra} in intragovernmental holdings. Over the year to that date it changed by {change}, an average of {per_sec} per second ({per_day} per day).",
    "live_interest": "Gross interest on the debt in FY{fy} through {month} (includes interest credited to federal trust funds): {fytd} (Treasury), of which {public} on debt held by the public and {gas} credited to federal trust funds and other government accounts. Over the 12 months through {month}: {year} (about {per_sec} per second).",
    "live_interest_note": "This is not net interest: OMB's and CBO's net interest subtracts interest credited to trust funds and interest the government receives.",
    "live_ss": "The {year} Social Security Trustees Report (intermediate assumptions) projects the Old-Age and Survivors Insurance trust fund reserves to be depleted in {quarter}; continuing income would then cover about {pct}% of scheduled benefits unless Congress changes the law. Combined with the Disability Insurance fund (a hypothetical combination; the funds are legally separate): {quarter2}, about {pct2}%. The Trustees project a quarter, not a date, and the projection changes with each annual report.",
    "live_none": "The Treasury figures could not be recorded at the last build; the interactive app shows them live.",
    "howto": "Eight questions to ask of any budget figure before quoting it, with a worked example from the current edition.",
    "account_index": "Federal budget accounts with money since FY{since}, listed by agency: {n} {n?account:accounts} in {m} {m?agency:agencies}.",
    "defense_index": "Pentagon program lines with money in the FY{budget} exhibits, by exhibit: {n} {n?line:lines}.",
    "exhibit": "The {exhibit} exhibit lists {n} program {n?line:lines} with money; {n?its:their} FY{budget} request totals {total} (total obligation authority, memo lines excluded).",
    "function_index": "The {n} budget functions and {m} subfunctions of the federal budget, with net outlays for FY{actual}.",
    "agency_index": "{n} federal {n?agency:agencies} with money since FY{since}, with net outlays for FY{actual}.",
    "program_index": "{n} {n?program:programs} defined in the registry: each is the sum of named lines or accounts, with what it leaves out.",
    "glossary_index": "{n} budget {n?term:terms}, each with a definition, why it matters, a common mistake and an example from the data.",
    "edition_index": "{n} {n?edition:editions} of the database, one per President's budget year.",
}


def T(key, **kw):
    return F.tfmt(TEMPLATES[key], **kw)


def years_cols(o, y):
    return o["years"].index(y)


def status_of(o, y):
    return "actual" if y <= o["actual_through"] else "estimate" if y == o["estimate_year"] else "request (proposed)" if y == o["budget"] else "projection"


def build(root: Path):
    site = F.load_config(root, DEFAULTS)
    led = json.loads((root / "results" / "editions.json").read_text())
    cur = led["current"]
    ed_dir = root / "results" / f"FY{cur}"
    idx = json.loads((ed_dir / "index.json").read_text())
    gl = json.loads((ed_dir / "glossary.json").read_text())
    stats = json.loads((ed_dir / "stats.json").read_text())
    o, d = idx["omb"], idx["dod"]
    OF = {f: i for i, f in enumerate(o["fields"])}
    DF = {f: i for i, f in enumerate(d["fields"])} if d else {}
    a, e, b = o["actual_through"], o["estimate_year"], o["budget"]
    updated = idx["built_utc"][:10]
    ai, bi = years_cols(o, a), years_cols(o, b)
    K = lambda v: F.money(None if v is None else v * 1000)  # noqa: E731   index amounts are thousands
    funcs = o.get("functions") or {}
    DFX = DF
    rec_year = next((y for y in ((d["budget"] - 2, d["budget"] - 1) if d else ()) if any(f"FY {y} Reconciliation" in c for c in (d.get("source_columns") or {}).values())), None)

    def mand_series(rws):
        out = [0] * len(o["years"])
        for r in rws:
            arr = r[OF["ba_mandatory"]] if r[OF["ba_mandatory"]] is not None else (r[OF["ba"]] if r[OF["bea"]] == "Mandatory" else None)
            if arr:
                out = [x + (v or 0) for x, v in zip(out, arr)]
        return out

    def pl_flag(rws):
        """As compare.js plFlag: one-time mandatory BA in the reconciliation year (jump over the year before)."""
        if not rec_year or rec_year not in o["years"]:
            return False
        i = o["years"].index(rec_year)
        m = mand_series([r for r in rws if r[OF["account_type"]] == "expenditure"])
        base = max(0, m[i - 1])
        return m[i] - base >= 100000 and m[i] - base >= 2 * base and m[i + 1] <= 0.5 * m[i]

    def pl_note(what, rws):
        if not pl_flag(rws):
            return []
        dod = any(r[OF["agency"]] == "Department of Defense--Military Programs" for r in rws)
        return [T("pl11921" if dod else "pl11921_other", what=what, y=rec_year, z=rec_year + 1)]

    def neg_note(ba):
        neg = [y for y, v in zip(o["years"], ba) if (v or 0) < 0 and y <= b]
        return [T("negative_ba", n=len(neg), years=", ".join(f"FY{y}" for y in neg[:12]) + (" …" if len(neg) > 12 else ""))] if neg else []

    def mand_txt(m, total=None):
        # stated only when mandatory BA is a material positive part (at least 1%) of the request
        return T("mand_part", m=K(m)) if m and m > 0 and (total is None or m >= 0.01 * abs(total)) else ""
    dod_prop = sum((r[DF["amounts"]][2][2] or 0) for r in d["rows"] if not r[DF["memo"]]) if d else 0
    dod_split = T("dod_split", budget=d["budget"], total=F.money(stats.get("dod_request_total_usd")), prop=K(dod_prop)) if d else ""
    rows_by_agency_all, rows_by_fn_all = {}, {}
    for r in o["rows"]:
        rows_by_agency_all.setdefault(r[OF["agency"]], []).append(r)
        for sc in (r[OF["subfunction_codes"]] or []):
            rows_by_fn_all.setdefault(sc[:2] + "0", []).append(r)
            rows_by_fn_all.setdefault(sc, []).append(r)
    site.update({
        "css": "findability.css", "share_image": "share.png",
        "share_lines": [("Federal Budget Explorer", 10), ("Every budget account and Pentagon program line", 4),
                        ("OMB, Pentagon comptroller, USAspending, Treasury", 4)],
        "nav": [("Budget", "budget/"), ("Agencies", "budget/agency/"), ("Functions", "budget/function/"),
                ("Programs", "budget/program/"), ("Defense lines", "budget/defense/"), ("Glossary", "budget/glossary/"),
                ("Search app", "index.html")],
        "creator": {"@type": "Person", "name": "Yobie Benjamin", "url": "https://www.linkedin.com/in/yobie"},
        "based_on": [{"@type": "Dataset", "name": f"OMB Public Budget Database, FY{b}", "url": o.get("source") or "https://www.govinfo.gov/app/collection/budget"},
                     {"@type": "Dataset", "name": f"Department of Defense budget exhibits, FY{d['budget'] if d else b}",
                      "url": (d or {}).get("source") or "https://comptroller.war.gov/Budget-Materials/"}],
        "distributions": [("text/csv", f"results/FY{cur}/budget_accounts.csv.gz"), ("text/csv", f"results/FY{cur}/defense_lines.csv.gz"),
                          ("application/json", f"results/FY{cur}/index.json")],
        "downloads": [("all accounts (CSV)", f"results/FY{cur}/budget_accounts.csv.gz"), ("all defense lines (CSV)", f"results/FY{cur}/defense_lines.csv.gz"),
                      ("full index (JSON)", f"results/FY{cur}/index.json")],
    })
    omb_src = ("OMB Public Budget Database, FY" + str(b), o.get("source") or "https://www.govinfo.gov/app/collection/budget")
    dod_src = (f"Pentagon budget materials, FY{d['budget']}", d.get("source") or "https://comptroller.war.gov/Budget-Materials/") if d else None
    ed_label = f"FY{cur} edition"

    def cite(h1, path):
        return (f"Yobie Benjamin, Federal Budget Explorer, “{h1}”, {ed_label} (data of {updated}), {site['base_url']}{path}. "
                f"Based on the OMB Public Budget Database (FY{b})" + (f" and the Department of Defense budget exhibits (FY{d['budget']})." if d else "."))

    def ds(var, temporal=f"2000/{o['years'][-1]}"):
        return {"temporalCoverage": temporal, "spatialCoverage": {"@type": "Place", "name": "United States"},
                "variableMeasured": var, "keywords": ["federal budget", "budget authority", "outlays", "OMB", "United States"]}

    def year_table(series_ba, series_ol, mand=None, first=None):
        ys = [y for y in o["years"] if y >= (first or a - 9) and y <= b]
        rows = []
        for y in reversed(ys):
            i = years_cols(o, y)
            row = [f"FY{y}", K(series_ba[i]), K(series_ol[i])]
            if mand:
                row.append(K(mand[i]))
            rows.append(row + [status_of(o, y)])
        cols = ["Fiscal year", "Budget authority", "Outlays"] + (["of which mandatory BA"] if mand else []) + ["Status"]
        return {"title": "Figures by fiscal year", "columns": cols, "rows": rows,
                "caption": f"Budget authority and outlays, dollars; FY{a} and earlier are actual, FY{e} is OMB's estimate, FY{b} is the President's request (not enacted).",
                "numeric": True}

    def chart(name, ba, ol):
        ys = o["years"]
        return F.svg_chart([{"label": "Budget authority", "points": list(zip(ys, [v * 1000 for v in ba])), "dash_from": a},
                            {"label": "Outlays", "points": list(zip(ys, [v * 1000 for v in ol])), "dash_from": a}],
                           f"{name}: budget authority (black) and outlays (red) by fiscal year, FY{ys[0]}-FY{ys[-1]}; dashed after FY{a}")

    pages = []
    # ---------------------------------------------------------------- accounts
    rows = [r for r in o["rows"] if r[OF["account_type"]] not in ("receipt", "allowance")
            and any((v or 0) != 0 for y, v in zip(o["years"], r[OF["ba"]]) if y >= ACTIVE_SINCE)
            or (r[OF["account_type"]] not in ("receipt", "allowance") and any((v or 0) != 0 for y, v in zip(o["years"], r[OF["outlays"]]) if y >= ACTIVE_SINCE))]
    fa_count = {}
    for r in rows:
        fa_count[r[OF["federal_account"]]] = fa_count.get(r[OF["federal_account"]], 0) + 1
    acct_path, by_agency = {}, {}
    for r in rows:
        fa, code = r[OF["federal_account"]], r[OF["account_code"]]
        s = fa if fa and fa_count[fa] == 1 else (f"{fa}-{code}" if fa else f"omb-{r[OF['agency_code']]}-{r[OF['bureau_code']]}-{code}")
        acct_path[id(r)] = f"budget/account/{F.slug(s)}/"
        by_agency.setdefault(r[OF["agency"]], []).append(r)
    agency_path = {ag: f"budget/agency/{F.slug(ag)}/" for ag in o["totals_by_agency"]}
    prog_by_fa = {}
    for p in (idx.get("programs") or {}).get("items", []):
        for c in p["components"]:
            if c["type"] == "account":
                for ref in c.get("refs", []):
                    prog_by_fa.setdefault(ref, []).append(p)
    lines_by_fa = {}
    if d:
        for r in d["rows"]:
            if not r[DF["memo"]]:
                lines_by_fa.setdefault(r[DF["federal_account"]], set()).add((r[DF["exhibit"]], r[DF["account"]], r[DF["line_id"]]))
    line_path = lambda k: f"budget/defense/{F.slug(k[0])}/{F.slug(k[1] + '-' + k[2])}/"  # noqa: E731
    for r in rows:
        name, fa = r[OF["account"]], r[OF["federal_account"]]
        code = (f"≈ {fa}; OMB's file gives no Treasury code, so it is inferred" if fa and r[OF["tac_source"]] == "inferred" else fa) \
            or f"OMB {r[OF['agency_code']]}-{r[OF['bureau_code']]}-{r[OF['account_code']]}"
        bea = (r[OF["bea"]] or "").replace("Discretionary|Mandatory", "discretionary and mandatory").lower() or "federal"
        path = acct_path[id(r)]
        ba, ol = r[OF["ba"]], r[OF["outlays"]]
        summ = T("account", name=name, code=code, bea=bea, agency=r[OF["agency"]], ol=K(ol[ai]), ba=K(ba[ai]), actual=a, budget=b, rba=K(ba[bi])) \
            if r[OF["account_type"]] != "proposed" or ba[bi] else T("account_no_request", name=name, code=code, bea=bea, agency=r[OF["agency"]], ol=K(ol[ai]), ba=K(ba[ai]), actual=a)
        paras = []
        if r[OF["note"]]:
            paras.append(f"Note: {r[OF['note']]}.")
        if r[OF["intragov"]]:
            paras.append(f"Intragovernmental: {r[OF['intragov']]}. Adding this account to the receiving fund counts the money twice.")
        paras += pl_note("account", [r]) + neg_note(ba)
        if "901" in (r[OF["subfunction_codes"]] or []) and "900" in o["totals_by_function"] and "901" in (o.get("totals_by_subfunction") or {}):
            paras.append(T("gross_interest", net=K(o["totals_by_function"]["900"]["outlays"][ai]), actual=a, gross=K(o["totals_by_subfunction"]["901"]["outlays"][ai])))
        sib = [x for x in by_agency[r[OF["agency"]]] if x[OF["bureau"]] == r[OF["bureau"]] and x is not r][:8]
        related = [(r[OF["agency"]] + " (agency)", agency_path[r[OF["agency"]]])] if r[OF["agency"]] in agency_path else []
        for sc in (r[OF["subfunction_codes"]] or []):
            related.append((f"Subfunction {sc}", f"budget/subfunction/{sc}/"))
        related += [(p["name"] + " (program)", f"budget/program/{p['id']}/") for p in prog_by_fa.get(fa, [])]
        related += [(x[OF["account"]] + f" ({x[OF['federal_account']] or 'no Treasury code'})", acct_path[id(x)]) for x in sib]
        lists = []
        if fa in lines_by_fa:
            ks = sorted(lines_by_fa[fa])
            titles = {}
            for x in d["rows"]:
                titles.setdefault((x[DF["exhibit"]], x[DF["account"]], x[DF["line_id"]]), x[DF["title"]])
            lists.append({"title": f"Pentagon program lines in this account ({len(ks)})",
                          "items": [(f"{titles[k]} ({k[0]} {k[2]})", line_path(k), "") for k in ks[:300]]})
        srcs = [omb_src] + ([("Account " + fa + " on USAspending.gov", f"https://www.usaspending.gov/federal_account/{fa}")] if r[OF["linkable"]] and fa else [])
        mand = r[OF["ba_mandatory"]]
        title = f"{name} ({code}) budget and spending, FY{a - 9}–FY{b}"
        pages.append({
            "path": path, "title": title, "h1": f"{name} ({code})",
            "description": f"{name} ({code}), {r[OF['agency']]}: budget authority and outlays by year, FY{a} actual {K(ol[ai])} outlays, FY{b} request {K(ba[bi])}. Figures, chart, sources and citation.",
            "summary": summ, "paragraphs": paras, "updated": updated,
            "breadcrumbs": [("Budget", "budget/"), (r[OF["agency"]], agency_path.get(r[OF["agency"]], "budget/agency/"))],
            "tables": [year_table(ba, ol, mand)], "chart": chart(name, ba, ol),
            "chart_caption": f"Budget authority and outlays, FY{o['years'][0]}-FY{o['years'][-1]}; dashed after FY{a} (estimate, request and projections).",
            "lists": lists, "sources": srcs, "related": related, "citation": cite(f"{name} ({code})", path),
            "app": "index.html#q=" + (fa or r[OF["account_code"]]),
            "api": f"api/account/{path.split('/')[2]}.json",
            "api_data": {"name": name, "federal_account": fa, "omb_account_code": r[OF["account_code"]], "agency": r[OF["agency"]],
                         "bureau": r[OF["bureau"]], "account_type": r[OF["account_type"]], "bea_category": r[OF["bea"]],
                         "subfunctions": r[OF["subfunctions"]], "units": "dollars", "edition": cur,
                         "years": {str(y): {"budget_authority": ba[i] * 1000, "outlays": ol[i] * 1000, "status": status_of(o, y),
                                            **({"budget_authority_mandatory": mand[i] * 1000} if mand else {})} for i, y in enumerate(o["years"])},
                         "source": omb_src[1], "page": site["base_url"] + path, "data_date": updated},
            "dataset": ds(["Budget authority", "Outlays"]),
        })
    # ---------------------------------------------------------------- agencies
    gross = o.get("gross_by_agency") or {}
    ag_pages = []
    for ag, t in sorted(o["totals_by_agency"].items()):
        if not any(v for y, v in zip(o["years"], t["outlays"]) if y >= ACTIVE_SINCE) and ag not in by_agency:
            continue
        path = agency_path[ag]
        accts = sorted(by_agency.get(ag, []), key=lambda r: -abs(r[OF["outlays"]][ai] or 0))
        g = gross.get(ag)
        tables = [year_table(t["ba"], t["outlays"])]
        tables[0]["title"] = "Net totals by fiscal year (every account of the agency, offsetting receipts included)"
        if g:
            tables.append({"title": f"Gross vs net, FY{a}", "columns": ["Measure", f"FY{a} outlays"],
                           "rows": [["Spending accounts only (gross)", K(g["outlays"][ai])], ["Net of offsetting receipts (official)", K(t["outlays"][ai])]]})
        fns = sorted({sc[:2] + "0" for r in accts for sc in (r[OF["subfunction_codes"]] or [])})
        ag_pages.append((ag, path, t))
        pages.append({
            "path": path, "title": f"{ag}: federal budget, outlays and accounts", "h1": ag,
            "description": f"{ag} in the federal budget: net outlays FY{a} {K(t['outlays'][ai])}, FY{b} request {K(t['ba'][bi])} budget authority, and its " + F.tfmt("{n} {n?account:accounts}.", n=len(accts)),
            "summary": T("agency", name=ag, ol=K(t["outlays"][ai]), ba=K(t["ba"][bi]), actual=a, budget=b, mand=mand_txt(mand_series(rows_by_agency_all.get(ag, []))[bi], t["ba"][bi])),
            "paragraphs": ([dod_split] if ag == "Department of Defense--Military Programs" and dod_split else []) + pl_note("agency", rows_by_agency_all.get(ag, [])) + neg_note(t["ba"]),
            "updated": updated, "breadcrumbs": [("Budget", "budget/"), ("Agencies", "budget/agency/")],
            "tables": tables, "chart": chart(ag, t["ba"], t["outlays"]),
            "chart_caption": "Net budget authority and outlays; dashed after the last actual year.",
            "lists": [{"title": f"Accounts ({len(accts)}), largest FY{a} outlays first",
                       "items": [(f"{r[OF['account']]} ({r[OF['federal_account']] or 'no Treasury code'})", acct_path[id(r)],
                                  f"FY{a} outlays {K(r[OF['outlays']][ai])}") for r in accts]}],
            "sources": [omb_src], "related": [(f"Function {c} {funcs.get(c, '')}", f"budget/function/{c}/") for c in fns if c in o["totals_by_function"]],
            "citation": cite(ag, path), "app": "index.html#q=" + ag[:60],
            "api": f"api/agency/{F.slug(ag)}.json",
            "api_data": {"agency": ag, "units": "dollars", "basis": "net, offsetting receipts included", "edition": cur,
                         "years": {str(y): {"budget_authority": t["ba"][i] * 1000, "outlays": t["outlays"][i] * 1000, "status": status_of(o, y)} for i, y in enumerate(o["years"])},
                         "accounts": [{"federal_account": r[OF["federal_account"]], "name": r[OF["account"]], "page": site["base_url"] + acct_path[id(r)]} for r in accts],
                         "page": site["base_url"] + path, "data_date": updated},
            "dataset": ds(["Budget authority", "Outlays"]),
        })
    # ---------------------------------------------------------------- functions and subfunctions
    sub_names = {}
    for r in o["rows"]:
        for s in (r[OF["subfunctions"]] or "").split("|"):
            if s[:3].isdigit():
                sub_names.setdefault(s[:3], s[4:].strip())
    acct_by_sub = {}
    for r in rows:
        for sc in (r[OF["subfunction_codes"]] or []):
            acct_by_sub.setdefault(sc, []).append(r)
    for code, t in sorted(o["totals_by_function"].items()):
        subs = sorted(k for k in o.get("totals_by_subfunction", {}) if k[:2] == code[:2])
        path = f"budget/function/{code}/"
        pages.append({
            "path": path, "title": f"Budget function {code} {funcs.get(code, '')}: outlays and budget authority", "h1": f"{code} {funcs.get(code, '')}",
            "description": f"Federal budget function {code} ({funcs.get(code, '')}): net outlays FY{a} {K(t['outlays'][ai])}, request FY{b} {K(t['ba'][bi])}, subfunctions and accounts.",
            "summary": T("function", code=code, name=funcs.get(code, ""), ol=K(t["outlays"][ai]), ba=K(t["ba"][bi]), actual=a, budget=b,
                         mand=mand_txt(sum((o.get("totals_by_subfunction_bea") or {}).get(f"{x}|Mandatory", {"ba": [0] * len(o["years"])})["ba"][bi] for x in subs), t["ba"][bi])),
            "paragraphs": ([dod_split] if code == "050" and dod_split else []) + neg_note(t["ba"]),
            "updated": updated, "breadcrumbs": [("Budget", "budget/"), ("Functions", "budget/function/")],
            "tables": [year_table(t["ba"], t["outlays"])], "chart": chart(funcs.get(code, code), t["ba"], t["outlays"]),
            "chart_caption": "Net budget authority and outlays; dashed after the last actual year.",
            "lists": [{"title": "Subfunctions", "items": [(f"{s} {sub_names.get(s, '')}", f"budget/subfunction/{s}/",
                                                           f"FY{a} outlays {K(o['totals_by_subfunction'][s]['outlays'][ai])}") for s in subs]}],
            "sources": [omb_src], "related": [("All budget functions", "budget/function/")], "citation": cite(f"Budget function {code}", path),
            "app": f"index.html#q=budget&fn={code}", "api": f"api/function/{code}.json",
            "api_data": {"function": code, "name": funcs.get(code, ""), "units": "dollars", "basis": "net", "edition": cur,
                         "years": {str(y): {"budget_authority": t["ba"][i] * 1000, "outlays": t["outlays"][i] * 1000, "status": status_of(o, y)} for i, y in enumerate(o["years"])},
                         "subfunctions": subs, "page": site["base_url"] + path, "data_date": updated},
            "dataset": ds(["Budget authority", "Outlays"]),
        })
    for s, t in sorted((o.get("totals_by_subfunction") or {}).items()):
        path = f"budget/subfunction/{s}/"
        accts = sorted(acct_by_sub.get(s, []), key=lambda r: -abs(r[OF["outlays"]][ai] or 0))
        fcode = s[:2] + "0"
        pages.append({
            "path": path, "title": f"Subfunction {s} {sub_names.get(s, '')}: federal outlays and accounts", "h1": f"{s} {sub_names.get(s, '')}",
            "description": f"Federal budget subfunction {s} ({sub_names.get(s, '')}): net outlays FY{a} {K(t['outlays'][ai])}, FY{b} request {K(t['ba'][bi])}, and {len(accts)} accounts.",
            "summary": T("subfunction", code=s, name=sub_names.get(s, ""), ol=K(t["outlays"][ai]), ba=K(t["ba"][bi]), actual=a, budget=b,
                         mand=mand_txt((o.get("totals_by_subfunction_bea") or {}).get(f"{s}|Mandatory", {"ba": [0] * len(o["years"])})["ba"][bi], t["ba"][bi])),
            "paragraphs": neg_note(t["ba"]),
            "updated": updated, "breadcrumbs": [("Budget", "budget/"), ("Functions", "budget/function/"), (f"{fcode} {funcs.get(fcode, '')}", f"budget/function/{fcode}/")],
            "tables": [year_table(t["ba"], t["outlays"])], "chart": chart(sub_names.get(s, s), t["ba"], t["outlays"]),
            "chart_caption": "Net budget authority and outlays; dashed after the last actual year.",
            "lists": [{"title": f"Accounts ({len(accts)})", "items": [(f"{r[OF['account']]} ({r[OF['federal_account']] or 'no Treasury code'})", acct_path[id(r)],
                                                                         f"FY{a} outlays {K(r[OF['outlays']][ai])}") for r in accts]}],
            "sources": [omb_src], "related": [(f"Function {fcode}", f"budget/function/{fcode}/")] if fcode in o["totals_by_function"] else [],
            "citation": cite(f"Subfunction {s}", path), "app": f"index.html#q={s}", "api": f"api/subfunction/{s}.json",
            "api_data": {"subfunction": s, "name": sub_names.get(s, ""), "units": "dollars", "basis": "net", "edition": cur,
                         "years": {str(y): {"budget_authority": t["ba"][i] * 1000, "outlays": t["outlays"][i] * 1000, "status": status_of(o, y)} for i, y in enumerate(o["years"])},
                         "page": site["base_url"] + path, "data_date": updated},
            "dataset": ds(["Budget authority", "Outlays"]),
        })
    # ---------------------------------------------------------------- defense lines
    ex_lines, groups = {}, {}
    if d:
        for r in d["rows"]:
            if r[DF["memo"]]:
                continue
            groups.setdefault((r[DF["exhibit"]], r[DF["account"]], r[DF["line_id"]]), []).append(r)
        acct_by_fa = {}
        for r in rows:
            acct_by_fa.setdefault(r[OF["federal_account"]], r)
        cols = d["columns"]

        def full_title(dr):
            """The account's full name from OMB's file (by Treasury code); the exhibit's own, often abbreviated, title otherwise."""
            ob = acct_by_fa.get(dr[DF["federal_account"]]) if dr[DF["federal_account"]] else None
            return ob[OF["account"]] if ob else dr[DF["account_title"]]
        y0, y1, y2 = d["budget"] - 2, d["budget"] - 1, d["budget"]
        gamt = {k: [sum((x[DF["amounts"]][j][0] or 0) for x in rs) for j in range(3)] for k, rs in groups.items()}
        by_lid = {}
        for k in groups:
            by_lid.setdefault((k[0], k[2]), []).append(k)

        def line_summary(k, r0, amt, title, org):
            at = full_title(r0)
            org = "" if at.rstrip(" .").endswith(org) else ", " + org      # "Shipbuilding and Conversion, Navy" already names the Navy
            if k[0] == "C-1":
                return T("c1_line", title=title, line=k[2], acct_title=at, org=org, y2=y2, a2=K(amt[2][0]))
            out = T("line", title=title, exhibit=k[0], line=k[2], acct_title=at, org=org,
                    a0=K(amt[0][0]), a1=K(amt[1][0]), a2=K(amt[2][0]), y0=y0, y1=y1, y2=y2)
            if amt[2][2]:
                out += T("line_prop", y=y2, v=K(amt[2][2]))
            if amt[1][3]:
                out += T("line_plan", y=y1, v=K(amt[1][3]))
            if amt[0][2] and rec_year == y0:
                out += T("line_rec", y=y0, v=K(amt[0][2]))
            return out

        def moved_notes(k, amt):
            """Generic: the same line ID with money in another account in a year where this one has none (e.g. Columbia 1611N/1612N)."""
            out = []
            for j, y in enumerate((y0, y1, y2)):
                if amt[j][0]:
                    continue
                for k2 in by_lid.get((k[0], k[2]), []):
                    if k2 != k and gamt[k2][j]:
                        out.append(T("line_moved", y=y, line=k[2], acct=k2[1], acct_title=full_title(groups[k2][0]), v=K(gamt[k2][j])))
            return out
        orgs = {"A": "Army", "N": "Navy", "F": "Air Force", "M": "Marine Corps", "S": "Space Force"}
        for k, rs in sorted(groups.items()):
            amt = [[sum((x[DF["amounts"]][j][p] or 0) for x in rs) if any(x[DF["amounts"]][j][p] is not None for x in rs) else None for p in range(4)] for j in range(3)]
            if not any(amt[j][0] for j in range(3)):
                continue
            r0 = rs[0]
            path = line_path(k)
            ex_lines.setdefault(k[0], []).append((k, r0, amt, path))
            org = orgs.get(r0[DF["organization"]], r0[DF["organization"]]) or "Department of Defense"
            title = r0[DF["title"]]
            parent = acct_by_fa.get(r0[DF["federal_account"]])
            rel_ = [(f"{r0[DF['account_title']]} ({r0[DF['federal_account']]}), OMB account", acct_path[id(parent)])] if parent else []
            rel_.append((f"All {k[0]} lines", f"budget/defense/{F.slug(k[0])}/"))
            progs = [p for p in (idx.get("programs") or {}).get("items", []) if any("/".join(k) in c.get("refs", []) for c in p["components"])]
            rel_ += [(p["name"] + " (program)", f"budget/program/{p['id']}/") for p in progs]
            tab = {"title": "Amounts by year (total obligation authority, dollars)", "columns": ["Year", "Total", "Discretionary", "Mandatory / reconciliation", "P.L. 119-21 spend plan", "Status"],
                   "rows": [[cols[j]] + [K(v) for v in amt[j]] + [["actual", "enacted", "request (proposed)"][j]] for j in (2, 1, 0)],
                   "caption": "n/a: the exhibit has no such column for that year. Budget activities of this line are added together.", "numeric": True}
            bas = sorted({x[DF["budget_activity"]] for x in rs})
            pages.append({
                "path": path, "title": f"{title} ({k[0]} {k[1]} {k[2]}), {org}: Pentagon budget FY{y0}–FY{y2}", "h1": f"{title} ({k[0]} {k[1]} {k[2]})",
                "description": f"{title} ({k[1]} {k[2]}), {org}, {r0[DF['account_title']]}: FY{y2} request {K(amt[2][0])}, FY{y1} enacted {K(amt[1][0])}, FY{y0} actual {K(amt[0][0])} (TOA). Sources and citation.",
                "summary": line_summary(k, r0, amt, title, org),
                "paragraphs": ([f"Budget activities: {'; '.join(bas)}."] if len(bas) > 1 else [f"Budget activity: {bas[0]}."]) + ([f"Note: {r0[DF['note']]}."] if r0[DF["note"]] else [])
                + moved_notes(k, amt),
                "updated": updated, "breadcrumbs": [("Budget", "budget/"), ("Defense lines", "budget/defense/"), (k[0], f"budget/defense/{F.slug(k[0])}/")],
                "tables": [tab], "chart": F.svg_chart([{"label": "Total", "points": [(y0, amt[0][0] and amt[0][0] * 1000), (y1, amt[1][0] and amt[1][0] * 1000), (y2, amt[2][0] and amt[2][0] * 1000)], "dash_from": y1}],
                                                     f"{title}: total obligation authority FY{y0}-FY{y2}; dashed to the request"),
                "chart_caption": f"FY{y0} actual, FY{y1} enacted, FY{y2} request (dashed).",
                "sources": [dod_src] + ([("Account " + r0[DF["federal_account"]] + " on USAspending.gov", f"https://www.usaspending.gov/federal_account/{r0[DF['federal_account']]}")] if r0[DF["linkable"]] else []),
                "related": rel_, "citation": cite(f"{title} ({k[0]} {k[2]})", path), "app": "index.html#q=" + k[2],
                "api": f"api/defense/{F.slug(k[0])}/{F.slug(k[1] + '-' + k[2])}.json",
                "api_data": {"exhibit": k[0], "account": k[1], "line_id": k[2], "title": title, "account_title": full_title(r0), "account_title_exhibit": r0[DF["account_title"]],
                             "organization": org, "federal_account": r0[DF["federal_account"]], "budget_activities": bas, "units": "dollars, total obligation authority",
                             "years": {str(y): {"status": ["actual", "enacted", "request (proposed)"][j], **{n: (None if v is None else v * 1000) for n, v in zip(["total", "discretionary", "mandatory_or_reconciliation", "pl119_21_spend_plan"], amt[j])}}
                                       for j, y in enumerate((y0, y1, y2))},
                             "source": dod_src[1], "page": site["base_url"] + path, "data_date": updated},
                "dataset": ds(["Total obligation authority"], f"{y0}/{y2}"),
            })
    # ---------------------------------------------------------------- programs
    progs = (idx.get("programs") or {}).get("items", [])
    for p in progs:
        path = f"budget/program/{p['id']}/"
        m = "outlays" if "outlays" in p["measures"] and p["basis"] != "lines" else "ba"
        ys = sorted(int(y) for y in p["measures"].get(m, {}))
        if not ys:
            continue
        yv = a if m == "outlays" and str(a) in p["measures"][m] else ys[-1]
        pstat = (lambda y: status_of(o, y)) if p["basis"] != "lines" else (lambda y: "actual" if y == d["budget"] - 2 else "enacted" if y == d["budget"] - 1 else "request (proposed)")
        st = pstat(yv)
        when = f"FY{yv} request, proposed" if st.startswith("request") else f"FY{yv} {st}"
        v = K(p["measures"][m][str(yv)])
        ao = p.get("account_only")
        summ = T("program_account", label=ao["label"], v=v, when=when) if ao else \
            T("program", name=p["name"], n=len(p["components"]), basis="Pentagon budget lines" if p["basis"] == "lines" else "OMB accounts", v=v, when=when)
        sp = p.get("split") or {}
        if p["basis"] == "lines" and d:
            if (sp.get("mand") or {}).get(str(d["budget"])):
                summ += T("line_prop", y=d["budget"], v=K(sp["mand"][str(d["budget"])]))
            if (sp.get("plan") or {}).get(str(d["budget"] - 1)):
                summ += T("line_plan", y=d["budget"] - 1, v=K(sp["plan"][str(d["budget"] - 1)]))
            if rec_year and (sp.get("mand") or {}).get(str(rec_year)) and rec_year == d["budget"] - 2:
                summ += T("line_rec", y=rec_year, v=K(sp["mand"][str(rec_year)]))
        prow = []
        for c in p["components"]:
            for ref in c.get("refs", []):
                prow += [x for x in o["rows"] if (c["type"] == "account" and x[OF["federal_account"]] == ref) or (c["type"] == "agency" and x[OF["agency"]] == ref)
                         or (c["type"] == "function" and any(sc[:2] + "0" == ref for sc in (x[OF["subfunction_codes"]] or [])))]
        pyears = sorted({int(y) for x in p["measures"].values() for y in x}, reverse=True)[:14]
        tab = {"title": "Registry total by fiscal year", "columns": ["Fiscal year"] + [{"ba": "Budget authority (TOA for Pentagon lines)", "outlays": "Outlays"}[x] for x in p["measures"]] + ["Status"],
               "rows": [[f"FY{y}"] + [K(p["measures"][x].get(str(y))) for x in p["measures"]] + [pstat(y)] for y in pyears]}
        comp = {"title": "Components", "columns": ["Component", "Type", "In this edition"], "numeric": False,
                "rows": [[c["label"], c["type"], c["status"]] for c in p["components"]]}
        rel_ = []
        for c in p["components"]:
            for ref in c.get("refs", []):
                if c["type"] == "line" and tuple(ref.split("/")) in groups:
                    rel_.append((f"{c['label']} (line)", line_path(tuple(ref.split("/")))))
                if c["type"] == "account":
                    rr = [x for x in rows if x[OF["federal_account"]] == ref]
                    rel_ += [(f"{x[OF['account']]} ({ref})", acct_path[id(x)]) for x in rr]
        pages.append({
            "path": path, "title": f"{p['name']}: budget by year (registry total)", "h1": ao["label"] if ao else p["name"],
            "description": f"{p['name']} in the federal budget: registry total of its {F.tfmt('{n} {n?component:components}', n=len(p['components']))}, {v} ({when}); what it includes and leaves out.",
            "summary": summ, "paragraphs": [x for x in (p.get("caveat"), p.get("measure_note"), ("Not included: " + p["excludes"]) if p.get("excludes") else "") if x]
            + (pl_note("program", prow) if prow else []),
            "updated": updated, "breadcrumbs": [("Budget", "budget/"), ("Programs", "budget/program/")],
            "tables": [tab, comp], "chart": F.svg_chart([{"label": m, "points": [(y, p["measures"][m][str(y)] * 1000) for y in ys], "dash_from": a if p["basis"] != "lines" else d["budget"] - 1}],
                                                        f"{p['name']}: {m} by fiscal year"),
            "chart_caption": "Registry total; dashed after the last actual or enacted year.",
            "sources": ([dod_src] if p["basis"] == "lines" else [omb_src] if p["basis"] == "accounts" else [x for x in [omb_src, dod_src] if x])
            + [("Program registry entry (programs.json)", "https://github.com/YobieBenjamin/federal-budget-explorer/blob/main/programs.json")],
            "related": rel_ + [("All programs", "budget/program/")], "citation": cite(p["name"], path), "app": f"index.html#id=p:{p['id']}",
            "api": f"api/program/{p['id']}.json",
            "api_data": {"id": p["id"], "name": p["name"], "basis": p["basis"], "units": "dollars", "edition": cur,
                         "measures": {x: {y: v * 1000 for y, v in vals.items()} for x, vals in p["measures"].items()},
                         "components": p["components"], "excludes": p.get("excludes"), "account_only": ao,
                         "page": site["base_url"] + path, "data_date": updated},
            "dataset": ds(["Budget authority", "Outlays"]),
        })
    # ---------------------------------------------------------------- glossary and how to read
    ents = gl["entries"]
    live = lambda s: re.sub(r"\{\{live:[^}]+\}\}", "(a live figure, shown in the interactive app)", s or "")  # noqa: E731
    for en in ents:
        path = f"budget/glossary/{en['id']}/"
        pages.append({
            "path": path, "title": f"{en['term']}: meaning in the federal budget", "h1": en["term"],
            "description": f"{en['term']} explained: " + (en["definition"] if len(en["definition"]) <= 120 else en["definition"][:120].rsplit(" ", 1)[0].rstrip(",;:") + " …"),
            "summary": en["definition"], "paragraphs": [f"Why it matters: {en['why']}", f"Common mistake: {en['mistake']}"]
            + ([f"Example from the {ed_label}: {live(en['example'])}"] if en.get("example") else []),
            "updated": updated, "breadcrumbs": [("Budget", "budget/"), ("Glossary", "budget/glossary/")],
            "related": [(x["term"], f"budget/glossary/{x['id']}/") for x in ents if x["id"] in (en.get("see_also") or [])]
            + [("How to read a budget number", "budget/how-to-read/")],
            "citation": cite(en["term"], path), "app": f"index.html#glossary/{en['id']}",
            "api": f"api/glossary/{en['id']}.json", "api_data": {**en, "example": live(en.get("example")), "page": site["base_url"] + path},
        })
    h = gl["how_to_read"]
    we = h.get("worked_example") or {}
    pages.append({
        "path": "budget/how-to-read/", "title": "How to read a federal budget number: eight questions and a worked example",
        "h1": "How to read a budget number", "description": "Eight questions to ask of any federal budget figure before quoting it, and a worked example with a Pentagon line.",
        "summary": T("howto"), "paragraphs": [h.get("intro", "")] + [f"{i + 1}. {s['q']} {s['a']}" for i, s in enumerate(h["steps"])]
        + ([we.get("title", "")] + [f"{chr(97 + i)}. {s}" for i, s in enumerate(we.get("steps", []))] + [we.get("sentence", "")] if we else []),
        "updated": updated, "breadcrumbs": [("Budget", "budget/"), ("Glossary", "budget/glossary/")],
        "related": [(x["term"], f"budget/glossary/{x['id']}/") for x in ents if x["id"] in {s.get("see") for s in h["steps"]}],
        "citation": cite("How to read a budget number", "budget/how-to-read/"), "app": "index.html#glossary/how-to-read",
        "api": "api/glossary/how-to-read.json", "api_data": {**h, "page": site["base_url"] + "budget/how-to-read/"},
    })
    # ---------------------------------------------------------------- live figures (debt, interest, Social Security), as of the build
    live_page, live_lines = live_figures_page(root, idx, site, updated, cite, {x["id"] for x in gl["entries"]})
    pages.append(live_page)
    # ---------------------------------------------------------------- editions
    for en in led["editions"]:
        y = en["year"]
        st = json.loads((root / "results" / f"FY{y}" / "stats.json").read_text()) if (root / "results" / f"FY{y}" / "stats.json").exists() else {}
        path = f"budget/edition/fy{y}/"
        rows_ = [["Status", en["status"]], ["OMB budget database", f"FY{en['omb_budget']}"], ["Pentagon exhibits", f"FY{en['dod_budget']}"],
                 ["Partial (exhibits of an earlier year)", "yes" if en["partial"] else "no"], ["Built", en["built_utc"]],
                 ["Accounts in the index", F.count(st.get("omb_accounts_in_index", 0))], ["Defense lines", F.count(st.get("dod_lines", 0))],
                 ["Defense request (exhibit totals)", F.money(st.get("dod_request_total_usd"))], ["Items awaiting review", F.count(en.get("review_items", 0))]]
        pages.append({
            "path": path, "title": f"FY{y} edition of the Federal Budget Explorer", "h1": f"FY{y} edition",
            "description": f"The FY{y} edition: OMB FY{en['omb_budget']} database and Pentagon FY{en['dod_budget']} exhibits, {en['status']}; figures, downloads and review items.",
            "summary": T("edition", year=y, omb=en["omb_budget"], dod=en["dod_budget"], date=en["built_utc"][:10]),
            "updated": en["built_utc"][:10], "breadcrumbs": [("Budget", "budget/"), ("Editions", "budget/edition/")],
            "tables": [{"title": "About this edition", "columns": ["Item", "Value"], "rows": rows_, "numeric": False}],
            "sources": [omb_src] + ([dod_src] if dod_src else []),
            "related": [("Review items (REVIEW.md)", f"results/FY{y}/REVIEW.md"), ("Build report (REPORT.md)", f"results/FY{y}/REPORT.md")],
            "citation": cite(f"FY{y} edition", path), "app": f"index.html#e={y}",
            "api": f"api/edition/fy{y}.json", "api_data": {**en, "stats": {k: v for k, v in st.items() if not k.startswith("_")}, "page": site["base_url"] + path},
            "dataset": ds(["Budget authority", "Outlays", "Total obligation authority"]),
        })
    # ---------------------------------------------------------------- section indexes and the hub
    pages.append({"path": "budget/edition/", "title": "Editions of the Federal Budget Explorer", "h1": "Editions",
                  "description": "Every edition of the Federal Budget Explorer, one per President's budget year, with its sources and status.",
                  "summary": T("edition_index", n=len(led["editions"])), "updated": updated, "breadcrumbs": [("Budget", "budget/")],
                  "lists": [{"title": "Editions", "items": [(f"FY{x['year']} edition", f"budget/edition/fy{x['year']}/", x["status"]) for x in led["editions"]]}],
                  "citation": cite("Editions", "budget/edition/"), "app": "index.html"})
    agencies_sorted = sorted(ag_pages, key=lambda x: -abs(x[2]["outlays"][ai] or 0))
    pages.append({"path": "budget/agency/", "title": "Federal agencies: budgets and outlays", "h1": "Agencies",
                  "description": f"Every federal agency in the budget with net outlays for FY{a} and links to its accounts and figures.",
                  "summary": T("agency_index", n=len(ag_pages), since=ACTIVE_SINCE, actual=a), "updated": updated, "breadcrumbs": [("Budget", "budget/")],
                  "tables": [{"title": f"Agencies by FY{a} net outlays", "columns": ["Agency", f"FY{a} net outlays", f"FY{b} request (BA)"],
                              "rows": [[(ag, pth), K(t["outlays"][ai]), K(t["ba"][bi])] for ag, pth, t in agencies_sorted]}],
                  "citation": cite("Agencies", "budget/agency/"), "app": "index.html"})
    pages.append({"path": "budget/function/", "title": "Budget functions and subfunctions of the federal budget", "h1": "Budget functions",
                  "description": f"All budget functions and subfunctions with net outlays for FY{a} and the FY{b} request.",
                  "summary": T("function_index", n=len(o["totals_by_function"]), m=len(o.get("totals_by_subfunction") or {}), actual=a), "updated": updated,
                  "breadcrumbs": [("Budget", "budget/")],
                  "tables": [{"title": f"Functions by FY{a} net outlays", "columns": ["Function", f"FY{a} net outlays", f"FY{b} request (BA)"],
                              "rows": [[(f"{c} {funcs.get(c, '')}", f"budget/function/{c}/"), K(t["outlays"][ai]), K(t["ba"][bi])] for c, t in sorted(o["totals_by_function"].items())]}],
                  "citation": cite("Budget functions", "budget/function/"), "app": "index.html"})
    pages.append({"path": "budget/account/", "title": "Federal budget accounts by agency", "h1": "Budget accounts",
                  "description": f"Federal budget accounts with money since FY{ACTIVE_SINCE}, by agency; each has figures by year, a chart and sources.",
                  "summary": T("account_index", since=ACTIVE_SINCE, n=len(rows), m=len(by_agency)), "updated": updated, "breadcrumbs": [("Budget", "budget/")],
                  "lists": [{"title": "Agencies", "items": [(ag, agency_path[ag], F.tfmt("{n} {n?account:accounts}", n=len(by_agency[ag]))) for ag in sorted(by_agency) if ag in agency_path]}],
                  "citation": cite("Budget accounts", "budget/account/"), "app": "index.html"})
    pages.append({"path": "budget/program/", "title": "Federal programs: registry totals across accounts and Pentagon lines", "h1": "Programs",
                  "description": "Programs such as THAAD, F-35, SNAP and Medicaid as the sum of their named lines or accounts, with what each total leaves out.",
                  "summary": T("program_index", n=len(progs)), "updated": updated, "breadcrumbs": [("Budget", "budget/")],
                  "lists": [{"title": "Programs", "items": [(p["name"], f"budget/program/{p['id']}/", p["kind"]) for p in progs]}],
                  "citation": cite("Programs", "budget/program/"), "app": "index.html"})
    pages.append({"path": "budget/glossary/", "title": "Federal budget glossary: terms explained with examples", "h1": "Glossary",
                  "description": "Budget authority, outlays, obligations, TOA, mandatory and discretionary spending and other budget terms, each with an example from the data.",
                  "summary": T("glossary_index", n=len(ents)), "updated": updated, "breadcrumbs": [("Budget", "budget/")],
                  "lists": [{"title": "Terms", "items": [("How to read a budget number", "budget/how-to-read/", "")] + [(x["term"], f"budget/glossary/{x['id']}/", "") for x in ents]}],
                  "citation": cite("Glossary", "budget/glossary/"), "app": "index.html#glossary/index"})
    if d:
        n_lines = sum(len(v) for v in ex_lines.values())
        pages.append({"path": "budget/defense/", "title": "Pentagon program lines by budget exhibit", "h1": "Defense program lines",
                      "description": f"Every Pentagon program line with money in the FY{d['budget']} exhibits: R-1, P-1, O-1, M-1, C-1 and RF-1.",
                      "summary": T("defense_index", budget=d["budget"], n=n_lines), "updated": updated, "breadcrumbs": [("Budget", "budget/")],
                      "lists": [{"title": "Exhibits", "items": [(ex, f"budget/defense/{F.slug(ex)}/", f"{len(v)} lines") for ex, v in sorted(ex_lines.items())]}],
                      "citation": cite("Defense program lines", "budget/defense/"), "app": "index.html"})
        for ex, v in sorted(ex_lines.items()):
            tot = sum(x[2][2][0] or 0 for x in v)
            v = sorted(v, key=lambda x: -abs(x[2][2][0] or x[2][1][0] or 0))
            pages.append({"path": f"budget/defense/{F.slug(ex)}/", "title": f"{ex} exhibit: Pentagon program lines FY{d['budget']}", "h1": f"{ex} program lines",
                          "description": F.tfmt("All {n} program {n?line:lines}", n=len(v)) + f" with money in the Pentagon's FY{d['budget']} {ex} exhibit, largest request first; request total {K(tot)}.",
                          "summary": T("exhibit", exhibit=ex, n=len(v), budget=d["budget"], total=K(tot)), "updated": updated,
                          "breadcrumbs": [("Budget", "budget/"), ("Defense lines", "budget/defense/")],
                          "tables": [{"title": "Lines, largest request first", "columns": ["Line", "Account", f"FY{d['budget']} request", f"FY{d['budget'] - 1} enacted"],
                                      "rows": [[(f"{r0[DF['title']]} ({k[2]})", pth), full_title(r0), K(amt[2][0]), K(amt[1][0])] for k, r0, amt, pth in v]}],
                          "sources": [dod_src], "citation": cite(f"{ex} program lines", f"budget/defense/{F.slug(ex)}/"), "app": "index.html"})
    rec = (idx.get("reconciliation") or {}).get("omb") or {}
    top_ag = agencies_sorted[:12]
    pages.append({
        "path": "budget/", "title": f"U.S. federal budget database: {F.count(len(rows))} active accounts and {F.count(sum(len(v) for v in ex_lines.values()))} Pentagon program lines",
        "h1": "The U.S. federal budget, account by account",
        "description": f"Free, open federal budget database: {F.count(len(rows))} active accounts, {len(ag_pages)} agencies and {F.count(sum(len(v) for v in ex_lines.values()))} Pentagon program lines, FY{b} request and actuals through FY{a}, with sources.",
        "paragraphs": [dod_split] if dod_split else [],
        "summary": T("hub", name=site["name"], accounts=F.count(len(rows)), lines=F.count(sum(len(v) for v in ex_lines.values())), budget=b, actual=a),
        "updated": updated, "breadcrumbs": [],
        "tables": [{"title": f"Key figures, {ed_label}", "columns": ["Figure", "Value"], "numeric": False, "rows": [
            [f"Total outlays FY{a} (official, net)", K(rec.get("outlays_official_total"))],
            [f"Total outlays FY{e} (OMB estimate)", K(rec.get("outlays_official_total_estimate_year"))],
            [f"Defense request FY{d['budget'] if d else b} (exhibit totals)", F.money(stats.get("dod_request_total_usd"))],
            ["  of which proposed mandatory or reconciliation funding that requires new law", K(dod_prop)]]},
            {"title": f"Largest agencies by FY{a} net outlays", "columns": ["Agency", f"FY{a} net outlays"],
             "rows": [[(ag, pth), K(t["outlays"][ai])] for ag, pth, t in top_ag]}],
        "lists": [{"title": "Browse", "items": [("Agencies", "budget/agency/", f"{len(ag_pages)}"), ("Budget functions and subfunctions", "budget/function/", ""),
                                                ("Budget accounts", "budget/account/", f"{len(rows)}"), ("Programs", "budget/program/", f"{len(progs)}"),
                                                ("Defense program lines", "budget/defense/", f"{sum(len(v) for v in ex_lines.values())}"),
                                                ("Glossary", "budget/glossary/", f"{len(ents)} terms"), ("How to read a budget number", "budget/how-to-read/", ""),
                                                ("Debt, interest and Social Security", "budget/live-figures/", ""),
                                                ("Editions", "budget/edition/", "")]}],
        "sources": [omb_src] + ([dod_src] if dod_src else []), "citation": cite("Federal budget database", "budget/"), "app": "index.html",
        "api": "api/index.json", "api_data": {"edition": cur, "data_date": updated, "base_url": site["base_url"],
                                              "patterns": API_PATTERNS, "sections": {"agencies": len(ag_pages), "accounts": len(rows), "programs": len(progs)}},
        "dataset": ds(["Budget authority", "Outlays", "Total obligation authority"]),
    })
    return site, pages, idx, stats, rec, (a, e, b, cur, updated), len(rows), len(ag_pages), ex_lines, live_lines


QUARTERS = {1: "January–March", 2: "April–June", 3: "July–September", 4: "October–December"}


def live_figures_page(root, idx, site, updated, cite, gloss_ids=()):
    """budget/live-figures/: the three figures at the top of the app as recorded at the last build -> (page, llms lines)."""
    snap = None
    for src in (root / "results" / "live_snapshot.json",):
        if src.exists():
            snap = json.loads(src.read_text())
    snap = snap or idx.get("live_snapshot")
    sm = live_figures.summarize(snap)
    p = live_figures.projections()["social_security"]
    o, c = p["oasi"], p["oasdi_combined"]
    paras, lines, data = [], [], {"social_security": p}
    if sm:
        dbt, it = sm["debt"], sm.get("interest")
        if dbt.get("rate_per_second") is not None:
            paras.append(T("live_debt", total=F.money(dbt["total"]), date=dbt["date"], held=F.money(dbt["held_by_public"]),
                           intra=F.money(dbt["intragovernmental"]), change=F.money(dbt["total"] - dbt["year_ago_total"]),
                           per_sec=F.money(dbt["rate_per_second"]), per_day=F.money(dbt["rate_per_second"] * 86400)))
        if it and it.get("rate_per_second") is not None and it["categories_known"]:
            paras.append(T("live_interest", fy=it["fiscal_year"], month=it["month"], fytd=F.money(it["fytd"]), public=F.money(it["public"]),
                           gas=F.money(it["intragovernmental"]), year=F.money(it["past_12_months"]), per_sec=F.money(it["rate_per_second"])))
            paras.append(T("live_interest_note"))
        data.update({"debt": dbt, "interest": it, "recorded_utc": sm["fetched_utc"]})
    else:
        paras.append(T("live_none"))
    paras.append(T("live_ss", year=p["report_year"], quarter=f"{QUARTERS[o['depletion_quarter']]} {o['depletion_year']}", pct=o["payable_percent_after"],
                   quarter2=f"{QUARTERS[c['depletion_quarter']]} {c['depletion_year']}", pct2=c["payable_percent_after"]))
    lines = [f"- {x}" for x in paras]
    page = {
        "path": "budget/live-figures/", "title": "U.S. national debt, interest on the debt and Social Security trust fund projection",
        "h1": "National debt, interest on the debt and the Social Security trust fund",
        "description": "Total public debt, debt held by the public, interest on the debt and the Social Security Trustees' trust fund projection, with sources and how the app's live estimates are calculated.",
        "summary": T("live", fetched=(sm or {}).get("fetched_utc") or "n/a"), "paragraphs": paras, "updated": updated,
        "breadcrumbs": [("Budget", "budget/")],
        "sources": [("Debt to the Penny (U.S. Treasury)", "https://fiscaldata.treasury.gov/datasets/debt-to-the-penny/"),
                    ("Interest Expense on the Debt Outstanding (U.S. Treasury)", "https://fiscaldata.treasury.gov/datasets/interest-expense-debt-outstanding/"),
                    (f"{p['report_year']} Social Security Trustees Report", p["source_url"])],
        # glossary pages come from the edition's glossary: entries added since it was built are linked from the next one
        "related": [(f"Glossary: {t}", f"budget/glossary/{g}/") for t, g in (("debt held by the public", "debt-held-by-public"),
                    ("interest on the debt", "interest-on-the-debt"), ("trust fund depletion", "trust-fund-depletion"), ("net interest", "net-interest"),
                    ("deficit vs debt", "deficit-vs-debt")) if g in gloss_ids],
        "citation": cite("National debt, interest on the debt and the Social Security trust fund", "budget/live-figures/"), "app": "index.html",
        "api": "api/live-figures.json", "api_data": {**data, "page": site["base_url"] + "budget/live-figures/"},
    }
    return page, lines


API_PATTERNS = {
    "account": "budget/account/<federal-account>/  ·  api/account/<federal-account>.json",
    "agency": "budget/agency/<agency-slug>/  ·  api/agency/<agency-slug>.json",
    "function": "budget/function/<code>/  ·  api/function/<code>.json",
    "subfunction": "budget/subfunction/<code>/  ·  api/subfunction/<code>.json",
    "program": "budget/program/<id>/  ·  api/program/<id>.json",
    "defense line": "budget/defense/<exhibit>/<account>-<line-id>/  ·  api/defense/<exhibit>/<account>-<line-id>.json",
    "glossary": "budget/glossary/<id>/  ·  api/glossary/<id>.json",
    "edition": "budget/edition/fy<year>/  ·  api/edition/fy<year>.json",
}


def _dod_prop(idx):
    d = idx.get("dod")
    if not d:
        return 0
    DF = {f: i for i, f in enumerate(d["fields"])}
    return sum((r[DF["amounts"]][2][2] or 0) for r in d["rows"] if not r[DF["memo"]])


def llms_texts(site, idx, stats, rec, meta, n_accts, n_ag, ex_lines, pages, live_lines=()):
    a, e, b, cur, updated = meta
    base = site["base_url"]
    K = lambda v: F.money(None if v is None else v * 1000)  # noqa: E731
    key = [f"- Total federal outlays FY{a} (official, net of offsetting receipts): {K(rec.get('outlays_official_total'))}",
           f"- Total federal outlays FY{e} (OMB estimate): {K(rec.get('outlays_official_total_estimate_year'))}",
           f"- Defense request FY{idx['dod']['budget'] if idx.get('dod') else b} (Pentagon exhibit totals, memo lines excluded): {F.money(stats.get('dod_request_total_usd'))}, "
           f"of which {K(_dod_prop(idx))} is proposed mandatory or reconciliation funding that requires new law",
           f"- Accounts with money since FY{ACTIVE_SINCE}: {n_accts}; agencies: {n_ag}; Pentagon program lines with money: {sum(len(v) for v in ex_lines.values())}"]
    head = f"""# {site['name']}

> Free, open database of the U.S. federal budget: every budget account in OMB's Public Budget Database (budget
> authority and outlays by year), every Pentagon program line in the R-1, P-1, O-1, M-1, C-1 and RF-1 exhibits,
> registry totals for programs such as THAAD, F-35, SNAP and Medicaid, and a glossary. Rebuilt weekly from the
> official files and validated before publishing. Current edition: FY{cur} (data of {updated}).

## Key figures (FY{cur} edition, generated from the data)

{chr(10).join(key)}

## Debt, interest and Social Security (as recorded at the last build; live in the app)

{chr(10).join(live_lines)}
- Page: {base}budget/live-figures/

## How to cite

Yobie Benjamin, Federal Budget Explorer, FY{cur} edition (data of {updated}), {base}. Each page carries its own
citation line. Underlying sources: OMB Public Budget Database; Department of Defense budget exhibits
(comptroller); USAspending.gov and the Treasury's Fiscal Data API for live figures in the app.

## Read before quoting a number

- Budget authority (what may be spent) and outlays (what was spent) are different measures; Pentagon lines are
  total obligation authority (TOA). Years have a status: actual, estimate, enacted or request (proposed).
- Accounts and lines are gross; agency and function totals are net of offsetting receipts. Never add search
  results: lines sit inside accounts, accounts inside agencies and functions.
- {base}budget/how-to-read/ lists the eight questions to ask of any figure.
- Page-load count: each page loads one image from hits.sh (open source) that counts page loads (not people;
  bots included) and shows the site total; the image request sends hits.sh the visitor's IP address. The site sets
  no cookies. Per-day counts: https://hits.sh/yobiebenjamin.github.io/federal-budget-explorer/

## Pages and JSON (static, no JavaScript needed)

- Hub: {base}budget/   ·  machine index: {base}api/index.json
""" + "".join(f"- {k}: {base}{v.split('  ·  ')[0]}  ·  {base}{v.split('  ·  ')[1]}\n" for k, v in API_PATTERNS.items()) + f"""- Full data: {base}results/FY{cur}/index.json, {base}results/FY{cur}/budget_accounts.csv.gz, {base}results/FY{cur}/defense_lines.csv.gz
- Sitemap: {base}sitemap.xml
- Interactive app (search, compare, live contracts and grants): {base}
"""
    full = head + "\n## All pages\n\n" + "".join(f"- {p['h1']}: {base}{p['path']}\n" for p in sorted(pages, key=lambda x: x["path"]))
    return head, full


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT))
    args = ap.parse_args()
    root = Path(args.root)
    site, pages, idx, stats, rec, meta, n_accts, n_ag, ex_lines, live_lines = build(root)
    for k, t in TEMPLATES.items():
        bad = F.lint(re.sub(r"\{\w+\}", " ", t))
        if bad:
            raise SystemExit(f"template {k}: judgment word(s) {bad}")
    head, full = llms_texts(site, idx, stats, rec, meta, n_accts, n_ag, ex_lines, pages, live_lines)
    a, e, b, cur, updated = meta
    hub = next(p for p in pages if p["path"] == "budget/")
    F.update_marked(root / "index.html", "<!-- GENERATED: head (findability_pages.py) -->", "<!-- END GENERATED: head -->",
                    # the counts come from the data, as on the hub (no "every account" claim)
                    F.home_head(site, "Federal Budget Explorer: " + hub["title"].split(": ", 1)[-1].replace("active accounts", "active federal budget accounts"),
                                hub["description"].rstrip(".") + "; programs, a glossary and live contracts and grants. "
                                "Each figure links to its official source.",
                                {**hub, "path": ""}))
    F.update_hits(root / "index.html", site)     # the page-load counter image at the bottom of the footer
    sums = F.write_site(root, site, pages, head, full)
    kinds = {}
    for p in pages:
        parts = p["path"].split("/")
        kinds[parts[1] if len(parts) > 2 and parts[1] else "hub"] = kinds.get(parts[1] if len(parts) > 2 and parts[1] else "hub", 0) + 1
    print(f"findability: {len(pages)} pages, {len(sums)} files; by type: {json.dumps(kinds, sort_keys=True)}")


if __name__ == "__main__":
    main()
