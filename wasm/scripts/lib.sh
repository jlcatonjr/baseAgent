#!/usr/bin/env bash
# wasm/scripts/lib.sh — shared helpers for the gate-clearing scripts. Source, don't execute.
set -euo pipefail

# repo root = two levels up from this file (wasm/scripts/ -> repo)
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
WASM_DIR="$REPO_ROOT/wasm"
ART="$WASM_DIR/wasm-artifacts"

# rustup installs cargo-component / wasm-tools / wit-bindgen into ~/.cargo/bin, which it adds to your
# shell PROFILE — but a non-login shell running these scripts won't have sourced that. Put it on PATH
# here so every build script finds the tools regardless of how the shell was started. (This was the
# cause of the first run's "cargo ABSENT" + instant rust/ccpp failure.)
[ -f "$HOME/.cargo/env" ] && . "$HOME/.cargo/env"
case ":$PATH:" in *":$HOME/.cargo/bin:"*) ;; *) [ -d "$HOME/.cargo/bin" ] && PATH="$HOME/.cargo/bin:$PATH";; esac
# The npm tools (jco, componentize-js) are installed into a USER-OWNED prefix, never a system one
# (00-install-toolchain.sh: `npm install -g --prefix "$NPM_PREFIX"`); put its bin dir on PATH too.
: "${NPM_PREFIX:=$HOME/.local}"
case ":$PATH:" in *":$NPM_PREFIX/bin:"*) ;; *) [ -d "$NPM_PREFIX/bin" ] && PATH="$NPM_PREFIX/bin:$PATH";; esac
export PATH NPM_PREFIX

# Single source of truth for the user-owned toolchain paths (no sudo; nothing is ever written under /opt).
# Every build-*.sh and the installer read these; override by exporting WASI_SDK / ADAPTER before running a
# script. One exception, read-only: the wasm32-wasip1 command-module scripts (build-cmd-*.sh) call
# wasi_sdk_resolve below, which accepts an existing /opt/wasi-sdk as a FALLBACK when WASI_SDK was not
# exported and the user-owned default is absent (operator decision D12, 2026-10-02). It only reads that
# tree; the installer still installs user-owned, and the other build scripts keep the default unchanged.
_BA_WASI_SDK_EXPORTED="${WASI_SDK:-}"                                            # captured before defaulting
: "${WASI_SDK:=$HOME/.local/wasi-sdk}"                                           # wasi-sdk 24.0 root
: "${ADAPTER:=$HOME/.local/share/wasm/wasi_snapshot_preview1.reactor.wasm}"      # wasmtime v26.0.0 reactor adapter
export WASI_SDK ADAPTER

c_reset=$'\033[0m'; c_ok=$'\033[32m'; c_warn=$'\033[33m'; c_err=$'\033[31m'; c_dim=$'\033[2m'
log()  { printf '%s==>%s %s\n' "$c_dim" "$c_reset" "$*"; }
ok()   { printf '%s  ok%s %s\n' "$c_ok" "$c_reset" "$*"; }
warn() { printf '%swarn%s %s\n' "$c_warn" "$c_reset" "$*"; }
die()  { printf '%s err%s %s\n' "$c_err" "$c_reset" "$*" >&2; exit 1; }

have() { command -v "$1" >/dev/null 2>&1; }
need() { have "$1" || die "missing '$1' — run wasm/scripts/00-install-toolchain.sh first"; }

# Tracked-WIT guard for `jco componentize` (jco 1.36.1 rewrites --wit; @security 2026-10-26): wit_guard_begin,
# wit_scratch_copy, wit_intact_or_die. See wit-guard.sh.
source "$(dirname "${BASH_SOURCE[0]}")/wit-guard.sh"

# print "name version" if present, else "name ABSENT"
ver() {
  local bin="$1"; shift
  if have "$bin"; then printf '  %-16s %s\n' "$bin" "$("$@" 2>&1 | head -1)"; else printf '  %-16s %sABSENT%s\n' "$bin" "$c_warn" "$c_reset"; fi
}

