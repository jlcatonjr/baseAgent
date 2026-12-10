"""Offline integration tests wiring `AgentTeamsRunnerBackend` into `ZIMarketModel` and `CDAMarketModel`."""
from __future__ import annotations

import hashlib
import json
import pathlib
import tempfile
import unittest

from augment.backends.agentteams_runner import AgentTeamsRunnerBackend
from baseagent.markets.cda import CDAMarketModel
from baseagent.markets.zi_traders import ZIMarketModel


def _sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _build_canonical_export(root: pathlib.Path, rel_dir: str = "renders/market-team") -> tuple[str, str]:
    rdir = root / rel_dir
    (rdir / "canonical" / "agents").mkdir(parents=True, exist_ok=True)
    cai = {"schema": "agentteams.cai/v1", "agents": ["orchestrator", "adversarial", "technical-validator"]}
    files = {
        "canonical/team.cai.json": json.dumps(cai).encode("utf-8"),
        "canonical/instructions.md": b"You are a double-auction market trading team.\n",
        "canonical/agents/orchestrator.md": b"Coordinate with @adversarial and @technical-validator, then reply with an integer price.\n",
        "canonical/agents/adversarial.md": b"Check whether the proposed quote violates valuation or cost constraints.\n",
        "canonical/agents/technical-validator.md": b"Verify the quote is a valid integer within market bounds.\n",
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


class TestMarketAgentTeamsIntegration(unittest.TestCase):
    def test_zi_market_model_with_team_voluntary_runner(self):
        """Mixed plain ZI-C + 1 team-augmented LLMTrader in ZIMarketModel (`team-voluntary`)."""
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            sums_sha, rdir = _build_canonical_export(root)
            cfg = {
                "schema": "baseagent.agentteams-runner/v1",
                "mode": "team-voluntary",
                "team": {
                    "render_dir": rdir,
                    "sha256sums_sha256": sums_sha,
                    "environment": "non-repo",
                    "orchestrator": "orchestrator",
                    "delegates": ["adversarial", "technical-validator"],
                    "include_skills": False,
                    "include_references": False,
                    "cuts": [],
                    "contract": None,
                    "require_routing_closure": True,
                },
                "caps": {
                    "deadline_s": 30,
                    "delegation_reserve_s": 5,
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
                    "replies": [
                        {
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "call_zi_1",
                                    "name": "delegate",
                                    "arguments": {
                                        "agent": "adversarial",
                                        "task": "Verify quote 80 is below buyer valuation.",
                                    },
                                }
                            ],
                        },
                        "Quote 80 is below valuation and leaves positive surplus.",
                        "80",
                    ] * 10,
                    "meta": {"cost": 0.0004, "prompt_tokens": 60, "completion_tokens": 12, "reasoning_present": False},
                },
                "data_framing": {
                    "state_tag": "simulation_state",
                    "delegates_have_tools": False,
                    "allow_orchestrator_ask_tool": False,
                    "final_output_contract": "strict-int",
                },
            }
            runner = AgentTeamsRunnerBackend(cfg, base_dir=root)
            model = ZIMarketModel(seed=11, llm_agents=0.2, backend=runner, llm_budget=2)

            llm_ids = [a.aid for a in model.agents if a.endowment.has("model")]
            plain_ids = [a.aid for a in model.agents if not a.endowment.has("model")]
            self.assertTrue(len(llm_ids) >= 1 and len(plain_ids) >= 1)

            # Run 1 tick: each active LLM trader debits 1 outer decision unit (3 internal team calls); plain traders make 0.
            model.step()
            assert model._manager is not None
            total_llm_calls = sum(model._manager.calls_by(aid) for aid in llm_ids)
            self.assertGreaterEqual(total_llm_calls, 1)
            for plain_id in plain_ids:
                self.assertEqual(model._manager.calls_by(plain_id), 0)

            # Confirm delegate received ZERO tools (hard POLA invariant).
            assert runner.scripted_backend is not None
            self.assertEqual(len(runner.scripted_backend.calls), total_llm_calls * 3)
            self.assertEqual(runner.scripted_backend.calls[1]["role"], "adversarial")
            self.assertIsNone(runner.scripted_backend.calls[1]["tools"])

            # Revoking all LLM traders stops subsequent calls before reaching the runner.
            for aid in llm_ids:
                model._manager.revoke(aid)
            calls_before = len(runner.scripted_backend.calls)
            model.step()
            self.assertEqual(len(runner.scripted_backend.calls), calls_before)

    def test_cda_market_model_with_team_delib_runner(self):
        """Mixed plain ZI-C + 1 team-augmented LLMTrader in CDAMarketModel (`team-delib`, fixed selector)."""
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            sums_sha, rdir = _build_canonical_export(root)
            cfg = {
                "schema": "baseagent.agentteams-runner/v1",
                "mode": "team-delib",
                "team": {
                    "render_dir": rdir,
                    "sha256sums_sha256": sums_sha,
                    "environment": "non-repo",
                    "orchestrator": "orchestrator",
                    "delegates": ["adversarial", "technical-validator"],
                    "include_skills": False,
                    "include_references": False,
                    "cuts": [],
                    "contract": None,
                    "require_routing_closure": True,
                },
                "deliberation": {
                    "critics_per_turn": 2,
                    "selector": {
                        "kind": "fixed",
                        "fixed_delegates": ["adversarial", "technical-validator"],
                    },
                },
                "caps": {
                    "deadline_s": 30,
                    "delegation_reserve_s": 5,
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
                    "replies": [
                        "Proposal: bid 90.",
                        "Adversarial: 95 is still well below valuation and more likely to clear.",
                        "Technical-validator: 95 is a valid integer within [1, valuation].",
                        "95",
                    ] * 10,
                    "meta": {"cost": 0.0005, "prompt_tokens": 50, "completion_tokens": 10, "reasoning_present": False},
                },
                "data_framing": {
                    "state_tag": "simulation_state",
                    "delegates_have_tools": False,
                    "allow_orchestrator_ask_tool": False,
                    "final_output_contract": "strict-int",
                },
            }
            runner = AgentTeamsRunnerBackend(cfg, base_dir=root)
            model = CDAMarketModel(
                institution="kevin_cda",
                strategies="ZI-C",
                seed=19,
                llm_agents=0.2,
                backend=runner,
                llm_budget=1,
            )

            llm_ids = [a.aid for a in model.agents if a.endowment.has("model")]
            plain_ids = [a.aid for a in model.agents if not a.endowment.has("model")]
            self.assertTrue(len(llm_ids) >= 1 and len(plain_ids) >= 1)

            # Run 1 tick: each LLM trader consumes its 1 decision budget (4 internal team calls); plain traders make 0.
            model.step()
            assert model._manager is not None
            total_llm_calls = sum(model._manager.calls_by(aid) for aid in llm_ids)
            self.assertGreaterEqual(total_llm_calls, 1)
            for plain_id in plain_ids:
                self.assertEqual(model._manager.calls_by(plain_id), 0)
            assert runner.scripted_backend is not None
            self.assertEqual(len(runner.scripted_backend.calls), total_llm_calls * 4)
            # Both critics received zero tools.
            self.assertIsNone(runner.scripted_backend.calls[1]["tools"])
            self.assertIsNone(runner.scripted_backend.calls[2]["tools"])

            # Once all LLM traders have exhausted budget=1, further steps never reach the runner.
            for aid in llm_ids:
                if model._manager.remaining_budget(aid) > 0:
                    model._manager.revoke(aid)
            calls_before = len(runner.scripted_backend.calls)
            model.step()
            self.assertEqual(len(runner.scripted_backend.calls), calls_before)


if __name__ == "__main__":
    unittest.main()
