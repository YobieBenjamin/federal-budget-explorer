#!/usr/bin/env bash
# One command: ./run.sh            -> download sources, build the index into ./output, validate (exit 1 on failure)
#              ./run.sh --offline  -> rebuild from the files already downloaded into data/raw
#              ./run.sh --publish  -> build, then copy the index into results/ and push (what the weekly build does)
#              ./run.sh --selftest -> offline tests: pipeline on synthetic files with the real layouts, lint,
#                                     derived-source parsers, search and compare engines, structural and
#                                     content (warning) queries against results/index.json, rollover simulation
set -euo pipefail
cd "$(dirname "$0")"
PUBLISH=0; SELFTEST=0; ARGS=()
for a in "$@"; do
  case "$a" in
    --publish) PUBLISH=1 ;;
    --selftest) SELFTEST=1; ARGS+=("$a") ;;
    *) ARGS+=("$a") ;;
  esac
done
if [[ ! -x .venv/bin/python ]]; then python3 -m venv .venv; fi
.venv/bin/python -c "import openpyxl, requests, defusedxml, xlrd" 2>/dev/null || .venv/bin/python -m pip install -q -r requirements.txt
.venv/bin/python budget_pipeline.py "${ARGS[@]+"${ARGS[@]}"}"
if [[ $SELFTEST == 1 ]]; then
  .venv/bin/python tests/lint.py
  .venv/bin/python tests/derived_test.py
  .venv/bin/python tests/findability_test.py
  .venv/bin/python stamp_assets.py          # cache-busting hashes for app.js, search.js, compare.js
  .venv/bin/python tests/assets_test.py
  bash tests/publish_race_test.sh            # publish_git.sh: concurrent publishers, re-runs, conflicts
  .venv/bin/python tests/check_links_test.py
  if command -v node >/dev/null 2>&1; then
    # the published edition's content tests block here (its numbers must not change); on another index they only warn
    if [[ -n "${BUDGET_GOLDEN_INDEX:-}" ]]; then T=("$BUDGET_GOLDEN_INDEX"); else T=(results/index.json --strict-content); fi
    node tests/search.test.js "${T[@]}"
    node tests/compare.test.js "${T[@]}"
    node tests/treasury.test.js
    node tests/counters.test.js
  else
    echo "node not found: search and compare tests skipped (install Node.js to run them)"
  fi
  # the rollover simulation needs downloaded sources (data/raw), so it runs when they are there
  if ls data/raw/omb/BUDGET-*-DB-1.xlsx >/dev/null 2>&1 && ls data/raw/dod/FY*_*.xlsx >/dev/null 2>&1; then
    .venv/bin/python tests/rollover.py --data data
  else
    echo "rollover simulation skipped: no downloaded sources in data/raw (run ./run.sh first)"
  fi
fi
if [[ $PUBLISH == 1 ]]; then ./publish.sh; fi
