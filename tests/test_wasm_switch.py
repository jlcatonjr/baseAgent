"""The model-substrate WASM switch (experiments/battery/wasm_switch.mjs) and its relaxation helper.

Runs the zero-spend node test (experiments/battery/test_wasm_switch.mjs: the projection reader, the resolution order,
the refusal matrix and the row stamps in paid_cell, paid_schelling and launch_wave), pins the vendored agentteams schema
the reader mirrors, and checks scripts/verify_wasm_relaxation.py's fail-closed logic against stand-in agentteams
modules. Nothing is signed and no real decision is read: the helper must refuse when agentteams is absent, when its
gate raises, and when the gate answers ``notice-only`` (an ungoverned workspace), and accept only an Ed25519 record.
The helper is NOT used today: lowering a projected on is disabled (wasm-relaxation-unavailable) until @security's
conditions C2-C4 and C7 on 134f7ee8 are met; these tests keep its logic ready for that implementation.

To take a new schema: re-vendor agentteams/schemas/sandbox-state.schema.json, review the diff (@security), update
wasm_switch.mjs validateProjection to match agentteams.sandbox_projection.validate_record, and re-pin the digest.
"""
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "experiments" / "battery" / "sandbox-state.schema.json"
HELPER = ROOT / "scripts" / "verify_wasm_relaxation.py"
NODE_TEST = ROOT / "experiments" / "battery" / "test_wasm_switch.mjs"

# agentteams/schemas/sandbox-state.schema.json at agentteams ad06059e (origin/dev, 2026-11-19), byte copy.
AGENTTEAMS_SANDBOX_STATE_SCHEMA_SHA256 = "84f181582b2c95a732c1c7efd7540b6a0f4b4c613a6d621d6a4d1228650d9f1e"


def test_vendored_schema_pinned():
    assert hashlib.sha256(SCHEMA.read_bytes()).hexdigest() == AGENTTEAMS_SANDBOX_STATE_SCHEMA_SHA256, (
        "sandbox-state.schema.json differs from the reviewed agentteams schema: re-vendor, review, and re-pin.")
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    assert schema["properties"]["schema"]["const"] == "agentteams-sandbox-state/v1"
    assert schema["additionalProperties"] is False and schema["properties"]["require_enforced"]["const"] is True


def test_vendored_schema_shape_matches_an_installed_agentteams():
    """When agentteams with the projection is installed, its schema must have the vendored one's shape: the same schema
    id, required keys, property names and require_enforced const. A shape change means the battery's exact-shape reader
    (wasm_switch.mjs validateProjection) would refuse or misread agentteams' file, so it FAILS here; a byte-only
    difference (descriptions) does not."""
    try:
        import agentteams
    except ImportError:
        pytest.skip("agentteams is not installed")
    installed = pathlib.Path(agentteams.__file__).resolve().parent / "schemas" / "sandbox-state.schema.json"
    if not installed.exists():
        pytest.skip("this agentteams has no sandbox-state schema (it predates the projection)")
    theirs = json.loads(installed.read_text(encoding="utf-8"))
    ours = json.loads(SCHEMA.read_text(encoding="utf-8"))
    shape = lambda s: (s["properties"]["schema"].get("const"), sorted(s["required"]), sorted(s["properties"]),
                       s["properties"]["require_enforced"].get("const"), s.get("additionalProperties"))
    assert shape(theirs) == shape(ours), (
        "the installed agentteams' sandbox-state schema has a different shape: update validateProjection, re-vendor, "
        "review (@security) and re-pin")


def test_node_switch_suite():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    env = {k: v for k, v in os.environ.items()
           if not any(s in k.lower() for s in ("openrouter", "api_key", "api-key", "apikey"))
           and k not in ("BATTERY_STUB_BACKEND", "BATTERY_ALLOW_ENV_KEY", "BA_WASM")}
    out = subprocess.run([node, str(NODE_TEST)], cwd=ROOT, env=env, capture_output=True, text=True, timeout=900)
    assert out.returncode == 0, out.stdout[-4000:] + out.stderr[-2000:]
    assert " 0 fail" in out.stdout


