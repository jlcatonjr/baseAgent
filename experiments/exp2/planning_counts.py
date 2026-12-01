#!/usr/bin/env python3
"""Experiment 2, EP8: the counts (X15) and the X23 calendar from the planning pilot, as registered (§2, §9).

Reads only the pilot's summary.json, its journals (timing) and the recomputed plain-arm efficiencies; prints SDs,
bounds and counts, never a mean or a mean difference (the pilot's effect estimates play no part: D4-07).
Pure Python (no numpy/scipy): the chi-square and t quantiles and the t power are computed by numerical routines whose
accuracy the self-check at the start verifies against the registration's reference value (k = 10: sigma_U = 1.47 s).

usage: planning_counts.py <journals dir> <rule-arms json> [--sleep START END] ...
"""
import argparse, datetime, glob, heapq, json, math, os, random, statistics

# ------------------------------------------------------------------ distributions (pure Python)
def _gser(a, x):
    s = term = 1.0 / a; ap = a
    for _ in range(10000):
        ap += 1; term *= x / ap; s += term
        if abs(term) < abs(s) * 1e-15: break
    return s * math.exp(-x + a * math.log(x) - math.lgamma(a))

def _gcf(a, x):
    b = x + 1 - a; c = 1 / 1e-300; d = 1 / b; h = d
    for i in range(1, 10000):
        an = -i * (i - a); b += 2
        d = an * d + b; d = d if abs(d) > 1e-300 else 1e-300
        c = b + an / c; c = c if abs(c) > 1e-300 else 1e-300
        d = 1 / d; de = d * c; h *= de
        if abs(de - 1) < 1e-15: break
    return math.exp(-x + a * math.log(x) - math.lgamma(a)) * h

def chi2_cdf(x, k):
    if x <= 0: return 0.0
    a = k / 2; x = x / 2
    return _gser(a, x) if x < a + 1 else 1 - _gcf(a, x)

def _bisect(f, target, lo, hi):
    for _ in range(200):
        mid = (lo + hi) / 2
        if f(mid) < target: lo = mid
        else: hi = mid
    return (lo + hi) / 2

def chi2_ppf(p, k):
    return _bisect(lambda x: chi2_cdf(x, k), p, 0.0, 10 * k + 100)

def _betacf(a, b, x):
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > 1e-300 else 1e-300); h = d
    for m in range(1, 10000):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d; d = 1 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1 + aa / c; c = c if abs(c) > 1e-300 else 1e-300; h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d; d = 1 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1 + aa / c; c = c if abs(c) > 1e-300 else 1e-300; de = d * c; h *= de
        if abs(de - 1) < 1e-15: break
    return h

def betainc(a, b, x):
    if x <= 0: return 0.0
    if x >= 1: return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x))
    return bt * _betacf(a, b, x) / a if x < (a + 1) / (a + b + 2) else 1 - bt * _betacf(b, a, 1 - x) / b

def t_cdf(t, df):
    x = df / (df + t * t); tail = 0.5 * betainc(df / 2, 0.5, x)
    return 1 - tail if t > 0 else tail

def t_ppf(p, df):
    return _bisect(lambda t: t_cdf(t, df), p, -100.0, 100.0)

PHI = statistics.NormalDist()

def t_power(n, delta_over_sigma, alpha):
    """Two-sided paired t-test power at n pairs: P(|T'| > t_crit), T' noncentral t(df = n-1, ncp = sqrt(n) d/s),
    by integrating the normal over the chi distribution of the SD (Simpson, 4000 panels)."""
    df = n - 1; ncp = math.sqrt(n) * delta_over_sigma; tc = t_ppf(1 - alpha / 2, df)
    lo, hi = 0.0, df + 40 * math.sqrt(2 * df) + 40
    m = 4000; h = (hi - lo) / m; s = 0.0
    for i in range(m + 1):
        v = lo + i * h
        if v <= 0: f = 0.0
        else:
            logpdf = (df / 2 - 1) * math.log(v) - v / 2 - (df / 2) * math.log(2) - math.lgamma(df / 2)
            r = math.sqrt(v / df)
            f = math.exp(logpdf) * ((1 - PHI.cdf(tc * r - ncp)) + PHI.cdf(-tc * r - ncp))
        s += f * (1 if i in (0, m) else (4 if i % 2 else 2))
    return s * h / 3

