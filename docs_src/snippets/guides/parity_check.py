"""Regression identity under stated argv: compare runs with the timing fields removed."""
import hashlib
import json
import subprocess
import sys

from viz.make_samples import SAMPLES, make_schelling

TIMING = {"dt_us", "total_us"}


def stream_digest(*argv: str) -> str:
    """Run viz/stream_model.py with `argv`; hash its NDJSON with the timing fields removed."""
    out = subprocess.run([sys.executable, "viz/stream_model.py", *argv], check=True,
                         capture_output=True, text=True).stdout
    frames = [{k: v for k, v in json.loads(line).items() if k not in TIMING} for line in out.splitlines()]
    return hashlib.sha256(json.dumps(frames).encode()).hexdigest()[:12]


# The digests themselves depend on the Python minor version (3.12's sum() over floats is compensated), so compare
# two runs on the same interpreter and print the verdict, not the digest.
for seed in ("1", "7"):
    argv = ("schelling", "--stream", "--seed", seed, "--steps", "80")
    print(" ".join(argv), "identical:", stream_digest(*argv) == stream_digest(*argv))

# A committed sample regenerates byte for byte (seed 42, 40 ticks: make_schelling's defaults).
committed = (SAMPLES / "python-schelling.trace.json").read_text()
print("python-schelling.trace.json identical:", make_schelling().to_json() == committed)
