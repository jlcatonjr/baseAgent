#!/usr/bin/env bash
# install-julia.sh -- enable a PERSISTENT Julia toolchain for the baseAgent Julia port (the DGA and the
# single-good models). Run it yourself in a normal (UNSANDBOXED) shell -- the agent's build sandbox can
# only write to the repo / $TMPDIR / a few ~/.claude paths, not ~/.juliaup or /usr/local, so a durable
# install must be done here.
#
#   bash ports/julia/install-julia.sh           # install (idempotent; skips if julia already works)
#   bash ports/julia/install-julia.sh --check    # only verify + print version, install nothing
#
# Strategy: prefer juliaup (the official installer/version-manager); fall back to a pinned tarball into
# ~/.local/opt/julia with a symlink on PATH. macOS (arm64/x86_64) and Linux (x86_64/aarch64) supported.
set -euo pipefail

CHECK_ONLY=0
[ "${1:-}" = "--check" ] && CHECK_ONLY=1
say() { printf '==> %s\n' "$*"; }

if command -v julia >/dev/null 2>&1; then
  say "julia already on PATH: $(julia --version)"
  exit 0
fi
if [ "$CHECK_ONLY" = 1 ]; then say "julia: NOT FOUND on PATH"; exit 1; fi

# ---- Preferred: juliaup (official) -----------------------------------------------------------------
say "installing via juliaup (official installer)..."
if curl -fsSL https://install.julialang.org | sh -s -- --yes --default-channel release; then
  for d in "$HOME/.juliaup/bin" "$HOME/.local/bin"; do
    [ -d "$d" ] && export PATH="$d:$PATH"
  done
  if command -v julia >/dev/null 2>&1; then
    say "installed: $(julia --version)"
    say "open a NEW shell (or 'source' your ~/.zshrc / ~/.bashrc) so 'julia' is on PATH permanently."
    exit 0
  fi
  say "juliaup ran but 'julia' is not on PATH yet -- falling back to a pinned tarball."
else
  say "juliaup install did not complete -- falling back to a pinned tarball."
fi

# ---- Fallback: pinned tarball ----------------------------------------------------------------------
OS="$(uname -s)"
ARCH="$(uname -m)"
case "$OS" in
  Darwin) J_OS=mac ;;
  Linux)  J_OS=linux ;;
  *) echo "unsupported OS: $OS" >&2; exit 2 ;;
esac
case "$ARCH" in
  arm64|aarch64) J_ARCH=aarch64 ;;
  x86_64|amd64)  J_ARCH=x86_64 ;;
  *) echo "unsupported arch: $ARCH" >&2; exit 2 ;;
esac

say "resolving latest stable Julia for ${J_OS}/${J_ARCH} ..."
META="$(curl -fsSL https://julialang-s3.julialang.org/bin/versions.json)"
read -r VER URL < <(printf '%s' "$META" | J_OS="$J_OS" J_ARCH="$J_ARCH" python3 -c '
import sys, json, re, os
d = json.load(sys.stdin)
want_os, want_arch = os.environ["J_OS"], os.environ["J_ARCH"]
key = lambda v: [int(x) for x in re.findall(r"\d+", v)[:3]]
c = []
for v, info in d.items():
    if not info.get("stable"):
        continue
    for f in info.get("files", []):
        if f.get("os") == want_os and f.get("arch") == want_arch and f.get("url", "").endswith(".tar.gz"):
            c.append((v, f["url"]))
            break
c.sort(key=lambda t: key(t[0]))
if not c:
    sys.exit("no matching Julia build for %s/%s" % (want_os, want_arch))
print(c[-1][0], c[-1][1])
')
say "latest stable: ${VER}"

PREFIX="$HOME/.local/opt/julia-${VER}"
mkdir -p "$PREFIX" "$HOME/.local/bin"
say "downloading ${URL}"
curl -fsSL "$URL" -o "/tmp/julia-${VER}.tar.gz"
tar -xzf "/tmp/julia-${VER}.tar.gz" -C "$PREFIX" --strip-components=1
ln -sf "$PREFIX/bin/julia" "$HOME/.local/bin/julia"
export PATH="$HOME/.local/bin:$PATH"

say "installed: $("$HOME/.local/bin/julia" --version)"
case ":$PATH:" in
  *":$HOME/.local/bin:"*) : ;;
  *) say "add ~/.local/bin to PATH permanently, e.g.:  echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> ~/.zshrc" ;;
esac
