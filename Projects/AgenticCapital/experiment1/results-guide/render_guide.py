"""Render the Experiment 1 results guide from ANALYSIS.json files, in the registered vocabulary only (Plan B1).

Every classification and label string is looked up in label_map.json and printed with the spec's own rule text and
line; an unmapped string stops the render (UnmappedLabel). Each model is rendered on its own: nothing is computed
across models. Before a file is read, its SHA-256 and its analysis_code are checked against the hash table (the only
lines of results/t51/README.md this script reads, 36-41), and its path against an allowlist.

Exposure (D9): until John and Kevin release the results, run this only on the synthetic fixtures
(fixtures/synthetic/) or the example data; never on results/t51/ in a session Jim reads.

    python render_guide.py --hash-table fixtures/synthetic/HASHES.md fixtures/synthetic/<variant>/ANALYSIS.json
"""
import argparse, hashlib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
LABEL_MAP = os.path.join(HERE, 'label_map.json')
README_HASH_LINES = (36, 41)          # results/t51/README.md: the analyses table, and nothing else
QUALIFIER = ' [sensitive to the specified unseen-collapse scenario]'
PREFIXES = {'price: ': 'C5', 'discipline: ': 'C6'}
REFUSED = re.compile(r'(result\.json|journal|calllog|runs\.jsonl|T51_INDEX_PRICE_MISREADS|_pilot_|_confirmatory_|'
                     r'_robustness_|_diagnostic_)', re.I)


class UnmappedLabel(Exception):
    pass


class RefusedInput(Exception):
    pass


def load_map(path=LABEL_MAP):
    m = json.load(open(path))
    exact, patterns = {}, []
    for group in ('contrast_classifications', 'cell_labels', 'robustness_labels'):
        for e in m[group]:
            if 'string' in e:
                exact.setdefault(e['string'], e)
            elif '<' not in e['pattern']:          # '<...>' entries are composites, handled by map_label
                patterns.append((re.compile(e['pattern']), e))
    return m, exact, patterns


def map_label(s, lm):
    """Return (entry, qualified, prefix) for an emitted string, or raise UnmappedLabel."""
    _, exact, patterns = lm
    qualified = s.endswith(QUALIFIER)
    core = s[:-len(QUALIFIER)] if qualified else s
    prefix = next((p for p in PREFIXES if core.startswith(p)), None)
    if prefix:
        core = core[len(prefix):]
    if core in exact:
        return exact[core], qualified, prefix
    for rx, e in patterns:
        if rx.fullmatch(core):
            return e, qualified, prefix
    raise UnmappedLabel(repr(s))


def read_hash_table(path, lines=None):
    """Parse the analyses table: '| model | analysed under | `code` or "the same" | `sha` |'. With `lines`, only those
    lines are read from the file (the real README: 36-41); "the same" carries the code down from the row above."""
    import itertools
    with open(path) as f:
        rows = list(itertools.islice(f, lines[0] - 1, lines[1])) if lines else f.read().splitlines()
    hexre = re.compile(r'`([0-9a-f]{8,64})(?:…|\.\.\.)?`')
    table, last_code = {}, None
    for r in rows:
        cells = [c.strip() for c in r.strip().strip('|').split('|')]
        if len(cells) < 4:
            continue
        sha = hexre.search(cells[-1])
        code = hexre.search(cells[-2])
        if code:
            last_code = code.group(1)
        elif cells[-2].lower() == 'the same' and last_code:
            pass
        else:
            continue
        if sha:
            table[cells[0].split(' (')[0]] = dict(analysis_code=last_code, sha256=sha.group(1))
    return table


def check_input(path, table):
    if os.path.basename(path) != 'ANALYSIS.json' or REFUSED.search(path):
        raise RefusedInput(f'{path}: only ANALYSIS.json files are read')
    raw = open(path, 'rb').read()
    doc = json.loads(raw)
    row = table.get(doc.get('model'))
    if row is None:
        raise RefusedInput(f"{path}: model {doc.get('model')!r} is not in the hash table")
    sha = hashlib.sha256(raw).hexdigest()
    if not sha.startswith(row['sha256']):
        raise RefusedInput(f'{path}: SHA-256 {sha[:12]} does not match the hash table')
    if not str(doc.get('analysis_code', '')).startswith(row['analysis_code']):
        raise RefusedInput(f'{path}: analysis_code does not match the hash table')
    return doc


