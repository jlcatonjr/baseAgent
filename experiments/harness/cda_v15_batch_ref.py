"""The Python reference for the v15 port conformance protocol (conformance/PROTOCOL.md): baseagent.markets.cda.v15
behind the batch interface every port implements. Used to test the conformance harness itself."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from baseagent.markets.cda import v15  # noqa: E402

_ENC = json.JSONEncoder(sort_keys=True, separators=(",", ":"))


def main():
    try:
        code = json.loads(sys.stdin.readline())
        for line in sys.stdin:
            if not line.strip():
                continue
            world, arm, Q, seed, g = line.split()
            ev = v15.run(world, arm, None if Q == "none" else int(Q), int(seed), int(g))
            print(v15.canonical_sha(ev), v15.recorded_sha(ev, code), len(ev), flush=True)
    except Exception as e:                              # noqa: BLE001  (the protocol's error line)
        print(f"ERROR {type(e).__name__}: {e}", flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