def selfcheck():
    k = 10
    ratio = math.sqrt((k - 1) / chi2_ppf(0.10, k - 1))
    assert abs(ratio - 1.4695) < 0.001, ratio                      # registration §9: 1.47 at k = 10
    assert abs(t_ppf(0.975, 10) - 2.2281) < 1e-3
    assert abs(t_power(1000, 0.0, 0.05) - 0.05) < 2e-3              # size
    z = PHI.inv_cdf(0.975) + PHI.inv_cdf(0.80)
    n = math.ceil((z / 0.1) ** 2)                                   # ~785: t power close to 0.80
    assert 0.79 < t_power(n, 0.1, 0.05) < 0.81
    return ratio

# ------------------------------------------------------------------ the registered procedure (§9)
MDE, POWER = 0.03, 0.80
CONTRASTS = {
    'primary': [('LC-0', 'ZI-C'), ('LU-0', 'ZI-U'), ('LC-R', 'LC-0'), ('LU-R', 'LU-0')],
    'secondary (X16, X23)': [('LC-0-M', 'ZI-C'), ('LU-0-M', 'ZI-U'), ('LC-R-M', 'LC-0-M'), ('LU-R-M', 'LU-0-M')],
}

def required_n(sd_u, alpha):
    if sd_u == 0: return 2
    z = PHI.inv_cdf(1 - alpha / 2) + PHI.inv_cdf(POWER)
    n = max(2, math.ceil((z * sd_u / MDE) ** 2))
    while t_power(n, MDE / sd_u, alpha) < POWER: n += 1
    return n

def counts(eff, complete, losses, drop_pair=False):
    """Per contrast its SD, sigma_U and required n; per family n_f, L_f (floor 5%) and blocks; and the count (the
    largest over families, D4-04). `eff` maps arm -> {block: efficiency}; `complete` family -> complete blocks;
    `losses` family -> the pilot's share of blocks lost to a provider loss or a breach; `drop_pair` applies the X23
    fallback (the rules-stated medium pair out, the two remaining secondary contrasts at 2.5%)."""
    out = {}; fam_n = {}
    for fam, cs in CONTRASTS.items():
        if drop_pair and fam.startswith('secondary'):
            cs = [c for c in cs if c[0] not in ('LC-R-M', 'LU-R-M')]; alpha = 0.025
        else:
            alpha = 0.0125
        blocks = complete[fam]; k = len(blocks); best = 0
        for a, b in cs:
            d = [eff[a][str(x)] - eff[b][str(x)] for x in blocks]
            s = statistics.stdev(d); su = s * math.sqrt((k - 1) / chi2_ppf(0.10, k - 1))
            n = required_n(su, alpha); best = max(best, n)
            out[f'{a} vs {b}'] = dict(family=fam, k=k, alpha=alpha, sd=round(s, 5), sd_u=round(su, 5), n=n,
                                      sd_cells={a: round(statistics.stdev([eff[a][str(x)] for x in blocks]), 5),
                                                b: round(statistics.stdev([eff[b][str(x)] for x in blocks]), 5)})
        L = max(losses.get(fam, 0.0), 0.05)
        fam_n[fam] = dict(n_f=best, L_f=L, blocks=math.ceil(max(best, 100) / (1 - L)))
    return out, fam_n, max(v['blocks'] for v in fam_n.values())

def loss_shares(summary, families):
    """L_f before its floor (registration section 9, D4-03): the share of the pilot's closed blocks that left family f
    through a provider loss (after its resumes) or a breach. A block missing from a family's complete list for any
    other reason is refused, not counted: the summary must explain every loss (fail-closed)."""
    closed = [int(b) for b, st in summary['status'].items() if st == 'closed']
    explained = {int(b) for b in (summary.get('failures') or {})}
    explained |= {int(x['block']) for x in summary.get('breaches') or [] if isinstance(x, dict) and 'block' in x}
    out = {}
    for f in families:
        lost = sorted(set(closed) - {int(b) for b in summary['complete'][f]})
        unexplained = [b for b in lost if b not in explained]
        if unexplained:
            raise SystemExit(f'family {f!r}: blocks {unexplained} are incomplete with no provider loss or breach on '
                             'record; the allowance counts only those two causes (section 9)')
        out[f] = len(lost) / len(closed)
    return out

