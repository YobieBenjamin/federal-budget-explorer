#!/usr/bin/env bash
# One-time setup, run on your Mac:
#   1. creates github.com/YobieBenjamin/federal-budget-explorer and pushes the code
#   2. saves fallback copies of the OMB and Pentagon source spreadsheets (seed/), in case GitHub's
#      build servers are refused by the Pentagon's site
#   3. turns on the GitHub Pages site and starts the first index build
#   4. if state-fix.patch is in Downloads, applies it to the State Foreign Aid Explorer and pushes it
# Usage:  bash ~/Downloads/setup_federal_budget.sh
set -euo pipefail
OWNER=YobieBenjamin; REPO=federal-budget-explorer
DL="$HOME/Downloads"
BUNDLE="${1:-$DL/federal-budget-explorer.bundle}"
[[ -f "$BUNDLE" ]] || { echo "Can't find $BUNDLE — download federal-budget-explorer.bundle to Downloads first."; exit 1; }

if ! command -v gh >/dev/null 2>&1; then
  command -v brew >/dev/null 2>&1 || { echo "Homebrew is needed to install the GitHub CLI: https://brew.sh"; exit 1; }
  brew install gh
fi
gh auth status >/dev/null 2>&1 || gh auth login --hostname github.com --git-protocol https --web
gh auth setup-git >/dev/null 2>&1 || true

DIR="$HOME/$REPO"
[[ -d "$DIR/.git" ]] || git clone -q -b main "$BUNDLE" "$DIR"
cd "$DIR"
git remote remove origin 2>/dev/null || true

# --- seed copies of the source spreadsheets (downloaded from this Mac's normal connection)
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
FY=$(( $(date +%Y) + ( $(date +%m) >= 10 ? 1 : 0 ) ))
mkdir -p seed/omb seed/dod
get() { curl -fsSL -A "$UA" -o "$2.part" "$1" && head -c 2 "$2.part" | grep -q PK && mv "$2.part" "$2" || { rm -f "$2.part"; return 1; }; }
for Y in $((FY+1)) $FY $((FY-1)); do
  if get "https://www.govinfo.gov/content/pkg/BUDGET-$Y-DB/xls/BUDGET-$Y-DB-1.xlsx" "seed/omb/BUDGET-$Y-DB-1.xlsx" \
     && get "https://www.govinfo.gov/content/pkg/BUDGET-$Y-DB/xls/BUDGET-$Y-DB-2.xlsx" "seed/omb/BUDGET-$Y-DB-2.xlsx"; then
    echo "Saved OMB budget database FY$Y"; break; fi
done
for Y in $((FY+1)) $FY $((FY-1)); do
  n=0
  for E in r1 p1 o1 m1 c1 rf1; do
    get "https://comptroller.war.gov/Portals/45/Documents/defbudget/FY$Y/${E}_display.xlsx" "seed/dod/FY${Y}_${E}.xlsx" && n=$((n+1)) || true
  done
  if (( n >= 4 )); then echo "Saved $n Pentagon FY$Y exhibits"; break; fi
  rm -f seed/dod/FY${Y}_*.xlsx
done
if [[ -n "$(git status --porcelain seed)" ]]; then
  git add seed && git -c user.name="Yobie Benjamin" -c user.email="YobieBenjamin@users.noreply.github.com" \
    commit -q -m "Seed copies of the OMB and Pentagon source spreadsheets"
fi

# --- create the repo, push (this starts the first build), turn on Pages
if ! gh repo view "$OWNER/$REPO" >/dev/null 2>&1; then
  gh repo create "$OWNER/$REPO" --public \
    --description "One search box for the U.S. federal budget, including defense program lines, live from official sources" \
    --homepage "https://yobiebenjamin.github.io/$REPO/"
fi
git remote add origin "https://github.com/$OWNER/$REPO.git"
git push -u origin main
gh api -X POST "repos/$OWNER/$REPO/pages" -f "source[branch]=main" -f "source[path]=/" >/dev/null 2>&1 \
  || gh api -X PUT "repos/$OWNER/$REPO/pages" -f "source[branch]=main" -f "source[path]=/" >/dev/null 2>&1 || true
sleep 15
if [[ -z "$(gh run list -R "$OWNER/$REPO" -L 1 --json databaseId -q '.[].databaseId' 2>/dev/null)" ]]; then
  gh workflow run build.yml -R "$OWNER/$REPO" >/dev/null 2>&1 || true
fi

# --- State Foreign Aid Explorer: friendly message while its data build runs
if [[ -f "$DL/state-fix.patch" && -d "$HOME/state-foreign-aid-master/.git" ]]; then
  ( cd "$HOME/state-foreign-aid-master" && git pull -q --rebase origin main \
    && { git am -q "$DL/state-fix.patch" || { git am --abort; echo "State patch already applied or not needed."; exit 0; }; } \
    && git push -q origin main && echo "State Foreign Aid Explorer: fix pushed." ) || true
fi

echo
echo "Repo:   https://github.com/$OWNER/$REPO"
echo "Build:  https://github.com/$OWNER/$REPO/actions  (the index build takes a few minutes)"
echo "Site:   https://yobiebenjamin.github.io/$REPO/"
