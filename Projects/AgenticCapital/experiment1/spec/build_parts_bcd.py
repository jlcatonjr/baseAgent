#!/usr/bin/env python3
"""Build spec Parts B to D (procedure, cost, time) from parts_bcd_template.md and the result files: the control runs
(decisions per run), the planning results (cell sizes), prompts rendered on every decision of recorded control runs
(prompt sizes, and a check of the decisions-only model's option parsers), the pinned endpoints' prices in the
harness's frozen snapshots of 30 September (results/pricing/snapshots_20260930/, copied from baseAgent main 402f426),
and the OpenRouter price list fetched to results/pricing/ (kept for reference). Latencies are Jim's measurements
(baseAgent 7cc1600: Projects/LLMWorkflowReliabilityABM/09-cost-estimate.md). v0.7: the roster of 30 September. v0.8:
gemma-3-27b in the roster; the screen at both temperatures and the temperature-zero robustness cells in every chat
model's core. v0.9: the protocol ceiling also stated with the retry allowance. v0.10: John's approval gates the pilot; the re-pin,
the freeze and the final comparator block done. v0.11: the roster of 2 October with its reserve, priced from the
snapshots at harness-a12-v3 (results/pricing/snapshots_20261005/, hashes checked against the re-pin manifest); the
re-pin of 5 October (configuration v13). v0.12: the re-pin to harness-a12-v4 (configuration v14; R28 extended for
gemini's audio, image and audio-cache prices; the snapshots unchanged), the check screens of 5 October, and the
reconciliation of flagged receipts before reporting. v0.13: the decisions of 6 October: qwen3-30b-a3b left the roster
(its temperature-1 screen at harness-a12-v4 failed); gemma-3-27b moved to Parasail fp8 and llama-3.3-70b to AkashML fp8
at harness-a12-v5 (configuration v15), priced from the snapshots copied to results/pricing/snapshots_20261006/ (hashes
checked against the re-pin manifest); every roster model screened again; the open-weights contingency and the 5%
infrastructure-failure rule. v0.14: the screens at harness-a12-v5 (all five models passed; AkashML reported under
the 5% rule); the decisions of 7 and 8 October: llama-3.3-70b stays at AkashML, with Cloudflare fp8 its pre-agreed
fallback (priced from the same snapshot and allocated by C4's rule), Jim's setting for runs in parallel (D1), and
the pilot going ahead alongside John's review. v0.15: C2's price basis corrected to the snapshots at harness-a12-v5 (the
ones SNAPDIR reads; Part C addendum, Section 6, item 9, accepted by Kevin on 13 October), and the companion Part A
draft v3.7. Writes EXPERIMENT_1_SPEC_PARTS_B_C_D.md
and results/parts_bcd_numbers.json."""
import os, re, sys, json, gzip, math, statistics as st
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'sim'))
import ac_sim as S

R = json.load(open(os.path.join(ROOT, 'results', 'controls_v11.json')))['cells']
PLN = json.load(open(os.path.join(ROOT, 'results', 'planning_v7.json')))
CAT = {m['id']: m for m in json.load(open(os.path.join(ROOT, 'results', 'pricing', 'openrouter_models_20260929.json')))['data']}
PRICE_DATE = open(os.path.join(ROOT, 'results', 'pricing', 'fetched_at.txt')).read().strip()[:10]
TPC = 4.0                                                   # characters per token (no tokenizer at hand)
BUDGET = 10000.0
RETRY = 0.05                                                # allowance for retries and unknown attempts (a guess)
RESERVE = math.ceil(BUDGET / 3)


def dec(world, arm='ZI-C', Q='none', g=''):
    return 5 * R[f"{world}|{arm}|Q{Q}{g}"]['summary']['opportunities']['mean']


# ---------------------------------------------------------------- prompts on every decision of seed 100001
JEV_PY = re.compile(r"^\s*(\d+)\s*:\s*(.+?)\s*$")          # JevDecisionsBackend._LINE (run_inloop.py)
JEV_NODE = re.compile(r"^\s*(\d+)\s*[:.)]\s*(.+?)\s*$")     # makeJevBackend (openrouter_backend.mjs)


def jev_keys(text, rx, skip_description):
    keys = set()
    for ln in text.splitlines():
        m = rx.match(ln)
        if m and not (skip_description and m.group(2).lower() == 'description'):
            keys.add(m.group(1))
    return keys


