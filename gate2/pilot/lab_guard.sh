#!/usr/bin/env bash
# Refuse to run anything destructive outside the dedicated lab VM.
# Kills, network isolation and container pauses are the experiment; on the
# production host they would be an outage.
set -euo pipefail
h=$(hostname)
case "$h" in cybernord-prod-*) echo "REFUSED: $h is production" >&2; exit 1;; esac
if ip -o addr 2>/dev/null | grep -q '178\.105\.160\.221'; then echo "REFUSED: production address present" >&2; exit 1; fi
[ -f /etc/csc-lab-vm ] || { echo "REFUSED: /etc/csc-lab-vm is absent; create it only on the lab VM" >&2; exit 1; }
[ -d /root/csc-iot/data/raw ] && { echo "REFUSED: the analysis data tree is on this machine; this is not a lab VM" >&2; exit 1; }
echo "lab guard: ok ($h)"
