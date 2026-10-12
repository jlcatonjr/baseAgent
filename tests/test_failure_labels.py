"""P3 step 5 (harness-a12-v3, deliverable 8): the screen's failure labels
(`experiments/agenticcapital_production/failure_labels.py`), tested without the experiment's science bound (no
simulation, no network, no key):

  * the base reason is `ac_sim.classify_reply`'s: Kevin's function is read from `sim/ac_sim.py` by its source and run
    on the same strict parser (this package may not import `ac_sim`, which imports it), and held equal to `base()` on
    every fixture;
  * the shared fixture (`experiments/harness/fixtures/failure_labels.json`, index answers only, for P4's JS port) is
    hand-labelled and covers every label;
  * the exploratory replies of 2 October 2026 (Kevin's branch, copied to `tests/fixtures/exploratory_replies_20261002/`)
    re-classify to their recorded index and reason with the panel's option counts, and every unusable one is labelled.
    The reply files do not store the option count n; `panel_option_counts.json` carries the registered panel's counts
    (computed once from `screen.select_prompts`). Without them, only the n-independent check would be safe: an
    'unparseable' or 'empty' reason does not depend on n, an 'out_of_range' one does;
  * the labels file is built from a call record's receipts and recomputed from it; its name starts with SCREEN_RESULT;
    the runner's verify_screen, pass rule and counts do not read it;
  * the analysis identity (`analyze.analysis_code_hash`) and the harness pin guard are untouched.
"""
import ast
import collections
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys

import pytest

from baseagent._version import __version__

ON_01 = __version__.startswith("0.1")   # the 0.1 line keeps the pin guards (D21)

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from augment import llm_choice as LC                                        # noqa: E402
from experiments.agenticcapital_production import failure_labels as FL      # noqa: E402

SHARED = ROOT / 'experiments' / 'harness' / 'fixtures' / 'failure_labels.json'
EXPLORE = ROOT / 'tests' / 'fixtures' / 'exploratory_replies_20261002'
AC_SIM = ROOT / 'Projects' / 'AgenticCapital' / 'experiment1' / 'sim' / 'ac_sim.py'
RUNNER = ROOT / 'baseagent' / 'production' / 'llm_runner.py'
GRID = {'low': 10, 'high': 110, 'step': 5}


def _kevins_classify_reply():
    """`classify_reply` as written in ac_sim.py, compiled alone with ac_sim's own `LC` (augment.llm_choice)."""
    tree = ast.parse(AC_SIM.read_text())
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'classify_reply')
    ns = {'LC': LC}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), str(AC_SIM), 'exec'), ns)
    return ns['classify_reply']


CLASSIFY = _kevins_classify_reply()


# The shared fixture's bytes are PINNED, fail-closed. experiments/battery/test_failure_labels.mjs (main, P4's JS port)
# pins the SAME sha256 over the SAME bytes, so both languages are held to one hand-labelled fixture: the P4
# cross-language substitute for running one test against both implementations. Changing the fixture means re-pinning
# it in BOTH files together.
SHARED_SHA256 = 'd0a5814a65eb1e0d12e6c9820953985afff252cb96e15878b63b104fdb5c624e'


def _shared_raw():
    raw = SHARED.read_bytes()
    got = hashlib.sha256(raw).hexdigest()
    if got != SHARED_SHA256:                     # fail closed: no shared-fixture test runs on unpinned bytes
        pytest.fail(f'{SHARED} hashes to {got}, not the pinned {SHARED_SHA256} (also pinned in '
                    'experiments/battery/test_failure_labels.mjs); re-pin both together or restore the fixture')
    return raw


def _shared():
    return json.loads(_shared_raw())['cases']


def _explore():
    out = []
    for f in sorted(EXPLORE.glob('*.jsonl')):
        for line in f.read_text().splitlines():
            r = json.loads(line)
            if 'reply' in r:                                   # infrastructure lines carry no reply
                out.append((f.name, r))
    return out


def _counts():
    return json.loads((EXPLORE / 'panel_option_counts.json').read_text())['option_counts']


# ------------------------------------------------------------------------------------------------ base == classify_reply
EDGE = ['', ' ', '\n', '0', '-0', '00', '9' * 5000, '-' + '9' * 5000, '<think>x</think>3', '<think>x', '```\n3\n```',
        '3.0', '1e3', '+3', ' 3 ', '3\n4', '٣', 'x' * 20000]


