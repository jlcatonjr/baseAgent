"""T0-5: the integration graph as a regression check.

The integration matrix (the integration review's data, drawn as I1) rates how deeply Experiment 1 uses each baseAgent
component: 3 native, 2 adapted, 1 parallel, 0 unused, -1 hosted. This test fails when
  - a component's depth falls below the baseline reviewed on 2026-10-12, or
  - a plan item marked done in the plan's data/item-status.json promised a depth ("-> native" etc. in items.json) that
    the matrix does not show.
Raising a depth means re-reviewing the row, with evidence, in the matrix; the test then holds the new level too only
once the baseline below is raised in the same change."""
import json
import pathlib
import re

import pytest

REPO = pathlib.Path(__file__).resolve().parents[3]
MATRIX = REPO / "Projects/AgenticCapital/integration/baseagent-integration-review-2026-10-12/data/integration-matrix.json"
PLAN = REPO / "Projects/AgenticCapital/integration/baseagent-integration-plan-2026-10-12/data"
# The integration data is private (collaborator correspondence) and is not in the public repository.
pytestmark = pytest.mark.skipif(not MATRIX.exists(), reason="private integration data not present in this checkout")
DEPTH = {"native": 3, "adapted": 2, "parallel": 1, "unused": 0, "hosted": -1}
# Reviewed 2026-10-12 at harness-a12-v5 (integration review; I1-integration-now).
BASELINE = {"C-01": 3, "C-02": 3, "C-03": 2, "C-04": 2, "C-05": 3, "C-06": 1, "C-07": 3, "C-08": 2, "C-09": 2,
            "C-10": 3, "C-11": -1, "C-12": 1, "C-13": 1, "C-14": 1, "C-15": 0, "C-16": 0, "C-17": 0, "C-18": 1,
            "C-19": 1, "C-20": 2}


def _depths():
    """The current rating: a row re-rated after the review carries `depth_now` (its `depth` stays as reviewed)."""
    return {r["id"]: r.get("depth_now", r["depth"]) for r in json.loads(MATRIX.read_text())["rows"]}


def test_every_component_is_rated():
    assert set(_depths()) == set(BASELINE)


def test_no_depth_falls_below_the_baseline():
    d = _depths()
    fallen = {c: (BASELINE[c], d[c]) for c in BASELINE if d[c] != -1 and BASELINE[c] != -1 and d[c] < BASELINE[c]}
    assert not fallen, f"depth fell (baseline, now): {fallen}"
    assert all((d[c] == -1) == (BASELINE[c] == -1) for c in BASELINE), "a hosted component changed kind"


def promised(items, status):
    out = {}
    for it in items:
        if status.get(it["id"]) != "done":
            continue
        for cid, change in it["components"].items():
            m = re.search(r"->\s*(native|adapted|parallel|unused)", change)
            if m:
                out[cid] = max(out.get(cid, -9), DEPTH[m.group(1)]), it["id"]
    return out


def test_done_items_meet_their_promised_depths():
    items = json.loads((PLAN / "items.json").read_text())["items"]
    status = json.loads((PLAN / "item-status.json").read_text())["items"]
    assert set(status) == {x["id"] for x in items}, "item-status.json must list every plan item"
    assert set(status.values()) <= {"open", "done"}
    d = _depths()
    short = {c: (want, by, d[c]) for c, (want, by) in promised(items, status).items() if d[c] < want}
    assert not short, f"promised depth not met (want, item, now): {short}"


def test_the_promise_check_bites():
    """A done item whose promise the matrix does not meet is reported (guards the check itself)."""
    d = _depths()
    c = sorted(k for k, v in d.items() if 0 <= v < 3)[0]       # any component still short of native
    items = [{"id": "X", "components": {c: "-> native"}}]
    assert promised(items, {"X": "done"}) == {c: (3, "X")}
    assert promised(items, {"X": "open"}) == {}
    assert d[c] < 3
