"""Tests for the control-runs example (Plan B1 step 21, D-B4). They read only the two allowlisted v16 control files."""
import copy, gzip, json, os, re, sys
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
GUIDE = os.path.dirname(HERE)
sys.path[:0] = [GUIDE, os.path.join(GUIDE, 'examples')]
import controls_example as X      # noqa: E402
import render_guide as R          # noqa: E402

SUMMARY = os.path.join(X.RESULTS, 'controls_v16.json')
RUNS = os.path.join(X.RESULTS, 'controls_v16_runs.jsonl.gz')


@pytest.fixture(scope='module')
def data():
    return X.load(SUMMARY, RUNS)


@pytest.fixture(scope='module')
def text(data):
    return X.render(*data)


def _section(text, arm):
    m = re.search(rf'^## {re.escape(arm)}\n(.*?)(?=^## |\Z)', text, re.S | re.M)
    assert m, arm
    return m.group(0).rstrip("\n")          # the last section ends the file, without the blank line


def test_banner_first(text):
    assert text.splitlines()[2] == X.BANNER
    assert "configuration v16); not Experiment 1's LLM results. Descriptive only; no contrast or label is computed." \
        in X.BANNER


def test_committed_example_is_current(text):
    assert open(os.path.join(GUIDE, 'examples', 'CONTROLS_EXAMPLE.md')).read() == text


def test_every_arm_and_cell_separately(data, text):
    _, cells = data
    assert {k[1] for k in cells} == set(X.ARMS)
    for arm in X.ARMS:
        sec = _section(text, arm)
        assert re.search(rf'^- {re.escape(arm)}: .*n \d+', text, re.M), f'no n line for {arm}'
        for k in cells:
            head = f'### {X.cell_name(*k)}'
            assert (head in sec) == (k[1] == arm)


def test_one_arm_alone_equals_its_section(data, text):
    """Rendering an arm with only its own runs (plus ZI-C's, for the lower tail's threshold) gives the same section."""
    head, cells = data
    for arm in X.ARMS:
        alone = {k: v for k, v in cells.items() if k[1] in (arm, 'ZI-C')}
        assert _section(X.render(head, alone), arm) == _section(text, arm)


def test_other_arms_do_not_move_a_section(data, text):
    """Perturbing every non-ZI-C arm but one leaves that arm's section unchanged (no figure across arms)."""
    head, cells = data
    for arm in X.ARMS:
        if arm == 'ZI-C':
            continue
        bent = copy.deepcopy(cells)
        for k, rows in bent.items():
            if k[1] not in (arm, 'ZI-C'):
                for m in rows:
                    m['eff'], m['abs_err'], m['traded'] = 0.0, 999.0, 0
        assert _section(X.render(head, bent), arm) == _section(text, arm)


@pytest.mark.parametrize('bad', [
    os.path.join(X.RESULTS, 't51', 'gpt-4o-mini', 'ANALYSIS.json'),
    os.path.join(X.RESULTS, 'final', 'controls_final_v15.json'),
    os.path.join(X.RESULTS, 'controls_v15.json'),
    os.path.join(X.RESULTS, 'events_v16', 'x.jsonl'),
    os.path.join(X.RESULTS, 't51_index_price_misreads', 'controls_v16.json'),
])
def test_refuses_paths_outside_allowlist(bad):
    with pytest.raises(R.RefusedInput):
        X.check_path(bad)          # refused on the path alone: nothing is opened


def test_refuses_a_copy_elsewhere(tmp_path):
    dst = tmp_path / 'controls_v16.json'
    dst.write_bytes(open(SUMMARY, 'rb').read())
    with pytest.raises(R.RefusedInput):
        X.check_path(str(dst))


def test_refuses_a_hash_mismatch(monkeypatch):
    monkeypatch.setitem(X.ALLOWED, 'controls_v16.json', '0' * 64)
    with pytest.raises(R.RefusedInput):
        X.check_path(SUMMARY)


def _summary_key(world, arm, q, grid):
    return f"{world}|{arm}|Q{'none' if q is None else q}" + ('|g1' if grid == 1 else '')


def test_numbers_equal_recomputed(text):
    """Recompute every printed number from the runs file, independently, and against controls_v16.json's summaries."""
    summ = json.load(open(SUMMARY))['cells']
    cells = {}
    with gzip.open(RUNS, 'rt') as f:
        for line in f:
            r = json.loads(line)
            cells.setdefault((r['world'], r['arm'], r['Q'], r['grid_step']), []).append(r['measures'])
    assert len(cells) == len(summ) == 44
    for k, rows in cells.items():
        s = summ[_summary_key(*k)]['summary']
        assert s['eff']['n'] == len(rows) == summ[_summary_key(*k)]['runs']
        effs = [m['eff'] for m in rows]
        zic = sorted(m['eff'] for m in cells[(k[0], 'ZI-C', k[2], k[3])])
        thr = zic[max(0, int(0.01 * len(zic)) - 1)]
        sec = text.split(f'### {X.cell_name(*k)}\n', 1)[1].split('\n### ', 1)[0].split('\n## ', 1)[0]
        assert f'- n {len(rows)} runs (0 with undefined efficiency)' in sec
        mean = sum(effs) / len(effs)
        assert abs(mean - s['eff']['mean']) < 1e-12
        assert (f'mean {R._n(mean)}, minimum {R._n(min(effs))}; runs below the ZI-C 1st percentile ({R._n(thr)}, '
                f'same world, Q and grid step) {sum(1 for e in effs if e < thr)}') in sec
        for key in X.PRICE:
            v = [m[key] for m in rows if m[key] is not None]
            assert abs(sum(v) / len(v) - s[key]['mean']) < 1e-9 and s[key]['n'] == len(v)
            assert re.search(rf'- {key} mean (\S+) \(n {len(v)} defined\)', sec).group(1) == R._n(sum(v) / len(v))
        share = sum(m['traded'] for m in rows) / len(rows)
        assert abs(share - s['traded']['mean']) < 1e-12
        assert f'- Trading share {R._n(share)}' in sec


def test_no_registered_label_or_classification(text):
    """No string from the closed vocabulary (classifications, cell labels, robustness labels) appears."""
    m = R.load_map()[0]
    for group in ('contrast_classifications', 'cell_labels', 'robustness_labels'):
        for e in m[group]:
            if 'string' in e:
                assert e['string'] not in text, e['string']
    for word in ('equivalent', 'materially', 'unresolved', 'adds', 'subtracts', 'follows', 'outperforms',
                 'disciplined', 'unassessable'):
        assert not re.search(rf'\b{word}\b', text), word


def test_imports_no_analysis_code():
    src = open(X.__file__).read()
    assert not re.search(r'^\s*(import|from)\s+(analysis|analyze)\b', src, re.M)
