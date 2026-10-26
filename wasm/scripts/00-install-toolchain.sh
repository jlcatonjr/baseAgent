#!/usr/bin/env bash
# 00-install-toolchain.sh — clear the HARD GATE: install the WASM toolchain the Route-W builds need,
# entirely in USER-OWNED locations (no sudo, nothing under /opt or /usr). Idempotent: skips any tool
# already present at the pinned version.
#
#   bash wasm/scripts/00-install-toolchain.sh --check  # read-only, network-free: print versions, install nothing
#   bash wasm/scripts/00-install-toolchain.sh          # install what's missing (requires @security clearance)
#
# What it installs, and how each is pinned (revised after the 2026-09-29 @security HALT; see
# references/security-decisions.log.csv and Projects/AgenticCapital/integration/P5-wasm-compatibility.plan.md):
#   - Rust: NOT installed here. rustup/cargo must already exist (https://rustup.rs); the script dies
#     otherwise. It only adds the wasm32-wasip2/wasip1 targets via rustup.
#   - cargo-component $CARGO_COMPONENT_VER, wasm-tools $WASM_TOOLS_VER, wit-bindgen-cli $WIT_BINDGEN_VER:
#     exact `cargo install --version X --locked` into ~/.cargo (each crate's own Cargo.lock is honoured,
#     so transitive crates are pinned by the published lockfile).
#   - jco / componentize-js / preview2-shim: exact npm versions (all published on or before 2026-10-05),
#     resolved with `--before=$NPM_BEFORE` so TRANSITIVE deps are date-bounded too, installed with
#     `--ignore-scripts` into the user prefix $NPM_PREFIX (default ~/.local). An `npm audit` of the exact
#     resolved tree runs FIRST and fails closed on a critical finding (see NPM AUDIT below).
#   - WASI reactor adapter (wasmtime $WASMTIME_ADAPTER_VER) -> $ADAPTER, and wasi-sdk $WASI_SDK_VER.0
#     -> $WASI_SDK: `curl -fsSL` over https into a temp dir, SHA-256 checked against the digests
#     hard-coded below (fail closed on mismatch), then moved into place. The adapter is additionally
#     checked with `wasm-tools validate`.
# The digests are TRUST-ON-FIRST-USE: neither upstream release publishes checksums (see PROVENANCE).
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"   # sets WASI_SDK, ADAPTER, NPM_PREFIX defaults under $HOME

# --- pins ---------------------------------------------------------------------------------------------
WASM_TOOLS_VER=1.220.0
WIT_BINDGEN_VER=0.61.1      # standalone CLI for the C guest — the version wasm/ccpp/guest.c is reconciled to
CARGO_COMPONENT_VER=0.21.1  # crates.io 2025-03-18; newest release on/before 2026-09-15; knows wasm32-wasip1/2
                            # (0.13.x asked for the retired wasm32-wasi target and fails on rustc >= 1.82).
# npm: jco 1.36.1 declares componentize-js ^0.23.0 and preview2-shim ^0.27.1 (plus the alias
# componentize-js-0-19-3 -> componentize-js@^0.19.3), so these three are a consistent set (jco >= 1.11 /
# componentize-js >= 0.18 are needed for RESOURCE-based WIT imports). Bumped 2026-10-26 from jco 1.34.0 /
# componentize-js 0.22.0 / preview2-shim 0.25.0 / --before=2026-09-15 to clear GHSA-hrh2-vp3x-79xf
# (critical, published 2026-09-29: decompress <= 4.2.1 has no fix), which the old tree reached via
# componentize-js 0.22.0 -> @bytecodealliance/weval 0.4.1 -> decompress. componentize-js 0.23.0 takes
# weval ^0.5.0, which depends on tar + fflate instead of decompress. All three pins and NPM_BEFORE are
# past the 14-day S-10 cooldown on 2026-10-26; NPM_BEFORE also keeps weval 0.5.1 (2026-10-12T21:28Z) out.
JCO_VER=1.36.1              # npm 2026-10-05T16:32:04Z
COMPONENTIZE_JS_VER=0.23.0  # npm 2026-09-21T09:47:38Z
PREVIEW2_SHIM_VER=0.27.1    # npm 2026-10-02T13:46:29Z
NPM_BEFORE=2026-10-12       # transitive-resolution cut-off passed to npm --before
WASI_SDK_VER=24             # release tag wasi-sdk-24 -> asset/dir names use 24.0
WASMTIME_ADAPTER_VER=v26.0.0

