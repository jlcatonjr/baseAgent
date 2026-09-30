#!/usr/bin/env python3
"""Build spec Parts B to D (procedure, cost, time) from parts_bcd_template.md and the result files: the control runs
(decisions per run), the planning results (cell sizes), prompts rendered on every decision of recorded control runs
(prompt sizes, and a check of the decisions-only model's option parsers), and the OpenRouter price list fetched to
results/pricing/. Latencies and reasoning-token counts are Jim's measurements (baseAgent 7cc1600:
Projects/LLMWorkflowReliabilityABM/09-cost-estimate.md and CANARY-2026-09-20.md). Writes
EXPERIMENT_1_SPEC_PARTS_B_C_D.md and results/parts_bcd_numbers.json."""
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
# (label, slug, output tokens per call low/high, input copies low/high, group)
MODELS = [
    ('mistral-nemo', 'mistralai/mistral-nemo', (8, 8), (1, 1), 'jim'),
    ('llama-3.1-8b', 'meta-llama/llama-3.1-8b-instruct', (8, 8), (1, 1), 'jim'),
    ('qwen-2.5-7b', 'qwen/qwen-2.5-7b-instruct', (8, 8), (1, 1), 'jim'),
    ('gpt-5-nano', 'openai/gpt-5-nano', (169, 645), (1, 1), 'jim'),
    ('jev-1.13', 'typesafe/jev-1.13', (0, 0), (2, 2), 'jim'),
    ('gpt-6-luna', 'openai/gpt-6-luna', (5, 1005), (1, 1), 'frontier'),
    ('gpt-5-mini', 'openai/gpt-5-mini', (197, 389), (1, 1), 'frontier'),
    ('deepseek-v4.1-flash', 'deepseek/deepseek-v4.1-flash', (5, 1005), (1, 1), 'frontier'),
    ('gemini-3.8-flash', 'google/gemini-3.8-flash', (1005, 1005), (1, 1), 'frontier'),
    ('claude-haiku-4.5', 'anthropic/claude-haiku-4.5', (5, 1005), (1, 1), 'frontier'),
]
JEV_PRICE = (0.042, 0.0)          # Jim's battery list (run_inloop.py DEFAULT_MODELS): prompt $0.042/M, completion free


def price(slug):
    if slug == 'typesafe/jev-1.13':
        assert slug not in CAT
        return JEV_PRICE
    p = CAT[slug]['pricing']
    return float(p['prompt']) * 1e6, float(p['completion']) * 1e6


def cost(slug, vol_, out_tokens, copies=1):
    calls, toks = vol_
    pin, pout = price(slug)
    return (toks * copies * pin + calls * out_tokens * pout) / 1e6


def usd(x):
    return f"${x:,.0f}" if x >= 1 else f"${x:,.2f}"


per = {}
for label, slug, (olo, ohi), (clo, chi), grp in MODELS:
    per[label] = dict(slug=slug, price=price(slug), group=grp, out=(olo, ohi), copies=(clo, chi),
                      core1=(cost(slug, core1, olo, clo), cost(slug, core1, ohi, chi)),
                      core2=(cost(slug, core2, olo, clo), cost(slug, core2, ohi, chi)),
                      ceiling=(cost(slug, core_ceiling, olo, clo), cost(slug, core_ceiling, ohi, chi)),
                      ext=(cost(slug, (ext_calls, ext_tok), olo, clo), cost(slug, (ext_calls, ext_tok), ohi, chi)),
                      temperature='temperature' in CAT.get(slug, {}).get('supported_parameters', []))


def rng(v, jev=False):
    if abs(v[0] - v[1]) < 0.005:
        return usd(v[0])
    return f"{usd(v[0])} ({usd(v[1])})" if jev else f"{usd(v[0])} to {usd(v[1])}"


