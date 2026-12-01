#!/usr/bin/env bash
# Copy a validated build from output/ into results/ (served by GitHub Pages) and push it.
set -euo pipefail
cd "$(dirname "$0")"
OUT="${BUDGET_OUTPUT_DIR:-output}"
grep -q "^PASSED" "$OUT/REPORT.md" 2>/dev/null || { echo "No validated build in $OUT; not publishing."; exit 1; }
mkdir -p results
cp "$OUT"/index.json "$OUT"/budget_accounts.csv.gz "$OUT"/defense_lines.csv.gz "$OUT"/REPORT.md "$OUT"/stats.json results/
(cd results && sha256sum index.json budget_accounts.csv.gz defense_lines.csv.gz > SHA256SUMS)
git config user.name >/dev/null || git config user.name "github-actions[bot]"
git config user.email >/dev/null || git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add results
git commit -q -m "Publish budget index $(date -u +%Y-%m-%d)" || { echo "results/ unchanged"; exit 0; }
git pull -q --rebase origin "$(git rev-parse --abbrev-ref HEAD)" || true
git push -q origin HEAD
