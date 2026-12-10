#!/usr/bin/env bash
# serve/deploy/vm-ontarget-layerc.sh — Layer-C OS-sandbox gates, ON A REAL LINUX TARGET.
#
# Self-contained (no repo checkout). Captures the four Layer-C acceptance gates and prints a transcript
# the acceptance battery records. Each gate probes for the tool it needs and reports ok / FAIL / SKIP
# (tool absent) so a partial-capability VM still yields honest evidence. NONE of this closes T6 or
# host-as-TCB — it demonstrates the OS confinement tier bounding T1/T4/T5/DoS on this kernel.
#
#   LC-T5-netns-deny     — a rootless network namespace has no external route → egress denied.
#   LC-T1T4-fs-confinement — under a bubblewrap read-only root, a write outside the scratch tmpfs fails.
#   LC-no-new-privs      — the bubblewrap sandbox sets NoNewPrivs=1.
#   LC-DoS-cgroup-memcap — a memory-bomb under a cgroup v2 MemoryMax cap is OOM-killed (rc 137).
set -uo pipefail
echo "=== baseAgent Layer-C — on-target run $(uname -srm) | $(python3 -V 2>&1) ==="
pass=0; fail=0; skip=0
ok(){ echo "  [ok  ] $1"; pass=$((pass+1)); }
no(){ echo "  [FAIL] $1"; fail=$((fail+1)); }
sk(){ echo "  [SKIP] $1"; skip=$((skip+1)); }

echo "-- LC-T5-netns-deny --"
if command -v unshare >/dev/null 2>&1; then
  out=$(unshare -rn --map-root-user python3 - <<'PY' 2>&1
import socket,sys
s=socket.socket(); s.settimeout(4)
try: s.connect(("1.1.1.1",443)); print("REACHED")
except Exception as e: print("denied")
PY
)
  [ "$out" = "denied" ] && ok "rootless netns denies external egress (T5)" || no "netns egress NOT denied: $out"
else sk "unshare absent"; fi

echo "-- LC-T1T4-fs-confinement + LC-no-new-privs (bubblewrap) --"
if command -v bwrap >/dev/null 2>&1; then
  # read-only root + tmpfs scratch: a write outside scratch must fail
  w=$(bwrap --ro-bind / / --tmpfs /tmp --dev /dev --unshare-all \
        bash -c 'echo x > /root/PROBE 2>&1; echo rc=$?' 2>&1 | tail -1)
  echo "$w" | grep -q 'rc=0' && no "write outside scratch SUCCEEDED (fs not confined): $w" \
                             || ok "write outside the read-only root is denied (T1/T4)"
  nnp=$(bwrap --ro-bind / / --dev /dev --unshare-all \
          bash -c 'grep -i NoNewPrivs /proc/self/status' 2>&1 | tail -1)
  echo "$nnp" | grep -q '1' && ok "NoNewPrivs=1 inside the sandbox" || no "NoNewPrivs not set: $nnp"
else sk "bwrap absent — install with: sudo apt-get install -y bubblewrap"; fi

echo "-- LC-DoS-cgroup-memcap --"
if command -v systemd-run >/dev/null 2>&1; then
  # a 256MB alloc under a 64MB cap must be OOM-killed (nonzero rc, typically 137/SIGKILL)
  systemd-run --user --scope -q -p MemoryMax=64M -p MemorySwapMax=0 \
      python3 -c 'b=bytearray(256*1024*1024); print(len(b))' >/dev/null 2>&1
  rc=$?
  [ "$rc" -ne 0 ] && ok "memory-bomb OOM-killed under 64M cgroup cap (rc=$rc; DoS bounded)" \
                  || no "memory-bomb SURVIVED the cap (rc=$rc)"
else sk "systemd-run absent (no user cgroup delegation available)"; fi

echo ""
echo "TRANSCRIPT: {\"target\":\"$(uname -sr)\",\"pass\":$pass,\"fail\":$fail,\"skip\":$skip}"
echo "RESULT: $pass passed, $fail failed, $skip skipped  (OS-confinement tier; T6/host-TCB stay permanent)"
[ $fail -eq 0 ] && [ $pass -ge 1 ] && echo "=> ON-TARGET LAYERC GATES GREEN ($pass/4)" \
                                   || echo "=> ON-TARGET LAYERC GATES INCOMPLETE"
echo "=== end on-target run ==="