@pytest.mark.parametrize('n', [0, 1, 5, 12, 21])
def test_base_is_classify_reply_on_every_fixture(n):
    replies = [c['reply'] for c in _shared()] + [r['reply'] for _, r in _explore()] + EDGE
    for reply in replies:
        assert FL.base(reply, n) == CLASSIFY(reply, n), (reply[:60], n)


def test_the_unusable_set_is_classify_replys():
    for c in _shared():
        b, lab = FL.label(c['reply'], c['n'], c['meta'], c['max_tokens'], c['grid'], c.get('max_index', FL.MAX_INDEX))
        assert (b is None) == (CLASSIFY(c['reply'], c['n'])[1] is None)
        assert b == CLASSIFY(c['reply'], c['n'])[1]
        assert (lab is None) == (b is None)


# ------------------------------------------------------------------------------------------------ the shared fixture
def test_the_shared_fixture_bytes_are_pinned():
    """Same pin as experiments/battery/test_failure_labels.mjs: both languages test the same bytes (P4)."""
    assert hashlib.sha256(_shared_raw()).hexdigest() == SHARED_SHA256


def test_the_shared_fixture_is_hand_labelled_and_matches():
    cases = _shared()
    assert len(cases) >= 25
    for c in cases:
        assert c['base'] == CLASSIFY(c['reply'], c['n'])[1], c
        got = FL.label(c['reply'], c['n'], meta=c['meta'], max_tokens=c['max_tokens'], grid=c['grid'],
                       max_index=c.get('max_index', FL.MAX_INDEX))
        assert list(got) == [c['base'], c['label']], c


def test_the_shared_fixture_covers_every_label_and_base():
    cases = _shared()
    assert {c['label'] for c in cases if c['label']} == set(FL.LABELS)
    assert {c['base'] for c in cases if c['base']} == set(FL.BASES)
    assert any(c['base'] is None for c in cases)
    assert json.loads(_shared_raw())['precedence'][0] == FL.LABELS[0]


def test_the_quoted_exploratory_examples():
    m = {'finish_reason': 'length', 'completion_tokens': 8}
    assert FL.label('To maximize your earnings, you should', 12, m) == ('unparseable', 'visible_reasoning_cut')
    assert FL.label('## Step 1: Understand the goal', 12) == ('unparseable', 'visible_reasoning_cut')
    assert FL.label('11: bid 65', 12) == ('unparseable', 'echoed_option_line')
    assert FL.label('**3**', 12) == ('unparseable', 'marked_up_number')
    assert FL.label('1.', 12) == ('unparseable', 'index_with_punctuation')
    assert FL.label('110', 12, grid=GRID) == ('out_of_range', 'out_of_range_grid_price')
    assert FL.label('110', 12, grid=list(range(10, 111, 5))) == ('out_of_range', 'out_of_range_grid_price')
    assert FL.label('7', 5, grid=GRID) == ('out_of_range', 'out_of_range_other')
    assert FL.label('10', 1, grid=GRID) == ('out_of_range', 'out_of_range_ambiguous')     # a price, or index 10?
    assert FL.label('', 12, m) == ('empty', 'empty_at_cap')
    assert FL.label('', 12) == ('empty', 'empty_other')
    assert FL.label('None of the options provided would allow me', 12, m) == ('unparseable', 'visible_reasoning_cut')
    assert FL.label('3', 12) == (None, None)


def test_the_grid_price_threshold_is_max_index():
    for v in range(10, 111, 5):                                       # every grid point
        want = 'out_of_range_grid_price' if v > 20 else 'out_of_range_ambiguous'
        assert FL.label(str(v), 1, grid=GRID) == ('out_of_range', want)
        assert FL.label(str(v), 1, grid=GRID, max_index=v) == ('out_of_range', 'out_of_range_ambiguous')
        assert FL.label(str(v), 1, grid=GRID, max_index=v - 1) == ('out_of_range', 'out_of_range_grid_price')
    assert FL.MAX_INDEX == 20
    assert FL.label('12', 5, grid=GRID) == ('out_of_range', 'out_of_range_other')       # <= 20 but not a grid point
    assert FL.label('20', 12) == ('out_of_range', 'out_of_range_other')                 # no grid


def test_the_cap_rule():
    assert FL.at_cap({'finish_reason': 'length'}, 8) is True
    assert FL.at_cap({'finish_reason': 'stop', 'completion_tokens': 8}, 8) is False    # finish_reason outranks tokens
    assert FL.at_cap({'completion_tokens': 8}, 8) is True
    assert FL.at_cap({'completion_tokens': 3}, 8) is False
    assert FL.at_cap({'completion_tokens': 8}, None) is None
    assert FL.at_cap(None, 8) is None and FL.at_cap({}, 8) is None


