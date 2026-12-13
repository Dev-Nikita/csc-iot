#!/usr/bin/env bash
# Write paper/submission-ready/VERSION.txt from the files that are there now.
#
# This exists because the hashes in that file are the last check before anything
# is uploaded, and make_submission_folder.sh deletes the whole folder and
# rebuilds it: a VERSION.txt kept by hand, or copied from submission-ready-keep,
# is stale the moment the paper is rebuilt, and a stale hash list is worse than
# none -- it certifies the previous build.
#
#   bash scripts/write_version_txt.sh
set -euo pipefail
cd "$(dirname "$0")/.."
d=paper/submission-ready
for f in main.pdf supplement.pdf cover-letter/cover_letter.docx; do
  [ -f "$d/$f" ] || { echo "REFUSED: $d/$f is missing; build the folder first" >&2; exit 1; }
done
mp=$(pdfinfo "$d/main.pdf" | awk '/^Pages/{print $2}')
sp=$(pdfinfo "$d/supplement.pdf" | awk '/^Pages/{print $2}')
# The same two fields set_archive_doi.py reads, matched the same way: the first
# zenodo id in CITATION.cff is the CONCEPT doi, which is not what the paper
# cites, and taking it would print the wrong archive here.
doi=$(grep -oE 'doi: "10\.5281/zenodo\.[0-9]+"' CITATION.cff | grep -oE 'zenodo\.[0-9]+')
ver=$(grep -oE 'version: "[0-9.]+"' CITATION.cff | grep -oE '[0-9.]+')
{
  echo "Authoritative submission set, written $(date -u +%F) by scripts/write_version_txt.sh."
  echo
  echo "main.pdf           $mp pages"
  echo "supplement.pdf     $sp pages"
  echo "cover_letter.docx  archive $doi (version $ver)"
  echo
  echo "Before uploading:  shasum -a 256 main.pdf supplement.pdf cover-letter/cover_letter.docx"
  echo "and compare with the three values below. Open page 1 and Table IV."
  echo "Any file whose hash is not listed here is stale."
  echo
  ( cd "$d" && shasum -a 256 main.pdf supplement.pdf cover-letter/cover_letter.docx )
} > "$d/VERSION.txt"
echo "wrote $d/VERSION.txt  (main $mp pages, supplement $sp pages, $doi v$ver)"
