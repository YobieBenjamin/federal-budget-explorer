"""Program registry resolution (docs/COMPARE_METHOD.md, 1.3 and 1.4).

resolve(registry, idx, derived, prev_idx) -> (programs_block, review_items)
Amounts are thousands of dollars, as in the index. Nothing here is typed by hand: every amount comes from the
edition's index (or, for benefit-only figures, from USAspending program activity fetched at build time)."""
from __future__ import annotations

import re

SLOTS = ("actual", "enacted", "request")


def _fields(block):
    return {f: i for i, f in enumerate(block["fields"])}


def _dod_matches(comp, idx):
    d = idx.get("dod")
    if not d:
        return []
    F = _fields(d)
    out = []
    for r in d["rows"]:
        if comp["type"] == "line":
            if (r[F["exhibit"]], r[F["account"]], r[F["line_id"]]) == (comp["exhibit"], comp["account"], comp["line_id"]):
                out.append(r)
        else:   # lines_matching
            if comp.get("exhibit") and r[F["exhibit"]] != comp["exhibit"]:
                continue
            if comp.get("account") and r[F["account"]] != comp["account"]:
                continue
            if comp.get("account_title_regex") and not re.search(comp["account_title_regex"], r[F["account_title"]]):
                continue
            if comp.get("not_account_title_regex") and re.search(comp["not_account_title_regex"], r[F["account_title"]]):
                continue
            if comp.get("title_regex") and not re.search(comp["title_regex"], r[F["title"]]):
                continue
            out.append(r)
    return [r for r in out if not (F.get("memo") is not None and r[F["memo"]])]


def _omb_accounts(fa, idx):
    o = idx["omb"]
    F = _fields(o)
    return [r for r in o["rows"] if r[F["federal_account"]] == fa and r[F["account_type"]] != "receipt"]


def component_label(c):
    t = c["type"]
    if t == "line":
        return f"{c['exhibit']} {c['account']} {c['line_id']}"
    if t == "lines_matching":
        bits = [c.get("exhibit", ""), c.get("account", ""), c.get("account_title_regex", ""), c.get("title_regex", "")]
        return "lines matching " + " ".join(b for b in bits if b)
    if t == "account":
        return f"account {c['federal_account']}"
    if t == "agency":
        return f"agency {c['agency']} (net)"
    if t == "function":
        return f"function {c['code']} (net)"
    return t


def _comp_key(c):
    return (c["type"],) + tuple(sorted((k, str(v)) for k, v in c.items() if k != "type"))


