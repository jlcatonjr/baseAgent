"""Tests for the results guide (Plan B1 step 8). They read the analysis code and the synthetic fixtures only."""
import ast, itertools, json, os, re, subprocess, sys
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
GUIDE = os.path.dirname(HERE)
ANALYSIS_DIR = os.path.join(os.path.dirname(GUIDE), 'analysis')
sys.path[:0] = [GUIDE, ANALYSIS_DIR]
import render_guide as R          # noqa: E402
import analysis as A              # noqa: E402  (pure: numpy, scipy and the analysis config)

LM = R.load_map()
FIX = os.path.join(GUIDE, 'fixtures', 'synthetic')
LABELISH = ('agrees', 'not contradicted', 'temperature-dependent', 'no T=', 'T=1', 'no temperature', 'not checked',
            'not completed', 'unassessable', 'equivalent', 'materially', 'unresolved', 'adds', 'subtracts', 'follows',
            'mixed', 'disciplined', 'partly', 'not shown', 'outperforms')
# f-string labels in the code, with one sample each: a new f-string label in the code fails test_fstring_heads_closed
FSTRING_SAMPLES = {
    'unassessable: no defined ': 'unassessable: no defined realized_loss_share',
    'unassessable: controls missing ': 'unassessable: controls missing [] or unexpected [\'X\']',
    'adds on efficiency; price ': 'adds on efficiency; price unassessable',
    'adds on price; efficiency ': 'adds on price; efficiency unresolved',
    'subtracts on efficiency; price ': 'subtracts on efficiency; price unresolved',
    'subtracts on price; efficiency ': 'subtracts on price; efficiency unassessable',
    'follows on efficiency; price ': 'follows on efficiency; price unassessable',
    'follows on price; efficiency ': 'follows on price; efficiency unresolved',
    'not checked at T=0: the temperature-zero screen failed: ':
        'not checked at T=0: the temperature-zero screen failed: 5 unusable replies in 240 (the pass rule allows at most 4)',
    'not checked at T=0: the temperature-zero screen was not completed: ':
        'not checked at T=0: the temperature-zero screen was not completed: reason',
    'not checked at T=0: ': 'not checked at T=0: LL-B-t0 has 3 of 60 runs',
    'not completed: ': 'not completed: LT-B has 1 of 40 planned runs',
}


def _strings(path):
    """Plain string constants and the literal heads of f-strings in a module (source only; nothing is imported)."""
    tree = ast.parse(open(path).read())
    plain, heads, parts = set(), set(), set()
    for n in ast.walk(tree):
        if isinstance(n, ast.JoinedStr):
            parts |= {id(v) for v in n.values}
            if n.values and isinstance(n.values[0], ast.Constant):
                heads.add(n.values[0].value)
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in parts:
            plain.add(n.value)
    return plain, heads


CODE = [os.path.join(ANALYSIS_DIR, f) for f in ('analysis.py', 'analyze.py')]


def test_cell_label_outputs_all_mapped():
    """Run the registered cell_label over every pair of three-way classifications and map each output."""
    classes = ['equivalent', 'materially higher', 'materially lower', 'unresolved',
               'unassessable: fewer than two defined observations', 'unassessable: fewer than 80% of runs traded']
    for e, p in itertools.product(classes, repeat=2):
        R.map_label(A.cell_label(e, p), LM)


def test_plain_label_constants_all_mapped():
    for path in CODE:
        plain, _ = _strings(path)
        for s in plain:
            if s.startswith(LABELISH) and len(s) < 120 and '\n' not in s and not s.endswith((':', ': ')):
                try:
                    R.map_label(s, LM)
                except R.UnmappedLabel:
                    if s.split(':')[0] in ('unassessable', 'not completed', 'not checked at T=0'):
                        continue      # an f-string head fragment, checked below
                    if ' ' not in s or s in NON_LABELS:
                        continue
                    pytest.fail(f'{os.path.basename(path)}: label-like string not in label_map.json: {s!r}')


NON_LABELS = {'not run', 'equivalence_interval', 'materially higher', 'adds materially'}   # mapped or key names


def test_fstring_heads_closed():
    seen = set()
    for path in CODE:
        _, heads = _strings(path)
        seen |= {h for h in heads if h.startswith(LABELISH)}
    unknown = {h for h in seen if not any(h.startswith(k) or k.startswith(h) for k in FSTRING_SAMPLES)}
    assert not unknown, f'new f-string labels in the analysis code; add them to label_map.json and here: {unknown}'
    for sample in FSTRING_SAMPLES.values():
        R.map_label(sample, LM)


