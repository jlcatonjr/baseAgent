#!/usr/bin/env bash
# run_battery.sh — run the LLM-workflow-reliability battery with a SELECTABLE OpenRouter API key that
# never displaces the system-registered key.
#
# The selected key is injected into the CHILD process environment ONLY (a `VAR=val cmd` prefix), so it
# touches nothing else: not your shell's exported OPENROUTER_API_KEY, not the goose .env, not
# ~/.config/goose/config.yaml. When no key is selected, the registered OPENROUTER_API_KEY is used exactly
# as before.
#
# Resolution precedence (first hit wins):
#   1. an explicit per-run flag — exactly ONE of:  --key-file PATH | --key-name NAME | --key-env VARNAME
#   2. a saved default model-execution key, from the chosen store (--key-store)
#   3. the registered OPENROUTER_API_KEY environment variable (unchanged fallback)
#
# Key stores (--key-store auto|keychain|file|env ; default: auto = keychain on macOS, else file):
#   keychain : macOS Keychain, service "researchteam-openrouter", account = key NAME (default "default")
#   file     : a chmod-600 store. Single-key file at $RESEARCHTEAM_KEY_FILE (default
#              ~/.config/researchteam/openrouter-run-key), or `NAME=key` lines for named lookups.
#   env      : read from the env var named by --key-env
#
# Subcommands:
#   run (default)     run the battery. Unknown flags pass through to the Python runner.
#   set-default-key   save a default/named key to the store. The SECRET IS READ FROM STDIN, never argv.
#   show-key-source   print WHICH source would be used (never the secret) — for debugging.
#
# SECURITY: the key is never echoed, logged, written to argv, or persisted except by set-default-key into
# the chosen store. A file store that is group/other-readable is refused (fail-closed).

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
KC_SERVICE="researchteam-openrouter"
DEFAULT_FILE="${RESEARCHTEAM_KEY_FILE:-$HOME/.config/researchteam/openrouter-run-key}"

die() { echo "ABORT: $*" >&2; exit 2; }

_default_store() { [ "$(uname -s)" = "Darwin" ] && echo keychain || echo file; }

# --- store readers (emit key on stdout; NEVER log the value) ------------------------------------------
read_key_file() {  # $1 = path ; enforces 0600-ish perms
  local f="$1"
  [ -f "$f" ] || die "key file not found: $f"
  # refuse group/other access (portable perm check: octal mode, last two digits must be 00)
  local mode
  mode="$(stat -f '%Lp' "$f" 2>/dev/null || stat -c '%a' "$f" 2>/dev/null || echo 077)"
  # owner-only perms end in "00" (600/700/400/…); anything else means group/other access → refuse.
  case "$mode" in *00) : ;; *) die "key file $f is group/other-accessible (mode $mode); chmod 600 it";; esac
  tr -d '\r\n' < "$f"
}

read_dotenv_key() {  # $1 = path to a KEY=VALUE .env ; emits the OPENROUTER_API_KEY value (case-insensitive)
  local f="$1"
  [ -f "$f" ] || die ".env not found: $f"
  local mode
  mode="$(stat -f '%Lp' "$f" 2>/dev/null || stat -c '%a' "$f" 2>/dev/null || echo 077)"
  case "$mode" in *00) : ;; *) die ".env $f is group/other-accessible (mode $mode); chmod 600 it";; esac
  # match `[export ]OPENROUTER_API_KEY=...` case-insensitively (the file may name it openrouter_API_KEY),
  # strip an optional `export `, surrounding quotes and CR/LF. Value never touches argv.
  local v
  v="$(grep -m1 -iE '^[[:space:]]*(export[[:space:]]+)?OPENROUTER_API_KEY=' "$f" \
        | sed -E 's/^[[:space:]]*(export[[:space:]]+)?[A-Za-z_]*=//; s/^"//; s/"$//; s/^'\''//; s/'\''$//' \
        | tr -d '\r\n')"
  [ -n "$v" ] || die "no OPENROUTER_API_KEY line found in $f"
  printf '%s' "$v"
}

store_get() {  # $1 = name ; $2 = store ; emits key or nothing
  local name="$1" store="$2"
  case "$store" in
    keychain) security find-generic-password -s "$KC_SERVICE" -a "$name" -w 2>/dev/null || true ;;
    file)
      if [ "$name" = "default" ] && [ -f "$DEFAULT_FILE" ] && ! grep -q '=' "$DEFAULT_FILE" 2>/dev/null; then
        read_key_file "$DEFAULT_FILE"
      elif [ -f "$DEFAULT_FILE" ]; then
        # named lookup in a `name=key` file
        local line; line="$(grep -m1 -E "^[[:space:]]*${name}[[:space:]]*=" "$DEFAULT_FILE" 2>/dev/null || true)"
        [ -n "$line" ] && printf '%s' "${line#*=}" | tr -d '\r\n'
      fi ;;
    env) : ;;  # env store is only meaningful via --key-env at resolve time
    *) die "unknown key store: $store" ;;
  esac
}