def resolve(registry, idx, derived=None, prev_idx=None):
    o, d = idx.get("omb"), idx.get("dod")
    year = (o or d)["budget"]
    review, out = [], []
    seen = {}
    for p in registry.get("programs", []):
        comps, measures_years = [], None
        dod_years = [d["budget"] - 2, d["budget"] - 1, d["budget"]] if d else []
        omb_years = o["years"] if o else []
        has_lines = has_omb = False
        series = {"outlays": {}, "ba": {}}
        split = {"disc": {}, "mand": {}, "plan": {}}
        mand = {"ba": {}, "outlays": {}}
        contrib = {}
        for c in p["components"]:
            key = _comp_key(c)
            if key in seen:
                review.append(f"program '{p['id']}': component {component_label(c)} is also in '{seen[key]}' (a component may belong to one program only)")
            seen[key] = p["id"]
            entry = {"label": component_label(c), "type": c["type"], "status": "missing", "refs": []}
            if c["type"] in ("line", "lines_matching"):
                rows = _dod_matches(c, idx)
                has_lines = True
                if rows:
                    F = _fields(d)
                    vals = [0.0, 0.0, 0.0]
                    for r in rows:
                        entry["refs"].append(f"{r[F['exhibit']]}/{r[F['account']]}/{r[F['line_id']]}")
                        for j in range(3):
                            t, dsc, mnd, pln = r[F["amounts"]][j]
                            if t is not None:
                                y = dod_years[j]
                                series["ba"][y] = series["ba"].get(y, 0) + t
                                vals[j] += t
                                contrib.setdefault(y, []).append(entry["label"])
                                for k, v in (("disc", dsc), ("mand", mnd), ("plan", pln)):
                                    if v is not None:
                                        split[k][y] = split[k].get(y, 0) + v
                    entry["status"] = "found" if any(vals) else "zero"
                    entry["amounts"] = {s: round(v) for s, v in zip(SLOTS, vals)}
                    entry["refs"] = sorted(set(entry["refs"]))
            else:
                has_omb = True
                arrays = None
                if c["type"] == "account":
                    rows = _omb_accounts(c["federal_account"], idx) if o else []
                    if rows:
                        F = _fields(o)
                        arrays = {"ba": [sum(r[F["ba"]][i] for r in rows) for i in range(len(omb_years))],
                                  "outlays": [sum(r[F["outlays"]][i] for r in rows) for i in range(len(omb_years))]}
                        for m, f in (("ba", "ba_mandatory"), ("outlays", "outlays_mandatory")):
                            for r in rows:
                                arr = r[F[f]] if r[F[f]] is not None else ([0] * len(omb_years) if r[F["bea"]] == "Discretionary" else (r[F[m]] if r[F["bea"]] == "Mandatory" else None))
                                if arr is None:
                                    continue
                                for i, y in enumerate(omb_years):
                                    mand[m][y] = mand[m].get(y, 0) + arr[i]
                        entry["refs"] = [c["federal_account"]]
                elif c["type"] == "agency":
                    t = (o.get("totals_by_agency") or {}).get(c["agency"]) if o else None
                    if t:
                        arrays = t
                        entry["refs"] = [c["agency"]]
                elif c["type"] == "function":
                    t = (o.get("totals_by_function") or {}).get(c["code"]) if o else None
                    if t:
                        arrays = t
                        entry["refs"] = [c["code"]]
                if arrays:
                    for m in ("ba", "outlays"):
                        for i, y in enumerate(omb_years):
                            series[m][y] = series[m].get(y, 0) + arrays[m][i]
                    for y in omb_years:
                        contrib.setdefault(y, []).append(entry["label"])
                    entry["status"] = "found" if any(arrays["ba"]) or any(arrays["outlays"]) else "zero"
            if c["type"] == "lines_matching" and entry["status"] == "missing":
                entry["status"] = "none matched"      # a title pattern that matches nothing this year is not an error
            elif entry["status"] != "found":
                review.append(f"program '{p['id']}': component {entry['label']} is {entry['status']} in the FY{year} edition")
            if c.get("confirm"):
                entry["confirm"] = c["confirm"]
                review.append(f"program '{p['id']}': component {entry['label']}: {c['confirm']}")
            if c.get("note"):
                entry["note"] = c["note"]
            comps.append(entry)
        if has_lines and has_omb:
            review.append(f"program '{p['id']}' mixes defense lines and OMB accounts; only budget authority/TOA years they share are comparable")
        # measures every component shares: OMB accounts have outlays and BA for all years; lines have TOA (as BA) for 3 years
        measures = {}
        if has_omb and not has_lines:
            measures = {m: {str(y): round(series[m][y]) for y in omb_years if y in series[m]} for m in ("outlays", "ba")}
            measures = {m: v for m, v in measures.items() if v}     # nothing found: no measure (shown as missing)
        elif has_lines and not has_omb:
            measures = {"ba": {str(y): round(series["ba"][y]) for y in dod_years if y in series["ba"]}}
            measures = {m: v for m, v in measures.items() if v}
        else:
            common = [y for y in dod_years if y in series["ba"]]
            measures = {"ba": {str(y): round(series["ba"][y]) for y in common}}
        entry = {
            "id": p["id"], "name": p["name"], "kind": p["kind"], "aliases": p.get("aliases", []),
            "components": comps, "measures": measures, "basis": "lines" if has_lines and not has_omb else "accounts" if has_omb and not has_lines else "mixed",
            "split": {k: {str(y): round(v) for y, v in s.items()} for k, s in split.items()} if has_lines else None,
            "mandatory": {m: {str(y): round(v) for y, v in s.items()} for m, s in mand.items()} if has_omb and any(mand.values()) else None,
            "contributors": {str(y): sorted(set(v)) for y, v in contrib.items()},
            "excludes": p.get("excludes", ""), "caveat": p.get("caveat", ""), "measure_note": p.get("measure_note", ""),
            "sources": p.get("sources", []), "reviewed_for_budget_year": p.get("reviewed_for_budget_year"),
            "reviewed": p.get("reviewed_for_budget_year") == year,
        }
        if not entry["reviewed"]:
            review.append(f"program '{p['id']}' not reviewed for FY{year} (reviewed_for_budget_year = {p.get('reviewed_for_budget_year')}); shown with a 'not reviewed' badge")
        cc = p.get("cross_check")
        if cc and d and "ba" in measures:
            slot_year = {"actual": d["budget"] - 2, "enacted": d["budget"] - 1, "request": d["budget"]}[cc["year_slot"]]
            if cc.get("for_budget_year", 2027) == d["budget"]:
                v = measures["ba"].get(str(slot_year))
                if v is not None and cc["total_usd"]:
                    diff = (v * 1000 - cc["total_usd"]) / cc["total_usd"]
                    entry["cross_check"] = {**cc, "difference_pct": round(100 * diff, 2)}
                    if abs(diff) > 0.03:
                        review.append(f"program '{p['id']}': FY{slot_year} total differs {100 * diff:.1f}% from the cross-check ({cc['source']})")
        bo = p.get("benefit_only")
        if bo:
            pa = ((derived or {}).get("program_activity") or {}).get(bo["federal_account"])
            if pa and pa.get("activities"):
                rx = re.compile(bo["program_activity_regex"], re.I)
                hits = [a for a in pa["activities"] if rx.search(a["name"])]
                if hits:
                    entry["benefit_only"] = {"measure": "obligations", "fiscal_year": pa["fiscal_year"],
                                             "amount": round(sum(a["obligations"] for a in hits)),
                                             "activities": [a["name"] for a in hits], "source": pa["source"],
                                             "fetched": pa.get("fetched"), "stale": pa.get("stale", False),
                                             "cross_check_url": bo.get("cross_check_url")}
                else:
                    review.append(f"program '{p['id']}': no program activity matches /{bo['program_activity_regex']}/ in {bo['federal_account']}")
            else:
                entry["benefit_only_unavailable"] = "USAspending program-activity figures were not fetched for this edition"
            if "benefit_only" not in entry:
                # without program-activity figures the amounts are the whole account's: never present them as the program
                rows = _omb_accounts(bo["federal_account"], idx) if o else []
                acct = rows[0][_fields(o)["account"]] if rows else bo["federal_account"]
                short = re.sub(r"\s*\(.*\)\s*$", "", p["name"])
                entry["account_only"] = {
                    "federal_account": bo["federal_account"], "account": acct,
                    "label": p.get("account_label") or f"{acct} ({bo['federal_account']}, which includes {short})",
                    "reason": "account total, not program-only: program-activity figures were not available for this edition"}
        if prev_idx and prev_idx.get("programs"):
            old = next((x for x in prev_idx["programs"].get("items", []) if x["id"] == p["id"]), None)
            if old and "ba" in measures and "ba" in old.get("measures", {}):
                common = set(measures["ba"]) & set(old["measures"]["ba"])
                for y in sorted(common):
                    a, b = old["measures"]["ba"][y], measures["ba"][y]
                    if a and abs(b - a) / abs(a) > 0.5:
                        review.append(f"program '{p['id']}': FY{y} budget authority moved {100 * (b - a) / abs(a):+.0f}% from the previous build")
        out.append(entry)
    return {"items": out, "glossary_example": registry.get("glossary_example"), "budget_year": year}, review
