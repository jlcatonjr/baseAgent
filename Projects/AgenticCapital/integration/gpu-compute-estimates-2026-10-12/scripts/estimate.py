#!/usr/bin/env python3
"""GPU compute estimates for Experiment 1's LLM arms (12 Oct 2026).

Reads ../data/inputs.json and ../data/control_run_timing_m3max.json; writes ../data/estimates.json, ../tables.md
(the report's tables, included by reference) and ../figures/wallclock-vs-gpus.svg. Every number in the report comes
from here. Standard library only. Run: python3 scripts/estimate.py (from the report folder or anywhere)."""
import json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
I = json.load(open(os.path.join(ROOT, 'data', 'inputs.json')))
W = I['workload']; A = I['assumptions']
GPU_COUNTS = [1, 2, 4, 8, 16, 32, 64]
MFU = A['mfu']
CASES = ('pessimistic', 'central', 'optimistic')


# ------------------------------------------------------------------------------------------------ model shapes
def shape(m):
    d, L, h, kv, hd, ff, V = (m[k] for k in ('hidden', 'layers', 'heads', 'kv_heads', 'head_dim', 'intermediate', 'vocab'))
    per_layer = d * h * hd + 2 * d * kv * hd + h * hd * d + 3 * d * ff        # q, k, v, o, gated MLP
    matmul = per_layer * L                                                    # parameters touched per token
    emb = V * d * (1 if m['tied_embeddings'] else 2)
    kv_bytes_bf16 = 2 * L * kv * hd * 2                                      # K and V, every layer (prompts in the core cells
    return dict(matmul_params=matmul, embedding_params=emb, total_params=matmul + emb,  # tokens: gemma's local
                flops_per_token=2 * matmul,                                   # layers see the whole prompt)
                weights_gb_bf16=(matmul + emb) * 2 / 1e9,
                weights_gb_fp8=(matmul * 1 + emb * 2) / 1e9,                 # fp8 linear layers, bf16 embeddings
                kv_mb_per_token_bf16=kv_bytes_bf16 / 1e6)


SHAPES = {k: shape(v) for k, v in I['models'].items()}


# ------------------------------------------------------------------------------------------------ workload phases
def phases(scen):
    """Phase 1 (the pilot: 50 runs) and phase 2 (everything after the plan freeze), calls and tokens with retries."""
    s = W['scenarios'][scen]; r = W['retry_allowance']
    if scen == 'ceiling':
        calls = s['core_calls_before_retries'] * r; tok = s['core_input_tokens_m_before_retries'] * r * 1e6
        p1_calls = W['pilot']['runs'] * W['max_calls_per_run'] * r
        p1_tok = tok * p1_calls / calls
    else:
        calls = s['core_calls_with_retries']; tok = s['core_input_tokens_m_with_retries'] * 1e6
        p1_calls = W['pilot']['calls'] * r; p1_tok = W['pilot']['input_tokens_m'] * 1e6 * r
    return dict(total_calls=calls, total_tokens=tok,
                p1=dict(calls=p1_calls, tokens=p1_tok, runs=W['pilot']['runs']),
                p2=dict(calls=calls - p1_calls, tokens=tok - p1_tok, runs=s['phase2_runs']))


# ------------------------------------------------------------------------------------------------ GPU serving
def replica(model, gpu_name):
    """Smallest tensor-parallel group that holds the weights with KV headroom, the precision used, and its KV room."""
    g = I['gpus'][gpu_name]; sh = SHAPES[model]
    prec = 'fp8' if g['fp8'] else 'bf16'
    w = sh['weights_gb_fp8'] if prec == 'fp8' else sh['weights_gb_bf16']
    heads = I['models'][model]['kv_heads']
    for tp in (1, 2, 4, 8):
        if heads % tp:
            continue
        free = tp * g['mem_gb'] * A['memory_usable_fraction'] - w
        if free >= A['min_kv_headroom_gb']:
            return dict(tp=tp, precision=prec, weights_gb=w, kv_free_gb=free)
    return None


def replica_tokens_per_s(model, gpu_name, case):
    rp = replica(model, gpu_name); g = I['gpus'][gpu_name]
    mfu = MFU[rp['precision']][case]
    peak = (g['fp8_tflops'] if rp['precision'] == 'fp8' else g['bf16_tflops']) * 1e12
    eff = 1.0 if rp['tp'] == 1 else A['tp_efficiency'][g['interconnect']]
    return rp['tp'] * peak * mfu * eff / SHAPES[model]['flops_per_token']


