#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

cmd="${1:-help}"

print_help() {
  cat <<'EOF'
Claude ResearchTeam Bridge

Usage:
  bash scripts/claude_researchteam_bridge.sh <command>

Commands:
  help          Show this help message
  status        Show git status and current branch
  validate      Run repository validator (if available)
  open-reader   Print path to main Zelda research guide
  open-summary  Print path to Zelda summary document
  open-claude-dir Print path to Claude support folder
  plan-path     Print current ISO-week plan directory path
  methodology-check [project]
                Run the interpretation-advisor methodology-coverage detector
                (advisory: surfaces projects missing an interpretive map / guide).
                No arg scans all research projects; a name checks one.
  citation-audit [project]
                Run the 2-fold citation & claim integrity detector: bibliography /
                URL structural integrity + an in-text citation-backing signal.
                DEFECT (duplicate key / missing title|author) blocks; NEEDS-REVIEW is
                advisory. No arg scans all research projects; a name checks one.
                This is the mechanical layer; the full doubled semantic audit is in
                docs/citation-claim-audit-protocol.md.
  library-build <project>
                (Re)build the project's vectorized literature library (stdlib TF-IDF over the
                agents' relevance summaries). Records ship UNVERIFIED; navigation not evidence.
  library-query <project> "<terms>"
                Lexical-similarity candidates from the library (NAVIGATION only, NOT evidence).
  library-check <project>
                Fail-closed integrity gate for the library.
                See docs/literature-library-protocol.md for the full protocol + honest ceiling.
  corpus-build <project> [--ocr auto|off|force] [--workers N] [--limit N]
                Retrieval surface #5 (source corpus) — extract + QA-assess + chunk & embed a
                project's sources/ tree into a dense, page-anchored index (real LOCAL offline
                embedder; the first run pulls the model once, then runs offline). Runs
                build_source_corpus.py -> assess_extraction_quality.py -> embed_source_corpus.py.
                Ships UNVERIFIED; navigation not evidence; extraction != verification (FLAG, never
                rewrite). Build flags pass through to the extraction phase.
                Env: CORPUS_PYTHON overrides the interpreter (default python3) when the on-PATH
                python3 lacks fastembed/pymupdf (e.g. an anaconda-first shell).
                Env: FASTEMBED_CACHE_PATH pins the embedder model cache (default
                $HOME/.cache/fastembed) so the one-time ~130 MB pull persists across sessions
                instead of re-downloading into an ephemeral $TMPDIR/fastembed_cache.
  corpus-query <project> "<query>" [-k N] [--hybrid] [--min-quality Q] [--json]
                Dense (page-anchored) semantic candidates from the source corpus (NAVIGATION only,
                NOT evidence, never a citation anchor). --hybrid fuses a stdlib TF-IDF lexical pass.
  corpus-check <project>
                Fail-closed integrity gate for the source corpus (stale chunks vs manifest, orphan
                bibkeys, misaligned vector index, missing ceiling banner). Green = STRUCTURE, not
                truth. See docs/source-corpus-protocol.md for the full protocol + honest ceiling.
  code-query "<terms>" [--code-kind local|api|doc|all] [--code-query-k N]
                Retrieval surface #2 (agentteams code & API index) — ranked candidates for
                "where is this function / which API does this script call". NAVIGATION ONLY, not
                evidence. Needs the optional `agentteams` extra. See docs/retrieval-surfaces.md.
EOF
}

command_status() {
  if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "[git] branch: $(git rev-parse --abbrev-ref HEAD)"
    echo "[git] head:   $(git rev-parse --short HEAD)"
    echo "[git] status:"
    git status --short
  else
    echo "Not inside a git worktree."
  fi
}

command_validate() {
  if [[ -x "scripts/validate_agentteams_update.sh" ]]; then
    echo "Running scripts/validate_agentteams_update.sh ..."
    bash scripts/validate_agentteams_update.sh
    echo "Validation completed."
  else
    echo "Validator not found at scripts/validate_agentteams_update.sh"
    exit 1
  fi
}

