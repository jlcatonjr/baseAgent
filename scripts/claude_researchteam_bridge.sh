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
  validate      Run repository validator (if available), then each executable
                in scripts/validate.d/ (repo-owned local checks, in name order),
                then the term-index core check and the term-index check when
                scripts/check_term_index.py is present
  open-claude-dir Print path to Claude support folder
  plan-path     Print current ISO-week plan directory path
  methodology-check [project]
                Run the interpretation-advisor methodology-coverage detector
                (advisory: surfaces projects missing an interpretive map / guide).
                No arg scans all research projects; a name checks one.
  history-check [project]
                Run the historical-context detector: every interpretive map needs a
                "## Historical setting" register whose rows give a date and a basis.
                Structural only (WELL-FORMED, not verified). See
                docs/historical-context-protocol.md.
  citation-audit [project] [--bib PATH]
                Run the 2-fold citation & claim integrity detector: bibliography /
                URL structural integrity + an in-text citation-backing signal.
                DEFECT (dup key / missing title|author / no link / ref w/o URL / no .bib) blocks; NEEDS-REVIEW is
                advisory. No arg scans all research projects; a name checks one.
                This is the mechanical layer; the full doubled semantic audit is in
                docs/citation-claim-audit-protocol.md.
  library-build <project>
                (Re)build the project's vectorized literature library (stdlib TF-IDF over the
                agents' relevance summaries). Records ship UNVERIFIED; navigation not evidence.
  library-query <project> "<terms>"
                Lexical-similarity candidates from the library (NAVIGATION only, NOT evidence).
  library-check <project>
                Integrity gate for the library: a DEFECT exits 1; no library yet (NEEDS-BUILD) exits 0.
                See docs/literature-library-protocol.md for the full protocol + honest ceiling.
  term-init <project>
                Write a starter term register (Projects/<project>/terminology/terms.json).
                Never overwrites one.
  term-build [project]
                (Re)build the term-occurrence index and glossary from the register. No arg
                rebuilds every project that has a register.
  term-check [project]
                Gate for the term register and its index: a DEFECT exits 1. A clean run means
                WELL-FORMED AND CURRENT, not that terms are used in their defined sense. Codes
                and the honest ceiling are in docs/term-index-protocol.md.
  term-query <project> "<label, variant or id>" | --list
                List where a registered term occurs (places a form appears, NOT evidence of sense).
  term-core-check
                Check the pinned agentteams term-index core (scripts/term-index-core/) against its
                manifest, offline. term-build, term-check and term-query run this check themselves.
  survey-validate <project>
                Check a position survey's specification (Projects/<project>/study.json), its
                ledger folder and its gates' manifest files. Writes nothing. See docs/survey-toolkit.md.
  survey-status <project>
                Print each survey gate's manifest hash, state, enforce and mode. Exits 0 whatever
                the states; 1 only when the specification, a manifest or the ledger is malformed.
                A gate reads CLEARED only where agentteams 1.3.0 or later verifies its sign-off;
                without a usable agentteams it reads UNAVAILABLE.
  survey-manifest <project> <gate>
                Write the gate's manifest file into the ledger folder and print what the operator
                signs. Signs nothing and writes no ledger row.
  survey-registry <project> [--candidates]
                Build the identity registry from the study's rows, applying the recorded overrides,
                and write its provenance record; with --candidates, list possible matches for a person
                to review (never applied). Refuses, writing nothing, on any error.
  survey-rows <project> <batch> | --draft-exceptions
                Check a batch of evidence rows (a file inside the study's folder) together with the
                evidence file and append it, renewing the registry's record; refuses, writing nothing,
                unless every row passes and the registry is built and unchanged. --draft-exceptions
                prints a first exceptions file for a legacy study and writes nothing.
  survey-agreement <project>
                Report agreement between coding passes A and B per outcome: raw agreement, Cohen's kappa
                and Gwet's AC1, with the number of units they rest on. Writes nothing; refuses when a row
                or code file has an error.
  survey-finalize <project> --out <path>
                Write the final codes of every coded outcome to <path> (inside the study's folder; not
                a declared file) with a provenance record: agreed passes, else the adjudication; refuses,
                writing nothing, when a unit lacks a pass and an adjudication or has no pass at all.
  survey-rollup <project> <final file> --out <path>
                Roll the final codes of a current survey-finalize output up to the author, by each
                outcome's rule, into <path> with a provenance record.
  survey-frame <project> <final file> --out <frame> --passages <path>
               [--registry <path>] [--change-id <id> --date <date> --reason <text> --results-seen yes|no]
                Write the frame of a passage or work study, its passage list and (with not-on-question)
                its dropped list, from a current survey-finalize output, each with a provenance record;
                refuses in an author study, and unless the frame-change log ends with this frame's entry:
                without the change arguments it prints the entry needed; with them it appends the entry in
                the same write, and replaces its own earlier frame and lists at the same paths.
                --registry (version 2 study only) also writes the passage registry (JSON Lines, contract
                13.6) in the same write; refused in a version 1 study.
  survey-explorer <project> <final file> --rollup <rollup file> --out <dir>
                Project a passage or work study's evidence, registry and current rollup to the
                bibliography explorer's input tables at contract 1.1 (persons.csv, evidence.csv,
                codes.csv in <dir>, each with a provenance record), reading the project's explorer.json
                there; refuses, writing nothing, where the projection would have to guess.
  survey-enumerate <project> <enumeration id> [--date <date> (--candidates <file>
               (--method <text> [--queries <text>] | --closed-list)) [--note <text>]]
                Without --date, report the enumeration's stopping rule from its log; writes nothing.
                With --date, record one round in the log (needs gate S0): the candidates come from
                <file> (one id per line). exhaustive-corpus is met only by a round survey-queryplan
                recorded over the current plan and corpus (checked for consistency, not re-run).
                Refuses, writing nothing, a round with no candidates.
  survey-queryplan <project> <enumeration id> (--date <date> [--note <text>] | --verify [--strict])
               [--time-limit <seconds>]
                Run the enumeration's JSON query plan over the local text store and record the round
                (a run record beside the log, and one log row); needs gate S0 to cover and clear the
                plan in every study version. --verify re-runs the plan and compares it with the
                recorded rounds; writes nothing. --strict (with --verify) also fails when S0 is not
                checked or a round is not re-run, as CI runs it. Refuses, writing nothing, a run with no candidates.
  survey-packets <project> --pass A|B --out <dir>
                Build a blind coding packet for one pass (needs gate S5) into <dir>, an existing folder
                inside the study's folder, as packet-<hash>.jsonl with a provenance record: the units
                that pass has not coded and their evidence, never another pass, note, adjudication,
                rollup or agreement figure, and never a person-level row.
  survey-quotecheck <project>
                Re-find each quotation of the evidence file at its locus in the local text store, or in
                the context of its fetch receipt already in the repository; say per quotation whether
                the match needed the wider fold, and report suspected splices. Fetches nothing: a row
                with no receipt is marked as needing one, and fails the run in a counted tier
                of a draft or active study. Writes nothing; exit 1 when a counted
                quotation is not re-found (reported only in a legacy study).
  survey-fetch <project> [--network] [--limit N]  |  survey-fetch <project> --scan
                Fetch the page of each evidence row that cites a fetch receipt and has none, and write
                its receipt (4.4). Without --network a dry run: prints what it would fetch, writes
                nothing. With --network: https only, hosts from the fetch_hosts allow-list (a version 2
                field), gate S0 CLEARED, robots.txt obeyed, at most N rows (default 50, at most 500).
                Never overwrites a receipt; keeps no page. --scan checks the receipts for secrets,
                machine detail and injected instructions before they are committed (offline).
  briefing-ingest <store> <briefing.json> [--as-of DATE]
                Add one topic's briefing (dated external claims) to a gitignored briefing library;
                replaces that topic's earlier records and prunes expired ones. Refuses a tracked store.
  briefing-check <store> [--as-of DATE]
                Integrity gate for a briefing library: TRACKED/SCHEMA/STALE/CEILING are DEFECTs (exit 1);
                EXPIRED is advisory. See docs/literature-library-protocol.md (Briefing records).
  briefing-query <store> "<terms>" [-k N] [--as-of DATE]
                Lexical candidates among unexpired briefing claims (NAVIGATION only, NOT evidence).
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

