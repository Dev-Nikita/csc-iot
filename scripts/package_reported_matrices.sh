#!/usr/bin/env bash
# Find the three matrix roots the manuscript reports, package their derived data
# and write the tarball for the archive. Run this ON THE ANALYSIS HOST.
#
#   bash scripts/package_reported_matrices.sh
#
# This exists because the alternative was a command with <stack-id> placeholders
# in it, which is a command that gets pasted into a shell verbatim. The stack-id
# directory names are content-derived hashes; nobody should be typing them, and a
# runbook should not ask anyone to.
#
# It refuses rather than guesses: a matrix name that appears under no stack id,
# or under more than one, stops the run with the candidates printed. Two copies
# of a reported matrix under different stack ids means two different substrates
# produced it, and picking one silently is how a figure gets attributed to
# hardware that did not run it.
set -euo pipefail
cd "$(dirname "$0")/.."

# The three matrices the Results tables rest on, then the campaign: the
# register's level-A rows for mode_comparison, seed_variance and
# order_within_arm name these roots, so a package without them cannot satisfy
# the data-availability statement it is built to support. They go in ONE call,
# because make_data_package.sh clears dist/zenodo-data on entry and a second
# call would delete the first package rather than add to it.
MATRICES=(b5-matrix-v2 d45-matrix-v1 d6-pilot-v2
          bdg2-f-s42 bdg2-quiescence-s42 bdg2-reset-s42
          bdg2-d-k1-s42 bdg2-d-k2-s42 bdg2-d-k3-s42 bdg2-d-k4-s42 bdg2-d-k5-s42
          bdg2-forder-s42)
REPORTED_BRANCHES=8118   # the three Results matrices
CAMPAIGN_BRANCHES=7128   # the ablations, the five seed arms and the randomised order
roots=()

for name in "${MATRICES[@]}"; do
  mapfile -t found < <(find data/raw -maxdepth 2 -type d -name "$name" \
                         -not -path '*_quarantine*' -not -path '*_legacy*' | sort)
  case ${#found[@]} in
    0) echo "REFUSED: no directory named $name under data/raw" >&2
       echo "         stack ids present: $(ls data/raw | tr '\n' ' ')" >&2
       exit 1 ;;
    1) ;;
    *) echo "REFUSED: $name exists under ${#found[@]} stack ids:" >&2
       printf '         %s\n' "${found[@]}" >&2
       echo "         Pick one deliberately and call make_data_package.sh with it." >&2
       exit 1 ;;
  esac
  root="${found[0]}"
  [ -f "$root/matrix.json" ] || { echo "REFUSED: $root/matrix.json is missing" >&2; exit 1; }
  # A mode-reset arm has no objective table and must not: see the note
  # make_data_package.sh writes into that arm's directory. This wrapper used to
  # refuse here, before the exemption downstream could apply.
  if [ ! -f "$root/jobs.csv" ]; then
    mode=$(python3 - "$root/matrix.json" <<'MODEJSON'
import json, sys
print(json.load(open(sys.argv[1])).get("mode", ""))
MODEJSON
)
    [ "$mode" = "reset" ] || {
      echo "REFUSED: $root/jobs.csv is missing and mode is ${mode:-unset}, not reset" >&2
      exit 1
    }
  fi
  branches=$(find "$root" -maxdepth 1 -type d ! -path "$root" | wc -l | tr -d ' ')
  printf 'found  %-16s %s  (%s branch directories)\n' "$name" "$root" "$branches"
  roots+=("$root")
done

echo
primary="${roots[0]}"
python3 analysis/export_crc_ledger.py "$primary" "$primary/jobs.csv" \
  --out "$primary/crc_calibration.csv"
python3 analysis/recompute_crc_independent.py "$primary/crc_calibration.csv" \
  --curve "$primary/crc_curve_independent.csv"

# structural.csv is an INPUT to value_of_protocol, not only an output of
# structural.py, and d6-pilot-v2 had never had one written: two level-A rows
# failed on a file the raw tree did not hold either. Generate it for each
# reported matrix that is missing it, with the same command whose output the
# package already carries for the other two, rather than requiring a file no
# documented step produces.
for i in 0 1 2; do
  r="${roots[$i]}"
  if [ ! -f "$r/structural.csv" ]; then
    echo "generating $(basename "$r")/structural.csv"
    python3 -I analysis/structural.py "$r" "$r/jobs.csv" --out "$r/structural.csv" \
      >/dev/null || { echo "REFUSED: structural.py failed on $r" >&2; exit 1; }
  fi
done

bash scripts/make_data_package.sh "${roots[@]}"

tar -czf dist/csc-iot-data.tar.gz -C dist zenodo-data
echo
echo "tarball:"
ls -l dist/csc-iot-data.tar.gz
echo
echo "branch total (expected $((REPORTED_BRANCHES + CAMPAIGN_BRANCHES)) ="\
     "$REPORTED_BRANCHES reported + $CAMPAIGN_BRANCHES campaign):"
cat dist/zenodo-data/*/branch_index.txt | wc -l
echo
# The packaged RESULTS.md must be the corrected one. Checking that 0.1174 is
# absent was wrong: the file documents the correction in a sentence that names
# both figures, and a record that explains its own history is the point of having
# one. What must not appear is 0.1174 WITHOUT 0.1011 beside it -- that is a stale
# reading rather than a documented one.
r=dist/zenodo-data/RESULTS.md
[ -f "$r" ] || { echo "REFUSED: RESULTS.md is not in the package" >&2; exit 1; }
grep -q '0\.1011' "$r" || { echo "REFUSED: $r does not carry the corrected time-only control (0.1011)" >&2; exit 1; }
stale=$(grep -n '0\.1174' "$r" | grep -v '0\.1011' || true)
if [ -n "$stale" ]; then
  echo "REFUSED: $r states the superseded 0.1174 outside the correction note:" >&2
  echo "$stale" >&2
  exit 1
fi
echo "RESULTS.md: corrected (0.1011 present; 0.1174 only in the correction note)"
echo
# make_data_package.sh already fails on a placeholder outside the three documents
# and prints the documented mentions inside them. This scan is the second pair of
# eyes on the same question, with the same exclusions, so a clean build prints
# nothing and anything printed here is a real finding.
echo "placeholder scan (must print nothing):"
grep -rn "No Experiment Has Been Run\|Placeholder" dist/zenodo-data \
  --exclude=RESULTS.md --exclude=EXPERIMENT_PROTOCOL.md --exclude=CRC_AUDIT.md || true
