#!/bin/bash
# Jim's T51 turn-paths package, run for the five models: the checks for all five first, then the five files.
# Kevin runs this himself in the Mac's Terminal app (Jim's script refuses to run inside a Claude session):
#     caffeinate -i /bin/bash ~/exp1-turn-paths-package/run_all_five.sh
# Paths found by Kevin's Claude on 3 Dec 2026 from results/t51/README.md ("The analyses"); no journal was opened.
set -euo pipefail
PKG="$HOME/exp1-turn-paths-package/kevin-t51-turn-paths"
T="~/Desktop/TSE_Sim"
R="Projects/AgenticCapital/experiment1/results/t51"
# model | run checkout | CONFIG | venv | worktree holding the model's run folder
MODELS=(
  "gpt-4o-mini|exp1_t51_kevin|experiment1_v16.json|.venv-exp1|exp1_t51_kevin"
  "jev-1.13|exp1_t51_kevin|experiment1_v16.json|.venv-exp1|exp1_t51_kevin"
  "gemma-4-31b-it-deepinfra|exp1_t51_kevin-v19|experiment1_v19.json|.venv-exp1-v19|exp1_t51_kevin-v19"
  "gemini-3.1-flash-lite|exp1_t51_kevin-v20|experiment1_v20.json|.venv-exp1-v20|exp1_t51_kevin-v18"
  "gpt-6-luna|exp1_t51_kevin-v22|experiment1_v22.json|.venv-exp1-v22|exp1_t51_kevin-v21"
)
run() {
  local check="$1" m co cfg venv dir
  IFS='|' read -r m co cfg venv dir <<<"$2"
  CHECKOUT="$T/$co" MODEL_DIR="$T/$dir/$R/$m" CONFIG="$cfg" PY="$T/$co/$venv/bin/python" CHECK_ONLY="$check" \
    /bin/bash -p "$PKG/run-t51-turn-paths.sh"
}
echo "Step 1 of 2: checks only, all five models"
for x in "${MODELS[@]}"; do echo "--- ${x%%|*}"; run 1 "$x"; done
echo
echo "Step 2 of 2: writing the five files (this reads the run journals and may take a while)"
for x in "${MODELS[@]}"; do echo "--- ${x%%|*}"; run "" "$x"; done
echo
echo "Done. Text these five lines to Jim, and paste them to Claude:"
cd "$HOME/exp1-turn-paths/t51"
for x in "${MODELS[@]}"; do shasum -a 256 "${x%%|*}.turn_paths.json"; done
