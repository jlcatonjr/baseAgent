"""plans.py: where a model directory's approved plan is recorded and how the record is resolved (K-d; the @security
condition B2). No simulation binding is needed, so the analysis imports it directly.

Recording (`plan_ref`, used by `llm_runner.approve_plan`). MODEL_STATE.json records the approved plan as a path
RELATIVE to the model directory, without `..`: the plan file must lie inside the model directory. A plan outside it
(an absolute path elsewhere, a path through `..`, or a symbolic link leading out) is refused with `PlanPathError`;
nothing is copied, so the caller copies the frozen plan into the model directory and approves that copy (its hash is
what is approved, so the copy is the same plan).

Resolving (`resolve_plan_path`, used by `llm_runner.run_confirmatory` and `analyze.analyze_directory`).
  * a relative path is joined to the model directory; one that is empty, contains `..` or resolves outside the model
    directory is refused;
  * an absolute path is accepted only as the named LEGACY case (a MODEL_STATE.json written before K-d, when the
    absolute path was recorded): the record carries `legacy_absolute: true`, or the file at that path is the approved
    plan itself (its content digest, computed by the caller's `digest`, and its own `plan_sha` equal the recorded
    `sha`). Any other absolute path is refused. The plan is verified against the approved hash afterwards in any case.
"""
import json
import os


class PlanPathError(ValueError):
    """An approved plan's path that may not be recorded or resolved."""


def _has_parent_ref(path):
    return any(part == '..' for part in path.replace('\\', '/').split('/'))


def _inside(path, out_dir):
    base = os.path.realpath(out_dir)
    target = os.path.realpath(path)
    return os.path.commonpath([base, target]) == base and target != base


def plan_ref(out_dir, plan_path):
    """The path to record for a NEW approval: the plan's path relative to the model directory. Refuses a plan that does
    not lie inside the model directory (B2)."""
    if not _inside(plan_path, out_dir):
        raise PlanPathError(f'the plan {plan_path} is not inside the model directory {out_dir}: copy the frozen plan '
                            'into the model directory and approve that copy (MODEL_STATE.json records only a path '
                            'relative to it, never an absolute path or one through "..")')
    rel = os.path.relpath(os.path.realpath(plan_path), os.path.realpath(out_dir))
    if os.path.isabs(rel) or _has_parent_ref(rel):         # defensive: _inside already excludes these
        raise PlanPathError(f'the plan path {rel!r} is not a plain path inside the model directory')
    return rel


def _is_the_approved_plan(path, sha, digest):
    try:
        with open(path) as f:
            plan = json.load(f)
    except (OSError, ValueError):
        return False
    return isinstance(plan, dict) and isinstance(sha, str) and plan.get('plan_sha') == sha and digest(plan) == sha


def resolve_plan_path(out_dir, recorded, digest):
    """The file of the recorded approved plan (`recorded` is MODEL_STATE.json's `approved_plan`). `digest(plan)` is the
    plan's content digest (analyze.plan_digest), used only to recognize a legacy absolute path."""
    path = recorded.get('path')
    if not isinstance(path, str) or not path:
        raise PlanPathError('the approved plan records no path')
    if os.path.isabs(path):
        if recorded.get('legacy_absolute') is True or _is_the_approved_plan(path, recorded.get('sha'), digest):
            return path                                     # the named legacy case (recorded before K-d)
        raise PlanPathError(f'the approved plan is recorded at the absolute path {path}, which is neither marked '
                            'legacy_absolute nor the approved plan: refused')
    if _has_parent_ref(path):
        raise PlanPathError(f'the approved plan path {path!r} contains "..": refused')
    joined = os.path.join(out_dir, path)
    if not _inside(joined, out_dir):
        raise PlanPathError(f'the approved plan path {path!r} resolves outside the model directory {out_dir}: refused')
    return joined
