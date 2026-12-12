#!/usr/bin/env bash
# Build the archive release candidate, reproduce every level-A row from it in a
# clean directory, and scan it for credentials. Run ON THE ANALYSIS HOST.
#
#   bash scripts/build_release_candidate.sh 0.9
#
# Writes only under dist/ and a fresh temporary directory. Uploads nothing:
# publishing is a separate, manual step on zenodo.org (New version), after which
# scripts/verify_published_release.sh compares what was published with this RC.
#
# Refuses: a dirty tree, a HEAD that is not origin/main, a failing unit test, a
# level-A row that does not pass from the clean copy, or any secret-scan finding.
set -euo pipefail
cd "$(dirname "$0")/.."
VER="${1:?usage: $0 <version, e.g. 0.9>}"
RC="dist/rc-v$VER"

echo "== 1. tree state"
git fetch -q origin main
[ -z "$(git status --porcelain --untracked-files=no)" ] || { echo "REFUSED: tracked files modified" >&2; git status --short >&2; exit 1; }
HEAD=$(git rev-parse HEAD); ORIGIN=$(git rev-parse origin/main)
[ "$HEAD" = "$ORIGIN" ] || { echo "REFUSED: HEAD $HEAD is not origin/main $ORIGIN" >&2; exit 1; }
echo "HEAD $HEAD"

echo "== 2. unit tests"
for t in tests/test_independent_reference.py; do
  python3 -I "$t" > /tmp/rc-unit.txt 2>&1 || { cat /tmp/rc-unit.txt >&2; echo "REFUSED: unit tests fail" >&2; exit 1; }
  tail -2 /tmp/rc-unit.txt
done

echo "== 3. data package (twelve matrices)"
bash scripts/package_reported_matrices.sh | tail -12

echo "== 4. Gate 1 results into the package"
G=dist/zenodo-data/gate1-results
mkdir -p "$G"
for f in data/derived/gate1/*.csv data/derived/gate1/*.txt \
         data/derived/verify_decomposition.txt data/derived/transfer_without_splits.txt; do
  [ -f "$f" ] && cp "$f" "$G/"
done
cp gate1/*.md gate1/*.csv "$G/" 2>/dev/null || true
n=$(ls "$G" | wc -l | tr -d ' '); echo "gate1-results: $n files"
[ "$n" -ge 6 ] || { echo "REFUSED: Gate 1 results are missing from data/derived/gate1" >&2; exit 1; }
( cd dist/zenodo-data && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS )

echo "== 5. archives"
rm -rf "$RC"; mkdir -p "$RC"
tar -czf "$RC/csc-iot-data-v$VER.tar.gz" -C dist zenodo-data
git archive --format=tar.gz --prefix="csc-iot-v$VER/" -o "$RC/csc-iot-source-v$VER.tar.gz" HEAD
cp data_availability.csv CITATION.cff "$RC/"

echo "== 6. clean reproduction of every level-A row"
CLEAN=$(mktemp -d /tmp/rc-clean-XXXXXX)
tar -xzf "$RC/csc-iot-source-v$VER.tar.gz" -C "$CLEAN"
tar -xzf "$RC/csc-iot-data-v$VER.tar.gz" -C "$CLEAN"
( set +e; cd "$CLEAN/csc-iot-v$VER" && \
  python3 -I scripts/audit_data_availability.py --package "$CLEAN/zenodo-data" --timeout 1800 \
    | tee "$OLDPWD/$RC/clean_reproduction.txt"; echo "audit exit: ${PIPESTATUS[0]}" | tee -a "$OLDPWD/$RC/clean_reproduction.txt" )
cp "$CLEAN/csc-iot-v$VER/data_availability_report.json" "$RC/" 2>/dev/null || true
grep -q "audit exit: 0" "$RC/clean_reproduction.txt" || { echo "REFUSED: a level-A row failed from the clean copy; see $RC/clean_reproduction.txt" >&2; exit 1; }

echo "== 7. secret scan (source and data)"
python3 -I scripts/secret_scan.py "$CLEAN/csc-iot-v$VER" "$CLEAN/zenodo-data" \
  --allow scripts/secret_scan_allow.txt > "$RC/secret_scan.txt" || true
tail -25 "$RC/secret_scan.txt"
grep -q "secret scan: 0 finding" "$RC/secret_scan.txt" || { echo "REFUSED: secret-scan findings; see $RC/secret_scan.txt" >&2; exit 1; }

echo "== 8. manifest"
( cd "$RC" && sha256sum csc-iot-data-v$VER.tar.gz csc-iot-source-v$VER.tar.gz data_availability.csv CITATION.cff > SHA256SUMS )
cat > "$RC/RC_MANIFEST.txt" <<MAN
csc-iot release candidate v$VER
built      $(date -u +%Y-%m-%dT%H:%M:%SZ) on the analysis host
git HEAD   $HEAD (= origin/main)
clean dir  $CLEAN
level A    all rows pass from the clean copy (clean_reproduction.txt)
secrets    0 findings (secret_scan.txt)
files      see SHA256SUMS; upload exactly csc-iot-data-v$VER.tar.gz and csc-iot-source-v$VER.tar.gz
MAN
cat "$RC/SHA256SUMS"
echo "RC ready: $RC  -- nothing has been uploaded"
