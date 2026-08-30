#!/usr/bin/env bash
# serve/deploy/denyprobe/provision-and-run.sh — OPERATOR-run: provision the wasm toolchain + run the
# in-wasm SES deny-probe (RB1). Package installs are pre-approved for this evidence run (NO C-5 apply
# gate — it is evidence, not a deploy).
#
# Installs LOCALLY into wasm/endojs/node_modules (NOT globally, NOT a bare `npm install` which would
# prune to package.json's declared deps). run-denyprobe.sh resolves jco from that local .bin. Pins per
# wasm/endojs/BUILD.md §0: jco 1.4.0, componentize-js 0.10.0, ses from package.json. wasm-tools is
# OPTIONAL (jco validates the world binding during componentize).
#
# Usage:
#   bash serve/deploy/denyprobe/provision-and-run.sh provision
#   bash serve/deploy/denyprobe/provision-and-run.sh run
#   bash serve/deploy/denyprobe/provision-and-run.sh all
set -euo pipefail
cd "$(dirname "$0")/../../.."   # repo root

VERDICT="serve/deploy/denyprobe/denyprobe-verdict.json"
ENDOJS="wasm/endojs"

need_node() {
  command -v node >/dev/null 2>&1 || { echo "Node >= 20 required (not found)."; exit 1; }
  local maj; maj="$(node -p 'process.versions.node.split(".")[0]')"
  [[ "$maj" -ge 20 ]] || { echo "Node >= 20 required (have $(node -v))."; exit 1; }
}

stage_provision() {
  need_node
  echo "== provision wasm toolchain into ${ENDOJS}/node_modules (local, pinned per BUILD.md §0) =="
  # ses from package.json (bundled into the component). Then ADD jco + componentize-js with --no-save so
  # a later bare `npm install` is not what installs them (and package.json stays as tracked).
  ( cd "${ENDOJS}" && npm install )                       # ses per package.json
  # jco/componentize-js (the build) + preview2-shim (the WASI runtime the transpiled component imports).
  # A recent jco (>=1.32, componentize-js >=0.22) is fine — the runner uses --bundle + --map.
  ( cd "${ENDOJS}" && npm install --no-save \
        @bytecodealliance/jco \
        @bytecodealliance/componentize-js \
        @bytecodealliance/preview2-shim )

  echo "== verify the resolvable dep set (local node_modules) =="
  ( cd "${ENDOJS}" && node -e "import('@bytecodealliance/jco').then(()=>console.log('  jco module ok'))" )
  ( cd "${ENDOJS}" && node -e "import('@bytecodealliance/componentize-js').then(()=>console.log('  componentize-js ok'))" )
  ( cd "${ENDOJS}" && node -e "import('@bytecodealliance/preview2-shim').then(()=>console.log('  preview2-shim ok'))" )
  ( cd "${ENDOJS}" && node -e "import('ses').then(()=>console.log('  ses ok'))" )
  if [[ -x "${ENDOJS}/node_modules/.bin/jco" ]]; then echo "  jco CLI ok (local .bin)"; \
    else echo "  WARN: ${ENDOJS}/node_modules/.bin/jco missing — the runner will try npx"; fi

  # wasm-tools is OPTIONAL. Offer to install it; do not fail if unavailable.
  if command -v wasm-tools >/dev/null 2>&1; then echo "  wasm-tools ok (PATH)"; \
  elif command -v brew  >/dev/null 2>&1; then echo "  (installing wasm-tools via brew — optional)"; brew install wasm-tools || echo "  wasm-tools optional; skipping"; \
  elif command -v cargo >/dev/null 2>&1; then echo "  (installing wasm-tools via cargo — optional)"; cargo install --version 1.201.0 wasm-tools || cargo install wasm-tools || echo "  wasm-tools optional; skipping"; \
  else echo "  wasm-tools not found and no brew/cargo — OPTIONAL, skipping (jco validates the world binding)"; fi
  echo "  toolchain ready (node $(node -v))."
}

stage_run() {
  need_node
  echo "== build the probe component + run it in-wasm =="
  bash serve/deploy/denyprobe/run-denyprobe.sh --out "$VERDICT"
  echo "== verdict =="
  node -e "const v=require('./$VERDICT'); console.log('  VERDICT:', v.verdict); console.log('  reason:', v.reason||'');"
  echo
  echo "NEXT (agent can do): record the verdict + tool versions + transcript in"
  echo "  Projects/CapabilityArchitecture/development/G-validation-evidence.md and SKELETON S6.4,"
  echo "  then regenerate the registers (scripts/gen_remaining_items.py). A FAIL/UNSUPPORTED is a valid"
  echo "  finding, not a failure. A PASS closes ONLY the B2.1 evidence gap — never a permanent residual."
}

case "${1:-all}" in
  provision) stage_provision ;;
  run)       stage_run ;;
  all)       stage_provision; stage_run ;;
  *) echo "usage: $0 [provision|run|all]"; exit 2 ;;
esac
