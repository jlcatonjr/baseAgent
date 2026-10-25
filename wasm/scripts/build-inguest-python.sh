#!/usr/bin/env bash
# build-inguest-python.sh — the Python in-guest model component for python-schelling, python-sugarscape and
# python-zi (world model-guest, wit-model/baseagent-model.wit; plan tmp/by-week/2026-W40/wasm-inguest-python.plan.md,
# pairs csv rows python-*).
#
# ONE component serves all three seams (the seam is a run() arg, exactly as for models/ask_entry.py natively):
# componentize-py embeds CPython + the SAME model sources python-askline runs (models/ask_entry.py, the seam
# models, augment/, baseagent/) + wasm/inguest/python/guest_model.py, which installs the decide transport through
# augment/ask_line.py's transport hook. The sources are STAGED (copied) into <out>/src and embedded at build time;
# nothing is preopened at run time (a preopened source tree would be a filesystem grant; plan B6).
#
# Output: wasm/wasm-artifacts/inguest/python/{model.component.wasm, IMPORTS.model.wit, transpiled/model/, src/,
#         SHA256SUMS, BUILD-INFO.json}
#
# Import surface (B6, W5): componentize-py links the FULL WASI 0.2 set (sockets and filesystem included). The
# script records it from the binary (wasm-tools component wit) and checks it with inguest-common.sh
# inguest_import_policy against the pinned python set in wasm/allowlists/component-model-guest.json (decide required,
# no baseagent:abm, nothing outside the pinned set; a violation fails the build). The Layer-1 structural claim is
# therefore FALSE for Python: socket and filesystem denial is the host's WASI shim (Layer 5 over the V8 engine,
# Layer 3), not the import surface.
#
# Toolchain: componentize-py 0.25.1 (pinned in lib.sh componentize_py_resolve; embedded CPython 3.14.0 — read from inside the component with
# run(["--sys-version"])), wasm-tools, jco. Local tools only; no network; no installs.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
source "$(dirname "${BASH_SOURCE[0]}")/inguest-common.sh"
need wasm-tools; need jco; need node

componentize_py_resolve                         # lib.sh: exact pin 0.25.1 (shared with build-python.sh)

OUT="$ART/inguest/python"
SRC="$OUT/src"
rm -rf "$SRC"; mkdir -p "$SRC/baseagent/markets" "$SRC/augment/backends" "$SRC/models"

# Stage exactly the module closure python-askline needs (no tests, no checks/, no data, no __pycache__; from
# baseagent/markets only zi_traders, which models/zi_traders.py aliases since T2-8 -- cda is not in the closure).
MODELS="ask_entry schelling sugarscape sugarscape_agents sugarscape_genetics sugarscape_control zi_traders"
cp "$REPO_ROOT"/baseagent/*.py "$SRC/baseagent/"
cp "$REPO_ROOT"/baseagent/markets/__init__.py "$REPO_ROOT"/baseagent/markets/zi_traders.py "$SRC/baseagent/markets/"
cp "$REPO_ROOT"/augment/*.py "$SRC/augment/"
cp "$REPO_ROOT"/augment/backends/*.py "$SRC/augment/backends/"
for m in $MODELS; do cp "$REPO_ROOT/models/$m.py" "$SRC/models/"; done
cp "$WASM_DIR/inguest/python/guest_model.py" "$SRC/"
ok "staged $(find "$SRC" -name '*.py' | wc -l | tr -d ' ') .py files into $SRC"

# The staged closure must import and run with ONLY $SRC on the path (catches a missing module before componentize).
# Host python3 is the python-askline baseline interpreter; -I -S: isolated, no site-packages; -B: write no .pyc into
# the staged tree (a host .pyc carries the ABSOLUTE staged path as co_filename, and the guest CPython 3.14 would load
# it as-is -- the checkout path then ends up in the component; plan wasm-path-hygiene).
python3 -B -I -S -c "
import sys; sys.path.insert(0, '$SRC')
import models.ask_entry as E
from augment.ask_line import AskLine
for seam in ('schelling', 'sugarscape', 'zi'):
    a, s, st, kw = E.parse_entry_args(['--seam', seam, '--steps', '2', '--seed', '1'])
    E.run(s, 1, st, kw, mode='askline', ask=AskLine(True, transport=lambda l, g: -1))
bad = [m for m in ('sklearn', 'numpy') if m in sys.modules]
assert not bad, bad
" || die "staged source closure does not run in isolation"
ok "staged closure runs in isolation (no sklearn/numpy imported)"

# componentize-py appends a site-packages dir from VIRTUAL_ENV (or pipenv / site) to the python path; unset it so
# only the staged tree is bundled from the repo side.
COMP="$OUT/model.component.wasm"
log "componentize guest_model (world model-guest) -> $COMP"
# Path hygiene (lib.sh, plan wasm-path-hygiene): componentize from the staged dir with a RELATIVE python path
# (`-p .`), so componentize-py mounts it at a guest path (/0/...) instead of the absolute host path, and start from a
# tree with no __pycache__ (the guest writes its own .pyc back into the mount: cleared again afterwards, so src/ stays
# source-only).
find "$SRC" -name __pycache__ -type d -prune -exec rm -rf {} +
( cd "$SRC" && env -u VIRTUAL_ENV PYTHONDONTWRITEBYTECODE=1 \
    "$CPY" -d "$REPO_ROOT/wit-model" -w model-guest componentize guest_model -p . -o "$COMP" )
find "$SRC" -name __pycache__ -type d -prune -exec rm -rf {} +
ok "component: $(wc -c < "$COMP" | tr -d ' ') bytes"

wasm-tools validate --features component-model "$COMP" || die "component does not validate"
ok "component validates (world-binding, wasm-tools)"
wasm-tools component wit "$COMP" > "$OUT/IMPORTS.model.wit"
sed -n '/^world root {/,/^}/p' "$OUT/IMPORTS.model.wit" | grep -E '^[[:space:]]*import ' || true
inguest_import_policy "$OUT/IMPORTS.model.wit" model python

rm -rf "$OUT/transpiled/model"
jco transpile "$COMP" --instantiation async -o "$OUT/transpiled/model" >/dev/null && ok "$OUT/transpiled/model"

BI_TOOLCHAIN="componentize-py $CPY_VER (embedded CPython 3.14.0); $(wasm-tools --version); jco $(jco --version); host $(python3 --version)" \
BI_WASM_CMD="componentize-py -d wit-model -w model-guest componentize guest_model -p . from cwd <out>/src (no __pycache__; VIRTUAL_ENV unset); jco transpile --instantiation async" \
BI_SOURCES="models augment baseagent wasm/inguest/python wit-model/baseagent-model.wit wasm/scripts/build-inguest-python.sh wasm/scripts/inguest-common.sh wasm/scripts/lib.sh wasm/allowlists/component-model-guest.json experiments/battery/compare_common.mjs" \
  write_build_info python-inguest "$OUT"