OUT_TXT = {'mistral-nemo': 'at most 8', 'llama-3.1-8b': 'at most 8', 'qwen-2.5-7b': 'at most 8',
           'gpt-5-nano': '169 to 645 (measured)', 'jev-1.13': 'none billed', 'gpt-5-mini': '197 to 389 (canary)',
           'gemini-3.8-flash': '1,005 (reasoning required)'}


def reasoning_text():
    parts = []
    for label, slug, _, _, _ in MODELS:
        rz = CAT.get(slug, {}).get('reasoning')
        if not rz or slug == 'typesafe/jev-1.13':
            continue
        if rz.get('mandatory'):
            parts.append(f"{label} requires reasoning (lowest setting: {rz['supported_efforts'][-1]})")
        elif 'supported_efforts' in rz:
            parts.append(f"{label} can switch it off (default effort {rz.get('default_effort')})")
        else:
            parts.append(f"{label} can switch it off")
    return '; '.join(parts) + '.'
rows = ["| Model | $ per million input / output | Output tokens per call | Core, ZI-C's spread | Core, twice that | Core, every run at 3,000 calls |",
        "|---|---|---|---|---|---|"]
for label, v in per.items():
    pin, pout = v['price']; jev = label == 'jev-1.13'
    ot = OUT_TXT.get(label, '5 to 1,005')
    rows.append(f"| {label} | {pin:.3f} / {pout:.3f} | {ot} | {rng(v['core1'], jev)} | {rng(v['core2'], jev)} | {rng(v['ceiling'], jev)} |")
cost_table = "\n".join(rows)
jim = [l for l, v in per.items() if v['group'] == 'jim']
jim1 = sum(per[l]['core1'][1] for l in jim); jim2 = sum(per[l]['core2'][1] for l in jim)
jim_five = ', '.join(jim)
jim_roster = (f"at the high token assumptions the five together cost about {usd(jim1)} at ZI-C's spread and "
              f"{usd(jim2)} at twice it")
ros = ["| Frontier model added to Jim's five | Total, ZI-C's spread | Total, twice that | Total at the protocol ceiling | Left of $10,000 at twice that |",
       "|---|---|---|---|---|"]
for lab, v in per.items():
    if v['group'] != 'frontier':
        continue
    rz = CAT.get(v['slug'], {}).get('reasoning') or {}
    tags = ((0, 'reasoning at the measured canary usage'), (1, 'the canary high')) if lab == 'gpt-5-mini' else \
        ((1, '1,000 reasoning tokens (reasoning required; no off setting)'),) if rz.get('mandatory') else \
        ((0, 'reasoning off'), (1, '1,000 reasoning tokens'))
    for i, tag in tags:
        t1 = jim1 + v['core1'][i]; t2 = jim2 + v['core2'][i]; t3 = sum(per[j]['ceiling'][1] for j in jim) + v['ceiling'][i]
        ros.append(f"| {lab}, {tag} | {usd(t1)} | {usd(t2)} | {usd(t3)} | {usd(BUDGET - t2)} |")
roster_table = "\n".join(ros)
dear = max((l for l, v in per.items() if v['group'] == 'frontier'), key=lambda l: per[l]['ext'][1])
ext_note = (f"The optional extensions add about {K(ext_calls)} calls and {M(ext_tok)} million input tokens per model: "
            f"at most about {usd(max(per[l]['ext'][1] for l in jim))} for each of Jim's five, and "
            f"{usd(per[dear]['ext'][0])} to {usd(per[dear]['ext'][1])} for the dearest frontier candidate ({dear}).")


def alloc(x):
    return 50 * math.ceil(1.5 * x / 50)


allocs = {l: alloc(per[l]['core2'][1]) for l in jim}
alloc_txt = (", ".join(f"{l} ${a:,}" for l, a in allocs.items()) + f", together ${sum(allocs.values()):,}. With the "
             f"reserve at a third of the grant (${RESERVE:,}), ${BUDGET - RESERVE - sum(allocs.values()):,.0f} remains for "
             f"the frontier model: it receives a provisional allocation before its screen and pilot, amended with a "
             f"recorded reason once its pilot has measured the real cost")

