# Security

## Reporting a vulnerability

Please report security problems **privately**, not in a public issue:

- GitHub: use **Security → Report a vulnerability** on this repository (private vulnerability reporting), or
- email yobie AT ieee DOT org with “Federal Budget Explorer security” in the subject.

Include what you found, how to reproduce it, and its impact. You will get an acknowledgement within a few days.
Please allow reasonable time for a fix before disclosing. Data errors (a wrong number) are not security issues:
open a normal issue for those, with the official source that shows the correct figure.

## Verifying the published data

Every file in `results/` that the site serves is produced by the GitHub Actions workflow
`.github/workflows/build.yml` and signed with a build-provenance attestation (Sigstore), and listed in a
`SHA256SUMS`: `results/FY<year>/SHA256SUMS` for each edition's files and `results/SHA256SUMS` for the
top-level copies of the current edition and `editions.json`.

Check a downloaded file's provenance with the GitHub CLI:

```bash
gh attestation verify index.json --repo YobieBenjamin/federal-budget-explorer
gh attestation verify budget_accounts.csv.gz --repo YobieBenjamin/federal-budget-explorer
```

A successful result shows the file was built by this repository's workflow, from a specific commit, on
GitHub-hosted runners. Check the checksums:

```bash
curl -sO https://yobiebenjamin.github.io/federal-budget-explorer/results/SHA256SUMS
sha256sum -c SHA256SUMS      # in a folder holding the downloaded files
```

An edition's `SHA256SUMS` covers `index.json`, both CSVs, `REPORT.md`, `stats.json`, `glossary.json`,
`programs.json` and `REVIEW.md`. The CSVs are written
deterministically, so rebuilding from the same source spreadsheets gives the same checksums
(`./run.sh --offline` with the same `data/raw/`).

## Design

**The site.**
- Static files only; no server, accounts, cookies, analytics scripts or third-party scripts, styles or fonts.
- One image per page from `https://hits.sh` (an open-source page-load counter; the only outside origin in `img-src`). It
  receives the visitor's IP address and browser details, as any image request does, and no referrer. See README,
  “Page-load count”.
- A Content-Security-Policy limits scripts to the site's own files (no inline script), network requests to the
  site itself, `api.usaspending.gov` and `api.fiscaldata.treasury.gov`, and forbids plugins, `<base>` and form
  submission elsewhere.
- Every string from the index or the live APIs is HTML-escaped before display; links taken from API data are
  accepted only with `http:` or `https:` schemes.
- The URL fragment (`#q=…`) holds only the view state; each value is validated (allowed values, numeric
  ranges, length limits, a strict pattern for compared items and glossary ids) and none of them can change
  where data is loaded from: an edition is loaded only if `results/editions.json` lists it.
- Compare and the glossary add no network origin: derived measures (GDP, price index, population,
  households, program activities) are fetched by the build, never by the browser, so the
  Content-Security-Policy is unchanged.
- CSV exports neutralise cells that spreadsheet programs would treat as formulas.

**The build.**
- Two jobs: `build` downloads and parses the untrusted spreadsheets with a read-only token and no stored git
  credentials; only `publish`, which runs no download or parsing code, can write to the repository and request
  the attestation token.
- Actions are pinned to full commit SHAs; Python packages are pinned to exact versions with hashes
  (`requirements-ci.txt`, installed with `--require-hashes`).
- Downloads must be real spreadsheets (zip signature and minimum size). `openpyxl` reads them with `defusedxml`
  installed, which refuses XML entity-expansion attacks. Spreadsheets are parsed for values only (formulas are
  not evaluated, macros not loaded).
- Validation tie-outs fail the build on implausible or inconsistent data (see README: “Validation and
  data-integrity checks”): totals must reconcile with the source database, defense parts must add up to the
  exhibit totals, row counts may not collapse, and every defense account must map to an OMB account.
- The previous publish that every comparison relies on is itself verified against its `SHA256SUMS` before use;
  a mismatch, a missing file, or a budget-year disagreement fails the build (fail closed). Only an explicit first
  build (`BUDGET_FIRST_BUILD=1`, nothing published yet) runs without one; the workflow never sets it (the lint
  fails if it does).
- Checksums alone do not stop someone with write access from replacing the previous publish with a consistent
  older one (an older budget year with recomputed checksums would skip every same-year comparison). Two
  independent checks close this:
  1. *Provenance.* Before building, CI runs `verify_previous.sh`: every file under `results/` must pass
     `gh attestation verify --repo <this repo> --signer-workflow <this repo>/.github/workflows/build.yml
     --source-ref refs/heads/main --deny-self-hosted-runners`, i.e. it must have been signed by this
     repository's build workflow, running on `main`, on a GitHub-hosted runner. The single exception is `results/ATTESTATION_BASELINE`, which
     lists the SHA-256 of the files built outside CI when editions were introduced; a file is accepted only
     with exactly that hash, and only while the baseline is unchanged since the commit that added it. The
     first CI publish deletes the baseline, after which every file carries an attestation.
  2. *Never backwards.* The build refuses a previous publish whose budget year is lower than the highest
     budget year ever recorded: in `results/editions.json`, in the edition folders, or anywhere in the git
     history of `results/editions.json` and `results/index.json` (CI checks out the full history). The publish
     step refuses to publish an edition older than the highest one, and never writes into an archived
     edition's folder.