# ------------------------------------------------------------------ timing and the calendar (§2, proposed)
def run_hours(jd, sleeps):
    """Per cell, each block's run time (first request to last receipt), minus any overlap with a sleep window."""
    out = {}
    for f in sorted(glob.glob(os.path.join(jd, 'block-*', '*.jsonl'))):
        cell = os.path.basename(f)[:-6]; b = int(f.split(os.sep)[-2].split('-')[1])
        t0 = None; last = {}; end = None
        with open(f) as fh:
            lines = fh.readlines()
        for ln in lines:
            d = json.loads(ln)
            if d.get('j') == 'req':
                t0 = d['wall'] if t0 is None else t0; last[d['rid']] = d['wall']
            elif d.get('j') == 'recv':
                end = last[d['rid']] + d['latency_ms'] / 1000
        if t0 is None: continue
        dur = end - t0 - sum(max(0.0, min(end, s1) - max(t0, s0)) for s0, s1 in sleeps)
        out.setdefault(cell, {})[b] = dur / 3600
    return out

def call_bounds(jd, settings_of, sleeps, q=0.999):
    """D5-17: per setting, seconds per successful call from the decision's first request to its successful receipt
    (retries and waits included; the throughput probe's definition), over every period of every block, a call whose
    span overlaps a machine-sleep window excluded. Returns setting -> {n, p (nearest-rank quantile q), max}, and the
    number of calls excluded."""
    per = {}; excluded = 0
    for f in sorted(glob.glob(os.path.join(jd, 'block-*', '*.jsonl'))):
        st = settings_of[os.path.basename(f)[:-6]]; first = {}; last = {}
        with open(f) as fh:
            lines = fh.readlines()
        for ln in lines:
            d = json.loads(ln)
            if d.get('j') == 'req':
                first.setdefault(d['oid'], d['wall']); last[d['oid']] = d['wall']
            elif d.get('j') == 'recv' and 'err' not in d:
                a = first[d['oid']]; e = last[d['oid']] + d['latency_ms'] / 1000
                if any(a < s1 and e > s0 for s0, s1 in sleeps):
                    excluded += 1; continue
                per.setdefault(st, []).append(e - a)
    out = {}
    for st, v in per.items():
        v.sort(); out[st] = dict(n=len(v), p=round(v[int(q * len(v))], 3), max=round(v[-1], 3))
    return out, excluded

def drain_hours(bounds, settings_of, workers, blocks_in_flight, calls_per_run=3000, pauses_s=(120, 600, 1800)):
    """The registration's worst-case drain (ac_sim_exp2.worst_case_drain_hours): each LLM run at calls_per_run calls at
    its setting's bound plus every resume pause; B blocks' runs shared among W workers, plus the longest run."""
    run_s = {c: calls_per_run * bounds[st] + sum(pauses_s) for c, st in settings_of.items()}
    return (blocks_in_flight * sum(run_s.values()) / workers + max(run_s.values())) / 3600