def phase_time(ph, model, gpu_name, n_gpus, case, token_factor=1.0):
    """Seconds for one phase: the compute-bound time plus one longest run (the last runs to start finish a run-length
    later: a run's calls are sequential); throughput is also capped by how many runs can have a call in flight."""
    rp = replica(model, gpu_name)
    reps = n_gpus // rp['tp']
    if reps == 0:
        return None
    lat = A['latency_s_under_load'][model]
    tok_per_call = ph['tokens'] * token_factor / ph['calls'] + W['output_tokens_per_call']
    calls_per_s_gpu = reps * replica_tokens_per_s(model, gpu_name, case) / tok_per_call
    calls_per_s = min(calls_per_s_gpu, ph['runs'] / lat)
    return ph['calls'] / calls_per_s + W['max_calls_per_run'] * lat        # compute, plus the last run's drain


def campaign(model, gpu_name, n_gpus, scen, case):
    tf = A['pessimistic_token_factor'] if case == 'pessimistic' else 1.0
    P = phases(scen)
    t1 = phase_time(P['p1'], model, gpu_name, n_gpus, case, tf)
    t2 = phase_time(P['p2'], model, gpu_name, n_gpus, case, tf)
    if t1 is None:
        return None
    return dict(phase1_h=t1 / 3600, phase2_h=t2 / 3600, total_h=(t1 + t2) / 3600)


def gpu_hours(model, gpu_name, scen, case):
    """Busy GPU-hours (compute-bound, all phases), the cost driver."""
    tf = A['pessimistic_token_factor'] if case == 'pessimistic' else 1.0
    P = phases(scen)
    tok = P['total_tokens'] * tf + P['total_calls'] * W['output_tokens_per_call']
    rp = replica(model, gpu_name)
    return tok / replica_tokens_per_s(model, gpu_name, case) * rp['tp'] / 3600


# ------------------------------------------------------------------------------------------------ API baseline
def api_rate(m):
    return I['api_throughput_measured'][m]['calls_per_hour'] / 3600


def api_matched(m, k):
    """Hours for one model's whole core at k runs in parallel through its API, IF the endpoint sustained the
    per-run rate measured in the pilot at that parallelism: the same phase structure and tail as the GPU estimate."""
    a = I['api_throughput_measured'][m]
    per_run = a['calls_per_hour'] / 3600 / a['runs_in_parallel']           # calls per second per run in flight
    P = phases('expected')
    p2 = P['p2']['calls']
    if m == 'jev-1.13':   # same pilot; no temperature-zero screen or cell after it (C1)
        p2 = W['decisions_only_core']['expected'] - P['p1']['calls']
    t = 0.0
    for calls, runs in ((P['p1']['calls'], P['p1']['runs']), (p2, P['p2']['runs'])):
        t += calls / (min(k, runs) * per_run) + W['max_calls_per_run'] / per_run
    return t / 3600


def api_times():
    out = {}
    for m, a in I['api_throughput_measured'].items():
        if m == 'source':
            continue
        r = api_rate(m)
        jev = m == 'jev-1.13'
        rows = {}
        for scen in ('expected', 'twice'):
            P = phases(scen)
            total = P['total_calls']
            if jev:   # the decisions-only model runs no temperature-zero screen or cell (C1)
                total = W['decisions_only_core'][scen]
            rest = total - P['p1']['calls']
            row = dict(full_h=total / r / 3600, after_pilot_h=rest / r / 3600)
            if a['runs_in_parallel'] == 1 and a.get('jims_setting', 1) > 1:   # if throughput scaled linearly with workers
                k = a['jims_setting']
                row.update(full_h_at_setting=total / (r * k) / 3600, after_pilot_h_at_setting=rest / (r * k) / 3600)
            rows[scen] = row
        out[m] = dict(endpoint=a['endpoint'], workers_measured=a['runs_in_parallel'], calls_per_s=r, **rows)
        out[m]['matched'] = {k: api_matched(m, k) for k in (4, 10, 50)}
    return out


