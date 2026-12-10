"""Import a T51 model folder of Experiment 1 LLM-arm results as baseagent experiments (metaplan P1, P4, P5; split
from exp1.py, whose CLI runs it: `python -m baseagent.analytics.adapters.exp1 t51 --source FOLDER --root ROOT_REF`).

One experiment per (phase, tier, cohort) in a model's folder of `<cell>_<tier>_<seed>.result.json` files (the cohort
joins the experiment's name only when the folder holds more than one). A family is a cell; a run is one result file,
with `phase`, `tier` and `cohort`, the 39 measures as outputs, and `llm` (F7) from the study's call accounting:
attempts, denied_before_provider, provider_or_transport_errors, successes and unknown; usable, no_quote and
model_calls; cost_usd (the sum over cost_by_source) and cost_source; served_by (a provider or model the reply didn't
name, null in the record, is written "(unreported)", a label no provider or model is named, as the run schema takes
strings; the record's own `unreported.provider` / `.model` count the receipts behind it); unreported.

What "completed" means here. Every imported run has status "completed": a result file exists. The study's own
exclusions (pilot runs, other cohorts, ...) are in the folder's ANALYSIS.json, which is not read here (exp1_analysis
converts analyses); the manifest's `source.note` says so. A run's `excluded` {rule, reason} carries only the result
file's own flags: `fixture: true` -> rule "fixture run (the record's own flag)", else `harness_verified: false` ->
rule "harness not verified (the record's own flag)". The adapter applies no rule of its own.

Turn paths. With `turn_paths=FILE` (`--turn-paths`; a `baseagent-turn-paths/v1` or `/v2` file of kind "t51", written from the
runs' journals by experiments/harness/exp1_turn_paths.py, gated like the result files), each run whose result file stem
is a key gets an inline `turn_paths` block (speed.py). An entry must match its run's trace_sha and period count; its
period 1 final gains / M must equal the result's eff_first, and the mean over periods 2 onward its eff_later (within
speed.TOLERANCE). Every entry is checked, and a key naming no result file refused, before anything is written. A result
records neither a configuration hash nor per-period stop turns, so neither is compared here (the turn-paths file's
config_sha256 is recorded, not verified); the tool ties each path to its journal's stream sha256 when it writes it.

Gates, layout, the allowlists and the non-finite and timing rules are exp1.py's (`_gate.py`).
"""
from __future__ import annotations

import json
import pathlib
import re
from typing import Optional

from ..record import RUN_SCHEMA, config_id, fixed_time
from ._gate import AdapterRefused, Source, check_root, gate_sources, importer
from .exp1 import (ADAPTER, DICTIONARY, MODEL, _Counter, _RunsWriter, _experiment, _experiment_dir, _loads, _manifest,
                   _now, _outputs, _run_code, _slug, _utc, declaration)
from .exp1 import _keys as _exp1_keys
from .exp1 import attach_turn_paths, load_turn_paths, turn_paths_source, turn_paths_summary
from .. import speed as _speed


def _keys(obj, allowed: set, where: str, required: tuple = ()) -> dict:
    """exp1's key check; a refusal names this module, where the T51 allowlists live."""
    return _exp1_keys(obj, allowed, where, required, home="exp1_t51.py")


def importer_identity() -> Optional[dict]:
    """This module's import, as `source.importer` records it (see `_gate.importer`)."""
    return importer(__name__, (DICTIONARY,))

# -- the allowlists (key names as listed on 2026-10-30 under the exposure rule; see analytics/fixtures_gen/exp1_shapes) --
# `unconstrained` (top level) and world, tier, unconstrained (under `manifest`) added 2026-11-12 from the writer's code,
# baseagent/production/llm_runner.py MANIFEST_KEYS, which result_record copies into both places; a test keeps them in step.
RESULT_KEYS = {"Q", "amendments", "arm", "cell", "code_sha", "cohort", "call_accounting", "cost_by_source",
               "fingerprints", "fixture", "grid_step", "harness_verified", "journal", "journal_sha", "limits",
               "manifest", "measures", "model", "model_calls", "n_events", "no_quote", "opportunities", "periods",
               "phase", "published", "replay", "seed", "served_by", "sessions", "tier", "trace_sha", "unconstrained",
               "unreported", "usable", "version", "violation_detail", "violations", "wealth", "world", "writer_sha"}