command_open_reader() {
  echo "$ROOT_DIR/Projects/ZeldaTimeline/ZeldaTimelineReader.html"
}

command_open_summary() {
  echo "$ROOT_DIR/Projects/ZeldaTimeline/ZeldaTimelineSummary.html"
}

command_open_claude_dir() {
  echo "$ROOT_DIR/.claude"
}

command_plan_path() {
  week="$(date +%G-W%V)"
  echo "$ROOT_DIR/tmp/by-week/$week"
}

command_methodology_check() {
  # -f (not -x): the script is invoked via `bash`, which does not require the executable
  # bit — and `researchteam update` may sync it without one on some platforms.
  if [[ -f "scripts/check_methodology_coverage.sh" ]]; then
    bash scripts/check_methodology_coverage.sh "$@"
  else
    echo "Methodology-coverage detector not found at scripts/check_methodology_coverage.sh" >&2
    exit 1
  fi
}

command_citation_audit() {
  if [[ -f "scripts/check_citation_integrity.sh" ]]; then
    bash scripts/check_citation_integrity.sh "$@"
  else
    echo "Citation-integrity detector not found at scripts/check_citation_integrity.sh" >&2
    exit 1
  fi
}

command_library_build() {
  if [[ -f "scripts/build_literature_library.py" ]]; then
    python3 scripts/build_literature_library.py "$@"
  else
    echo "Literature-library builder not found at scripts/build_literature_library.py" >&2
    exit 1
  fi
}

command_library_query() {
  if [[ -f "scripts/query_literature_library.py" ]]; then
    python3 scripts/query_literature_library.py "$@"
  else
    echo "Literature-library query not found at scripts/query_literature_library.py" >&2
    exit 1
  fi
}

command_library_check() {
  if [[ -f "scripts/check_literature_library_integrity.sh" ]]; then
    bash scripts/check_literature_library_integrity.sh "$@"
  else
    echo "Literature-library gate not found at scripts/check_literature_library_integrity.sh" >&2
    exit 1
  fi
}

