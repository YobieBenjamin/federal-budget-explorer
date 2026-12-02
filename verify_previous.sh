#!/usr/bin/env bash
# Verify the provenance of the previously published files before the build compares against them.
# Every data file under results/ must carry a build-provenance attestation signed by this repository's
# .github/workflows/build.yml, from refs/heads/main, on a GitHub-hosted runner (`gh attestation verify
# --signer-workflow --source-ref --deny-self-hosted-runners`, flags as listed by `gh attestation verify --help`).
# The one exception is results/ATTESTATION_BASELINE: files built outside CI when editions were introduced, accepted only by their exact SHA-256, and only while the baseline file is unchanged
# since the commit that added it. The publish job deletes the baseline after its first publish, once every
# file carries an attestation.  Needs: gh, GH_TOKEN, GITHUB_REPOSITORY, full git history.
set -euo pipefail
cd "$(dirname "$0")"
repo="${GITHUB_REPOSITORY:?set GITHUB_REPOSITORY=owner/name}"
baseline=results/ATTESTATION_BASELINE
use_baseline=0
if [[ -f $baseline ]]; then
  n="$(git log --format=%H -- "$baseline" | wc -l)"
  if [[ $n == 1 ]] && git diff --quiet HEAD -- "$baseline"; then use_baseline=1
  else echo "$baseline was changed after the commit that added it; ignoring it" >&2; fi
fi
fail=0; att=0; base=0
while IFS= read -r f; do
  # signed by this repository's own build workflow, on GitHub-hosted runners (format per `gh attestation verify --help`:
  # --signer-workflow [host/]<owner>/<repo>/<path>/<to>/<workflow>)
  if gh attestation verify "$f" --repo "$repo" --signer-workflow "$repo/.github/workflows/build.yml" \
       --source-ref refs/heads/main --deny-self-hosted-runners >/dev/null 2>&1; then att=$((att + 1)); continue; fi
  h="$(sha256sum "$f" | cut -d' ' -f1)"
  if [[ $use_baseline == 1 ]] && grep -qxF "$h  $f" "$baseline"; then base=$((base + 1)); echo "baseline: $f"; continue; fi
  echo "NOT VERIFIED: $f (no attestation from $repo, and not in $baseline with this SHA-256)" >&2; fail=1
done < <(find results -type f ! -name README.md ! -name ATTESTATION_BASELINE | sort)
echo "previous publish: $att file(s) with attestations, $base accepted from the baseline"
exit $fail
