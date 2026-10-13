#!/usr/bin/env python3
"""diagnostics02.py: diagnostics.py v11 on the 0.2 driver (T5-1 draft; ac_sim02 on baseagent.markets.cda, the
production layer imported by its packaged name). Every function is diagnostics.py's, unchanged
(tests/test_t51_prep.py compares them statement by statement).

diagnostics.py v11: the two prespecified diagnostics of spec A6 (round-4 repairs; round 7: the record states whether
it is a fixture and its model directory's cohort, and the production entry point is
llm_runner.run_reversed_menu_for_model). Both are reported whatever they
show.

Reversed menu. Fifty recorded LS-B states from the planning pilot: the first 25 opportunities with an empty book and
the first 25 with both sides standing, in order of occurrence, the pilot runs taken in seed order. The input streams
must be the model's LS-B pilot runs (checked from each stream's start event) and are sorted by seed here. Each state
is asked three times: twice with the menu ascending (the second draw measures sampling variation) and once
descending, with indices read against the displayed list. The record's header binds it to the model (which must be
the model whose pilot produced the states), to each state's content and its three rendered asks, and to the code.
Every call is recorded durably (calllog.py): the state (seed, opportunity), which of the three asks, the prompt
hash, the raw reply, the parsed choice, and the
disposition: usable, unusable with its reason, or infrastructure failure after the declared retries (which stops
the diagnostic with its record kept; a restart resumes it). A state counts when all three replies are usable; a
half (empty-book or both-sides states) needs at least 10 usable states, otherwise it is reported unavailable.
Agreement in the chosen price and in the chosen consequence (trade now, stand, change nothing) is compared for
ascending-ascending and ascending-descending pairs over the usable states of the available halves. With no position
effect the descending draw is exchangeable with the second ascending draw, so the states where exactly one of the
two agrees are equally likely to be of either kind: the exact two-sided sign test on those states (McNemar) is the
test. A position effect is reported if the second agreement is lower than the first by more than 10 percentage
points and the exact test rejects at 5%. The mean paired difference is reported with a 95% interval that holds for
any distribution on [-1, 1] (Hoeffding); no normal approximation is used.

Finer grid. The spacing-1 estimate of (LLM price error minus ZI-C price error) in the lopsided world must lie on
the same side of 0 and of -5 as the confirmatory spacing-5 estimate: point-estimate agreement, not an independent
replication."""
import os, sys, math, statistics as st, hashlib
from scipy import stats
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ac_sim02 as S                                         # T5-1: the 0.2 driver (T3-1)
import baseagent.production as PRODUCTION                    # the durable call record, through the production
                                                           # layer's entry point (K9; K12 step 4)

WHICH = ('asc1', 'asc2', 'desc')


class DiagnosticHalted(Exception):
    pass


def _is_ls_b_pilot(start):
    run = start.get('run') or {}
    c = S.CFG['llm_cells']['LS-B']
    return (run.get('cell') == 'LS-B' and run.get('phase') == 'pilot' and start['world'] == c['world']
            and start['arm']['label'] == c['arm'] and start['Q'] == c['Q'] and start['grid_step'] == c['grid_step'])


def reversed_menu_states(pilot_streams, per=25, minimum=10):
    starts = [ev[0] for ev in pilot_streams]
    bad = [s['seed'] for s in starts if not _is_ls_b_pilot(s)]
    if bad:
        raise ValueError(f'streams for seeds {bad} are not LS-B pilot runs')
    if len({S.canon(s['arm'].get('model')) for s in starts}) > 1:
        raise ValueError('the pilot streams come from more than one model profile')
    empty, both = [], []
    for events in sorted(pilot_streams, key=lambda ev: ev[0]['seed']):
        start = events[0]
        for e in events:
            if e['k'] != 'opp':
                continue
            bbp, _, bap, _ = e['bk']
            if bbp is None and bap is None and len(empty) < per:
                empty.append((start, e))
            elif bbp is not None and bap is not None and len(both) < per:
                both.append((start, e))
    states = [('empty', s, e) for s, e in empty] + [('both', s, e) for s, e in both]
    return states, dict(found_empty=len(empty), found_both=len(both), minimum_usable=minimum)


def consequence(start, opp, price):
    if price is None:
        return None
    w = S.CFG['worlds'][start['world']]
    buyer = opp['a'] < len(w['values'])
    bbp, _, bap, _ = opp['bk']
    if buyer:
        if bap is not None and price >= bap:
            return 'trade now'
        return 'stand' if (bbp is None or price > bbp) else 'change nothing'
    if bbp is not None and price <= bbp:
        return 'trade now'
    return 'stand' if (bap is None or price < bap) else 'change nothing'


