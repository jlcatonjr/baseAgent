#!/usr/bin/env bash
# run-all.sh — clear the hard gate end to end: verify the toolchain, build all four Route-W guests,
# run the conformance harness on each artifact, and print a summary. Run after 00-install-toolchain.sh
# (or let this tell you what's missing).
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
here="$(dirname "${BASH_SOURCE[0]}")"

log "toolchain check"
bash "$here/00-install-toolchain.sh" --check || true
echo

declare -A RESULT
for g in rust ccpp cxx endojs; do
  echo; log "================= build $g ================="
  # merge stderr into stdout so tool/`die` errors are captured even when you redirect with `>`
  if bash "$here/build-$g.sh" 2>&1; then RESULT[$g]="PASS"; else RESULT[$g]="FAIL (see log above)"; fi
done

echo; log "================= SUMMARY ================="
for g in rust ccpp cxx endojs; do printf '  %-8s %s\n' "$g" "${RESULT[$g]:-SKIP}"; done
echo
log "Route-W baseline status: Rust + C are the priority (WASM baseline); Endo.js validates SES-in-wasm."
log "Per the operator directive, Route-C (native + OS sandbox) is developed only AFTER Rust + C Route-W are green."
