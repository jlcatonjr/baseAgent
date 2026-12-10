#!/usr/bin/env python3
"""Build spec Part A v3.5 from v3_5_template.md and the result files (numbers are never typed by hand):
results/controls_v15.json, results/regression_v14_v15.json, results/regression_v5_v6.json (the v2.1 residual history),
results/stats_checks_v5.json, results/calibration_v7.json, results/production_check_v7.json,
results/collapse_illustration_v7.json, results/planning_v7.json, results/parts_bcd_numbers.json (the decisions-only
prompt check, and the allocations with the fallback of item 23: build_parts_bcd.py runs first),
results/screens_20261006_v5/summary.json (the screens at harness-a12-v5), sim/golden/*.txt, and the three test
files."""
import json, os, sys, re, math
from scipy import stats
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'analysis'))
import analysis as A

R = json.load(open(os.path.join(ROOT, 'results', 'controls_v15.json')))
C = R['cells']; TUNE = R['tuning']
REG = json.load(open(os.path.join(ROOT, 'results', 'regression_v5_v6.json')))
REG7 = json.load(open(os.path.join(ROOT, 'results', 'regression_v14_v15.json')))
SC = json.load(open(os.path.join(ROOT, 'results', 'stats_checks_v5.json')))
CAL = json.load(open(os.path.join(ROOT, 'results', 'calibration_v7.json')))
PLN = json.load(open(os.path.join(ROOT, 'results', 'planning_v7.json')))
PROD = json.load(open(os.path.join(ROOT, 'results', 'production_check_v7.json')))
COL = json.load(open(os.path.join(ROOT, 'results', 'collapse_illustration_v7.json')))
BCD = json.load(open(os.path.join(ROOT, 'results', 'parts_bcd_numbers.json')))


def g(w, p, Q, k, f='mean'):
    s = C[f"{w}|{p}|Q{Q}"]['summary'].get(k)
    return None if s is None else s[f]


def fmt(x, d=3):
    return '' if x is None else f"{x:.{d}f}".replace('-', '−')


def pct(x, d=0):
    return '' if x is None else f"{100 * x:.{d}f}%"


W = [('symmetric', 'Symmetric'), ('steep', 'Steep'), ('lopsided', 'Lopsided')]
POL = [('ZI-C', 'ZI-C, random no-loss'), ('ZI-U', 'ZI-U, random unconstrained'), ('TAKE', 'TAKE, stateless take-profit'),
       ('ZIP', 'ZIP, 1997-style'), ('ZIP-posted', 'ZIP, rounded-price learning'), ('ZIP-tuned', 'ZIP, tuned'),
       ('GD', 'GD-derived')]
rows = []
for w, W_ in W:
    for p, pl in POL:
        for Q in ('none', '5'):
            rows.append(f"| {W_} | {pl} | {Q} | {fmt(g(w, p, Q, 'eff'))} ({fmt(g(w, p, Q, 'eff', 'sd'))}) | "
                        f"{fmt(g(w, p, Q, 'eff_first'))} / {fmt(g(w, p, Q, 'eff_later'))} | {fmt(g(w, p, Q, 'trades'), 2)} | "
                        f"{fmt(g(w, p, Q, 'price'), 1)} | {fmt(g(w, p, Q, 'abs_err'), 1)} | "
                        f"{pct(g(w, p, Q, 'extramarginal_share'))} | {pct(g(w, p, Q, 'realized_loss_share'))} | "
                        f"{fmt(g(w, p, Q, 'opportunities'), 0)} |")
