#!/usr/bin/env python3
"""Lint (blocking): the hand-written text and registries that the site and the build depend on.

  1. glossary.json: required terms, no literal dollar amounts in examples, no judgment words, valid links
  2. compare.js: the sentence templates contain no judgment words (glossary.json banned_words)
  3. no fiscal year typed into the site code or into the README outside its generated block
     (edition-specific prose belongs in editions/FY<year>/)
  4. programs.json: unique ids and aliases, valid component types, no component in two programs,
     every program says what it excludes
  5. the CI workflow never sets BUDGET_FIRST_BUILD or BUDGET_DERIVED_FIXTURES

Run: python3 tests/lint.py   (exit 1 on any problem)"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import glossary  # noqa: E402

problems = []
G = json.loads((ROOT / "glossary.json").read_text())

# 1. glossary
problems += [f"glossary: {p}" for p in glossary.lint(G)]

# 2. compare templates
banned = [w.lower() for w in G.get("banned_words", [])]
for jsf in ("compare.js", "counters.js"):
    js = (ROOT / jsf).read_text()
    m = re.search(r"const TEMPLATES = \{(.*?)\n  \};", js, re.S)
    if not m:
        problems.append(f"{jsf}: TEMPLATES block not found")
        continue
    for key, text in re.findall(r'(\w+): "((?:[^"\\]|\\.)*)"', m.group(1)):
        low = re.sub(r"\{\w+\}", " ", text).lower()
        for w in banned + ["compounding", "skyrocket", "exploding", "crisis"]:
            if re.search(rf"(?<!-)\b{re.escape(w)}\b", low):     # "program-only" is a measure name
                problems.append(f"{jsf} template {key}: judgment word '{w}'")

# 3. fiscal years typed into code or README prose
YEAR = re.compile(r"\bFY ?20[2-9]\d\b|(?<![\d.\-/])20[2-9]\d(?![\d])")
for f in ("app.js", "index.html", "compare.js", "search.js", "counters.js"):
    src = (ROOT / f).read_text()
    # the generated head block of index.html (findability_pages.py) carries the data's dates by design
    src = re.sub(r"<!-- GENERATED: head.*?<!-- END GENERATED: head -->", "", src, flags=re.S)
    for n, line in enumerate(src.splitlines(), 1):
        if YEAR.search(re.sub(r"\b20\d\d reconciliation act,? \(?P\.L\. \d+-\d+\)?", "", line)):   # a law's name, not a fiscal year
            problems.append(f"{f}:{n}: fiscal year typed into the code (derive it from the index): {line.strip()[:100]}")
readme = (ROOT / "README.md").read_text()
gen = re.compile(r"<!-- GENERATED: edition figures.*?<!-- END GENERATED -->", re.S)
gen_all = re.compile(r"<!-- GENERATED: .*?<!-- END GENERATED[^>]*-->", re.S)   # every generated block of the README
if not gen.search(readme):
    problems.append("README.md: generated block missing")
for n, line in enumerate(gen_all.sub("", readme).splitlines(), 1):
    if re.search(r"\bFY ?20[2-9]\d\b", line):
        problems.append(f"README.md (outside the generated block): fiscal year in prose, move it to editions/FY<year>/NOTES.md: {line.strip()[:100]}")

# 3b. the findability page templates (findability_pages.py) carry no judgment words
import findability_pages  # noqa: E402
for key, text in findability_pages.TEMPLATES.items():
    bad = [w for w in banned if re.search(rf"(?<![-\w]){re.escape(w)}(?![-\w])", re.sub(r"\{\w+\}", " ", text).lower())]
    if bad:
        problems.append(f"findability_pages.py template {key}: judgment word(s) {bad}")

# 4. program registry
R = json.loads((ROOT / "programs.json").read_text())
ids, aliases, seen = set(), {}, {}
TYPES = {"line": ("exhibit", "account", "line_id"), "lines_matching": (), "account": ("federal_account",),
         "agency": ("agency",), "function": ("code",)}
for p in R["programs"]:
    pid = p.get("id", "")
    if not re.fullmatch(r"[a-z0-9-]{1,40}", pid):
        problems.append(f"programs.json: bad id {pid!r}")
    if pid in ids:
        problems.append(f"programs.json: duplicate id {pid}")
    ids.add(pid)
    for a in p.get("aliases", []):
        if a != a.lower():
            problems.append(f"programs.json {pid}: alias {a!r} must be lower case")
        if a in aliases:
            problems.append(f"programs.json: alias {a!r} in both {aliases[a]} and {pid}")
        aliases[a] = pid
    if not p.get("components"):
        problems.append(f"programs.json {pid}: no components")
    if not p.get("excludes"):
        problems.append(f"programs.json {pid}: say what the total excludes")
    for c in p.get("components", []):
        t = c.get("type")
        if t not in TYPES:
            problems.append(f"programs.json {pid}: unknown component type {t!r}")
            continue
        missing = [k for k in TYPES[t] if not c.get(k)]
        if missing:
            problems.append(f"programs.json {pid}: {t} component missing {missing}")
        if t == "lines_matching" and not any(k.endswith("regex") for k in c):
            problems.append(f"programs.json {pid}: lines_matching component needs a regex")
        key = json.dumps({k: v for k, v in c.items() if k not in ("note",)}, sort_keys=True)
        if key in seen and seen[key] != pid:
            problems.append(f"programs.json: component {key} in both {seen[key]} and {pid}")
        seen[key] = pid
    for k in ("caveat", "excludes", "name"):
        for w in banned:
            if re.search(rf"(?<!-)\b{re.escape(w)}\b", str(p.get(k, "")).lower()):   # "benefit-only" is a measure name
                problems.append(f"programs.json {pid}.{k}: judgment word '{w}'")
if R.get("glossary_example") not in ids:
    problems.append("programs.json: glossary_example names no program")

# 5. CI never runs as a first build or with test fixtures
wf = (ROOT / ".github" / "workflows" / "build.yml").read_text()
for var in ("BUDGET_FIRST_BUILD", "BUDGET_DERIVED_FIXTURES"):
    if re.search(rf"^\s*[^#\n]*{var}\s*[:=]", wf, re.M):
        problems.append(f"build.yml sets {var}")

for p in problems:
    print("  [FAIL]", p)
print(f"LINT {'FAILED (' + str(len(problems)) + ')' if problems else 'PASSED'}: glossary {len(G['entries'])} entries, "
      f"{len(R['programs'])} programs, templates, fiscal years, workflow")
sys.exit(1 if problems else 0)
