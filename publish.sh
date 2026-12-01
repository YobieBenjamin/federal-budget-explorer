#!/usr/bin/env bash
# Copy a validated build from output/ into results/ (served by GitHub Pages) and push it.
# If the data is unchanged since the last publish, only the small report is updated: this keeps the
# repository from growing by ~2 MB a week while still recording each run (and keeping the weekly
# schedule active — GitHub pauses scheduled builds in repositories with no commits for 60 days).
set -euo pipefail
cd "$(dirname "$0")"
OUT="${BUDGET_OUTPUT_DIR:-output}"
grep -q "^PASSED" "$OUT/REPORT.md" 2>/dev/null || { echo "No validated build in $OUT; not publishing."; exit 1; }
mkdir -p results
same_data() {
  [[ -f results/index.json ]] || return 1
  python3 - "$OUT/index.json" results/index.json <<'PY'
import json, sys
a, b = (json.load(open(p)) for p in sys.argv[1:3])
a.pop("built_utc", None); b.pop("built_utc", None)
sys.exit(0 if a == b else 1)
PY
}
if same_data; then
  echo "Data unchanged since the last publish; updating the report only."
  cp "$OUT"/REPORT.md "$OUT"/stats.json results/
else
  cp "$OUT"/index.json "$OUT"/budget_accounts.csv.gz "$OUT"/defense_lines.csv.gz "$OUT"/REPORT.md "$OUT"/stats.json results/
  (cd results && sha256sum index.json budget_accounts.csv.gz defense_lines.csv.gz > SHA256SUMS)
fi
git config user.name >/dev/null || git config user.name "github-actions[bot]"
git config user.email >/dev/null || git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add results
git commit -q -m "Publish budget index $(date -u +%Y-%m-%d)" || { echo "results/ unchanged"; exit 0; }
git pull -q --rebase origin "$(git rev-parse --abbrev-ref HEAD)" || true
git push -q origin HEAD
