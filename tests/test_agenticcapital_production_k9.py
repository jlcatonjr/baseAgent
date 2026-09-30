"""K9 merge-review fixes in Experiment 1's production layer (experiments/agenticcapital_production), tested without
the experiment's science (no simulation is bound here, no network, no key):

  * B2 (the @security condition on K-d): a NEW approval records only a path inside the model directory; an absolute
    path elsewhere and a path through ".." are refused; a relative record resolves inside the model directory; an
    absolute record is accepted only as the named legacy case;
  * N2: the identity's directory listing recurses, in a sorted order, without __pycache__;
  * N3: binding the same simulation module again is a no-op, a second live module is refused, and a module left over
    from a failed import is replaced; composing the same identity again returns it, a different one is refused.
"""
import hashlib
import json
import os
import pathlib
import sys
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import experiments.agenticcapital_production as PKG            # noqa: E402
from experiments.agenticcapital_production import identity as ID, plans as PL   # noqa: E402


def _digest(plan):
    return hashlib.sha256(json.dumps({k: v for k, v in plan.items() if k != 'plan_sha'}, sort_keys=True).encode()
                          ).hexdigest()


def _plan_file(path):
    plan = {'version': 'plan test', 'cohort': 1}
    plan['plan_sha'] = _digest(plan)
    path.write_text(json.dumps(plan))
    return plan['plan_sha']


# ------------------------------------------------------------------------------------------------ B2
def test_a_new_approval_refuses_an_absolute_path_outside_the_model_directory(tmp_path):
    out = tmp_path / 'model'; out.mkdir()
    elsewhere = tmp_path / 'plan.json'; _plan_file(elsewhere)
    with pytest.raises(PL.PlanPathError, match='not inside the model directory'):
        PL.plan_ref(str(out), str(elsewhere))


def test_a_new_approval_refuses_a_path_through_parent_refs(tmp_path):
    out = tmp_path / 'model'; out.mkdir()
    _plan_file(tmp_path / 'plan.json')
    with pytest.raises(PL.PlanPathError):
        PL.plan_ref(str(out), os.path.join(str(out), '..', 'plan.json'))


def test_a_new_approval_refuses_a_link_leading_out(tmp_path):
    out = tmp_path / 'model'; out.mkdir()
    _plan_file(tmp_path / 'plan.json')
    (out / 'plan.json').symlink_to(tmp_path / 'plan.json')
    with pytest.raises(PL.PlanPathError):
        PL.plan_ref(str(out), str(out / 'plan.json'))


def test_a_plan_inside_the_model_directory_is_recorded_relative_and_resolved(tmp_path):
    out = tmp_path / 'model'; (out / 'plans').mkdir(parents=True)
    sha = _plan_file(out / 'plans' / 'plan.json')
    ref = PL.plan_ref(str(out), str(out / 'plans' / 'plan.json'))       # an absolute INPUT inside is fine
    assert ref == os.path.join('plans', 'plan.json') and not os.path.isabs(ref)
    got = PL.resolve_plan_path(str(out), {'sha': sha, 'path': ref}, _digest)
    assert got == os.path.join(str(out), 'plans', 'plan.json')


def test_a_recorded_relative_path_through_parent_refs_or_empty_is_refused(tmp_path):
    out = tmp_path / 'model'; out.mkdir()
    sha = _plan_file(tmp_path / 'plan.json')
    for bad in ('../plan.json', 'x/../../plan.json', ''):
        with pytest.raises(PL.PlanPathError):
            PL.resolve_plan_path(str(out), {'sha': sha, 'path': bad}, _digest)


