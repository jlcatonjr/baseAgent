"""C++ port: the spatial views' reach is fixed at mint (KF-01, since 1.1).

Compiles `ports/cpp/tests/reach_check.cpp` with clang++ (skipped when clang++ is absent) and asserts every refusal
and permitted path it exercises: `Grid::place`/`move` (validated, wrapped, refused off a bounded grid), `LocaleView`
(perception capped at the minted radius, move options up to max(radius, move_radius), `move_to` only to the current
cell or an empty cell within `move_radius`, `frac_at` only within `move_radius`), Sugarscape's `SugarView::move_to`
(N/S/E/W rays within vision) and DGA's `view_move` (the same rays; bounded, no wrap, on --split). Refusals throw
`std::out_of_range` (reach / off-grid) or `std::invalid_argument` (occupied) and leave the state unchanged.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / "ports" / "cpp" / "tests" / "reach_check.cpp"

EXPECTED = {
    "view_radii": True,
    "neighbour_cells_default": "ok",
    "neighbour_cells_at_radius": "ok",
    "neighbour_cells_wider": "out_of_range",
    "empty_cells_default": "ok",
    "empty_cells_move_radius": "ok",
    "empty_cells_wider": "out_of_range",
    "frac_at_within": "ok",
    "frac_at_beyond": "out_of_range",
    "move_to_here": "ok",
    "move_to_occupied": "invalid_argument",
    "occupied_unchanged": True,
    "move_to_beyond": "out_of_range",
    "beyond_unchanged": True,
    "move_to_within": "ok",
    "within_moved": True,
    "move_to_wrapped_within": "ok",
    "wrapped_moved": True,
    "move_to_wrapped_beyond": "out_of_range",
    "move_radius_default": True,
    "move_radius_zero": "out_of_range",
    "place_occupied": "invalid_argument",
    "vn_move_diagonal_beyond": "out_of_range",
    "vn_move_within": "ok",
    "bounded_place_off": "out_of_range",
    "bounded_place_negative": "out_of_range",
    "bounded_place_on": "ok",
    "bounded_grid_move_off": "out_of_range",
    "bounded_unchanged": True,
    "bounded_view_move_off": "out_of_range",
    "bounded_frac_off": "out_of_range",
    "bounded_view_move_on": "ok",
    "sug_move_here": "ok",
    "sug_move_diagonal": "out_of_range",
    "sug_move_beyond": "out_of_range",
    "sug_move_occupied": "invalid_argument",
    "sug_unchanged": True,
    "sug_move_ray": "ok",
    "sug_moved": True,
    "sug_move_wrapped_ray": "ok",
    "sug_wrapped_moved": True,
    "dga_move_occupied": "invalid_argument",
    "dga_move_diagonal": "out_of_range",
    "dga_move_beyond": "out_of_range",
    "dga_split_off_map": "out_of_range",
    "dga_split_off_map_unchanged": True,
    "dga_split_no_wrap": "out_of_range",
    "dga_unchanged": True,
    "dga_split_ray": "ok",
    "dga_split_moved": True,
    "dga_torus_wrapped_ray": "ok",
    "dga_torus_moved": True,
}


@pytest.fixture(scope="module")
def results(tmp_path_factory) -> dict:
    cxx = shutil.which("clang++")
    if cxx is None:
        pytest.skip("clang++ not available")
    exe = tmp_path_factory.mktemp("reach_cpp") / "reach_check"
    subprocess.run([cxx, "-std=c++17", "-O0", "-I", str(ROOT / "ports" / "cpp" / "include"), str(DRIVER),
                    "-o", str(exe)], check=True, capture_output=True, text=True, timeout=300)
    proc = subprocess.run([str(exe)], check=True, capture_output=True, text=True, timeout=60)
    return json.loads(proc.stdout.strip().splitlines()[-1])


def test_driver_reports_every_case(results):
    assert set(results) == set(EXPECTED)


@pytest.mark.parametrize("case", sorted(EXPECTED))
def test_reach_case(results, case):
    assert results[case] == EXPECTED[case], f"{case}: got {results[case]!r}, expected {EXPECTED[case]!r}"