# --- PROVENANCE of the hard-coded SHA-256 digests (recorded 2026-09-29) ----------------------------------
# GitHub release metadata (api.github.com/repos/<owner>/<repo>/releases/tags/<tag>) returns NO `digest`
# field for these assets (both releases predate GitHub's asset digests), and neither release ships a
# .sha256 / checksum asset nor lists checksums in its notes. So each asset was downloaded with
# `curl -fsSL` over https from github.com/<owner>/<repo>/releases/download/<tag>/<asset> into a temp dir,
# its byte size cross-checked against the API's `size` field (all matched), and hashed with sha256sum.
#   WebAssembly/wasi-sdk tag wasi-sdk-24 (published 2024-08-02T18:36:55Z):
#     wasi-sdk-24.0-x86_64-linux.tar.gz  118879731 B
#     wasi-sdk-24.0-arm64-linux.tar.gz   119660865 B
#     wasi-sdk-24.0-x86_64-macos.tar.gz  109975956 B
#     wasi-sdk-24.0-arm64-macos.tar.gz   108199177 B
#   bytecodealliance/wasmtime tag v26.0.0 (published 2024-10-22T15:23:21Z):
#     wasi_snapshot_preview1.reactor.wasm    53519 B
# This is TOFU, not an upstream attestation: it pins the bytes we saw, so any later substitution fails.
ADAPTER_SHA256=72d5d0e7797c988e16267ca064e651c7871fe6acfe2de238e54d7eca447cd1e3
wasi_sdk_sha256() {
  case "$1" in
    wasi-sdk-24.0-x86_64-linux.tar.gz) echo c6c38aab56e5de88adf6c1ebc9c3ae8da72f88ec2b656fb024eda8d4167a0bc5 ;;
    wasi-sdk-24.0-arm64-linux.tar.gz)  echo ae6c1417ea161e54bc54c0a168976af57a0c6e53078857886057a71a0d928646 ;;
    wasi-sdk-24.0-x86_64-macos.tar.gz) echo 4bfc274ae8b68c771dd93e32ad4bd695336ca46b585beb3b1260e5602dbc11a2 ;;
    wasi-sdk-24.0-arm64-macos.tar.gz)  echo aeae999396d5f5caa5ce419f52e83c35869d5fd21d40af80acba2c80f51b0b3a ;;
    *) echo "" ;;
  esac
}

CHECK_ONLY=0; [ "${1:-}" = "--check" ] && CHECK_ONLY=1

# --check: READ-ONLY and NETWORK-FREE — only runs `--version` on what is already installed and tests paths.
verify() {
  log "toolchain versions (pinned: cargo-component $CARGO_COMPONENT_VER, wasm-tools $WASM_TOOLS_VER, wit-bindgen $WIT_BINDGEN_VER, jco $JCO_VER)"
  ver rustc rustc --version
  ver cargo cargo --version
  ver rustup rustup --version
  ver cargo-component cargo-component --version
  ver wasm-tools wasm-tools --version
  ver wit-bindgen wit-bindgen --version
  ver node node --version
  ver npm npm --version
  ver jco jco --version
  printf '  %-16s %s\n' "npm prefix" "$NPM_PREFIX"
  printf '  %-16s %s\n' "wasi-sdk" "$( [ -x "$WASI_SDK/bin/clang" ] && "$WASI_SDK/bin/clang" --version | head -1 || echo "ABSENT ($WASI_SDK)")"
  printf '  %-16s %s\n' "wasi-adapter" "$( [ -f "$ADAPTER" ] && echo "$ADAPTER" || echo "ABSENT ($ADAPTER)")"
}

if [ "$CHECK_ONLY" = 1 ]; then verify; exit 0; fi

