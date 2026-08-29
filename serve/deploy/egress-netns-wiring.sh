#!/usr/bin/env bash
# serve/deploy/egress-netns-wiring.sh — OS wiring that makes the egress proxy the SOLE egress (OP1 / A1).
#
# ⚠ REFERENCE / OPERATOR-RUN, NOT RUN IN-SESSION. This is the Layer-C half of OP1: a network namespace
# with deny-network by default plus an nftables ruleset that permits outbound traffic ONLY to the proxy
# address. It is what turns serve/deploy/egress_proxy.py (a reference handler) into an actual boundary.
#
# INERT BY DEFAULT: with no --apply it prints the rules it WOULD install and exits 0 without touching
# the kernel. Applying requires root on a real Linux target and an explicit --apply. This script makes
# no network call and installs nothing unless you ask it to.
#
# ┌─ host-as-TCB (R2) REVIEW BANNER ────────────────────────────────────────────────────────────────┐
# │ A boundary is only as good as its instantiation. Mis-wiring is the NAMED failure mode            │
# │ (docs/specs/host-tcb-hardening.spec.md; 03-architecture-spec §6.4). Before trusting an applied   │
# │ ruleset, run the acceptance gates below on-target and capture the transcript: deny-by-default    │
# │ must hold, ONLY the proxy must be reachable, and the DLP/rate/size trips must fire. A clean run  │
# │ is well-formed, NOT proof. This wiring bounds T6; it never closes it.                            │
# └──────────────────────────────────────────────────────────────────────────────────────────────────┘
set -euo pipefail

NETNS="${NETNS:-baseagent-egress}"
PROXY_ADDR="${PROXY_ADDR:-127.0.0.1}"
PROXY_PORT="${PROXY_PORT:-8443}"
APPLY=0
for arg in "$@"; do
  case "$arg" in
    --apply) APPLY=1 ;;
    -h|--help) grep '^#' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown arg: $arg" >&2; exit 2 ;;
  esac
done

read -r -d '' NFT_RULES <<EOF || true
table inet baseagent_egress {
  chain output {
    type filter hook output priority 0; policy drop;   # deny network* by default
    ct state established,related accept
    oifname "lo" accept
    ip daddr ${PROXY_ADDR} tcp dport ${PROXY_PORT} accept   # ONLY the egress proxy
    # everything else falls through to policy drop
  }
}
EOF

echo "== egress sole-path wiring (netns=${NETNS}, proxy=${PROXY_ADDR}:${PROXY_PORT}) =="
echo "-- nftables ruleset that WOULD be installed --"
echo "${NFT_RULES}"
echo "-- acceptance gates to run on-target (capture transcript) --"
echo "  G1 deny-by-default: from inside the netns, a connection to any non-proxy host TIMES OUT/refused"
echo "  G2 only-proxy:      a connection to ${PROXY_ADDR}:${PROXY_PORT} succeeds; all others do not"
echo "  G3 proxy controls:  through the proxy, DLP/rate/size trips still fire (serve/deploy/egress_proxy.py)"

if [[ "${APPLY}" -eq 0 ]]; then
  echo ""
  echo "INERT: no --apply given — nothing was changed. Re-run with --apply as root on a real Linux target."
  exit 0
fi

# --- apply path (operator, root, real Linux only) ---
if [[ "$(id -u)" -ne 0 ]]; then
  echo "ERROR: --apply requires root on a real Linux target." >&2
  exit 1
fi
if ! command -v nft >/dev/null 2>&1 || ! command -v ip >/dev/null 2>&1; then
  echo "ERROR: nftables (nft) and iproute2 (ip) are required to apply." >&2
  exit 1
fi
echo "Applying: creating netns ${NETNS} and installing the ruleset..."
ip netns add "${NETNS}" 2>/dev/null || true
printf '%s\n' "${NFT_RULES}" | ip netns exec "${NETNS}" nft -f -
echo "Applied. Now run G1–G3 and capture the transcript before trusting this boundary (R2)."
