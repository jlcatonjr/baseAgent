"""Period-structure audit of Experiment 1 (read-only). Controls: per-period records. LLM: run-level first/later splits."""
import gzip, json, math, statistics as st, sys, collections, glob, os
ROOT = sys.argv[1]
OUT = sys.argv[2]
res = {}

def icc_oneway(rows):
    """rows: list of equal-length lists (runs x periods). ANOVA ICC(1)."""
    k = len(rows[0]); n = len(rows)
    grand = st.mean(x for r in rows for x in r)
    means = [st.mean(r) for r in rows]
    msb = k * sum((m - grand) ** 2 for m in means) / (n - 1)
    msw = sum((x - m) ** 2 for r, m in zip(rows, means) for x in r) / (n * (k - 1))
    if msb + (k - 1) * msw == 0:
        return None, msb, msw
    return (msb - msw) / (msb + (k - 1) * msw), msb, msw

def corr(a, b):
    if len(a) < 3: return None
    ma, mb = st.mean(a), st.mean(b)
    sa = math.sqrt(sum((x - ma) ** 2 for x in a)); sb = math.sqrt(sum((y - mb) ** 2 for y in b))
    if sa == 0 or sb == 0: return None
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sa * sb)

def rho_from_first_later(r):
    """corr(P1, mean P2..5) = 2 rho / sqrt(1+3 rho) under exchangeability; invert numerically."""
    if r is None: return None
    lo, hi = -0.24, 0.999
    f = lambda p: 2 * p / math.sqrt(1 + 3 * p) - r
    if f(lo) > 0: return lo
    if f(hi) < 0: return hi
    for _ in range(80):
        mid = (lo + hi) / 2
        if f(mid) > 0: hi = mid
        else: lo = mid
    return (lo + hi) / 2

def paired(a, b):
    d = [x - y for x, y in zip(a, b)]
    m = st.mean(d); se = st.stdev(d) / math.sqrt(len(d)) if len(d) > 1 else float('nan')
    return dict(n=len(d), mean=m, se=se, lo=m - 1.96 * se, hi=m + 1.96 * se, z=(m / se if se else None))

# ---------- controls (v16; v22 final block uses the same code path) ----------
ctrl = collections.defaultdict(list)
with gzip.open(os.path.join(ROOT, 'results/controls_v16_runs.jsonl.gz'), 'rt') as f:
    for line in f:
        r = json.loads(line)
        ctrl[(r['world'], r['arm'], r['Q'], r['grid_step'])].append(r)
cres = {}
for key, runs in sorted(ctrl.items(), key=lambda kv: str(kv[0])):
    E = [[p['eff'] for p in r['periods']] for r in runs]
    by_p = [st.mean(r[i] for r in E) for i in range(5)]
    icc, msb, msw = icc_oneway(E)
    per_sd = st.pstdev([x for r in E for x in r])
    run_sd = st.stdev([st.mean(r) for r in E])
    # design effect: var(run mean) / (var(period)/5)
    deff = (run_sd ** 2) / (per_sd ** 2 / 5) if per_sd else None
    first = [r[0] for r in E]; later = [st.mean(r[1:]) for r in E]
    conv = [r['measures']['convergence'] for r in runs if r['measures']['convergence'] is not None]
    lag1 = corr([x for r in E for x in r[:-1]], [x for r in E for x in r[1:]])
    cres['|'.join(map(str, key))] = dict(n=len(runs), eff_by_period=by_p, icc=icc, lag1=lag1, deff=deff,
        per_period_sd=per_sd, run_sd=run_sd, first_minus_later=paired(first, later),
        corr_first_later=corr(first, later), conv_mean=(st.mean(conv) if conv else None), conv_n=len(conv),
        alpha_first=st.mean([r['measures']['alpha_first'] for r in runs if r['measures']['alpha_first'] is not None] or [float('nan')]),
        alpha_last=st.mean([r['measures']['alpha_last'] for r in runs if r['measures']['alpha_last'] is not None] or [float('nan')]))
res['controls'] = cres