def repin_redo():
    """Dollars to redo the three API-only models' screens and pilots after a re-pin, from C1's pilot workload (with
    retries) and C2's prices: an estimate from the spec, not the pilot's ledger (exposure rule)."""
    pr = I['repin_redo_prices']; r = W['retry_allowance']
    sc = W['screen']                                      # both screens (t1, t0): C1's rows
    calls = (W['pilot']['calls'] + 2 * sc['calls']) * r
    tok = (W['pilot']['input_tokens_m'] + 2 * sc['input_tokens_m']) * r
    out = {}
    for m in ('gpt-4o-mini', 'gemini-2.5-flash-lite', 'jev-1.13'):
        pin, pout, copies = pr[m]
        out[m] = tok * copies * pin + calls * W['output_tokens_per_call'] / 1e6 * pout
    out['total'] = sum(out.values())
    return out


# ------------------------------------------------------------------------------------------------ controls (CPU)
def controls():
    t = json.load(open(os.path.join(ROOT, 'data', 'control_run_timing_m3max.json')))
    per_cell = [v['mean_s'] for v in t.values()]
    n, workers = W['comparator_block']['runs_per_cell'], W['comparator_block']['workers']
    block = sum(per_cell) * n                                      # 44 cells x 1,000 seeds (final comparator block)
    return dict(cells=len(per_cell), mean_run_s=sum(per_cell) / len(per_cell), max_run_s=max(per_cell),
                block_runs=len(per_cell) * n, block_cpu_s=block, block_wall_s_workers=block / workers)


# ------------------------------------------------------------------------------------------------ outputs
def fmt_h(h):
    if h is None:
        return 'does not fit'
    if h < 1:
        return f'{h * 60:.0f} min'
    if h < 48:
        return f'{h:.1f} h'
    return f'{h / 24:.1f} days'


def main():
    est = dict(shapes=SHAPES, replicas={}, campaign={}, gpu_hours={}, api=api_times(), controls=controls(),
               phases={s: phases(s) for s in W['scenarios']})
    for m in SHAPES:
        for g in I['gpus']:
            if g == 'source_note':
                continue
            est['replicas'][f'{m}|{g}'] = replica(m, g)
            for scen in W['scenarios']:
                for case in CASES:
                    est['gpu_hours'][f'{m}|{g}|{scen}|{case}'] = gpu_hours(m, g, scen, case)
                    for n in GPU_COUNTS:
                        est['campaign'][f'{m}|{g}|{n}|{scen}|{case}'] = campaign(m, g, n, scen, case)
    est['repin_redo_usd'] = repin_redo()
    write_tables(est)
    write_svg(est)
    json.dump(est, open(os.path.join(ROOT, 'data', 'estimates.json'), 'w'), indent=1)


def cell(est, m, g, n, scen):
    c = est['campaign'][f'{m}|{g}|{n}|{scen}|central']
    if c is None:
        return 'does not fit'
    lo = est['campaign'][f'{m}|{g}|{n}|{scen}|optimistic']['total_h']
    hi = est['campaign'][f'{m}|{g}|{n}|{scen}|pessimistic']['total_h']
    return f"**{fmt_h(c['total_h'])}** ({fmt_h(lo)} to {fmt_h(hi)})"


