#!/usr/bin/env bash
# wasm/scripts/wit-guard.sh — keep `jco componentize` from rewriting a TRACKED WIT. Source, don't execute.
# Sourced by lib.sh (so every wasm/scripts build has it) and directly by scripts that don't source lib.sh
# (serve/deploy/denyprobe/run-denyprobe.sh, Projects/CapabilityArchitecture/prototypes/*/run.sh).
#
# Why: jco 1.36.1 componentize REWRITES the file passed as --wit (without -d it inserted
# `import jco:node/tty@0.1.0;` + a "// Added by Jco" comment into world augmented-agent and created
# wit/deps/jco-node-0.1.0/); committed, that is a silent C-3 world widening (@security 2026-10-26). Belt and braces:
#   (a) jco only ever sees a SCRATCH COPY of the WIT (mktemp dir, removed on exit), and
#   (b) the tracked WIT dir is digested before and checked after; any changed/added/removed entry fails closed.
#
#   wit_guard_begin <tracked-wit-dir>  digest the dir (WIT_GUARD_BEFORE), make $WIT_SCRATCH, arm the EXIT trap
#                                      (removes the scratch dir; re-checks the dir, forcing a non-zero exit if
#                                      it changed — so a failed or aborted build is checked too). Call it ONCE,
#                                      not in a subshell, before any componentize. Refuses an existing EXIT trap.
#   wit_scratch_copy <wit-file|dir>    print a FRESH scratch path with the same layout: a file is copied with its
#                                      whole parent dir (deps/ etc.) and the copied file's path is printed; a dir is
#                                      copied whole. Symlinks are dereferenced (-L), so jco cannot write through one
#                                      into the tracked tree. Use one fresh copy per componentize call.
#   wit_tree_digest <dir>              sha256 over every dir/file/symlink path under <dir> and every file's sha256.
#   wit_intact_or_die <dir> <before>   exit 1 unless wit_tree_digest <dir> == <before>.
#   wit_after_build <copy> <dir>       after each componentize: wit_intact_or_die <dir>, AND the scratch copy must still
#                                      equal <dir> (diff -r). jco 1.36.1 widens the world it was given (e.g. a guest
#                                      that names `process` gets an injected node:process shim and jco:node/tty import,
#                                      baseagent-33, 2026-10-26); the scratch copy hides that from the tracked check,
#                                      so a widened copy fails the build too.
# Tools: /usr/bin/shasum (macOS) or sha256sum, find, sort. No set -e/-u changes here; callers keep their own.

_wit_guard_fail() { printf '%s err%s %s\n' "${c_err:-$'\033[31m'}" "${c_reset:-$'\033[0m'}" "$*" >&2; exit 1; }   # lib.sh's colours when loaded

_wit_sha256() {   # stdin -> 64-hex digest
  if [ -x /usr/bin/shasum ]; then /usr/bin/shasum -a 256 | cut -d' ' -f1
  elif command -v sha256sum >/dev/null 2>&1; then sha256sum | cut -d' ' -f1
  else echo "wit-guard: neither /usr/bin/shasum nor sha256sum found" >&2; return 1; fi
}

wit_tree_digest() {
  local d="$1" t f
  [ -d "$d" ] || { echo "wit_tree_digest: not a directory: $d" >&2; return 1; }
  ( cd "$d" || exit 1
    for t in d f l; do find . -type "$t" -print | LC_ALL=C sort | sed "s/^/$t /"; done
    find . -type l -print | LC_ALL=C sort | while IFS= read -r f; do printf 'L %s -> %s\n' "$f" "$(readlink "$f")"; done   # link targets
    find . -type f -print | LC_ALL=C sort | while IFS= read -r f; do
      printf '%s  %s\n' "$(_wit_sha256 < "$f")" "$f"
    done ) | _wit_sha256
}

_wit_digest_ok() { case "$1" in *[!0-9a-f]*|'') return 1;; esac; [ "${#1}" -eq 64 ]; }

wit_intact_or_die() {
  local d="$1" before="$2" after
  _wit_digest_ok "$before" || _wit_guard_fail "wit_intact_or_die: bad before-digest '$before' for $d"
  after="$(wit_tree_digest "$d")" || _wit_guard_fail "wit_intact_or_die: cannot digest $d"
  [ "$after" = "$before" ] && return 0
  printf '\033[31m err\033[0m tracked WIT tree %s CHANGED during the build (jco rewrites --wit; @security 2026-10-26).\n' "$d" >&2
  printf '     Do NOT commit it: a rewritten world is a C-3 widening. Inspect: git status/diff -- %s\n' "$d" >&2
  git -C "$d" status --porcelain --untracked-files=all -- . 2>/dev/null | sed 's/^/       /' >&2 || true
  exit 1
}