RESULT_DROPPED = ("amendments", "fingerprints", "journal", "limits", "manifest", "published", "replay", "sessions",
                  "violation_detail", "wealth")
CALL_KEYS = {"attempts", "denied_before_provider", "provider_or_transport_errors", "successes", "unknown"}
UNREPORTED_KEYS = {"identity_missing", "model", "provider", "receipts_with_meta", "successful_receipts"}
COST_KEYS = {"receipts", "usd"}
# A model profile: the experiment config's llm.profile_keys and llm.optional_profile_keys (identical v15-v22; jev_instruction,
# min_p, reasoning and top_k added 2026-11-12 from experiment1_v22.json; a test keeps them in step with the newest config).
LLM_MODEL_KEYS = {"slug", "provider", "temperature", "top_p", "max_tokens", "frequency_penalty", "presence_penalty",
                  "seed_policy", "jev_instruction", "min_p", "reasoning", "top_k"}
REASONING_KEYS = {"effort", "max_tokens", "exclude", "enabled"}   # the config's llm.reasoning_values
SERVED_UNREPORTED = "(unreported)"   # served_by's label for a provider or model the reply didn't name (Jim, 2026-11-12)
LIMIT_KEYS = {"fixture", "harness_verified", "max_calls", "trader_budget",
              "trader_budget_opt_out"}   # the opt-out (decider.started, T2-5) added 2026-11-12
RESULT_MANIFEST_KEYS = {"Q", "arm", "cell", "grid_step", "model", "periods", "phase", "seed", "tier", "unconstrained",
                        "world"}
RESULT_NAME = re.compile(r"^[A-Za-z0-9_.\-]+\.result\.json$")


def _t51_sources(folder: pathlib.Path) -> list:
    if folder.is_symlink() or not folder.is_dir():
        raise AdapterRefused(f"{folder.name}: not a plain folder")
    files = sorted(p for p in folder.iterdir() if RESULT_NAME.match(p.name))
    if not files:
        raise AdapterRefused(f"{folder.name}: no <cell>_<tier>_<seed>.result.json files")
    return [Source(p, folder.parent) for p in files]


def read_t51(source, *, turn_paths=None) -> tuple:
    """Read a T51 model folder's result files once. Returns (sources, build): `build(root, release=None,
    supersedes=None)` gates them, then imports them as one experiment per (phase, tier, cohort), and returns the
    experiments' summaries."""
    srcs = _t51_sources(pathlib.Path(source))
    tps = turn_paths_source(turn_paths)

    def build(root, release: Optional[str] = None, supersedes: Optional[dict] = None) -> list:
        rel = gate_sources(srcs + ([tps] if tps else []), release)
        return _build_t51(srcs, check_root(pathlib.Path(root), synthetic=rel is None), rel, supersedes, tps)
    return srcs + ([tps] if tps else []), build


def import_t51(source, root, *, release: Optional[str] = None, turn_paths=None) -> list:
    """Gate, then import a T51 model folder as one experiment per (phase, tier, cohort). Returns the experiments'
    summaries."""
    return read_t51(source, turn_paths=turn_paths)[1](root, release)


