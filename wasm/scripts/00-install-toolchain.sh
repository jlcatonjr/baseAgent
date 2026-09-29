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
#   - jco / componentize-js / preview2-shim: exact npm versions (all published on or before 2026-09-15),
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
# npm: jco 1.34.0 declares componentize-js ^0.22.0 and preview2-shim ^0.25.0, so these three are a
# consistent set (jco >= 1.11 / componentize-js >= 0.18 are needed for RESOURCE-based WIT imports).
JCO_VER=1.34.0              # npm 2026-09-14T16:09:44Z
COMPONENTIZE_JS_VER=0.22.0  # npm 2026-07-31T08:24:01Z
PREVIEW2_SHIM_VER=0.25.0    # npm 2026-09-14T08:55:08Z
NPM_BEFORE=2026-09-15       # transitive-resolution cut-off passed to npm --before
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

WASI_SDK_ROOT="$WASI_SDK"
ADAPTER_PATH="$ADAPTER"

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
  printf '  %-16s %s\n' "wasi-sdk" "$( [ -x "$WASI_SDK_ROOT/bin/clang" ] && "$WASI_SDK_ROOT/bin/clang" --version | head -1 || echo "ABSENT ($WASI_SDK_ROOT)")"
  printf '  %-16s %s\n' "wasi-adapter" "$( [ -f "$ADAPTER_PATH" ] && echo "$ADAPTER_PATH" || echo "ABSENT ($ADAPTER_PATH)")"
}

if [ "$CHECK_ONLY" = 1 ]; then verify; exit 0; fi