command_corpus_build() {
  # Surface #5 (source corpus) — the "make it queryable" one-shot, mirroring library-build:
  # extract (Phase 1) -> QA Tier 1 assess -> chunk & embed (Phase 3). Build flags pass through to
  # the extraction phase; assess/embed run per-project with defaults. FLAG, never rewrite; the
  # embedder is a REAL local offline model (vectors are never model-authored). NAVIGATION, not
  # evidence — a green build certifies STRUCTURE, not truth.
  if [[ $# -lt 1 ]]; then
    echo 'usage: corpus-build <project> [--ocr auto|off|force] [--workers N] [--limit N]' >&2
    exit 2
  fi
  local project="$1"
  if [[ ! -f "scripts/build_source_corpus.py" ]]; then
    echo "Source-corpus builder not found at scripts/build_source_corpus.py" >&2
    exit 1
  fi
  # The embed step needs the LOCAL offline embedder (fastembed). Default to `python3` (mirrors the
  # library-* commands); set CORPUS_PYTHON to a specific interpreter when the on-PATH `python3` does
  # not have fastembed (e.g. an anaconda-first shell — the extractor/embedder deps live in a venv).
  local pybin="${CORPUS_PYTHON:-python3}"
  # Pin fastembed's model cache to a STABLE location. Unset, fastembed defaults to
  # $TMPDIR/fastembed_cache, which is ephemeral (wiped between sessions) — so the ~130 MB
  # BAAI/bge-small-en-v1.5 (served as qdrant/bge-small-en-v1.5-onnx-q) model is re-pulled every
  # session, and a network-blocked/interrupted pull leaves a *.incomplete blob that then fails
  # offline. A stable dir means the one-time operator pull persists. Operator override respected.
  export FASTEMBED_CACHE_PATH="${FASTEMBED_CACHE_PATH:-$HOME/.cache/fastembed}"
  "$pybin" scripts/build_source_corpus.py "$@"
  "$pybin" scripts/assess_extraction_quality.py "$project"
  "$pybin" scripts/embed_source_corpus.py "$project"
}

command_corpus_query() {
  # See corpus-build re: CORPUS_PYTHON / FASTEMBED_CACHE_PATH — the dense query also loads fastembed.
  local pybin="${CORPUS_PYTHON:-python3}"
  export FASTEMBED_CACHE_PATH="${FASTEMBED_CACHE_PATH:-$HOME/.cache/fastembed}"
  if [[ -f "scripts/query_source_corpus.py" ]]; then
    "$pybin" scripts/query_source_corpus.py "$@"
  else
    echo "Source-corpus query not found at scripts/query_source_corpus.py" >&2
    exit 1
  fi
}

command_corpus_check() {
  if [[ -f "scripts/check_source_corpus_integrity.sh" ]]; then
    bash scripts/check_source_corpus_integrity.sh "$@"
  else
    echo "Source-corpus gate not found at scripts/check_source_corpus_integrity.sh" >&2
    exit 1
  fi
}

command_code_query() {
  # Surface #2 (code index) — thin convenience over `agentteams --query-code`. NAVIGATION ONLY:
  # a hit is a candidate to open, never evidence and never a claim/link anchor. See
  # docs/retrieval-surfaces.md. Unlike the library-* commands (which guard a LOCAL script), this
  # shells to the external `agentteams` console script — the optional `update` extra that may be
  # absent or stale in a derived repo — so guard on the BINARY, message modeled on
  # researchteam/_update_cmd.py::_preflight_agentteams.
  if ! command -v agentteams >/dev/null 2>&1; then
    echo "[code-query] needs 'agentteams' (the optional 'update' extra), which is not on PATH." >&2
    echo "  Install from the canonical checkout, into an env on your PATH:" >&2
    echo "    pip install -e /path/to/agentteams --no-build-isolation" >&2
    echo "  (do NOT 'pip install -e' from a temporary git worktree). Then: researchteam doctor" >&2
    exit 1
  fi
  if [[ $# -lt 1 ]]; then
    echo 'usage: code-query "<query text>" [--code-kind local|api|doc|all] [--code-query-k N]' >&2
    exit 2
  fi
  local query="$1"; shift
  # Explicit --description + --output so the descriptor and the cache location
  # (.github/agents/references/code-index) always resolve — do NOT rely on the framework-default
  # --output. The query auto-refreshes a stale/absent partition first (query-time staleness).
  agentteams --query-code "$query" --description brief.json --output .github/agents "$@"
}

case "$cmd" in
  help)
    print_help
    ;;
  status)
    command_status
    ;;
  validate)
    command_validate
    ;;
  open-reader)
    command_open_reader
    ;;
  open-summary)
    command_open_summary
    ;;
  open-claude-dir)
    command_open_claude_dir
    ;;
  plan-path)
    command_plan_path
    ;;
  methodology-check)
    shift
    command_methodology_check "$@"
    ;;
  citation-audit)
    shift
    command_citation_audit "$@"
    ;;
  library-build)
    shift
    command_library_build "$@"
    ;;
  library-query)
    shift
    command_library_query "$@"
    ;;
  library-check)
    shift
    command_library_check "$@"
    ;;
  corpus-build)
    shift
    command_corpus_build "$@"
    ;;
  corpus-query)
    shift
    command_corpus_query "$@"
    ;;
  corpus-check)
    shift
    command_corpus_check "$@"
    ;;
  code-query)
    shift
    command_code_query "$@"
    ;;
  *)
    echo "Unknown command: $cmd"
    echo
    print_help
    exit 2
    ;;
esac
