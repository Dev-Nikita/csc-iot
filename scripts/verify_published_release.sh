#!/usr/bin/env bash
# After publishing on zenodo.org: download the published files and check they are
# byte-identical to the release candidate, then re-run the level-A audit on the
# DOWNLOADED copy. Run on the analysis host.
#
#   bash scripts/verify_published_release.sh <record-id> <version>
set -euo pipefail
cd "$(dirname "$0")/.."
ID="${1:?record id}"; VER="${2:?version}"; RC="dist/rc-v$VER"
[ -f "$RC/SHA256SUMS" ] || { echo "REFUSED: no release candidate at $RC" >&2; exit 1; }
DL=$(mktemp -d /tmp/zenodo-$ID-XXXXXX)
curl -fsSL "https://zenodo.org/api/records/$ID" -o "$DL/record.json"
python3 -I - "$DL/record.json" "$VER" > "$DL/files.tsv" <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
v = r.get("metadata", {}).get("version", "")
if v != sys.argv[2]:
    sys.exit(f"REFUSED: record version is {v!r}, expected {sys.argv[2]!r}")
files = r.get("files") or []
if isinstance(files, dict): files = files.get("entries", [])
for f in files:
    key = f.get("key") or f.get("filename")
    link = (f.get("links") or {}).get("self") or (f.get("links") or {}).get("content")
    print(f"{key}\t{link}")
PY
echo "published files:"; cat "$DL/files.tsv"
while IFS=$'\t' read -r key link; do
  curl -fsSL "$link" -o "$DL/$key"
done < "$DL/files.tsv"
echo "== identity with the release candidate"
fail=0
for f in csc-iot-data-v$VER.tar.gz csc-iot-source-v$VER.tar.gz; do
  want=$(grep " $f\$" "$RC/SHA256SUMS" | cut -d' ' -f1)
  got=$( [ -f "$DL/$f" ] && sha256sum "$DL/$f" | cut -d' ' -f1 || echo MISSING)
  echo "$f  rc=$want  published=$got"
  [ "$want" = "$got" ] || fail=1
done
[ $fail -eq 0 ] || { echo "REFUSED: the published files differ from the release candidate" >&2; exit 1; }
echo "== level-A audit on the downloaded copy"
X=$(mktemp -d /tmp/zenodo-recompute-XXXXXX)
tar -xzf "$DL/csc-iot-source-v$VER.tar.gz" -C "$X"; tar -xzf "$DL/csc-iot-data-v$VER.tar.gz" -C "$X"
( cd "$X/csc-iot-v$VER" && python3 -I scripts/audit_data_availability.py --package "$X/zenodo-data" --timeout 1800 | tail -15 )
echo "published v$VER (record $ID) is identical to $RC and recomputes"