def test_the_labeller_is_total():
    for reply in EDGE + ['\x00', '#', '*', '-', '>', '<', '[', '``', '""']:
        for n in (0, 1, 12):
            b, lab = FL.label(reply, n, meta={'completion_tokens': True, 'reasoning_tokens': 'x'}, grid={'step': 0})
            assert lab in FL.LABELS + (None,)


# ------------------------------------------------------------------------------------------------ the exploratory replies
def test_the_exploratory_replies_reclassify_with_the_panels_option_counts():
    ns = _counts()
    assert len(ns) == 240
    rows = _explore()
    assert len(rows) == 3498
    for name, r in rows:
        assert FL.base(r['reply'], ns[r['i']]) == (r['index'], r['unusable']), (name, r)


def test_every_unusable_exploratory_reply_is_labelled():
    ns = _counts(); hist = collections.Counter()
    for name, r in _explore():
        b, lab = FL.label(r['reply'], ns[r['i']], grid=GRID)
        assert (b is None) == (r['unusable'] is None), (name, r)
        if b is not None:
            assert lab in FL.LABELS
            hist[lab] += 1
        if r['unusable'] in ('unparseable', 'empty'):      # n-independent: safe without the panel's counts
            assert FL.base(r['reply'], 1)[1] == FL.base(r['reply'], 10 ** 6)[1] == r['unusable']
    # the 72 unusable replies of the exploratory screens (no meta was recorded there)
    # (three qwen3-30b-a3b-instruct-2507 replies '10' to one-option menus are ambiguous: price 10 or index 10)
    assert hist == {'visible_reasoning_cut': 31, 'out_of_range_other': 24, 'out_of_range_grid_price': 10,
                    'out_of_range_ambiguous': 3, 'echoed_option_line': 3, 'marked_up_number': 1}


# ------------------------------------------------------------------------------------------------ the labels file
def _record(path, replies, metas=None, cohort=2, max_tokens=8):
    metas = metas or {}
    lines = [dict(j='header', kind='reliability screen', cohort=cohort, model={'slug': 'x', 'max_tokens': max_tokens})]
    for i, reply in enumerate(replies):
        lines.append(dict(j='req', rid=i + 1, key=str(i)))
        rec = dict(j='recv', rid=i + 1, key=str(i), reply=reply)
        if i in metas:
            rec['meta'] = metas[i]
        lines.append(rec)
    path.write_text(''.join(json.dumps(x) + '\n' for x in lines))


def test_the_labels_file_is_built_from_the_receipts_and_recomputed(tmp_path):
    rec = tmp_path / 'SCREEN.t0.c2.calllog.jsonl'
    replies = ['3', 'To maximize your earnings, you should', '110', '', '11: bid 65', '1.']
    _record(rec, replies, metas={1: {'finish_reason': 'length'}, 3: {'finish_reason': 'length', 'reasoning_tokens': 8}})
    ns = [12] * len(replies)
    doc = FL.screen_labels(str(rec), ns, 't0', grid=GRID)
    assert doc['record'] == rec.name and doc['record_sha'] == hashlib.sha256(rec.read_bytes()).hexdigest()
    assert doc['cohort'] == 2 and doc['condition'] == 't0' and doc['max_tokens'] == 8 and doc['grid'] == GRID
    assert doc['labeller_sha'] == hashlib.sha256(pathlib.Path(FL.__file__).read_bytes()).hexdigest()
    assert doc['unusable'] == 5 and doc['missing'] == []
    assert doc['histogram'] == {'visible_reasoning_cut': 1, 'out_of_range_grid_price': 1, 'reasoning_leak': 1,
                                'echoed_option_line': 1, 'index_with_punctuation': 1}
    assert doc['items'][0] == {'i': 1, 'base': 'unparseable', 'label': 'visible_reasoning_cut'}
    assert [x['i'] for x in doc['items']] == [1, 2, 3, 4, 5]
    lp = tmp_path / 'SCREEN_RESULT.t0.labels.json'
    lp.write_text(json.dumps(doc, sort_keys=True, separators=(',', ':')))
    assert FL.recompute(str(lp), str(rec), ns, 't0', grid=GRID)[0] is True
    assert FL.recompute(str(lp), str(rec), ns, 'core', grid=GRID)[0] is False          # another condition
    assert FL.recompute(str(lp), str(rec), [1] * len(replies), 't0', grid=GRID)[0] is False   # another panel
    with rec.open('a') as f:                                                           # a later receipt replaces one
        f.write(json.dumps(dict(j='recv', rid=99, key='0', reply='nope')) + '\n')
    assert FL.recompute(str(lp), str(rec), ns, 't0', grid=GRID)[0] is False
    assert FL.recompute(str(tmp_path / 'absent.json'), str(rec), ns, 't0', grid=GRID)[0] is False


