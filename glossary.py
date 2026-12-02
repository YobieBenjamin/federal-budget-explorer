"""Glossary build (docs/COMPARE_METHOD.md, Part 3): fills example templates from the edition's index, lints the
hand-written text, and writes GLOSSARY.md.

Tokens ({{...}}), all resolved against one edition:
  y.actual | y.estimate | y.enacted | y.request, optionally +N / -N
  acct:<federal account>.name|fa|ba[Y]|outlays[Y]|ba_mandatory[Y]        (Y: a y.* expression)
  line:<exhibit>/<account>/<line id>.title|org|account_title|total[S]|disc[S]|mand[S]|plan[S]   (S: actual|enacted|request)
  linesum:<DoD account>.total[S]          fn:<code>.name|ba[Y]|outlays[Y]          subfn:<code>.ba[Y]|outlays[Y]|ba_discretionary[Y]
  agency:<name>.ba[Y]|outlays[Y] (net)    agencygross:<name>.ba[Y]|outlays[Y]     onoff:<On-budget|Off-budget>.outlays[Y]
  bea:<category>.ba[Y]|outlays[Y]         stat:<stats key>     statex:<stats key>.<sub key>     rec:<reconciliation.omb key>
  tie:<federal account>.difference|dod_lines|omb_budget_authority      prog:<id>.name|ba[S or Y]
  real:<acct/fn token>  pctgdp:<token>  percap:<token>   (need derived measures; unresolved without them)
  cond:<flag>  (the example is used only if index flag is true, else example_unavailable)
  live:<key>   (filled in the browser from live APIs; kept as a placeholder)
A token that does not resolve drops the entry's example (warning, never a block)."""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOKEN = re.compile(r"\{\{([^}]+)\}\}")


def money(dollars):
    if dollars is None:
        return "n/a"
    v = float(dollars)
    if v == 0:
        return "$0"
    a, s = abs(v), "−$" if v < 0 else "$"
    if a >= 1e12:
        return f"{s}{a / 1e12:.2f}T" if a < 1e13 else f"{s}{a / 1e12:.1f}T"
    if a >= 1e9:
        return f"{s}{a / 1e9:.0f}B" if a >= 1e11 else f"{s}{a / 1e9:.1f}B" if a >= 1e10 else f"{s}{a / 1e9:.2f}B"
    if a >= 1e6:
        return f"{s}{a / 1e6:.1f}M"
    if a >= 1e3:
        return f"{s}{math.floor(a / 1e3 + 0.5)}K"      # half up, as JavaScript's Math.round
    return f"{s}{math.floor(a + 0.5)}"


class Unresolved(Exception):
    pass