def prompts(world, tier, unconstrained=False, Q='none', g='g5'):
    fn = f"{world}_ZI-C_Q{Q}_{g}_100001.jsonl.gz"
    ev = [json.loads(l) for l in gzip.open(os.path.join(ROOT, 'results', 'events_v8', fn), 'rt')]
    start = ev[0]
    out = []
    for o in (e for e in ev if e['k'] == 'opp'):
        text, options = S.state_prompt(start, o, tier=tier, unconstrained=unconstrained)[:2]
        out.append((text, len(options)))
    return out


P = {}
for world in ('symmetric', 'steep', 'lopsided'):
    for tier in ('A', 'B'):
        for unc in (False, True):
            P[(world, tier, unc, 'none', 'g5')] = prompts(world, tier, unc)
for tier in ('A', 'B'):
    for unc in (False, True):
        P[('lopsided', tier, unc, 'none', 'g1')] = prompts('lopsided', tier, unc, g='g1')
P[('symmetric', 'B', False, '5', 'g5')] = prompts('symmetric', 'B', Q='5')
P[('lopsided', 'B', False, '5', 'g5')] = prompts('lopsided', 'B', Q='5')
jev_checked = jev_bad = 0
for lst in P.values():
    for text, n in lst:
        want = {str(i) for i in range(n)}
        for rx, skip in ((JEV_PY, True), (JEV_NODE, False)):
            jev_checked += 1; jev_bad += jev_keys(text, rx, skip) != want
assert jev_bad == 0, f'{jev_bad} prompts misread by a Jev option parser'
jev_prompts = jev_checked // 2


def tok(key):
    return st.mean(len(t) for t, _ in P[key]) / TPC


def over(key):
    L = [len(t) for t, _ in P[key]]
    k = sum(x > 4000 for x in L)
    return k, len(L)


ls_u = over(('symmetric', 'B', True, 'none', 'g5')); fg = over(('lopsided', 'B', False, 'none', 'g1'))
USED = [('symmetric', 'B', False, 'none', 'g5'), ('steep', 'B', False, 'none', 'g5'), ('lopsided', 'B', False, 'none', 'g5'),
        ('symmetric', 'A', False, 'none', 'g5'), ('symmetric', 'B', True, 'none', 'g5'), ('lopsided', 'B', False, 'none', 'g1'),
        ('symmetric', 'B', False, '5', 'g5'), ('lopsided', 'B', False, '5', 'g5'), ('lopsided', 'A', False, 'none', 'g5')]
maxchars = max(len(t) for key in USED for t, _ in P[key])
CORE_C = [('symmetric', 'B', False, 'none', 'g5'), ('steep', 'B', False, 'none', 'g5'), ('lopsided', 'B', False, 'none', 'g5'),
          ('symmetric', 'A', False, 'none', 'g5')]
max_core_c = max(len(t) for key in CORE_C for t, _ in P[key])
assert max_core_c <= 4000 and all(over(k)[0] == 0 for k in CORE_C)
cap = [over(('symmetric', 'B', False, '5', 'g5')), over(('lopsided', 'B', False, '5', 'g5'))]
over_cap = (sum(c[0] for c in cap), sum(c[1] for c in cap))

# ---------------------------------------------------------------- volumes for one model
CELLS = {'LS-B': ('symmetric', 'B', False), 'LT-B': ('steep', 'B', False), 'LL-B': ('lopsided', 'B', False),
         'LS-A': ('symmetric', 'A', False), 'LS-U': ('symmetric', 'B', True)}
PN = PLN['planned_n']; C6 = PLN['c6']


def plan_sizes(k):
    q = lambda c: PN[c][k]                                                                   # noqa: E731
    return {'LS-B': max(60, q('C1'), q('C2'), q('C7')), 'LT-B': max(60, q('C3'), q('C4')), 'LL-B': max(60, q('C5')),
            'LS-A': max(60, q('C7')), 'LS-U': max(60, C6['0.02']['attainment'])}


def cell_volume(cell, runs, ceiling=False):
    world, tier, unc = CELLS[cell]
    calls = runs * (3000 if ceiling else dec(world))
    return calls, calls * tok((world, tier, unc, 'none', 'g5'))


