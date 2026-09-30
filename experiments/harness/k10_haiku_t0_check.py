#!/usr/bin/env python3
"""K10 step 5 / K2 step 10: live check of claude-haiku-4.5's t0 variant (R20: temperature 0 sent alone on
amazon-bedrock/global; top_p takes Bedrock's documented default).

LIFECYCLE: one-shot. It reuses the audited K2 preflight machinery (`k2_preflight.py`: manifest check, formula cap
enforced before every call, `.env` key via `_live_spend.read_env_key` passed as `key=`, parsed-meta-only evidence
opened exclusively) with condition "t0", only the haiku entry, and its own evidence names. Dry run by default;
`--live` spends, only after its own `@security` clearance.
"""
import sys

import k2_preflight as K

K.CONDITION = "t0"
K.EVIDENCE_NAME = f"k10_haiku_t0_{K.DATE}"

if __name__ == "__main__":
    argv = sys.argv[1:]
    if "--only" not in argv:
        argv += ["--only", "claude-haiku-4.5"]
    sys.exit(K.main(argv))
