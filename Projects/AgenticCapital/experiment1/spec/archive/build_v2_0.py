#!/usr/bin/env python3
"""Build spec Part A v2.0 from the round-1 adjudication and results/controls_v4.json (numbers are never typed by hand)."""
import json, os, math
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
R = json.load(open(os.path.join(ROOT, 'results', 'controls_v4.json')))
C = R['cells']; TUNE = R['tuning']
def g(w, p, Q, k, f='mean'):
    s = C[f"{w}|{p}|Q{Q}"]['summary'].get(k)
    return None if s is None else s[f]
def fmt(x, d=3):
    return '' if x is None else (f"{x:.{d}f}".replace('-', '−'))
W = [('symmetric', 'Symmetric', 60, (59, 61)), ('steep', 'Steep', 60, (55, 65)), ('lopsided', 'Lopsided', 32.5, (32, 33))]
POL = [('ZI-C', 'ZI-C, random no-loss'), ('ZI-U', 'ZI-U, random unconstrained'), ('TAKE', 'TAKE, stateless take-profit'),
       ('ZIP', 'ZIP, 1997-style'), ('ZIP-posted', 'ZIP, posted-price learning'), ('ZIP-tuned', 'ZIP, tuned'), ('GD', 'GD-derived')]
viol_total = sum(sum(v for k, v in c['violations'].items() if not (k == 'admissible_quote' and '|ZI-U|' in key)) for key, c in C.items())
late_total = sum(c['late_bookings'] for c in C.values())
rows = []
for w, W_, mid, ci in W:
    for p, pl in POL:
        for Q in ('none', '5'):
            e = g(w, p, Q, 'eff'); sd = g(w, p, Q, 'eff', 'sd'); pr = g(w, p, Q, 'price'); ae = g(w, p, Q, 'abs_err')
            ls = g(w, p, Q, 'loss_share'); tr = g(w, p, Q, 'trades'); dec = g(w, p, Q, 'decisions')
            first = g(w, p, Q, 'eff_first'); later = g(w, p, Q, 'eff_later')
            rows.append(f"| {W_} | {pl} | {'none' if Q == 'none' else '5'} | {fmt(e)} ({fmt(sd)}) | {fmt(first)} / {fmt(later)} | {fmt(tr, 2)} | {fmt(pr, 1)} | {fmt(ae, 1)} | {'0' if not ls else str(round(100 * ls)) + '%'} | {fmt(dec, 0)} |")
table = "\n".join(rows)
best_inf = {}
for w, W_, mid, ci in W:
    best_inf[w] = max((g(w, p, 'none', 'eff'), p) for p in ('ZIP', 'ZIP-tuned', 'GD'))
gap_sym = best_inf['symmetric'][0] - g('symmetric', 'ZI-C', 'none', 'eff')
gap_st = best_inf['steep'][0] - g('steep', 'ZI-C', 'none', 'eff')
lop_err = {p: g('lopsided', p, 'none', 'abs_err') for p in ('ZI-C', 'TAKE', 'ZIP', 'ZIP-tuned', 'GD')}
text = open(os.path.join(HERE, 'v2_0_template.md')).read()
subs = dict(TABLE=table, VIOL=str(viol_total), LATE=str(late_total), DETF=str(R['trace_determinism_failures']),
            DETN=str(R['trace_determinism_checked']), GAPSYM=fmt(gap_sym), GAPST=fmt(gap_st),
            BESTSYM=best_inf['symmetric'][1], BESTST=best_inf['steep'][1],
            ERR_ZIC=fmt(lop_err['ZI-C'], 1), ERR_TAKE=fmt(lop_err['TAKE'], 1), ERR_ZIP=fmt(lop_err['ZIP'], 1),
            ERR_ZIPT=fmt(lop_err['ZIP-tuned'], 1), ERR_GD=fmt(lop_err['GD'], 1),
            TUNED=", ".join(f"{k} {v:.3f}" for k, v in TUNE['tuned'].items()),
            TUNE_PUB=fmt(TUNE['published_stage1'], 3), TUNE_WIN=fmt(TUNE['stage2'][str(TUNE['winner'])], 3),
            EFF_ZIC_SYM=fmt(g('symmetric', 'ZI-C', 'none', 'eff')), EFF_TAKE_SYM=fmt(g('symmetric', 'TAKE', 'none', 'eff')),
            EFF_TAKE_ST=fmt(g('steep', 'TAKE', 'none', 'eff')), EFF_ZIC_ST=fmt(g('steep', 'ZI-C', 'none', 'eff')))
ZU = json.load(open(os.path.join(ROOT, 'results', 'zi_u_discipline_benchmarks.json')))['symmetric']
subs.update(ZIU_INAD=f"{round(100 * ZU['inadmissible_quote_share'])}%", ZIU_EXPO=f"{round(100 * ZU['loss_exposure_share'])}%",
            ZIU_LOSS=f"{round(100 * ZU['realized_loss_trade_share'])}%")
for k, v in subs.items():
    text = text.replace('{{' + k + '}}', v)
assert '{{' not in text, [l for l in text.splitlines() if '{{' in l][:3]
open(os.path.join(HERE, 'EXPERIMENT_1_SPEC_PART_A_CONTENT.md'), 'w').write(text)
print("spec v2.0 written;", len(text.split()), "words")