import screen as SC                                          # the screen's own prompt set prices the screen
sp, _ = SC.select_prompts()
screen_tok = st.mean(len(p['text']) for p in sp) / TPC
phases = [('Reliability screen', '240 prompts', 240, 240 * screen_tok)]
pc = sum(cell_volume(c, 10)[0] for c in CELLS); pt = sum(cell_volume(c, 10)[1] for c in CELLS)
phases.append(('Planning pilot', '50 runs (10 per cell)', pc, pt))
phases.append(('Reversed-menu diagnostic', '150 calls', 150, 150 * tok(('symmetric', 'B', False, 'none', 'g5'))))
fgc = 30 * dec('lopsided', g='|g1'); phases.append(('Finer-grid diagnostic', '30 runs', fgc, fgc * tok(('lopsided', 'B', False, 'none', 'g1'))))
sizes1, sizes2 = plan_sizes('1.0'), plan_sizes('2.0')
conf1 = [sum(cell_volume(c, n)[i] for c, n in sizes1.items()) for i in (0, 1)]
conf2 = [sum(cell_volume(c, n)[i] for c, n in sizes2.items()) for i in (0, 1)]
ceil2 = [sum(cell_volume(c, n, True)[i] for c, n in sizes2.items()) for i in (0, 1)]
fixed_calls = sum(p[2] for p in phases); fixed_tok = sum(p[3] for p in phases)
ext = [('capped symmetric', 60 * dec('symmetric', Q='5'), tok(('symmetric', 'B', False, '5', 'g5'))),
       ('capped lopsided', 60 * dec('lopsided', Q='5'), tok(('lopsided', 'B', False, '5', 'g5'))),
       ('lopsided Tier A', 60 * dec('lopsided'), tok(('lopsided', 'A', False, 'none', 'g5')))]
# the temperature-zero robustness cells (mandatory for every chat model) and the screen at temperature 0
T0 = [('LS-B-t0', 'symmetric'), ('LT-B-t0', 'steep'), ('LL-B-t0', 'lopsided')]
t0_calls = sum(60 * dec(w) for _, w in T0); t0_tok = sum(60 * dec(w) * tok((w, 'B', False, 'none', 'g5')) for _, w in T0)
t0_screen = (240, 240 * screen_tok)
t0_ceiling = (sum(60 * 3000 for _ in T0), sum(60 * 3000 * tok((w, 'B', False, 'none', 'g5')) for _, w in T0))
ext_calls = sum(e[1] for e in ext); ext_tok = sum(e[1] * e[2] for e in ext)


def M(x):
    return f"{x / 1e6:,.1f}"


def K(x):
    return f"{round(x):,}"


vol = ["| Phase | Size | Model calls | Input tokens (millions) |", "|---|---|---|---|"]
for name, size, calls, t in phases:
    vol.append(f"| {name} | {size} | {K(calls)} | {M(t)} |")
vol.append(f"| Confirmatory, sizes at ZI-C's spread | {', '.join(f'{c} {n}' for c, n in sizes1.items())} | {K(conf1[0])} | {M(conf1[1])} |")
vol.append(f"| Confirmatory, sizes at twice that spread | {', '.join(f'{c} {n}' for c, n in sizes2.items())} | {K(conf2[0])} | {M(conf2[1])} |")
vol.append(f"| Reliability screen at temperature 0 (chat models) | 240 prompts | {K(t0_screen[0])} | {M(t0_screen[1])} |")
vol.append(f"| Temperature-zero robustness cells (chat models) | {', '.join(c for c, _ in T0)}, 60 runs each | {K(t0_calls)} | {M(t0_tok)} |")
vol.append(f"| Extensions (optional, 60 runs each) | {', '.join(e[0] for e in ext)} | {K(ext_calls)} | {M(ext_tok)} |")
core1 = ((fixed_calls + conf1[0]) * (1 + RETRY), (fixed_tok + conf1[1]) * (1 + RETRY))       # the decisions-only model
core2 = ((fixed_calls + conf2[0]) * (1 + RETRY), (fixed_tok + conf2[1]) * (1 + RETRY))
chat_add = ((t0_screen[0] + t0_calls) * (1 + RETRY), (t0_screen[1] + t0_tok) * (1 + RETRY))
core1c = (core1[0] + chat_add[0], core1[1] + chat_add[1])                                    # a chat model
core2c = (core2[0] + chat_add[0], core2[1] + chat_add[1])
pilot_ceiling = [sum(cell_volume(c, 10, True)[i] for c in CELLS) for i in (0, 1)]
fg_ceiling = (30 * 3000, 30 * 3000 * tok(('lopsided', 'B', False, 'none', 'g1')))
core_ceiling = (240 + 150 + pilot_ceiling[0] + fg_ceiling[0] + ceil2[0],
                phases[0][3] + phases[2][3] + pilot_ceiling[1] + fg_ceiling[1] + ceil2[1])   # the protocol ceiling, no retries