def _helper(tmp_path, gate_source=None, *, block_agentteams=False, args=()):
    """Run the helper in an isolated interpreter (-I), with a stand-in agentteams package or none at all."""
    prelude = ["import sys, runpy"]
    if block_agentteams:
        prelude.append("sys.modules['agentteams'] = None")
    if gate_source is not None:
        pkg = tmp_path / "fake" / "agentteams" / "cli"
        pkg.mkdir(parents=True)
        (tmp_path / "fake" / "agentteams" / "__init__.py").write_text("")
        (pkg / "__init__.py").write_text("")
        (pkg / "sandbox_relaxation_gate.py").write_text(gate_source)
        prelude.append(f"sys.path.insert(0, {str(tmp_path / 'fake')!r})")
    prelude.append(f"sys.argv = ['verify_wasm_relaxation.py', *{list(args)!r}]")
    prelude.append(f"runpy.run_path({str(HELPER)!r}, run_name='__main__')")
    out = subprocess.run([sys.executable, "-I", "-c", "; ".join(prelude)], cwd=ROOT, capture_output=True, text=True, timeout=60)
    return out.returncode, json.loads(out.stdout.strip().splitlines()[-1])


GATE = """
from dataclasses import dataclass
@dataclass(frozen=True)
class Relaxation:
    kind: str
    qualifier: str
    grants: tuple = ()
    standing: bool = True
    continuing: bool = False
CALLS = []
def authorize(team_dir, relaxations, *, consume, now=None):
    assert consume is False, "the helper must not consume (pending the @security ruling)"
    assert [(r.kind, r.qualifier, r.standing) for r in relaxations] == [("sandbox-wasm-off", "model-substrate-run", False)]
    {body}
"""


def test_helper_refuses_without_agentteams(tmp_path):
    code, out = _helper(tmp_path, block_agentteams=True)
    assert code == 2 and out["ok"] is False and "not importable" in out["why"]


def test_helper_refuses_when_the_gate_refuses(tmp_path):
    code, out = _helper(tmp_path, GATE.format(body="raise RuntimeError('no unconsumed decision')"))
    assert code == 2 and out["ok"] is False and "no unconsumed decision" in out["why"]


def test_helper_refuses_notice_only(tmp_path):
    body = "return [{'kind': 'sandbox-wasm-off', 'action': 'sandbox-wasm-off:model-substrate-run', 'authorization': 'notice-only'}]"
    code, out = _helper(tmp_path, GATE.format(body=body))
    assert code == 2 and out["ok"] is False and "notice-only" in out["why"]


def test_helper_refuses_a_record_without_key_or_signature(tmp_path):
    body = "return [{'action': 'sandbox-wasm-off:model-substrate-run', 'authorization': 'ed25519-decision', 'key_id': ''}]"
    code, out = _helper(tmp_path, GATE.format(body=body))
    assert code == 2 and out["ok"] is False


def test_helper_refuses_another_action(tmp_path):
    body = ("return [{'action': 'sandbox-wasm-off:model-substrate', 'authorization': 'ed25519-decision', "
            "'key_id': 'op-2026', 'signature_prefix': 'abcdef0123456789'}]")
    code, out = _helper(tmp_path, GATE.format(body=body))
    assert code == 2 and out["ok"] is False


def test_helper_accepts_only_an_ed25519_record(tmp_path):
    body = ("return [{'action': 'sandbox-wasm-off:model-substrate-run', 'authorization': 'ed25519-decision', "
            "'key_id': 'op-2026', 'signature_prefix': 'abcdef0123456789', 'decision_date': '2026-11-19'}]")
    code, out = _helper(tmp_path, GATE.format(body=body))
    assert code == 0 and out == {"ok": True, "action": "sandbox-wasm-off:model-substrate-run",
                                 "decision": "op-2026@abcdef0123456789", "decision_date": "2026-11-19",
                                 "authorization": "ed25519-decision"}


def test_helper_refuses_a_team_dir_outside_the_repository(tmp_path):
    code, out = _helper(tmp_path, block_agentteams=True, args=("--team-dir", "../.."))
    assert code == 2 and out["ok"] is False and "inside the repository" in out["why"]