os_id()   { uname -s | tr '[:upper:]' '[:lower:]'; }     # darwin | linux
arch_id() { case "$(uname -m)" in arm64|aarch64) echo arm64;; x86_64|amd64) echo x86_64;; *) uname -m;; esac; }

# ---- helpers for the wasm32-wasip1 command-module builds (build-cmd-{c,cpp,rust}.sh; plan P0-CMD-*) ----

# wasi_sdk_resolve: settle WASI_SDK for a build-cmd script and record where it came from in
# WASI_SDK_SOURCE (exported | default | fallback:/opt/wasi-sdk). An exported WASI_SDK always wins (D12).
wasi_sdk_resolve() {
  WASI_SDK_SOURCE=default
  if [ -n "$_BA_WASI_SDK_EXPORTED" ]; then
    WASI_SDK_SOURCE=exported
  elif [ ! -x "$WASI_SDK/bin/clang" ] && [ -x /opt/wasi-sdk/bin/clang ]; then
    WASI_SDK=/opt/wasi-sdk; WASI_SDK_SOURCE="fallback:/opt/wasi-sdk"    # read-only use (D12)
  fi
  export WASI_SDK WASI_SDK_SOURCE
}

# wasm_opt_free_path: print $PATH without any entry that holds an executable `wasm-opt`. The clang wasm
# driver silently runs whatever wasm-opt it finds on PATH as a post-link step when -O is given; an
# unpinned wasm-opt (e.g. a non-binaryen npm shim) would rewrite the artifact. Compile with
#   PATH="$(wasm_opt_free_path)" clang ...
# so the .wasm is exactly the compiler + linker output.
wasm_opt_free_path() {
  local out="" d _pp
  IFS=: read -r -a _pp <<< "$PATH"
  for d in "${_pp[@]}"; do
    [ -n "$d" ] && [ ! -x "$d/wasm-opt" ] && out="${out:+$out:}$d"
  done
  printf '%s' "$out"
}

# componentize_py_resolve: settle the PINNED componentize-py for the Python component builds (build-python.sh,
# build-inguest-python.sh) -- one pin, one resolution order. EXACT pin 0.25.1 (embedded CPython 3.14.0; see
# wasm/python/BUILD.md §1, incl. pin history 0.25.0 -> 0.25.1 and the post-hoc security verification). Resolution
# order: $COMPONENTIZE_PY override; else the repo venv (<repo>/.venv/bin/componentize-py, git-ignored); else the CLI
# on PATH. Sets CPY (the command), CPY_VER and CPY_PIN; dies when absent or when the version is not the pin.
componentize_py_resolve() {
  CPY_PIN="0.25.1"
  if [ -n "${COMPONENTIZE_PY:-}" ]; then CPY="$COMPONENTIZE_PY"
  elif [ -x "$REPO_ROOT/.venv/bin/componentize-py" ]; then CPY="$REPO_ROOT/.venv/bin/componentize-py"
  else CPY="componentize-py"; fi
  have "$CPY" || die "missing 'componentize-py' — pip install componentize-py==$CPY_PIN (ask-gated; see wasm/python/BUILD.md)"
  CPY_VER="$("$CPY" --version 2>/dev/null | awk '{print $2}')"
  [ "$CPY_VER" = "$CPY_PIN" ] || die "componentize-py version '$CPY_VER' != pinned $CPY_PIN (re-pin deliberately in BUILD.md + here; do not loosen)"
  ok "componentize-py $CPY_VER (pinned; embedded CPython 3.14.0)"
}

