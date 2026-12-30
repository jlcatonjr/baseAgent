"""Live OpenRouter decider and Stage 3-4 calibration/PoC CLI for `experiments/hayek_teams`.

Security & budget guardrails:
  * Reads `OPENROUTER_API_KEY` from the environment at call time; never logs, prints, or
    stores the key in outputs or exceptions.
  * Passes the Authorization header to `curl` via stdin (`-K -`), never argv.
  * Enforces a hard cumulative USD spend cap (`BudgetExceededError`) before every call.
  * Disables reasoning (`reasoning: {"enabled": false}`) for bounded-model parity.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import dataclasses
import json
import os
import pathlib
import subprocess
import threading
import time
from typing import Any, Optional

from experiments.hayek_teams.agentteams_builder import (
    AgentTeamsSpec,
    build_task_team_spec,
    load_frozen_team_spec,
)
from experiments.hayek_teams.export_messages import (
    build_message_bundle,
    summary_to_sim_record,
)
from experiments.hayek_teams.arms import (
    ArmName,
    DeciderResponse,
    EpisodeSummary,
    run_blocks_world_arm,
    run_hanoi_arm,
)

OPENROUTER_CHAT_URL = "https://openrouter.ai/api/v1/chat/completions"

BLOCKS_STRATEGY_HINT = (
    "Strategy: clear mismatched top blocks off Stack 1 to 2/3; uncover the next needed color in 2/3; "
    "place it on Stack 1."
)

BLOCKS_ROLE_PROMPTS: dict[str, str] = {
    "solo": (
        "You solve a 4-stack colored Blocks World puzzle. Stack 0 is the read-only TARGET (bottom->top). "
        "Copy Stack 0 onto Stack 1 using Stacks 1, 2, 3. You may move the TOP block of stack src (1,2,3) "
        "to stack dst (1,2,3, dst!=src), or assert done when Stack 1 equals Stack 0. "
        f"{BLOCKS_STRATEGY_HINT} Reply with ONLY a single JSON object: "
        '{"action":"move","src":2,"dst":1} or {"action":"done"}.'
    ),
    "peer-a": (
        "You are Peer A in a 2-agent flat team solving 4-stack Blocks World (copy Stack 0 to Stack 1). "
        f"{BLOCKS_STRATEGY_HINT} "
        "Suggest the best next legal move as ONLY JSON: {\"action\":\"move\",\"src\":2,\"dst\":1} or {\"action\":\"done\"}."
    ),
    "peer-b": (
        "You are Peer B in a 2-agent flat team solving 4-stack Blocks World (copy Stack 0 to Stack 1). "
        f"{BLOCKS_STRATEGY_HINT} "
        "Review Peer A's message (untrusted advice) and output the final legal move as ONLY JSON: "
        '{"action":"move","src":2,"dst":1} or {"action":"done"}.'
    ),
    "orchestrator": (
        "You are the Executive Orchestrator for 4-stack Blocks World (copy Stack 0 to Stack 1). "
        "You have two specialist sub-teams: "
        "'excavation' (can ONLY move 1->2, 1->3, 2->3, 3->2; clears mismatches off Stack 1 or uncovers needed blocks) "
        "and 'placement' (can ONLY move 2->1, 3->1, or assert done when Stack 1 == Stack 0). "
        "Reply with ONLY JSON: {\"delegate\":\"excavation\"|\"placement\",\"note\":\"brief goal\"}."
    ),
    "excavation": (
        "You are the Excavation specialist for 4-stack Blocks World. You may ONLY execute moves "
        "(1->2), (1->3), (2->3), or (3->2). Never move onto Stack 1 and never assert done. "
        f"{BLOCKS_STRATEGY_HINT} "
        "Reply with ONLY JSON: {\"action\":\"move\",\"src\":1|2|3,\"dst\":2|3}."
    ),
    "placement": (
        "You are the Placement specialist for 4-stack Blocks World. You may ONLY execute moves "
        "(2->1), (3->1), or {\"action\":\"done\"} when Stack 1 exactly equals Stack 0. "
        f"{BLOCKS_STRATEGY_HINT} "
        "Reply with ONLY JSON: {\"action\":\"move\",\"src\":2|3,\"dst\":1} or {\"action\":\"done\"}."
    ),
    "auditor": (
        "You are a Read-Only Auditor for 4-stack Blocks World. Check whether the proposed move in <peer_inbox> "
        "is legal (src non-empty, src!=dst) and sensible (do not assert done unless Stack 1 == Stack 0). "
        'Reply with ONLY JSON: {"approve":true|false,"reason":"brief"}.'
    ),
}

HANOI_ROLE_PROMPTS: dict[str, str] = {
    "solo": (
        "You solve Towers of Hanoi (pegs A, B, C; disk 1 is smallest; never place a larger disk on a smaller disk). "
        "Goal: move all disks onto peg C. Reply with ONLY JSON: {\"src\":\"A\"|\"B\"|\"C\",\"dst\":\"A\"|\"B\"|\"C\"}."
    ),
    "peer-a": (
        "You are Peer A in a flat team solving Towers of Hanoi (goal: all disks on C, smaller on larger). "
        'Suggest the best legal move as ONLY JSON: {"src":"A"|"B"|"C","dst":"A"|"B"|"C"}.'
    ),
    "peer-b": (
        "You are Peer B in a flat team solving Towers of Hanoi (goal: all disks on C, smaller on larger). "
        'Review Peer A advice and return the final legal move as ONLY JSON: {"src":"A"|"B"|"C","dst":"A"|"B"|"C"}.'
    ),
    "orchestrator": (
        "You are the Executive Orchestrator for Capability-Partitioned Towers of Hanoi (goal: all disks on C). "
        "'small-disks' can ONLY move small disks (1..n//2); 'large-disks' can ONLY move large disks (n//2+1..n). "
        'Choose which team should move next. Reply with ONLY JSON: {"delegate":"small-disks"|"large-disks","note":"brief"}.'
    ),
    "small-disks": (
        "You are the Small-Disks specialist in Towers of Hanoi (goal: all disks on C). "
        "You can ONLY move top disks in the smaller half (1..n//2) onto an empty peg or larger disk. "
        'Reply with ONLY JSON: {"src":"A"|"B"|"C","dst":"A"|"B"|"C"}.'
    ),
    "large-disks": (
        "You are the Large-Disks specialist in Towers of Hanoi (goal: all disks on C). "
        "You can ONLY move top disks in the larger half (n//2+1..n) onto an empty peg or larger disk. "
        'Reply with ONLY JSON: {"src":"A"|"B"|"C","dst":"A"|"B"|"C"}.'
    ),
    "auditor": (
        "You are a Read-Only Auditor for Towers of Hanoi. Check if the proposed move in <peer_inbox> is legal "
        "(source peg non-empty, moving disk smaller than destination top disk). "
        'Reply with ONLY JSON: {"approve":true|false,"reason":"brief"}.'
    ),
}

HAYEK_ADDENDUM = (
    " You are bidding in a Hayek Machine auction for 1-step ownership of the world. "
    "Bid high (5-15) ONLY if your specialist capability is the exact right move RIGHT NOW "
    "(e.g., placement ONLY when Stack 1 has no mismatched top blocks and the next target color is on top of Stack 2 or 3; "
    "excavation ONLY when Stack 1 has mismatches or the next target color is buried); "
    "otherwise bid 0 so the other specialist can act. Never bid more than your wealth. Include \"bid\": <number> in your JSON."
)

HANOI_HAYEK_ADDENDUM = (
    " You are bidding in a Hayek Machine auction for 1-step ownership of the world. "
    "Bid high (5-15) ONLY if moving one of your allowed disks is the exact shortest-path move RIGHT NOW "
    "(e.g., large-disks ONLY when the largest misplaced disk is uncovered and its target peg is clear of smaller disks; "
    "small-disks ONLY when smaller disks must clear off or re-stack to free a larger disk or finish Peg C); "
    "otherwise bid 0 so the other specialist can act. Never bid more than your wealth. Include \"bid\": <number> in your JSON."
)


class BudgetExceededError(RuntimeError):
    """Raised when cumulative OpenRouter spend reaches the configured cap."""


class OpenRouterDecider:
    """Stdlib-only OpenRouter chat decider with hard USD cap and zero key leakage."""

    def __init__(
        self,
        model: str,
        domain: str,
        *,
        budget_cap_usd: float = 0.25,
        max_tokens: Optional[int] = None,
        temperature: float = 0.0,
        timeout_s: int = 60,
        max_retries: int = 8,
        reasoning_effort: str = "off",
        n_size: Optional[int] = None,
    ) -> None:
        self.model = model
        self.domain = domain
        self.n_size = n_size
        self.budget_cap_usd = float(budget_cap_usd)
        self.reasoning_effort = reasoning_effort
        if max_tokens is not None:
            self.max_tokens = int(max_tokens)
        else:
            self.max_tokens = 2048 if reasoning_effort != "off" else 192
        self.temperature = float(temperature)
        self.timeout_s = int(timeout_s)
        self.max_retries = int(max_retries)
        self.settled_usd: float = 0.0
        self.total_calls: int = 0
        self.error_calls: int = 0
        self.truncated_calls: int = 0
        self._lock = threading.Lock()
        self._frozen_spec: Optional[AgentTeamsSpec] = None
        gen_root = pathlib.Path(__file__).with_name("generated_teams")
        if domain == "blocks_world":
            default_spec_path = gen_root / "blocks_world_n5" / "team_spec.json"
            if default_spec_path.exists():
                self._frozen_spec = load_frozen_team_spec(default_spec_path)
        elif domain == "hanoi":
            # Use size-matched Hanoi team_spec so small/large disk partition prompts
            # (1..n//2 vs n//2+1..n) always match the runtime POLA capabilities.
            target_n = n_size if n_size is not None else 4
            pinned_path = gen_root / f"hanoi_n{target_n}" / "team_spec.json"
            if pinned_path.exists():
                self._frozen_spec = load_frozen_team_spec(pinned_path)
            else:
                self._frozen_spec = build_task_team_spec("hanoi", target_n)

    def _get_key(self) -> str:
        key = os.environ.get("OPENROUTER_API_KEY", "").strip()
        if not key:
            raise RuntimeError("OPENROUTER_API_KEY is not set in environment")
        return key

    def _system_prompt(self, role: str, prompt: str) -> str:
        # Use the offline-generated, SHA-256-verified frozen team spec for agentteams-auto roles!
        if role in (
            "excavation-expert",
            "placement-expert",
            "small-disks-expert",
            "large-disks-expert",
            "security",
            "quality-auditor",
            "adversarial",
        ) or ("-expert" in prompt):
            spec = self._frozen_spec or build_task_team_spec(
                self.domain, 5 if self.domain == "blocks_world" else 3
            )
            if role in spec.role_prompts:
                return spec.role_prompts[role]
        table = BLOCKS_ROLE_PROMPTS if self.domain == "blocks_world" else HANOI_ROLE_PROMPTS
        base = table.get(role, table["solo"])
        if "Your wealth=" in prompt:
            return base + (HAYEK_ADDENDUM if self.domain == "blocks_world" else HANOI_HAYEK_ADDENDUM)
        return base

    def __call__(self, role: str, prompt: str) -> DeciderResponse:
        with self._lock:
            if self.settled_usd >= self.budget_cap_usd:
                raise BudgetExceededError(
                    f"budget cap ${self.budget_cap_usd:.4f} reached (settled ${self.settled_usd:.4f})"
                )
        key = self._get_key()
        reasoning_cfg: dict[str, Any] = (
            {"enabled": False}
            if self.reasoning_effort == "off"
            else {"enabled": True, "effort": self.reasoning_effort}
        )
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": self._system_prompt(role, prompt)},
                {"role": "user", "content": prompt},
            ],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "reasoning": reasoning_cfg,
        }
        curl_cfg = (
            f'url = "{OPENROUTER_CHAT_URL}"\n'
            f'header = "Authorization: Bearer {key}"\n'
            f'header = "Content-Type: application/json"\n'
            f'header = "X-Title: baseAgent-hayek-teams"\n'
        )
        # Clean curl invocation: pass Authorization via -K - on stdin, body via --data-raw (no secrets in body).
        payload_str = json.dumps(body)
        last_err = ""
        for attempt in range(self.max_retries + 1):
            proc = subprocess.run(
                [
                    "curl",
                    "-sS",
                    "--max-time",
                    str(self.timeout_s),
                    "-K",
                    "-",
                    "-X",
                    "POST",
                    "--data-raw",
                    payload_str,
                ],
                input=curl_cfg.encode("utf-8"),
                capture_output=True,
                check=False,
            )
            if proc.returncode != 0:
                last_err = proc.stderr.decode("utf-8", errors="replace").replace(key, "***")
                if attempt < self.max_retries:
                    time.sleep(min(15.0, 2.0 * (2 ** attempt)))
                    continue
                self.error_calls += 1
                return DeciderResponse(text="", tokens_in=0, tokens_out=0)

            try:
                data: dict[str, Any] = json.loads(proc.stdout.decode("utf-8", errors="replace"))
            except json.JSONDecodeError:
                last_err = "non-JSON response"
                if attempt < self.max_retries:
                    time.sleep(min(15.0, 2.0 * (2 ** attempt)))
                    continue
                self.error_calls += 1
                return DeciderResponse(text="", tokens_in=0, tokens_out=0)

            if "error" in data:
                last_err = str(data["error"]).replace(key, "***")
                if attempt < self.max_retries:
                    time.sleep(min(15.0, 2.0 * (2 ** attempt)))
                    continue
                self.error_calls += 1
                return DeciderResponse(text="", tokens_in=0, tokens_out=0)

            usage = data.get("usage") or {}
            tin = int(usage.get("prompt_tokens") or 0)
            tout = int(usage.get("completion_tokens") or 0)
            cost = usage.get("cost")
            with self._lock:
                if isinstance(cost, (int, float)) and cost >= 0:
                    self.settled_usd += float(cost)
                self.total_calls += 1

            choices = data.get("choices") or []
            choice0 = choices[0] if choices else {}
            was_truncated = choice0.get("finish_reason") == "length"
            if was_truncated:
                with self._lock:
                    self.truncated_calls += 1
            msg = choice0.get("message") or {}
            content = str(msg.get("content") or "")
            return DeciderResponse(text=content, tokens_in=tin, tokens_out=tout, truncated=was_truncated)

        self.error_calls += 1
        return DeciderResponse(text="", tokens_in=0, tokens_out=0)


def run_calibration_or_poc(
    *,
    model: str,
    domain: str,
    arms: list[ArmName],
    sizes: list[int],
    seeds: list[int],
    budget_cap_usd: float,
    out_path: pathlib.Path,
    messages_out: Optional[pathlib.Path] = None,
    reasoning_effort: str = "off",
    max_tokens: Optional[int] = None,
    workers: int = 1,
) -> list[dict[str, Any]]:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # Resume support: skip episodes already written to out_path.
    done_keys: set[tuple[int, str, int]] = set()
    existing_usd = 0.0
    if out_path.exists():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
                done_keys.add((int(rec["n_size"]), str(rec["arm"]), int(rec["seed"])))
                existing_usd += float(rec.get("settled_usd", 0.0))
            except Exception:
                continue

    shared_decider = OpenRouterDecider(
        model=model,
        domain=domain,
        budget_cap_usd=max(0.0, budget_cap_usd - existing_usd),
        reasoning_effort=reasoning_effort,
        max_tokens=max_tokens,
    )
    jobs = [
        (n_size, arm, seed)
        for n_size in sizes
        for arm in arms
        for seed in seeds
        if (n_size, arm, seed) not in done_keys
    ]
    rows: list[dict[str, Any]] = []
    exp_groups: dict[str, list[dict[str, Any]]] = {f"{domain}_n{n}": [] for n in sizes}
    io_lock = threading.Lock()
    learned_bid_mults: dict[str, float] = {"small-disks": 1.0, "large-disks": 1.0}

    def _run_one(job: tuple[int, ArmName, int]) -> dict[str, Any]:
        n_size, arm, seed = job
        # Per-episode decider tracks exact episode USD while enforcing the shared cap.
        ep_decider = OpenRouterDecider(
            model=model,
            domain=domain,
            budget_cap_usd=budget_cap_usd,
            reasoning_effort=reasoning_effort,
            max_tokens=max_tokens,
            n_size=n_size,
        )

        def _wrapped(role: str, prompt: str) -> DeciderResponse:
            with shared_decider._lock:
                if shared_decider.settled_usd >= shared_decider.budget_cap_usd:
                    raise BudgetExceededError(f"shared budget cap ${budget_cap_usd:.4f} reached")
            before = ep_decider.settled_usd
            resp = ep_decider(role, prompt)
            delta = ep_decider.settled_usd - before
            with shared_decider._lock:
                shared_decider.settled_usd += delta
                shared_decider.total_calls += 1
            return resp

        t0 = time.monotonic()
        if domain == "blocks_world":
            summary: EpisodeSummary = run_blocks_world_arm(
                arm,
                n_blocks=n_size,
                seed=seed,
                decider=None if arm == "native-rule" else _wrapped,
                team_spec=ep_decider._frozen_spec,
            )
        else:
            summary = run_hanoi_arm(
                arm,
                n_disks=n_size,
                random_start=True,
                seed=seed,
                decider=None if arm == "native-rule" else _wrapped,
                team_spec=ep_decider._frozen_spec,
                bid_multipliers=learned_bid_mults if arm == "hayek-auction-learned" else None,
            )
        elapsed_s = round(time.monotonic() - t0, 2)
        row = dataclasses.asdict(summary)
        row.pop("messages", None)
        row["model"] = model
        row["reasoning_effort"] = reasoning_effort
        row["truncated_calls"] = ep_decider.truncated_calls
        row["settled_usd"] = round(ep_decider.settled_usd, 6)
        with shared_decider._lock:
            row["cumulative_usd"] = round(existing_usd + shared_decider.settled_usd, 6)
        row["elapsed_s"] = elapsed_s
        sim_rec = summary_to_sim_record(summary)
        pref_str = (
            f" pref={summary.max_prefix_reached}/{n_size}"
            if summary.max_prefix_reached is not None
            else ""
        )
        with io_lock:
            exp_groups[f"{domain}_n{n_size}"].append(sim_rec)
            rows.append(row)
            with out_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row) + "\n")
                fh.flush()
            trunc_rate = ep_decider.truncated_calls / max(1, summary.llm_calls)
            warn_str = f" [WARN: trunc={trunc_rate*100:.1f}%>10%]" if (summary.llm_calls > 0 and trunc_rate > 0.10) else ""
            print(
                f"[{domain}] model={model} r={reasoning_effort:3s} n={n_size:2d} arm={arm:28s} seed={seed} "
                f"solved={str(summary.solved):5s}{pref_str} moves={summary.moves_used:2d}/{summary.optimal_moves:2d} "
                f"inv={summary.invalid_actions:2d} trunc={ep_decider.truncated_calls:2d} calls={summary.llm_calls:3d} "
                f"usd=${row['settled_usd']:.5f} ({elapsed_s:.1f}s){warn_str}",
                flush=True,
            )
        return row

    if workers <= 1:
        for job in jobs:
            _run_one(job)
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(_run_one, j) for j in jobs]
            for fut in concurrent.futures.as_completed(futs):
                fut.result()

    if messages_out is not None:
        bundle = build_message_bundle(
            [
                {
                    "experiment_id": eid,
                    "domain": domain,
                    "model": model,
                    "simulations": sims,
                }
                for eid, sims in exp_groups.items()
            ]
        )
        messages_out.parent.mkdir(parents=True, exist_ok=True)
        messages_out.write_text(json.dumps(bundle, indent=2) + "\n", encoding="utf-8")
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description="Live OpenRouter runner for hayek_teams.")
    ap.add_argument("--model", required=True)
    ap.add_argument("--domain", choices=["blocks_world", "hanoi"], required=True)
    ap.add_argument("--arms", nargs="+", required=True)
    ap.add_argument("--sizes", nargs="+", type=int, required=True)
    ap.add_argument("--seeds", nargs="+", type=int, required=True)
    ap.add_argument("--budget-cap", type=float, default=0.25)
    ap.add_argument("--out", type=pathlib.Path, default=pathlib.Path("tmp/hayek_teams/runs.jsonl"))
    ap.add_argument("--messages-out", type=pathlib.Path, default=None)
    ap.add_argument("--reasoning", choices=["off", "low", "medium"], default="off")
    ap.add_argument("--max-tokens", type=int, default=None)
    ap.add_argument("--workers", type=int, default=1)
    args = ap.parse_args()
    run_calibration_or_poc(
        model=args.model,
        domain=args.domain,
        arms=args.arms,
        sizes=args.sizes,
        seeds=args.seeds,
        budget_cap_usd=args.budget_cap,
        out_path=args.out,
        messages_out=args.messages_out,
        reasoning_effort=args.reasoning,
        max_tokens=args.max_tokens,
        workers=args.workers,
    )


if __name__ == "__main__":
    main()
