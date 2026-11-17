"""X-E1's logic (experiments/exp2/check_exp1_identity_unchanged.py), without the pinned wheels: the wheel lookup fails
closed, the declarations and the composed identity are compared field by field, and a pin is PASS only when every
check passes, FAIL on any mismatch and UNVERIFIED when a step cannot run. The composition itself (a venv, the wheel,
the anchor clone) is replaced by fakes here; the real run is local and its log is attached to each Experiment 2 PR.

Reads only Experiment 1's configuration and approval files and REPRODUCING-v1.0.md (not D9 records)."""
import hashlib
import importlib.util
import json
import os
import re

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC = importlib.util.spec_from_file_location(
    'check_exp1_identity_unchanged', os.path.join(REPO, 'experiments', 'exp2', 'check_exp1_identity_unchanged.py'))
X = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(X)

PIN = X.PINS[0]
CODE = 'ab' * 32


def _cfg(pin=PIN, **over):
    h = {'tag': pin['tag'], 'commit': pin['commit'], 'python': pin['python'],
         'wheel': {'file': pin['wheel'], 'sha256': pin['wheel_sha256']},
         'approval': {'path': 'plan/T5-1-APPROVED-test.json'}}
    h.update(over)
    return {'harness': h}


def _approval(pin=PIN, code=CODE, **over):
    a = {'item': 'T5-1', 'framework_commit': pin['commit'], 'wheel_sha256': pin['wheel_sha256'],
         'simulation_code': code}
    a.update(over)
    return a


def _facts(pin=PIN, code=CODE, **over):
    f = {'simulation_code': code, 'harness_head': pin['commit'], 'framework_version': pin['tag'][1:],
         'framework_source': 'installed', 'python': pin['python'], 'installed_commit': pin['commit'],
         'wheel_hash_checked': pin['wheel_sha256']}
    f.update(over)
    return f


def _anchor(tmp_path, cfg=None, approval=None):
    exp = tmp_path / X.EXP_REL
    (exp / 'config').mkdir(parents=True)
    (exp / 'plan').mkdir(parents=True)
    (exp / 'config' / PIN['config']).write_text(json.dumps(cfg if cfg is not None else _cfg()))
    (exp / 'plan' / 'T5-1-APPROVED-test.json').write_text(json.dumps(approval if approval is not None else _approval()))
    return str(tmp_path)


def _run(anchor, composer=None, locator=None):
    calls = []

    def comp(pin, anchor_, wheel, python, workdir):
        calls.append(wheel)
        return composer() if composer else _facts()
    res = X.check_pin(PIN, anchor, ['unused'], None, anchor, composer=comp,
                      locator=locator or (lambda pin, dirs: '/fake/' + pin['wheel']),
                      python_finder=lambda pin, explicit: '/fake/python3.11')
    return res, calls


# --- the pins themselves ---

def test_pins_are_the_reproducing_tables_and_the_configurations():
    """The script's pins are REPRODUCING-v1.0.md's rows, and this checkout's configurations and approvals declare them
    (the files are frozen; the anchor's copies are checked again at run time)."""
    text = open(os.path.join(REPO, X.EXP_REL, 'REPRODUCING-v1.0.md')).read()
    exp = os.path.join(REPO, X.EXP_REL)
    assert [p['config'] for p in X.PINS] == ['experiment1_v20.json', 'experiment1_v22.json']
    for pin in X.PINS:
        v = pin['config'][len('experiment1_v'):-len('.json')]
        row = re.search(rf'^\| v{v} \| `(v[\d.]+)` \| `([0-9a-f]{{40}})` \| `([0-9a-f]{{64}})` \|$', text, re.M)
        assert row, pin['config']
        assert (row.group(1), row.group(2), row.group(3)) == (pin['tag'], pin['commit'], pin['wheel_sha256'])
        cfg = json.load(open(os.path.join(exp, 'config', pin['config'])))
        approval = json.load(open(os.path.join(exp, cfg['harness']['approval']['path'])))
        assert all(ok for ok, _, _ in X.check_declarations(pin, cfg, approval)), X.check_declarations(pin, cfg, approval)


def test_the_checkout_never_materializes_results():
    assert not any('results' in p or p.endswith('experiment1') for p in X.CHECKOUT_PATHS)
    assert re.fullmatch(r'[0-9a-f]{40}', X.ANCHOR_COMMIT)


# --- the wheel lookup fails closed ---

def test_locate_wheel_absent_is_unverified(tmp_path):
    with pytest.raises(X.Unverified, match=r'gh release download v0\.2\.7'):
        X.locate_wheel(PIN, [str(tmp_path)])