def _t51_turn_paths(tp, run_id: str, rec: dict, r: dict) -> None:
    """Attach a run's turn paths, checked against the result's eff_first and eff_later (it records no per-period rows)."""
    if tp is None or run_id not in tp["by_key"]:
        return
    n = r.get("periods") if isinstance(r.get("periods"), int) else 0
    m = r.get("measures") or {}
    attach_turn_paths(tp, run_id, rec, trace_sha=r.get("trace_sha"), effs=[m.get("eff_first")] + [None] * (n - 1))
    tpb = rec["turn_paths"]
    later = [g[-1] / tpb["max_gains"] for g in tpb["gains"][1:]]
    if later and (m.get("eff_later") is None or abs(sum(later) / len(later) - m["eff_later"]) > _speed.TOLERANCE):
        raise AdapterRefused(f"{tp['src'].rel}: {run_id}: the mean final gains / M over periods 2 to {n} is "
                             f"{sum(later) / len(later)!r}, the result's eff_later {m.get('eff_later')!r}")


def _llm(r: dict, where: str, c: _Counter) -> dict:
    calls = _keys(r.get("call_accounting") or {}, CALL_KEYS, f"{where}.call_accounting")
    unrep = _keys(r.get("unreported") or {}, UNREPORTED_KEYS, f"{where}.unreported")
    costs = r.get("cost_by_source") or {}
    if not isinstance(costs, dict):
        raise AdapterRefused(f"{where}.cost_by_source: expected an object")
    usd = []
    for k, v in costs.items():
        _keys(v, COST_KEYS, f"{where}.cost_by_source[{k!r}]")
        x = c.scalar(v.get("usd"), f"{where}.cost_by_source[{k!r}].usd")
        if isinstance(x, (int, float)) and not isinstance(x, bool):
            usd.append(x)
    served = r.get("served_by") or []
    # a [provider, model] pair per receipt kind; either may be null when the reply didn't name it (llm_runner._served_pairs)
    if not isinstance(served, list) or not all(isinstance(s, list) and all(x is None or isinstance(x, str) for x in s)
                                               for s in served):
        raise AdapterRefused(f"{where}.served_by: expected a list of lists of names (or nulls)")
    served = [[SERVED_UNREPORTED if x is None else x for x in s] for s in served]   # the run schema takes strings only

    def count(v, k):
        v = c.scalar(v, f"{where}.{k}")
        if v is None or (isinstance(v, int) and not isinstance(v, bool) and v >= 0):
            return v
        raise AdapterRefused(f"{where}.{k}: expected a count (a non-negative integer or null)")
    out = {k: count(calls.get(k), f"call_accounting.{k}") for k in sorted(CALL_KEYS)}
    out.update({k: count(r.get(k), k) for k in ("usable", "no_quote", "model_calls")})
    out.update(cost_usd=round(sum(usd), 10) if usd else None, cost_source="+".join(sorted(costs)) or None,
               served_by=served, unreported=c.clean(dict(unrep)))
    return out


def _excluded(r: dict) -> Optional[dict]:
    """The record's own exclusion flags as a run's `excluded` {rule, reason} (fixture first), or None. The adapter
    applies no rule of its own; the study's exclusions are in its ANALYSIS.json."""
    fixture, verified = r.get("fixture"), r.get("harness_verified")
    also = " It also sets harness_verified: false." if verified is False else ""
    if fixture is True:
        return {"rule": "fixture run (the record's own flag)", "reason": "The result file sets fixture: true." + also}
    if verified is False:
        return {"rule": "harness not verified (the record's own flag)",
                "reason": "The result file sets harness_verified: false."}
    return None


