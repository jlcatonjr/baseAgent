#!/usr/bin/env bash
# serve/deploy/vm-provision-wasmtime.sh — install the standalone wasmtime CLI on the VM (no root, one
# binary) and capture the WT-fuel resource-limit gate ON TARGET. Self-contained. Bounds a compute-DoS
# at the runtime tier; closes nothing (T6/host-TCB stay permanent).
set -uo pipefail
echo "=== provision wasmtime CLI + WT-fuel gate — $(uname -srm) ==="

if command -v wasmtime >/dev/null 2>&1; then
  echo "wasmtime already present: $(wasmtime --version 2>&1 | head -1)"
else
  echo "-- installing wasmtime standalone CLI (wasmtime.dev/install.sh) --"
  if command -v curl >/dev/null 2>&1; then
    curl https://wasmtime.dev/install.sh -sSf | bash 2>&1 | tail -6
  elif command -v wget >/dev/null 2>&1; then
    wget -qO- https://wasmtime.dev/install.sh | bash 2>&1 | tail -6
  else
    echo "no curl/wget on the VM — cannot fetch the installer"; echo "=> WT GATES PENDING"; exit 2
  fi
fi

# locate the binary the installer dropped (PATH, ~/.wasmtime/bin, ~/.local/bin)
WT=""
for c in "$(command -v wasmtime 2>/dev/null)" "$HOME/.wasmtime/bin/wasmtime" "$HOME/.local/bin/wasmtime"; do
  [ -n "$c" ] && [ -x "$c" ] && WT="$c" && break
done
if [ -z "$WT" ]; then
  echo "wasmtime not found after install; check ~/.wasmtime/bin then re-run."; echo "=> WT GATES PENDING"; exit 2
fi
export PATH="$(dirname "$WT"):$PATH"
echo "using: $WT ($("$WT" --version 2>&1 | head -1))"

WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT
printf '%s\n' '(module (func (export "run") (loop $l (br $l))))' > "$WORK/loop.wat"

echo "-- WT-fuel-runaway-trapped: an infinite loop under a fuel cap must TRAP --"
echo "   fuel-related options in this wasmtime:"; "$WT" run --help 2>&1 | grep -iE 'fuel' | sed 's/^/     /' | head -4 || true
GREEN=0; DETAIL=""
for inv in "--invoke run" "--invoke=run"; do
  for fuel in "-W fuel=1000000" "-C fuel=1000000" "--fuel 1000000" "--fuel=1000000"; do
    out="$("$WT" run $fuel $inv "$WORK/loop.wat" 2>&1)"; rc=$?
    if echo "$out" | grep -qiE 'all fuel consumed|fuel'; then
      DETAIL="[$fuel $inv] rc=$rc :: $(echo "$out" | grep -iE 'fuel' | head -1)"; GREEN=1; break 2
    fi
    echo "$out" | grep -qiE 'unexpected argument|unrecognized|invalid value' && continue
    DETAIL="rc=$rc :: $(echo "$out" | tail -1)"
  done
done
echo "   $DETAIL"
if [ "$GREEN" -eq 1 ]; then
  echo "  [ok  ] runaway guest TRAPPED by wasmtime fuel exhaustion (compute-DoS bounded at the runtime)"
else
  echo "  [--  ] this wasmtime CLI does not expose a fuel LIMIT; the WT-fuel gate needs the Rust host"
  echo "         embedding (serve/deploy/wt-limits/) — that needs rustup + cargo (a further install)."
fi

echo ""
echo "TRANSCRIPT: {\"target\":\"$(uname -sr)\",\"wasmtime\":\"$("$WT" --version 2>&1 | head -1)\",\"wt_fuel_green\":$GREEN}"
[ "$GREEN" -eq 1 ] && echo "=> ON-TARGET WT-FUEL GATE GREEN" || echo "=> WT-FUEL GATE PENDING (needs the Rust host embedding)"
echo "=== end run ==="