core_ceiling_c = (core_ceiling[0] + t0_screen[0] + t0_ceiling[0], core_ceiling[1] + t0_screen[1] + t0_ceiling[1])
volume_table = "\n".join(vol) + (
    f"\n\nCore total for one chat model (the screen at both temperatures, pilot, diagnostics, temperature-zero "
    f"robustness cells and confirmatory runs, with the {round(100 * RETRY)}% allowance for retries): {K(core1c[0])} "
    f"calls and {M(core1c[1])} million input tokens at ZI-C's spread; {K(core2c[0])} calls and {M(core2c[1])} million "
    f"at twice it. For the decisions-only model, which runs no temperature-zero screen or cell: {K(core1[0])} and "
    f"{M(core1[1])} million; {K(core2[0])} and {M(core2[1])} million. The protocol ceiling for a chat model, if every "
    f"pilot, diagnostic, temperature-zero and confirmatory run at the larger sizes used all 3,000 opportunities (before "
    f"retries): {K(core_ceiling_c[0])} calls and {M(core_ceiling_c[1])} million input tokens "
    f"({K(core_ceiling_c[0] * (1 + RETRY))} attempts with the retry allowance). LS-U's size is its attainment size at "
    f"a 2% loss rate ({C6['0.02']['attainment']}).")

# ---------------------------------------------------------------- prices and output tokens
# (label, slug, pinned endpoint tag or None, output tokens per call low/high, input copies low/high, group)
MODELS = [                                        # the roster of 6 October (Part A, items 17, 21 and 22) and its reserve
    ('gemma-3-27b', 'google/gemma-3-27b-it', 'parasail/fp8', (8, 8), (1, 1), 'roster'),
    ('llama-3.3-70b', 'meta-llama/llama-3.3-70b-instruct', 'akashml/fp8', (8, 8), (1, 1), 'roster'),
    ('gpt-4o-mini', 'openai/gpt-4o-mini', 'openai', (8, 8), (1, 1), 'roster'),
    ('gemini-2.5-flash-lite', 'google/gemini-2.5-flash-lite', 'google-ai-studio', (8, 8), (1, 1), 'roster'),
    ('jev-1.13', 'typesafe/jev-1.13', 'typesafe', (0, 0), (2, 2), 'roster'),
    ('gpt-4.1-mini', 'openai/gpt-4.1-mini', 'openai', (8, 8), (1, 1), 'reserve'),
]
SNAPDIR = os.path.join(ROOT, 'results', 'pricing', 'snapshots_20261006')


def _endpoints(x):
    if isinstance(x, dict):
        if isinstance(x.get('endpoints'), list):
            return x['endpoints']
        for v in x.values():
            r = _endpoints(v)
            if r is not None:
                return r
    return None


def price(slug, tag):
    """$ per million input and output tokens: the pinned endpoint's prices in its frozen snapshot, or, for a model
    without a snapshot (tag None), the public list."""
    if tag is None:
        p = CAT[slug]['pricing']
        return float(p['prompt']) * 1e6, float(p['completion']) * 1e6
    snap = json.load(open(os.path.join(SNAPDIR, slug.replace('/', '__') + '.endpoints.json')))
    ep = [e for e in _endpoints(snap) if e.get('tag') == tag]
    assert len(ep) == 1, (slug, tag)
    p = ep[0]['pricing']
    pin, pout = float(p['prompt']) * 1e6, float(p['completion']) * 1e6
    assert math.isfinite(pin) and math.isfinite(pout) and pin > 0 and pout >= 0, (slug, tag, p)
    return pin, pout


def cost(slug, tag, vol_, out_tokens, copies=1):
    calls, toks = vol_
    pin, pout = price(slug, tag)
    return (toks * copies * pin + calls * out_tokens * pout) / 1e6


def usd(x):
    return f"${x:,.0f}" if x >= 1 else f"${x:,.2f}"


