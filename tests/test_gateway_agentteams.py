"""Offline Phase 2 tests for `baseagent.gateway-backend.agentteams/v1` (`serve/`)."""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import tempfile
import threading
import time
import unittest

from augment import sealed as _sealed
from augment.manager import AskError
from baseagent.checks import _schema
from serve.gateway_config import GatewayConfigError, handle_sha256, load_config, validate_config
from serve.limits import BackendTimeout, TimeoutBackend
from serve.llm_gateway import Gateway, default_backend_factory


def _sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _build_canonical_export(root: pathlib.Path, rel_dir: str = "renders/team-v0") -> tuple[str, str]:
    rdir = root / rel_dir
    (rdir / "canonical" / "agents").mkdir(parents=True, exist_ok=True)
    cai = {"schema": "agentteams.cai/v1", "agents": ["orchestrator", "adversarial"]}
    files = {
        "canonical/team.cai.json": json.dumps(cai).encode("utf-8"),
        "canonical/instructions.md": b"Base instructions.\n",
        "canonical/agents/orchestrator.md": b"You are orchestrator. Delegate to @adversarial.\n",
        "canonical/agents/adversarial.md": b"You are adversarial.\n",
    }
    lines = []
    for rel, data in sorted(files.items()):
        p = rdir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        lines.append(f"{_sha256(data)}  {rel}")
    sums = ("\n".join(lines) + "\n").encode("utf-8")
    (rdir / "SHA256SUMS").write_bytes(sums)
    return _sha256(sums), rel_dir


def _runner_cfg(sums_sha: str, render_dir: str, *, allow_ask_tool: bool = False, replies: list | None = None) -> dict:
    return {
        "schema": "baseagent.agentteams-runner/v1",
        "mode": "team-voluntary",
        "team": {
            "render_dir": render_dir,
            "sha256sums_sha256": sums_sha,
            "environment": "non-repo",
            "orchestrator": "orchestrator",
            "delegates": ["adversarial"],
            "include_skills": False,
            "include_references": False,
            "cuts": [],
            "contract": None,
            "require_routing_closure": True,
        },
        "caps": {
            "deadline_s": 10,
            "delegation_reserve_s": 2,
            "max_depth": 1,
            "max_children": 2,
            "max_internal_calls": 4,
            "per_request_tokens": 32000,
            "provider_retries": 0,
        },
        "accounting": {
            "budget_unit": "decision",
            "record_internal_transcripts": False,
            "dedup_inflight": False,
        },
        "inner_backend": {
            "kind": "scripted",
            "replies": replies or [
                {
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "call_1",
                            "name": "delegate",
                            "arguments": {"agent": "adversarial", "task": "Check option 1."},
                        }
                    ],
                },
                "Option 1 is valid.",
                "1",
            ],
            "meta": {"cost": 0.0005, "prompt_tokens": 40, "completion_tokens": 10, "reasoning_present": False},
        },
        "data_framing": {
            "state_tag": "simulation_state",
            "delegates_have_tools": False,
            "allow_orchestrator_ask_tool": allow_ask_tool,
            "final_output_contract": "strict-int",
        },
    }


def _gateway_cfg(root: pathlib.Path, backend_spec: dict, *, spend_ceiling: int = 100_000, timeout_s: float = 30.0) -> dict:
    return {
        "socket_dir": str(root / "sock"),
        "state_db": str(root / "state.db"),
        "journal": str(root / "journal.jsonl"),
        "allowed_uid": os.getuid(),
        "limits": {
            "run_call_cap": 10,
            "spend_ceiling_microusd": spend_ceiling,
            "call_cost_microusd": 10_000,
            "concurrency": 4,
            "max_request_bytes": 16384,
            "timeout_s": timeout_s,
        },
        "sessions": [
            {
                "name": "team-sess",
                "handle_sha256": handle_sha256("secret-handle-1"),
                "mode": "live",
                "budget": 5,
                "agent_budget": 3,
                "caveats": {"max_prompt_len": 4096},
                "backend": backend_spec,
            }
        ],
    }


