#!/usr/bin/env bash
# serve/deploy/denyprobe/run-denyprobe.sh — convenience RUNNER for the in-wasm SES deny-probe (RB1).
#
# ⚠ REFERENCE / TOOLCHAIN-HOST RUNNER. This does NOT run in-session. It is a thin orchestrator over the
# existing harness — it does NOT re-implement any verdict logic (that lives in deny_probe.mjs, whose
# contract is expected-result.json). Its ONE owned job is toolchain detection.
#
# REQUIRED: {jco, node}. jco does the componentize+transpile build (it pulls componentize-js; ses is
# bundled from wasm/endojs/node_modules). OPTIONAL: wasm-tools — used only for an extra `validate` pass;
# if absent, the runner warns and skips validation (jco validates the world binding during componentize).
#
# Tools are resolved from PATH, then wasm/endojs/node_modules/.bin (local install), then `npx` for jco —
# so a LOCAL `npm install @bytecodealliance/jco` works without a global install. If jco/node cannot be
# resolved, it emits VERDICT: PENDING and exits NON-ZERO — a missing toolchain can never read as PASS.
#
# A PASS closes ONLY the B2.1 evidence gap (the SES deny-side in-component). It does NOT close any
# permanent residual: T6 (LLM-endpoint exfiltration) and host-as-TCB stay bounded and monitored.
#
# Usage:  bash serve/deploy/denyprobe/run-denyprobe.sh [--out <verdict.json>]
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "${HERE}/../../.." && pwd)"
LOCALBIN="${REPO}/wasm/endojs/node_modules/.bin"
OUT="${HERE}/denyprobe-verdict.json"
for ((i = 1; i <= $#; i++)); do
  case "${!i}" in
    --out) j=$((i + 1)); OUT="${!j}" ;;
    -h|--help) grep '^#' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
  esac
done

# Resolve a tool: PATH first, then the local node_modules/.bin. Echoes a runnable command or "".
resolve() {
  if command -v "$1" >/dev/null 2>&1; then command -v "$1"
  elif [[ -x "${LOCALBIN}/$1" ]]; then echo "${LOCALBIN}/$1"
  else echo ""; fi
}

NODE="$(resolve node)"
JCO="$(resolve jco)"
# npx fallback for jco (a local install exposes it via `npx jco` even if the .bin symlink is unusual).
if [[ -z "${JCO}" ]] && command -v npx >/dev/null 2>&1 && [[ -d "${REPO}/wasm/endojs/node_modules/@bytecodealliance/jco" ]]; then
  JCO="npx --prefix ${REPO}/wasm/endojs jco"
fi
WASMTOOLS="$(resolve wasm-tools)"

# ---- toolchain gate: REQUIRE {jco, node}; wasm-tools optional ---------------------------------------
missing=()
[[ -z "${NODE}" ]] && missing+=("node")
[[ -z "${JCO}" ]] && missing+=("jco")

if [[ ${#missing[@]} -gt 0 ]]; then
  cat > "${OUT}" <<EOF
{
  "signal": "denyprobe-verdict",
  "item": "RB1",
  "phase": "2",
  "ran_in_session": false,
  "verdict": "PENDING",
  "reason": "toolchain incomplete on this host (missing: ${missing[*]}). Needs Node>=20 + jco (with componentize-js) + ses; run serve/deploy/denyprobe/provision-and-run.sh provision.",
  "observed": null
}
EOF
  echo "VERDICT: PENDING (missing toolchain: ${missing[*]}) — not a green verdict. See serve/deploy/denyprobe/README.md."
  echo "wrote ${OUT}"
  exit 3
fi

# ---- build + run (validated recipe, 2026-08-30) -----------------------------------------------------
# jco>=1.32/componentize-js>=0.22 require --bundle (older jco auto-bundled). The transpiled output goes
# UNDER wasm/endojs so its component.js resolves ../node_modules (@bytecodealliance/preview2-shim) and
# ../probe-host-shims (the --map import stubs — never called by the probe; they only satisfy the
# component's WIT imports so step() can run). Provision installs preview2-shim (see provision-and-run.sh).
echo "== toolchain present (jco='${JCO}', node) — building + running the in-wasm deny-probe =="
ARTDIR="${REPO}/wasm/wasm-artifacts"
ENDOJS="${REPO}/wasm/endojs"
mkdir -p "${ARTDIR}"
COMPONENT="${ARTDIR}/endojs-probe.component.wasm"
TRANSPILED_DIR="${ENDOJS}/probe-transpiled"

# jco 1.36.1 rewrites --wit (@security 2026-10-26): build from a scratch copy; fail closed if wit/ changed.
# shellcheck source=../../../wasm/scripts/wit-guard.sh
source "${REPO}/wasm/scripts/wit-guard.sh"
wit_guard_begin "${REPO}/wit"
WIT_ABM="$(wit_scratch_copy "${REPO}/wit/baseagent-abm.wit")"
# shellcheck disable=SC2086  -- JCO may be "npx --prefix ... jco" (intended word-splitting)
${JCO} componentize "${ENDOJS}/probe-entry.mjs" \
    --wit "${WIT_ABM}" --world-name augmented-agent --bundle \
    --out "${COMPONENT}"
wit_intact_or_die "${REPO}/wit" "${WIT_GUARD_BEFORE}"

if [[ -n "${WASMTOOLS}" ]]; then
  "${WASMTOOLS}" validate "${COMPONENT}" && echo "  wasm-tools validate: ok"
else
  echo "  (wasm-tools not found — skipping the optional validate pass; jco validated the world binding)"
fi

rm -rf "${TRANSPILED_DIR}"
# shellcheck disable=SC2086
${JCO} transpile "${COMPONENT}" -o "${TRANSPILED_DIR}" \
    --map "baseagent:abm/locale@0.1.0=../probe-host-shims/locale.mjs" \
    --map "baseagent:abm/rng@0.1.0=../probe-host-shims/rng.mjs" \
    --map "baseagent:abm/market@0.1.0=../probe-host-shims/market.mjs" \
    --map "baseagent:abm/model-access@0.1.0=../probe-host-shims/model-access.mjs"

# deny_probe.mjs OWNS the verdict derivation; we only invoke it and pass through its result.
"${NODE}" "${HERE}/deny_probe.mjs" \
    --component "${TRANSPILED_DIR}/endojs-probe.component.js" \
    --out "${OUT}"
echo "wrote ${OUT} — record it in Projects/CapabilityArchitecture/development/G-validation-evidence.md (see README)."