per = {}
for label, slug, tag, (olo, ohi), (clo, chi), grp in MODELS:
    c1, c2, cc = (core1, core2, core_ceiling) if label == 'jev-1.13' else (core1c, core2c, core_ceiling_c)
    per[label] = dict(slug=slug, endpoint=tag, price=price(slug, tag), group=grp, out=(olo, ohi), copies=(clo, chi),
                      core1=(cost(slug, tag, c1, olo, clo), cost(slug, tag, c1, ohi, chi)),
                      core2=(cost(slug, tag, c2, olo, clo), cost(slug, tag, c2, ohi, chi)),
                      ceiling=(cost(slug, tag, cc, olo, clo), cost(slug, tag, cc, ohi, chi)),
                      ext=(cost(slug, tag, (ext_calls, ext_tok), olo, clo), cost(slug, tag, (ext_calls, ext_tok), ohi, chi)))


def rng(v, jev=False):
    if abs(v[0] - v[1]) < 0.005:
        return usd(v[0])
    return f"{usd(v[0])} ({usd(v[1])})" if jev else f"{usd(v[0])} to {usd(v[1])}"


SLOT = {'gemma-3-27b': 'open weights, Parasail fp8', 'llama-3.3-70b': 'open weights, AkashML fp8',
        'gpt-4o-mini': 'small closed, OpenAI',
        'gemini-2.5-flash-lite': 'inexpensive frontier, Google AI Studio', 'jev-1.13': 'decisions-only',
        'gpt-4.1-mini': "reserve: gemini's fallback, OpenAI"}
rows = ["| Model | Slot and endpoint | $ per million input / output | Output tokens per call | Core, ZI-C's spread | Core, twice that | Core, every run at 3,000 calls |",
        "|---|---|---|---|---|---|---|"]
for label, v in per.items():
    pin, pout = v['price']; jev = label == 'jev-1.13'
    ot = 'none billed' if jev else 'at most 8'
    rows.append(f"| {label} | {SLOT[label]} | {pin:.3f} / {pout:.3f} | {ot} | {rng(v['core1'], jev)} | {rng(v['core2'], jev)} | {rng(v['ceiling'], jev)} |")
cost_table = "\n".join(rows)
roster = [l for l, v in per.items() if v['group'] == 'roster']
open_w = [l for l in roster if SLOT[l].startswith('open weights')]
NUM = {1: 'one', 2: 'two', 3: 'three'}
roster_names = (f"{NUM[len(open_w)]} open-weights models ({', '.join(open_w[:-1])} and {open_w[-1]}), gpt-4o-mini as the small "
                f"closed model, gemini-2.5-flash-lite as the inexpensive frontier model, and jev-1.13, with gpt-4.1-mini "
                f"in reserve as gemini's fallback")
tot = lambda labs, k: sum(per[l][k][1] for l in labs)                                        # noqa: E731
ros = ["| Models | Total, ZI-C's spread | Total, twice that | Total at the protocol ceiling | The ceiling with the 5% retry allowance | Left of $10,000 at twice that |",
       "|---|---|---|---|---|---|"]
for name, labs in ((f"The roster ({len(roster)} models)", roster),):
    ros.append(f"| {name} | {usd(tot(labs, 'core1'))} | {usd(tot(labs, 'core2'))} | {usd(tot(labs, 'ceiling'))} | "
               f"{usd(tot(labs, 'ceiling') * (1 + RETRY))} | {usd(BUDGET - tot(labs, 'core2'))} |")
roster_table = "\n".join(ros)
_ext = [f"about {usd(per[l]['ext'][1])} for {l}" for l in roster]
ext_note = (f"The optional extensions add about {K(ext_calls)} calls and {M(ext_tok)} million input tokens per model: "
            + ", ".join(_ext[:-1]) + " and " + _ext[-1] + ".")


def alloc(x):
    return 50 * math.ceil(1.5 * x / 50)


allocs = {l: alloc(per[l]['core2'][1]) for l in roster}
reserve_alloc = {l: alloc(v['core2'][1]) for l, v in per.items() if v['group'] == 'reserve'}
alloc_txt = (", ".join(f"{l} ${a:,}" for l, a in allocs.items()) + f", together ${sum(allocs.values()):,}. With the "
             f"reserve at a third of the grant (${RESERVE:,}), ${BUDGET - RESERVE - sum(allocs.values()):,.0f} stays "
             f"unallocated: a model added later, and the extensions, draw on it only after a model's pilot has measured "
             f"its real use, and each allocation is amended with a recorded reason once the pilot has measured the real "
             f"cost. The reserve model, by the same rule: "
             + ", ".join(f"{l} ${a:,}" for l, a in reserve_alloc.items())
             + ", which takes gemini-2.5-flash-lite's allocation if it replaces it")

