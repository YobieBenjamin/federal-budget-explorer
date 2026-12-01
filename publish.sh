#!/usr/bin/env bash
# Copy a validated build from output/ into results/ (served by GitHub Pages) and push it.
# If the data is unchanged since the last publish (index AND both CSVs), only the small report is
# updated: this keeps the repository from growing by ~3 MB a week while still recording each run
# (and keeping the weekly schedule active: GitHub pauses scheduled builds in repositories with no
# commits for 60 days). SHA256SUMS always covers every published file, the report included.
#   BUDGET_NO_PUSH=1 ./publish.sh   copies and commits, but does not push
set -euo pipefail
cd "$(dirname "$0")"
OUT="${BUDGET_OUTPUT_DIR:-output}"
FILES=(index.json budget_accounts.csv.gz defense_lines.csv.gz)
grep -q "^PASSED" "$OUT/REPORT.md" 2>/dev/null || { echo "No validated build in $OUT; not publishing."; exit 1; }
mkdir -p results
same_data() {
  for f in "${FILES[@]}"; do [[ -f "results/$f" ]] || return 1; done
  # the CSVs are written deterministically (no timestamp in the gzip header), so bytes compare
  cmp -s "$OUT/budget_accounts.csv.gz" results/budget_accounts.csv.gz || return 1
  cmp -s "$OUT/defense_lines.csv.gz" results/defense_lines.csv.gz || return 1
  python3 - "$OUT/index.json" results/index.json <<'PY'
import json, sys
a, b = (json.load(open(p)) for p in sys.argv[1:3])
a.pop("built_utc", None); b.pop("built_utc", None)
sys.exit(0 if a == b else 1)
PY
}
if same_data; then
  echo "Data unchanged since the last publish; updating the report only."
else
  for f in "${FILES[@]}"; do cp "$OUT/$f" results/; done
fi
cp "$OUT"/REPORT.md "$OUT"/stats.json results/
(cd results && sha256sum "${FILES[@]}" REPORT.md stats.json > SHA256SUMS)
git config user.name >/dev/null || git config user.name "github-actions[bot]"
git config user.email >/dev/null || git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add results
git commit -q -m "Publish budget index $(date -u +%Y-%m-%d)" || { echo "results/ unchanged"; exit 0; }
[[ "${BUDGET_NO_PUSH:-0}" == 1 ]] && { echo "Committed; not pushed (BUDGET_NO_PUSH=1)."; exit 0; }
branch="$(git rev-parse --abbrev-ref HEAD)"
if ! git pull -q --rebase origin "$branch"; then
  git rebase --abort 2>/dev/null || true
  echo "Could not rebase onto origin/$branch (someone else changed results/?); not pushing." >&2
  exit 1
fi
git push -q origin HEAD
