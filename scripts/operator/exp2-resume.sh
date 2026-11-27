#!/bin/bash -p
# OPERATOR-ONLY: resume an Experiment 2 paid run paused by exp2-pause.sh (E2-15; the operator, 27 Nov 2026).
#
# What it does. It first checks that the new network reaches the provider: one unauthenticated GET of OpenRouter's
# public endpoint list for the pinned model, https://openrouter.ai/api/v1/models/<slug>/endpoints (the snapshot drift
# check's fetch: no key, no spend). The slug is the configuration's `llm.model.slug`, read from this checkout's
# Projects/AgenticCapital/experiment2/config/<EXP2_CONFIG or experiment2_v0.json>. Until the GET succeeds (HTTP 200
# and a JSON object), it waits 10 s and tries again; Ctrl-C stops it, and PAUSE stays. Only after a success does it
# remove PAUSE. The runner sees that within about a second and its runs go on from exactly where they waited.
#
# Usage (from your own terminal, never an agent session):
#   [EXP2_CONFIG=experiment2_vNN.json] /bin/bash -p scripts/operator/exp2-resume.sh <journals folder>
#   <journals folder> is the run's own, as for exp2-pause.sh; any other folder is refused.
#   EXP2_PYTHON: the interpreter that reads the configuration and makes the GET (default: python3 on your PATH),
#   run with -I.
#
# Security. It sends no Authorization header and reads no key: it never opens .env. The GET is https to
# openrouter.ai only, with no redirects, a 20 s timeout and a size cap; the response is parsed as JSON and nothing of it
# is written. It writes nothing; it removes only PAUSE.
[[ $- == *p* ]] || { printf 'STOP: run it as /bin/bash -p <path>\n' >&2; exit 1; }
set -euo pipefail
die() { printf 'STOP: %s\n' "$*" >&2; exit 1; }
[[ -z "${CLAUDECODE:-}${CLAUDE_CODE_ENTRYPOINT:-}${CODEX_SANDBOX:-}" ]] || die "run this in your own terminal, not an agent session"
[[ -t 0 && -t 1 ]] || die "run this from a terminal (stdin and stdout)"

PY="${EXP2_PYTHON:-$(command -v python3 || true)}"
[[ -n "$PY" ]] || die "no python3 (set EXP2_PYTHON to the absolute path of an interpreter)"
[[ "$PY" == /* ]] || die "EXP2_PYTHON must be an absolute path, not '${PY}'"
[[ -x "$PY" ]] || die "$PY is not executable"
export PATH=/usr/bin:/bin:/usr/sbin:/sbin

[[ $# -eq 1 ]] || die "usage: /bin/bash -p $0 <journals folder>"
ARG="$1"
[[ -n "$ARG" ]] || die "the journals folder is empty"
[[ ! -L "$ARG" ]] || die "$ARG is a symlink, not a run's journals folder"
[[ -d "$ARG" ]] || die "$ARG is not a directory"
JD="$(cd "$ARG" && pwd -P)" || die "cannot resolve $ARG"
[[ "$JD" =~ /tmp/(exp2-planning-pilot|exp2-confirmatory)/journals/[0-9a-f]{12}$ ]] \
  || die "$JD is not a run's journals folder (.../tmp/exp2-planning-pilot/journals/<12 hex> or .../tmp/exp2-confirmatory/journals/<12 hex>)"

FLAG="$JD/PAUSE"
[[ ! -L "$FLAG" ]] || die "$FLAG is a symlink; remove it by hand and look into how it got there"
[[ -e "$FLAG" ]] || die "there is no PAUSE in $JD: the run is not paused"
[[ -f "$FLAG" ]] || die "$FLAG is not a regular file; remove it by hand"

CFG_NAME="${EXP2_CONFIG:-experiment2_v0.json}"
[[ "$CFG_NAME" =~ ^experiment2_v[A-Za-z0-9_.-]*\.json$ && "$CFG_NAME" != *..* ]] \
  || die "EXP2_CONFIG must name a configuration file in config/ (experiment2_vNN.json), not '${CFG_NAME}'"
REPO="$(cd "$(/usr/bin/dirname "$0")/../.." && pwd -P)" || die "cannot resolve the repository root"
CFG="$REPO/Projects/AgenticCapital/experiment2/config/$CFG_NAME"
[[ -f "$CFG" ]] || die "no configuration at $CFG"
SLUG="$("$PY" -I -c '
import json, re, sys
slug = json.load(open(sys.argv[1]))["llm"]["model"]["slug"]
if not (isinstance(slug, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._:-]*", slug)
        and ".." not in slug):
    sys.exit("not a model slug: %r" % (slug,))
print(slug)
' "$CFG")" || die "cannot read llm.model.slug from $CFG"
URL="https://openrouter.ai/api/v1/models/${SLUG}/endpoints"
echo "== resume $JD"
echo "   check: one unauthenticated GET of $URL (no key), retried every 10 s until it succeeds; Ctrl-C keeps PAUSE"

trap 'printf "\ninterrupted: PAUSE stays in place; the run stays paused\n"; exit 130' INT
n=1
until "$PY" -I -c '
import json, sys, urllib.error, urllib.parse, urllib.request
url = sys.argv[1]
parts = urllib.parse.urlsplit(url)
if parts.scheme != "https" or parts.hostname != "openrouter.ai":
    sys.exit("only https://openrouter.ai is fetched")
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.URLError("HTTP %s redirect refused" % code)
opener = urllib.request.build_opener(NoRedirect())
req = urllib.request.Request(url, method="GET", headers={"Accept": "application/json",
                                                         "User-Agent": "baseAgent-exp2-resume/1"})
try:
    with opener.open(req, timeout=20) as r:
        if r.status != 200:
            sys.exit("HTTP %s" % r.status)
        raw = r.read(4_000_001)
except urllib.error.HTTPError as e:
    sys.exit("HTTP %s" % e.code)
except (urllib.error.URLError, OSError, ValueError) as e:
    sys.exit("fetch failed: %s" % type(e).__name__)
if len(raw) > 4_000_000:
    sys.exit("the response exceeds the size cap")
try:
    d = json.loads(raw.decode("utf-8"))
except (UnicodeDecodeError, ValueError):
    sys.exit("the response is not JSON")
if not isinstance(d, dict):
    sys.exit("the response is not a JSON object")
eps = (d.get("data") or {}).get("endpoints") if isinstance(d.get("data"), dict) else None
print("ok: HTTP 200" + ("; %d endpoint(s) listed" % len(eps) if isinstance(eps, list) else ""))
' "$URL"; do
  printf 'attempt %d failed; trying again in 10 s (Ctrl-C to stop; PAUSE stays)\n' "$n"
  n=$((n + 1))
  /bin/sleep 10
done
trap - INT
/bin/rm -f -- "$FLAG" || die "cannot remove $FLAG"
printf 'PAUSE removed from %s: the run resumes within about a second\n' "$JD"