# the fallback agreed on 7 and 8 October (Part A, item 23): llama-3.3-70b at Cloudflare's fp8 endpoint, if AkashML
# exceeds 5% infrastructure failures in its pilot; priced from the same frozen snapshot and allocated by the same rule
FB_LABEL, FB_SLUG, FB_TAG = 'llama-3.3-70b', 'meta-llama/llama-3.3-70b-instruct', 'cloudflare/fp8'
fb_price = price(FB_SLUG, FB_TAG)
fb_core2 = cost(FB_SLUG, FB_TAG, core2c, 8, 1)
fb_alloc = alloc(fb_core2); fb_extra = fb_alloc - allocs[FB_LABEL]
unalloc = BUDGET - RESERVE - sum(allocs.values())
assert fb_extra > 0 and unalloc - fb_extra > 0, (fb_alloc, allocs[FB_LABEL], unalloc)
fallback = dict(label=FB_LABEL, slug=FB_SLUG, endpoint=FB_TAG, price=fb_price, core2=fb_core2, allocation=fb_alloc,
                extra=fb_extra, allocations_total_after=sum(allocs.values()) + fb_extra, unallocated_before=unalloc,
                unallocated_after=unalloc - fb_extra)
fallback_txt = (f"The fallback agreed on 7 and 8 October (Part A, item 23): if AkashML exceeds 5% infrastructure failures "
                f"in llama-3.3-70b's pilot, the model moves to Cloudflare's fp8 endpoint, ${fb_price[0]:.3f} and "
                f"${fb_price[1]:.3f} per million input and output tokens in the same frozen snapshot. Its core cost at "
                f"twice ZI-C's spread would be {usd(fb_core2)} and its allocation, by the same rule, ${fb_alloc:,}: "
                f"${fb_extra:,} more than at AkashML, taken from the unallocated funds, which would leave "
                f"${unalloc - fb_extra:,.0f} unallocated and the five allocations at "
                f"${sum(allocs.values()) + fb_extra:,}. Nothing is allocated to the fallback unless it is used")

# ---------------------------------------------------------------- time
GROUPS = [("Faster models (0.5 to 2 s, the range Jim measured for llama-3.1-8b and mistral-nemo)", 0.5, 2.0),
          ("Slower models (3 to 6 s, the range Jim measured for claude-haiku-4.5)", 3.0, 6.0)]


def hours(calls, L, C):
    return calls * L / C / 3600


tt = ["| Latency group | Sizes | One run at a time | 10 runs in parallel | 50 runs in parallel |", "|---|---|---|---|---|"]
for name, lo, hi in GROUPS:
    for tag, core in (("ZI-C's spread", core1c), ("twice that", core2c)):
        cells = []
        for C in (1, 10, 50):
            a, b = hours(core[0], lo, C), hours(core[0], hi, C)
            f = (lambda h: f"{h / 24:.0f} days" if h >= 72 else f"{h:.0f} hours")                     # noqa: E731
            cells.append(f(a) if abs(a - b) < 0.05 else (f"{f(a)} to {f(b)}" if (a >= 72) == (b >= 72) else f"{f(a)} to {f(b)}"))
        tt.append(f"| {name} | {tag} | {cells[0]} | {cells[1]} | {cells[2]} |")
time_table = "\n".join(tt) + "\n\nThe decisions-only model's latency has not been measured."

# ---------------------------------------------------------------- the screens at harness-a12-v5 and Jim's setting (D1)
_SCR5 = json.load(open(os.path.join(ROOT, 'results', 'screens_20261006_v5', 'summary.json')))
SCR5 = _SCR5['models']


def _share(c):
    return (f"{c['infrastructure_failures']} of {c['calls_settled']} calls "
            f"({100 * c['infrastructure_failures'] / c['calls_settled']:.1f}%)")


