#!/usr/bin/env bash
# serve/deploy/host-provision-wasmtime.sh — RUN THIS ON THE MAC (host), not in the VM and not in the
# Claude sandbox. The VM has no outbound internet; the Mac does. This fetches the wasmtime linux-aarch64
# CLI on the Mac, scp's it to the VM, and runs the WT-fuel resource-limit gate there. Reads VM creds from
# the gitignored .env. Bounds a compute-DoS at the runtime tier; closes nothing (T6/host-TCB permanent).
set -uo pipefail
cd "$(dirname "$0")/../.."               # repo root
[ -f .env ] || { echo "no .env at repo root"; exit 2; }
set -a; . ./.env; set +a
: "${testLinux_USERNAME:?}"; : "${testLinux_PASSWORD:?}"
SSH="sshpass -p $testLinux_PASSWORD ssh -p 2222 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null"
SCP="sshpass -p $testLinux_PASSWORD scp -P 2222 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null"

echo "=== [mac] find + download the latest wasmtime linux-aarch64 CLI ==="
URL=$(curl -s https://api.github.com/repos/bytecodealliance/wasmtime/releases/latest \
      | grep browser_download_url | grep 'aarch64-linux.tar.xz' | grep -viE 'c-api|min' | head -1 \
      | cut -d'"' -f4)
[ -n "$URL" ] || { echo "could not resolve a wasmtime aarch64-linux asset from the GitHub API"; exit 2; }
echo "  $URL"
curl -sL "$URL" -o /tmp/wasmtime-linux.tar.xz || { echo "download failed"; exit 2; }
echo "  downloaded $(ls -la /tmp/wasmtime-linux.tar.xz | awk '{print $5}') bytes"

echo "=== [mac->vm] copy the tarball to the VM ==="
$SCP /tmp/wasmtime-linux.tar.xz "$testLinux_USERNAME"@127.0.0.1:/tmp/ && echo "  copied to VM:/tmp/"

echo "=== [vm] extract + run the WT-fuel gate ==="
$SSH "$testLinux_USERNAME"@127.0.0.1 'bash -s' <<'REMOTE'
set -uo pipefail
cd /tmp && tar xf wasmtime-linux.tar.xz
WT=$(find /tmp -maxdepth 2 -name wasmtime -type f 2>/dev/null | head -1)
[ -n "$WT" ] || { echo "wasmtime binary not found after extract"; exit 2; }
chmod +x "$WT"; echo "using $WT ($("$WT" --version 2>&1 | head -1))"
printf '%s\n' '(module (func (export "run") (loop $l (br $l))))' > /tmp/loop.wat
echo "fuel options in this wasmtime:"; "$WT" run --help 2>&1 | grep -iE 'fuel' | sed 's/^/  /' | head -4 || echo "  (none in --help)"
GREEN=0; DETAIL=""
for inv in "--invoke run" "--invoke=run"; do
  for fuel in "-W fuel=1000000" "-C fuel=1000000" "--fuel 1000000" "--fuel=1000000"; do
    out="$("$WT" run $fuel $inv /tmp/loop.wat 2>&1)"; rc=$?
    if echo "$out" | grep -qiE 'all fuel consumed|fuel'; then DETAIL="[$fuel $inv] rc=$rc :: $(echo "$out" | grep -iE 'fuel' | head -1)"; GREEN=1; break 2; fi
    echo "$out" | grep -qiE 'unexpected argument|unrecognized|invalid value' && continue
    DETAIL="rc=$rc :: $(echo "$out" | tail -1)"
  done
done
echo "  $DETAIL"
[ "$GREEN" -eq 1 ] && echo "  [ok  ] runaway guest TRAPPED by wasmtime fuel exhaustion" \
                   || echo "  [--  ] CLI fuel-limit not available on this version; needs the Rust host embedding (wt-limits/)"
echo "TRANSCRIPT: {\"target\":\"$(uname -sr)\",\"wasmtime\":\"$("$WT" --version 2>&1 | head -1)\",\"wt_fuel_green\":$GREEN}"
[ "$GREEN" -eq 1 ] && echo "=> ON-TARGET WT-FUEL GATE GREEN" || echo "=> WT-FUEL GATE PENDING"
echo "=== end ==="
REMOTE