def write_tables(est):
    gpus = [g for g in I['gpus'] if g != 'source_note']
    L = []
    L.append('<!-- Generated by scripts/estimate.py from data/inputs.json. Do not edit by hand. -->\n')
    # T1: model sizing
    L.append('### Table 1. What one copy of each model needs\n')
    L.append('| Model | Parameters (text model) | Compute per prompt token (2 × non-embedding parameters) | Weights, fp8 / bf16 | KV cache per token (bf16) |')
    L.append('|---|---|---|---|---|')
    for m, s in SHAPES.items():
        L.append(f"| {m} | {s['total_params'] / 1e9:.1f} B | {s['flops_per_token'] / 1e9:.0f} GFLOP | "
                 f"{s['weights_gb_fp8']:.0f} GB / {s['weights_gb_bf16']:.0f} GB | {s['kv_mb_per_token_bf16']:.2f} MB |")
    L.append('')
    L.append('### Table 2. Smallest serving group per GPU type, and prompt tokens per second per GPU at the central MFU\n')
    L.append('| GPU | llama-3.3-70b: GPUs per copy (precision) | tokens/s per GPU | gemma-3-27b: GPUs per copy (precision) | tokens/s per GPU |')
    L.append('|---|---|---|---|---|')
    for g in gpus:
        row = [g + (' (secondary source)' if I['gpus'][g].get('secondary_source') else '')]
        for m in SHAPES:
            rp = est['replicas'][f'{m}|{g}']
            row += [f"{rp['tp']} ({rp['precision']})", f"{replica_tokens_per_s(m, g, 'central') / rp['tp']:,.0f}"]
        L.append('| ' + ' | '.join(row) + ' |')
    L.append('')
    # T3/T4: the headline tables, wall clock vs GPU count, H100
    for m, tno in (('llama-3.3-70b', 3), ('gemma-3-27b', 4)):
        L.append(f'### Table {tno}. {m} on H100 SXM (fp8): machine time for one model\'s whole core campaign\n')
        L.append('Central estimate in bold; optimistic to pessimistic in brackets. Both phases (pilot, then everything '
                 'after the plan freeze), excluding the human steps between them.\n')
        L.append('| H100s | ' + ' | '.join(W['scenarios'][s]['label'] for s in W['scenarios']) + ' |')
        L.append('|---|---|---|---|')
        for n in GPU_COUNTS:
            L.append(f'| {n} | ' + ' | '.join(cell(est, m, 'H100 SXM 80GB', n, s) for s in W['scenarios']) + ' |')
        L.append('')
    # T5: across GPU types at 8 GPUs, expected scenario, both models together
    L.append('### Table 5. Every GPU type at 8 GPUs, sizes at ZI-C\'s spread (central estimate)\n')
    L.append('| GPU | llama-3.3-70b | gemma-3-27b | Both, one after the other on the same 8 GPUs |')
    L.append('|---|---|---|---|')
    for g in gpus:
        a = est['campaign'][f'llama-3.3-70b|{g}|8|expected|central']; b = est['campaign'][f'gemma-3-27b|{g}|8|expected|central']
        both = (a['total_h'] + b['total_h']) if a and b else None
        L.append(f"| {g} | {fmt_h(a and a['total_h'])} | {fmt_h(b and b['total_h'])} | {fmt_h(both)} |")
    L.append('')
    # T6: GPU-hours and dollars
    L.append('### Table 6. Busy GPU-hours and rental cost, both open-weights models together\n')
    L.append('Compute-bound GPU-hours (central; pessimistic in brackets) times the listed hourly range. Idle time '
             'while runs drain, setup and model download are extra.\n')
    L.append('| GPU | ' + ' | '.join(W['scenarios'][s]['label'] for s in W['scenarios']) + ' | $ per GPU-hour |')
    L.append('|---|---|---|---|---|')
    for g in gpus:
        pr = I['gpus'][g]['price_hr']
        row = [g]
        for s in W['scenarios']:
            c = sum(est['gpu_hours'][f'{m}|{g}|{s}|central'] for m in SHAPES)
            p = sum(est['gpu_hours'][f'{m}|{g}|{s}|pessimistic'] for m in SHAPES)
            money = f"; ${c * pr[0]:,.0f} to ${p * pr[1]:,.0f}" if pr else ''
            row.append(f'{c:,.0f} GPU-h ({p:,.0f}){money}')
        row.append(f'{pr[0]:.2f} to {pr[1]:.2f}' if pr else 'not priced')
        L.append('| ' + ' | '.join(row) + ' |')
    L.append('')
    # T7: API baseline
    L.append('### Table 7. The same work through the pinned API endpoints, at the pilot\'s measured throughput\n')
    L.append('| Model (endpoint) | Measured | Whole core, ZI-C\'s spread | After the pilot, ZI-C\'s spread | After the pilot, twice that |')
    L.append('|---|---|---|---|---|')
    for m, a in est['api'].items():
        meas = f"{a['calls_per_s'] * 3600:,.0f} calls/h at {a['workers_measured']} run{'s' if a['workers_measured'] > 1 else ''} in parallel"
        if m == 'gemma-3-27b':
            meas += ' (before its pilot was halted on 9 October)'
        if m == 'jev-1.13':
            meas += ' †'
        e, t = a['expected'], a['twice']
        if 'full_h_at_setting' in e:
            k = I['api_throughput_measured'][m]['jims_setting']
            f = (f"{fmt_h(e['full_h'])} at 1; {fmt_h(e['full_h_at_setting'])} at {k}*", f"{fmt_h(e['after_pilot_h'])} at 1; {fmt_h(e['after_pilot_h_at_setting'])} at {k}*",
                 f"{fmt_h(t['after_pilot_h'])} at 1; {fmt_h(t['after_pilot_h_at_setting'])} at {k}*")
        else:
            f = (fmt_h(e['full_h']), fmt_h(e['after_pilot_h']), fmt_h(t['after_pilot_h']))
        L.append(f"| {m} ({a['endpoint']}) | {meas} | {f[0]} | {f[1]} | {f[2]} |")
    L.append('')
    L.append('\\* If throughput scaled linearly with runs in parallel, which the pilot did not test: both endpoints '
             'failed calls in bursts at more than one run in parallel on 9 October.\n')
    dc = W['decisions_only_core']
    L.append(f"† jev-1.13 runs no temperature-zero screen or cell (C1), so its core is smaller: {dc['expected']:,} calls "
             f"at ZI-C's spread and {dc['twice']:,} at twice that.\n")
    L.append('### Table 8. The API route at more runs in parallel, if each endpoint sustained its pilot rate per run\n')
    L.append('Whole core at ZI-C\'s spread, with the same phases and tail as Tables 3 and 4. The pilot did not test these '
             'settings; rate limits and burst failures decide whether an endpoint sustains them.\n')
    L.append('| Model (endpoint) | Seconds per call, one run | 4 runs in parallel | 10 runs | 50 runs |')
    L.append('|---|---|---|---|---|')
    for m, a in est['api'].items():
        per = I['api_throughput_measured'][m]['runs_in_parallel'] / a['calls_per_s']
        mt = a['matched']
        L.append(f"| {m} ({a['endpoint']}) | {per:.1f} | {fmt_h(mt[4])} | {fmt_h(mt[10])} | {fmt_h(mt[50])} |")
    L.append('')
    b = I['battery_zi']
    L.append('### Table 9. The battery\'s ZI seam: approximate prefill compute per million calls on H100s (fp8, central MFU)\n')
    L.append('| Model | Prompt tokens per call (measured mean) | Parameters (nominal, embeddings included) | H100-hours per million calls, prefill only |')
    L.append('|---|---|---|---|')
    for m, tok in b['prompt_tokens_mean'].items():
        n = b['params_b'][m] * 1e9
        h = 1e6 * tok * 2 * n / (MFU['fp8']['central'] * I['gpus']['H100 SXM 80GB']['fp8_tflops'] * 1e12) / 3600
        est.setdefault('battery_zi', {})[m] = h
        L.append(f'| {m} | {tok} | {b["params_b"][m]:g} B | {h:.2f} |')
    L.append('')
    open(os.path.join(ROOT, 'tables.md'), 'w').write('\n'.join(L))


