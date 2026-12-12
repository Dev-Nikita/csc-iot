#!/usr/bin/env bash
# Freeze Gate 1 as a research milestone, after the v0.9 DOI is in every document.
# Run on the Mac (or wherever the commit is made). Creates a commit and an
# annotated tag locally; pushing either is a separate, explicit decision.
#
#   bash scripts/freeze_gate1.sh
set -euo pipefail
cd "$(dirname "$0")/.."
DOI=$(sed -n 's/^doi: "\(.*\)"/\1/p' CITATION.cff); VER=$(sed -n 's/^version: "\(.*\)"/\1/p' CITATION.cff)
[ "$VER" = "0.9" ] || { echo "REFUSED: CITATION.cff says version $VER; set the v0.9 DOI first" >&2; exit 1; }
[ -z "$(git status --porcelain --untracked-files=no)" ] || { echo "REFUSED: commit or discard tracked changes first" >&2; exit 1; }
OUT=gate1/GATE1_FREEZE.md
{
  echo "# Gate 1 — frozen"
  echo
  echo "Frozen $(date -u +%Y-%m-%dT%H:%M:%SZ) at commit $(git rev-parse HEAD)."
  echo "Archive: $DOI (version $VER). Nothing under gate1/ or in the files below changes after this;"
  echo "later work goes to gate2/ and cites this freeze."
  echo
  echo '```'
  sha256sum gate1/*.md gate1/*.csv analysis/independent_reference.py \
            tests/test_independent_reference.py scripts/verify_decomposition.py \
            analysis/action_dispersion.py data_availability.csv | grep -v GATE1_FREEZE
  echo '```'
} > "$OUT"
git add "$OUT"
: "${GIT_AUTHOR_EMAIL:?set GIT_AUTHOR_EMAIL to the address commits are made with}"
git -c user.name="Nikita Tarasov" -c user.email="$GIT_AUTHOR_EMAIL" commit -q -m "freeze Gate 1 at archive $DOI"
git tag -a gate1-frozen -m "Gate 1 frozen at $DOI"
git log --oneline -1; git tag -n1 gate1-frozen
echo "not pushed. To publish the freeze:  git push origin main && git push origin gate1-frozen"