_ak, _pa = SCR5['llama-3.3-70b-instruct'], SCR5['gemma-3-27b-it']
assert all(v[c]['status'] == 'passed' for v in SCR5.values() for c in ('core', 't0') if c in v)
assert _ak['core']['above_5pct'] and not _ak['t0']['above_5pct']
screen_subs = dict(AKASH_T1=_share(_ak['core']), AKASH_T0=_share(_ak['t0']),
                   SCREENS_V5_COST=f"${_SCR5['cost_usd_reported_total']:.2f}",
                   PARASAIL=(f"{_pa['core']['infrastructure_failures'] + _pa['t0']['infrastructure_failures']} of "
                             f"{_pa['core']['calls_settled'] + _pa['t0']['calls_settled']}"))
PARALLEL = {'gemma-3-27b': 4, 'llama-3.3-70b': 2, 'gpt-4o-mini': 4, 'gemini-2.5-flash-lite': 4, 'jev-1.13': 4}   # Jim, 7 October
assert set(PARALLEL) == set(roster)
_pilot_calls = next(calls for name, size, calls, t in phases if name == 'Planning pilot')


def _h(x):
    w, f = divmod(round(2 * x), 2)
    return f"{w}{'½' if f else ''}"


pilot_subs = dict(PILOT_CALLS=K(_pilot_calls), PILOT_H4=_h(hours(_pilot_calls, 1.0, 4)), PILOT_H2=_h(hours(_pilot_calls, 1.0, 2)))
cal = ["| Step | Who | Duration |", "|---|---|---|",
       "| Red-team rounds 1 to 7 and their dispositions | Kevin, Claude | done by 30 September |",
       "| Kevin's five decisions | Kevin | made 29 September |",
       "| Model backends, metadata channel, decisions-only prompt passing (harness-a12-v1) | Jim | delivered 29 September |",
       "| Re-pin to harness-a12-v1 (v9), repairs after rounds 6 and 7 (v10, v11), control runs rerun each time | Claude | done 29 to 30 September |",
       "| The decisions of 30 September to 2 October: parameters, roster, exceptions, temperature, gemma-3-27b, interim pins, R28, robustness labels, failed-screen rules, argmax check, reserve margin, close_t0_screen, C5's nested rule, the fail-closed argmax check, John's approval before the pilot | Jim, Kevin | made 30 September to 2 October |",
       "| Snapshots for the roster, backend fixes at the source, sealed backends, later hardening | Jim | delivered 30 September and 1 October (main) |",
       "| Red-team round 8 | Kevin, Claude | held (30 September) |",
       "| Production layer moved into the harness and converged | Jim | done 30 September and 1 October |",
       "| Approval of Parts A to D | Jim, John | Jim: approved 1 October (v2.9, v0.8), carried over to v3.0 and v0.9 on 2 October; John: asked on 5 October to review v3.2 (v3.3 to v3.5 list their changes); since 8 October, by Kevin's decision, the pilot goes ahead alongside his review |",
       "| Robustness labels and the decisions-only argmax check in the analysis | Claude | done 1 October (v3.0) |",
       "| C5's nested robustness rule; the argmax check fails closed | Claude | done 2 October (v3.1) |",
       "| Tag harness-a12-v2 with gemma-3-27b's snapshot | Jim | done 2 October |",
       "| Re-pin to harness-a12-v2, configuration v12, control runs rerun | Claude | done 2 October |",
       "| Analysis hash recorded; final comparator block | Claude | done 2 October |",
       "| Screens of the roster of 30 September (four models excluded); exploratory screens; the roster of 2 October | Kevin, Claude, Jim | done 2 October |",
       "| The harness-a12-v3 decisions (AC-G1, AC-G1b) | Kevin, Jim | made 3 to 5 October |",
       "| Tag harness-a12-v3 with the new models' snapshots, the reasoning check and the failure labels | Jim | done 5 October |",
       "| Re-pin to harness-a12-v3, configuration v13, control runs rerun, analysis frozen again, final comparator block | Claude | done 5 October |",
       "| Check screens at harness-a12-v3 (five models; gemini refused at its pricing step) | Kevin, Claude | done 5 October |",
       "| Tag harness-a12-v4: R28 extended for gemini, the preflight's pricing check | Jim | done 5 October |",
       "| Re-pin to harness-a12-v4, configuration v14, control runs rerun, analysis frozen again, final comparator block | Claude | done 5 October |",
       "| Screens at harness-a12-v4 (qwen3-30b-a3b failed at temperature 1 and left the roster; gemma slowed by DeepInfra) | Kevin, Claude | done 6 October |",
       "| The decisions of 6 October: the open-weights models move, qwen's removal, the contingency, the 5% rule, gemma's min_p basis | Kevin, Jim | made 6 October |",
       "| Tag harness-a12-v5: gemma at Parasail fp8, llama at AkashML fp8, qwen excluded | Jim | done 6 October |",
       "| Re-pin to harness-a12-v5, configuration v15, control runs rerun, analysis frozen again, final comparator block | Claude | done 6 October |",
       "| Jim's remaining work before the runs | Jim | under way (5 October) |",
       "| Screens at harness-a12-v5, both temperatures (all five models passed; AkashML reported under the 5% rule) | Kevin, Claude | done 6 October |",
       "| The decisions of 7 and 8 October: llama-3.3-70b stays at AkashML, the Cloudflare fallback, runs in parallel, the pilot alongside John's review | Jim, Kevin | made 7 and 8 October |",
       "| Runs in parallel (D1) | Jim | set 7 October: 4 per model, 2 for llama-3.3-70b |",
       "| Pilot and plan, per model | Kevin, Claude | hours of machine time (D1) |",
       "| Confirmatory runs and diagnostics, per model | Kevin, Claude | D1 |",
       "| Replays and analysis | Claude | under a day |",
       "| Method paper, then the results paper | John | John's estimate |"]
