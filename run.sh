#!/usr/bin/env bash
# One command: ./run.sh            -> download sources, build the index into ./output, validate (exit 1 on failure)
#              ./run.sh --publish  -> same, then copy the index into results/ and push (what the weekly build does)
#              ./run.sh --selftest -> offline test on synthetic files with the real layouts
set -euo pipefail
cd "$(dirname "$0")"
PUBLISH=0; ARGS=()
for a in "$@"; do if [[ "$a" == "--publish" ]]; then PUBLISH=1; else ARGS+=("$a"); fi; done
if [[ ! -x .venv/bin/python ]]; then python3 -m venv .venv; fi
.venv/bin/python -c "import openpyxl, requests, defusedxml" 2>/dev/null || .venv/bin/python -m pip install -q -r requirements.txt
.venv/bin/python budget_pipeline.py "${ARGS[@]+"${ARGS[@]}"}"
if [[ $PUBLISH == 1 ]]; then ./publish.sh; fi