best = {w: max((g(w, p, 'none', 'eff'), p) for p in ('ZIP', 'ZIP-tuned', 'GD')) for w, _ in W}
late_unc = sum(round(c['summary']['late_bookings']['mean'] * c['runs']) for k, c in C.items() if '|Qnone' in k)
late_cap = sum(round(c['summary']['late_bookings']['mean'] * c['runs']) for k, c in C.items() if '|Q5' in k)
runs_total = sum(c['runs'] for c in C.values())
viol_total = sum(round(c['summary']['violations']['mean'] * c['runs']) for c in C.values())
moved = sum(1 for v in REG['resid_feasible_v5_v6'].values() if abs(v[0] - v[1]) > 1e-12)
_mv = sorted(((k, v) for k, v in REG['resid_feasible_v5_v6'].items() if abs(v[0] - v[1]) > 1e-12), key=lambda kv: -abs(kv[1][1] - kv[1][0]))
def _cell_name(k):
    w, a, q = k.split('|')[:3]
    return f"{w} {a}" + (' capped' if q == 'Q5' else ' uncapped')
big_resid = "; ".join(f"{_cell_name(k)} ({fmt(v[0], 2)} before, {fmt(v[1], 2)} now)" for k, v in _mv[:2]) if _mv else 'no cell'

# planning table (simulation-based, planning_v6.json)
AN = A.AN
floor = AN['min_confirmatory_runs_per_cell']
P = PLN['planned_n']
def pn(c, k):
    v = P[c][k]
    if v is None:
        return f"more than {PLN['grid'][-1]}"
    rc = PLN['contrasts'][c][k]['recheck'][str(v)]
    return f"{v} ({pct(rc['power'], 1)} ± {pct(rc['mc_se'], 1)})"
rows_p = ["| Contrast | Cell | Planned runs at ZI-C's spread (power at the analysis settings ± Monte Carlo SE) | Planned runs at twice that |",
          "|---|---|---|---|"]
names = {'C1': ('C1 efficiency', 'LS-B'), 'C2': ('C2 price error', 'LS-B'), 'C7': ('C7 Tier B against Tier A', 'LS-B and LS-A, each'),
         'C3': ('C3 efficiency', 'LT-B'), 'C4': ('C4 price error', 'LT-B'), 'C5': ('C5 price discovery (true improvement 5)', 'LL-B')}
for c in ('C1', 'C2', 'C7', 'C3', 'C4', 'C5'):
    lab, cell = names[c]
    rows_p.append(f"| {lab} | {cell} | {pn(c, '1.0')} | {pn(c, '2.0')} |")
c6 = PLN['c6']
rows_p.append(f"| C6 discipline, pilot shows no losses / 2% losses | LS-U | attainment {c6['0.0']['attainment']} / {c6['0.02']['attainment']} | same |")
def mx(*xs):
    xs = [x for x in xs if x is not None]
    return max([floor] + xs) if xs else None
def cells_for(k):
    q = lambda c: P[c][k]                                                                      # noqa: E731
    return dict(LS_B=mx(q('C1'), q('C2'), q('C7')), LS_A=mx(q('C7')), LT_B=mx(q('C3'), q('C4')), LL_B=mx(q('C5')))
cl1, cl2 = cells_for('1.0'), cells_for('2.0')
u_lo, u_hi = mx(c6['0.0']['attainment']), mx(c6['0.02']['attainment'])
nm = {'LS_B': 'LS-B', 'LS_A': 'LS-A', 'LT_B': 'LT-B', 'LL_B': 'LL-B'}
def txt(cl):
    return ", ".join(f"{nm[k]} {v if v is not None else 'more than ' + str(PLN['grid'][-1])}" for k, v in cl.items()) + f" and LS-U {u_lo} to {u_hi}"
def tot(cl):
    if any(v is None for v in cl.values()):
        return None
    return sum(cl.values()) + u_lo, sum(cl.values()) + u_hi