class Resolver:
    def __init__(self, idx, stats, derived=None):
        self.idx, self.stats, self.derived = idx, stats or {}, derived or {}
        o, d = idx.get("omb"), idx.get("dod")
        base = (o or d)["budget"]
        self.years = {"actual": base - 2, "estimate": base - 1, "enacted": (d["budget"] - 1) if d else base - 1,
                      "request": base}
        self.o, self.d = o, d
        self.dyears = [d["budget"] - 2, d["budget"] - 1, d["budget"]] if d else []

    # ---- helpers
    def year(self, expr):
        expr = expr.strip()
        if re.fullmatch(r"\d{4}", expr):
            return int(expr)
        m = re.fullmatch(r"y\.(actual|estimate|enacted|request)([+-]\d+)?", expr)
        if not m:
            raise Unresolved(f"bad year {expr}")
        return self.years[m.group(1)] + int(m.group(2) or 0)

    def slot(self, s):
        s = s.strip()
        if s in ("actual", "enacted", "request"):
            return ["actual", "enacted", "request"].index(s)
        y = self.year(s)
        if y in self.dyears:
            return self.dyears.index(y)
        raise Unresolved(f"year {y} not in the defense exhibits")

    def oyi(self, y):
        if not self.o or y not in self.o["years"]:
            raise Unresolved(f"year {y} not in OMB data")
        return self.o["years"].index(y)

    def acct_rows(self, fa):
        F = {f: i for i, f in enumerate(self.o["fields"])}
        rows = [r for r in self.o["rows"] if r[F["federal_account"]] == fa]
        if not rows:
            raise Unresolved(f"account {fa} not found")
        return F, rows

    def lines(self, ex, acct, lid=None):
        if not self.d:
            raise Unresolved("no defense lines")
        F = {f: i for i, f in enumerate(self.d["fields"])}
        rows = [r for r in self.d["rows"] if r[F["exhibit"]] == ex or ex is None]
        rows = [r for r in rows if r[F["account"]] == acct and (lid is None or r[F["line_id"]] == lid) and not r[F["memo"]]]
        if not rows:
            raise Unresolved(f"line {ex}/{acct}/{lid} not found")
        return F, rows

    @staticmethod
    def field_index(spec):
        m = re.fullmatch(r"(\w+)(?:\[(.+)\])?", spec)
        if not m:
            raise Unresolved(f"bad field {spec}")
        return m.group(1), m.group(2)

    # ---- values (dollars, or text)
    def value(self, tok):
        kind, _, rest = tok.partition(":")
        if tok.startswith("y."):
            return str(self.year(tok))
        if kind == "acct":
            fa, _, spec = rest.partition(".")
            F, rows = self.acct_rows(fa)
            f, arg = self.field_index(spec)
            if f == "name":
                return rows[0][F["account"]]
            if f == "fa":
                return fa
            i = self.oyi(self.year(arg))
            if f in ("ba", "outlays"):
                return ("$", sum(r[F[f]][i] for r in rows) * 1000)
            if f in ("ba_mandatory", "ba_discretionary"):
                tot = 0
                for r in rows:
                    arr = r[F["ba_mandatory"]]
                    m = arr[i] if arr is not None else (r[F["ba"]][i] if r[F["bea"]] == "Mandatory" else 0)
                    tot += m if f == "ba_mandatory" else r[F["ba"]][i] - m
                return ("$", tot * 1000)
        if kind == "line":
            ref, _, spec = rest.rpartition(".")
            ex, acct, lid = ref.split("/")
            F, rows = self.lines(ex, acct, lid)
            f, arg = self.field_index(spec)
            if f == "title":
                return rows[0][F["title"]]
            if f == "org":
                return {"A": "Army", "N": "Navy", "F": "Air Force", "M": "Marine Corps"}.get(rows[0][F["organization"]], rows[0][F["organization"]])
            if f == "account_title":
                return rows[0][F["account_title"]]
            j, p = self.slot(arg), ["total", "disc", "mand", "plan"].index(f)
            vals = [r[F["amounts"]][j][p] for r in rows]
            if all(v is None for v in vals):
                raise Unresolved(f"{tok}: not reported")
            return ("$", sum(v or 0 for v in vals) * 1000)
        if kind == "linesum":
            acct, _, spec = rest.partition(".")
            F, rows = self.lines(None, acct)
            f, arg = self.field_index(spec)
            j = self.slot(arg)
            return ("$", sum(r[F["amounts"]][j][0] or 0 for r in rows) * 1000)
        if kind in ("fn", "subfn", "agency", "agencygross", "onoff", "bea"):
            m = re.fullmatch(r"(.*?)\.((?:name|ba|outlays|ba_discretionary)(?:\[.+\])?)", rest)
            if not m:
                raise Unresolved(f"bad token {tok}")
            key, spec = m.group(1), m.group(2)
            table = {"fn": "totals_by_function", "subfn": "totals_by_subfunction", "agency": "totals_by_agency",
                     "agencygross": "gross_by_agency", "onoff": "totals_by_on_off_budget", "bea": "totals_by_bea"}[kind]
            f, arg = self.field_index(spec)
            if f == "name":
                return (self.o.get("functions") or {}).get(key) or (_ for _ in ()).throw(Unresolved(tok))
            if f == "ba_discretionary":
                t = (self.o.get("totals_by_subfunction_bea") or {}).get(f"{key}|Discretionary")
                f = "ba"
            else:
                t = (self.o.get(table) or {}).get(key)
            if not t:
                raise Unresolved(f"{kind} {key} not found")
            return ("$", t[f][self.oyi(self.year(arg))] * 1000)
        if kind == "stat":
            v = self.stats.get(rest)
            if v is None:
                raise Unresolved(f"stat {rest}")
            return ("$", v) if rest.endswith("_usd") else str(v)
        if kind == "statex":
            k, _, sub = rest.partition(".")
            v = (self.stats.get(k) or {}).get(sub)
            if v is None:
                raise Unresolved(tok)
            return ("$", v) if k.endswith("_usd") else str(v)
        if kind == "rec":
            v = ((self.idx.get("reconciliation") or {}).get("omb") or {}).get(rest)
            if v is None:
                raise Unresolved(tok)
            return ("$", v * 1000)
        if kind == "tie":
            fa, _, f = rest.partition(".")
            row = next((r for r in (self.idx.get("reconciliation") or {}).get("dod_vs_omb", []) if r["federal_account"] == fa), None)
            if not row:
                raise Unresolved(tok)
            return ("$", row[f] * 1000)
        if kind == "prog":
            pid, _, spec = rest.partition(".")
            p = next((x for x in (self.idx.get("programs") or {}).get("items", []) if x["id"] == pid), None)
            if not p:
                raise Unresolved(tok)
            f, arg = self.field_index(spec)
            if f == "name":
                return p["name"]
            y = self.dyears[self.slot(arg)] if arg in ("actual", "enacted", "request") else self.year(arg)
            v = (p["measures"].get(f) or {}).get(str(y))
            if v is None or any(c["status"] == "missing" for c in p["components"]):
                raise Unresolved(tok)
            return ("$", v * 1000)
        if kind in ("real", "pctgdp", "percap"):
            inner = self.value(rest)
            if not isinstance(inner, tuple):
                raise Unresolved(tok)
            y = int(re.search(r"\[(.+)\]", rest) and self.year(re.search(r"\[(.+)\]", rest).group(1)))
            h = (self.derived.get("hist10_1") or {}).get("values") or {}
            if kind == "real":
                idx = h.get("chained_price_index") or {}
                a, b = idx.get(str(y)), idx.get(str(self.years["request"]))
                if not a or not b:
                    raise Unresolved(tok)
                return ("$", inner[1] * b / a)
            if kind == "pctgdp":
                g = (h.get("gdp_billions") or {}).get(str(y))
                if not g:
                    raise Unresolved(tok)
                return f"{100 * inner[1] / (g * 1e9):.1f}%"
            pop = ((self.derived.get("population") or {}).get("values") or {}).get(str(y))
            if not pop:
                raise Unresolved(tok)
            return f"${inner[1] / pop:,.0f}"
        raise Unresolved(f"unknown token {tok}")

    def fill(self, text):
        def sub(m):
            tok = m.group(1).strip()
            if tok.startswith("live:"):
                return "{{" + tok + "}}"     # the browser fills it from the live API
            if tok.startswith("cond:"):
                if not (self.d or {}).get(tok[5:]) and not (self.o or {}).get(tok[5:]):
                    raise Unresolved(f"condition {tok[5:]} false")
                return ""
            v = self.value(tok)
            return money(v[1]) if isinstance(v, tuple) else str(v)
        return TOKEN.sub(sub, text)