# --- guards ---------------------------------------------------------------------------------------------
[ "$(id -u)" -ne 0 ] || die "do not run this as root / via sudo — it installs only into your home directory"
for p in "$WASI_SDK_ROOT" "$ADAPTER_PATH" "$NPM_PREFIX"; do
  case "$p" in /*) ;; *) die "path '$p' must be absolute" ;; esac
  [ "$p" != "/" ] || die "refusing to use / as an install path"
done
case "$WASI_SDK_ROOT" in /opt/*|/usr/*) die "WASI_SDK=$WASI_SDK_ROOT is a system path; use a user-owned one (default $HOME/.local/wasi-sdk)";; esac
case "$ADAPTER_PATH"  in /opt/*|/usr/*) die "ADAPTER=$ADAPTER_PATH is a system path; use a user-owned one";; esac
case "$NPM_PREFIX"    in /opt|/opt/*|/usr|/usr/*) die "NPM_PREFIX=$NPM_PREFIX is a system path; use a user-owned one (default $HOME/.local)";; esac   # @security C4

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
  [ "$got" = "$want" ] || die "SHA-256 MISMATCH for $url
   expected $want
   got      $got
   (file left at $dest for inspection; nothing was installed)"
  ok "sha256 verified: $(basename "$url")"
}

OS="$(os_id)"; ARCH="$(arch_id)"
log "installing for $OS/$ARCH into \$HOME only (Ctrl-C to abort)"

# --- Rust (must pre-exist) + targets + pinned cargo tools -----------------------------------------------
have cargo || { [ -f "$HOME/.cargo/env" ] && source "$HOME/.cargo/env"; }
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
if have jco && [ "$(jco --version 2>/dev/null)" = "$JCO_VER" ] && [ "$(command -v jco)" = "$NPM_PREFIX/bin/jco" ]; then
  ok "jco $JCO_VER present in $NPM_PREFIX"
else
  # NPM AUDIT (fail closed): resolve the exact tree these pins produce into a temp lockfile (metadata
  # only, --ignore-scripts, nothing executed) and audit it BEFORE installing anything.
  # Known at pin time (2026-09-29): `decompress` (critical: GHSA-mp2f-45pm-3cg9, GHSA-h39j-r5qq-r9mm,
  # GHSA-jwp9-9v96-94mx — archive path traversal) arrives via componentize-js -> @bytecodealliance/weval,
  # which affects EVERY jco >= 1.18; there is no clean current version. weval fetches+extracts its binary
  # only for AOT (`--aot`) componentize, which these builds do not use. Accepting that is an operator
  # decision (@security 2026-09-29: CONDITIONAL PASS, C1-C4): set NPM_AUDIT_ACCEPT=GHSA-mp2f-45pm-3cg9 to proceed;
  # the acceptance is narrowed in code to exactly those three advisories on the decompress<-weval chain.
  audit_dir="$(mktemp -d)"
  ( cd "$audit_dir" && echo '{"name":"wasm-toolchain-audit","private":true}' > package.json \
      && npm install --package-lock-only --ignore-scripts --before="$NPM_BEFORE" --save-exact "${NPM_PKGS[@]}" >/dev/null ) \
    || { rm -rf "$audit_dir"; die "npm could not resolve the pinned set"; }
  # @security C1: an acceptance covers EXACTLY the three decompress advisories, reached ONLY through
  # decompress <- @bytecodealliance/weval. Any other critical finding (or decompress reached another way)
  # fails closed even when NPM_AUDIT_ACCEPT is set.
  if ( cd "$audit_dir" && npm audit --package-lock-only --audit-level=critical ); then
    ok "npm audit: no critical findings"
  elif [ "${NPM_AUDIT_ACCEPT:-}" = "GHSA-mp2f-45pm-3cg9" ] \
       && { ( cd "$audit_dir" && npm audit --package-lock-only --json 2>/dev/null > audit.json ) || true; } \
       && node -e '
      const A=new Set(["GHSA-mp2f-45pm-3cg9","GHSA-h39j-r5qq-r9mm","GHSA-jwp9-9v96-94mx"]);
      const CHAIN=new Set(["decompress","@bytecodealliance/weval","@bytecodealliance/componentize-js","@bytecodealliance/jco"]);
      let s=""; process.stdin.on("data",d=>s+=d).on("end",()=>{
        const v=(JSON.parse(s).vulnerabilities)||{}; const bad=[];
        for (const [name,e] of Object.entries(v)) {
          if (e.severity!=="critical") continue;
          if (!CHAIN.has(name)) { bad.push(name+": not on the accepted decompress<-weval chain"); continue; }
          for (const x of e.via||[]) {
            if (typeof x==="string") { if (!CHAIN.has(x)) bad.push(name+" via "+x); continue; }
            const id=((x.url||"").match(/GHSA-[a-z0-9-]+/)||[""])[0];
            if (name!=="decompress" || !A.has(id)) bad.push(name+": advisory "+(id||x.title||"?")+" not accepted");
          }
          if (name==="decompress") for (const eff of e.effects||[]) if (eff!=="@bytecodealliance/weval") bad.push("decompress also required by "+eff);
        }
        if (!v.decompress) bad.push("expected decompress finding absent - re-review the accepted set");
        if (bad.length) { console.error("  audit-accept REFUSED:\n   - "+bad.join("\n   - ")); process.exit(1); }
        console.error("  audit-accept: only the 3 accepted decompress advisories via @bytecodealliance/weval");
      });' < "$audit_dir/audit.json"; then   # file, not a pipe: npm audit exits non-zero on ANY finding and pipefail is on
    warn "npm audit: proceeding with the @security-accepted decompress advisories only (NPM_AUDIT_ACCEPT set; narrowed per C1)"
  else
    rm -rf "$audit_dir"
    die "npm audit found critical vulnerabilities in the pinned set (see above). Nothing installed.
   Review them (also: osv-scanner scan --lockfile <that package-lock.json>), then either bump the pins or
   accept explicitly with NPM_AUDIT_ACCEPT=GHSA-mp2f-45pm-3cg9."
  fi
  rm -rf "$audit_dir"
  # --ignore-scripts: the resolved tree (252 packages at pin time) has NO package with an install /
  # preinstall / postinstall script (package-lock `hasInstallScript` is absent everywhere); native parts
  # (rolldown, oxc-parser, wizer, jco-node-fs) ship as prebuilt per-platform optionalDependencies, which
  # npm selects without running scripts. So skipping scripts removes an execution vector and breaks nothing.
  # All three go in ONE command so they co-locate and resolve each other (preview2-shim is componentize-js's
  # runtime WASI dep; installed separately it is missing -> "Cannot find package @bytecodealliance/preview2-shim").
  log "npm install -g --prefix $NPM_PREFIX --ignore-scripts --before=$NPM_BEFORE ${NPM_PKGS[*]}"
  npm install -g --prefix "$NPM_PREFIX" --ignore-scripts --before="$NPM_BEFORE" "${NPM_PKGS[@]}"
  case ":$PATH:" in *":$NPM_PREFIX/bin:"*) ;; *) PATH="$NPM_PREFIX/bin:$PATH"; export PATH;; esac
  hash -r
  [ "$(jco --version 2>/dev/null)" = "$JCO_VER" ] || die "jco $JCO_VER not on PATH after install (expected $NPM_PREFIX/bin/jco)"
fi

# --- WASI reactor adapter (for the wasip1 + C/C++ component-new path) ---------------------------------
if [ -f "$ADAPTER_PATH" ] && [ "$(sha256_of "$ADAPTER_PATH")" = "$ADAPTER_SHA256" ]; then
  ok "wasi adapter present + digest matches"
else
  [ ! -f "$ADAPTER_PATH" ] || warn "existing $ADAPTER_PATH does not match the pinned digest — replacing it"
  log "downloading WASI reactor adapter ($WASMTIME_ADAPTER_VER)"
  tmp="$(mktemp -d)"
  fetch_verified "https://github.com/bytecodealliance/wasmtime/releases/download/$WASMTIME_ADAPTER_VER/wasi_snapshot_preview1.reactor.wasm" \
    "$tmp/adapter.wasm" "$ADAPTER_SHA256"
  wasm-tools validate "$tmp/adapter.wasm" || die "adapter failed wasm-tools validate (left in $tmp)"
  mkdir -p "$(dirname "$ADAPTER_PATH")"
  install -m 0644 "$tmp/adapter.wasm" "$ADAPTER_PATH"
  rm -rf "$tmp"
  ok "wasi adapter -> $ADAPTER_PATH (sha256 + wasm-tools validate passed)"
fi

# --- wasi-sdk (C/C++ guest) --------------------------------------------------------------------------
if [ ! -x "$WASI_SDK_ROOT/bin/clang" ]; then
  case "$OS" in
    darwin) sdk_asset="wasi-sdk-${WASI_SDK_VER}.0-${ARCH}-macos.tar.gz" ;;
    linux)  sdk_asset="wasi-sdk-${WASI_SDK_VER}.0-${ARCH}-linux.tar.gz" ;;
    *) die "unsupported OS '$OS' for auto wasi-sdk install — see https://github.com/WebAssembly/wasi-sdk/releases" ;;
  esac
  want="$(wasi_sdk_sha256 "$sdk_asset")"
  [ -n "$want" ] || die "no pinned digest for $sdk_asset ($OS/$ARCH) — install wasi-sdk $WASI_SDK_VER manually and set WASI_SDK"
  tmp="$(mktemp -d)"
  fetch_verified "https://github.com/WebAssembly/wasi-sdk/releases/download/wasi-sdk-${WASI_SDK_VER}/${sdk_asset}" "$tmp/sdk.tar.gz" "$want"
  mkdir -p "$tmp/x"
  tar --no-same-owner -xzf "$tmp/sdk.tar.gz" -C "$tmp/x"
  src="$(find "$tmp/x" -mindepth 1 -maxdepth 1 -type d -name 'wasi-sdk-*' | head -1)"
  # Never copy from an empty/nonexistent source (an empty $src would make the copy read from "/").
  [ -n "$src" ] && [ -d "$src" ] && [ -x "$src/bin/clang" ] || die "wasi-sdk archive did not contain the expected wasi-sdk-*/bin/clang (left in $tmp)"
  mkdir -p "$WASI_SDK_ROOT"
  cp -R "$src"/. "$WASI_SDK_ROOT"/
  rm -rf "$tmp"
  ok "wasi-sdk -> $WASI_SDK_ROOT"
else ok "wasi-sdk present"; fi

echo; verify
echo
ok "toolchain ready. Next: bash wasm/scripts/run-all.sh   (or build-{rust,ccpp,endojs}.sh individually)"
echo "   export WASI_SDK=$WASI_SDK_ROOT ADAPTER=$ADAPTER_PATH NPM_PREFIX=$NPM_PREFIX   # if you used non-default paths"