def test_qualifier_and_prefixes():
    e, q, p = R.map_label('price: adds (centering only)', LM)
    assert p == 'price: ' and not q
    e, q, p = R.map_label('follows' + R.QUALIFIER, LM)
    assert q and e['string'] == 'follows'


def test_unmapped_is_refused():
    with pytest.raises(R.UnmappedLabel):
        R.map_label('LLM traders are better', LM)


@pytest.fixture(scope='module')
def fixtures():
    subprocess.run([sys.executable, os.path.join(GUIDE, 'build_synthetic.py')], check=True)
    return R.read_hash_table(os.path.join(FIX, 'HASHES.md')), sorted(
        os.path.join(FIX, d, 'ANALYSIS.json') for d in os.listdir(FIX) if os.path.isdir(os.path.join(FIX, d)))


def test_render_all_variants(fixtures):
    table, paths = fixtures
    out = R.render(paths, table, LM)
    assert out.count('SYNTHETIC DATA') == len(paths)
    assert 'Recorded departure' in out and '(code text; no spec sentence; open for Kevin)' in out
    for d in ('synthetic-a', 'synthetic-b', 'synthetic-c', 'synthetic-d'):
        assert f'## {d}' in out


def test_no_cross_model_aggregate(fixtures):
    """Each model's section depends only on its own file: rendering together equals rendering apart."""
    table, paths = fixtures
    together = R.render(paths, table, LM)
    for pth in paths:
        alone = R.render([pth], table, LM).split('\n', 4)[4]
        assert alone in together


def test_hash_mismatch_refused(fixtures, tmp_path):
    table, paths = fixtures
    bad = tmp_path / 'ANALYSIS.json'
    bad.write_text(open(paths[0]).read().replace('"cohort": 1', '"cohort": 2'))
    with pytest.raises(R.RefusedInput):
        R.render([str(bad)], table, LM)


@pytest.mark.parametrize('name', ['gpt-4o-mini_confirmatory_1.result.json', 'T51_INDEX_PRICE_MISREADS.json',
                                  'x.journal.jsonl', 'runs.jsonl'])
def test_refused_paths(name, fixtures, tmp_path):
    table, _ = fixtures
    p = tmp_path / name
    p.write_text('{}')
    with pytest.raises(R.RefusedInput):
        R.check_input(str(p), table)


def test_readme_reader_reads_only_hash_lines(tmp_path):
    lines = ['x'] * 35 + ['| m | a | `' + 'a' * 64 + '` | `' + 'b' * 64 + '` |'] + ['y'] * 10 + \
            ['| leak | a | `' + 'c' * 64 + '` | `' + 'd' * 64 + '` |']
    p = tmp_path / 'README.md'
    p.write_text('\n'.join(lines))
    t = R.read_hash_table(str(p), R.README_HASH_LINES)
    assert list(t) == ['m']


def test_spec_hash_bound():
    """The map's spec line numbers hold only for the spec it was derived from; an edited spec fails here."""
    import hashlib
    spec = os.path.join(os.path.dirname(GUIDE), 'spec', 'EXPERIMENT_1_SPEC_PART_A_CONTENT.md')
    assert hashlib.sha256(open(spec, 'rb').read()).hexdigest() == LM[0]['derived_from']['spec_sha256'], \
        'the spec changed: re-derive label_map.json line references and have Kevin re-review'


def test_spec_quotes_verbatim():
    """Every spec_rule_text quoted from the spec appears in it (whitespace-normalised)."""
    spec = os.path.join(os.path.dirname(GUIDE), 'spec', 'EXPERIMENT_1_SPEC_PART_A_CONTENT.md')
    text = ' '.join(open(spec).read().replace('**', '').replace('`', '').split())   # markdown emphasis is not wording
    missing = []
    for group in ('contrast_classifications', 'cell_labels', 'robustness_labels'):
        for e in LM[0][group]:
            q = e.get('spec_rule_text')
            if q and str(e.get('spec_ref', '')).startswith('spec:'):
                for part in q.split(' | '):
                    part = part.rsplit(' (C', 1)[0] if part.endswith(')') and ' (C' in part[-6:] else part
                    if ' '.join(part.split()) not in text:
                        missing.append(part[:80])
    assert not missing, missing


