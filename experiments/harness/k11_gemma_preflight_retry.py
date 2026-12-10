#!/usr/bin/env python3
"""K11 (R23): RETRY of the conformance preflight (the first run, k11_gemma_preflight_2026-09-30.*, got HTTP 429 on every attempt) for gemma-3-27b-it @ deepinfra/fp8, the fourth open-weights model.

LIFECYCLE: one-shot. It reuses the audited K2 preflight machinery (`k2_preflight.py`: pinned manifest check, formula
cap enforced before every call, `.env` key via `_live_spend.read_env_key` passed as `key=`, parsed-meta-only
evidence opened exclusively) with condition "core", only the gemma entry, and its own evidence names. The strings
table's reasoning-token column is the no-reasoning check (the qwen3-14b lesson, R19). Dry run by default; `--live`
spends, only after its own `@security` clearance.
"""
import sys

import k2_preflight as K

K.CONDITION = "core"
K.EVIDENCE_NAME = f"k11_gemma_preflight_retry_{K.DATE}"

if __name__ == "__main__":
    argv = sys.argv[1:]
    if "--only" not in argv:
        argv += ["--only", "gemma-3-27b-it"]
    sys.exit(K.main(argv))
