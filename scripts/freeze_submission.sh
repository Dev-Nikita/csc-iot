#!/usr/bin/env bash
# Freeze the submission as a single verifiable archive.
#
#   bash scripts/freeze_submission.sh
#
# A git commit id is NOT a snapshot of this manuscript: paper/ is gitignored, so
# a checkout on another machine restores the analysis code and none of main.tex,
# supplement.tex, references.bib, the cover letter or the PDFs. This writes one
# dated archive holding the sources, the binaries, the manifest and the audit
# notes, with a checksum file over everything in it, so that "the version we
# submitted" is a file and not a claim.
set -euo pipefail
cd "$(dirname "$0")/.."
stamp=$(date -u +%Y%m%d)
out="dist/submission-$stamp"
rm -rf "$out"; mkdir -p "$out"

for f in paper/main.tex paper/supplement.tex paper/references.bib \
         paper/main.pdf paper/supplement.pdf \
         paper/submission-ready/cover-letter/cover_letter.md \
         paper/submission-ready/cover-letter/cover_letter.docx \
         paper/submission-ready/VERSION.txt \
         paper/check_abstract.py CITATION.cff; do
  [ -f "$f" ] || { echo "REFUSED: $f is missing" >&2; exit 1; }
  cp "$f" "$out/"
done
for f in docs/history/AUDIT_2026-12-09.md docs/history/FINAL_TDSC_DECISION.md \
         docs/history/NOVELTY_DECISION.md data_availability.csv; do
  [ -f "$f" ] && cp "$f" "$out/"
done
mkdir -p "$out/tables"
cp paper/table_*.tex "$out/tables/" 2>/dev/null || true
cp -r paper/generated_tables "$out/tables/generated" 2>/dev/null || true

# The identity of the thing being frozen, stated three ways.
{
  echo "submission freeze $stamp"
  echo "git HEAD:        $(git rev-parse HEAD)"
  echo "git describe:     $(git describe --always --dirty)"
  echo "archive cited:    $(grep -oE 'zenodo\.[0-9]+' CITATION.cff | tail -1) \
version $(grep -oE 'version: "[0-9.]+"' CITATION.cff | grep -oE '[0-9.]+')"
  echo "main.pdf pages:   $(pdfinfo paper/main.pdf | awk '/^Pages/{print $2}')"
  echo "supplement pages: $(pdfinfo paper/supplement.pdf | awk '/^Pages/{print $2}')"
  echo
  echo "paper/ is gitignored, so the git id above identifies the ANALYSIS at the"
  echo "time of the freeze and not these documents. The checksums below identify"
  echo "the documents."
} > "$out/FREEZE.txt"

( cd "$out" && find . -type f ! -name SHA256SUMS -print0 \
    | sort -z | xargs -0 shasum -a 256 > SHA256SUMS )
tar -czf "$out.tar.gz" -C dist "submission-$stamp"
echo "wrote $out.tar.gz"
echo "verify later with:  ( cd $out && shasum -a 256 -c SHA256SUMS )"
sed -n '1,8p' "$out/FREEZE.txt"