def test_a_torn_final_line_is_ignored_and_a_missing_reply_is_listed(tmp_path):
    rec = tmp_path / 'SCREEN.c1.calllog.jsonl'
    _record(rec, ['3', 'x'])
    with rec.open('a') as f:
        f.write('{"j": "recv", "rid": 3, "key": "2", "rep')
    doc = FL.screen_labels(str(rec), [12, 12, 12], 'core')
    assert doc['missing'] == [2] and doc['unusable'] == 1
    rec.write_text(rec.read_text() + '\n' + json.dumps({'j': 'recv'}) + '\n')
    with pytest.raises(ValueError):
        FL.screen_labels(str(rec), [12], 'core')


def _runner_function(name):
    tree = ast.parse(RUNNER.read_text())
    return next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)


def test_the_runner_writes_the_labels_file_under_the_screen_result_prefix_and_never_reads_it():
    src = RUNNER.read_text()
    fn = _runner_function('screen_labels_path')
    ns = {'os': os}
    exec(compile(ast.Module(body=[_runner_function('screen_result_path'), fn], type_ignores=[]), 'r', 'exec'), ns)
    assert ns['screen_labels_path']('d', 'core') == os.path.join('d', 'SCREEN_RESULT.labels.json')
    assert ns['screen_labels_path']('d', 't0') == os.path.join('d', 'SCREEN_RESULT.t0.labels.json')
    assert all(os.path.basename(ns['screen_labels_path']('d', c)).startswith('SCREEN_RESULT') for c in ('core', 't0'))
    assert "bn.startswith('SCREEN_RESULT')" in src                     # _new_cohort moves every SCREEN_RESULT* file
    for name in ('verify_screen', 'screen_passed'):                   # the pass rule and counts never read the labels
        body = ast.unparse(_runner_function(name))
        assert 'FL.' not in body and 'labels' not in body
    run = ast.unparse(_runner_function('run_screen_for_model'))
    assert run.index('screen_result_path(out_dir, condition)') < run.index('write_screen_labels(out_dir, condition')
    assert 'FL.' not in run                                           # only through the non-fatal writer
    assert 'screen_labels_path(out_dir, condition)' in ast.unparse(_runner_function('write_screen_labels'))
    assert 'recompute_labels' in src


def test_grid_is_the_runners_screen_grid():
    """GRID is the price grid the runner hands the labeller: llm_runner._screen_grid() (compiled from its source, since
    llm_runner refuses to import without the simulation) over the configuration ac_sim loads (its CONFIG_PATH)."""
    m = re.search(r"CONFIG_PATH = os\.path\.join\(ROOT, 'config', '([^']+\.json)'\)", AC_SIM.read_text())
    assert m, 'ac_sim.py no longer names its configuration the expected way'
    cfg = json.loads((AC_SIM.parents[1] / 'config' / m.group(1)).read_text())
    ns = {'S': type('S', (), {'CFG': cfg})}
    exec(compile(ast.Module(body=[_runner_function('_screen_grid')], type_ignores=[]), str(RUNNER), 'exec'), ns)
    assert ns['_screen_grid']() == GRID


def _labels_writer(screen_labels, write_atomic):
    """The runner's write_screen_labels, compiled from its source with stand-ins for FL, _write_atomic and the grid."""
    fns = [_runner_function(n) for n in ('screen_result_path', 'screen_labels_path', 'write_screen_labels')]
    ns = {'os': os, 'FL': type('FL', (), {'screen_labels': staticmethod(screen_labels)}),
          '_write_atomic': write_atomic, '_screen_grid': lambda: dict(GRID)}
    exec(compile(ast.Module(body=fns, type_ignores=[]), str(RUNNER), 'exec'), ns)
    return ns['write_screen_labels']


def _json_writer(path, obj):
    pathlib.Path(path).write_text(json.dumps(obj, sort_keys=True, separators=(',', ':')))