def _cohort(v):
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def _build_t51(srcs: list, root: pathlib.Path, release, supersedes: Optional[dict] = None, tps=None) -> list:
    """Write one experiment per (phase, tier, cohort) (no gate here: `import_t51` gates; this is its second half).
    Every key check of every file runs in this first pass, before any value check, so a dry run lists them all."""
    synthetic = release is None          # gate_sources returns no release only when every source is synthetic
    c = _Counter()
    groups = {}
    for s in srcs:
        r = _keys(_loads(s.data, s.rel), RESULT_KEYS, s.rel, required=("cell", "seed", "measures"))
        for k, allowed in (("limits", LIMIT_KEYS), ("manifest", RESULT_MANIFEST_KEYS), ("model", LLM_MODEL_KEYS),
                           ("call_accounting", CALL_KEYS), ("unreported", UNREPORTED_KEYS)):
            if r.get(k) is not None:
                _keys(r[k], allowed, f"{s.rel}.{k}")
        if isinstance(r.get("cost_by_source"), dict):
            for name, v in r["cost_by_source"].items():
                _keys(v, COST_KEYS, f"{s.rel}.cost_by_source[{name!r}]")
        if isinstance((r.get("manifest") or {}).get("model"), dict):
            _keys(r["manifest"]["model"], LLM_MODEL_KEYS, f"{s.rel}.manifest.model")
        for where, prof in ((f"{s.rel}.model", r.get("model")), (f"{s.rel}.manifest.model",
                                                                  (r.get("manifest") or {}).get("model"))):
            if isinstance(prof, dict) and prof.get("reasoning") is not None:
                _keys(prof["reasoning"], REASONING_KEYS, f"{where}.reasoning")
        phase = r.get("phase") if isinstance(r.get("phase"), str) else None
        tier = r.get("tier") if isinstance(r.get("tier"), str) else None
        groups.setdefault((phase, tier, _cohort(r.get("cohort"))), []).append((s, r))
    cohorts = {k[2] for k in groups}
    tp = load_turn_paths(tps, "t51")
    if tp is not None:
        stems = {s.path.name[:-len(".result.json")] for s in srcs}
        orphans = sorted(set(tp["by_key"]) - stems)
        if orphans:
            raise AdapterRefused(f"{tps.rel}: {len(orphans)} entries name no result file of this folder (e.g. "
                                 f"{orphans[0]!r}); the file is not this folder's, so nothing was written")
        for items in groups.values():          # every entry is checked before the first experiment is written
            for s_, r_ in items:
                _t51_turn_paths(tp, s_.path.name[:-len(".result.json")], {}, r_)
        tp["used"] = set()
    made = []
    for (phase, tier, cohort), items in sorted(groups.items(), key=lambda kv: tuple(str(x) for x in kv[0])):
        made.append(_t51_experiment(phase, tier, cohort, len(cohorts) > 1, items, root, release, synthetic, c,
                                    supersedes, tp))
    return made