wit_guard_begin() {
  local d="$1"
  [ -z "${WIT_GUARD_DIR:-}" ] || _wit_guard_fail "wit_guard_begin: already guarding $WIT_GUARD_DIR"
  local sig; for sig in EXIT INT TERM HUP; do
    [ -z "$(trap -p "$sig")" ] || _wit_guard_fail "wit_guard_begin: a $sig trap is already set; refusing to replace it"
  done
  [ -d "$d" ] || _wit_guard_fail "wit_guard_begin: tracked WIT dir not found: $d"
  WIT_GUARD_DIR="$(cd "$d" && pwd)"
  # A rewrite left by an EARLIER run would pass the before/after check, so in a git checkout the dir must also match
  # git now. WIT_GUARD_ALLOW_DIRTY=1 permits a deliberate, uncommitted WIT edit (it is reported, not hidden).
  if git -C "$WIT_GUARD_DIR" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    local dirty; dirty="$(git -C "$WIT_GUARD_DIR" status --porcelain --untracked-files=all -- . 2>/dev/null)"
    if [ -n "$dirty" ]; then
      printf '%s\n' "$dirty" | sed 's/^/       /' >&2
      [ "${WIT_GUARD_ALLOW_DIRTY:-}" = 1 ] \
        || _wit_guard_fail "wit_guard_begin: $WIT_GUARD_DIR differs from git before the build (a rewrite left by an earlier run?); restore it, or set WIT_GUARD_ALLOW_DIRTY=1 for a deliberate edit"
      printf '\033[33mwarn\033[0m wit_guard_begin: building from an uncommitted WIT (WIT_GUARD_ALLOW_DIRTY=1)\n' >&2
    fi
  fi
  WIT_GUARD_BEFORE="$(wit_tree_digest "$WIT_GUARD_DIR")" || _wit_guard_fail "wit_guard_begin: cannot digest $WIT_GUARD_DIR"
  _wit_digest_ok "$WIT_GUARD_BEFORE" || _wit_guard_fail "wit_guard_begin: bad digest for $WIT_GUARD_DIR"
  WIT_SCRATCH="$(mktemp -d "${TMPDIR:-/tmp}/wit-scratch.XXXXXXXX")" || _wit_guard_fail "wit_guard_begin: mktemp failed"
  trap _wit_guard_exit EXIT
  trap 'exit 130' INT; trap 'exit 143' TERM; trap 'exit 129' HUP   # route signals through the EXIT trap
}

_wit_guard_exit() {
  local rc=$?
  [ -n "${WIT_SCRATCH:-}" ] && rm -rf "$WIT_SCRATCH"
  if [ -n "${WIT_GUARD_DIR:-}" ] && [ "$(wit_tree_digest "$WIT_GUARD_DIR" 2>/dev/null)" != "$WIT_GUARD_BEFORE" ]; then
    ( wit_intact_or_die "$WIT_GUARD_DIR" "$WIT_GUARD_BEFORE" ) || true   # prints the report
    [ "$rc" -ne 0 ] || rc=1
  fi
  exit "$rc"
}

wit_scratch_copy() {
  local src="$1" dst
  [ -n "${WIT_SCRATCH:-}" ] && [ -d "$WIT_SCRATCH" ] || _wit_guard_fail "wit_scratch_copy: call wit_guard_begin first"
  dst="$(mktemp -d "$WIT_SCRATCH/wit.XXXXXXXX")" || _wit_guard_fail "wit_scratch_copy: mktemp failed"
  if [ -f "$src" ]; then
    cp -RL "$(dirname "$src")/." "$dst/" || _wit_guard_fail "wit_scratch_copy: copy of $(dirname "$src") failed"
    printf '%s/%s\n' "$dst" "$(basename "$src")"
  elif [ -d "$src" ]; then   # unused today (every site passes a file); kept so a WIT package dir can be guarded too
    cp -RL "$src/." "$dst/" || _wit_guard_fail "wit_scratch_copy: copy of $src failed"
    printf '%s\n' "$dst"
  else _wit_guard_fail "wit_scratch_copy: no such WIT file or dir: $src"; fi
}

wit_after_build() {
  local copy="$1" d="$2" cdir
  wit_intact_or_die "$d" "$WIT_GUARD_BEFORE"
  if [ -f "$copy" ]; then cdir="$(dirname "$copy")"; else cdir="$copy"; fi
  if ! diff -r -q "$d" "$cdir" >/dev/null 2>&1; then
    diff -r "$d" "$cdir" 2>&1 | head -20 | sed 's/^/       /' >&2
    _wit_guard_fail "jco changed the WIT it was given (world widened, e.g. an injected jco:node import); the component is not built from $d. Remove the Node global from the guest source; never widen the world (@security 2026-10-26)"
  fi
}
