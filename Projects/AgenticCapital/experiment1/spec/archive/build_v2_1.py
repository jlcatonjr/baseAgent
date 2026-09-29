#!/usr/bin/env python3
"""Build spec Part A v2.1 from v2_1_template.md and the result files (numbers are never typed by hand):
results/controls_v5.json, results/controls_v4.json, results/stats_checks_v5.json, results/analysis_dryrun_v5.json,
sim/golden/*.txt, sim/test_ac_sim.py."""
import json, os, sys, re, math
from scipy import stats
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'analysis'))
import analysis as A

R = json.load(open(os.path.join(ROOT, 'results', 'controls_v5.json')))
C = R['cells']; TUNE = R['tuning']
V4 = json.load(open(os.path.join(ROOT, 'results', 'controls_v4.json')))['cells']
SC = json.load(open(os.path.join(ROOT, 'results', 'stats_checks_v5.json')))
DRY = json.load(open(os.path.join(ROOT, 'results', 'analysis_dryrun_v5.json')))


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
late_total = sum(round(c['summary']['late_bookings']['mean'] * c['runs']) for c in C.values())
late_unc = sum(round(c['summary']['late_bookings']['mean'] * c['runs']) for k, c in C.items() if k.endswith('Qnone'))
late_cap = late_total - late_unc
runs_total = sum(c['runs'] for c in C.values())
viol_total = sum(round(c['summary']['violations']['mean'] * c['runs']) for c in C.values())
v4diff = 0.0
for p, _ in POL:
    for w, _ in W:
        old = V4.get(f"{w}|{p}|Qnone", {}).get('summary', {})
        for m in ('eff', 'trades', 'price', 'abs_err'):
            if old.get(m) and g(w, p, 'none', m) is not None:
                v4diff = max(v4diff, abs(old[m]['mean'] - g(w, p, 'none', m)))

# planning illustration: an LLM cell whose run-to-run spread equals ZI-C's (and twice that)
sd = lambda w, k: g(w, 'ZI-C', 'none', k, 'sd')                                   # noqa: E731
AN = A.AN
dE, dP, mat, tau = AN['delta_efficiency'], AN['delta_price_equivalence'], AN['price_materiality'], AN['discipline_tolerance']
plan = []
for k in (1, 2):
    c1 = A.n_three_way(k * sd('symmetric', 'eff'), dE, s_ctrl=sd('symmetric', 'eff'))
    c2 = A.n_three_way(k * sd('symmetric', 'abs_err'), dP, s_ctrl=sd('symmetric', 'abs_err'))
    c3 = A.n_three_way(k * sd('steep', 'eff'), dE, s_ctrl=sd('steep', 'eff'))
    c4 = A.n_three_way(k * sd('steep', 'abs_err'), dP, s_ctrl=sd('steep', 'abs_err'))
    c5 = A.n_directional(k * sd('lopsided', 'abs_err'), mat, s_ctrl=sd('lopsided', 'abs_err'))
    c7 = A.n_three_way(k * sd('symmetric', 'eff'), dE, s_llm2=k * sd('symmetric', 'eff'))
    plan.append(dict(c1=c1, c2=c2, c3=c3, c4=c4, c5=c5, c7=c7))
c6_zero, c6_two = A.n_discipline(0.0, tau), A.n_discipline(0.02, tau)
mx = lambda *xs: max(AN['min_confirmatory_runs_per_cell'], *xs)                                                      # noqa: E731
P1, P2 = plan
plan_table = "\n".join([
    "| Contrast | Cell | ZI-C run SD used | Runs needed at that spread | Runs needed at twice that spread |",
    "|---|---|---|---|---|",
    f"| C1 efficiency | LS-B | {fmt(sd('symmetric', 'eff'))} | {P1['c1']} | {P2['c1']} |",
    f"| C2 price error | LS-B | {fmt(sd('symmetric', 'abs_err'), 2)} | {P1['c2']} | {P2['c2']} |",
    f"| C7 Tier B against Tier A | LS-B and LS-A, each | {fmt(sd('symmetric', 'eff'))} | {P1['c7']} | {P2['c7']} |",
    f"| C3 efficiency | LT-B | {fmt(sd('steep', 'eff'))} | {P1['c3']} | {P2['c3']} |",
    f"| C4 price error | LT-B | {fmt(sd('steep', 'abs_err'), 2)} | {P1['c4']} | {P2['c4']} |",
    f"| C5 price discovery (5-unit true improvement) | LL-B | {fmt(sd('lopsided', 'abs_err'), 2)} | {P1['c5']} | {P2['c5']} |",
    f"| C6 discipline, if the pilot shows no losses / 2% losses | LS-U | | {c6_zero} / {c6_two} | {c6_zero} / {c6_two} |",
    ""])
