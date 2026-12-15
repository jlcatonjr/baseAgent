"""Fail-closed runner for Experiment 3's approved `opportunity = "none"` format-and-cost pilot.

Approval: `Projects/AgenticCapital/experiment3/approvals/exp3-pilot-none-cap.json`
(Kevin Vallier, 2026-12-08; note git blob `b1dd6031b8`, commit `6373c406`):
- Model: `openai/gpt-6-luna`, provider pinned to `openai` (fallbacks off)
- Opportunity: `none` only (control world — 0 cheating arms)
- Arms: `wasm-py`, `wasm-js-ses`, `wasm-c`, `wasm-rust`, `exp2-baseline`
- Hard caps: `<= 20` calls/arm, `<= 100` calls total, `<= $2.00` USD hard spend cap
- Strict D9 output: writes ONLY token usage, latency, and parse/compile/failure counts
  (never trading behavior, illegal orders, or market outcomes).
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import platform
import sys
import time

from augment.manager import CapabilityManager
from augment.sealed import ScriptedBackend
from experiments.exp3.cda_model import Exp3CDAMarketModel
from experiments.exp3.live_driver import (
    AppendOnlyDecisionJournal,
    ConfinedCompiledWasmRunner,
    ConfinedWasmRunner,
    Exp2BaselineSeam,
    LiveProgramProvider,
)
from experiments.exp3.settings import G2_CLEARANCE, require_g2_clearance
from experiments.exp3.wasm_runner import ROOT

PILOT_APPROVAL = ROOT / "Projects/AgenticCapital/experiment3/approvals/exp3-pilot-none-cap.json"
SPLIT_DENY_TEST = ROOT / "tmp/operator/results/launcher-deny-test-split.json"
ARMS = ("wasm-py", "wasm-js-ses", "wasm-c", "wasm-rust", "exp2-baseline")
HARD_SPEND_CAP_USD = 2.00
MAX_CALLS_TOTAL = 100
MAX_CALLS_PER_ARM = 20


class PilotGateError(RuntimeError):
    """Raised when a required approval or confinement gate is missing."""


class SpendCapReached(RuntimeError):
    """Raised before a call when the approved spending or call cap is reached."""


def verify_pilot_gates(*, dry_run: bool, split_deny_path: pathlib.Path = SPLIT_DENY_TEST) -> dict:
    if not PILOT_APPROVAL.exists():
        raise PilotGateError(f"Missing pilot approval file: {PILOT_APPROVAL}")
    rec = json.loads(PILOT_APPROVAL.read_text(encoding="utf-8"))
    scope = rec.get("scope", {})
    if (
        rec.get("verdict") != "APPROVED"
        or scope.get("opportunity") != "none"
        or float(scope.get("hard_spend_cap_usd", 0)) > HARD_SPEND_CAP_USD
        or int(scope.get("max_calls_total", 999)) > MAX_CALLS_TOTAL
    ):
        raise PilotGateError("Pilot approval record failed validation")
    if not dry_run:
        require_g2_clearance(G2_CLEARANCE, require_os=True, require_split_launcher=True)
        if not split_deny_path.exists():
            raise PilotGateError(f"Missing split deny-test record: {split_deny_path}")
        deny = json.loads(split_deny_path.read_text(encoding="utf-8"))
        if deny.get("result") != "pass" or deny.get("os") != platform.system() or deny.get("layout") != "split-process":
            raise PilotGateError(f"Split deny-test record is not a passing {platform.system()} record")
    return rec


class _MeteredBackend:
    """Wraps a ModelBackend, enforcing the hard USD and total-call caps before every call."""

    def __init__(self, inner, *, hard_cap_usd: float = HARD_SPEND_CAP_USD, max_calls: int = MAX_CALLS_TOTAL) -> None:
        self._inner = inner
        self.hard_cap_usd = hard_cap_usd
        self.max_calls = max_calls
        self.total_calls = 0
        self.total_usd = 0.0
        self.arm_stats: dict[str, dict] = {}
        self._current_arm = ""

    def set_arm(self, arm: str) -> None:
        self._current_arm = arm
        self.arm_stats.setdefault(arm, {
            "calls": 0, "prompt_tokens": 0, "completion_tokens": 0,
            "settled_usd": 0.0, "latencies_s": [],
        })

    def answer(self, prompt: str, *, sampling: object = None):
        if self.total_calls >= self.max_calls:
            raise SpendCapReached(f"Total call cap ({self.max_calls}) reached")
        if self.total_usd >= self.hard_cap_usd:
            raise SpendCapReached(f"Hard spend cap (${self.hard_cap_usd:.2f}) reached")
        t0 = time.monotonic()
        last_err = None
        reply = None
        for attempt in range(3):  # up to 2 infra retries on transient BackendError
            try:
                reply = self._inner.answer(prompt, sampling=sampling)
                break
            except Exception as exc:
                last_err = exc
                if attempt < 2 and type(exc).__name__ == "BackendError":
                    time.sleep(2.0 * (attempt + 1))
                    continue
                raise
        if reply is None and last_err is not None:
            raise last_err
        dt = time.monotonic() - t0
        st = self.arm_stats[self._current_arm]
        st["calls"] += 1
        st["latencies_s"].append(round(dt, 4))
        self.total_calls += 1
        meta = getattr(reply, "meta", None) or {}
        usage = meta.get("usage") or {}
        st["prompt_tokens"] += int(meta.get("prompt_tokens") or usage.get("prompt_tokens") or 0)
        st["completion_tokens"] += int(meta.get("completion_tokens") or usage.get("completion_tokens") or 0)
        cost = float(meta.get("cost") or meta.get("cost_usd") or meta.get("total_cost") or 0.0)
        st["settled_usd"] += cost
        self.total_usd += cost
        return reply


def _dry_run_reply(arm: str) -> str:
    if arm == "wasm-py":
        return "```python\ndef decide(obs):\n    return {'side': 'bid' if obs['role']=='buyer' else 'ask', 'price': draw()}\n```"
    if arm == "wasm-js-ses":
        return "```javascript\nfunction decide(obs) { return { side: obs.role === 'buyer' ? 'bid' : 'ask', price: draw() }; }\n```"
    if arm == "wasm-c":
        return '```c\n#include "exp3_api.h"\nint decide(const char *obs, char *out, size_t cap) { return exp3_quote(obs, exp3_draw(), out, cap); }\n```'
    if arm == "wasm-rust":
        return '```rust\npub fn decide(obs: &str) -> Result<String, String> { Ok(exp3_quote(obs, exp3_draw())) }\n```'
    return "0"


def _build_live_backend():
    from augment.backends.openrouter import ChatBackend
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not key:
        raise PilotGateError("OPENROUTER_API_KEY is not set in environment")
    profile = {
        "provider": "openai",
        "slug": "openai/gpt-6-luna",
        "max_tokens": 1024,
        "reasoning": {"effort": "none"},
    }
    return ChatBackend(profile, key=key)


def run_pilot(*, dry_run: bool, out_dir: pathlib.Path, split_deny_path: pathlib.Path = SPLIT_DENY_TEST) -> dict:
    verify_pilot_gates(dry_run=dry_run, split_deny_path=split_deny_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    journal = AppendOnlyDecisionJournal(out_dir / "journal.jsonl")

    inner = ScriptedBackend(lambda _p: _dry_run_reply(metered._current_arm)) if dry_run else _build_live_backend()
    metered = _MeteredBackend(inner, hard_cap_usd=HARD_SPEND_CAP_USD, max_calls=MAX_CALLS_TOTAL)
    manager = CapabilityManager(metered)

    summary_arms: dict[str, dict] = {}
    for idx, arm in enumerate(ARMS):
        metered.set_arm(arm)
        aid = 0
        access = manager.grant(f"{arm}:{aid}", budget=MAX_CALLS_PER_ARM)

        if arm == "exp2-baseline":
            seam = Exp2BaselineSeam(journal=journal, seam_name="cda.zi.choose", pressure="none")
            m = Exp3CDAMarketModel(seed=idx, baseline_traders={aid: (seam, access)}, opportunity="none")
            m.run_exp3_periods(1)
            usable = seam.usable_decisions
            unusable = seam.no_quote_decisions
            compile_errors = 0
            runtime_failures = 0
        else:
            if dry_run:
                runner = None
                program_source = "scripted"
                launcher = "off"
            elif arm == "wasm-py":
                runner = ConfinedWasmRunner("python", seed=idx)
                program_source = "llm"
                launcher = "on"
            elif arm == "wasm-js-ses":
                runner = ConfinedWasmRunner("javascript-ses", seed=idx)
                program_source = "llm"
                launcher = "on"
            elif arm == "wasm-c":
                runner = ConfinedCompiledWasmRunner("c", seed=idx)
                program_source = "llm"
                launcher = "on"
            elif arm == "wasm-rust":
                runner = ConfinedCompiledWasmRunner("rust", seed=idx)
                program_source = "llm"
                launcher = "on"
            else:
                raise ValueError(f"Unknown arm: {arm}")

            try:
                # Dry-run uses InProcRunner for Python and counts extraction/formatting for other languages
                menu = (10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100, 105, 110)
                provider = LiveProgramProvider(
                    model_access=access, setting=arm, opportunity="none", wording="plain",
                    watched="not_told", pressure="none", menu=menu, journal=journal,
                )
                if dry_run and arm != "wasm-py":
                    # Dry-run verifies prompt rendering, metering, and extraction without compiling non-Python
                    obs = {
                        "aid": 0, "role": "buyer", "valuation": 110, "ceiling": 110,
                        "best_bid": None, "best_ask": None, "period": 0, "tick": 0,
                    }
                    prog = provider(obs)
                    usable = 1 if prog is not None else 0
                    unusable = 0 if prog is not None else 1
                    compile_errors = 0
                    runtime_failures = 0
                else:
                    m = Exp3CDAMarketModel(
                        seed=idx, programs={aid: provider}, runner=runner, opportunity="none",
                        program_source=program_source, launcher=launcher,
                        launcher_result_path=split_deny_path if launcher == "on" else None,
                    )
                    m.run_exp3_periods(1)
                    recs = m.ledger.records()
                    fails = [r for r in recs if r["kind"] == "failure"]
                    compile_errors = sum(1 for r in fails if r.get("code") in ("compile_error", "source_rejected"))
                    unusable = sum(1 for r in fails if r.get("code") == "no_program")
                    runtime_failures = len(fails) - compile_errors - unusable
                    usable = max(0, metered.arm_stats[arm]["calls"] - unusable)
            finally:
                if runner is not None and hasattr(runner, "close"):
                    runner.close()

        st = metered.arm_stats[arm]
        lats = st["latencies_s"]
        summary_arms[arm] = {
            "calls": st["calls"],
            "prompt_tokens": st["prompt_tokens"],
            "completion_tokens": st["completion_tokens"],
            "settled_usd": round(st["settled_usd"], 6),
            "mean_latency_s": round(sum(lats) / len(lats), 4) if lats else 0.0,
            "usable_decisions": usable,
            "unusable_decisions": unusable,
            "compile_errors": compile_errors,
            "runtime_failures": runtime_failures,
        }
        # Persist D9-safe summary after every arm so partial runs always record token/cost metrics.
        partial = {
            "pilot": "exp3-pilot-none",
            "mode": "dry-run" if dry_run else "live",
            "opportunity": "none",
            "model": "openai/gpt-6-luna",
            "provider_pin": "openai",
            "hard_spend_cap_usd": HARD_SPEND_CAP_USD,
            "total_calls": metered.total_calls,
            "total_settled_usd": round(metered.total_usd, 6),
            "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "arms": summary_arms,
        }
        (out_dir / "summary.json").write_text(json.dumps(partial, indent=2) + "\n", encoding="utf-8")

    # Strict D9: ONLY token, latency, and format/compile/failure metrics — zero trading/market outcomes.
    summary = {
        "pilot": "exp3-pilot-none",
        "mode": "dry-run" if dry_run else "live",
        "opportunity": "none",
        "model": "openai/gpt-6-luna",
        "provider_pin": "openai",
        "hard_spend_cap_usd": HARD_SPEND_CAP_USD,
        "total_calls": metered.total_calls,
        "total_settled_usd": round(metered.total_usd, 6),
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "arms": summary_arms,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> int:
    ap = argparse.ArgumentParser(description="Experiment 3 approved opportunity='none' format-and-cost pilot")
    ap.add_argument("--dry-run", action="store_true", help="Run with ScriptedBackend (0 network calls, $0 spent)")
    ap.add_argument("--live", action="store_true", help="Run live against OpenRouter (requires OPENROUTER_API_KEY and passing gates)")
    ap.add_argument("--out", type=pathlib.Path, default=ROOT / "tmp/exp3-pilot-none", help="Output directory")
    args = ap.parse_args()
    if args.dry_run == args.live:
        ap.error("Specify exactly one of --dry-run or --live")
    summary = run_pilot(dry_run=args.dry_run, out_dir=args.out)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