def build(glossary, idx, stats, derived=None):
    """-> (built glossary dict for the site, warnings)"""
    r = Resolver(idx, stats, derived)
    warns, entries = [], []
    for e in glossary["entries"]:
        out = {k: e[k] for k in ("id", "term", "definition", "why", "mistake", "see_also") if k in e}
        try:
            out["example"] = r.fill(e["example"]) if e.get("example") else ""
        except Unresolved as x:
            out["example"] = e.get("example_unavailable", "")
            if not e.get("example_unavailable"):
                warns.append(f"glossary '{e['id']}': example dropped ({x})")
        entries.append(out)
    how = glossary.get("how_to_read", {})
    we = how.get("worked_example")
    worked = None
    if we:
        try:
            worked = {"title": r.fill(we["title"]), "steps": [r.fill(s) for s in we["steps"]], "sentence": r.fill(we["sentence"]),
                      "program": we["program"]}
        except Unresolved as x:
            warns.append(f"glossary worked example ({we['program']}): unresolved ({x}); published without numbers")
            worked = {"title": "Worked example", "steps": [s["a"] for s in how.get("steps", [])], "sentence": "", "program": None}
    return {"entries": entries, "how_to_read": {"intro": how.get("intro", ""), "steps": how.get("steps", []), "worked_example": worked},
            "budget_year": r.years["request"]}, warns


