"""Rust port reach bound (KF-01 follow-up): run the crate's unit tests for every refusal and permitted path.

The tests live in ports/rust/src/space.rs, src/models/sugarscape.rs and src/models/dga.rs. Skipped when cargo is
not installed.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

MANIFEST = Path(__file__).resolve().parents[1] / "ports" / "rust" / "Cargo.toml"


def test_rust_port_reach_unit_tests_pass() -> None:
    cargo = shutil.which("cargo")
    if cargo is None:
        pytest.skip("cargo not installed")
    proc = subprocess.run(
        [cargo, "test", "--release", "--offline", "--manifest-path", str(MANIFEST)],
        capture_output=True,
        text=True,
        timeout=900,
    )
    out = proc.stdout + proc.stderr
    assert proc.returncode == 0, out[-4000:]
    # The reach tests must actually have run (not filtered or compiled out).
    for name in (
        "space::tests::move_to_out_of_reach_refused",
        "space::tests::move_to_occupied_refused",
        "space::tests::move_to_off_bounded_grid_refused",
        "space::tests::frac_at_out_of_reach_and_off_grid_refused",
        "models::sugarscape::tests::off_ray_or_beyond_vision_refused",
        "models::dga::tests::relocate_bounded_split_refuses_off_map_no_wrap",
    ):
        assert f"test {name} ... ok" in out, name