def test_hash_table_real_format(tmp_path):
    """Rows in the real README's format: a code, then "the same", then a second code; read from lines 36-41 only."""
    a, b = 'a' * 64, 'c' * 64
    rows = ['| Model | Analysed under | Analysis code | `ANALYSIS.json` SHA-256 |', '|---|---|---|---|',
            f'| m1 | its run checkout at `{"1" * 40}` (configuration v16) | `{a}` | `{"2" * 64}` |',
            f'| m2 | its run checkout at `{"3" * 40}` (v19) | the same | `{"4" * 64}` |',
            f'| m3 (cohort 3) | the v20 runner | the same | `{"5" * 64}` |',
            f'| m4 | the v16 run checkout | `{b}` | `{"6" * 64}` |']
    p = tmp_path / 'README.md'
    p.write_text('\n'.join(['x'] * 35 + rows + ['| leak | x | `' + 'd' * 64 + '` | `' + 'e' * 64 + '` |']))
    t = R.read_hash_table(str(p), R.README_HASH_LINES)
    assert t == {'m1': dict(analysis_code=a, sha256='2' * 64), 'm2': dict(analysis_code=a, sha256='4' * 64),
                 'm3': dict(analysis_code=a, sha256='5' * 64), 'm4': dict(analysis_code=b, sha256='6' * 64)}


