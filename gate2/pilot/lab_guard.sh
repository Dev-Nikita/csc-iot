#!/usr/bin/env bash
# Refuse to run anything destructive outside the dedicated lab VM.
# Kills, network isolation and container pauses are the experiment; on the
# production host they would be an outage. The production host's name and
# address are compared by SHA-256 so the archive does not carry them.
set -euo pipefail
PROD_HOST_SHA=fc1ff587cd8364f2a185494b23c8cc7ffb4f5269dd9318f0d0d5964e68a42fb2
PROD_ADDR_SHA=429ce069d60ce90311c65cd211baef7653504ad3d3469cf56dc6093cb97270c3
sha() { printf '%s' "$1" | sha256sum | cut -d' ' -f1; }
[ "$(sha "$(hostname)")" = "$PROD_HOST_SHA" ] && { echo "REFUSED: this is the production host" >&2; exit 1; }
for a in $(ip -o addr 2>/dev/null | awk '{print $4}' | cut -d/ -f1); do
  [ "$(sha "$a")" = "$PROD_ADDR_SHA" ] && { echo "REFUSED: production address present" >&2; exit 1; }
done
[ -f /etc/csc-lab-vm ] || { echo "REFUSED: /etc/csc-lab-vm is absent; create it only on the lab VM" >&2; exit 1; }
[ -d /root/csc-iot/data/raw ] && { echo "REFUSED: the analysis data tree is on this machine; this is not a lab VM" >&2; exit 1; }
echo "lab guard: ok ($(hostname))"
