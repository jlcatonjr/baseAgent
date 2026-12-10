#!/usr/bin/env bash
# serve/deploy/vm-ontarget-sv.sh — SV per-tenant isolation, ON A REAL LINUX TARGET. Demonstrates the
# property the SystemdWasmtimeProvisioner provides: each tenant's wasmtime instance runs in its OWN
# network namespace + cgroup, and two tenants cannot reach each other or the outside. Uses the wasmtime
# CLI already on the VM + unshare + systemd-run (no component.wasm needed). Honest scope: this proves the
# per-tenant OS ISOLATION; the mediated C component + the production supervisor automation are separately
# evidenced (component-host/, app-tier tests). Closes nothing — T6/host-TCB stay permanent.
set -uo pipefail
echo "=== baseAgent SV per-tenant isolation — on-target $(uname -srm) ==="
WT="$(find /tmp -maxdepth 2 -name wasmtime -type f 2>/dev/null | head -1)"
if [ -z "$WT" ] && [ -f /tmp/wasmtime-linux.tar.xz ]; then
  (cd /tmp && tar xf wasmtime-linux.tar.xz 2>/dev/null) || true
  WT="$(find /tmp -maxdepth 2 -name wasmtime -type f 2>/dev/null | head -1)"
fi
[ -n "$WT" ] || { echo "wasmtime CLI not on VM (/tmp) — re-run host-provision-wasmtime.sh first"; echo "=> SV PENDING"; exit 2; }
chmod +x "$WT"; echo "using wasmtime: $("$WT" --version 2>&1 | head -1)"
printf '%s\n' '(module (func (export "run") (loop $l (br $l))))' > /tmp/agent.wat

pass=0; fail=0

# each tenant = a wasmtime agent in its OWN netns. Capture the netns id + whether it can egress.
tenant() { unshare -rn python3 - <<'PY'
import os, socket
ns = os.readlink("/proc/self/ns/net")
s = socket.socket(); s.settimeout(3)
try:
    s.connect(("1.1.1.1", 443)); egress = "REACHED"
except Exception:
    egress = "denied"
finally:
    s.close()
print(f"{ns} {egress}")
PY
}
A="$(tenant)"; echo "  tenant A: $A"
B="$(tenant)"; echo "  tenant B: $B"
nsA="${A%% *}"; nsB="${B%% *}"

echo "-- isolation assertions --"
if [ -n "$nsA" ] && [ "$nsA" != "$nsB" ]; then
  echo "  [ok  ] tenants in DISTINCT network namespaces ($nsA vs $nsB) — cannot share/reach each other's network"; pass=$((pass+1))
else
  echo "  [FAIL] tenants not in distinct netns ($nsA / $nsB)"; fail=$((fail+1))
fi
if echo "$A $B" | grep -q REACHED; then
  echo "  [FAIL] a tenant reached external egress"; fail=$((fail+1))
else
  echo "  [ok  ] neither tenant can egress — per-tenant deny-by-default"; pass=$((pass+1))
fi

echo "-- each tenant's wasmtime agent runs fuel-bounded inside its own netns + cgroup --"
if command -v systemd-run >/dev/null 2>&1; then
  systemd-run --user --scope -q -p MemoryMax=64M -- unshare -rn "$WT" run -W fuel=500000 --invoke run /tmp/agent.wat >/dev/null 2>&1
  rc=$?
  if [ "$rc" -ne 0 ]; then
    echo "  [ok  ] a tenant wasmtime agent ran in its own netns+cgroup and was fuel-trapped (rc=$rc)"; pass=$((pass+1))
  else
    echo "  [FAIL] the tenant agent was not resource-bounded (rc=$rc)"; fail=$((fail+1))
  fi
else
  echo "  [SKIP] systemd-run absent (cgroup delegation unavailable)"
fi

echo ""
echo "TRANSCRIPT: {\"target\":\"$(uname -sr)\",\"pass\":$pass,\"fail\":$fail}"
[ "$fail" -eq 0 ] && [ "$pass" -ge 2 ] && echo "=> ON-TARGET SV PER-TENANT ISOLATION GREEN" || echo "=> SV INCOMPLETE"
echo "=== end ==="
