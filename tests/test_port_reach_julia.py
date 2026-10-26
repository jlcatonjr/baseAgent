"""Julia port: reach bounds (KF-01) and opt-in neighbour facets (since 1.1).

Runs `ports/julia/test/reach_facets.jl`, which asserts every refusal (perception and move-option radius
caps, move_to! reach/occupancy/malformed/off-grid, Sugarscape and DGA ray-only moves), the permitted paths,
the facet allowlist, `tally`, and the one-time deprecation warning of the object default. Skipped when
`julia` is not installed.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JULIA_DIR = ROOT / "ports" / "julia"
SCRIPT = JULIA_DIR / "test" / "reach_facets.jl"


def test_julia_reach_and_facets() -> None:
    julia = shutil.which("julia")
    if julia is None:
        pytest.skip("julia is not installed")
    proc = subprocess.run(
        [julia, f"--project={JULIA_DIR}", str(SCRIPT)],
        cwd=ROOT, capture_output=True, text=True, timeout=600,
    )
    assert proc.returncode == 0, proc.stdout[-4000:] + proc.stderr[-4000:]
    assert "reach + facets (Julia port)" in proc.stdout