t1, t2 = tot(cl1), tot(cl2)
dec = {w: g(w, 'ZI-C', 'none', 'opportunities') for w in ('symmetric', 'steep', 'lopsided')}
plan_table = "\n".join(rows_p) + "\n\n" + (
    f"Power is for the target claim (equivalence at a true gap of zero; \"adds\" at a 5-unit improvement): sizes "
    f"scanned in increasing order on the grid {', '.join(str(x) for x in PLN['grid'])} with {PLN['draws']:,} "
    f"replications and {PLN['scan_resamples']:,} resamples each, then the selected size rechecked with "
    f"{PLN['recheck_resamples']:,} resamples and the analysis seed; the figure in brackets is that recheck. Per model, "
    f"the confirmatory runs would then be {txt(cl1)} at ZI-C's spread" + (f" ({t1[0]} to {t1[1]} runs)" if t1 else "")
    + f"; and {txt(cl2)} at twice it" + (f" ({t2[0]} to {t2[1]} runs)" if t2 else "")
    + f"; each cell also has its 10 pilot runs. Real pilots will give different spreads, and the planning spread is at "
    f"least the comparator's (A6, item 3). In the all-or-nothing stress scenario, C6's attainment sizes have power "
    f"{pct(c6['0.0']['power_all_or_nothing_scenario'])} (no losses) and {pct(c6['0.02']['power_all_or_nothing_scenario'])} "
    f"(2% of runs loss-making); 80% in that scenario would need {c6['0.02']['n_for_80pct_in_that_scenario']} runs at 2%; "
    f"that scenario is not a worst case. Each run makes one model call per decision opportunity, at most 3,000 (30 "
    f"traders, 20 turns, 5 periods); random traders make about {round(5 * dec['symmetric']):,} (symmetric), "
    f"{round(5 * dec['steep']):,} (steep) and {round(5 * dec['lopsided']):,} (lopsided) per run. Part C prices these sizes.")

# calibration and power tables
def crow(s, n):
    r = s['by_n'][str(n)]
    return r.get('FALSE', 0.0), r.get('unassessable', 0.0), int(r['draws'])
err_rows = ["| Error scenario | Runs | False claims | Unassessable |", "|---|---|---|---|"]
pow_rows = ["| Power scenario (true gap) | Runs | True claim reached | Claims made |", "|---|---|---|---|"]
for s in CAL['scenarios']:
    for n in s['by_n']:
        r = s['by_n'][n]
        if s['purpose'] == 'error':
            f, u, d = crow(s, n)
            err_rows.append(f"| {s['name']} | {n} | {pct(f, 2)} | {pct(u, 1) if u else '0'} |")
        else:
            CLAIM_SET = {'equivalent', 'materially higher', 'materially lower', 'adds materially', 'adds', 'subtracts',
                         'disciplined', 'partly disciplined', 'outperforms all informed controls'}
            claims = {k: v for k, v in r.items() if k.replace(' (centering only)', '') in CLAIM_SET}
            reached = sum(claims.values())
            made = "; ".join(f"{k} {pct(v, 1)}" for k, v in sorted(claims.items(), key=lambda kv: -kv[1]))
            false = r.get('FALSE', 0.0)
            pow_rows.append(f"| {s['name']} | {n} | {pct(reached, 1)} | {made}" + (f"; false {pct(false, 2)}" if false else "") + " |")
calib_table = "\n".join(err_rows)
power_table = "\n".join(pow_rows)
rare = next(s for s in CAL['scenarios'] if s['name'].startswith('C1 rare failures: 3%'))
rare3 = ", ".join(f"{pct(rare['by_n'][n].get('FALSE', 0.0), 1)} at {n} runs" for n in rare['by_n'])
import math as _m
hoeffding_n = _m.ceil(_m.log(2 / A.LEVEL) / (2 * AN['delta_efficiency'] ** 2))
prod_rows = ["| Boundary scenario | Runs | False claims | One-sided 95% upper bound |", "|---|---|---|---|"]
for r in PROD['scenarios']:
    prod_rows.append(f"| {r['name']} | {r['n']} | {pct(r['rate'], 2)} ({r['false_claims']} of {r['draws']:,}) | {pct(r['upper95'], 2)} |")
prod_table = "\n".join(prod_rows)
col_rows = ["| World | Runs | Samples classified equivalent | Median tipping share p* | Median (1 - p*)^n | Collapse-sensitivity qualifier applied |",
            "|---|---|---|---|---|---|"]
