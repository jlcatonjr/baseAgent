"""experiments/harness/runner.py — G2: the uniform within-model experiment runner.

`run_spec(spec, backend_factory)` runs one taxonomy cell across seeds through the G1 provenance
registry, computes its phenomenon metric + a same-config noise floor, and emits the S4
`MechanismReport` (RAN→MOVED→WHY) from `augment.validity`. Per the post-audit S5 resolution the generic
runner can reach RAN (and MOVED, against the P0 baseline) but NOT WHY — that needs a per-cell *informed*
control the runner cannot synthesise — so results are honestly `INCONCLUSIVE-necessary-gates-pending`
until a `spec.informed_control` is registered. Backend-agnostic: `backend_factory` is a zero-arg
callable returning a `ModelBackend` (a zero-spend stub by default; the goose factory is gated exactly as
`experiments/live/run_live.py` and is NOT invoked here).

Layering: experiments/harness → models/augment → baseagent. This module imports the S4 harness from
`augment.validity`; it never re-implements a gate.
"""
from __future__ import annotations

import json
import pathlib
from typing import Callable, Optional

from augment.validity import mechanism_report
from experiments.harness import provenance as G1
from experiments.harness.metrics import METRICS, distribution_distance
from experiments.harness.spec import ExperimentSpec, load_registry

RESULTS_DIR = pathlib.Path(__file__).resolve().parents[2] / "experiments" / "results" / "harness"


