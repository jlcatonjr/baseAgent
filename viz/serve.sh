#!/usr/bin/env bash
# serve.sh — launch the baseAgent viz backend (viz/live-server.mjs) and open the viewer in a browser.
#
# The backend serves the static viz AND runs the native model implementations LIVE as OS processes so
# their per-implementation speed is comparable in the Viewer. It binds to loopback (127.0.0.1) only and
# spawns unsandboxed native processes — run it on a trusted machine, for local development.
#
#   ./viz/serve.sh              # start on :8777 and open http://localhost:8777/viz/
#   ./viz/serve.sh 9001         # use a different port
#   ./viz/serve.sh --no-open    # start the server but don't open a browser
#
# Stop it with Ctrl-C.
set -euo pipefail

# Resolve the repo root from this script's location, so it runs from anywhere.
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$HERE/.." && pwd)"

PORT=8777
OPEN=1
for arg in "$@"; do
  case "$arg" in
    --no-open) OPEN=0 ;;
    ''|*[!0-9]*) echo "usage: $0 [PORT] [--no-open]" >&2; exit 2 ;;
    *) PORT="$arg" ;;
  esac
done

command -v node >/dev/null 2>&1 || { echo "error: 'node' not found on PATH — install Node.js first." >&2; exit 1; }

URL="http://localhost:${PORT}/viz/"

# Warn (don't fail) if native binaries aren't built yet — the columns for those languages will error
# until you build them; endo.js / Python still work.
[ -x "$REPO_ROOT/ports/c/build/dga" ]            || echo "note: C binaries not built — see ports/c/run.sh (and build dga/axtell_firms)."
[ -x "$REPO_ROOT/ports/cpp/build/dga" ]          || echo "note: C++ binaries not built — compile ports/cpp/src/*.cpp into ports/cpp/build/."
[ -x "$REPO_ROOT/ports/rust/target/release/dga" ]|| echo "note: Rust binaries not built — run: (cd ports/rust && cargo build --release)."
command -v julia  >/dev/null 2>&1 || echo "note: 'julia' not on PATH — the Julia columns will error until it is installed."
command -v python3>/dev/null 2>&1 || echo "note: 'python3' not on PATH — the Python columns will error until it is installed."

# Start the server (foreground child), track it, and stop it cleanly on Ctrl-C / exit.
echo "starting baseAgent live server on ${URL} …"
node "$REPO_ROOT/viz/live-server.mjs" "$PORT" &
SERVER_PID=$!
cleanup() { kill "$SERVER_PID" 2>/dev/null || true; }
trap cleanup INT TERM EXIT

# Wait for the port to accept connections (up to ~5s), then open the browser.
for _ in $(seq 1 50); do
  if curl -s -o /dev/null "http://127.0.0.1:${PORT}/viz/index.html" 2>/dev/null; then break; fi
  # if the server died during startup, surface it
  kill -0 "$SERVER_PID" 2>/dev/null || { echo "error: server exited during startup." >&2; exit 1; }
  sleep 0.1
done

if [ "$OPEN" -eq 1 ]; then
  if command -v open >/dev/null 2>&1; then open "$URL"            # macOS
  elif command -v xdg-open >/dev/null 2>&1; then xdg-open "$URL"  # Linux
  elif command -v powershell.exe >/dev/null 2>&1; then powershell.exe -NoProfile Start "$URL"  # WSL
  else echo "open your browser to: $URL"; fi
else
  echo "open your browser to: $URL"
fi

echo "serving — press Ctrl-C to stop."
wait "$SERVER_PID"