def write_svg(est):
    """Log-log line chart: machine time (expected scenario, central) vs H100 count, both models, and the API
    reference lines (dashed) at Jim's settings. Self-contained SVG with CSS custom properties for light/dark."""
    Wd, Ht = 720, 400; ml, mr, mt, mb = 70, 170, 24, 52
    xs = GPU_COUNTS
    series = []
    for m, slot in (('llama-3.3-70b', 1), ('gemma-3-27b', 2)):
        pts = [(n, est['campaign'][f'{m}|H100 SXM 80GB|{n}|expected|central']) for n in xs]
        pts = [(n, c['total_h']) for n, c in pts if c]
        series.append((m + ', H100 fp8', slot, pts))
    api = est['api']
    js = {m: I['api_throughput_measured'][m]['jims_setting'] for m in ('llama-3.3-70b', 'gemma-3-27b')}
    refs = [(f"llama-3.3-70b via AkashML, {js['llama-3.3-70b']} runs*", 1, api['llama-3.3-70b']['expected']['full_h_at_setting']),
            (f"gemma-3-27b via Parasail, {js['gemma-3-27b']} runs*", 2, api['gemma-3-27b']['expected']['full_h_at_setting']),
            ('gpt-4o-mini via OpenAI, 4 runs', 3, api['gpt-4o-mini']['expected']['full_h'])]
    ymin, ymax = 0.5, 1000.0
    lx = lambda n: ml + (math.log2(n) - 0) / (math.log2(xs[-1])) * (Wd - ml - mr)
    ly = lambda h: mt + (math.log10(ymax) - math.log10(h)) / (math.log10(ymax) - math.log10(ymin)) * (Ht - mt - mb)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {Wd} {Ht}" role="img" aria-labelledby="t d" class="viz">',
         '<title id="t">Machine time for one model\'s core campaign versus the number of H100 GPUs</title>',
         '<desc id="d">Log-log chart, sizes at ZI-C\'s spread, central estimate. Self-hosted llama-3.3-70b falls from about '
         f"{fmt_h(series[0][2][0][1])} on 2 H100s to {fmt_h(series[0][2][-1][1])} on 64; gemma-3-27b from {fmt_h(series[1][2][0][1])} on one H100 to {fmt_h(series[1][2][-1][1])} on 64. "
         f"Dashed lines: the same work through the pinned API endpoints at Jim's settings: {refs[0][0]} {fmt_h(refs[0][2])}, "
         f"{refs[1][0]} {fmt_h(refs[1][2])}, {refs[2][0]} {fmt_h(refs[2][2])} (* if throughput scaled with runs in parallel).</desc>",
         '<style>.viz{--surface:#fcfcfb;--ink:#0b0b0b;--ink2:#52514e;--grid:#e4e3df;--s1:#2a78d6;--s2:#eb6834;--s3:#1baf7a;'
         'font-family:system-ui,-apple-system,Segoe UI,sans-serif;background:var(--surface)}'
         '@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])) .viz{--surface:#1a1a19;--ink:#fff;--ink2:#c3c2b7;--grid:#383835;--s1:#3987e5;--s2:#d95926;--s3:#199e70}}'
         ':root[data-theme="dark"] .viz{--surface:#1a1a19;--ink:#fff;--ink2:#c3c2b7;--grid:#383835;--s1:#3987e5;--s2:#d95926;--s3:#199e70}'
         '.viz text{fill:var(--ink2);font-size:12px}.viz .lbl{fill:var(--ink);font-size:12px}'
         '.viz .g{stroke:var(--grid);stroke-width:1}.viz .pt:hover{r:7}</style>',
         f'<rect x="0" y="0" width="{Wd}" height="{Ht}" fill="var(--surface)"/>']
    for h, lab in ((1, '1 h'), (10, '10 h'), (24, '1 day'), (168, '1 week'), (720, '30 days')):
        y = ly(h)
        o.append(f'<line class="g" x1="{ml}" x2="{Wd - mr}" y1="{y:.1f}" y2="{y:.1f}"/><text x="{ml - 8}" y="{y + 4:.1f}" text-anchor="end">{lab}</text>')
    for n in xs:
        x = lx(n)
        o.append(f'<text x="{x:.1f}" y="{Ht - mb + 18}" text-anchor="middle">{n}</text>')
    o.append(f'<text x="{(ml + Wd - mr) / 2:.0f}" y="{Ht - 10}" text-anchor="middle">H100 GPUs (log scale)</text>')
    for lab, slot, h in refs:
        y = ly(h)
        o.append(f'<line x1="{ml}" x2="{Wd - mr}" y1="{y:.1f}" y2="{y:.1f}" stroke="var(--s{slot})" stroke-width="2" stroke-dasharray="6 5" opacity="0.8"><title>{lab}: {fmt_h(h)}</title></line>')
        o.append(f'<text class="lbl" x="{Wd - mr + 8}" y="{y + 4:.1f}">{lab.split(" via")[0]} API</text>')
    for lab, slot, pts in series:
        d = ' '.join(f'{"M" if i == 0 else "L"}{lx(n):.1f},{ly(h):.1f}' for i, (n, h) in enumerate(pts))
        o.append(f'<path d="{d}" fill="none" stroke="var(--s{slot})" stroke-width="2"/>')
        for n, h in pts:
            o.append(f'<circle class="pt" cx="{lx(n):.1f}" cy="{ly(h):.1f}" r="4.5" fill="var(--s{slot})" stroke="var(--surface)" stroke-width="2"><title>{lab}, {n} GPU{"s" if n > 1 else ""}: {fmt_h(h)}</title></circle>')
        n, h = pts[-1]
        o.append(f'<text class="lbl" x="{lx(n) + 8:.1f}" y="{ly(h) + 4:.1f}">{lab.split(",")[0]}</text>')
    o.append('</svg>')
    open(os.path.join(ROOT, 'figures', 'wallclock-vs-gpus.svg'), 'w').write('\n'.join(o))


if __name__ == '__main__':
    main()
