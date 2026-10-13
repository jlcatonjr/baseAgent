"""diff_stream.py: compare the C port's full event stream for one run with the Python reference's (debugging aid).

Lifecycle: a debugging aid, kept (for localizing a future mismatch to its first differing event); not part of
conformance (the conformance check is experiments/harness/cda_v15_port_conformance.py plus check_rng_vectors.py).

    python3 ports/c/cda_v15/diff_stream.py WORLD ARM Q SEED GRID_STEP

Runs `cda_v15 stream ...` and `baseagent.markets.cda.v15.run(...)`, encodes the reference canonically (sorted keys,
`,` `:` separators, start.code = null) and reports the first differing event, or IDENTICAL.
"""
import json
import os
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, REPO)
from baseagent.markets.cda import v15  # noqa: E402

_ENC = json.JSONEncoder(sort_keys=True, separators=(",", ":"))


def main(argv):
    world, arm, Q, seed, g = argv
    ref = v15.run(world, arm, None if Q == "none" else int(Q), int(seed), int(g))
    ref_text = _ENC.encode(ref)
    port_text = subprocess.run([os.path.join(REPO, "ports/c/cda_v15/build/cda_v15"), "stream", *argv],
                               capture_output=True, text=True, check=True).stdout.strip()
    if port_text == ref_text:
        print(f"IDENTICAL ({len(ref)} events)")
        return 0
    try:
        port = json.loads(port_text)
    except ValueError as e:
        print(f"port output is not JSON: {e}")
        return 1
    for i, (a, b) in enumerate(zip(ref, port)):
        ea, eb = _ENC.encode(a), _ENC.encode(b)
        if ea != eb:
            print(f"first difference at event {i}\n  python: {ea}\n  port:   {eb}")
            return 1
    print(f"length differs: python {len(ref)}, port {len(port)} (or text-only difference)")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