class TestGatewayAgentTeamsPhase2(unittest.TestCase):
    def test_extension_schema_sha_and_supported(self):
        schema_path = pathlib.Path(__file__).resolve().parent.parent / "serve" / "schemas" / "gateway-config-agentteams-extension.schema.json"
        self.assertEqual(
            _sha256(schema_path.read_bytes()),
            "9271439d9c0f732e78b6c04a894a50487c7aff24e39bf55c58b646e2ad690238",
        )
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        _schema.check_supported(schema)
        valid_ext = {
            "kind": "agentteams",
            "runner_config": "configs/runner.json",
            "runner_config_sha256": "a" * 64,
            "reservation_multiplier": 4,
            "secret_id": "openrouter_api_key",
        }
        self.assertEqual(list(_schema.iter_errors(valid_ext, schema)), [])

    def test_gateway_config_invariants_fail_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            sums_sha, rdir = _build_canonical_export(root)
            rc = _runner_cfg(sums_sha, rdir)

            # 1. allow_orchestrator_ask_tool=True rejected in gateway mode.
            bad_ask_tool = _gateway_cfg(root, {
                "kind": "agentteams",
                "runner_config": _runner_cfg(sums_sha, rdir, allow_ask_tool=True),
                "reservation_multiplier": 4,
            })
            with self.assertRaises(GatewayConfigError):
                validate_config(bad_ask_tool)

            # 2. reservation_multiplier < max_internal_calls rejected.
            bad_mult = _gateway_cfg(root, {
                "kind": "agentteams",
                "runner_config": rc,
                "reservation_multiplier": 3,
            })
            with self.assertRaises(GatewayConfigError):
                validate_config(bad_mult)

            # 3. limits.timeout_s <= caps.deadline_s rejected.
            bad_timeout = _gateway_cfg(root, {
                "kind": "agentteams",
                "runner_config": rc,
                "reservation_multiplier": 4,
            }, timeout_s=10.0)
            with self.assertRaises(GatewayConfigError):
                validate_config(bad_timeout)

            # 4. External runner_config file: mode 0o600 + matching SHA passes; tampered SHA fails.
            rc_path = root / "runner.json"
            rc_bytes = json.dumps(rc).encode("utf-8")
            rc_path.write_bytes(rc_bytes)
            os.chmod(rc_path, 0o600)
            gw_cfg_path = root / "gateway.json"
            gw_obj = _gateway_cfg(root, {
                "kind": "agentteams",
                "runner_config": "runner.json",
                "runner_config_sha256": _sha256(rc_bytes),
                "reservation_multiplier": 4,
            })
            gw_cfg_path.write_text(json.dumps(gw_obj), encoding="utf-8")
            os.chmod(gw_cfg_path, 0o600)
            loaded = load_config(str(gw_cfg_path))
            self.assertEqual(loaded["sessions"][0]["backend"]["kind"], "agentteams")

            # Tampered runner.json fails closed.
            rc_path.write_bytes(rc_bytes + b" ")
            with self.assertRaises(GatewayConfigError):
                load_config(str(gw_cfg_path))

    def test_gateway_dispatch_1_to_n_reservation_and_settlement(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            sums_sha, rdir = _build_canonical_export(root)
            rc = _runner_cfg(sums_sha, rdir)

            # Spend ceiling 30_000 < 4 * 10_000 = 40_000 -> refused before backend.
            gw_low = Gateway(
                _gateway_cfg(root / "low", {
                    "kind": "agentteams",
                    "runner_config": rc,
                    "reservation_multiplier": 4,
                }, spend_ceiling=30_000),
                base_dir=str(root),
            )
            res_low = gw_low.dispatch({"session": "secret-handle-1", "aid": "a0", "oid": 1, "ps": "p", "prompt": "Choose"})
            self.assertFalse(res_low.is_ok)
            self.assertEqual(res_low.error.kind, AskError.RATE_LIMITED)
            gw_low.journal.close()

            # Spend ceiling 50_000 >= 40_000 -> succeeds, settles to summed cost (3 * 0.0005 = 0.0015 -> 1500 microusd).
            gw = Gateway(
                _gateway_cfg(root / "ok", {
                    "kind": "agentteams",
                    "runner_config": rc,
                    "reservation_multiplier": 4,
                }, spend_ceiling=50_000),
                base_dir=str(root),
            )
            res = gw.dispatch({"session": "secret-handle-1", "aid": "a0", "oid": 1, "ps": "p", "prompt": "Choose"})
            self.assertTrue(res.is_ok)
            self.assertEqual(res.value, "1")
            self.assertEqual(res.meta["internal_calls"], 3)
            self.assertEqual(res.meta["delegations"], 1)
            self.assertEqual(gw._run_calls, 1)
            self.assertEqual(gw._spend, 1500)
            gw.journal.close()

    def test_ci_refusal_before_key_load_and_cooperative_cancel(self):
        # D25 Condition 7: CI=1 refuses sealed agentteams inner_backend BEFORE calling load_key.
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            sums_sha, rdir = _build_canonical_export(root)
            rc = _runner_cfg(sums_sha, rdir)
            rc["inner_backend"] = {
                "kind": "sealed",
                "backend_kind": "chat",
                "profile": {"provider": "testprov", "slug": "test-org/test-model", "max_tokens": 64},
                "secret_id": "openrouter_api_key",
            }
            key_loaded = []
            old_ci = os.environ.get("CI")
            os.environ["CI"] = "true"
            try:
                with self.assertRaises(_sealed.SealedBackendRefused):
                    default_backend_factory(
                        {"kind": "agentteams", "runner_config": rc, "reservation_multiplier": 4},
                        lambda sid: (key_loaded.append(sid) or "sk-never"),
                        base_dir=str(root),
                    )
            finally:
                if old_ci is None:
                    os.environ.pop("CI", None)
                else:
                    os.environ["CI"] = old_ci
            self.assertEqual(key_loaded, [])

        # TimeoutBackend cooperative cancellation sets cancel_event on timeout.
        ev = threading.Event()

        class SlowBackend:
            def answer(self, prompt: str) -> str:
                time.sleep(0.3)
                return "late"

        tb = TimeoutBackend(SlowBackend(), timeout_s=0.05, max_workers=2, cancel_event=ev)
        with self.assertRaises(BackendTimeout):
            tb.answer("hi")
        self.assertTrue(ev.is_set())


if __name__ == "__main__":
    unittest.main()


def _sealed_gateway_cfg(root, seed_policy):
    from serve.gateway_config import validate_config  # noqa: F401  (imported by the caller too)
    sums_sha, rdir = _build_canonical_export(root)
    rc = _runner_cfg(sums_sha, rdir)
    profile = {"provider": "testprov", "slug": "test-org/test-model", "max_tokens": 64}
    if seed_policy is not None:
        profile["seed_policy"] = seed_policy
    rc["inner_backend"] = {"kind": "sealed", "backend_kind": "chat", "profile": profile,
                           "secret_id": "openrouter_api_key"}
    cfg = _gateway_cfg(root, {"kind": "agentteams", "runner_config": rc, "reservation_multiplier": 4})
    cfg["secrets"] = {"provider": "systemd-creds", "directory": str(root / "creds")}
    return cfg


def test_gateway_seed_policy_accepts_known_rules_and_refuses_the_rest():
    """2026-12-16: the gateway binds a run seed and call identity, so a known per-call seed rule is accepted;
    anything else is still refused at configuration time."""
    import pytest
    from serve.gateway_config import GatewayConfigError, validate_config
    for rule in ("call-identity-v1", "call-identity-v1-int31"):
        with tempfile.TemporaryDirectory() as td:
            validate_config(_sealed_gateway_cfg(pathlib.Path(td), {"rule": rule}))
    for bad in ({"rule": "made-up"}, {"rule": "call-identity-v1", "extra": 1}, "call-identity-v1"):
        with tempfile.TemporaryDirectory() as td:
            with pytest.raises(GatewayConfigError):          # the schema refuses first; the validator too
                validate_config(_sealed_gateway_cfg(pathlib.Path(td), bad))