def _t51_experiment(phase, tier, cohort, name_cohort: bool, items, root, release, synthetic, c: _Counter,
                    supersedes: Optional[dict] = None, tp=None) -> dict:
    first = items[0][1]
    llm_model = first.get("model") or {}
    slug_model = str(llm_model.get("slug") or "unknown-model")
    ident = {r.get("code_sha") for _, r in items}
    code = {"package": "exp1-harness", "version": str(first.get("version") or "unknown"), "commit": None,
            "ref": None, "dirty": None, "identity": next(iter(ident)) if len(ident) == 1 else None}
    host = {"id": "unknown", "system": "unknown", "machine": "unknown"}
    label = (phase if phase == tier or tier is None else f"{phase}-{tier}") + (
        f" cohort {cohort}" if name_cohort else "")
    exp_id = f"{_now().strftime('%Y%m%d-%H%M%S')}-{_slug(('synthetic ' if synthetic else '') + f'exp1 t51 {slug_model} {label}')}"
    writer = _RunsWriter()
    configs, seeds, steps = {}, set(), None
    ft = fixed_time()
    with_paths = 0
    for s, r in sorted(items, key=lambda x: x[0].rel):
        where = s.rel
        q, grid = r.get("Q"), r.get("grid_step")
        params = {"cell": str(r["cell"]), "world": r.get("world"), "arm": r.get("arm"), "Q": q, "grid_step": grid,
                  "llm_model": slug_model}
        for k, v in params.items():
            c.scalar(v, f"{where}.{k}")
        n_periods = r.get("periods") if isinstance(r.get("periods"), int) else 0
        if steps is None:
            steps = n_periods
        cid = config_id(MODEL, params, steps, 1, None)
        configs.setdefault(cid, params)
        if not isinstance(r["seed"], int) or isinstance(r["seed"], bool):
            raise AdapterRefused(f"{where}.seed: expected an integer")
        seeds.add(r["seed"])
        src = {"adapter": ADAPTER, "path": s.rel, "sha256": s.sha256, "model": c.clean(llm_model)}
        for k in ("trace_sha", "journal_sha", "writer_sha", "n_events", "opportunities", "fixture", "harness_verified",
                  "violations", "unconstrained"):
            if k == "unconstrained" and r.get(k) is not None and not isinstance(r[k], bool):
                raise AdapterRefused(f"{where}.unconstrained: expected true or false")
            if r.get(k) is not None:
                src[k] = c.scalar(r[k], f"{where}.{k}")
        run_id = s.path.name[:-len(".result.json")]
        if not re.match(r"^[A-Za-z0-9_.\-]+$", run_id):
            raise AdapterRefused(f"{where}: the file name is not a usable run id")
        rec = {"schema": RUN_SCHEMA, "run_id": run_id, "model": MODEL, "port": "python", "config_id": cid,
               "config_index": list(configs).index(cid), "params": params, "seed": r["seed"],
               "steps_requested": steps, "steps_done": n_periods, "every": 1, "max_wall_s": None,
               "status": "completed", "reason": "", "error": None, "started": ft or _utc(s.mtime), "wall_s": 0.0,
               "code": _run_code(code, r.get("code_sha")), "host": host, "augmented": True,
               "outputs": _outputs(r["measures"], f"{where}.measures", c), "files": {},
               "phase": phase, "tier": tier, "cohort": cohort, "excluded": _excluded(r),
               "time_unit": "period", "periods": None, "llm": _llm(r, where, c), "source": src}
        _t51_turn_paths(tp, run_id, rec, r)
        with_paths += "turn_paths" in rec
        writer.add(rec)
    out = _experiment_dir(root, exp_id)
    table = writer.finish(out)
    imp = importer_identity()                 # None when generating fixtures: the key is then left out
    source = {"adapter": ADAPTER, "kind": "t51", "model": c.clean(llm_model), "phase": phase, "tier": tier,
              "cohort": cohort,
              "synthetic": synthetic, **({"importer": imp} if imp else {}), "files": [s.entry() for s, _ in sorted(items, key=lambda x: x[0].rel)],
              "dropped": list(RESULT_DROPPED), "nonfinite_to_null": c.nonfinite,
              **({"turn_paths": turn_paths_summary(tp, with_paths, writer.rows - with_paths)} if tp else {}),
              "timing": "the source records no start or wall time: started is each result file's modification time, "
                        "wall_s is 0",
              "note": "An imported run's status \"completed\" means only that a result file exists; the study's own "
                      "exclusions are in its ANALYSIS.json, which this import does not read. `excluded` carries the "
                      "result file's own flags (fixture, harness_verified), nothing else."}
    man = _manifest(decl=declaration(True), steps=steps or 0, seeds=seeds, configs=configs, code=code, host=host,
                    counts=writer.counts, table=table, rows=writer.rows, release=release, checks=None, phase=phase,
                    source=source)
    exp = _experiment(exp_id, f"{'SYNTHETIC ' if synthetic else ''}Experiment 1 T51 {slug_model} {label}",
                      kind="t51", release=release, source=source, code=code, host=host, design=man["design"],
                      synthetic=synthetic, supersedes=supersedes)
    out.write_text("experiment.json", json.dumps(exp, indent=1, allow_nan=False))
    out.write_text("manifest.json", json.dumps(man, indent=1, allow_nan=False))
    return {"experiment": f"experiments/{exp_id}", "runs": writer.rows, "counts": writer.counts, "phase": phase,
            "tier": tier, "cohort": cohort, "supersedes": exp["supersedes"]}
