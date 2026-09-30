#!/usr/bin/env python3
"""Build spec Parts B to D (procedure, cost, time) from parts_bcd_template.md and the result files: the control runs
(decisions per run), the planning results (cell sizes), prompts rendered on every decision of recorded control runs
(prompt sizes, and a check of the decisions-only model's option parsers), the pinned endpoints' prices in the
harness's frozen snapshots of 30 September (results/pricing/snapshots_20260930/, copied from baseAgent main 402f426),
and the OpenRouter price list fetched to results/pricing/ for the one model without a snapshot. Latencies are Jim's
measurements (baseAgent 7cc1600: Projects/LLMWorkflowReliabilityABM/09-cost-estimate.md). v0.7: the roster of 30
September. Writes EXPERIMENT_1_SPEC_PARTS_B_C_D.md and results/parts_bcd_numbers.json."""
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
       ('symmetric at temperature 0', 60 * dec('symmetric'), tok(('symmetric', 'B', False, 'none', 'g5'))),
       ('lopsided Tier A', 60 * dec('lopsided'), tok(('lopsided', 'A', False, 'none', 'g5')))]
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
vol.append(f"| Extensions (optional, 60 runs each) | {', '.join(e[0] for e in ext)} | {K(ext_calls)} | {M(ext_tok)} |")
core1 = ((fixed_calls + conf1[0]) * (1 + RETRY), (fixed_tok + conf1[1]) * (1 + RETRY))
core2 = ((fixed_calls + conf2[0]) * (1 + RETRY), (fixed_tok + conf2[1]) * (1 + RETRY))
pilot_ceiling = [sum(cell_volume(c, 10, True)[i] for c in CELLS) for i in (0, 1)]
fg_ceiling = (30 * 3000, 30 * 3000 * tok(('lopsided', 'B', False, 'none', 'g1')))
core_ceiling = (240 + 150 + pilot_ceiling[0] + fg_ceiling[0] + ceil2[0],
                phases[0][3] + phases[2][3] + pilot_ceiling[1] + fg_ceiling[1] + ceil2[1])   # the protocol ceiling, no retries
volume_table = "\n".join(vol) + (
    f"\n\nCore total for one model (screen, pilot, diagnostics and confirmatory runs, with the {round(100 * RETRY)}% "
    f"allowance for retries): {K(core1[0])} calls and {M(core1[1])} million input tokens at ZI-C's spread; "
    f"{K(core2[0])} calls and {M(core2[1])} million at twice it. The protocol ceiling, if every pilot, diagnostic and "
    f"confirmatory run at the larger sizes used all 3,000 opportunities (before retries): {K(core_ceiling[0])} calls "
    f"and {M(core_ceiling[1])} million input tokens ({K(core_ceiling[0] * (1 + RETRY))} attempts with the retry "
    f"allowance). LS-U's size is its attainment size at a 2% loss rate "
    f"({C6['0.02']['attainment']}).")

# ---------------------------------------------------------------- prices and output tokens
# (label, slug, pinned endpoint tag or None, output tokens per call low/high, input copies low/high, group)
MODELS = [
    ('llama-3.1-8b', 'meta-llama/llama-3.1-8b-instruct', 'deepinfra/fp8', (8, 8), (1, 1), 'roster'),
    ('mistral-nemo', 'mistralai/mistral-nemo', 'deepinfra/fp8', (8, 8), (1, 1), 'roster'),
    ('mistral-small-3.2-24b', 'mistralai/mistral-small-3.2-24b-instruct', 'deepinfra/fp8', (8, 8), (1, 1), 'roster'),
    ('gpt-4o-mini', 'openai/gpt-4o-mini', 'openai', (8, 8), (1, 1), 'roster'),
    ('claude-haiku-4.5', 'anthropic/claude-haiku-4.5', 'amazon-bedrock/global', (8, 8), (1, 1), 'roster'),
    ('jev-1.13', 'typesafe/jev-1.13', 'typesafe', (0, 0), (2, 2), 'roster'),
    ('gemma-3-27b', 'google/gemma-3-27b-it', None, (8, 8), (1, 1), 'optional'),
]
SNAPDIR = os.path.join(ROOT, 'results', 'pricing', 'snapshots_20260930')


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
    per[label] = dict(slug=slug, endpoint=tag, price=price(slug, tag), group=grp, out=(olo, ohi), copies=(clo, chi),
                      core1=(cost(slug, tag, core1, olo, clo), cost(slug, tag, core1, ohi, chi)),
                      core2=(cost(slug, tag, core2, olo, clo), cost(slug, tag, core2, ohi, chi)),
                      ceiling=(cost(slug, tag, core_ceiling, olo, clo), cost(slug, tag, core_ceiling, ohi, chi)),
                      ext=(cost(slug, tag, (ext_calls, ext_tok), olo, clo), cost(slug, tag, (ext_calls, ext_tok), ohi, chi)))