OTHER_GROUPS = ('contrast_other_strings', 'side_and_descriptive_strings', 'decisions_only_strings')
# The scope of each contrast (spec:1117-1132; cells from config/experiment1_v16.json llm_cells: arm LLM-B is Tier B,
# LLM-A Tier A, LLM-B-U Tier B without the no-loss menu). Temperature 1.0 is the estimand (spec:378-381).
SCOPE = {'C1': ('LS-B', 'efficiency', 'ZI-C'), 'C2': ('LS-B', 'price error', 'ZI-C'),
         'C3': ('LT-B', 'efficiency', 'ZI-C'), 'C4': ('LT-B', 'price error', 'ZI-C'),
         'C5': ('LL-B', 'price error', 'ZI-C'), 'C6': ('LS-U', 'exposure and realized-loss shares', 'ZI-U'),
         'C7': ('LS-B against LS-A', 'efficiency', 'LS-A'),
         'C8': ('LS-B', 'efficiency', 'the informed controls TAKE, ZIP, ZIP-posted, ZIP-tuned, GD')}
CELLS = {'LS-B': ('symmetric', 'Tier B'), 'LT-B': ('steep', 'Tier B'), 'LL-B': ('lopsided', 'Tier B'),
         'LS-U': ('symmetric', 'Tier B, unconstrained'), 'LS-B against LS-A': ('symmetric', 'Tier B minus Tier A')}
LABEL_SENS = {'LS-B': 'C1', 'LT-B': 'C3', 'Tier B minus Tier A (LS-B against LS-A)': 'C7',
              'LS-B against the informed controls': 'C8'}


def map_other(key, s, lm):
    """Return the label_map entry for a non-label string (method, direction, note, strict check), or raise
    UnmappedLabel. `key` is the ANALYSIS.json key path, with '*' for a contrast or cell."""
    for g in OTHER_GROUPS:
        for e in lm[0].get(g, []):
            k = re.escape(e['key'].split(' (')[0]).replace(r'\*', '[^.]+').replace('<cell>', '[^.]+')
            if not re.fullmatch(k, key):
                continue
            if e.get('string') == s or ('pattern' in e and re.fullmatch(e['pattern'], str(s))):
                return e
            for v in e.get('values', []):
                if v == s or v.startswith('<') or (v.startswith('^') and re.fullmatch(v, str(s))):
                    return e
    raise UnmappedLabel(f'{key}: {s!r}')


class _Seen(dict):
    """A read-only view of a document that logs every key path read, with its value (for the coverage tests)."""
    def __init__(self, d, path, log):
        super().__init__(d)
        self._p, self._log = path, log

    def _w(self, k, v):
        p = f'{self._p}.{k}' if self._p else str(k)
        self._log.append((p, v))
        return _Seen(v, p, self._log) if isinstance(v, dict) else v

    def __getitem__(self, k):
        return self._w(k, dict.__getitem__(self, k))

    def get(self, k, default=None):
        return self._w(k, dict.__getitem__(self, k)) if k in self else default

    def items(self):
        return [(k, self._w(k, v)) for k, v in dict.items(self)]


def _n(x):
    """One number as printed: the tests compare the printed text with the fixture through this function."""
    if x is None:
        return 'null'
    if isinstance(x, bool):
        return str(x).lower()
    if isinstance(x, float):
        return format(x, '.6g')
    return str(x)


def _iv(v):
    return 'null' if v is None else f'[{_n(v[0])}, {_n(v[1])}]'


def _rule(e):
    if e.get('spec_rule_text'):
        return f"{e['spec_rule_text']} ({e['spec_ref']})"
    return '(code text; no spec sentence; open for Kevin)'


def _say(lm, name):
    return _rule(lm[0]['renderer_sentences'][name])


def _label_line(name, s, lm):
    e, q, _ = map_label(s, lm)
    out = f'- **{name}**: {s}\n  - Rule: {_rule(e)}'
    if q:
        out += f"\n  - Qualifier: {_rule(lm[0]['qualifier'])}"
    return out


def _scope(model, cid, c, t0):
    cell, outcome, comp = SCOPE[cid]
    world, tier = CELLS[cell]
    n = c.get('n_llm', c.get('runs', 'not reported'))
    if c.get('kind') == 'bounds':
        how = 'Chernoff-Hoeffding bounds' if 'rates' in c else 'no bound computed'
    else:
        how = 'approximate (spec:1294)' if 'method' in c or 'per_control' in c else 'no interval computed'
    cell = cell if not t0 else ' against '.join(x + '-t0' for x in cell.split(' against '))
    return (f'  - Scope: model {model}; cell {cell}; world {world}; {tier}; {outcome} against {comp}; '
            f"temperature {'0' if t0 else '1.0'}; n {_n(n)}; {how}")