# ---- path hygiene (plan tmp/by-week/2026-W40/wasm-path-hygiene.plan.md) ----
# Keep the checkout path, $HOME and machine temp dirs out of the .wasm artifacts, so an artifact does not leak a
# personal path and does not depend on where the repo is checked out. WASM legs only: native build flags are never
# changed (the cmd-vs-native comparison keeps its native leg exactly as ports/*/run.sh builds it). Path maps only
# rewrite recorded file names (__FILE__, debug info, panic locations); they do not change code generation.
# Both clang (LLVM >= 17) and rustc apply the LAST matching prefix map, so the maps run general -> specific.
#
# repro_cflags_set: set the array REPRO_CFLAGS (clang -ffile-prefix-map, which implies -fdebug-prefix-map and
#   -fmacro-prefix-map): $HOME -> ~, $WASI_SDK -> /wasi-sdk, $REPO_ROOT -> . (call after wasi_sdk_resolve, if used).
#   Use: "$WASI_SDK/bin/clang" "${REPRO_CFLAGS[@]}" ...
repro_cflags_set() {
  REPRO_CFLAGS=("-ffile-prefix-map=$HOME=~")
  [ -n "${WASI_SDK:-}" ] && REPRO_CFLAGS+=("-ffile-prefix-map=$WASI_SDK=/wasi-sdk")
  REPRO_CFLAGS+=("-ffile-prefix-map=$REPO_ROOT=.")
}
REPRO_CFLAGS_DOC="-ffile-prefix-map {~=~, \$WASI_SDK=/wasi-sdk, <repo>=.} (lib.sh repro_cflags_set)"
# repro_flags_doc <flag>...: print the flags for BI_WASM_CMD with every -ffile-prefix-map=... entry dropped (the
#   caller appends "with $REPRO_CFLAGS_DOC", as the Rust scripts do with $REPRO_RUSTFLAGS_DOC). Recording the
#   expanded maps would be misleading: write_build_info's path symbolisation turns "<repo>=." into ".=.".
repro_flags_doc() {
  local a out=()
  for a in "$@"; do case "$a" in -ffile-prefix-map=*) ;; *) out+=("$a") ;; esac; done
  printf '%s' "${out[*]-}"
}

# repro_rustflags_export: export CARGO_ENCODED_RUSTFLAGS (0x1f-separated, so a path with spaces survives) = any
#   incoming CARGO_ENCODED_RUSTFLAGS / RUSTFLAGS + --remap-path-prefix $HOME -> ~, ~/.cargo -> /cargo,
#   ~/.rustup -> /rustup, $REPO_ROOT -> . (a path dependency outside the crate, e.g. ports/rust from
#   wasm/rust-inguest, is otherwise recorded absolute in panic locations).
repro_rustflags_export() {
  local sep=$'\x1f' out="${CARGO_ENCODED_RUSTFLAGS:-}" a
  for a in ${RUSTFLAGS:-} "--remap-path-prefix=$HOME=~" "--remap-path-prefix=$HOME/.cargo=/cargo" \
           "--remap-path-prefix=$HOME/.rustup=/rustup" "--remap-path-prefix=$REPO_ROOT=."; do
    out="${out:+$out$sep}$a"
  done
  export CARGO_ENCODED_RUSTFLAGS="$out"
}
REPRO_RUSTFLAGS_DOC="--remap-path-prefix {~=~, ~/.cargo=/cargo, ~/.rustup=/rustup, <repo>=.} (lib.sh repro_rustflags_export)"

# componentize_js_tmpdir: print the TMPDIR for `jco componentize`. componentize-js makes its work dir under
#   os.tmpdir() and Wizer snapshots that path into the component (--initializer-script-path); the macOS default
#   (/var/folders/<per-user>/T) is machine-specific. /tmp when writable, else the current TMPDIR (warned). The
#   12-hex work-dir name is Math.random() inside componentize-js and stays (the snapshot is not bit-reproducible
#   anyway).
componentize_js_tmpdir() {
  if [ -d /tmp ] && [ -w /tmp ]; then printf '/tmp'
  else warn "/tmp not writable; componentize-js work dir stays under ${TMPDIR:-<unset>}" >&2; printf '%s' "${TMPDIR:-/tmp}"; fi
}

# rebuild_native_enabled: the build-cmd scripts rebuild the NATIVE binaries from the same sources only when
# REBUILD_NATIVE=1 (default off), so both legs of the cmd-vs-native comparison come from one tree.
rebuild_native_enabled() { [ "${REBUILD_NATIVE:-0}" = "1" ]; }