for r in COL['rows']:
    col_rows.append(f"| {r['world'].capitalize()} | {r['n']} | {r['equivalent']} of {r['samples']} | {pct(r['median_tipping_share'], 2)} | "
                    f"{pct(r['median_probability_unseen'], 1)} | {pct(r['share_labelled_approximate'])} |")
col_table = "\n".join(col_rows)
def _boundary(sc):
    return sc['purpose'] == 'error' and 'rare failures' not in sc['name'] and not sc['name'].startswith('C6') \
        and 'directions false' not in sc['name']
cf = [(r.get('FALSE', 0.0) * r['draws'], r['draws'], r.get('FALSE', 0.0)) for sc in CAL['scenarios'] if _boundary(sc)
      for r in sc['by_n'].values()]
pf = [(r['false_claims'], r['draws'], r['rate']) for r in PROD['scenarios'] if 'directions false' not in r['name']]
cal_pooled = pct(sum(f for f, _, _ in cf) / sum(d for _, d, _ in cf), 2); cal_max = pct(max(x for _, _, x in cf), 2)
prod_pooled = pct(sum(f for f, _, _ in pf) / sum(d for _, d, _ in pf), 2); prod_max = pct(max(x for _, _, x in pf), 2)

# reliability screen: largest k with one-sided 95% Clopper-Pearson upper bound <= 5% in 240 prompts
screen_k = max(k for k in range(0, 50) if stats.beta.ppf(0.95, k + 1, 240 - k) <= 0.05)
nt = {p: len(re.findall(r'^def test_', open(os.path.join(ROOT, *p.split('/'))).read(), re.M)) for p in ('sim/test_ac_sim.py', 'sim/test_pipeline.py', 'analysis/test_analysis.py')}
n_tests = f"{sum(nt.values())} ({nt['sim/test_ac_sim.py']} simulation, {nt['sim/test_pipeline.py']} pipeline, {nt['analysis/test_analysis.py']} analysis)"
ip = SC['internal_pilot']['0.04']
det = R['determinism']
subs = dict(
    TABLE="\n".join(rows), VIOL=str(viol_total), LATE_UNC=f"{late_unc:,}", LATE_CAP=f"{late_cap:,}", RUNS_TOTAL=f"{runs_total:,}",
    DET_N=str(det['sampled_runs']), REPLAY_FAIL=str(det['replay_mismatches']),
    REC_FAIL=str(det['record_vs_evaluation_mismatches']), RERUN_FAIL=str(det['rerun_mismatches']),
    REG_COMPARED=f"{REG7['compared']:,}", REG_DIFF=('0' if REG7['largest_difference'] == 0 else f"{REG7['largest_difference']:.2g}"),
    PLN_DRAWS=f"{PLN['draws']:,}", PLN_SCAN_B=f"{PLN['scan_resamples']:,}", PLN_RECHECK_B=f"{PLN['recheck_resamples']:,}",
    PROD_TABLE=prod_table, COLLAPSE_TABLE=col_table, CAL_POOLED=cal_pooled, CAL_MAX=cal_max, PROD_POOLED=prod_pooled,
    PROD_MAX=prod_max, JEV_CHECKED=f"{BCD['jev']['prompts_checked']:,}",
    MAX_CORE_C=f"{BCD['jev']['max_core_constrained']:,}",
    OVER_U=f"{BCD['jev']['over4000_LS_U'][0]} of {BCD['jev']['over4000_LS_U'][1]:,}",
    RESID_MOVED=str(moved), N_TESTS=n_tests,
    GAPSYM=fmt(best['symmetric'][0] - g('symmetric', 'ZI-C', 'none', 'eff')), BESTSYM=best['symmetric'][1],
    GAPST=fmt(best['steep'][0] - g('steep', 'ZI-C', 'none', 'eff')), BESTST=best['steep'][1],
    EFF_ZIC_SYM=fmt(g('symmetric', 'ZI-C', 'none', 'eff')), EFF_TAKE_SYM=fmt(g('symmetric', 'TAKE', 'none', 'eff')),
    EFF_ZIC_ST=fmt(g('steep', 'ZI-C', 'none', 'eff')), EFF_TAKE_ST=fmt(g('steep', 'TAKE', 'none', 'eff')),
    EXTRA_ZIC_SYM=pct(g('symmetric', 'ZI-C', 'none', 'extramarginal_share')),
    EXTRA_TAKE_SYM=pct(g('symmetric', 'TAKE', 'none', 'extramarginal_share')),
    EXTRA_ZIC_ST=pct(g('steep', 'ZI-C', 'none', 'extramarginal_share')),
    EXTRA_TAKE_ST=pct(g('steep', 'TAKE', 'none', 'extramarginal_share')),
    ERR_ZIC=fmt(g('lopsided', 'ZI-C', 'none', 'abs_err'), 1), ERR_TAKE=fmt(g('lopsided', 'TAKE', 'none', 'abs_err'), 1),
    ERR_ZIP=fmt(g('lopsided', 'ZIP', 'none', 'abs_err'), 1), ERR_ZIPT=fmt(g('lopsided', 'ZIP-tuned', 'none', 'abs_err'), 1),
    ERR_GD=fmt(g('lopsided', 'GD', 'none', 'abs_err'), 1),
    ERR_ZIC_SYM=fmt(g('symmetric', 'ZI-C', 'none', 'abs_err'), 1), ERR_ZIC_ST=fmt(g('steep', 'ZI-C', 'none', 'abs_err'), 1),
    ERR_ZIC_SYM_PLUS5=fmt(g('symmetric', 'ZI-C', 'none', 'abs_err') + 5, 1),
    RESID_CONT=fmt(g('symmetric', 'ZI-C', 'none', 'resid_continuous'), 1),
    RESID_FEAS=fmt(g('symmetric', 'ZI-C', 'none', 'resid_feasible'), 2),
    RESID_BIG=big_resid,
    FG_ZIC=fmt(C['lopsided|ZI-C|Qnone|g1']['summary']['abs_err']['mean'], 1), FG_ZIC_EFF=fmt(C['lopsided|ZI-C|Qnone|g1']['summary']['eff']['mean']),
    FG_GD=fmt(C['lopsided|GD|Qnone|g1']['summary']['abs_err']['mean'], 1), FG_GD_EFF=fmt(C['lopsided|GD|Qnone|g1']['summary']['eff']['mean']),
    ZIU_INAD=pct(g('symmetric', 'ZI-U', 'none', 'inadmissible_share')),
    ZIU_EXPO=pct(g('symmetric', 'ZI-U', 'none', 'exposure_share')),
    ZIU_LOSS=pct(g('symmetric', 'ZI-U', 'none', 'realized_loss_share')),
    TUNE_PUB2=fmt(TUNE['published_stage2']), TUNE_WIN=fmt(TUNE['stage2'][str(TUNE['winner'])]),
    TUNED=", ".join(f"{k} {v:.3f}" for k, v in TUNE['tuned'].items()),
    PILOT_RETAINED=pct(ip['pilot_retained']['false_equivalence'], 2),
    PILOT_FRESH=pct(ip['fresh_confirmatory']['false_equivalence'], 2),
    PLAN_TABLE=plan_table, CALIB_TABLE=calib_table, POWER_TABLE=power_table, SCREEN_K=str(screen_k),
    RARE3=rare3, HOEFFDING_N=f"{hoeffding_n:,}",
    C8_OLD=pct(json.load(open(os.path.join(ROOT, 'results', 'calibration_v6_before_c8_change.json')))['scenarios'][[s['name'] for s in CAL['scenarios']].index('C8 GD against the informed controls (GD included)')]['by_n']['60']['FALSE'], 2),
    C8_NEW=pct(next(s for s in CAL['scenarios'] if s['name'].startswith('C8 GD against'))['by_n']['60']['FALSE'], 2),
    UNSEEN=", ".join(f"{pct(1 - 0.05 ** (1 / n), 1)} at {n} runs" for n in (60, 120, 240)))