# ---------------------------------------------------------------- time
GROUPS = [("Jim's three open-weights models (measured 0.5 to 2 s)", 0.5, 2.0),
          ("gpt-5-nano, gpt-5-mini, claude-haiku-4.5, gpt-5.6-luna (measured 3 to 6 s)", 3.0, 6.0),
          ("qwen3.8-flash, the slowest reasoning model Jim measured (18 s)", 18.0, 18.0)]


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
       "| Red-team rounds 1 to 5 and their dispositions | Kevin, Claude | done by 29 September |",
       "| Kevin's five decisions | Kevin | made 29 September |",
       "| The roster, allocations and reserve | Kevin, with Jim | Kevin's call |",
       "| Approval of Parts A to D | Jim, John | theirs |",
       "| Model backends, metadata channel, decisions-only prompt passing (harness-a12-v1) | Jim | delivered 29 September |",
       "| Re-pin to harness-a12-v1, control runs rerun | Claude | done 29 September |",
       "| Red-team round 6 on the combined system (one review), dispositions and repairs (v10) | Kevin, Claude | done 29 to 30 September |",
       "| Red-team round 7 (two reviews), dispositions and repairs (v11) | Kevin, Claude | done 30 September |",
       "| A further red-team round on the repairs | Kevin, Claude | about a day after the reviews |",
       "| Endpoint snapshots for the chosen models; the instruction sentence; item 7 | Jim, Kevin | Jim's estimate |",
       "| Analysis hash recorded; final comparator block | Claude | under a day |",
       "| Screen, pilot and plan, per model | Kevin, Claude | hours of machine time (D1) |",
       "| Confirmatory runs and diagnostics, per model | Kevin, Claude | D1 |",
       "| Replays and analysis | Claude | under a day |",
       "| Paper | John | John's estimate |"]
calendar_table = "\n".join(cal)

no_temp = [l for l, v in per.items() if not v['temperature'] and l != 'jev-1.13']
subs = dict(DATE='2026-09-30', RETRY_PCT=f'{round(100 * RETRY)}%', REASONING=reasoning_text(), PRICE_DATE=PRICE_DATE, MAX_PROMPT_CHARS=f"{maxchars:,}",
            JEV_CHECKED=f"{jev_prompts:,}", OVER_U=f"{ls_u[0]} of {ls_u[1]:,} ({100 * ls_u[0] / ls_u[1]:.1f}%)",
            OVER_FG=f"{fg[0]} of {fg[1]} ({100 * fg[0] / fg[1]:.0f}%)", MAX_CORE_C=f"{max_core_c:,}",
            OVER_CAP=f"{over_cap[0]} of {over_cap[1]}",
            NO_TEMP=', '.join(no_temp[:-1]) + ' and ' + no_temp[-1],
            DEC_SYM=K(dec('symmetric')), DEC_ST=K(dec('steep')), DEC_LOP=K(dec('lopsided')), DEC_ZIU=K(dec('symmetric', 'ZI-U')),
            TOK_B=K(tok(('symmetric', 'B', False, 'none', 'g5'))), TOK_A=K(tok(('symmetric', 'A', False, 'none', 'g5'))),
            TOK_U=K(tok(('symmetric', 'B', True, 'none', 'g5'))), TOK_FG=K(tok(('lopsided', 'B', False, 'none', 'g1'))),
            VOLUME_TABLE=volume_table, COST_TABLE=cost_table, ROSTER_TABLE=roster_table, JIM_ROSTER=jim_roster,
            JIM_FIVE=jim_five, EXT_NOTE=ext_note, ALLOC=alloc_txt, TIME_TABLE=time_table, CALENDAR_TABLE=calendar_table)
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