def test_a_legacy_absolute_path_is_accepted_only_as_the_named_legacy_case(tmp_path):
    out = tmp_path / 'model'; out.mkdir()
    legacy = tmp_path / 'plan.json'; sha = _plan_file(legacy)
    # the file at the recorded absolute path is the approved plan (the pre-K-d record, as Kevin's fixture writes it)
    assert PL.resolve_plan_path(str(out), {'sha': sha, 'path': str(legacy)}, _digest) == str(legacy)
    # or the record marks it legacy explicitly (its content is verified against the approved hash afterwards)
    assert PL.resolve_plan_path(str(out), {'sha': 'f' * 64, 'path': '/nonexistent', 'legacy_absolute': True},
                                _digest) == '/nonexistent'
    # otherwise an absolute path is refused: another plan, a missing file, a tampered file
    for rec in ({'sha': 'f' * 64, 'path': str(legacy)}, {'sha': sha, 'path': '/nonexistent'}):
        with pytest.raises(PL.PlanPathError, match='absolute'):
            PL.resolve_plan_path(str(out), rec, _digest)
    tampered = json.loads(legacy.read_text()); tampered['cohort'] = 2; legacy.write_text(json.dumps(tampered))
    with pytest.raises(PL.PlanPathError):
        PL.resolve_plan_path(str(out), {'sha': sha, 'path': str(legacy)}, _digest)


# ------------------------------------------------------------------------------------------------ N2
def test_the_identity_listing_recurses_sorted_without_pycache(tmp_path):
    for rel in ('pkg/b.py', 'pkg/a.py', 'pkg/sub/z.json', 'pkg/sub/deeper/y.txt', 'pkg/__pycache__/a.cpython.pyc',
                'pkg/sub/__pycache__/z.pyc'):
        p = tmp_path / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(rel)
    got = ID._dir_files(str(tmp_path), ('pkg', 'missing'))
    assert got == sorted(got) == ['pkg/a.py', 'pkg/b.py', 'pkg/sub/deeper/y.txt', 'pkg/sub/z.json']


def test_the_production_part_hashes_every_package_file(tmp_path):
    files = ID.production_identity(str(ROOT))['production_files']
    on_disk = sorted(str(p.relative_to(ROOT)) for p in (ROOT / ID.PRODUCTION_DIR).rglob('*')
                     if p.is_file() and '__pycache__' not in p.parts)
    assert sorted(files) == on_disk and 'experiments/agenticcapital_production/plans.py' in files


# ------------------------------------------------------------------------------------------------ N3
def _module(name, file):
    m = types.ModuleType(name); m.__file__ = file
    return m


def test_bind_is_idempotent_refuses_a_second_live_module_and_replaces_a_failed_import(monkeypatch):
    monkeypatch.setattr(PKG, '_SCIENCE', None)
    first = _module('ac_sim_k9_test', '/x/sim/ac_sim.py')
    monkeypatch.setitem(sys.modules, 'ac_sim_k9_test', first)
    assert PKG.bind(first) is first and PKG.bind(first) is first              # a reload binds the same object
    other = _module('ac_sim_k9_test', '/y/sim/ac_sim.py')
    with pytest.raises(RuntimeError, match='already bound'):
        PKG.bind(other)                                                       # a second, live copy
    retry = _module('ac_sim_k9_test', '/x/sim/ac_sim.py')
    with pytest.raises(RuntimeError, match='already bound'):
        PKG.bind(retry)                                                       # the first is still imported
    monkeypatch.setitem(sys.modules, 'ac_sim_k9_test', retry)                 # the first import failed and was dropped
    assert PKG.bind(retry) is retry and PKG.science() is retry


def test_compose_returns_the_same_identity_again_and_refuses_another(monkeypatch):
    for k in ('BA', 'COMMIT', 'CODE_ID', '_SCIENCE_ID'):
        monkeypatch.setattr(ID, k, None)
    monkeypatch.setattr(ID, 'harness_head', lambda ba, commit: None)          # no git needed here
    sci = {'ac_sim': 'a', 'prompts': 'p', 'config': 'c', 'sim_modules': {}}
    first = ID.compose(str(ROOT), 'abc', lambda: dict(sci))
    assert ID.compose(str(ROOT), 'abc', lambda: dict(sci)) is first            # importlib.reload of the same config
    with pytest.raises(RuntimeError, match=r"changed: \['config'\]"):
        ID.compose(str(ROOT), 'abc', lambda: dict(sci, config='other'))
    with pytest.raises(RuntimeError, match='already composed'):
        ID.compose(str(ROOT), 'def', lambda: dict(sci))
