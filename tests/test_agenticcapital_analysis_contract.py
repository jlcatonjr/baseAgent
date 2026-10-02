"""The names Experiment 1's analysis reads from the production layer (Kevin, 2 October; spec v3.0, A10), pinned here so
that a rename in the harness fails a harness test instead of passing the analysis silently. Tested without the
experiment's science (no simulation is bound, no network, no key):

  * Jev's receipts: the sealed backend's reply carries `meta.draw` (the returned choice) and `meta.distribution` (its
    probabilities), and the decider writes that `meta` into the journal's `recv` record with the `reply`;
  * the temperature-zero screen: the runner's names `SCREEN_RESULT.t0.json` and its fields `passed`, `unusable`,
    `prompts` and `cutoff`; `MODEL_STATE.approved_plan.t0_screen_outcome` with the values 'passed', 'failed' and
    'not completed'; and `MODEL_STATE.t0_screen_closed.reason`.

`llm_runner` refuses to import without the simulation, so its names are read from its source (the writers' own
literals); the backend and the decider are run.
"""
import ast
import os
import pathlib
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from augment.backends.openrouter import JevBackend                     # noqa: E402
from experiments.agenticcapital_production import decider as DC        # noqa: E402

RUNNER = ROOT / 'experiments' / 'agenticcapital_production' / 'llm_runner.py'


def _jev_reply(choice='1', probs=None):
    probs = {'0': 0.2, '1': 0.7, '2': 0.1} if probs is None else probs
    body = {'questions': {'choice': {'criteria': {'0': 'bid 10', '1': 'bid 15', '2': 'bid 20'}}}}
    d = {'answers': {'choice': {'choice': choice, 'probabilities': probs}},
         'provider': 'typesafe', 'model': 'jev-1.13', 'usage': {'input_tokens': 10, 'cost': 0.0}}
    return JevBackend._parse(types.SimpleNamespace(_profile={'provider': 'typesafe'}), d, 100, body)


def test_jev_replies_carry_meta_draw_and_meta_distribution():
    r = _jev_reply()
    assert str(r) == '1'
    assert r.meta['draw'] == '1'
    assert r.meta['distribution'] == {'0': 0.2, '1': 0.7, '2': 0.1}
    assert 'reply_invalid' not in r.meta


def test_the_decider_writes_the_reply_meta_into_the_journals_recv_record(monkeypatch):
    reply = _jev_reply()

    class Client:
        def ask(self, aid, oid, ps, text):
            return DC._Ok(str(reply), reply.meta)

    class Journal:
        def __init__(self):
            self.records = []

        def write(self, rec):
            self.records.append(rec)

    monkeypatch.setattr(DC, 'science', lambda: types.SimpleNamespace(CFG={'llm': {'infra_retries': 2}},
                                                                     ReplayMismatch=RuntimeError))
    j = Journal()
    d = DC.Decider(Client(), journal=j).attach(types.SimpleNamespace(calls_committed=0))
    d.journal.known_ps = set()
    d.decide({'oid': 7, 'a': 3, 'p': 1}, 'prompt text', 'ps-hash')
    recv = [r for r in j.records if r.get('j') == 'recv']
    assert len(recv) == 1 and recv[0]['reply'] == '1' and recv[0]['rid'] == 1
    assert recv[0]['meta']['draw'] == '1' and recv[0]['meta']['distribution']['1'] == 0.7


# ------------------------------------------------------------------------------------- the runner's names, by source
def _tree():
    return ast.parse(RUNNER.read_text())


def _function(name):
    return next(n for n in ast.walk(_tree()) if isinstance(n, ast.FunctionDef) and n.name == name)


def _dict_keywords(call):
    return {k.arg for k in call.keywords} if isinstance(call, ast.Call) and getattr(call.func, 'id', None) == 'dict' \
        else set()


def _state_assignments(fn, key):
    """The values assigned to `co.state[key]` in a function."""
    return [n.value for n in ast.walk(fn) if isinstance(n, ast.Assign)
            and any(isinstance(t, ast.Subscript) and isinstance(t.slice, ast.Constant) and t.slice.value == key
                    for t in n.targets)]


def test_the_temperature_zero_screen_result_is_SCREEN_RESULT_t0_json():
    fn = _function('screen_result_path')
    ns = {'os': os}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), str(RUNNER), 'exec'), ns)
    assert os.path.basename(ns['screen_result_path']('d', 't0')) == 'SCREEN_RESULT.t0.json'


def test_the_screen_result_records_passed_unusable_prompts_and_cutoff():
    fn = _function('run_screen_for_model')
    writes = [n for n in ast.walk(fn) if isinstance(n, ast.Call) and getattr(n.func, 'id', None) == '_write_atomic'
              and n.args and getattr(n.args[0].func, 'id', None) == 'screen_result_path']
    assert len(writes) == 1
    assert {'passed', 'unusable', 'prompts', 'cutoff'} <= _dict_keywords(writes[0].args[1])


def test_the_approval_records_t0_screen_outcome_with_its_three_values():
    approvals = _state_assignments(_function('approve_plan'), 'approved_plan')
    assert approvals and all('t0_screen_outcome' in _dict_keywords(v) for v in approvals)
    values = {n.value for n in ast.walk(_function('t0_screen_outcome')) if isinstance(n, ast.Constant)}
    assert {'passed', 'failed', 'not completed'} <= values


def test_close_t0_screen_records_t0_screen_closed_with_its_reason():
    fn = _function('close_t0_screen')
    assert [getattr(v, 'id', None) for v in _state_assignments(fn, 't0_screen_closed')] == ['closure']
    closure = [n.value for n in ast.walk(fn) if isinstance(n, ast.Assign)
               and any(getattr(t, 'id', None) == 'closure' for t in n.targets)]
    assert len(closure) == 1 and 'reason' in _dict_keywords(closure[0])
