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
"$PY" budget_pipeline.py --publish-edition
year="$("$PY" -c 'import json; print(json.load(open("results/editions.json"))["current"])')"
# static pages, JSON, sitemaps, robots.txt, llms.txt for search engines and AI assistants (deterministic)
cp findability-manifest.txt findability-manifest.prev 2>/dev/null || : > findability-manifest.prev
"$PY" findability_pages.py
"$PY" findability.py check .

git config user.name >/dev/null || git config user.name "github-actions[bot]"
git config user.email >/dev/null || git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
# the attestation baseline covers files built outside CI when editions were introduced; after this publish
# every file carries an attestation (the next step signs them), so the baseline is retired
if [[ "${GITHUB_ACTIONS:-}" == true && -f results/ATTESTATION_BASELINE ]]; then git rm -q results/ATTESTATION_BASELINE; fi
git add results README.md GLOSSARY.md index.html findability-manifest.txt
# every generated file (listed in the manifest) and the removal of pages no longer produced
cut -c67- findability-manifest.txt | xargs -r git add --
git add -u -- budget api 2>/dev/null || true
git commit -q -m "Publish FY${year} edition $(date -u +%Y-%m-%d)" || { echo "results/ unchanged"; exit 0; }
[[ "${BUDGET_NO_PUSH:-0}" == 1 ]] && { echo "Committed; not pushed (BUDGET_NO_PUSH=1)."; exit 0; }
branch="$(git rev-parse --abbrev-ref HEAD)"
if ! git pull -q --rebase origin "$branch"; then
  git rebase --abort 2>/dev/null || true
  echo "Could not rebase onto origin/$branch (someone else changed results/?); not pushing." >&2
  exit 1
fi
git push -q origin HEAD