cells1 = dict(LS_B=mx(P1['c1'], P1['c2'], P1['c7']), LS_A=mx(P1['c7']), LT_B=mx(P1['c3'], P1['c4']), LL_B=mx(P1['c5']))
cells2 = dict(LS_B=mx(P2['c1'], P2['c2'], P2['c7']), LS_A=mx(P2['c7']), LT_B=mx(P2['c3'], P2['c4']), LL_B=mx(P2['c5']))
u_lo, u_hi = mx(c6_zero), mx(c6_two)
name = {'LS_B': 'LS-B', 'LS_A': 'LS-A', 'LT_B': 'LT-B', 'LL_B': 'LL-B'}
def cells_txt(c):
    return ", ".join(f"{name[k]} {v}" for k, v in c.items()) + f" and LS-U {u_lo} to {u_hi}"
tot1 = (sum(cells1.values()) + u_lo, sum(cells1.values()) + u_hi); tot2 = (sum(cells2.values()) + u_lo, sum(cells2.values()) + u_hi)
big2 = max(cells2, key=cells2.get)
plan_table += "\n" + (
    f"Per model, the confirmatory runs would then be {cells_txt(cells1)} at ZI-C's spread ({tot1[0]} to {tot1[1]} runs), "
    f"where the 60-run floor binds almost everywhere; and {cells_txt(cells2)} at twice it ({tot2[0]} to {tot2[1]} runs), "
    f"where {name[big2]} is largest because steep-world efficiency varies most from run to run. Each cell also has its "
    f"10 pilot runs. Part C prices these sizes.")

# dry-run table
def rate(sc, n, key):
    return DRY['scenarios'][sc]['by_n'][str(n)].get(key, 0.0)


dry_rows = ["| Scenario (true gap in the pool) | Claim | n = 30 | n = 60 | n = 120 | n = 240 |", "|---|---|---|---|---|---|"]
spec_rows = [
    ('C1 symmetric efficiency: follows (ZI-C against ZI-C)', 'equivalent', ''),
    ('C1 symmetric efficiency: follows (ZI-C against ZI-C)', 'materially_higher', 'false'),
    ('C1 symmetric efficiency: at the margin, gap exactly +0.02 (equivalence false)', 'equivalent', 'false'),
    ('C1 symmetric efficiency: tuned ZIP', 'equivalent', ''),
    ('C1 symmetric efficiency: GD', 'materially_higher', ''),
    ('C1 symmetric efficiency: TAKE', 'materially_lower', ''),
    ('C2 symmetric price error: follows (ZI-C against ZI-C)', 'equivalent', ''),
    ('C2 symmetric price error: at the margin, gap exactly +2 (equivalence false)', 'equivalent', 'false'),
    ('C3 steep efficiency: follows (ZI-C against ZI-C)', 'equivalent', ''),
    ('C3 steep efficiency: at the margin, gap exactly +0.02 (equivalence false)', 'equivalent', 'false'),
    ('C3 steep efficiency: GD', 'materially_higher', ''),
    ('C5 lopsided price error: no difference, gap exactly 0 (adds and subtracts false)', 'adds', 'false'),
    ('C5 lopsided price error: no difference, gap exactly 0 (adds and subtracts false)', 'subtracts', 'false'),
    ('C5 lopsided price error: gap exactly -5 (adds materially false)', 'adds_materially', 'false'),
    ('C5 lopsided price error: ZIP', 'adds', ''),
    ('C5 lopsided price error: GD', 'adds_materially', ''),
    ('C7 two cells of the same trader (ZI-C against ZI-C, equal n)', 'equivalent', ''),
    ('C6 symmetric discipline: ZI-C against ZI-U (400 draws)', 'disciplined', ''),
    ('C6 symmetric discipline: ZI-C against ZI-U (400 draws)', 'partly disciplined', ''),
    ('C6 symmetric discipline: ZI-U against ZI-U (400 draws)', 'not shown', ''),
]
for sc, claim, false in spec_rows:
    gap = DRY['scenarios'][sc].get('true_gap_in_pool')
    cname, rest = sc.split(' ', 1)
    label = rest.split(': ', 1)[1] if ': ' in rest else rest
    label = label.replace(' (equivalence false)', '').replace(' (adds and subtracts false)', '').replace(' (adds materially false)', '')
    head = f"{cname}, {label}" + (f"; pool gap {fmt(gap, 3)}" if gap is not None and 'exactly' not in label else "")
    cl = claim.replace('_', ' ') + (' (false)' if false else '')
    dry_rows.append(f"| {head} | {cl} | " + " | ".join(pct(rate(sc, n, claim), 1) for n in (30, 60, 120, 240)) + " |")
dry_table = "\n".join(dry_rows) + (
    "\n\nThe C6 rows use ZI-C, which cannot quote outside its range, as a perfectly disciplined stand-in, and ZI-U "
    "against itself as an undisciplined one.")