# write_build_info <lang> <outdir>: write <outdir>/SHA256SUMS (every *.wasm) and <outdir>/BUILD-INFO.json
# (read by experiments/battery/compare_cmd_native.mjs). Inputs from the environment:
#   BI_TOOLCHAIN   toolchain version line(s)      BI_WASM_CMD    wasm build command/flags
#   BI_NATIVE_CMD  native build command/flags      BI_SOURCES     space-separated repo-relative source paths
#   BI_NATIVE_BINS space-separated repo-relative native binaries (hashed only when REBUILD_NATIVE=1)
#   BI_EXTRA_WASM  optional: space-separated paths of further .wasm files OUTSIDE <outdir> to hash too, recorded
#                  relative to <outdir> (so `shasum -c SHA256SUMS` works there). Unset = unchanged behaviour.
#                  build-endojs.sh: its component sits in the shared drop-zone next to other builds' components.
# Paths are recorded repo-relative; the WASI_SDK root is recorded symbolically as "$WASI_SDK" and the home
# directory as "~". "built" is the only field that varies between identical builds.
write_build_info() {
  local lang="$1" outdir="$2"
  BI_LANG="$lang" BI_OUT="$outdir" BI_ROOT="$REPO_ROOT" BI_WASI_SDK="${WASI_SDK:-}" \
  BI_WASI_SDK_SOURCE="${WASI_SDK_SOURCE:-}" BI_REBUILT="$(rebuild_native_enabled && echo 1 || echo 0)" \
  node --input-type=module -e '
    import { createHash } from "node:crypto";
    import { readFileSync, readdirSync, writeFileSync } from "node:fs";
    import { execFileSync } from "node:child_process";
    import { join, relative, resolve } from "node:path";
    const E = process.env, ROOT = E.BI_ROOT, OUT = E.BI_OUT;
    const sym = (s) => {
      let t = String(s ?? "");
      if (ROOT) t = t.split(ROOT + "/").join("").split(ROOT).join(".");
      if (E.BI_WASI_SDK) t = t.split(E.BI_WASI_SDK).join("$WASI_SDK");
      if (E.HOME) t = t.split(E.HOME).join("~");
      return t;
    };
    const sha = (p) => createHash("sha256").update(readFileSync(p)).digest("hex");
    const git = (a) => { try { return execFileSync("git", ["-C", ROOT, ...a], { encoding: "utf8" }).trim(); } catch { return null; } };
    const extra = (E.BI_EXTRA_WASM || "").split(/\s+/).filter(Boolean).map((p) => relative(OUT, resolve(p)));
    const wasm = [...readdirSync(OUT).filter((f) => f.endsWith(".wasm")), ...extra].sort();
    const sums = Object.fromEntries(wasm.map((f) => [f, sha(resolve(OUT, f))]));
    writeFileSync(join(OUT, "SHA256SUMS"), wasm.map((f) => `${sums[f]}  ${f}`).join("\n") + "\n");
    const sources = (E.BI_SOURCES || "").split(/\s+/).filter(Boolean);
    const rebuilt = E.BI_REBUILT === "1";
    const nativeBins = (E.BI_NATIVE_BINS || "").split(/\s+/).filter(Boolean);
    const info = {
      lang: E.BI_LANG,
      commit: git(["rev-parse", "HEAD"]),
      sources,
      sources_dirty: sources.length ? (git(["status", "--porcelain", "--", ...sources]) || "") !== "" : null,
      toolchain: sym(E.BI_TOOLCHAIN),
      wasi_sdk: E.BI_WASI_SDK ? "$WASI_SDK" : null,
      wasi_sdk_source: E.BI_WASI_SDK_SOURCE || null,
      wasm_cmd: sym(E.BI_WASM_CMD),
      native_cmd: sym(E.BI_NATIVE_CMD),
      native_rebuilt: rebuilt,
      sha256: sums,
      native_sha256: rebuilt ? Object.fromEntries(nativeBins.map((b) => [b, sha(join(ROOT, b))])) : null,
      built: new Date().toISOString(),
    };
    writeFileSync(join(OUT, "BUILD-INFO.json"), JSON.stringify(info, null, 2) + "\n");
  '
  ok "$outdir/SHA256SUMS + BUILD-INFO.json"
  ( cd "$outdir" && cat SHA256SUMS )
}