def test_locate_wheel_refuses_another_hash(tmp_path):
    (tmp_path / PIN['wheel']).write_bytes(b'not the wheel')
    with pytest.raises(X.Unverified, match='not the pin'):
        X.locate_wheel(PIN, [str(tmp_path)])


def test_locate_wheel_finds_the_release_layout(tmp_path):
    body = b'a stand-in wheel'
    pin = dict(PIN, wheel_sha256=hashlib.sha256(body).hexdigest())
    d = tmp_path / f'release-{pin["tag"]}' / 'wheels'
    d.mkdir(parents=True)
    (d / pin['wheel']).write_bytes(body)
    assert X.locate_wheel(pin, [str(tmp_path / 'elsewhere'), str(tmp_path)]) == str(d / pin['wheel'])


# --- the comparisons ---

@pytest.mark.parametrize('field,value', [('tag', 'v0.2.8'), ('commit', '0' * 40), ('python', '3.12.7'),
                                         ('wheel', {'file': PIN['wheel'], 'sha256': '0' * 64})])
def test_a_changed_declaration_fails(field, value):
    checks = X.check_declarations(PIN, _cfg(**{field: value}), _approval())
    assert not all(ok for ok, _, _ in checks)


@pytest.mark.parametrize('over', [{'framework_commit': '0' * 40}, {'wheel_sha256': '0' * 64},
                                  {'simulation_code': None}, {'simulation_code': 'short'}])
def test_an_approval_that_binds_something_else_fails(over):
    assert not all(ok for ok, _, _ in X.check_declarations(PIN, _cfg(), _approval(**over)))


@pytest.mark.parametrize('over', [{'simulation_code': 'cd' * 32}, {'harness_head': None},
                                  {'framework_source': 'checkout'}, {'python': '3.11.14'},
                                  {'installed_commit': '0' * 40}, {'wheel_hash_checked': None},
                                  {'framework_version': '0.2.8'}])
def test_a_composed_identity_that_differs_fails(over):
    checks = X.check_composed(PIN, _approval(), _facts(**over))
    assert all(ok for ok, _, _ in X.check_composed(PIN, _approval(), _facts()))
    assert not all(ok for ok, _, _ in checks)


def test_an_approval_without_simulation_code_never_matches():
    assert not all(ok for ok, _, _ in X.check_composed(PIN, _approval(simulation_code=None),
                                                       _facts(simulation_code=None)))


# --- one pin, end to end with fakes ---

def test_pass_when_everything_matches(tmp_path):
    res, calls = _run(_anchor(tmp_path))
    assert res['status'] == 'PASS' and res['error'] is None and len(calls) == 1


def test_fail_when_the_identity_differs(tmp_path):
    res, _ = _run(_anchor(tmp_path), composer=lambda: _facts(simulation_code='cd' * 32))
    assert res['status'] == 'FAIL'


def test_a_declaration_mismatch_fails_before_any_install(tmp_path):
    res, calls = _run(_anchor(tmp_path, cfg=_cfg(commit='0' * 40)))
    assert res['status'] == 'FAIL' and calls == []


def test_no_wheel_is_unverified(tmp_path):
    def missing(pin, dirs):
        raise X.Unverified('no local wheel')
    res, calls = _run(_anchor(tmp_path), locator=missing)
    assert res['status'] == 'UNVERIFIED' and 'no local wheel' in res['error'] and calls == []


def test_a_crash_while_composing_is_unverified(tmp_path):
    def boom():
        raise RuntimeError('the declared commit differs')
    res, _ = _run(_anchor(tmp_path), composer=boom)
    assert res['status'] == 'UNVERIFIED' and 'declared commit' in res['error']


def test_an_approval_path_outside_the_experiment_is_unverified(tmp_path):
    cfg = _cfg(approval={'path': '../../elsewhere.json'})
    res, calls = _run(_anchor(tmp_path, cfg=cfg))
    assert res['status'] == 'UNVERIFIED' and calls == []


def test_a_missing_configuration_is_unverified(tmp_path):
    res, _ = _run(str(tmp_path))
    assert res['status'] == 'UNVERIFIED'


# --- the exit status ---

@pytest.mark.parametrize('statuses,code', [(['PASS', 'PASS'], 0), (['PASS', 'FAIL'], 1), (['UNVERIFIED', 'FAIL'], 1),
                                           (['PASS', 'UNVERIFIED'], 2), ([], 2)])
def test_overall(statuses, code):
    assert X.overall([{'status': s} for s in statuses]) == code


def test_find_python_refuses_another_version(tmp_path):
    import sys
    if sys.version.split()[0] == PIN['python']:
        pytest.skip('this interpreter is the pinned one')
    with pytest.raises(X.Unverified, match='not harness.python'):
        X.find_python(PIN, sys.executable)