def test_registered_code_vocabulary_same():
    """The registered analyze.py (05f7fd48..., commit 5b9fb873) emits no label string the current one lacks."""
    import hashlib
    rel = 'Projects/AgenticCapital/experiment1/analysis/analyze.py'
    try:
        old = subprocess.run(['git', 'show', f'5b9fb873:{rel}'], cwd=GUIDE, capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip('git history not available')
    assert hashlib.sha256(old).hexdigest().startswith('05f7fd48')
    tree_old = ast.parse(old.decode())
    def labels(tree):
        out = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.startswith(LABELISH):
                out.add(n.value)
        return out
    new = labels(ast.parse(open(CODE[1]).read()))
    assert labels(tree_old) <= new, labels(tree_old) - new


def test_fixtures_obey_their_own_rules(fixtures):
    """Synthetic intervals are nested (99.375% contains 98.75%) and satisfy the rule for their own label (spec:1141-1142);
    every qualifier is backed by a sensitive collapse_sensitivity entry (analyze.py:710-719)."""
    _, paths = fixtures
    QBACK = {'LS-B': ['C1'], 'LT-B': ['C3'], 'Tier B minus Tier A (LS-B against LS-A)': ['C7'],
             'LS-B against the informed controls': ['C8']}
    for pth in paths:
        d = json.load(open(pth))
        for cid, c in d['contrasts'].items():
            if c.get('kind') != 'three_way' or 'equivalence_interval' not in c:
                continue
            eq, dr, delta, cls = c['equivalence_interval'], c['directional_interval'], c['delta'], c['classification']
            assert dr[0] <= eq[0] and eq[1] <= dr[1], (pth, cid, 'not nested')
            ok = {'materially higher': dr[0] > delta, 'materially lower': dr[1] < -delta,
                  'equivalent': -delta < eq[0] and eq[1] < delta and not (dr[0] > delta or dr[1] < -delta),
                  'unresolved': not (dr[0] > delta or dr[1] < -delta or (-delta < eq[0] and eq[1] < delta))}[cls]
            assert ok, (pth, cid, cls)
        for k, v in d['labels'].items():
            if v.endswith(R.QUALIFIER):
                assert any(d['collapse_sensitivity'].get(c, {}).get('sensitive') for c in QBACK[k]), (pth, k)


# ------------------------------------------------------------------------------------------------ wave 2: coverage
TOP = {'model', 'plan_sha', 'cohort', 'analysis_code', 'exploratory', 'expected_service', 'runtime', 'inference',
       'contrasts', 'labels', 'collapse_sensitivity', 'interaction', 'lower_tail', 'incomplete_cells',
       'pilot_runs_excluded', 'runs_of_other_cohorts_excluded', 'side_runs', 'robustness', 'decisions_only_argmax',
       'departure'}
RELATIVE = {3: 'contrasts.*.', 5: 'contrasts.*.', 8: 'interaction.', 9: 'decisions_only_argmax.'}
NOT_KEYS = {'qualifier', 'departures[0].label', 'ANALYSIS.json', 'label_map.json', 'secondary_analysis',
            'eff', 'abs_err', 'rms_err', 'trades', 'traded', 'exposure_share', 'realized_loss_share'}


def _expand(path):
    """'a.{x, y | z}.<P|Q>' -> every concrete alternative; '<cell>', '<Cn>', '<C1..C8>' and 'Cn' become '*'."""
    path = re.sub(r"\[\s*'([^']+)'\s*\]", r'.\1', ' '.join(path.split()))
    m = re.search(r'\{([^}]*)\}|<([^>]*)>', path)
    if not m:
        segs = [('*' if s in ('Cn',) else s) for s in path.split('.')]
        alts = [s.split('|') for s in segs]
        return ['.'.join(x) for x in itertools.product(*alts)]
    body = m.group(1) if m.group(1) is not None else m.group(2)
    opts = ['*'] if m.group(2) is not None and '|' not in body else [o.strip() for o in re.split(r'[,|]', body)]
    return [x for o in opts for x in _expand(path[:m.start()] + o + path[m.end():])]


def structure_paths():
    """Every ANALYSIS.json key path that STRUCTURE.md sections 0-9 list (backticked), expanded."""
    text = open(os.path.join(GUIDE, 'STRUCTURE.md')).read()
    secs = re.split(r'^## (\d+)\. ', text, flags=re.M)
    out = set()
    for num, body in zip(secs[1::2], secs[2::2]):
        n = int(num)
        if n > 9 or n in (1, 2):                     # 1, 2 and 10 are [text]
            continue
        for raw in re.findall(r'`([^`]+)`', body, flags=re.S):
            raw = re.sub(r'\.\s+', '.', ' '.join(raw.split()))
            bare = re.sub(r"\[\s*'[^']+'\s*\]|\{[^}]*\}", '', raw)       # quoted keys and brace groups may hold spaces
            if raw in NOT_KEYS or '/' in raw or ' ' in bare or re.search(r'\.(py|md|json)$', raw) \
                    or re.fullmatch(r'[0-9a-f]{6,}…?', raw):
                continue
            head = re.split(r"[.\[{]", raw)[0]
            if head not in TOP:
                if n not in RELATIVE:
                    continue
                raw = RELATIVE[n] + raw
            out |= set(_expand(raw))
    return out


def _match(spec, read):
    s, r = spec.split('.'), read.split('.')
    return len(r) >= len(s) and all(a == '*' or a == b for a, b in zip(s, r))


@pytest.fixture(scope='module')
def logs(fixtures):
    table, paths = fixtures
    out = {}
    for pth in paths:
        doc = R.check_input(pth, table)
        log = []
        text = R.render_model(doc, LM, log)
        out[pth] = (doc, log, text)
    return out


def test_structure_paths_parsed():
    """The parser sees the paths of every filled section (a guard against a silently empty coverage test)."""
    ps = structure_paths()
    for p in ('contrasts.*.equivalence_interval', 'contrasts.*.rates.exposure_share.ziu_lcb',
              'contrasts.*.per_control.ZIP-tuned.lower', 'labels.LS-B against the informed controls',
              'collapse_sensitivity.C7.LS-A', 'robustness.cells.LL-B-t0.declared', 'robustness.t0_screen.reason',
              'side_runs.finer_grid.status', 'side_runs.finer_grid.agree', 'side_runs.extensions.*.trading_share',
              'interaction.ci95', 'decisions_only_argmax.strict_check', 'departure.record_sha256',
              'incomplete_cells.*.missing', 'lower_tail.*.runs_below_comparator_1st_percentile', 'expected_service'):
        assert p in ps, p
    assert len(ps) > 100


def test_every_structure_path_rendered(logs):
    """Every key path STRUCTURE.md sections 0-9 say ANALYSIS.json fills is read by the renderer for some fixture."""
    read = {p for _, log, _ in logs.values() for p, _ in log}
    missing = sorted(s for s in structure_paths() if not any(_match(s, r) for r in read))
    assert not missing, missing


def _scalars(v):
    if isinstance(v, (list, tuple)):
        return [x for y in v for x in _scalars(y)]
    return [v] if isinstance(v, (int, float)) and not isinstance(v, bool) else []


def test_rendered_numbers_equal_fixture(logs):
    """Every number the renderer reads is printed as the fixture holds it, in that model's own section."""
    for pth, (doc, log, text) in logs.items():
        for path, v in log:
            for x in _scalars(v):          # as a whole token: '0.3x' or '10.3' does not count as 0.3
                assert re.search(r'(?<![\w.-])' + re.escape(R._n(x)) + r'(?![\w.])|(?<![\w.-])'
                                 + re.escape(R._n(x)) + r'\.\s', text), (pth, path, x)
        c1 = doc['contrasts']['C1']
        if 'equivalence_interval' in c1:
            assert R._iv(c1['equivalence_interval']) in text and R._iv(c1['directional_interval']) in text


def test_fixture_values_rendered_exactly(logs):
    """Spot checks against fixed fixture values (build_synthetic.py)."""
    by = {d['model']: t for d, _, t in logs.values()}
    assert '98.75% equivalence interval [-0.01, 0.01]; 99.375% directional interval [-0.013, 0.013]' in by['synthetic-a']
    assert 'exposure_share: LLM mean 0.08 (n 40, 0 undefined), upper bound 0.15; ZI-U mean 0.4, lower bound 0.3\n' \
        in by['synthetic-a']
    assert 'against GD: difference 0.06, lower end 0.03, method distribution-free (degenerate sample)' in by['synthetic-a']
    assert 'Degenerate samples' in by['synthetic-a']
    s5 = '  - otherwise any price-discovery claim is stated as holding on the spacing-5 grid only.'
    assert s5 in by['synthetic-b'] and s5 not in by['synthetic-a']          # agree false / agree true
    assert '99.375% interval of (LLM error minus ZI-C error) [1, 7]' in by['synthetic-b']
    assert 'Institution interaction: not computed (null).' in by['synthetic-c']
    assert 'it can be negative because constrained LLM trading is poor' in by['synthetic-a']
    assert 'Runs trading: 20 of 40' in by['synthetic-d']
    assert 'strict check: stops: 3 of 1000 checked replies' in by['synthetic-d']
    assert 'C8 is not powered' in by['synthetic-c']


def test_scope_line_per_contrast(logs):
    for doc, _, text in logs.values():
        for cid in doc['contrasts']:
            cell = R.SCOPE[cid][0]
            assert f"- **{cid}**" in text
            assert f"Scope: model {doc['model']}; cell {cell}; world {R.CELLS[cell][0]}; {R.CELLS[cell][1]};" in text


def test_renderer_sentences_verbatim():
    spec = os.path.join(os.path.dirname(GUIDE), 'spec', 'EXPERIMENT_1_SPEC_PART_A_CONTENT.md')
    text = ' '.join(open(spec).read().replace('**', '').replace('`', '').split())
    for k, e in LM[0]['renderer_sentences'].items():
        assert ' '.join(e['spec_rule_text'].split()) in text, k
    for g in ('contrast_other_strings', 'side_and_descriptive_strings'):
        for e in LM[0][g]:
            if e.get('spec_rule_text'):
                assert ' '.join(e['spec_rule_text'].split()) in text, e['key']


def test_unmapped_other_string_refused(fixtures):
    table, paths = fixtures
    doc = json.load(open(paths[0]))
    doc['contrasts']['C1']['method'] = 'percentile'
    with pytest.raises(R.UnmappedLabel):
        R.render_model(doc, LM)
    doc = json.load(open(paths[0]))
    doc['inference'] = 'exact'
    with pytest.raises(R.UnmappedLabel):
        R.render_model(doc, LM)


def test_fixture_c5_c6_c8_and_labels_obey_rules(fixtures):
    """C5 (spec:1147-1151), C6 (:1155-1162) and C8 (:1163-1168) fixtures satisfy their own rule, and every cell label is
    what the registered cell_label gives for its fixture's classifications."""
    _, paths = fixtures
    for pth in paths:
        d = json.load(open(pth))
        C = d['contrasts']
        c5 = C['C5']
        if 'interval' in c5:
            lo, hi = c5['interval']
            cls = ('adds materially' if hi < -c5['material'] else 'adds' if hi < 0 else 'subtracts' if lo > 0
                   else 'unresolved')
            if cls.startswith('adds') and not (c5['activity_safeguard'] and c5['dispersion_safeguard']):
                cls += ' (centering only)'
            assert c5['classification'] == cls and lo <= c5['diff'] <= hi, pth
        c6 = C['C6']
        if 'rates' in c6:
            r = c6['rates'].values()
            cls = ('disciplined' if all(v['llm_ucb'] < min(c6['tau'], v['ziu_lcb']) for v in r) else
                   'partly disciplined' if all(v['llm_ucb'] < v['ziu_lcb'] for v in r) else 'not shown')
            assert c6['classification'] == cls, pth
            assert all(v['llm_mean'] <= v['llm_ucb'] and v['ziu_lcb'] <= v['ziu_mean'] for v in r), pth
        for c8 in [C['C8']] + [d['robustness']['t0_classifications'].get('C8') or {}]:
            if 'per_control' in c8:
                ok = all(v['lower'] > 0 for v in c8['per_control'].values())
                assert c8['classification'] == ('outperforms all informed controls' if ok else 'not shown'), pth
                assert set(c8['per_control']) == set(A.INFORMED), pth
        for cell, (e, p) in (('LS-B', ('C1', 'C2')), ('LT-B', ('C3', 'C4'))):
            got = d['labels'][cell]
            if got != 'not completed':
                want = A.cell_label(C[e]['classification'], C[p]['classification'])
                assert got in (want, want + R.QUALIFIER), (pth, cell)
