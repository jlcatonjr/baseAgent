"""Deviation 5: the cross-plan join reads statuses only (D9). Synthetic journals carry only `k` records."""
import importlib.util
import json
import pathlib

SPEC = importlib.util.spec_from_file_location(
    'join_confirmatory', pathlib.Path(__file__).resolve().parents[1] / 'experiments/exp2/join_confirmatory.py')
J = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(J)
ARMS = ['LC-0', 'LU-0']


def make_block(jd, b, ended, arms=ARMS, named=None):
    d = jd / f'block-{b}'
    d.mkdir(parents=True)
    (d / 'schedule.json').write_text(json.dumps({'block': b if named is None else named, 'order': arms + ['ZI-C', 'placebo:LU-0']}))
    for arm in arms:
        lines = [{'k': 'start'}] + ([{'k': 'end'}] if arm in ended else [{'k': 'opp'}])
        (d / f'{arm}.jsonl').write_text(''.join(json.dumps(x) + '\n' for x in lines))


def test_join_statuses(tmp_path):
    a, b = tmp_path / 'a', tmp_path / 'b'
    for n in (1, 2, 5):
        make_block(a, n, ARMS)
    make_block(a, 3, ['LC-0'])                      # one arm unfinished: abandoned
    make_block(a, 4, [])
    for n in (6, 7):
        make_block(b, n, ARMS)
    out, errors = J.join([('a', [1, 2, 3, 4, 5], a), ('b', [6, 7, 8], b)], {'a': [3, 4]})
    assert errors == []
    assert out['plans']['a']['closed'] == '1-2,5' and out['plans']['a']['abandoned'] == '3-4'
    assert out['plans']['b']['missing'] == '8'
    assert out['joined_closed'] == '1-2,5-7' and out['joined_n_closed'] == 5


def test_refusals(tmp_path):
    a, b = tmp_path / 'a', tmp_path / 'b'
    make_block(a, 1, ARMS)
    make_block(a, 9, ARMS)                          # outside the plan
    make_block(a, 2, ARMS)
    make_block(b, 2, ARMS, named=3)                 # ran under both plans; schedule names another block
    (a / 'summaries.jsonl').write_text(json.dumps({'plan_sha256': 'a' * 64, 'status': {'1': 'abandoned'}}) + '\n')
    _, errors = J.join([('a', [1, 2], a), ('b', [2, 3], b)], {'a': [5]})
    text = ' '.join(errors)
    assert 'both ran blocks 2' in text and 'in summaries.jsonl' in text and 'outside' in text and 'names block 3' in text and 'expected 5' in text


def test_missing_arm_file_is_abandoned(tmp_path):
    a = tmp_path / 'a'
    make_block(a, 1, ARMS)
    (a / 'block-1' / 'LU-0.jsonl').unlink()
    out, _ = J.join([('a', [1], a)])
    assert out['plans']['a']['abandoned'] == '1'


def test_ranges():
    assert J.parse_ranges('1-3,7,5-5') == [1, 2, 3, 5, 7]
    assert J.compress([1, 2, 3, 5, 7, 8]) == '1-3,5,7-8'


def test_unopened_blocks_of_a_stopped_plan_do_not_overlap(tmp_path):
    a, b = tmp_path / 'a', tmp_path / 'b'
    make_block(a, 1, ARMS)
    make_block(b, 3, ARMS)
    out, errors = J.join([('a', [1, 2, 3], a), ('b', [3, 4], b)])
    assert errors == [] and out['joined_closed'] == '1,3'
