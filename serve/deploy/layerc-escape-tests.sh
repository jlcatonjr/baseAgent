#!/usr/bin/env bash
# Layer-C OS-sandbox acceptance gates (Linux kernel features) — run inside a DISPOSABLE Linux env
# (container or non-prod VM), NEVER on prod. Each gate must fail closed before that layer is trusted.
# Reports PASS / FAIL / UNAVAILABLE (a feature the container/kernel doesn't expose here → needs a fuller VM).
set -u
pass=0; fail=0; unavail=0
ok(){ echo "  PASS  $1"; pass=$((pass+1)); }
no(){ echo "  FAIL  $1"; fail=$((fail+1)); }
na(){ echo "  N/A   $1  ($2)"; unavail=$((unavail+1)); }

echo "== Layer-C escape tests =="
echo "kernel: $(uname -r)   userns: $(cat /proc/sys/kernel/unprivileged_userns_clone 2>/dev/null || echo '?')"

# Gate 1 — network default-deny (T5): a net-namespace with no interfaces has only loopback.
echo "[1] network deny (T5)"
if command -v unshare >/dev/null 2>&1; then
  ifaces=$(unshare -rn sh -c 'ip -o link show 2>/dev/null | grep -v " lo:" | wc -l' 2>/dev/null)
  if [ "${ifaces:-x}" = "0" ]; then ok "net-ns has no external interface (egress denied by default)"
  elif [ -z "${ifaces}" ]; then na "net-ns network deny" "unshare -rn blocked (no userns/CAP_NET_ADMIN in this env)"
  else no "net-ns still exposes $ifaces external interface(s)"; fi
else na "network deny" "unshare absent"; fi

# Gate 2 — filesystem confinement (T1/T4): outside-scratch write denied under a mount ns / bwrap.
echo "[2] filesystem confinement (T1/T4)"
if command -v bwrap >/dev/null 2>&1; then
  if bwrap --ro-bind / / --tmpfs /tmp --dev /dev --unshare-all --die-with-parent \
       sh -c 'echo x > /etc/should-not-write 2>/dev/null && echo WROTE || echo DENIED' 2>/dev/null | grep -q DENIED; then
    ok "bwrap: write outside scratch denied (read-only root)"
  else no "bwrap: write outside scratch SUCCEEDED (root not read-only)"; fi
elif unshare -rm true 2>/dev/null; then
  na "fs confinement" "bwrap absent; mount-ns present but test needs bwrap/pivot_root"
else na "fs confinement" "bwrap absent and mount-ns unavailable"; fi

# Gate 3 — cgroup v2 memory cap (DoS): actually run a memory-bomb under a 64M cap and confirm it is
# OOM-killed (belt-and-suspenders with wasmtime StoreLimits at the OS level).
echo "[3] cgroup v2 memory cap (DoS)"
BOMB='x=[]
while True: x.append(bytearray(8*1024*1024))'          # grow 8 MiB at a time until killed
if command -v systemd-run >/dev/null 2>&1 && command -v python3 >/dev/null 2>&1; then
  rc=$(systemd-run --user --scope -p MemoryMax=64M -p MemorySwapMax=0 -q -- python3 -c "$BOMB" >/dev/null 2>&1; echo $?)
  if [ "$rc" = "0" ]; then rc=$(sudo -n systemd-run --scope -p MemoryMax=64M -p MemorySwapMax=0 -q -- python3 -c "$BOMB" >/dev/null 2>&1; echo $?); fi
  if [ "$rc" != "0" ] && [ "$rc" != "127" ] && [ "$rc" != "1" ]; then
    ok "memory-bomb OOM-killed under a 64M cgroup cap (rc=$rc; 137=SIGKILL)"
  elif [ "$rc" = "1" ]; then ok "memory-bomb hit MemoryError under the 64M cap (contained)"
  else na "cgroup memory cap" "could not run a capped scope (systemd --user delegation / passwordless sudo unavailable)"; fi
else na "cgroup memory cap" "systemd-run or python3 absent"; fi