def calendar(nblocks, hours, schedules, W=48, B=3, reps=500, seed=20261130):
    """Days to finish `nblocks` blocks (median and 90th percentile over `reps` draws, fixed `seed`). `hours`: cell ->
    {block: awake run hours}; `schedules`: block -> its recorded run order; W workers, B blocks in flight.
    Simulate the confirmatory schedule: blocks open in plan order, up to B in flight, up to W runs at a time, each
    block's runs queued in its schedule order; an LLM run's time is drawn from that cell's pilot runs; other arms 0."""
    rng = random.Random(seed); cells = sorted(hours); res = []
    orders = list(schedules.values())
    for _ in range(reps):
        t = 0.0; nxt = 0; open_ = {}; queue = []; running = []; free = W; done_at = 0.0
        def open_block():
            nonlocal nxt
            order = [c for c in orders[nxt % len(orders)] if c in hours]
            open_[nxt] = len(order)
            for c in order: queue.append((nxt, rng.choice(list(hours[c].values()))))
            nxt += 1
        while nxt < nblocks and len(open_) < B: open_block()
        while queue or running:
            while queue and free > 0:
                b, d = queue.pop(0); heapq.heappush(running, (t + d, b)); free -= 1
            t, b = heapq.heappop(running); free += 1; open_[b] -= 1
            if open_[b] == 0:
                del open_[b]; done_at = t
                while nxt < nblocks and len(open_) < B: open_block()
        res.append(done_at)
    res.sort()
    return dict(median_days=res[len(res) // 2] / 24, p90_days=res[int(0.9 * len(res))] / 24)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('journals'); ap.add_argument('rule_arms')
    ap.add_argument('--config', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'Projects',
                    'AgenticCapital', 'experiment2', 'config', 'experiment2_v0.json'),
                    help="the configuration: each cell's setting, the probe's bounds, the level")
    ap.add_argument('--workers', type=int, default=48)
    ap.add_argument('--blocks-in-flight', type=int, default=12, help='the level for the drain and the X23 calendar')
    ap.add_argument('--sleep', nargs=2, action='append', default=[], metavar=('START', 'END'),
                    help='a machine-sleep window to exclude from run times (ISO local times)')
    a = ap.parse_args()
    ratio = selfcheck()
    with open(os.path.join(a.journals, 'summary.json')) as fh:
        s = json.load(fh)
    with open(a.rule_arms) as fh:
        rules = json.load(fh)
    eff = {c: s['closed_efficiency'][c] for c in s['closed_efficiency']}
    eff.update({k: {str(b): v for b, v in d.items()} for k, d in rules.items()})
    complete = s['complete']
    closed = [b for b, st in s['status'].items() if st == 'closed']
    losses = loss_shares(s, CONTRASTS)
    print(f'self-check passed (k=10 bound ratio {ratio:.4f}); closed blocks {len(closed)}; losses {losses}')
    totals = {}
    for drop in (False, True):
        per, fam, total = counts(eff, complete, losses, drop_pair=drop)
        print(f'\n== counts with {"the rules-stated pair dropped (2.5%)" if drop else "all twelve cells (1.25%)"}')
        for k, v in per.items(): print(f'  {k:22s} {json.dumps(v)}')
        for f, v in fam.items(): print(f'  family {f}: {v}')
        print(f'  COUNT (blocks) = {total}')
        totals[drop] = total
    total_all = totals[False]
    sleeps = [tuple(datetime.datetime.fromisoformat(x).timestamp() for x in w) for w in a.sleep]
    hrs = run_hours(a.journals, sleeps)
    scheds = {}
    for f in glob.glob(os.path.join(a.journals, 'block-*', 'schedule.json')):
        with open(f) as fh:
            r = json.load(fh)
        scheds[r['block']] = r['order']
    print('\n== LLM run hours (awake), per cell: median / max')
    for c in sorted(hrs):
        v = sorted(hrs[c].values()); print(f'  {c:8s} {v[len(v)//2]:.2f} / {v[-1]:.2f}')
    with open(a.config) as fh:
        cfg = json.load(fh)
    settings_of = {c: v['setting'] for c, v in cfg['cells'].items()}
    probe = {'none': 15.031, 'medium': 35.829}      # the X27 probe's provisional bounds (the freeze, D5-11)
    bnd, excl = call_bounds(a.journals, settings_of, sleeps)
    use = {st: max(probe[st], bnd[st]['p']) for st in bnd}
    print(f'\n== per-call bounds (D5-17; {excl} calls across a sleep window excluded): {bnd}')
    print(f'   set: larger of the probe and the pilot p99.9 = {use}')
    print(f'   worst-case drain at W={a.workers}, B={a.blocks_in_flight}: '
          f'{drain_hours(use, settings_of, a.workers, a.blocks_in_flight):.1f} h')
    cal = calendar(total_all, hrs, scheds, W=a.workers, B=a.blocks_in_flight)
    print(f'\n== X23 calendar at W={a.workers}, B={a.blocks_in_flight}, {total_all} blocks: {cal}  (limit 28 days)')
    print('   X23 cut:', 'DROP the rules-stated pair' if cal['median_days'] > 28 else 'keep all four medium cells')

if __name__ == '__main__':
    main()