# ---------- LLM confirmatory and robustness runs ----------
COH = {'gpt-4o-mini': 1, 'jev-1.13': 1, 'gemini-3.1-flash-lite': 3, 'gemma-4-31b-it-deepinfra': 1, 'gpt-6-luna': 2}
lres = {}
for model, coh in COH.items():
    runs = [json.loads(l) for l in open(os.path.join(ROOT, f'results/t51/{model}/runs.jsonl'))]
    runs = [r for r in runs if r['cohort'] == coh and r['phase'] in ('confirmatory', 'robustness', 'diagnostic')]
    by = collections.defaultdict(list)
    for r in runs: by[(r['phase'], r['cell'])].append(r)
    for (phase, cell), rr in sorted(by.items()):
        M = [r['measures'] for r in rr]
        first = [m['eff_first'] for m in M]; later = [m['eff_later'] for m in M]
        c = corr(first, later)
        af = [(m['alpha_first'], m['alpha_last']) for m in M if m['alpha_first'] is not None and m['alpha_last'] is not None]
        conv = [m['convergence'] for m in M if m['convergence'] is not None]
        sd_first = st.stdev(first); sd_later = st.stdev(later)
        calls = [r['model_calls'] for r in rr]
        usd = [r['cost_by_source'].get('reported', {}).get('usd', 0) for r in rr]
        walls = []
        for r in rr:
            s = [x['wall'] for x in r.get('sessions', []) if x.get('kind') == 'start']
            if s and r.get('published'): walls.append(r['published'] - min(s))
        lres[f'{model}|{phase}|{cell}'] = dict(n=len(rr), eff=st.mean(m['eff'] for m in M),
            eff_first=st.mean(first), eff_later=st.mean(later), first_minus_later=paired(first, later),
            corr_first_later=c, rho_hat=rho_from_first_later(c),
            var_ratio=((sd_first ** 2) / (4 * sd_later ** 2) if sd_later else None),
            alpha_first_minus_last=(paired([a for a, _ in af], [b for _, b in af]) if len(af) > 2 else None),
            conv_mean=(st.mean(conv) if conv else None), conv_se=(st.stdev(conv) / math.sqrt(len(conv)) if len(conv) > 1 else None), conv_n=len(conv),
            zero_trade_share=st.mean(m['zero_trade_share'] for m in M),
            calls_per_run=st.mean(calls), usd_per_run=st.mean(usd), usd_total=sum(usd), calls_total=sum(calls),
            wall_median_s=(st.median(walls) if walls else None))
res['llm'] = lres

# ---------- uncertainty on rho (Fisher z on corr(P1, P2..5), inverted to rho) ----------
pool_z = pool_w = 0.0
for k, v in lres.items():
    r = v['corr_first_later']
    if r is None or abs(r) >= 1: v['rho_ci95'] = None; continue
    z = math.atanh(r); se = 1 / math.sqrt(v['n'] - 3)
    v['rho_ci95'] = [rho_from_first_later(math.tanh(z - 1.96 * se)), rho_from_first_later(math.tanh(z + 1.96 * se))]
    if '|confirmatory|' in k and k != 'gpt-4o-mini|confirmatory|LS-U':   # LS-U: one-run artefact (report 4.2)
        pool_z += z * (v['n'] - 3); pool_w += v['n'] - 3
zp = pool_z / pool_w; se = 1 / math.sqrt(pool_w)
res['rho_pooled_confirmatory_excl_artefact'] = dict(rho=rho_from_first_later(math.tanh(zp)),
    ci95=[rho_from_first_later(math.tanh(zp - 1.96 * se)), rho_from_first_later(math.tanh(zp + 1.96 * se))])

# ---------- run-level caps that could carry state (report 5) ----------
max_attempts = 0
for model in COH:
    for l in open(os.path.join(ROOT, f'results/t51/{model}/runs.jsonl')):
        max_attempts = max(max_attempts, json.loads(l)['call_accounting']['attempts'])
res['max_call_attempts_any_run'] = max_attempts

# ---------- savings scenario (report 6): LL-B at 12 runs; LS-U at C6 attainment / 5 (min 12) ----------
PLANS = {'gpt-4o-mini': 'c1', 'jev-1.13': 'c1', 'gemini-3.1-flash-lite': 'c3', 'gemma-4-31b-it-deepinfra': 'c1', 'gpt-6-luna': 'c2'}
sav = {}
for model, pc in PLANS.items():
    pl = json.load(open(os.path.join(ROOT, f'results/t51/{model}/plan_{pc}.json')))
    conf = {k.split('|')[2]: v for k, v in lres.items() if k.startswith(model + '|confirmatory|')}
    row = dict(usd=sum(v['usd_total'] for v in conf.values()), calls=sum(v['calls_total'] for v in conf.values()))
    att = pl['sizing']['C6']['attainment']
    need = {'LL-B': 12, 'LS-U': 12 if att is None else min(conf['LS-U']['n'], max(12, math.ceil(att / 5)))}
    for cell in need:
        v = conf[cell]; d = v['n'] - need[cell]
        row[cell] = [v['n'], need[cell], d * v['usd_per_run'], d * v['calls_per_run']]
    sav[model] = row
res['savings_scenario'] = sav
json.dump(res, open(OUT, 'w'), indent=1)
print('ok', len(cres), len(lres))