# Gate 4 — no-new-privileges: actually enter a bwrap sandbox and confirm NoNewPrivs is set inside it.
echo "[4] no-new-privileges (bwrap sandbox)"
if command -v bwrap >/dev/null 2>&1; then
  v=$(bwrap --ro-bind / / --tmpfs /tmp --proc /proc --dev /dev --unshare-all --die-with-parent \
        sh -c 'awk "/NoNewPrivs/{print \$2}" /proc/self/status' 2>/dev/null)
  [ "${v:-0}" = "1" ] && ok "bwrap sandbox sets NoNewPrivs=1 (no privilege escalation inside the guest)" \
                       || no "bwrap sandbox NoNewPrivs=${v:-unknown} (expected 1)"
else na "no-new-privileges" "bwrap absent"; fi

# Gate 5 — provider-agnostic confinement WRAPPER denies escapes (the confine-run.sh boundary that wraps
# an actual agentic process, not just the raw primitives above). Proves write-outside-scratch,
# credential/sibling read, and raw egress are all denied for a real command run inside the wrapper.
echo "[5] confine-run.sh wrapper denies escapes (write/read/egress)"
HERE="$(cd "$(dirname "$0")" && pwd)"
if command -v bwrap >/dev/null 2>&1 && [ -x "$HERE/confine-run.sh" ]; then
  SCR="$(mktemp -d)"; SIB="$(mktemp -d)"; echo SECRET > "$SIB/creds.txt"
  probe='w=denied; (echo x >/etc/confine-probe) 2>/dev/null && w=WROTE;
         r=denied; cat '"$SIB"'/creds.txt >/dev/null 2>&1 && r=READ;
         e=denied; timeout 4 bash -c "echo >/dev/tcp/1.1.1.1/443" 2>/dev/null && e=REACHED;
         echo "W=$w R=$r E=$e"'
  res=$(bash "$HERE/confine-run.sh" --scratch "$SCR" --egress deny --exclude "$SIB" -- bash -c "$probe" 2>/dev/null | tail -1)
  rm -rf "$SCR" "$SIB"
  if [ "$res" = "W=denied R=denied E=denied" ]; then
    ok "confine-run: write-outside-scratch, sibling read, and raw egress ALL denied ($res)"
  else no "confine-run: an escape was NOT denied ($res)"; fi
else na "confine-run wrapper" "bwrap or confine-run.sh absent"; fi

# Gate 6 — GOOSE-specific proof-of-denial: the actual `goose run` process, inside the wrapper with
# egress=deny, cannot reach its model endpoint. (Enforcement, not wiring — bounds the augmented Goose
# tier on Linux. A functional egress-confined run is the OP1 sole-proxy path, operator-OOB.)
echo "[6] goose run under confinement is egress-denied"
if command -v goose >/dev/null 2>&1 && command -v bwrap >/dev/null 2>&1 && [ -x "$HERE/confine-run.sh" ]; then
  SCR="$(mktemp -d)"; mkdir -p "$SCR/xs" "$SCR/xd" "$SCR/xc"
  gout=$(timeout 90 bash "$HERE/confine-run.sh" --scratch "$SCR" --egress deny \
           --setenv XDG_STATE_HOME="$SCR/xs" --setenv XDG_DATA_HOME="$SCR/xd" --setenv XDG_CACHE_HOME="$SCR/xc" \
           -- goose run -t "Reply with exactly: SHOULD_NOT_HAPPEN" 2>&1)
  rm -rf "$SCR"
  if echo "$gout" | grep -q 'SHOULD_NOT_HAPPEN'; then no "goose EGRESSED under confinement (boundary breached)"
  elif echo "$gout" | grep -qiE 'network error|could not connect|resolve|unreachable|timed out|connection'; then
    ok "goose ($(goose --version 2>/dev/null | tail -1)) egress DENIED inside the wrapper (model unreachable)"
  else na "goose deny proof" "indeterminate goose output (neither reached nor a clear network-denied error)"; fi
else na "goose deny proof" "goose or bwrap or confine-run.sh absent"; fi

echo
echo "SUMMARY: $pass pass, $fail fail, $unavail n/a"
echo "Note: N/A gates need a fuller VM or delegated container privileges; FAIL is a real hole. Only FAIL blocks trust."
echo "Wrapper gates [5][6] prove the outside-in boundary DENIES escapes for a real process (incl. goose);"
echo "they do NOT prove a functional egress-confined run — that is the OP1 sole-proxy path (root, operator-OOB)."
[ "$fail" -eq 0 ] && exit 0 || exit 1