def _state_id(start, opp):
    return f"{start['seed']}:{opp['oid']}"


def hoeffding_interval(d, conf=0.95, lo=-1.0, hi=1.0):
    n = len(d); m = st.mean(d)
    h = (hi - lo) * math.sqrt(math.log(2 / (1 - conf)) / (2 * n))
    return max(lo, m - h), min(hi, m + h)


def run_reversed_menu(states, client, record_path, minimum=10, retries=S.CFG['llm']['infra_retries'], gate=None,
                      fixture=False, cohort=None):
    models = {S.canon(s['arm'].get('model')) for _, s, _ in states}
    if models and models != {S.canon(dict(client.profile))}:
        raise ValueError('the client is not the model whose pilot produced these states')
    items = []                                           # each state's content and its three rendered asks
    for half, start, opp in states:
        asks = [hashlib.sha256(S.state_prompt(start, opp, descending=(w == 'desc'))[0].encode()).hexdigest() for w in WHICH]
        items.append([half, _state_id(start, opp), hashlib.sha256(S.canon(opp).encode()).hexdigest(), asks])
    log = PRODUCTION.call_record(record_path, dict(kind='reversed-menu diagnostic', model=dict(client.profile),
                                        states=PRODUCTION.item_set_hash(items), n_states=len(items),
                                        fixture=bool(fixture), cohort=cohort),
                     code_files=[__file__], gate=gate)
    rows = []
    try:
        for half, start, opp in states:
            sid = _state_id(start, opp)
            calls = []
            for which in WHICH:
                text, options = S.state_prompt(start, opp, descending=(which == 'desc'))
                ps = hashlib.sha256(text.encode()).hexdigest()
                reply, attempts = log.ask(client, f'{sid}|{which}', ps, text, retries)
                if reply is None:
                    raise DiagnosticHalted(f'state {sid} ({which}) could not reach the model; the record is kept in '
                                           f'{record_path} and a restart resumes it')
                idx, why = S.classify_reply(reply, len(options))
                price = options[idx] if idx is not None else None
                calls.append(dict(which=which, ps=ps, reply=reply, index=idx, price=price, unusable=why,
                                  infrastructure_attempts=attempts, consequence=consequence(start, opp, price)))
            rows.append(dict(state=sid, half=half, calls=calls, usable=all(c['unusable'] is None for c in calls)))
    finally:
        log.close()
    out = dict(states=len(rows), record=record_path, halves={})
    use = []
    for half in ('empty', 'both'):
        u = [r for r in rows if r['half'] == half and r['usable']]
        ok = len(u) >= minimum
        out['halves'][half] = dict(selected=sum(1 for r in rows if r['half'] == half), usable=len(u),
                                   status='available' if ok else f'unavailable: fewer than {minimum} usable states')
        if ok:
            use += u
    out['usable_states_analysed'] = len(use)
    for what, key in (('price', 'price'), ('consequence', 'consequence')):
        if not use:
            out[what] = 'unavailable: no half has enough usable states'
            continue
        aa = [int(r['calls'][0][key] == r['calls'][1][key]) for r in use]
        ad = [int(r['calls'][0][key] == r['calls'][2][key]) for r in use]
        d = [x - y for x, y in zip(aa, ad)]
        b = sum(1 for x in d if x == 1); c = sum(1 for x in d if x == -1)
        p = float(stats.binomtest(b, b + c, 0.5).pvalue) if b + c else 1.0
        diff = st.mean(d)
        out[what] = dict(agreement_ascending_ascending=st.mean(aa), agreement_ascending_descending=st.mean(ad),
                         difference=diff, discordant=[b, c], exact_sign_test_p=p,
                         interval95_any_distribution=hoeffding_interval(d),
                         position_effect=(diff > 0.10 and p < 0.05))
    out['rows'] = rows
    return out


def finer_grid_agreement(d5, llm_err_g1, zic_err_g1, material=5.0):
    llm = [x for x in llm_err_g1 if x is not None]; zic = [x for x in zic_err_g1 if x is not None]
    if not llm or not zic or d5 is None:
        return dict(agree=None, note='unavailable: no defined price errors')
    d1 = st.mean(llm) - st.mean(zic)
    sgn = lambda x: (x > 0) - (x < 0)                                                   # noqa: E731
    agree = sgn(d1) == sgn(d5) and ((d1 <= -material) == (d5 <= -material))
    return dict(d_spacing_5=d5, d_spacing_1=d1, agree=agree,
                note='point-estimate agreement, not an independent replication')