store_put() {  # $1 = name ; $2 = store
  local name="$1" store="$2"
  case "$store" in
    keychain)
      # `security add-generic-password` has NO working stdin-password mode (piped -w/-i both fail), and
      # a password on argv would leak via `ps`. So we use the INTERACTIVE `-w` prompt, which reads the
      # secret from the controlling terminal (/dev/tty) — off-argv and hidden. Refuse if stdin is piped.
      [ -t 0 ] || die "keychain save reads the key from the terminal (off-argv): run it interactively (no pipe), or use --key-store file"
      security add-generic-password -U -s "$KC_SERVICE" -a "$name" -w \
        && echo "saved key '$name' to macOS Keychain (service $KC_SERVICE)" >&2 \
        || die "keychain write failed"
      ;;
    file)
      local secret; secret="$(cat)"; [ -n "$secret" ] || die "no secret on stdin"
      local dir; dir="$(dirname "$DEFAULT_FILE")"; mkdir -p "$dir"; chmod 700 "$dir" 2>/dev/null || true
      if [ "$name" = "default" ]; then
        ( umask 177; printf '%s\n' "$secret" > "$DEFAULT_FILE" ); chmod 600 "$DEFAULT_FILE"
      else
        # append/replace a `name=key` line via a temp file IN THE SAME (0700) DIR (no $TMPDIR leak,
        # atomic same-fs rename), with a trap so an interrupt cannot leave the secret behind.
        touch "$DEFAULT_FILE"; chmod 600 "$DEFAULT_FILE"
        local tmp; tmp="$(mktemp "$dir/.rk.XXXXXX")"; chmod 600 "$tmp"
        trap 'rm -f "$tmp"' RETURN
        grep -v -E "^[[:space:]]*${name}[[:space:]]*=" "$DEFAULT_FILE" > "$tmp" 2>/dev/null || true
        printf '%s=%s\n' "$name" "$secret" >> "$tmp"
        mv "$tmp" "$DEFAULT_FILE"; chmod 600 "$DEFAULT_FILE"
      fi
      unset secret
      echo "saved key '$name' to $DEFAULT_FILE (chmod 600)" >&2 ;;
    *) die "cannot save to store: $store" ;;
  esac
}

# --- arg parsing --------------------------------------------------------------------------------------
SUBCMD="run"; case "${1:-}" in run|set-default-key|show-key-source) SUBCMD="$1"; shift;; esac

KEY_FILE=""; KEY_NAME=""; KEY_ENV=""; KEY_DOTENV=""; KEY_STORE="auto"; RUNNER="inloop"; PASSTHRU=()
while [ $# -gt 0 ]; do
  case "$1" in
    --key-file) KEY_FILE="${2:?}"; shift 2;;
    --key-name) KEY_NAME="${2:?}"; shift 2;;
    --key-env)  KEY_ENV="${2:?}"; shift 2;;
    --key-dotenv) KEY_DOTENV="${2:?}"; shift 2;;
    --key-store) KEY_STORE="${2:?}"; shift 2;;
    --runner)   RUNNER="${2:?}"; shift 2;;
    *) PASSTHRU+=("$1"); shift;;
  esac
done
[ "$KEY_STORE" = "auto" ] && KEY_STORE="$(_default_store)"

# mutually-exclusive explicit sources
n=0; for v in "$KEY_FILE" "$KEY_NAME" "$KEY_ENV" "$KEY_DOTENV"; do [ -n "$v" ] && n=$((n+1)); done
[ "$n" -gt 1 ] && die "give at most one of --key-file / --key-name / --key-env / --key-dotenv"

resolve_key() {  # emits the resolved key (or nothing); NEVER logs it
  if [ -n "$KEY_FILE" ]; then read_key_file "$KEY_FILE"; return; fi
  if [ -n "$KEY_DOTENV" ]; then read_dotenv_key "$KEY_DOTENV"; return; fi
  if [ -n "$KEY_NAME" ]; then store_get "$KEY_NAME" "$KEY_STORE"; return; fi
  if [ -n "$KEY_ENV" ]; then printf '%s' "${!KEY_ENV:-}"; return; fi
  local d; d="$(store_get default "$KEY_STORE" || true)"
  if [ -n "$d" ]; then printf '%s' "$d"; return; fi
  printf '%s' "${OPENROUTER_API_KEY:-}"
}

key_source_label() {
  if [ -n "$KEY_FILE" ]; then echo "explicit --key-file: $KEY_FILE"
  elif [ -n "$KEY_DOTENV" ]; then echo "explicit --key-dotenv: $KEY_DOTENV (OPENROUTER_API_KEY line)"
  elif [ -n "$KEY_NAME" ]; then echo "explicit --key-name '$KEY_NAME' via store '$KEY_STORE'"
  elif [ -n "$KEY_ENV" ]; then echo "explicit --key-env \$$KEY_ENV"
  elif [ -n "$(store_get default "$KEY_STORE" 2>/dev/null || true)" ]; then echo "saved default via store '$KEY_STORE'"
  elif [ -n "${OPENROUTER_API_KEY:-}" ]; then echo "registered \$OPENROUTER_API_KEY (fallback)"
  else echo "NONE FOUND"; fi
}

case "$SUBCMD" in
  show-key-source) key_source_label; exit 0 ;;
  set-default-key) store_put "${KEY_NAME:-default}" "$KEY_STORE"; exit 0 ;;
  run)
    case "$RUNNER" in
      inloop) SCRIPT="experiments/battery/run_inloop.py" ;;
      shadow) SCRIPT="experiments/battery/run_battery.py" ;;
      *) die "unknown --runner: $RUNNER (inloop|shadow)" ;;
    esac
    KEY="$(resolve_key)"
    # A stub run needs no key; let the runner decide (it aborts if a live run has none).
    echo "run-key source: $(key_source_label)" >&2
    # CHILD-ENV OVERRIDE ONLY, and OFF ARGV: `export` puts the key in THIS wrapper subshell's
    # environment (not the parent shell, which is a separate process), and `exec` replaces the subshell
    # with python, which inherits it. It is NEVER passed as a command argument (an `env VAR=val cmd`
    # prefix would expose it via `ps`/proctable — the same leak we removed from curl).
    export OPENROUTER_API_KEY="$KEY"
    exec python3 "$ROOT/$SCRIPT" "${PASSTHRU[@]}"
    ;;
esac