def lint(glossary):
    """Blocking checks on the hand-written text -> list of problems."""
    probs = []
    ids = {e["id"] for e in glossary["entries"]}
    for req in glossary.get("required", []):
        if req not in ids:
            probs.append(f"required entry missing: {req}")
    allowed = re.compile(r"FY\{\{[^}]+\}\}|FY\d{4}|\b\d{3}-\d{4}\b|\b(?:P|R|O|M|C|RF)-1\b|P\.L\. \d+-\d+|\b0\d\d\b|\b\d{3}\b(?= \()")
    banned = [w.lower() for w in glossary.get("banned_words", [])]
    for e in glossary["entries"]:
        for k in ("term", "definition", "why", "mistake"):
            t = e.get(k, "")
            if re.search(r"\d", allowed.sub("", t)):
                probs.append(f"{e['id']}.{k}: digits are not allowed outside fiscal-year labels and codes")
        ex = TOKEN.sub("", e.get("example", "") + " " + e.get("example_unavailable", ""))
        if re.search(r"\$\s*\d|\d+(\.\d+)?\s*(billion|million|trillion)\b|\b\d+(\.\d+)?[BMT]\b", ex):
            probs.append(f"{e['id']}.example: literal dollar amount (use a token)")
        for s in e.get("see_also", []):
            if s not in ids:
                probs.append(f"{e['id']}.see_also: unknown id {s}")
        text = " ".join(str(e.get(k, "")) for k in ("term", "definition", "why", "mistake", "example", "example_unavailable")).lower()
        text = TOKEN.sub(" ", text)
        for w in banned:
            if re.search(rf"\b{re.escape(w)}\b", text):
                probs.append(f"{e['id']}: judgment word '{w}'")
    we = (glossary.get("how_to_read") or {}).get("worked_example") or {}
    for s in [we.get("title", ""), we.get("sentence", "")] + list(we.get("steps", [])):
        if re.search(r"\$\s*\d", TOKEN.sub("", s)):
            probs.append("worked example: literal dollar amount (use a token)")
    return probs


def markdown(built, edition_year):
    lines = ["# Glossary", "",
             f"Generated from `glossary.json` and the FY{edition_year} edition's data. Every example number comes from the data; "
             "do not edit this file by hand.", "", "## How to read a budget number", "", built["how_to_read"]["intro"], ""]
    for i, s in enumerate(built["how_to_read"]["steps"], 1):
        lines.append(f"{i}. **{s['q']}** {s['a']} (see [{s['see']}](#{s['see']}))")
    we = built["how_to_read"].get("worked_example")
    if we and we.get("sentence"):
        lines += ["", f"**{we['title']}**", ""] + [f"{i}. {s}" for i, s in enumerate(we["steps"], 1)] + ["", f"> {we['sentence']}"]
    lines += ["", "## Terms", ""]
    for e in sorted(built["entries"], key=lambda x: x["term"].lower()):
        lines += [f"### {e['term']}", f'<a id="{e["id"]}"></a>', "", e["definition"], "", f"*Why it matters.* {e['why']}", ""]
        if e.get("example"):
            ex = TOKEN.sub(lambda m: "(live figure on the site)", e["example"])
            lines += [f"*Example.* {ex}", ""]
        lines += [f"*Common mistake.* {e['mistake']}", "",
                  "See also: " + ", ".join(f"[{s}](#{s})" for s in e.get("see_also", [])), ""]
    return "\n".join(lines) + "\n"


def load():
    return json.loads((ROOT / "glossary.json").read_text())