def rng(v, jev=False):
    if abs(v[0] - v[1]) < 0.005:
        return usd(v[0])
    return f"{usd(v[0])} ({usd(v[1])})" if jev else f"{usd(v[0])} to {usd(v[1])}"


SLOT = {'llama-3.1-8b': 'open weights, DeepInfra fp8', 'mistral-nemo': 'open weights, DeepInfra fp8',
        'mistral-small-3.2-24b': 'open weights, DeepInfra fp8', 'gpt-4o-mini': 'small closed, OpenAI',
        'claude-haiku-4.5': 'frontier, Amazon Bedrock', 'jev-1.13': 'decisions-only',
        'gemma-3-27b': 'optional, not in the roster; public list price'}
rows = ["| Model | Slot and endpoint | $ per million input / output | Output tokens per call | Core, ZI-C's spread | Core, twice that | Core, every run at 3,000 calls |",
        "|---|---|---|---|---|---|---|"]
for label, v in per.items():
    pin, pout = v['price']; jev = label == 'jev-1.13'
    ot = 'none billed' if jev else 'at most 8'
    rows.append(f"| {label} | {SLOT[label]} | {pin:.3f} / {pout:.3f} | {ot} | {rng(v['core1'], jev)} | {rng(v['core2'], jev)} | {rng(v['ceiling'], jev)} |")
cost_table = "\n".join(rows)
roster = [l for l, v in per.items() if v['group'] == 'roster']
open_w = [l for l in roster if SLOT[l].startswith('open weights')]
roster_names = (f"three open-weights models ({', '.join(open_w[:-1])} and {open_w[-1]}), gpt-4o-mini as the small "
                f"closed model, claude-haiku-4.5 as the inexpensive frontier model, and jev-1.13")
tot = lambda labs, k: sum(per[l][k][1] for l in labs)                                        # noqa: E731
ros = ["| Models | Total, ZI-C's spread | Total, twice that | Total at the protocol ceiling | Left of $10,000 at twice that |",
       "|---|---|---|---|---|"]
for name, labs in ((f"The roster ({len(roster)} models)", roster), ("The roster with gemma-3-27b", roster + ['gemma-3-27b'])):
    ros.append(f"| {name} | {usd(tot(labs, 'core1'))} | {usd(tot(labs, 'core2'))} | {usd(tot(labs, 'ceiling'))} | "
               f"{usd(BUDGET - tot(labs, 'core2'))} |")
roster_table = "\n".join(ros)
_ext = [f"about {usd(per[l]['ext'][1])} for {l}" for l in roster]
ext_note = (f"The optional extensions add about {K(ext_calls)} calls and {M(ext_tok)} million input tokens per model: "
            + ", ".join(_ext[:-1]) + " and " + _ext[-1] + ".")


def alloc(x):
    return 50 * math.ceil(1.5 * x / 50)


allocs = {l: alloc(per[l]['core2'][1]) for l in roster}
alloc_txt = (", ".join(f"{l} ${a:,}" for l, a in allocs.items()) + f", together ${sum(allocs.values()):,}. With the "
             f"reserve at a third of the grant (${RESERVE:,}), ${BUDGET - RESERVE - sum(allocs.values()):,.0f} stays "
             f"unallocated: a model added later, and the extensions, draw on it only after a model's pilot has measured "
             f"its real use, and each allocation is amended with a recorded reason once the pilot has measured the real "
             f"cost")

# ---------------------------------------------------------------- time
GROUPS = [("The three open-weights models (Jim measured 0.5 to 2 s for his open-weights models)", 0.5, 2.0),
          ("gpt-4o-mini and claude-haiku-4.5 (Jim measured 3 to 6 s for claude-haiku-4.5 and his other closed models)", 3.0, 6.0)]


def hours(calls, L, C):
    return calls * L / C / 3600


tt = ["| Latency group | Sizes | One run at a time | 10 runs in parallel | 50 runs in parallel |", "|---|---|---|---|---|"]
for name, lo, hi in GROUPS:
    for tag, core in (("ZI-C's spread", core1), ("twice that", core2)):
        cells = []
        for C in (1, 10, 50):
            a, b = hours(core[0], lo, C), hours(core[0], hi, C)
            f = (lambda h: f"{h / 24:.0f} days" if h >= 72 else f"{h:.0f} hours")                     # noqa: E731
            cells.append(f(a) if abs(a - b) < 0.05 else (f"{f(a)} to {f(b)}" if (a >= 72) == (b >= 72) else f"{f(a)} to {f(b)}"))
        tt.append(f"| {name} | {tag} | {cells[0]} | {cells[1]} | {cells[2]} |")