- *No future years.* A budget year later than the current fiscal year + 1 (the fiscal year starts on 1 October;
  computed from the build date) is refused by the build and by the publish step, and OMB's file must end at the
  budget year + 4 (the FY2027 file's last year column is 2031). Without this, a fake future edition would
  become the "highest year" and lock out every real one.
- *Defense crosswalk.* A defense account with no OMB match is a review item only while it is small: lines
  without an OMB account may total at most $100M and 0.1% of their exhibit in each of the three years (OMB keeps
  every account's history, so past-year money with no OMB account is an attribution error), and an
  account-level gap of more than $1B between the Pentagon's lines and OMB that the previous publish of the same budget year did not have
  fails the build. A new budget year's gaps are review items.
- *Generated pages.* The static pages, JSON, sitemaps and llms.txt are generated by the publish job from the
  validated edition. Their hashes are in `findability-manifest.txt`, which is signed with the other files;
  `verify_previous.sh` checks the manifest's attestation and every generated file against it. The pages contain no
  script and carry a stricter Content-Security-Policy than the app (`script-src 'self'`, no inline styles). The
  IndexNow key in `site.config.json` is public by design: it only proves that pings for this site come from it.
- Test fixtures for the derived measures (`BUDGET_DERIVED_FIXTURES`) are labelled in the index and recorded in
  `stats.json` (`derived_fixture_mode`); the publish step refuses a build with either, wherever the flag sits in
  the index. The workflow never sets the variable.

## Recovery (owner only)

Every check above fails closed. Two situations need the owner to act; both leave a record in the repository.

**The attest step failed after `publish.sh` pushed.** The pushed files have no attestation, so the next build
stops at `verify_previous.sh`. Do not weaken the check. Instead:
1. Look at the publish commit on `main`: the run that made it, its REPORT.md and REVIEW.md, and that it changed
   only `results/`, `README.md` and `GLOSSARY.md`.
2. Run the workflow by hand (Actions → Build budget index → Run workflow) with `reattest_sha` set to the full SHA
   of that commit, which must be the tip of `main`. The `reattest` job runs only for the repository owner, in
   the GitHub environment `owner-reattest`, refuses any other SHA, re-checks every `SHA256SUMS`, and signs the
   files as they are. It builds nothing.
   One-time setup: create the environment `owner-reattest` (Settings → Environments) and add yourself as a
   required reviewer, so the job also waits for an explicit approval. This cannot be set reliably from a
   script; do it in the web interface.
3. The next scheduled build verifies them as usual.

**A bogus future budget year was published** (for example before the future-year check existed). The ledger and
git history would make it the highest year and refuse every real one. In one commit on `main`:
1. Delete the bogus edition folder `results/FY<year>/`.
2. In `results/editions.json`, delete that year's entry and set `current` and `highest_budget_year` back to the
   real current edition; mark that edition `"status": "current"`.
3. Copy the real current edition's files back to the top level of `results/` (`index.json`, both CSVs,
   `REPORT.md`, `stats.json`, `glossary.json`) and regenerate `results/SHA256SUMS`
   (`cd results && sha256sum index.json budget_accounts.csv.gz defense_lines.csv.gz REPORT.md stats.json glossary.json editions.json > SHA256SUMS`).
4. Add `data/RETRACT_BUDGET_YEARS.txt` with a line `<year> <reason>`. A listed year is ignored as evidence only
   while it is still impossible (later than the current fiscal year + 1), so the file cannot be used to lower
   the highest real year. Remove the line once that year has passed.
Then re-sign the changed top-level files with the `reattest` procedure above (they no longer match an
attestation), and let the next build run.
- Anti-tampering anchors on the OMB source: the SHA-256 of the source files is recorded in every build. An
  unchanged file must reproduce every account and year exactly; a changed file for the same budget year may not
  move any agency's total by more than 0.5% or $1B in any year; duplicated source rows fail. Only the owner can
  release a legitimate change, by committing `data/ACCEPT_CHANGE.txt` with the new SHA-256 and a reason; the
  acceptance is recorded in REPORT.md. A change to that file is visible in the repository history, so a doctored
  source cannot be published silently.
- Provenance of every source file (live download, Internet Archive copy or committed seed copy, with its date)
  is published in the index and the build report.

**Known residual risks.**
- The Internet Archive and seed fallbacks mean a file can be older than the official one; it is labelled, not
  hidden.
- The integrity of the data depends on the official sources; a wrong number at the source is reproduced.
- A compromised GitHub account or Actions runner could publish altered data with valid attestations; the
  checksums and attestations prove origin, not correctness. Rewriting the git history (a force push) could
  also remove the record of the highest budget year; branch protection on `main` prevents that.
- The edition's review issue is opened with the workflow's own token; its text comes from the build's
  `REVIEW.md` (account names and codes from the official files), shown as Markdown on GitHub.