def _method(m, lm):
    e = map_other('contrasts.*.method', m, lm)
    return f"method {m}" + (f' — {_rule(e)}' if e.get('spec_rule_text') else '')


def _contrast(model, cid, c, lm, t0=False):
    """One contrast: its classification and rule, its scope line, and every value the analysis code puts in it."""
    p = [_label_line(cid + (' at temperature zero' if t0 else ''), c['classification'], lm), _scope(model, cid, c, t0)]
    if 'diff' in c:
        p.append(f"  - Difference {_n(c['diff'])}, se {_n(c.get('se'))}, {_method(c['method'], lm)}")
    if 'equivalence_interval' in c:
        p += [f"  - 98.75% equivalence interval {_iv(c['equivalence_interval'])}; 99.375% directional interval "
              f"{_iv(c['directional_interval'])}; margin ±{_n(c['delta'])}; level {_n(c['level'])} (spec:1141-1146)",
              f"  - Welch interval {_iv(c.get('welch_directional_interval'))}: {_say(lm, 'welch_description')}"]
    elif 'delta' in c:
        p.append(f"  - Margin ±{_n(c['delta'])}; level {_n(c['level'])}")
    if 'n_llm' in c:
        p.append(f"  - n: LLM {_n(c['n_llm'])} defined ({_n(c['n_llm_undefined'])} undefined), comparator "
                 f"{_n(c['n_comparator'])}")
    if 'runs' in c:
        p.append(f"  - Runs trading: {_n(c['runs_trading'])} of {_n(c['runs'])} — {_say(lm, 'activity_gate')}")
    if 'interval' in c:
        p.append(f"  - 99.375% interval of (LLM error minus ZI-C error) {_iv(c['interval'])}; materiality "
                 f"{_n(c.get('material'))}; level {_n(c.get('level'))} (spec:1147-1151)")
    if 'activity_safeguard' in c:
        p.append(f"  - Safeguards: activity {_n(c['activity_safeguard'])}, dispersion {_n(c['dispersion_safeguard'])} "
                 '(both must hold for an "adds" without "centering only", spec:1149-1151)')
    if c.get('kind') == 'bounds':
        p.append(f"  - Tolerance tau {_n(c.get('tau'))}; level {_n(c.get('level'))}")
        for m, v in (c.get('rates') or {}).items():
            p.append(f"  - {m}: LLM mean {_n(v['llm_mean'])} (n {_n(v['llm_n'])}, {_n(v['llm_undefined'])} undefined), "
                     f"upper bound {_n(v['llm_ucb'])}; ZI-U mean {_n(v['ziu_mean'])}, lower bound {_n(v['ziu_lcb'])}")
    if 'direction' in c:
        map_other('contrasts.C7.direction', c['direction'], lm)
        p.append(f"  - Direction: {c['direction']}")
    if c.get('kind') == 'all_controls' or cid == 'C8':
        if 'level' in c and 'per_control' in c:
            p.append(f"  - Level {_n(c['level'])}; every lower end must exceed zero (spec:1163-1168)")
        for name, v in (c.get('per_control') or {}).items():
            p.append(f"  - against {name}: difference {_n(v['diff'])}, lower end {_n(v['lower'])}, "
                     f"{_method(v['method'], lm)}")
        p.append(f"  - {_say(lm, 'c8_not_powered')}")
    return p


def _sens(name, v, lm):
    rows = [f"  - Collapse sensitivity ({_say(lm, 'collapse_no_error_control')}): sensitive {_n(v.get('sensitive'))}"]
    for k in ('LS-B', 'LS-A'):
        if k in v:
            rows.append(f"    - {k}: tipping share {_n(v[k]['tipping_share'])}, probability unseen "
                        f"{_n(v[k]['probability_unseen'])}, sensitive {_n(v[k]['sensitive'])}")
    if 'tipping_share' in v:
        rows.append(f"    - tipping share {_n(v['tipping_share'])}, probability unseen {_n(v['probability_unseen'])}")
    return rows