time_table = "\n".join(tt) + "\n\nThe decisions-only model's latency has not been measured."
cal = ["| Step | Who | Duration |", "|---|---|---|",
       "| Red-team rounds 1 to 7 and their dispositions | Kevin, Claude | done by 30 September |",
       "| Kevin's five decisions | Kevin | made 29 September |",
       "| Model backends, metadata channel, decisions-only prompt passing (harness-a12-v1) | Jim | delivered 29 September |",
       "| Re-pin to harness-a12-v1 (v9), repairs after rounds 6 and 7 (v10, v11), control runs rerun each time | Claude | done 29 to 30 September |",
       "| The decisions of 30 September: parameters, roster, exceptions, production layer | Jim, Kevin | made 30 September |",
       "| Snapshots for the roster, backend fixes at the source, sealed backends | Jim | delivered 30 September (main) |",
       "| Red-team round 8 | Kevin, Claude | held (30 September) |",
       "| Production layer moved into the harness and converged; tag harness-a12-v2 | Jim | Jim's estimate |",
       "| Re-pin to harness-a12-v2, configuration v12, control runs rerun | Claude | about a day after the tag |",
       "| Approval of Parts A to D | Jim, John | theirs |",
       "| Allocations and reserve (C4); runs in parallel (D1) | Kevin, with Jim | Kevin's call |",
       "| Analysis hash recorded; final comparator block | Claude | under a day |",
       "| Screen, pilot and plan, per model | Kevin, Claude | hours of machine time (D1) |",
       "| Confirmatory runs and diagnostics, per model | Kevin, Claude | D1 |",
       "| Replays and analysis | Claude | under a day |",
       "| Paper | John | John's estimate |"]
calendar_table = "\n".join(cal)

subs = dict(DATE='2026-09-30', RETRY_PCT=f'{round(100 * RETRY)}%', PRICE_DATE=PRICE_DATE, MAX_PROMPT_CHARS=f"{maxchars:,}",
            JEV_CHECKED=f"{jev_prompts:,}", OVER_U=f"{ls_u[0]} of {ls_u[1]:,} ({100 * ls_u[0] / ls_u[1]:.1f}%)",
            OVER_FG=f"{fg[0]} of {fg[1]} ({100 * fg[0] / fg[1]:.0f}%)", MAX_CORE_C=f"{max_core_c:,}",
            OVER_CAP=f"{over_cap[0]} of {over_cap[1]}",
            DEC_SYM=K(dec('symmetric')), DEC_ST=K(dec('steep')), DEC_LOP=K(dec('lopsided')), DEC_ZIU=K(dec('symmetric', 'ZI-U')),
            TOK_B=K(tok(('symmetric', 'B', False, 'none', 'g5'))), TOK_A=K(tok(('symmetric', 'A', False, 'none', 'g5'))),
            TOK_U=K(tok(('symmetric', 'B', True, 'none', 'g5'))), TOK_FG=K(tok(('lopsided', 'B', False, 'none', 'g1'))),
            VOLUME_TABLE=volume_table, COST_TABLE=cost_table, ROSTER_TABLE=roster_table, ROSTER_NAMES=roster_names,
            EXT_NOTE=ext_note, ALLOC=alloc_txt, TIME_TABLE=time_table, CALENDAR_TABLE=calendar_table)
text = open(os.path.join(HERE, 'parts_bcd_template.md')).read()
for k, v in subs.items():
    text = text.replace('{{' + k + '}}', v)
assert '{{' not in text, [l for l in text.splitlines() if '{{' in l][:3]
assert '—' not in text and '–' not in text
open(os.path.join(HERE, 'EXPERIMENT_1_SPEC_PARTS_B_C_D.md'), 'w').write(text)
json.dump(dict(core1=core1, core2=core2, ceiling=core_ceiling, sizes1=sizes1, sizes2=sizes2, per_model=per,
               extensions=dict(calls=ext_calls, tokens=ext_tok), allocations=allocs, reserve=RESERVE,
               jev=dict(prompts_checked=jev_prompts, misread=jev_bad, over4000_LS_U=ls_u, over4000_finer_grid=fg,
                        over4000_capped=over_cap, max_core_constrained=max_core_c,
                        max_chars=maxchars), screen_tokens=screen_tok),
          open(os.path.join(ROOT, 'results', 'parts_bcd_numbers.json'), 'w'), indent=1)
print('Parts B to D written;', len(text.split()), 'words')
