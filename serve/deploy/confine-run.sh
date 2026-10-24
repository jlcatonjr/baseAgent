#!/usr/bin/env bash
# serve/deploy/confine-run.sh — a compatibility entry point only. The launcher is agentteams' emission at
# sandbox/confine-run.sh (the one copy; agentteams owns templates/universal/sandbox/confine-run.sh). Every argument
# is passed through unchanged. A wrapper rather than a symlink, so Windows checkouts keep working. Pinned by
# tests/test_confine_run_parity.py.
exec bash "$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/sandbox/confine-run.sh" "$@"