calendar_table = "\n".join(cal)

subs = dict(DATE='2026-10-08', RETRY_PCT=f'{round(100 * RETRY)}%', PRICE_DATE=PRICE_DATE, MAX_PROMPT_CHARS=f"{maxchars:,}",
            JEV_CHECKED=f"{jev_prompts:,}", OVER_U=f"{ls_u[0]} of {ls_u[1]:,} ({100 * ls_u[0] / ls_u[1]:.1f}%)",
            OVER_FG=f"{fg[0]} of {fg[1]} ({100 * fg[0] / fg[1]:.0f}%)", MAX_CORE_C=f"{max_core_c:,}",
            OVER_CAP=f"{over_cap[0]} of {over_cap[1]}",
            DEC_SYM=K(dec('symmetric')), DEC_ST=K(dec('steep')), DEC_LOP=K(dec('lopsided')), DEC_ZIU=K(dec('symmetric', 'ZI-U')),
            TOK_B=K(tok(('symmetric', 'B', False, 'none', 'g5'))), TOK_A=K(tok(('symmetric', 'A', False, 'none', 'g5'))),
            TOK_U=K(tok(('symmetric', 'B', True, 'none', 'g5'))), TOK_FG=K(tok(('lopsided', 'B', False, 'none', 'g1'))),
            VOLUME_TABLE=volume_table, COST_TABLE=cost_table, ROSTER_TABLE=roster_table, ROSTER_NAMES=roster_names,
            EXT_NOTE=ext_note, ALLOC=alloc_txt, TIME_TABLE=time_table, CALENDAR_TABLE=calendar_table,
            FALLBACK=fallback_txt, **screen_subs, **pilot_subs)
text = open(os.path.join(HERE, 'parts_bcd_template.md')).read()
for k, v in subs.items():
    text = text.replace('{{' + k + '}}', v)
assert '{{' not in text, [l for l in text.splitlines() if '{{' in l][:3]
assert '—' not in text and '–' not in text
open(os.path.join(HERE, 'EXPERIMENT_1_SPEC_PARTS_B_C_D.md'), 'w').write(text)
json.dump(dict(core1=core1, core2=core2, ceiling=core_ceiling, core1_chat=core1c, core2_chat=core2c,
               ceiling_chat=core_ceiling_c, t0=dict(cells=T0, calls=t0_calls, tokens=t0_tok, screen=t0_screen),
               sizes1=sizes1, sizes2=sizes2, per_model=per,
               extensions=dict(calls=ext_calls, tokens=ext_tok), allocations=allocs, reserve=RESERVE,
               reserve_model_allocations=reserve_alloc, fallback=fallback, parallel_runs=PARALLEL,
               jev=dict(prompts_checked=jev_prompts, misread=jev_bad, over4000_LS_U=ls_u, over4000_finer_grid=fg,
                        over4000_capped=over_cap, max_core_constrained=max_core_c,
                        max_chars=maxchars), screen_tokens=screen_tok),
          open(os.path.join(ROOT, 'results', 'parts_bcd_numbers.json'), 'w'), indent=1)
print('Parts B to D written;', len(text.split()), 'words')