def test_the_labels_write_is_non_fatal(tmp_path):
    rec = tmp_path / 'SCREEN.t0.c2.calllog.jsonl'
    _record(rec, ['3', 'x'])
    prompts = [{'options': list(range(12))}] * 2
    lp = tmp_path / 'SCREEN_RESULT.t0.labels.json'
    ok = _labels_writer(FL.screen_labels, _json_writer)(str(tmp_path), 't0', str(rec), prompts)     # the real labeller
    assert ok is True and FL.recompute(str(lp), str(rec), [12, 12], 't0', grid=GRID)[0] is True

    def boom(*a, **k):
        raise KeyError('options')
    assert _labels_writer(boom, _json_writer)(str(tmp_path), 't0', str(rec), prompts) is False      # never raises
    assert json.loads(lp.read_text()) == {'error': "KeyError: 'options'"}
    assert FL.recompute(str(lp), str(rec), [12, 12], 't0', grid=GRID)[0] is False                  # not the rebuilt one
    assert _labels_writer(FL.screen_labels, _json_writer)(str(tmp_path), 't0', str(rec), [{}, {}]) is False
    assert json.loads(lp.read_text())['error'].startswith('KeyError')                               # a bad panel too

    def disk_full(path, obj):
        raise OSError(28, 'No space left on device')
    assert _labels_writer(FL.screen_labels, disk_full)(str(tmp_path), 'core', str(rec), prompts) is False  # skipped
    assert not (tmp_path / 'SCREEN_RESULT.labels.json').exists()


# ------------------------------------------------------------------------------------------------ untouched identities
def _git(*args):
    try:
        p = subprocess.run(['git', '-C', str(ROOT)] + list(args), capture_output=True, timeout=30)
    except Exception:                                   # noqa: BLE001
        return None
    return p.stdout if p.returncode == 0 else None


def _base():
    b = _git('merge-base', 'HEAD', 'main')
    return b.decode().strip() if b else None


def _analysis_identity():
    """analyze.analysis_code_hash() and analyze.analysis_files(), run from analyze.py's own source: the two functions
    and the CONFIG assignment, compiled with analyze's names (its import needs scipy, which the test needs not)."""
    an = ROOT / 'Projects' / 'AgenticCapital' / 'experiment1' / 'analysis' / 'analyze.py'
    tree = ast.parse(an.read_text())
    keep = [n for n in tree.body if (isinstance(n, ast.FunctionDef) and n.name in ('analysis_files', 'analysis_code_hash'))
            or (isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', None) == 'CONFIG')]
    assert len(keep) == 3
    from experiments.agenticcapital_production import service as SV
    ns = {'os': os, 'hashlib': hashlib, 'HERE': str(an.parent), 'ROOT': str(an.parent.parent), 'SV': SV}
    exec(compile(ast.Module(body=keep, type_ignores=[]), str(an), 'exec'), ns)
    return ns['analysis_code_hash'](), list(ns['analysis_files']())


def test_the_analysis_identity_is_unchanged():
    now, files = _analysis_identity()
    rel = [os.path.relpath(f, ROOT) for f in files]
    assert 'baseagent/production/service.py' in rel        # T2-8 moved the production layer; its bytes are unchanged
    assert not any(r.endswith(('failure_labels.py', 'llm_runner.py')) for r in rel)
    assert 'failure_labels' not in (ROOT / 'baseagent' / 'production' / 'service.py').read_text()
    base = _base()
    if base is None:
        pytest.skip('no git merge-base with main')
    h = hashlib.sha256()
    for r in rel:
        blob = _git('show', f'{base}:{r}')
        if blob is None and r.startswith('baseagent/production/'):    # a branch point before T2-8's move
            blob = _git('show', f"{base}:experiments/agenticcapital_production/{r[len('baseagent/production/'):]}")
        assert blob is not None, r
        h.update(hashlib.sha256(blob).digest())
    assert h.hexdigest() == now, 'analysis_code_hash moved since the branch point'


@pytest.mark.skipif(not ON_01, reason="0.2 may change the pin guard and pinned files; release/0.1 keeps this check (D21)")
def test_the_harness_pin_guard_and_harness_files_are_unchanged():
    from experiments.agenticcapital_production import identity as ID
    assert not any('failure_labels' in f for f in ID.HARNESS_FILES)       # hashed through production_files instead
    assert ID.PRODUCTION_DIR == 'experiments/agenticcapital_production'
    base = _base()
    if base is None:
        pytest.skip('no git merge-base with main')
    for f in ('tests/test_harness_pin_guard.py',):
        assert _git('show', f'{base}:{f}') == (ROOT / f).read_bytes(), f
    old = _git('show', f'{base}:experiments/agenticcapital_production/identity.py')
    tree = ast.parse(old.decode())
    want = next(ast.literal_eval(n.value) for n in tree.body
                if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', None) == 'HARNESS_FILES')
    assert tuple(ID.HARNESS_FILES) == tuple(want)