# --- guards ---------------------------------------------------------------------------------------------
[ "$(id -u)" -ne 0 ] || die "do not run this as root / via sudo — it installs only into your home directory"
# require_user_path NAME VALUE — absolute, not /, and not a system tree (/opt, /usr, or anything under
# them). One helper for WASI_SDK, ADAPTER and NPM_PREFIX (@security C4 applied to all three).
require_user_path() {
  case "$2" in
    /) die "refusing to use / as $1" ;;
    /opt|/opt/*|/usr|/usr/*) die "$1=$2 is a system path; use a user-owned one under \$HOME" ;;
    /*) ;;
    *) die "$1='$2' must be an absolute path" ;;
  esac
}
require_user_path WASI_SDK   "$WASI_SDK"
require_user_path ADAPTER    "$ADAPTER"
require_user_path NPM_PREFIX "$NPM_PREFIX"

# Temp dirs are removed on exit — EXCEPT when a download fails verification, where the file is kept
# for inspection (keep_die sets KEEP_TMP before exiting).
TMP_DIRS=(); KEEP_TMP=0
new_tmp() { local d; d="$(mktemp -d)"; TMP_DIRS+=("$d"); printf -v "$1" '%s' "$d"; }
cleanup_tmp() { [ "$KEEP_TMP" = 1 ] && return 0; local d; for d in ${TMP_DIRS[@]+"${TMP_DIRS[@]}"}; do rm -rf "$d"; done; }
trap cleanup_tmp EXIT
keep_die() { KEEP_TMP=1; die "$@"; }

sha256_of() {
  if have sha256sum; then sha256sum "$1" | cut -d' ' -f1
  elif have shasum; then shasum -a 256 "$1" | cut -d' ' -f1
  else die "need sha256sum or shasum to verify downloads"; fi
}
# fetch URL DEST EXPECTED_SHA256 — https only, fail on HTTP error, fail closed on digest mismatch.
fetch_verified() {
  local url="$1" dest="$2" want="$3" got
  [ -n "$want" ] || die "no pinned SHA-256 for $url — refusing to download an unverified artifact"
  curl --proto '=https' --tlsv1.2 -fsSL "$url" -o "$dest" || die "download failed: $url"
  got="$(sha256_of "$dest")"
  [ "$got" = "$want" ] || keep_die "SHA-256 MISMATCH for $url
   expected $want
   got      $got
   (file left at $dest for inspection; nothing was installed)"
  ok "sha256 verified: $(basename "$url")"
}

OS="$(os_id)"; ARCH="$(arch_id)"
log "installing for $OS/$ARCH into \$HOME only (Ctrl-C to abort)"

# --- Rust (must pre-exist) + targets + pinned cargo tools -----------------------------------------------
have rustc && have cargo && have rustup || die "install rustup first (https://rustup.rs), then re-run"
ok "rust present ($(rustc --version))"

log "rustup wasm targets (wasip2 primary, wasip1 fallback)"
rustup target add wasm32-wasip2 wasm32-wasip1 || die "rustup could not add the wasm32-wasip1/wasip2 targets"

# cargo_pin BIN CRATE VERSION — install CRATE@VERSION --locked unless BIN already reports VERSION.
cargo_pin() {
  local bin="$1" crate="$2" want="$3"
  if have "$bin" && "$bin" --version 2>/dev/null | grep -qE "(^|[ v])${want//./\\.}([ ]|$)"; then
    ok "$bin $want present"
  else
    log "cargo install $crate --version $want --locked --force"
    cargo install "$crate" --version "$want" --locked --force
  fi
}
cargo_pin cargo-component cargo-component "$CARGO_COMPONENT_VER"
cargo_pin wasm-tools      wasm-tools      "$WASM_TOOLS_VER"
cargo_pin wit-bindgen     wit-bindgen-cli "$WIT_BINDGEN_VER"
# CARGO SUPPLY-CHAIN CHECK (manual, not run here — neither tool is assumed installed):
#   cargo install cargo-audit --locked && cargo audit bin ~/.cargo/bin/{cargo-component,wasm-tools,wit-bindgen}
#     (works only for binaries built with cargo-auditable; otherwise audit the crate's lockfile:)
#   cargo download / crates.io tarball -> Cargo.lock ; osv-scanner scan --lockfile Cargo.lock
#   or query https://osv.dev for crates.io:<name>@<version> for each pin above.

# --- npm tools: jco + componentize-js + preview2-shim (user prefix, exact pins, no install scripts) -----
need node; need npm
mkdir -p "$NPM_PREFIX"
[ -w "$NPM_PREFIX" ] || die "npm prefix $NPM_PREFIX is not writable by you — set NPM_PREFIX to a user-owned dir (never sudo)"
# A prior `sudo npm` can leave root-owned files in the npm cache; npm then fails with EACCES.
if [ -d "$HOME/.npm/_cacache" ] && find "$HOME/.npm/_cacache" -user 0 -print -quit 2>/dev/null | grep -q .; then
  die "root-owned files in $HOME/.npm (from an earlier sudo run) will make npm fail with EACCES.
   Hand them back to yourself, then re-run WITHOUT sudo:  sudo chown -R $(id -u):$(id -g) $HOME/.npm"
fi
NPM_PKGS=("@bytecodealliance/jco@$JCO_VER" "@bytecodealliance/componentize-js@$COMPONENTIZE_JS_VER" "@bytecodealliance/preview2-shim@$PREVIEW2_SHIM_VER")
# npm_installed PKG — the version of PKG installed globally under $NPM_PREFIX ("" if absent), read from
# its package.json directly (no npm or network call).
npm_installed() { node -p 'try{require(process.argv[1]).version}catch(e){""}' "$NPM_PREFIX/lib/node_modules/$1/package.json" 2>/dev/null || true; }
npm_set_present() {
  [ "$(npm_installed @bytecodealliance/jco)" = "$JCO_VER" ] \
    && [ "$(npm_installed @bytecodealliance/componentize-js)" = "$COMPONENTIZE_JS_VER" ] \
    && [ "$(npm_installed @bytecodealliance/preview2-shim)" = "$PREVIEW2_SHIM_VER" ]
}
if npm_set_present && [ "$(command -v jco)" = "$NPM_PREFIX/bin/jco" ]; then
  ok "jco $JCO_VER + componentize-js $COMPONENTIZE_JS_VER + preview2-shim $PREVIEW2_SHIM_VER present in $NPM_PREFIX"
else
  # NPM AUDIT (fail closed): resolve the exact tree these pins produce into a temp lockfile (metadata
  # only, --ignore-scripts, nothing executed) and audit it BEFORE installing anything.
  # Current pins (2026-10-26): the resolved tree audits CLEAN (0 vulnerabilities at every severity), so
  # the first branch below passes and NO acceptance is needed; leave NPM_AUDIT_ACCEPT unset.
  # History: the 2026-09-29 pins (jco 1.34.0 / componentize-js 0.22.0) pulled `decompress` (critical:
  # GHSA-mp2f-45pm-3cg9, GHSA-h39j-r5qq-r9mm, GHSA-jwp9-9v96-94mx — archive path traversal) via
  # componentize-js -> @bytecodealliance/weval 0.4.x, and no clean jco existed then. @security accepted
  # those three (2026-09-29: CONDITIONAL PASS, C1-C4) through NPM_AUDIT_ACCEPT=GHSA-mp2f-45pm-3cg9. The
  # later GHSA-hrh2-vp3x-79xf (2026-09-29) on the same chain was outside that acceptance, so the old pins
  # refused to install; the bump above removes decompress from the tree. The narrowed acceptance is
  # kept as fail-closed code: it covers only those three advisories on the decompress<-weval chain, can
  # no longer trigger on this tree, and must NOT be widened (a new finding means re-pin or a new
  # @security decision).
  new_tmp audit_dir
  ( cd "$audit_dir" && echo '{"name":"wasm-toolchain-audit","private":true}' > package.json \
      && npm install --package-lock-only --ignore-scripts --before="$NPM_BEFORE" --save-exact "${NPM_PKGS[@]}" >/dev/null ) \
    || die "npm could not resolve the pinned set"
  # @security C1: an acceptance covers EXACTLY the three decompress advisories, reached ONLY through
  # decompress <- @bytecodealliance/weval. Any other critical finding (or decompress reached another way)
  # fails closed even when NPM_AUDIT_ACCEPT is set.
  if ( cd "$audit_dir" && npm audit --package-lock-only --audit-level=critical ); then
    ok "npm audit: no critical findings"
  elif [ "${NPM_AUDIT_ACCEPT:-}" = "GHSA-mp2f-45pm-3cg9" ] \
       && { ( cd "$audit_dir" && npm audit --package-lock-only --json 2>/dev/null > audit.json ) || true; } \
       && node "$WASM_DIR/scripts/npm-audit-accept.mjs" < "$audit_dir/audit.json"; then
    # ^ a saved file, not a pipe: npm audit exits non-zero on ANY finding and pipefail is on.
    #   The accept set + chain rules live in npm-audit-accept.mjs (tested: tests/test_npm_audit_accept.py).
    warn "npm audit: proceeding with the @security-accepted decompress advisories only (NPM_AUDIT_ACCEPT set; narrowed per C1)"
  else
    die "npm audit found critical vulnerabilities in the pinned set (see above). Nothing installed.
   Review them (also: osv-scanner scan --lockfile <that package-lock.json>), then bump the pins. The only
   standing acceptance, NPM_AUDIT_ACCEPT=GHSA-mp2f-45pm-3cg9, covers just the three 2026-09-29 decompress
   advisories on the weval chain; anything else needs a new @security decision."
  fi
  # --ignore-scripts: the 2026-09-29 resolved tree (252 packages) had NO package with an install /
  # preinstall / postinstall script (package-lock `hasInstallScript` absent everywhere). Re-checked for the
  # 2026-10-26 pins: the resolved tree (178 packages, --before=2026-10-12) has no `hasInstallScript` either. Native parts
  # (rolldown, oxc-parser, wizer, jco-node-fs) ship as prebuilt per-platform optionalDependencies, which
  # npm selects without running scripts. So skipping scripts removes an execution vector and breaks nothing.
  # All three go in ONE command so they co-locate and resolve each other (preview2-shim is componentize-js's
  # runtime WASI dep; installed separately it is missing -> "Cannot find package @bytecodealliance/preview2-shim").
  log "npm install -g --prefix $NPM_PREFIX --ignore-scripts --before=$NPM_BEFORE ${NPM_PKGS[*]}"
  npm install -g --prefix "$NPM_PREFIX" --ignore-scripts --before="$NPM_BEFORE" "${NPM_PKGS[@]}"
  case ":$PATH:" in *":$NPM_PREFIX/bin:"*) ;; *) PATH="$NPM_PREFIX/bin:$PATH"; export PATH;; esac
  hash -r
  [ "$(jco --version 2>/dev/null)" = "$JCO_VER" ] || die "jco $JCO_VER not on PATH after install (expected $NPM_PREFIX/bin/jco)"
  npm_set_present || die "the pinned jco/componentize-js/preview2-shim set is not all installed under $NPM_PREFIX"
fi

# --- WASI reactor adapter (for the wasip1 + C/C++ component-new path) ---------------------------------
if [ -f "$ADAPTER" ] && [ "$(sha256_of "$ADAPTER")" = "$ADAPTER_SHA256" ]; then
  ok "wasi adapter present + digest matches"
else
  [ ! -f "$ADAPTER" ] || warn "existing $ADAPTER does not match the pinned digest — replacing it"
  log "downloading WASI reactor adapter ($WASMTIME_ADAPTER_VER)"
  new_tmp tmp
  fetch_verified "https://github.com/bytecodealliance/wasmtime/releases/download/$WASMTIME_ADAPTER_VER/wasi_snapshot_preview1.reactor.wasm" \
    "$tmp/adapter.wasm" "$ADAPTER_SHA256"
  wasm-tools validate "$tmp/adapter.wasm" || keep_die "adapter failed wasm-tools validate (left in $tmp)"
  mkdir -p "$(dirname "$ADAPTER")"
  install -m 0644 "$tmp/adapter.wasm" "$ADAPTER"
  ok "wasi adapter -> $ADAPTER (sha256 + wasm-tools validate passed)"
fi

# --- wasi-sdk (C/C++ guest) --------------------------------------------------------------------------
if [ ! -x "$WASI_SDK/bin/clang" ]; then
  case "$OS" in
    darwin) sdk_asset="wasi-sdk-${WASI_SDK_VER}.0-${ARCH}-macos.tar.gz" ;;
    linux)  sdk_asset="wasi-sdk-${WASI_SDK_VER}.0-${ARCH}-linux.tar.gz" ;;
    *) die "unsupported OS '$OS' for auto wasi-sdk install — see https://github.com/WebAssembly/wasi-sdk/releases" ;;
  esac
  want="$(wasi_sdk_sha256 "$sdk_asset")"
  [ -n "$want" ] || die "no pinned digest for $sdk_asset ($OS/$ARCH) — install wasi-sdk $WASI_SDK_VER manually and set WASI_SDK"
  new_tmp tmp
  fetch_verified "https://github.com/WebAssembly/wasi-sdk/releases/download/wasi-sdk-${WASI_SDK_VER}/${sdk_asset}" "$tmp/sdk.tar.gz" "$want"
  mkdir -p "$tmp/x"
  tar --no-same-owner -xzf "$tmp/sdk.tar.gz" -C "$tmp/x"
  src="$(find "$tmp/x" -mindepth 1 -maxdepth 1 -type d -name 'wasi-sdk-*' | head -1)"
  # Never copy from an empty/nonexistent source (an empty $src would make the copy read from "/").
  [ -n "$src" ] && [ -d "$src" ] && [ -x "$src/bin/clang" ] || keep_die "wasi-sdk archive did not contain the expected wasi-sdk-*/bin/clang (left in $tmp)"
  mkdir -p "$WASI_SDK"
  cp -R "$src"/. "$WASI_SDK"/
  ok "wasi-sdk -> $WASI_SDK"
else ok "wasi-sdk present"; fi

echo; verify
echo
ok "toolchain ready. Next: bash wasm/scripts/run-all.sh   (or build-{rust,ccpp,cxx,endojs}.sh individually)"
echo "   export WASI_SDK=$WASI_SDK ADAPTER=$ADAPTER NPM_PREFIX=$NPM_PREFIX   # if you used non-default paths"