# Repo-owned checks: every executable regular file directly in scripts/validate.d/, run from the repo root
# in name order. All of them run; validate fails if any fails. The directory is not managed, so `update`
# never touches it, and the autosync gate calls validate_agentteams_update.sh directly, so these never run
# inside its write-permission job.
run_local_validators() {
  local dir="scripts/validate.d" f failed=()
  [[ -d "$dir" ]] || return 0
  while IFS= read -r f; do
    if [[ ! -x "$f" ]]; then
      echo "Skipping $f (not executable)"
      continue
    fi
    echo "Running $f ..."
    "./$f" || failed+=("$f")
  done < <(find "$dir" -mindepth 1 -maxdepth 1 -type f ! -name '.*' | LC_ALL=C sort)
  if (( ${#failed[@]} )); then
    printf 'Local validator failed: %s\n' "${failed[@]}" >&2
    exit 1
  fi
}

# Term registers and their indexes (docs/term-index-protocol.md). The check script is synced only to
# scholarly-profile repositories, and this bridge goes to every repository, so its absence is a skip.
# Exit 1 (a DEFECT) and exit 2 (a usage or environment error) both fail validate. TERM_INDEX_ADVISORY
# and RT_ROOT are cleared: a caller's advisory switch, or a root pointing elsewhere, must not turn the
# gate off here.
# The pinned agentteams core (scripts/check_term_core.py and scripts/term-index-core/) is checked first: the
# engine loads it, so the four parts are present together or not at all. A repository synced by a researchteam
# older than 1.3.0 has the engine without the core; the message says to upgrade researchteam first.
TERM_INDEX_PARTS=("scripts/check_term_index.py" "scripts/term_index_engine.py" "scripts/check_term_core.py"
                  "scripts/term-index-core/PINNED.json")
run_term_index_check() {
  local part present=0
  for part in "${TERM_INDEX_PARTS[@]}"; do [[ -e "$part" || -L "$part" ]] && present=$((present + 1)); done
  (( present )) || return 0
  if (( present != ${#TERM_INDEX_PARTS[@]} )); then
    echo "Term-index check cannot run: these must all be present: ${TERM_INDEX_PARTS[*]}." >&2
    echo "If researchteam update left the pinned core out, upgrade researchteam first (bash scripts/bootstrap_toolchain.sh," >&2
    echo "or pip install researchteam at the tag toolchain.lock names), then run researchteam update again." >&2
    exit 1
  fi
  echo "Running scripts/check_term_core.py ..."
  if ! python3 -B -I scripts/check_term_core.py; then
    echo "Term-index core check failed: the copied core does not match scripts/term-index-core/PINNED.json." >&2
    exit 1
  fi
  echo "Running scripts/check_term_index.py ..."
  if ! env -u TERM_INDEX_ADVISORY -u RT_ROOT python3 -B scripts/check_term_index.py; then
    echo "Term-index check failed: see docs/term-index-protocol.md" >&2
    exit 1
  fi
}

command_validate() {
  if [[ -x "scripts/validate_agentteams_update.sh" ]]; then
    echo "Running scripts/validate_agentteams_update.sh ..."
    # General edits: skip the update-run scope allowlist (derived repos legitimately change files
    # outside it). After an update run, call scripts/validate_agentteams_update.sh directly.
    VALIDATION_SKIP_SCOPE=1 bash scripts/validate_agentteams_update.sh
    run_local_validators
    run_term_index_check
    echo "Validation completed."
  else
    echo "Validator not found at scripts/validate_agentteams_update.sh"
    exit 1
  fi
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

command_history_check() {
  if [[ -f "scripts/check_historical_context.sh" ]]; then
    bash scripts/check_historical_context.sh "$@"
  else
    echo "Historical-context detector not found at scripts/check_historical_context.sh" >&2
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

command_briefing() {
  if [[ -f "scripts/briefing_library.py" ]]; then
    python3 scripts/briefing_library.py "$@"
  else
    echo "Briefing library not found at scripts/briefing_library.py" >&2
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

# Term register and occurrence index (docs/term-index-protocol.md). $1 is the script; the rest are
# passed to it.
command_term() {
  local script="$1"; shift
  if [[ ! -f "$script" ]]; then
    echo "Term-index script not found at $script" >&2
    exit 1
  fi
  python3 -B "$script" "$@"
}

# Survey toolkit (docs/survey-toolkit.md). The tools are synced only to scholarly-profile repositories, and this
# bridge goes to every repository; a repository synced by an older researchteam has no scripts/survey/. $1 is the
# command's script; the rest are passed to it. -I: the scripts put their own folder on sys.path themselves.
command_survey() {
  local script="scripts/survey/$1"; shift
  if [[ ! -d "scripts/survey" || -L "scripts/survey" || ! -f "$script" ]]; then
    echo "Survey tools not found at $script: this repository has no scripts/survey/ (it was synced by a" >&2
    echo "researchteam without the survey toolkit, or is not a scholarly-profile repository). Upgrade researchteam," >&2
    echo "then run researchteam update." >&2
    exit 1
  fi
  local arg
  for arg in "$@"; do
    if [[ "$arg" == --root* ]]; then
      echo "The survey commands work on this repository only; --root is not accepted here." >&2
      exit 2
    fi
  done
  python3 -B -I "$script" "$@"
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
    echo "  Install the update extra (agentteams pinned to a merged commit) into an env on your PATH:" >&2
    echo "    pip install \"researchteam[update] @ git+https://github.com/jlcatonjr/researchteam.git\"" >&2
    echo "  An editable checkout also works for update/materialize only while it is on origin/main" >&2
    echo "  and clean (do NOT 'pip install -e' from a temporary git worktree). Then: researchteam doctor" >&2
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
  history-check)
    shift
    command_history_check "$@"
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
  term-init)
    shift
    command_term scripts/build_term_index.py init "$@"
    ;;
  term-build)
    shift
    command_term scripts/build_term_index.py build "$@"
    ;;
  term-check)
    shift
    command_term scripts/check_term_index.py "$@"
    ;;
  term-query)
    shift
    command_term scripts/query_term_index.py "$@"
    ;;
  term-core-check)
    shift
    command_term scripts/check_term_core.py "$@"
    ;;
  survey-validate)
    shift
    command_survey survey_validate.py "$@"
    ;;
  survey-status)
    shift
    command_survey survey_status.py "$@"
    ;;
  survey-manifest)
    shift
    command_survey survey_manifest.py "$@"
    ;;
  survey-registry)
    shift
    command_survey survey_registry.py "$@"
    ;;
  survey-rows)
    shift
    command_survey survey_rows.py "$@"
    ;;
  survey-agreement)
    shift
    command_survey survey_agreement.py "$@"
    ;;
  survey-finalize)
    shift
    command_survey survey_finalize.py "$@"
    ;;
  survey-rollup)
    shift
    command_survey survey_rollup.py "$@"
    ;;
  survey-frame)
    shift
    command_survey survey_frame.py "$@"
    ;;
  survey-explorer)
    shift
    command_survey survey_explorer.py "$@"
    ;;
  survey-enumerate)
    shift
    command_survey survey_enumerate.py "$@"
    ;;
  survey-queryplan)
    shift
    command_survey survey_queryplan.py "$@"
    ;;
  survey-packets)
    shift
    command_survey survey_packets.py "$@"
    ;;
  survey-quotecheck)
    shift
    command_survey survey_quotecheck.py "$@"
    ;;
  survey-fetch)
    shift
    command_survey survey_fetch.py "$@"
    ;;
  briefing-ingest)
    shift
    command_briefing ingest "$@"
    ;;
  briefing-check)
    shift
    command_briefing check "$@"
    ;;
  briefing-query)
    shift
    command_briefing query "$@"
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
