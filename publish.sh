#!/usr/bin/env bash
# Publish a validated build from output/ as an edition (docs/COMPARE_METHOD.md, Part 2) and push it:
#   results/FY<year>/   the edition's files and SHA256SUMS (older editions are never rewritten)
#   results/editions.json, results/*.json|csv.gz|md   the ledger and copies of the current edition
#   README.md (generated block) and GLOSSARY.md      regenerated from the edition
# If the data is unchanged since the last publish, only the report is updated: this keeps the
# repository from growing by ~3 MB a week while still recording each run (and keeping the weekly
# schedule active: GitHub pauses scheduled builds in repositories with no commits for 60 days).
#   BUDGET_NO_PUSH=1 ./publish.sh   copies and commits, but does not push
set -euo pipefail
cd "$(dirname "$0")"
PY=python3; [[ -x .venv/bin/python ]] && PY=.venv/bin/python
export PY
# the edition and the static pages (deterministic), staged; publish_git.sh runs this again on top of
# origin/main when another push got there first and the rebase conflicts only in generated files
regen_edition() {
  "$PY" budget_pipeline.py --publish-edition
  # static pages, JSON, sitemaps, robots.txt, llms.txt for search engines and AI assistants
  "$PY" findability_pages.py
  "$PY" findability.py check .
  # cache-busting: index.html loads app.js?v=<sha256-8> etc., so browsers fetch a changed script at once
  "$PY" stamp_assets.py && "$PY" stamp_assets.py --check
  # the attestation baseline covers files built outside CI when editions were introduced; after this publish
  # every file carries an attestation (the next step signs them), so the baseline is retired
  if [[ "${GITHUB_ACTIONS:-}" == true && -f results/ATTESTATION_BASELINE ]]; then git rm -q results/ATTESTATION_BASELINE; fi
  git add -A -- results README.md GLOSSARY.md index.html findability-manifest.txt budget api
  # every generated file (listed in the manifest) and the removal of pages no longer produced
  cut -c67- findability-manifest.txt | xargs -r git add --
}
export -f regen_edition
regen_edition
year="$("$PY" -c 'import json; print(json.load(open("results/editions.json"))["current"])')"
# commit and push as a fast-forward of main (explicit refspec, detached HEAD handled, push retried)
PUBLISH_NO_PUSH="${BUDGET_NO_PUSH:-0}" GENERATED_BLOCKS="index.html README.md GLOSSARY.md" \
  ./publish_git.sh "Publish FY${year} edition $(date -u +%Y-%m-%d)" "regen_edition" --staged
