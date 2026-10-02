"""The names Experiment 1's analysis reads from the production layer (Kevin, 2 October; spec v3.0, A10), pinned here so
that a rename in the harness fails a harness test instead of passing the analysis silently. Tested without the
experiment's science (no simulation is bound, no network, no key):

  * Jev's receipts: the decider writes the reply's `meta`, with `draw` (the returned choice) and `distribution` (its
    probabilities), into the journal's `recv` record beside the `reply`. The reply comes through the public path (the
    sealed Jev backend behind `CapabilityManager`, on the scripted transport of `test_openrouter_backend`, which pins
    the backend's own `meta` fields);
  * the temperature-zero screen: the runner's names `SCREEN_RESULT.t0.json` and its fields `passed`, `unusable`,
    `prompts` and `cutoff`; `MODEL_STATE.approved_plan.t0_screen_outcome` with the values 'passed', 'failed' and
    'not completed'; and `MODEL_STATE.t0_screen_closed.reason`.

`llm_runner` refuses to import without the simulation, so its names are read from its source (the writers' own
literals). A refactor those reads do not follow fails here, never passes.
"""
import ast
import os
import pathlib
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from augment.manager import CapabilityManager                           # noqa: E402
from experiments.agenticcapital_production import decider as DC        # noqa: E402
import test_openrouter_backend as OB                                    # noqa: E402  (its scripted Jev backend)

RUNNER = ROOT / 'experiments' / 'agenticcapital_production' / 'llm_runner.py'


def test_the_decider_writes_jevs_draw_and_distribution_into_the_journals_recv_record(monkeypatch):
    be, _ = OB.jev()
    cap = CapabilityManager(be).grant('t')

    class Client:                                     # the mediated client's shape: one capability's ask
        def ask(self, aid, oid, ps, text):
            return cap.ask(text)

    class Journal:
        def __init__(self):
            self.records, self.known_ps = [], set()

        def write(self, rec):
            self.records.append(rec)

    monkeypatch.setattr(DC, 'science', lambda: types.SimpleNamespace(CFG={'llm': {'infra_retries': 2}},
                                                                     ReplayMismatch=RuntimeError))
    j = Journal()
    d = DC.Decider(Client(), journal=j).attach(types.SimpleNamespace(calls_committed=0))
    d.decide({'oid': 7, 'a': 't', 'p': 1}, OB.PROMPT, 'ps-hash')
    recv = [r for r in j.records if r.get('j') == 'recv']
    assert len(recv) == 1 and recv[0]['reply'] == '2' and recv[0]['rid'] == 1
    assert recv[0]['meta']['draw'] == '2'
    assert recv[0]['meta']['distribution'] == {'0': 0.1, '1': 0.2, '2': 0.7}


# ------------------------------------------------------------------------------------- the runner's names, by source
def _function(name):
    found = [n for n in ast.walk(ast.parse(RUNNER.read_text())) if isinstance(n, ast.FunctionDef) and n.name == name]
    assert len(found) == 1, f'llm_runner.{name} not found (renamed?): update this contract and the analysis together'
    return found[0]


def _keys(node):
    """The keys of a mapping built as dict(k=...) or {'k': ...}."""
    if isinstance(node, ast.Call) and getattr(node.func, 'id', None) == 'dict':
        return {k.arg for k in node.keywords if k.arg}
    if isinstance(node, ast.Dict):
        return {k.value for k in node.keys if isinstance(k, ast.Constant)}
    return set()


def _state_assignments(fn, key):
    """The values assigned to `<x>.state[key]` in a function."""
    return [n.value for n in ast.walk(fn) if isinstance(n, ast.Assign)
            and any(isinstance(t, ast.Subscript) and isinstance(t.slice, ast.Constant) and t.slice.value == key
                    for t in n.targets)]


def test_the_temperature_zero_screen_result_is_SCREEN_RESULT_t0_json():
    ns = {'os': os}
    exec(compile(ast.Module(body=[_function('screen_result_path')], type_ignores=[]), str(RUNNER), 'exec'), ns)
    assert os.path.basename(ns['screen_result_path']('d', 't0')) == 'SCREEN_RESULT.t0.json'


def test_the_screen_result_records_passed_unusable_prompts_and_cutoff():
    writes = [n for n in ast.walk(_function('run_screen_for_model'))
              if isinstance(n, ast.Call) and getattr(n.func, 'id', None) == '_write_atomic' and len(n.args) >= 2
              and isinstance(n.args[0], ast.Call) and getattr(n.args[0].func, 'id', None) == 'screen_result_path']
    assert len(writes) == 1, 'the screen result is no longer written as _write_atomic(screen_result_path(...), ...)'
    missing = {'passed', 'unusable', 'prompts', 'cutoff'} - _keys(writes[0].args[1])
    assert not missing, f'the screen result lacks {sorted(missing)}, which the analysis reads'


def test_the_approval_records_t0_screen_outcome_with_its_three_values():
    approvals = _state_assignments(_function('approve_plan'), 'approved_plan')
    assert approvals and all('t0_screen_outcome' in _keys(v) for v in approvals), \
        "approve_plan no longer records 't0_screen_outcome', which the analysis reads"
    outcomes = [k.value for n in ast.walk(_function('t0_screen_outcome')) if isinstance(n, ast.Call)
                for k in n.keywords if k.arg == 'outcome']
    values = {c.value for o in outcomes for c in ast.walk(o) if isinstance(c, ast.Constant) and isinstance(c.value, str)}
    assert values == {'passed', 'failed', 'not completed'}, f'the outcome values are {sorted(values)}'


def test_close_t0_screen_records_t0_screen_closed_with_its_reason():
    fn = _function('close_t0_screen')
    assigned = _state_assignments(fn, 't0_screen_closed')
    assert [getattr(v, 'id', None) for v in assigned] == ['closure'], 'the closure is no longer recorded as written'
    closure = [n.value for n in ast.walk(fn) if isinstance(n, ast.Assign)
               and any(getattr(t, 'id', None) == 'closure' for t in n.targets)]
    assert len(closure) == 1 and 'reason' in _keys(closure[0]), "the closure lacks 'reason', which the analysis reads"