def render_model(doc, lm, log=None):
    """One model's section, from its own file only. With `log` (a list), every key path read is appended to it."""
    if log is not None:
        doc = _Seen(doc, '', log)
    m, model = lm[0], doc['model']
    p = [f'## {model}', '']
    if doc.get('synthetic'):
        p += ['> **SYNTHETIC DATA. Not Experiment 1 results.** Built from the analysis code\'s schema to test this guide.', '']
    if doc.get('exploratory'):
        p += ['> **Exploratory: analysed without the approved plan hash (spec:1082-1083).**', '']
    rt = doc.get('runtime') or {}
    p += [f"- Plan `{doc.get('plan_sha', '')[:12]}`, cohort {_n(doc.get('cohort'))}, analysis code "
          f"`{str(doc.get('analysis_code', ''))[:12]}`, exploratory {_n(doc.get('exploratory'))}",
          f"- Expected service: {doc.get('expected_service')}; runtime "
          + ', '.join(f'{k} {v}' for k, v in rt.items())]
    inf = doc.get('inference')
    if inf != m['approximate_sentence']['string']:
        raise UnmappedLabel(f'inference: {inf!r}')
    p += [f'- "{inf}" — {_rule(m["approximate_sentence"])}', '']
    if doc.get('departure'):
        d = doc['departure']
        map_other('departure.label', d.get('label'), lm)
        p += [f"> **Recorded departure:** {d.get('label')} (record `{d.get('record')}`, SHA-256 "
              f"`{str(d.get('record_sha256'))[:12]}`; plan frozen under `{str(d.get('plan_frozen_under'))[:12]}`, "
              f"analysed under `{str(d.get('analyzed_under'))[:12]}`). Spec v3.7 (18 October) predates it (24 October).", '']
    if doc.get('decisions_only_argmax') is not None:
        e = next(x for x in m['decisions_only_strings'] if x['key'] == '[text]')
        p += [f"> **{e['string']}** — {_rule(e)}", '']
    p += ['### Confirmatory contrasts', '']
    for cid, c in sorted(doc.get('contrasts', {}).items()):
        p += _contrast(model, cid, c, lm)
    p += ['', '### Cell labels', '']
    sens = doc.get('collapse_sensitivity') or {}
    for k, v in doc.get('labels', {}).items():
        p.append(_label_line(k, v, lm))
        if LABEL_SENS.get(k) in sens:
            p += _sens(k, sens[LABEL_SENS[k]], lm)
    p += ['', 'Failing to establish that LLM traders beat a benchmark is not "subtract" (spec:926-928).', '',
          '### Denominators', '',
          f"- Pilot runs excluded: {_n(doc.get('pilot_runs_excluded'))}; runs of other cohorts excluded: "
          f"{_n(doc.get('runs_of_other_cohorts_excluded'))}"]
    if doc.get('incomplete_cells'):
        p += ['', '### Incomplete cells (descriptive only)', '']
        for c, v in doc['incomplete_cells'].items():
            map_other('incomplete_cells.<cell>.note', v.get('note'), lm)
            p.append(f"- {c}: {_n(v.get('present'))} of {_n(v.get('planned'))} planned runs; missing seeds "
                     f"{', '.join(_n(s) for s in v.get('missing') or []) or 'none'}; efficiency mean "
                     f"{_n(v.get('eff_mean'))} ({v.get('note')})")
    p += ['', '### Lower tail', '']
    for c, v in (doc.get('lower_tail') or {}).items():
        p.append(f"- {c}: n {_n(v['n'])}, mean {_n(v['mean'])}, minimum {_n(v['minimum'])}, runs below the ZI-C 1st "
                 f"percentile {_n(v['runs_below_comparator_1st_percentile'])}")
    p += ['', '### Beside the family, never inside it', '']
    rob = doc.get('robustness') or {}
    if 'note' in rob:
        map_other('robustness.note', rob['note'], lm)
        p.append(f"- Robustness at temperature zero: {rob['note']} (spec:1361-1378)")
    for c, v in rob.get('labels', {}).items():
        p.append(_label_line(f'{c} at temperature zero', v, lm))
    scr = rob.get('t0_screen')
    if scr is not None:
        map_other('robustness.t0_screen.outcome', scr.get('outcome'), lm)
        p.append('- Temperature-zero screen: ' + '; '.join(f'{k} {_n(v)}' for k, v in scr.items()))
    for cell, v in (rob.get('cells') or {}).items():
        p.append(f"- {cell}: {_n(v['runs'])} of {_n(v['required'])} required runs; declared {_n(v['declared'])}")
    for cid, c in sorted((rob.get('t0_classifications') or {}).items()):
        p += _contrast(model, cid, c, lm, t0=True)
    side = doc.get('side_runs') or {}
    if 'note' in side:
        map_other('side_runs.note', side['note'], lm)
        p += ['', f"#### Side runs ({side['note']})", '']
    fg = side.get('finer_grid') or {}
    if 'status' in fg:
        map_other('side_runs.finer_grid.status', fg['status'], lm)
        p.append(f"- Finer grid (LL-B-g1): {fg['status']}")
    elif fg:
        e = map_other('side_runs.finer_grid.note', fg.get('note'), lm)
        p.append(f"- Finer grid (LL-B-g1): {_n(fg.get('runs'))} of {_n(fg.get('planned'))} runs; spacing-5 estimate "
                 f"{_n(fg.get('d_spacing_5'))}, spacing-1 estimate {_n(fg.get('d_spacing_1'))}; agree "
                 f"{_n(fg.get('agree'))} ({fg.get('note')}; {_rule(e) if e.get('spec_rule_text') else 'code text'})")
    if fg and fg.get('agree') is not True:
        p.append(f"  - {_say(lm, 'spacing_5_only')}")
    for c, v in (side.get('extensions') or {}).items():
        map_other('side_runs.extensions.<cell>.note', v.get('note'), lm)
        p.append(f"- Extension {c}: {_n(v['runs'])} of {_n(v['planned'])} runs; efficiency mean {_n(v['eff_mean'])}, "
                 f"price error mean {_n(v['abs_err_mean'])}, trading share {_n(v['trading_share'])} ({v['note']}, spec:753, :1360)")
    for c, v in (side.get('robustness') or {}).items():
        map_other('side_runs.robustness.<cell>.note', v.get('note'), lm)
        p.append(f"- Robustness runs {c}: {_n(v['runs'])} of {_n(v['planned'])} ({v['note']})")
    p += ['', '### Descriptive', '']
    inter = doc.get('interaction')
    if inter is None:
        p.append('- Institution interaction: not computed (null).')
    else:
        map_other('interaction.note', inter.get('note'), lm)
        p += [f"- Institution interaction: estimate {_n(inter['estimate'])}, 95% interval {_iv(inter['ci95'])} "
              f"({inter['note']})", f"  - {_say(lm, 'interaction_reading')}"]
    arg = doc.get('decisions_only_argmax')
    if arg is not None:
        p += ['', '### The decisions-only model: the argmax check', '']
        map_other('decisions_only_argmax.note', arg.get('note'), lm)
        p.append(f"- Replies checked {_n(arg.get('replies_checked'))}; unverifiable {_n(arg.get('unverifiable'))}; "
                 f"{arg.get('note')}")
        if 'reporting_unit' in arg:
            e = map_other('decisions_only_argmax.strict_check', arg.get('strict_check'), lm)
            p.append(f"- Reporting unit {_n(arg['reporting_unit'])}; below the argmax within one unit "
                     f"{_n(arg.get('below_argmax_within_unit'))}; strict check: {arg.get('strict_check')} ({_rule(e)})")
            for k, v in (arg.get('below_argmax_by_phase_cell') or {}).items():
                p.append(f'  - {k}: {_n(v)}')
    return '\n'.join(p) + '\n'


def render(paths, table, lm=None):
    lm = lm or load_map()
    docs = [check_input(pth, table) for pth in paths]          # every input checked before anything is rendered
    head = ['# Experiment 1: a reader\'s guide to the results', '',
            'Each model is reported on its own; nothing here is computed across models (spec:1113-1114, :1390-1392).', '']
    return '\n'.join(head) + '\n'.join(render_model(d, lm) for d in docs)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--hash-table', required=True, help='README with the analyses table (real: results/t51/README.md)')
    ap.add_argument('--readme-lines', action='store_true', help='read only lines 36-41 (the real README)')
    ap.add_argument('--out', default='-')
    ap.add_argument('analysis', nargs='+')
    a = ap.parse_args(argv)
    table = read_hash_table(a.hash_table, README_HASH_LINES if a.readme_lines else None)
    text = render(a.analysis, table)
    (sys.stdout if a.out == '-' else open(a.out, 'w')).write(text)


if __name__ == '__main__':
    main()