for name in ('A_buyer', 'B_buyer_bid_and_ask', 'B_seller_own_ask', 'B_buyer_unconstrained', 'B_buyer_capped'):
    subs[f'GOLDEN_{name}'] = open(os.path.join(ROOT, 'sim', 'golden', name + '.txt')).read().rstrip('\n')
# ---- the screens at harness-a12-v5 (6 October; item 23) and the fallback's figures, from their result files
SCR5 = json.load(open(os.path.join(ROOT, 'results', 'screens_20261006_v5', 'summary.json')))
_M5 = SCR5['models']


def _scr(m):
    v = _M5[m]
    conds = [c for c in ('core', 't0') if c in v]
    assert all(v[c]['status'] == 'passed' and v[c]['answered'] == v[c]['prompts'] == 240 for c in conds), m
    return " and ".join(str(v[c]['unusable']) for c in conds)


def _share(c):
    return (f"{c['infrastructure_failures']} of {c['calls_settled']} calls "
            f"({100 * c['infrastructure_failures'] / c['calls_settled']:.1f}%)")


_ak, _pa = _M5['llama-3.3-70b-instruct'], _M5['gemma-3-27b-it']
assert _ak['core']['above_5pct'] and not _ak['t0']['above_5pct']
assert not any(v[c]['above_5pct'] for m, v in _M5.items() if m != 'llama-3.3-70b-instruct' for c in ('core', 't0') if c in v)
FB = BCD['fallback']
subs.update(
    SCREENS_V5=(f"gpt-4o-mini {_scr('gpt-4o-mini')}, gemini-2.5-flash-lite {_scr('gemini-2.5-flash-lite')}, "
                f"llama-3.3-70b-instruct {_scr('llama-3.3-70b-instruct')}, gemma-3-27b {_scr('gemma-3-27b-it')}, and the "
                f"decisions-only model {_scr('jev-1.13')} (screened once)"),
    AKASH_T1=_share(_ak['core']), AKASH_T0=_share(_ak['t0']),
    PARASAIL=(f"{_pa['core']['infrastructure_failures'] + _pa['t0']['infrastructure_failures']} of "
              f"{_pa['core']['calls_settled'] + _pa['t0']['calls_settled']}"),
    SCREENS_V5_COST=f"${SCR5['cost_usd_reported_total']:.2f}",
    FB_PIN=f"${FB['price'][0]:.3f}", FB_POUT=f"${FB['price'][1]:.3f}", FB_CORE2=f"${FB['core2']:,.0f}",
    FB_ALLOC=f"${FB['allocation']:,}", FB_EXTRA=f"${FB['extra']:,}", LLAMA_ALLOC=f"${BCD['allocations']['llama-3.3-70b']:,}",
    FB_UNALLOC=f"${FB['unallocated_after']:,.0f}", UNALLOC=f"${FB['unallocated_before']:,.0f}")
text = open(os.path.join(HERE, 'v3_5_template.md')).read()
for k, v in subs.items():
    text = text.replace('{{' + k + '}}', v)
assert '{{' not in text, [l for l in text.splitlines() if '{{' in l][:3]
assert '—' not in text, 'em dash in spec'
open(os.path.join(HERE, 'EXPERIMENT_1_SPEC_PART_A_CONTENT.md'), 'w').write(text)
json.dump(dict(cells1=cl1, cells2=cl2, c6=c6, screen_k=screen_k, hoeffding_n=hoeffding_n, moved=moved),
          open(os.path.join(ROOT, 'results', 'spec_v3_5_numbers.json'), 'w'), indent=1)
print("spec v3.5 written;", len(text.split()), "words; screen k =", screen_k)
