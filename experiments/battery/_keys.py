"""Shared OpenRouter key resolution for the battery runners (run_inloop.py, run_battery.py).

The key is only ever READ here — never written, never echoed (errors omit the value). This is the single
source of the --key-file precedence + fail-closed permission guard, so the two standalone runners cannot
drift (CH-05/CH-08).
"""
import os
import sys


def resolve_key(key_file):
    """An explicit `key_file` (fail-closed if group/other-readable) overrides the registered
    OPENROUTER_API_KEY env. Returns the key string, or None when neither is available."""
    if key_file:
        try:
            mode = os.stat(key_file).st_mode
        except OSError as e:
            print(f"ABORT: --key-file not readable: {e.strerror}", file=sys.stderr)
            sys.exit(2)
        if mode & 0o077:
            print("ABORT: --key-file is group/other-accessible; run: chmod 600 <file>", file=sys.stderr)
            sys.exit(2)
        with open(key_file) as f:
            return f.read().strip()
    return os.environ.get("OPENROUTER_API_KEY")
