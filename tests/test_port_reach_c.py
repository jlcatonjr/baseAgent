"""The C port's reach bound (since 1.1, ABM audit KF-01): every agent-reachable move and frac_at in
ports/c/{schelling,sugarscape,dga}.c refuses out-of-reach (-1), occupied (-2) and off-grid/malformed (-3) targets,
changes nothing on a refusal, and accepts the model's own candidate cells.

Compiles ports/c/tests/reach_check.c once per model with clang and checks its one-line JSON report. Skipped when
clang is absent. This tests the C port's API contract only: raw C handles are forgeable, so it is not a
confinement test (the runtime backstop is Layer C)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
C_DIR = REPO / "ports" / "c"
CLANG = shutil.which("clang")

pytestmark = pytest.mark.skipif(CLANG is None, reason="clang not installed")

OK, FAR, OCCUPIED, MALFORMED = 0, -1, -2, -3

EXPECTED = {
    1: ("schelling", {
        "stay_current_cell": OK,
        "move_empty_within_radius": OK,
        "move_diagonal_within": OK,
        "move_wrapped_edge": OK,
        "refuse_far": FAR,
        "refuse_far_diagonal": FAR,
        "refuse_occupied": OCCUPIED,
        "wrap_out_of_range_to_far": FAR,
        "refuse_extreme_coords": FAR,
        "frac_current_cell": OK,
        "frac_within_radius": OK,
        "frac_wrapped_within": OK,
        "refuse_frac_far": FAR,
        "refuse_frac_far_wrapped": FAR,
        "refuse_malformed_null_move": MALFORMED,
        "refuse_malformed_null_frac": MALFORMED,
        "refuse_malformed_degenerate_grid": MALFORMED,
    }),
    2: ("sugarscape", {
        "stay_current_cell": OK,
        "move_ray_east": OK,
        "move_ray_north": OK,
        "move_wrapped_ray_west": OK,
        "refuse_beyond_vision": FAR,
        "refuse_off_ray": FAR,
        "refuse_occupied": OCCUPIED,
        "wrap_out_of_range_far": FAR,
        "refuse_extreme_coords": FAR,
        "refuse_malformed_null": MALFORMED,
        "refuse_malformed_degenerate_grid": MALFORMED,
    }),
    3: ("dga", {
        "torus_stay_current_cell": OK,
        "torus_move_ray_east": OK,
        "torus_move_wrapped_ray_west": OK,
        "torus_refuse_beyond_vision": FAR,
        "torus_refuse_off_ray": FAR,
        "torus_refuse_occupied": OCCUPIED,
        "torus_refuse_extreme_coords": FAR,
        "refuse_malformed_null": MALFORMED,
        "split_move_ray_east": OK,
        "split_stay_current_cell": OK,
        "split_refuse_off_grid_west": MALFORMED,
        "split_refuse_off_grid_far": MALFORMED,
        "split_refuse_off_grid_south": MALFORMED,
        "split_refuse_off_grid_east": MALFORMED,
        "split_refuse_extreme_coords": MALFORMED,
        "split_refuse_wrap_distance": FAR,
    }),
}


def _run_driver(model_id: int, tmp_path: Path) -> dict:
    exe = tmp_path / f"reach_check_{model_id}"
    build = subprocess.run(
        # -D_DEFAULT_SOURCE: glibc hides clock_gettime/CLOCK_MONOTONIC under strict -std=c11 (macOS does not); the
        # in-guest C builds pass the same macro (wasm/scripts/build-inguest-c.sh)
        [CLANG, "-std=c11", "-D_DEFAULT_SOURCE", "-O2", f"-I{C_DIR}", f"-DREACH_MODEL={model_id}",
         str(C_DIR / "tests" / "reach_check.c"), str(C_DIR / "core" / "ba_core.c"),
         str(C_DIR / "core" / "ba_trace.c"), "-lm", "-o", str(exe)],
        capture_output=True, text=True, timeout=120)
    assert build.returncode == 0, build.stderr
    run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60, cwd=tmp_path)
    lines = run.stdout.strip().splitlines()
    assert len(lines) == 1, run.stdout
    return {"rc": run.returncode, **json.loads(lines[0])}


@pytest.mark.parametrize("model_id", sorted(EXPECTED))
def test_c_port_reach_bound(model_id, tmp_path):
    name, expected = EXPECTED[model_id]
    report = _run_driver(model_id, tmp_path)
    assert report["model"] == name
    got = {c["name"]: c for c in report["cases"]}
    assert set(got) == set(expected), "driver cases differ from the expected set"
    for case, code in expected.items():
        assert got[case]["got"] == code, f"{name}:{case}: expected {code}, got {got[case]['got']}"
        assert got[case]["state_ok"], f"{name}:{case}: grid or position wrong after the call"
    assert report["pass"] is True and report["rc"] == 0