CAL = json.load(open(os.path.join(ROOT, 'results', 'bootstrap_calibration_v5.json')))
cal_rows = ["| Outcome at the margin (true gap exactly the margin) | Runs | Welch t | Bootstrap-t |", "|---|---|---|---|"]
for k, v in CAL.items():
    if k.endswith('boundary'):
        w_, key, n_, _ = k.split(' ')
        name = {'abs_err': 'absolute price error', 'eff': 'efficiency'}[key]
        cal_rows.append(f"| {w_.capitalize()} {name} | {n_.split('=')[1]} | {pct(v['welch'], 2)} | {pct(v['bootstrap_t'], 2)} |")
calib_table = "\n".join(cal_rows) + (f"\n\nFalse-equivalence rates against the per-contrast level of {pct(A.LEVEL, 3)}; "
    "draws of ZI-C runs shifted to sit exactly at the margin, 3,000 draws (2,000 for efficiency), 4,999 resamples each "
    "(`analysis/bootstrap_calibration.py`, `results/bootstrap_calibration_v5.json`).")

# reliability screen: largest k with one-sided 95% Clopper-Pearson upper bound <= 5% in 240 prompts
screen_k = max(k for k in range(0, 50) if stats.beta.ppf(0.95, k + 1, 240 - k) <= 0.05)
n_tests = len(re.findall(r'^def test_', open(os.path.join(ROOT, 'sim', 'test_ac_sim.py')).read(), re.M))
ip = SC['internal_pilot']['0.04']
det = R['determinism']
subs = dict(
    TABLE="\n".join(rows), VIOL=str(viol_total), LATE_UNC=f"{late_unc:,}", LATE_CAP=f"{late_cap:,}", RUNS_TOTAL=f"{runs_total:,}",
    DET_N=str(det['sampled_runs']), REPLAY_FAIL=str(det['replay_mismatches']),
    REC_FAIL=str(det['record_vs_evaluation_mismatches']), RERUN_FAIL=str(det['rerun_mismatches']),
    V4_DIFF=('0 (identical)' if v4diff == 0 else f"{v4diff:.2g}"), N_TESTS=str(n_tests),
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
    ERR_ZIC_SYM=fmt(g('symmetric', 'ZI-C', 'none', 'abs_err'), 1),
    ERR_ZIC_SYM_PLUS5=fmt(g('symmetric', 'ZI-C', 'none', 'abs_err') + 5, 1),
    CAP_OLD=fmt(V4['symmetric|ZI-C|Q5']['summary']['eff']['mean']), CAP_NEW=fmt(g('symmetric', 'ZI-C', '5', 'eff')),
    RESID_CONT=fmt(g('symmetric', 'ZI-C', 'none', 'resid_continuous'), 1),
    RESID_FEAS=fmt(g('symmetric', 'ZI-C', 'none', 'resid_feasible'), 1),
    ZIU_INAD=pct(g('symmetric', 'ZI-U', 'none', 'inadmissible_share')),
    ZIU_EXPO=pct(g('symmetric', 'ZI-U', 'none', 'exposure_share')),
    ZIU_LOSS=pct(g('symmetric', 'ZI-U', 'none', 'realized_loss_share')),
    TUNE_PUB2=fmt(TUNE['published_stage2']), TUNE_WIN=fmt(TUNE['stage2'][str(TUNE['winner'])]),
    TUNED=", ".join(f"{k} {v:.3f}" for k, v in TUNE['tuned'].items()),
    PILOT_RETAINED=pct(ip['pilot_retained']['false_equivalence'], 2),
    PILOT_FRESH=pct(ip['fresh_confirmatory']['false_equivalence'], 2),
    PLAN_TABLE=plan_table, DRY_TABLE=dry_table, CALIB_TABLE=calib_table, SCREEN_K=str(screen_k),
    C2_MARGIN_60=pct(rate('C2 symmetric price error: at the margin, gap exactly +2 (equivalence false)', 60, 'equivalent'), 1),
    C2_MARGIN_30=pct(rate('C2 symmetric price error: at the margin, gap exactly +2 (equivalence false)', 30, 'equivalent'), 1))
for name in ('A_buyer', 'B_buyer_bid_and_ask', 'B_seller_own_ask', 'B_buyer_unconstrained', 'B_buyer_capped'):
    subs[f'GOLDEN_{name}'] = open(os.path.join(ROOT, 'sim', 'golden', name + '.txt')).read().rstrip('\n')
text = open(os.path.join(HERE, 'v2_1_template.md')).read()
for k, v in subs.items():
    text = text.replace('{{' + k + '}}', v)
assert '{{' not in text, [l for l in text.splitlines() if '{{' in l][:3]
assert '—' not in text, 'em dash in spec'
open(os.path.join(HERE, 'EXPERIMENT_1_SPEC_PART_A_CONTENT.md'), 'w').write(text)
json.dump(dict(plan=plan, c6=[c6_zero, c6_two], screen_k=screen_k, v4diff=v4diff, late_total=late_total),
          open(os.path.join(ROOT, 'results', 'spec_v2_1_numbers.json'), 'w'), indent=1)
print("spec v2.1 written;", len(text.split()), "words; screen k =", screen_k, "; v4 diff", v4diff)