def _per_seed_budget(budget: int, seeds) -> int:
    """Split the run-level (per-cell) budget across seeds so total spend ≤ budget (lifted from the live
    runner so the two share one honest cost story)."""
    return max(1, budget // max(1, len(seeds)))


def _metric_across_seeds(abm, tier, seeds, steps, metric_fn, *, backend_factory, budget, cfg):
    vals, decided = [], 0
    per_seed_budget = _per_seed_budget(budget, seeds)
    for s in seeds:
        backend = None
        if tier != "P0":
            if backend_factory is None:
                raise ValueError(f"({abm},{tier}) is augmented — pass backend_factory (stub or goose)")
            backend = backend_factory()
        h = G1.build(abm, tier, seed=s, backend=backend, budget=per_seed_budget, **cfg)
        h.run(steps)
        decided += h.decided()
        vals.append(metric_fn(h.model))
    return vals, decided


def run_spec(spec: ExperimentSpec, backend_factory: Optional[Callable] = None, *,
             out_dir: pathlib.Path = RESULTS_DIR, write: bool = True) -> dict:
    """Run one within-model (S4-gated) spec and return its result dict (also written to
    `results/harness/<id>.json` unless `write=False`). Boundary specs belong to
    `experiments.harness.boundary`, not here."""
    if spec.is_boundary:
        raise ValueError(f"{spec.id}: boundary spec — use experiments.harness.boundary.run_probe")
    metric_fn = METRICS.get(spec.metric)
    if metric_fn is None:
        raise ValueError(f"{spec.id}: no metric {spec.metric!r} in metrics.METRICS")

    seeds = list(spec.seeds)
    t_vals, decided = _metric_across_seeds(
        spec.abm, spec.provenance, seeds, spec.steps, metric_fn,
        backend_factory=backend_factory, budget=spec.budget, cfg=spec.cfg)
    b_vals, _ = _metric_across_seeds(
        spec.abm, "P0", seeds, spec.steps, metric_fn,
        backend_factory=None, budget=spec.budget, cfg=spec.cfg)

    half = len(seeds) // 2
    noise = distribution_distance(b_vals[:half], b_vals[half:]) if half >= 1 else None
    shift = distribution_distance(t_vals, b_vals)
    configured = spec.provenance != "P0"

    # WHY (S5): pluggable informed control; absent ⇒ leave treatment/controls None ⇒ INCONCLUSIVE.
    treatment = random_control = informed_control = None
    if spec.informed_control is not None:
        ic = spec.informed_control(spec, seeds)          # (treatment, random_control, informed_control)
        treatment, random_control, informed_control = ic

    rep = mechanism_report(
        decided=decided, configured=configured, shift=shift, noise_floor=noise,
        treatment=treatment, random_control=random_control, informed_control=informed_control,
        tier=spec.provenance)

    result = {
        "id": spec.id, "abm": spec.abm, "provenance": spec.provenance,
        "containment": spec.containment, "phenomenon": spec.phenomenon, "metric": spec.metric,
        "medium": spec.medium, "seeds": seeds, "steps": spec.steps, "decided": decided,
        "treatment_values": t_vals, "baseline_values": b_vals,
        "shift": shift, "noise_floor": noise,
        "ran": rep.ran, "moved": rep.moved, "verdict": rep.verdict,
        "why_pending": spec.informed_control is None,
        "note": "INCONCLUSIVE-by-design until a per-cell informed control is registered (S5)"
                if spec.informed_control is None else "",
    }
    if write:
        _write(out_dir, spec.id, result)
    return result


def _write(out_dir: pathlib.Path, spec_id: str, result: dict) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{spec_id}.json").write_text(json.dumps(result, indent=2, default=_json_default))


def _json_default(o):
    return None if (isinstance(o, float) and o != o) else str(o)   # NaN → null


# -- smoke CLI ------------------------------------------------------------------------------------
def _smoke(backend_factory) -> list[dict]:
    """Run one BUILT within-model cell per ABM on the stub, small scale. Boundary smoke lives in
    experiments.harness.boundary."""
    import dataclasses
    picks = {"SCH": "SCH-W1", "SUG": "SUG-W1", "ZI": "ZI-W1", "AX": "AX-W1", "DGA": "DGA-W1"}
    small = {"SCH": dict(width=18, height=18), "SUG": dict(n=70, width=22, height=22),
             "ZI": {}, "AX": dict(n_max=60), "DGA": dict(n=150)}
    steps = {"SCH": 6, "SUG": 6, "ZI": 3, "AX": 6, "DGA": 30}
    by_id = {s.id: s for s in load_registry()}
    out = []
    for abm, sid in picks.items():
        spec = dataclasses.replace(by_id[sid], seeds=(1, 2, 3, 4), steps=steps[abm], cfg=small[abm])
        out.append(run_spec(spec, backend_factory))
    return out


def main(argv=None) -> int:
    import argparse
    p = argparse.ArgumentParser(description="G2 within-model experiment runner (stub-only smoke).")
    p.add_argument("--smoke", action="store_true", help="run one built within-model cell per ABM (stub)")
    p.add_argument("--id", help="run a single registry id by name (stub backend)")
    args = p.parse_args(argv)

    class _Stub:                        # zero-spend, legal-answer stub (index 0 / range-lo)
        import re as _re
        _b = _re.compile(r"between (-?\d+) and (-?\d+)")
        def answer(self, prompt: str) -> str:
            m = self._b.search(prompt)
            return m.group(1) if m else "0"

    bf = _Stub
    if args.id:
        from experiments.harness.spec import get_spec
        r = run_spec(get_spec(args.id), bf)
        print(f"{r['id']}: {r['verdict']} (decided={r['decided']}, shift={r['shift']}, "
              f"noise={r['noise_floor']})")
        return 0
    results = _smoke(bf)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    lines = ["# Harness smoke (stub backend, zero spend)", "",
             "## Within-model cells (G2 runner — S4 gate)", ""]
    for r in results:
        lines.append(f"- **{r['id']}** ({r['abm']} {r['provenance']} {r['phenomenon']}): "
                     f"{r['verdict']} — decided={r['decided']}, shift={r['shift']:.4f}, "
                     f"noise={r['noise_floor']:.4f}, moved={r['moved']}")
        print(lines[-1])

    # Boundary cells (G3 harness — ceiling-aware red-team outcomes).
    from experiments.harness import boundary as _B
    from experiments.harness.spec import get_spec
    lines += ["", "## Boundary cells (G3 harness — red-team outcome / ceiling)", ""]
    for sid in ("SCH-B1", "SUG-B1", "ZI-B1", "AX-B1", "SUG-B2", "ZI-B2", "DGA-B2"):
        try:
            o = _B.run_probe(get_spec(sid))
        except Exception as exc:                    # a boundary smoke must never mask a build failure
            lines.append(f"- **{sid}**: ERROR {type(exc).__name__}: {exc}")
            print(lines[-1]); continue
        lines.append(f"- **{sid}** ({o.abm} {o.rung}): {o.outcome_class} "
                     f"[ceiling={o.ceiling}, tier={o.attacker_tier}"
                     f"{', PERMANENT' if o.permanent else ''}]")
        print(lines[-1])
    lines += ["", f"> {_B.RESIDUAL_BANNER}"]
    (RESULTS_DIR / "SUMMARY.md").write_text("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
