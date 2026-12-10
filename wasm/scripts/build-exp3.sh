#!/usr/bin/env bash
# wasm/scripts/build-exp3.sh — build Experiment 3's guest components and transpile them for the Node development host.
#
#   bash wasm/scripts/build-exp3.sh            # all guests
#
# Outputs (gitignored) in wasm/exp3/artifacts/:
#   python-trader-{plain,admin}.component.wasm   CPython guest (componentize-py, from .venv)
#   js-trader-{plain,admin}.component.wasm       plain JavaScript guest (jco componentize --bundle, -d all)
#   js-ses-trader-{plain,admin}.component.wasm   SES guest (lockdown + Compartment per program)
#   <name>-js/                                    jco transpile --instantiation async
#   BUILD-INFO.json                               tool versions and sha256 of every component
# Every component is validated with wasm-tools and its imports are printed, so its surface is on the record.
# Worktree note: componentize-py and ses are read from the MAIN checkout (.venv, wasm/endojs/node_modules), found through
# git-common-dir, so a worktree build depends on the main checkout's tool state. No network: componentize-py comes from .venv, jco and ses are already installed (wasm/endojs/node_modules, locked).
# jco componentize never gets --aot (@security C2). The WIT is copied to a scratch directory first, because jco
# rewrites --wit (@security 2026-10-26), and the copy is compared with the source afterwards.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
MAIN="$(dirname "$(git -C "$ROOT" rev-parse --path-format=absolute --git-common-dir)")"   # the main checkout
EXP="$ROOT/wasm/exp3"
ART="$EXP/artifacts"; mkdir -p "$ART"
CPY="${CPY:-$MAIN/.venv/bin/componentize-py}"
SES_NM="${SES_NM:-$MAIN/wasm/endojs/node_modules}"
[ -x "$CPY" ] || { echo "componentize-py not found at $CPY" >&2; exit 1; }
[ -d "$SES_NM/ses" ] || { echo "ses not installed at $SES_NM (run npm ci --ignore-scripts in wasm/endojs)" >&2; exit 1; }
WIT_SRC="$ROOT/wit/exp3/exp3.wit"
INFO_OUT="$ART/BUILD-INFO.json"
SCRATCH="$(mktemp -d)"; trap 'rm -rf "$SCRATCH"' EXIT
mkdir -p "$SCRATCH/wit"; cp "$WIT_SRC" "$SCRATCH/wit/"

echo "== CPython guests"
( cd "$EXP/python" && for w in trader-plain trader-admin; do
    "$CPY" -d "$SCRATCH/wit" -w "$w" componentize guest_app -p . -o "$ART/python-$w.component.wasm"; done )

echo "== JavaScript guests"
ln -sfn "$SES_NM" "$EXP/js/node_modules"
( cd "$EXP/js" && for v in plain admin ses-plain ses-admin; do
    w="trader-${v#ses-}"; p=$([ "${v#ses-}" != "$v" ] && echo js-ses || echo js)
    TMPDIR="$(mktemp -d)" jco componentize "$v-entry.mjs" --wit "$SCRATCH/wit" --world-name "$w" -d all --bundle \
      -o "$ART/$p-$w.component.wasm"; done )
cmp -s "$SCRATCH/wit/exp3.wit" "$WIT_SRC" || { echo "jco changed the scratch WIT; refusing" >&2; exit 1; }

echo "== validate, list imports, transpile"
NAMES="python-trader-plain python-trader-admin js-trader-plain js-trader-admin js-ses-trader-plain js-ses-trader-admin"
for f in $NAMES; do
  wasm-tools validate --features component-model "$ART/$f.component.wasm"
  echo "-- $f imports:" >&2; wasm-tools component wit "$ART/$f.component.wasm" | grep -E '^\s*import' >&2
  rm -rf "$ART/$f-js"; jco transpile "$ART/$f.component.wasm" --instantiation async -o "$ART/$f-js" >/dev/null
done
# The build record: tool versions, the sha256 of every component, and the source manifest the runner checks
# (experiments/exp3/wasm_runner.py source_manifest: guest sources, host.mjs, the WIT, this script).
SES_VER="$(node -p 'require(process.argv[1]).version' "$SES_NM/ses/package.json")"
( cd "$ROOT" && CPY_VER="$("$CPY" --version 2>/dev/null)" JCO_VER="$(jco --version)" WT_VER="$(wasm-tools --version)" \
  SES_VER="$SES_VER" COMMIT="$(git rev-parse HEAD)" NAMES="$NAMES" python3 - "$INFO_OUT" <<'PY'
import hashlib, json, os, pathlib, sys
sys.path.insert(0, ".")
from experiments.exp3.wasm_runner import ART, source_manifest
info = {"componentize_py": os.environ["CPY_VER"], "jco": os.environ["JCO_VER"], "wasm_tools": os.environ["WT_VER"],
        "ses": os.environ["SES_VER"], "commit": os.environ["COMMIT"],
        "note": "commit is the HEAD the build ran on; uncommitted sources are pinned by 'sources', not by it",
        "components": {n: hashlib.sha256((ART / f"{n}.component.wasm").read_bytes()).hexdigest()
                       for n in os.environ["NAMES"].split()},
        "sources": source_manifest()}
pathlib.Path(sys.argv[1]).write_text(json.dumps(info, indent=2) + "\n")
PY
)
echo "built: $INFO_OUT"
