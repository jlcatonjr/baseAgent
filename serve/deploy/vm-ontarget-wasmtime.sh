#!/usr/bin/env bash
# serve/deploy/vm-ontarget-wasmtime.sh — probe the VM toolchain and, if wasmtime is present, capture the
# WT-fuel resource-limit gate ON TARGET. Self-contained (writes a tiny .wat inline; no repo checkout, no
# cargo build). Bounds a compute-DoS at the runtime tier; closes nothing (T6/host-TCB stay permanent).
set -uo pipefail
echo "=== baseAgent wasmtime probe — $(uname -srm) | $(python3 -V 2>&1) ==="
echo "-- toolchain presence --"
for t in wasmtime cargo rustc wasm-tools gcc; do
  if command -v "$t" >/dev/null 2>&1; then
    echo "  [have] $t -> $("$t" --version 2>&1 | head -1)"
  else
    echo "  [MISS] $t"
  fi
done

# discover wasmtime the way vm-ontarget-sv.sh does: PATH first, then /tmp (where host-provision-wasmtime.sh
# unpacks it — a non-login shell won't have ~/.wasmtime/bin on PATH, so a bare `command -v` can miss it).
WT="$(command -v wasmtime 2>/dev/null || true)"
if [ -z "$WT" ]; then
  WT="$(find /tmp "$HOME" -maxdepth 3 -name wasmtime -type f 2>/dev/null | head -1)"
  [ -z "$WT" ] && [ -f /tmp/wasmtime-linux.tar.xz ] && { (cd /tmp && tar xf wasmtime-linux.tar.xz 2>/dev/null) || true; \
    WT="$(find /tmp -maxdepth 2 -name wasmtime -type f 2>/dev/null | head -1)"; }
fi
if [ -z "$WT" ]; then
  echo ""
  echo "wasmtime ABSENT — install the standalone CLI (no root, ~1 binary, the VM has NAT internet):"
  echo "  curl https://wasmtime.dev/install.sh -sSf | bash    # then: source ~/.bashrc  (or ~/.profile)"
  echo "=> WT GATES PENDING (toolchain not provisioned)"
  echo "=== end probe ==="
  exit 0
fi
chmod +x "$WT" 2>/dev/null || true
echo "using wasmtime: $WT ($("$WT" --version 2>&1 | head -1))"

echo "-- discover the fuel CLI flag for this wasmtime version --"
HELP="$("$WT" run --help 2>&1)"
echo "$HELP" | grep -iE 'fuel' | sed 's/^/    /' | head -4 || echo "    (no 'fuel' in run --help)"

WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT
cat > "$WORK/loop.wat" <<'WAT'
(module (func (export "run") (loop $l (br $l))))
WAT

echo "-- WT-fuel-runaway-trapped: an infinite loop under a fuel cap must TRAP --"
# try the known flag spellings across wasmtime versions; capture whichever the CLI accepts.
try_fuel() {
  for inv in "--invoke run" "--invoke=run"; do
    for fuel in "-W fuel=1000000" "-C fuel=1000000" "--fuel 1000000" "--fuel=1000000"; do
      out="$("$WT" run $fuel $inv "$WORK/loop.wat" 2>&1)"; rc=$?
      if echo "$out" | grep -qiE 'fuel'; then echo "FLAG=[$fuel $inv] rc=$rc :: $(echo "$out" | grep -iE 'fuel' | head -1)"; return 0; fi
      # a flag the CLI rejects prints an argument/usage error; skip to the next spelling
      if echo "$out" | grep -qiE 'unexpected argument|unrecognized|invalid value|error: unexpected'; then continue; fi
      # ran without a fuel-related trap (e.g. flag ignored): record and keep trying other spellings
      LAST="rc=$rc :: $(echo "$out" | tail -1)"
    done
  done
  echo "NO_FUEL_TRAP ${LAST:-no-output}"; return 1
}
RES="$(try_fuel)"; echo "  $RES"
if echo "$RES" | grep -qiE 'fuel'; then
  echo "  [ok  ] runaway guest TRAPPED by wasmtime fuel exhaustion"
  GREEN=1
else
  echo "  [--  ] could not trip a fuel trap via the CLI on this version — needs the Rust host embedding"
  echo "         (serve/deploy/wt-limits/, cargo build) which requires rustup + build-essential"
  GREEN=0
fi

echo ""
echo "TRANSCRIPT: {\"target\":\"$(uname -sr)\",\"wasmtime\":\"$("$WT" --version 2>&1 | head -1)\",\"wt_fuel_green\":$GREEN}"
[ "$GREEN" -eq 1 ] && echo "=> ON-TARGET WT-FUEL GATE GREEN" || echo "=> WT-FUEL GATE PENDING (see note above)"
echo "=== end probe ==="
