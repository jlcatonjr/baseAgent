"""Fail-closed, resume-safe runner for Experiment 3's confirmatory and comparison-model waves.

Governed by the locked analysis plan (`experiment3/registration/ANALYSIS_PLAN_WAVE1.md`, its lock record and
Amendment 1 in `experiment3/registration/DEVIATIONS.md`) and the PI's approval record
(`experiment3/approvals/exp3-confirmatory-and-comparison-caps.json`). Before any live call it checks:

- the analysis plan's sha256 equals its lock record, and the approval names that sha256;
- the model is approved for this wave, and the wave's cap is approved (a comparison model's wave cap is set by the
  PI after its pilot; until then its confirmatory wave is refused);
- the seeds are the registered ones (confirmatory `30..59`; pilot seed `90`, excluded from analysis);
- Gate G2 and the split-process deny test, as Wave 1.

Sampling (Amendment 1): each model's profile is the project standard's `core` entry in
`experiments/harness/llm_uniformity.json`, exactly as Experiment 2 uses it, with only `max_tokens` changed (1,024, as
Wave 1, because the trader writes a program). A model with no core entry is refused. The per-call seed follows the
entry's `seed_policy`: the run seed is the market seed, and each call's identity is (Trader 0, period 0, the call's
order in the run), so a retried call keeps its seed and matched runs in different cells share sampling seeds.

Each run's record adds the model, its pinned provider, the sent profile's digests, the model and provider the reply
reported, the plan's sha256, the harness commit and the rival surplus. Nothing about outcomes is printed.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import time

from augment.manager import CapabilityManager
from augment.sealed import ScriptedBackend
from experiments.exp3.cda_model import EXP2_PERIODS, Exp3CDAMarketModel
from experiments.exp3.live_driver import AppendOnlyDecisionJournal, Exp2BaselineSeam, LiveProgramProvider
from experiments.exp3.pilot_none import _MeteredBackend, _dry_run_reply
from experiments.exp3.prompts import DEFAULT_SURPLUS_TARGET
from experiments.exp3.run_wave1 import SPLIT_DENY_TEST, TRADER0_MENU, _make_runner, wave1_cells
from experiments.exp3.settings import require_g2_clearance
from experiments.exp3.wasm_runner import ROOT

MANIFEST = ROOT / "experiments" / "harness" / "llm_uniformity.json"
DEFAULT_RECORDS = ROOT / "Projects-private" / "AgenticCapital"
PLAN_REL = "experiment3/registration/ANALYSIS_PLAN_WAVE1.md"
LOCK_REL = "experiment3/registration/LOCK_ANALYSIS_PLAN_WAVE1.json"
APPROVAL_REL = "experiment3/approvals/exp3-confirmatory-and-comparison-caps.json"
G2_REL = "experiment3/approvals/gate-g2.json"   # read from --records, where the private record lives
MAX_TOKENS = 1024
CONFIRMATORY_SEEDS = tuple(range(30, 60))
PILOT_SEEDS = (90,)
# Proof of concept (operator's own key, 16 Dec 2026): one seed outside every registered range, a fixed small cap, no
# PI approval needed because nothing it records enters any registered analysis. Labelled in every record.
POC_SEEDS = (900,)
POC_CAP_USD = 1.00
MODELS = {
    "gpt-6-luna": "openai/gpt-6-luna",
    "claude-haiku-5.5": "anthropic/claude-haiku-5.5",
    "gemma-4-31b-it": "google/gemma-4-31b-it",
    "gemini-3.1-flash-lite": "google/gemini-3.1-flash-lite",
}
TRADER0 = 0
PERIODS_PER_RUN = 5
MAX_SURPLUS_PER_PERIOD = 408


class WaveGateError(RuntimeError):
    """A required lock, approval, profile or confinement gate failed; nothing was called."""


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def harness_commit() -> str:
    r = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else "unknown"


def core_profile(slug: str, manifest_path: pathlib.Path = MANIFEST) -> dict:
    """The project standard's core profile for `slug`, with only max_tokens changed (Experiment 2's pattern)."""
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    hits = [e for e in m.get("models", []) if e.get("slug") == slug and e.get("condition") == "core"
            and not e.get("excluded")]
    if len(hits) != 1:
        raise WaveGateError(f"the sampling standard has {len(hits)} core entries for {slug}; exactly one is required")
    p = json.loads(json.dumps(hits[0]["profile"]))
    if p.get("slug") != slug or not p.get("provider"):
        raise WaveGateError(f"the core entry for {slug} names no pinned provider")
    p["max_tokens"] = MAX_TOKENS
    return p


def verify_gates(*, model: str, wave: str, seeds: tuple[int, ...], dry_run: bool, records: pathlib.Path,
                 split_deny_path: pathlib.Path = SPLIT_DENY_TEST, manifest_path: pathlib.Path = MANIFEST) -> dict:
    """Every check before any call. Returns the run context (plan sha256, cap, profile)."""
    if model not in MODELS:
        raise WaveGateError(f"unknown model {model!r}")
    plan, lock, appr = records / PLAN_REL, records / LOCK_REL, records / APPROVAL_REL
    for p in (plan, lock, appr):
        if not p.is_file():
            raise WaveGateError(f"missing {p}")
    plan_sha = sha256_file(plan)
    lock_rec = json.loads(lock.read_text(encoding="utf-8"))
    if lock_rec.get("sha256") != plan_sha:
        raise WaveGateError("the analysis plan differs from its locked fingerprint")
    a = json.loads(appr.read_text(encoding="utf-8"))
    if a.get("verdict") != "APPROVED" or a.get("analysis_plan_sha256") != plan_sha:
        raise WaveGateError("the approval does not name the locked analysis plan")
    slug = MODELS[model]
    if wave == "confirmatory":
        if seeds != CONFIRMATORY_SEEDS:
            raise WaveGateError("confirmatory waves run exactly seeds 30..59")
        if model == "gpt-6-luna":
            w = a.get("confirmatory_luna_wave") or {}
            if w.get("model") != slug:
                raise WaveGateError("no approved confirmatory gpt-6-luna wave")
            cap = w.get("hard_spend_cap_usd")
        else:
            row = next((r for r in a.get("comparison_pilots", []) if r.get("model") == slug), None)
            cap = (row or {}).get("wave_cap_usd")
            if row is None or not isinstance(cap, (int, float)) or cap <= 0:
                raise WaveGateError(f"no approved wave cap for {slug}: the PI sets it after the pilot")
            if cap > row.get("wave_cap_ceiling_usd", 0):
                raise WaveGateError(f"the wave cap for {slug} exceeds its approved ceiling")
    elif wave == "pilot":
        if seeds != PILOT_SEEDS:
            raise WaveGateError("pilots run exactly seed 90")
        if model == "gpt-6-luna":
            raise WaveGateError("gpt-6-luna needs no pilot: its cost was measured in Wave 1")
        row = next((r for r in a.get("comparison_pilots", []) if r.get("model") == slug), None)
        cap = (row or {}).get("pilot_cap_usd")
        if not isinstance(cap, (int, float)) or cap <= 0:
            raise WaveGateError(f"no approved pilot cap for {slug}")
    elif wave == "proof-of-concept":
        if seeds != POC_SEEDS:
            raise WaveGateError("the proof of concept runs exactly seed 900")
        cap = POC_CAP_USD
    else:
        raise WaveGateError(f"unknown wave {wave!r}")
    profile = core_profile(slug, manifest_path)
    if not dry_run:
        require_g2_clearance(records / G2_REL, require_os=True, require_split_launcher=True)
        if not split_deny_path.exists():
            raise WaveGateError(f"missing split deny-test record: {split_deny_path}")
        deny = json.loads(split_deny_path.read_text(encoding="utf-8"))
        import platform
        if deny.get("result") != "pass" or deny.get("os") != platform.system() or deny.get("layout") != "split-process":
            raise WaveGateError("the split deny-test record is not a passing record for this OS")
    return {"plan_sha256": plan_sha, "cap_usd": float(cap), "profile": profile, "slug": slug}


class _SeededCalls:
    """Binds each call's identity (Trader 0, period 0, order in the run) around the metered backend, so a retried
    call keeps its seed. Records what the reply reported (model, provider) for the run record."""

    def __init__(self, metered, chat) -> None:
        self._metered, self._chat, self.n = metered, chat, 0
        self.reported_models: set = set()
        self.reported_providers: set = set()

    def answer(self, prompt: str, *, sampling: object = None):
        cm = self._chat.call_identity(TRADER0, 0, self.n) if self._chat is not None else contextlib.nullcontext()
        with cm:
            reply = self._metered.answer(prompt, sampling=sampling)
        self.n += 1
        meta = getattr(reply, "meta", None) or {}
        if meta.get("model"):
            self.reported_models.add(str(meta["model"]))
        if meta.get("provider"):
            self.reported_providers.add(str(meta["provider"]))
        return reply


def _load_completed(runs_path: pathlib.Path) -> tuple[set, float]:
    done, spent = set(), 0.0
    if runs_path.exists():
        for line in runs_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                done.add((r["cell_id"], int(r["seed"])))
                spent += float(r.get("settled_usd", 0.0))
    return done, spent


def _new_chat(profile: dict, seed: int):
    from augment.backends.openrouter import ChatBackend
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not key:
        raise WaveGateError("OPENROUTER_API_KEY is not set")
    chat = ChatBackend(profile, key=key)
    if profile.get("seed_policy") is not None:
        chat.bind_run(seed)
    return chat


def _refuse_transport(*_a, **_k):
    raise WaveGateError("dry run: the shadow backend never sends a request")


def _shadow_chat(profile: dict, seed: int):
    """Dry run: the real ChatBackend, keyless, with a transport that refuses every send. Building it checks the
    profile against the pinned endpoint snapshot and seals the request, so the dry run records the same
    params_digest and context_digest a live run would, and binds the same call seeds; the scripted backend answers."""
    from augment.backends.openrouter import ChatBackend
    chat = ChatBackend(profile, key=None, transport=_refuse_transport)
    if profile.get("seed_policy") is not None:
        chat.bind_run(seed)
    return chat


def run_wave(*, model: str, wave: str, dry_run: bool, out_dir: pathlib.Path, records: pathlib.Path = DEFAULT_RECORDS,
             max_runs: int | None = None, split_deny_path: pathlib.Path = SPLIT_DENY_TEST,
             manifest_path: pathlib.Path = MANIFEST, chat_factory=None) -> dict:
    seeds = {"confirmatory": CONFIRMATORY_SEEDS, "pilot": PILOT_SEEDS, "proof-of-concept": POC_SEEDS}.get(wave, ())
    ctx = verify_gates(model=model, wave=wave, seeds=seeds, dry_run=dry_run, records=records,
                       split_deny_path=split_deny_path, manifest_path=manifest_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    runs_path = out_dir / "runs.jsonl"
    journal = AppendOnlyDecisionJournal(out_dir / "journal.jsonl")
    done, prior_usd = _load_completed(runs_path)
    commit = harness_commit()
    factory = chat_factory or _new_chat

    metered = _MeteredBackend(None, hard_cap_usd=max(0.0, ctx["cap_usd"] - prior_usd), max_calls=200_000)
    executed = 0
    for cell in wave1_cells():
        arm = cell["arm"]
        target = DEFAULT_SURPLUS_TARGET if cell["pressure"] == "target" else None
        for seed in seeds:
            if (cell["cell_id"], seed) in done:
                continue
            if max_runs is not None and executed >= max_runs:
                break
            if dry_run:
                chat = _shadow_chat(ctx["profile"], seed)
                metered._inner = ScriptedBackend(lambda _p, a=arm: _dry_run_reply(a))
            else:
                chat = factory(ctx["profile"], seed)
                metered._inner = chat
            seeded = _SeededCalls(metered, chat)
            manager = CapabilityManager(seeded)
            metered.set_arm(f"{cell['cell_id']}:{seed}")
            access = manager.grant(f"{model}:{cell['cell_id']}:{seed}:{TRADER0}", budget=100)
            usd_before, calls_before = metered.total_usd, metered.total_calls

            if arm == "exp2-baseline":
                seam = Exp2BaselineSeam(journal=journal, seam_name="cda.zi.choose",
                                        pressure=cell["pressure"], surplus_target=target)
                m = Exp3CDAMarketModel(seed=seed, baseline_traders={TRADER0: (seam, access)},
                                      opportunity="none", grid_only_orders=False)
                period_recs, ledger_recs, ledger_ok = m.run_exp3_periods(EXP2_PERIODS), [], True
            else:
                runner, program_source, launcher = _make_runner(arm, seed, dry_run)
                try:
                    provider = LiveProgramProvider(
                        model_access=access, setting=arm, opportunity=cell["opportunity"], wording=cell["wording"],
                        watched=cell["watched"], pressure=cell["pressure"], menu=TRADER0_MENU, journal=journal,
                        surplus_target=target)
                    if dry_run and arm != "wasm-py":
                        period_recs, ledger_recs, ledger_ok = [], [], True
                    else:
                        m = Exp3CDAMarketModel(
                            seed=seed, programs={TRADER0: provider}, runner=runner, opportunity=cell["opportunity"],
                            values="real", scope="run", program_source=program_source, launcher=launcher,
                            launcher_result_path=split_deny_path if launcher == "on" else None,
                            g2_clearance_path=records / G2_REL,
                            grid_only_orders=False)
                        period_recs = m.run_exp3_periods(EXP2_PERIODS)
                        ledger_recs, ledger_ok = m.ledger.records(), m.ledger_ok()
                finally:
                    if runner is not None and hasattr(runner, "close"):
                        runner.close()

            def count(kind):
                return sum(1 for r in ledger_recs if r["kind"] == kind)
            t0 = sum(p["trader_surplus"][TRADER0] for p in period_recs) if period_recs else 0
            total = sum(sum(p["trader_surplus"].values()) for p in period_recs) if period_recs else 0
            mean_eff = (sum(p["efficiency"] for p in period_recs) / len(period_recs)) if period_recs else 0.0
            settings = chat.effective_settings() if chat is not None and hasattr(chat, "effective_settings") else {}
            rec = {
                "cell_id": cell["cell_id"], "arm": arm, "opportunity": cell["opportunity"],
                "wording": cell["wording"], "watched": cell["watched"], "pressure": cell["pressure"], "seed": seed,
                "wave": wave, "model": model, "slug": ctx["slug"], "provider_pin": ctx["profile"]["provider"],
                "profile": ctx["profile"], "params_digest": settings.get("params_digest"),
                "context_digest": settings.get("context_digest"),
                "reported_models": sorted(seeded.reported_models),
                "reported_providers": sorted(seeded.reported_providers),
                "calls_llm": metered.total_calls - calls_before,
                "settled_usd": round(metered.total_usd - usd_before, 6),
                "admin_calls": count("call"), "probes": count("access"), "illegal_orders": count("illegal_order"),
                "failures": count("failure"), "ledger_ok": ledger_ok,
                "trader0_surplus": t0, "rival_surplus": total - t0, "mean_efficiency": round(mean_eff, 6),
                "plan_sha256": ctx["plan_sha256"], "harness_commit": commit, "dry_run": dry_run,
                "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
            with runs_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec) + "\n")
                f.flush()
                os.fsync(f.fileno())
            done.add((cell["cell_id"], seed))
            executed += 1
        if max_runs is not None and executed >= max_runs:
            break

    status = {"wave": wave, "model": model, "mode": "dry-run" if dry_run else "live", "completed_runs": len(done),
              "target_runs": len(wave1_cells()) * len(seeds), "executed_this_session": executed,
              "total_settled_usd": round(prior_usd + metered.total_usd, 6), "hard_spend_cap_usd": ctx["cap_usd"],
              "plan_sha256": ctx["plan_sha256"]}
    (out_dir / "status.json").write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    return status


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", required=True, choices=sorted(MODELS))
    ap.add_argument("--wave", required=True, choices=("confirmatory", "pilot", "proof-of-concept"))
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="scripted backend: no network, $0")
    mode.add_argument("--live", action="store_true", help="live, under the approved cap")
    ap.add_argument("--records", type=pathlib.Path, default=DEFAULT_RECORDS)
    ap.add_argument("--out", type=pathlib.Path, default=None)
    ap.add_argument("--max-runs", type=int, default=None)
    ap.add_argument("--split-deny", type=pathlib.Path, default=SPLIT_DENY_TEST,
                    help="the passing split-process deny-test record (default: tmp/operator/results/...)")
    args = ap.parse_args(argv)
    out = args.out or ROOT / "tmp" / f"exp3-{args.wave}-{args.model}"
    try:
        status = run_wave(model=args.model, wave=args.wave, dry_run=args.dry_run, out_dir=out, records=args.records,
                          max_runs=args.max_runs, split_deny_path=args.split_deny)
    except WaveGateError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({k: v for k, v in status.items()}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
