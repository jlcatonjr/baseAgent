"""The Experiment 2 driver through the real sealed backend (tests/exp2_sealed_path_child.py): a scripted transport and
a fake key, no network, no spend. The X27 probe of 27 Nov 2026 (plan c0a1d457) sent no call: the driver never bound
a run's seed to its sealed backend, and the profile's seed_policy refuses every call without one (ProfileMismatch,
before the transport). The other driver and probe tests fake `llm_runner.client_for`, so they could not see it."""
import json
import os
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _child(fail_at=0):
    env = {k: v for k, v in os.environ.items() if k != "OPENROUTER_API_KEY"}
    env["EXP2_SEALED_FAIL_AT"] = str(fail_at)
    p = subprocess.run([sys.executable, str(ROOT / "tests/exp2_sealed_path_child.py"), str(ROOT)], capture_output=True,
                       text=True, cwd=ROOT, timeout=1800, stdin=subprocess.DEVNULL, env=env)
    assert p.returncode == 0, p.stderr[-3000:]
    return json.loads(p.stdout.strip().splitlines()[-1])


@pytest.fixture(scope="module")
def fresh():
    return _child()


@pytest.fixture(scope="module")
def resumed():
    return _child(fail_at=100)


def test_every_call_reaches_the_transport_with_a_seed(fresh):
    assert fresh["calls"] > 0 and fresh["no_seed"] == 0 and fresh["seeded"] == fresh["calls"]
    assert fresh["distinct_seeds"] > 1                     # derived per call identity, not one constant


def test_every_llm_run_of_the_block_completes_with_no_error(fresh):
    assert fresh["status"] == {"1": "closed"}
    assert fresh["results"] and all(fresh["results"].values())
    for label, j in fresh["journals"].items():
        assert j["errors"] == [] and j["complete"] and j["resumed"] == 0, label


def test_a_run_stopped_by_the_provider_resumes_with_its_seed_bound(resumed):
    assert resumed["failed"] == 3 and resumed["no_seed"] == 0
    assert resumed["status"] == {"1": "closed"} and all(resumed["results"].values())
    stopped = [lab for lab, j in resumed["journals"].items() if j["resumed"]]
    assert len(stopped) == 1                               # the one run the transport failed, resumed from its journal
    j = resumed["journals"][stopped[0]]
    assert j["complete"] and j["errors"] == ["BackendError"]   # the scripted reset only; no ProfileMismatch
