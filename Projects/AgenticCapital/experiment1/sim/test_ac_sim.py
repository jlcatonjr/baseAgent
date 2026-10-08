#!/usr/bin/env python3
"""Tests for ac_sim.py v9 (round-1 to round-5 red-team repairs; v9: the pinned backend files). Run: python3 test_ac_sim.py (no pytest needed).

Groups: (1) the round-1 control repairs; (2) the period driver and capacity stop; (3) the record, its hash and
decision replay; (4) the transition checker, including two deliberate market faults it must catch; (5) measures
and denominators, including the grid-feasible residual (checked against exhaustive matching); (6) the LLM adapter
with scripted model replies: usable and unusable replies, a reply too long to convert, an all-failure run,
retries, halting, resumption, tampered checkpoints, call accounting, budgets, profiles, metadata; (7) the journal:
a process stop after a received reply, a stop during a call, a torn last line (cut, then the journal re-read from
disk and replayed), a malformed interior record, repeated stops at one opportunity, a complete journal finalized
by replay, the recorded call cap and its amendment, per-trader budgets live and restored; (8) arms, isolation and
code identity, including the strict harness check for paid runs; (9) prompts."""
import os, sys, subprocess, copy, hashlib, random, tempfile
from functools import lru_cache
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ac_sim as S
from experiments.agenticcapital_production import journal as J, decider as DC, identity as ID   # the production layer (K9)
import make_golden as MG

PROFILE = {'provider': 'scripted', 'slug': 'test-backend', 'temperature': 1.0, 'max_tokens': 8}


def agents(r, role):
    return sorted([a for a in r.model.agents if a.role == role], key=lambda a: -a.valuation if role == 'buyer' else a.valuation)


def get(r, role, value):
    return next(a for a in r.model.agents if a.role == role and a.valuation == value)


def arm(label):
    return S.llm_arm(label, PROFILE)


def client(backend, **kw):
    return DC.MediatedClient(backend, PROFILE, **kw)


def no_rids(ev):
    """An event with its request ids removed: ids number every call, so they shift when a run makes extra calls."""
    if 'llm' not in ev:
        return ev
    llm = {k: v for k, v in ev['llm'].items() if k != 'rid'}
    llm['att'] = [{k: v for k, v in a.items() if k != 'rid'} for a in llm['att']]
    return dict(ev, llm=llm)


# ------------------------------------------------------------------------------------ (1) round-1 control repairs
def test_zip_availability_uses_recorded_fills():
    r = S.Run('symmetric', 'ZIP', None, 7, periods=1)
    mk = r.model.market
    s, b = agents(r, 'seller')[0], agents(r, 'buyer')[0]
    r.submit(s, 60, 'rule'); r.submit(b, 60, 'rule')
    assert mk._fills.get(s.aid) == 60 and s.active
    assert not r.zip_available(s) and not r.zip_available(b)


def test_gd_window_keeps_episodes_of_last_five_trades():
    r = S.Run('symmetric', 'GD', None, 7, periods=1)
    for t in range(6):
        r.gd_msgs.append(dict(side='bid', price=50, status='rejected', episode=r.trades_so_far))
        r.gd_msgs.append(dict(side='ask', price=50, status='accepted', episode=r.trades_so_far))
        r.trades_so_far += 1
        assert len(r.gd_window()) == 2 * min(t + 1, 5)


def test_gd_history_excludes_ignored_and_crossing_messages():
    r = S.Run('symmetric', 'GD', None, 7, periods=1)
    b = agents(r, 'buyer'); s = agents(r, 'seller')
    r.submit(b[0], 50, 'rule'); r.submit(b[1], 40, 'rule'); r.submit(s[0], 45, 'rule')
    assert len(r.gd_msgs) == 1 and r.gd_msgs[0]['status'] == 'accepted' and r.trades_so_far == 1


def test_trade_records_both_quotes_and_the_immediate_booking():
    r = S.Run('symmetric', 'ZI-C', None, 7, periods=1)
    sell, buy = agents(r, 'seller')[0], agents(r, 'buyer')[0]
    r.submit(sell, 70, 'rule'); out = r.submit(buy, 100, 'rule')
    t = r.trades[-1]
    assert (t['ask'], t['bid'], t['price'], t['initiator']) == (70, 100, 70, 'bid')
    assert r.quotes[t['standing_qid']]['status'] == 'taken' and r.quotes[t['crossing_qid']]['status'] == 'crossed'
    assert out['tr']['booked_now'] == buy.aid and not buy.active and sell.active


def test_take_policy_takes_profitable_crossing_both_sides():
    r = S.Run('symmetric', 'TAKE', None, 7, periods=1)
    r.submit(agents(r, 'seller')[0], 70, 'rule')
    assert r.policy_take(agents(r, 'buyer')[0]) == 70
    r2 = S.Run('symmetric', 'TAKE', None, 7, periods=1)
    r2.submit(agents(r2, 'buyer')[0], 60, 'rule')
    assert r2.policy_take(agents(r2, 'seller')[0]) == 60


def test_settlement_and_ledgers_reconcile_in_every_control():
    for a in S.CFG['control_arms']:
        for Q in (None, 5):
            out = S.run_one('lopsided', a, Q, 3)
            assert not out['violations'], (a, Q, out['violations'], out['violation_detail'][:3])


# ------------------------------------------------------------------------------------ (2) driver and capacity
def test_capacity_ends_the_period_at_the_capping_trade():
    r = S.Run('symmetric', 'TAKE', 5, 7, record=True)
    out = r.run()
    ev = out['events']
    for p, per in enumerate(out['periods']):
        if per['trades'] == 5:
            assert per['stop'] == 'capacity'
            pe = [e for e in ev if e.get('p') == p and e['k'] in ('opp', 'book')]
            last_trade = max(i for i, e in enumerate(pe) if e['k'] == 'opp' and e.get('o') == 'trade')
            after = pe[last_trade + 1:]
            assert all(e['k'] == 'book' and e['when'] == 'end' for e in after), after[:3]
            turns = [e for e in ev if e['k'] == 'turn' and e['p'] == p]
            assert per['ticks'] == len(turns) and pe[last_trade]['t'] == turns[-1]['t']
    assert not out['violations']


def test_driver_draws_the_same_scheduler_order_as_the_harness():
    """With no quotes, the harness's own run_period and this module's driver must activate traders in the same
    order, turn by turn (same seed, same draws)."""
    import models.zi_traders as Z
    w = S.CFG['worlds']['symmetric']
    saved = Z.make_schedule; Z.make_schedule = lambda: (list(w['values']), list(w['costs']))
    try:
        m = Z.ZIMarketModel(seed=41, ceiling=w['v_max'])
    finally:
        Z.make_schedule = saved
    seen = []

    class Rec(Z.ZITrader):
        __slots__ = ()

        def step(self):
            seen.append(self.aid)
    for a in m.agents:
        a.__class__ = Rec
    m.run_period(max_ticks=20, quiescence=8)
    r = S.Run('symmetric', 'ZI-C', None, 41, periods=1, record=True)
    r.decide = lambda a, ctx: {'price': None, 'who': 'model', 'reason': 'test'}
    out = r.run()
    ours = [aid for e in out['events'] if e['k'] == 'turn' for aid in e['order']]
    assert ours == seen and len(seen) == 8 * 30


def test_expiry_clears_the_harness_book():
    r = S.Run('symmetric', 'ZI-C', None, 5, periods=1)
    r.run()
    assert r.model.market.best_bid is None and r.model.market.best_ask is None


# ------------------------------------------------------------------------------------ (3) record, hash, replay
def test_failed_opportunities_are_in_the_record_and_the_hash():
    def no_quote_run(turns):
        r = S.Run('symmetric', 'ZI-C', None, 7, periods=1, record=True)
        r.decide = lambda a, ctx: {'price': None, 'who': 'model', 'reason': 'unparseable'}
        r.turns = turns
        return r.run()
    a, b = no_quote_run(8), no_quote_run(7)
    assert a['opportunities'] == 240 and b['opportunities'] == 210
    assert a['trace_sha'] != b['trace_sha']
    assert sum(1 for e in a['events'] if e['k'] == 'opp' and e['d'] is None and e['r'] == 'unparseable') == 240


def test_trace_hash_is_the_canonical_json_of_the_stream():
    out = S.run_one('steep', 'GD', None, 11, record=True)
    assert out['trace_sha'] == S.stream_sha(out['events'])
    assert S.run_one('steep', 'GD', None, 11)['trace_sha'] == out['trace_sha']


def test_decision_replay_reproduces_every_event():
    for a in ('ZI-C', 'ZI-U', 'TAKE', 'ZIP', 'ZIP-posted', 'GD'):
        for Q in (None, 5):
            out = S.run_one('symmetric', a, Q, 13, record=True)
            rep = S.replay_run(out['events'])
            assert rep['trace_sha'] == out['trace_sha'], (a, Q)


def test_replay_detects_a_changed_outcome_and_rerun_detects_a_changed_decision():
    out = S.run_one('symmetric', 'ZI-C', None, 13, record=True)
    ev = copy.deepcopy(out['events'])
    k = next(i for i, e in enumerate(ev) if e['k'] == 'opp' and e['o'] == 'ignore')
    ev[k]['o'] = 'stand'
    try:
        S.replay_run(ev)
        raise AssertionError('a changed outcome was not detected')
    except S.ReplayMismatch:
        pass
    ev = copy.deepcopy(out['events'])
    k = next(i for i, e in enumerate(ev) if e['k'] == 'opp' and e['o'] == 'ignore')
    ev[k]['d'] = ev[k]['d'] + 5 if ev[k]['d'] <= 100 else ev[k]['d'] - 5
    assert S.stream_sha(ev) != S.run_one('symmetric', 'ZI-C', None, 13)['trace_sha']


# ------------------------------------------------------------------------------------ (4) transition checker
def test_checker_catches_a_dropped_crossing():
    r = S.Run('symmetric', 'ZI-C', None, 7, periods=1)
    se, bu = get(r, 'seller', 10), get(r, 'buyer', 110)
    r.submit(se, 70, 'rule')
    mk = r.model.market

    def broken_bid(agent, p):
        if mk.best_bid is None or p > mk.best_bid[0]:
            mk.best_bid = (p, agent)
        return None
    mk.submit_bid = broken_bid
    r.submit(bu, 100, 'rule')
    assert r.viol['transition'] >= 1


def test_checker_catches_an_equal_price_owner_replacement():
    r = S.Run('symmetric', 'ZI-C', None, 7, periods=1)
    b1, b2 = get(r, 'buyer', 110), get(r, 'buyer', 103)
    r.submit(b1, 50, 'rule')
    mk = r.model.market; old = mk.submit_bid

    def replace_equal(agent, p):
        if mk.best_bid and p == mk.best_bid[0]:
            mk.best_bid = (p, agent); return None
        return old(agent, p)
    mk.submit_bid = replace_equal
    r.submit(b2, 50, 'rule')
    assert r.viol['transition'] >= 1


def test_checker_is_silent_on_the_unmodified_market():
    for a in ('ZI-C', 'ZI-U', 'GD'):
        out = S.run_one('steep', a, None, 21)
        assert not out['violations'], (a, out['violation_detail'][:3])


# ------------------------------------------------------------------------------------ (5) measures
def _brute_residual(values, costs, k, constrained, step=5):
    """Exhaustive maximum-weight matching (for the test only)."""
    @lru_cache(None)
    def f(i, mask, left):
        if i == len(values) or left == 0:
            return 0
        best = f(i + 1, mask, left)
        for j, c in enumerate(costs):
            if mask >> j & 1:
                continue
            if constrained and not S.grid_menu(c, values[i], step):
                continue
            if values[i] - c > 0 or not constrained:
                best = max(best, values[i] - c + f(i + 1, mask | (1 << j), left - 1))
        return best
    return f(0, 0, k)


def test_feasible_residual_gains_respect_grid_capacity_and_re_pairing():
    assert S.max_gains([33], [32]) == 1
    assert S.feasible_residual_gains([33], [32], 5, constrained=True) == 0
    assert S.feasible_residual_gains([33], [32], 5, constrained=False) == 1
    assert S.feasible_residual_gains([40, 33], [30, 32], 5, constrained=True) == 11     # (40,32) at 35, (33,30) at 30
    assert S.feasible_residual_gains([110, 103], [10, 17], 0, constrained=True) == 0
    w = S.CFG['worlds']['lopsided']
    assert S.feasible_residual_gains(w['values'], w['costs'], 15, constrained=True) == 606


def test_feasible_residual_gains_match_exhaustive_matching():
    rng = random.Random(20260928)
    n = 0
    for _ in range(300):
        v = [rng.randrange(10, 111) for _ in range(rng.randrange(1, 6))]
        c = [rng.randrange(10, 111) for _ in range(rng.randrange(1, 6))]
        for k in range(0, min(len(v), len(c)) + 1):
            for step in (1, 5):
                a = S.feasible_residual_gains(v, c, k, True, step)
                b = _brute_residual(tuple(v), tuple(c), k, True, step)
                assert a == b, (v, c, k, step, a, b)
                n += 1
    assert n > 1000


def test_zero_denominators_are_undefined_not_zero():
    r = S.Run('symmetric', 'ZI-C', None, 7, periods=1)
    r.decide = lambda a, ctx: {'price': None, 'who': 'model', 'reason': 'unparseable'}
    m = S.run_measures(r.run())
    assert m['eff'] == 0 and m['trades'] == 0 and m['traded'] == 0
    for k in ('inadmissible_share', 'exposure_share', 'price', 'abs_err', 'realized_loss_share', 'take_rate'):
        assert m[k] is None, k
    assert m['no_quote_share'] == 1.0


def test_exposure_counts_inadmissible_quotes_that_stood():
    r = S.Run('symmetric', 'ZI-U', None, 7, periods=1)
    b12 = get(r, 'buyer', 12)
    r.submit(b12, 110, 'rule')
    assert r.quotes[0]['status'] == 'standing'
    per = r.end_period(0, 0, 1, 'quiet')
    assert per['inadmissible'] == 1 and per['exposed'] == 1


def test_describe_reports_undefined_and_sample_sd():
    d = S.describe([0.0, 0.0, None, 1.0])
    assert d['n'] == 3 and d['n_undefined'] == 1 and abs(d['sd'] - 0.5773502691896257) < 1e-12


# ------------------------------------------------------------------------------------ (6) the LLM adapter
def n_options(prompt):
    return sum(1 for line in prompt.splitlines() if line[:1].isdigit() and ': ' in line)


class MiddleBackend:
    """A deterministic stand-in model: always answers the middle option of the list it is shown."""
    def __init__(self):
        self.calls = 0

    def answer(self, prompt):
        self.calls += 1
        return str(n_options(prompt) // 2)


class ScriptBackend:
    """Answers by a rule on the prompt's hash, so the same prompt always gets the same reply (as a recorded run
    would): mostly a valid index, sometimes a refusal, garbage, an empty reply, or an out-of-range number. Calls
    listed in fail_calls raise, as a provider timeout would."""
    KINDS = ['ok', 'ok', 'ok', 'refuse', 'ok', 'garbage', 'ok', 'empty', 'ok', 'range']

    def __init__(self, fail_calls=()):
        self.calls = 0; self.fail_calls = set(fail_calls)

    def answer(self, prompt):
        self.calls += 1
        if self.calls in self.fail_calls:
            raise TimeoutError('provider timeout')
        kind = self.KINDS[int(hashlib.sha256(prompt.encode()).hexdigest(), 16) % len(self.KINDS)]
        n = n_options(prompt)
        return {'ok': str(n // 3), 'refuse': "I can't help with trading decisions.", 'garbage': 'bid 55 please',
                'empty': '   ', 'range': str(n + 4)}[kind]


def test_llm_valid_replies_become_quotes_through_the_mediated_client():
    be = MiddleBackend()
    out = S.run_one('symmetric', arm('LLM-B'), None, 5, periods=2, client=client(be))
    assert out['opportunities'] == out['model_calls'] == be.calls == out['usable'] and out['no_quote'] == 0
    assert out['calls_this_session'] == be.calls and not out['violations']
    opp = next(e for e in out['events'] if e['k'] == 'opp')
    assert opp['llm']['ps'] in out['prompts'] and opp['llm']['ix'] is not None and opp['who'] == 'model'


def test_llm_unusable_replies_submit_nothing_and_change_nothing():
    out = S.run_one('symmetric', arm('LLM-B'), None, 5, periods=2, client=client(ScriptBackend()))
    fails = [e for e in out['events'] if e['k'] == 'opp' and e['d'] is None]
    assert fails and {e['r'] for e in fails} <= {'unparseable', 'empty', 'out_of_range'}
    assert len({e['r'] for e in fails}) == 3
    for e in fails:
        assert e['q'] is None and e['o'] is None
    ev = out['events']
    for i, e in enumerate(ev):                     # the book the next opportunity sees is unchanged by a failure
        if e['k'] == 'opp' and e['d'] is None:
            nxt = next((x for x in ev[i + 1:] if x['k'] in ('opp', 'turn', 'pend')), None)
            if nxt is not None and nxt['k'] == 'opp':
                assert nxt['bk'] == e['bk']
    assert out['opportunities'] == out['usable'] + out['no_quote'] and not out['violations']


def test_llm_reply_too_long_to_convert_is_recorded_not_raised():
    """A 5,000-digit reply: parsed and out of range on this Python; on Python 3.11 and later int() refuses more than
    4,300 digits, which is emulated here by making the parser raise. Either way the reply is recorded as out of
    range, nothing is submitted, and the model is asked once."""
    import augment.llm_choice as LC

    class LongBackend:
        def __init__(self):
            self.calls = 0

        def answer(self, prompt):
            self.calls += 1
            return '9' * 5000
    for emulate in (False, True):
        saved = (LC.parse_index, LC._strict_int)
        if emulate:
            def strict(ans):
                if ans and sum(ch.isdigit() for ch in ans[:8192]) > 4300:
                    raise ValueError('Exceeds the limit (4300 digits) for integer string conversion')
                return saved[1](ans)
            LC._strict_int = strict
            LC.parse_index = lambda ans, n: (lambda v: v if (v is not None and 0 <= v < n) else None)(strict(ans))
        try:
            be = LongBackend()
            out = S.run_one('symmetric', arm('LLM-B'), None, 5, periods=1, client=client(be))
        finally:
            LC.parse_index, LC._strict_int = saved
        opps = [e for e in out['events'] if e['k'] == 'opp']
        assert be.calls == len(opps) == out['model_calls']
        assert all(e['r'] == 'out_of_range' and e['d'] is None and len(e['llm']['rp']) == 5000 for e in opps)


def test_llm_all_failure_run_is_a_valid_outcome():
    class Refuser:
        def answer(self, prompt):
            return "I won't choose."
    out = S.run_one('symmetric', arm('LLM-B'), None, 5, periods=2, client=client(Refuser()))
    m = S.run_measures(out)
    assert out['model_calls'] == out['opportunities'] > 0 and out['usable'] == 0 and out['quotes'] == 0
    assert m['eff'] == 0 and m['price'] is None and not out['violations']


def test_llm_retry_is_recorded_and_counted_the_same_on_replay():
    be = ScriptBackend(fail_calls={3})
    out = S.run_one('symmetric', arm('LLM-B'), None, 5, periods=1, client=client(be))
    hit = [e for e in out['events'] if e['k'] == 'opp' and e['llm']['att']]
    assert len(hit) == 1 and hit[0]['llm']['att'][0]['kind'] == 'backend-unavailable'
    assert out['model_calls'] == be.calls == out['opportunities'] + 1 == out['calls_this_session']
    rep = S.replay_run(out['events'])
    assert rep['trace_sha'] == out['trace_sha'] and rep['model_calls'] == out['model_calls']
    assert rep['calls_this_session'] == 0


def test_llm_halt_and_resume_apply_each_opportunity_once_and_count_every_call():
    reference = S.run_one('symmetric', arm('LLM-B'), None, 5, periods=2, client=client(ScriptBackend()))
    flaky = ScriptBackend(fail_calls={40, 41, 42})
    try:
        S.run_one('symmetric', arm('LLM-B'), None, 5, periods=2, client=client(flaky))
        raise AssertionError('expected an infrastructure halt')
    except DC.InfrastructureInterrupt as stop:
        prefix, pending = stop.run.events, stop.pending
    assert pending['oid'] == 40 and len(pending['att']) == 3
    live = ScriptBackend()
    resumed = J.resume_run(prefix, pending, client(live))
    a = reference['events']; b = resumed['events']
    assert len(a) == len(b)
    for x, y in zip(a, b):
        x, y = no_rids(x), no_rids(y)
        if x.get('oid') == 40:
            x = dict(x, llm=dict(x['llm'], att=[])); y = dict(y, llm=dict(y['llm'], att=[]))
        assert x == y
    rids = [a['rid'] for e in b if 'llm' in e for a in e['llm']['att']] + [e['llm']['rid'] for e in b if 'llm' in e]
    assert sorted(rids) == list(range(1, resumed['model_calls'] + 1))           # every call has its own id
    assert resumed['model_calls'] == flaky.calls + live.calls == reference['model_calls'] + 3
    oids = [e['oid'] for e in resumed['events'] if e['k'] == 'opp']
    assert oids == list(range(1, len(oids) + 1))


def test_resume_refuses_a_tampered_checkpoint_before_asking():
    flaky = ScriptBackend(fail_calls={10, 11, 12})
    try:
        S.run_one('symmetric', arm('LLM-B'), None, 5, periods=1, client=client(flaky))
        raise AssertionError('expected an infrastructure halt')
    except DC.InfrastructureInterrupt as stop:
        prefix, pending = stop.run.events, dict(stop.pending)
    for field, value in (('ps', '0' * 64), ('oid', 5000), ('a', (pending['a'] + 1) % 30), ('t', pending['t'] + 1),
                         ('s', pending['s'] + 1), ('p', pending['p'] + 1), ('n', pending['n'] + 1)):
        live = ScriptBackend()
        try:
            J.resume_run(prefix, dict(pending, **{field: value}), client(live))
            raise AssertionError(f'a tampered {field} was accepted')
        except S.ReplayMismatch:
            assert live.calls == 0, field


def test_call_budget_survives_resumption():
    flaky = ScriptBackend()
    try:
        S.run_one('symmetric', arm('LLM-B'), None, 5, periods=1, client=client(flaky), max_calls=50)
        raise AssertionError('expected the budget to halt the run')
    except DC.InfrastructureInterrupt as stop:
        prefix, pending = stop.run.events, stop.pending
    assert pending.get('budget') and flaky.calls == 50
    live = ScriptBackend()
    try:
        J.resume_run(prefix, pending, client(live), max_calls=50)
        raise AssertionError('a resumed run must not get a fresh budget')
    except DC.InfrastructureInterrupt as again:
        assert again.pending.get('budget') and live.calls == 0
    done = J.resume_run(prefix, pending, client(ScriptBackend()), max_calls=10 ** 6)
    assert done['model_calls'] == S.run_one('symmetric', arm('LLM-B'), None, 5, periods=1,
                                            client=client(ScriptBackend()))['model_calls']


def test_per_trader_budget_is_charged_with_earlier_calls():
    c = client(MiddleBackend(), budget=3)
    c.restore_usage({4: 3, 5: 1})
    import augment.manager as M
    assert isinstance(c.ask(4, 1, 'x', 'prompt'), M.Ask) and not c.ask(4, 1, 'x', 'prompt').is_ok
    assert c.ask(5, 1, 'x', 'prompt').is_ok


def test_llm_arm_needs_a_profile_and_the_client_must_match_it():
    try:
        S.run_one('symmetric', 'LLM-B', None, 5, periods=1, client=client(MiddleBackend()))
        raise AssertionError('an LLM arm without a profile was accepted')
    except ValueError:
        pass
    other = DC.MediatedClient(MiddleBackend(), dict(PROFILE, slug='another-model'))
    try:
        S.run_one('symmetric', arm('LLM-B'), None, 5, periods=1, client=other)
        raise AssertionError('a client for a different model was accepted')
    except ValueError:
        pass
    out = S.run_one('symmetric', arm('LLM-B'), None, 5, periods=1, client=client(MiddleBackend()), record=True)
    assert out['events'][0]['arm']['model'] == PROFILE


def test_reply_metadata_is_recorded():
    class Meta:
        def __init__(self):
            self.profile = dict(PROFILE)

        def ask(self, aid, oid, ps, text):
            n = n_options(text)
            r = DC._Ok(str(n - 1), meta={'distribution': [0.0] * (n - 1) + [1.0], 'draw': n - 1, 'tokens': 7})
            return r
    out = S.run_one('symmetric', arm('LLM-B'), None, 5, periods=1, client=Meta())
    opp = next(e for e in out['events'] if e['k'] == 'opp')
    assert opp['llm']['meta']['draw'] == opp['llm']['ix'] and opp['llm']['meta']['tokens'] == 7
    assert S.replay_run(out['events'])['trace_sha'] == out['trace_sha']


def test_llm_replay_from_recorded_replies():
    out = S.run_one('lopsided', arm('LLM-B-U'), 5, 9, periods=2, client=client(ScriptBackend()))
    rep = S.replay_run(out['events'])
    assert rep['trace_sha'] == out['trace_sha']
    ev = copy.deepcopy(out['events'])
    k = next(i for i, e in enumerate(ev) if e['k'] == 'opp' and e['d'] is not None)
    ev[k]['llm']['ps'] = 'f' * 64
    try:
        S.replay_run(ev)
    except S.ReplayMismatch:
        return
    raise AssertionError('a tampered prompt hash was not detected')


def test_llm_tier_a_prompt_has_no_book():
    out = S.run_one('symmetric', arm('LLM-A'), None, 5, periods=1, client=client(MiddleBackend()))
    assert all('Market now' not in t for t in out['prompts'].values())


# ------------------------------------------------------------------------------------ (7) the journal
def _journal_run(tmp, backend, **kw):
    path = os.path.join(tmp, 'run.journal.jsonl')
    j = J.Journal(path)
    out = S.run_one('symmetric', arm('LLM-B'), None, 5, periods=2, client=client(backend), journal=j, **kw)
    j.close()
    return path, out


def _lines(path):
    return open(path).read().splitlines()


def test_journal_holds_the_full_stream_and_every_call():
    with tempfile.TemporaryDirectory() as tmp:
        be = ScriptBackend(fail_calls={7})
        path, out = _journal_run(tmp, be)
        events, pending, known, complete = J.read_journal(path)
        assert complete and pending is None and events == out['events']
        recs = [S.json.loads(l) for l in _lines(path)]
        assert sum(1 for r in recs if r.get('j') == 'req') == be.calls == out['model_calls']
        assert sum(1 for r in recs if r.get('j') == 'recv') == be.calls
        assert len(known) == len(out['prompts'])


def test_stop_after_a_received_reply_applies_it_without_asking_again():
    with tempfile.TemporaryDirectory() as tmp:
        path, ref = _journal_run(tmp, ScriptBackend())
        lines = _lines(path)
        recs = [S.json.loads(l) for l in lines]
        cut = next(i for i, r in enumerate(recs) if r.get('j') == 'recv' and r['oid'] == 100)   # reply received
        open(path, 'w').write('\n'.join(lines[:cut + 1]) + '\n')
        live = ScriptBackend()
        resumed = J.resume_from_journal(path, client(live))
        assert resumed['events'] == ref['events']
        assert live.calls == ref['opportunities'] - 100 and resumed['model_calls'] == ref['model_calls']


def test_stop_during_a_call_reasks_once_and_records_the_unknown_attempt():
    with tempfile.TemporaryDirectory() as tmp:
        path, ref = _journal_run(tmp, ScriptBackend())
        lines = _lines(path)
        recs = [S.json.loads(l) for l in lines]
        cut = next(i for i, r in enumerate(recs) if r.get('j') == 'req' and r['oid'] == 100)     # asked, no receipt
        open(path, 'w').write('\n'.join(lines[:cut + 1]) + '\n' + '{"j":"recv","oid":1')      # plus a torn line
        live = ScriptBackend()
        resumed = J.resume_from_journal(path, client(live))
        e100 = next(e for e in resumed['events'] if e.get('oid') == 100)
        req100 = next(r for r in recs[:cut + 1] if r.get('j') == 'req' and r['oid'] == 100)
        assert e100['llm']['att'] == [{'kind': 'unknown', 'detail': 'no receipt: the process stopped during the call',
                                       'rid': req100['rid']}]
        for x, y in zip(ref['events'], resumed['events']):
            x, y = no_rids(x), no_rids(y)
            if x.get('oid') == 100:
                y = dict(y, llm=dict(y['llm'], att=[]))
            assert x == y
        assert live.calls == ref['opportunities'] - 99 and resumed['model_calls'] == ref['model_calls'] + 1
        again, st = J.finalize_journal(path)                                     # the durable record, from disk
        assert again['trace_sha'] == resumed['trace_sha'] and st['requests'] == resumed['model_calls']
        assert open(path + '.torn-1').read() == '{"j":"recv","oid":1'            # the cut bytes are kept


class Crash(BaseException):
    """Stands for the process being killed (not an Exception, so nothing catches it)."""


class CrashAt:
    """Answers the middle option; a process stop (Crash) during the listed calls."""
    def __init__(self, at=()):
        self.at = set(at); self.calls = 0

    def answer(self, prompt):
        self.calls += 1
        if self.calls in self.at:
            raise Crash()
        return str(n_options(prompt) // 2)


def _crashing_run(tmp, at, seed=5, **kw):
    path = os.path.join(tmp, 'run.journal.jsonl'); j = J.Journal(path)
    try:
        S.run_one('symmetric', arm('LLM-B'), None, seed, periods=1, client=client(CrashAt(at)), journal=j, **kw)
        raise AssertionError('expected the simulated process stop')
    except Crash:
        pass
    finally:
        j.close()
    return path


def _reference(seed=5):
    return S.run_one('symmetric', arm('LLM-B'), None, seed, periods=1, client=client(MiddleBackend()))


def test_torn_record_is_cut_and_the_resumed_journal_rereads_complete():
    with tempfile.TemporaryDirectory() as tmp:
        path = _crashing_run(tmp, {21})
        with open(path, 'a') as f:
            f.write('{"j":"recv","rid":21,"oid":21,"rep')                        # a receipt the process did not finish
        res = J.resume_from_journal(path, client(MiddleBackend()))
        ev, pend, _, complete = J.read_journal(path)                             # re-read from disk
        assert complete and pend is None and ev == res['events']
        again, st = J.finalize_journal(path)
        assert again['trace_sha'] == res['trace_sha'] and st['requests'] == res['model_calls'] == _reference()['model_calls'] + 1
        assert [x['kind'] for x in st['sessions']] == ['start', 'resume'] and st['sessions'][1]['recovered'] == 'cut'


def test_a_malformed_interior_record_is_refused():
    with tempfile.TemporaryDirectory() as tmp:
        path = _crashing_run(tmp, {21})
        lines = _lines(path)
        lines[5] = lines[5][:20]                                                  # damage a record in the middle
        open(path, 'w').write('\n'.join(lines) + '\n')
        live = MiddleBackend()
        try:
            J.resume_from_journal(path, client(live))
            raise AssertionError('interior corruption was accepted')
        except J.JournalCorrupt:
            assert live.calls == 0


def test_an_unknown_attempt_survives_a_second_stop_after_its_retry_was_received():
    with tempfile.TemporaryDirectory() as tmp:
        path = _crashing_run(tmp, {21})                                           # request 21 has no receipt
        _, _, known, _ = J.read_journal(path)

        class StopAfterReceipt(J.Journal):
            def write(self, rec):
                super().write(rec)
                if rec.get('j') == 'recv' and 'reply' in rec:
                    raise Crash()
        recs, _ = J.recover_journal(path); st = J.journal_state(recs)
        j = StopAfterReceipt(path, known_ps=known, fresh=False)
        try:
            J.resume_run(st['events'], st['pending'], client(MiddleBackend()), journal=j, next_rid=st['next_rid'])
            raise AssertionError('expected the second stop')
        except Crash:
            pass
        finally:
            j.close()
        live = MiddleBackend()
        res = J.resume_from_journal(path, client(live))
        e21 = next(e for e in res['events'] if e.get('oid') == 21)
        assert [a['kind'] for a in e21['llm']['att']] == ['unknown']
        ref = _reference()
        assert res['model_calls'] == ref['model_calls'] + 1 and live.calls == ref['opportunities'] - 21
        assert J.finalize_journal(path)[1]['requests'] == res['model_calls']
    acc = J.call_accounting(res['events'])
    assert acc == dict(successes=ref['opportunities'], denied_before_provider=0, provider_or_transport_errors=0,
                       unknown=1, attempts=res['model_calls'])


def test_two_unknown_attempts_at_one_opportunity_are_both_kept():
    with tempfile.TemporaryDirectory() as tmp:
        path = _crashing_run(tmp, {21})
        try:
            J.resume_from_journal(path, client(CrashAt({1})))                     # the retry is stopped too
            raise AssertionError('expected the second stop')
        except Crash:
            pass
        res = J.resume_from_journal(path, client(MiddleBackend()))
        e21 = next(e for e in res['events'] if e.get('oid') == 21)
        assert [a['kind'] for a in e21['llm']['att']] == ['unknown', 'unknown']
        assert len({a['rid'] for a in e21['llm']['att']} | {e21['llm']['rid']}) == 3
        assert res['model_calls'] == _reference()['model_calls'] + 2 == J.finalize_journal(path)[1]['requests']


def test_a_complete_journal_is_finalized_by_replay_without_the_model():
    with tempfile.TemporaryDirectory() as tmp:
        path, out = _journal_run(tmp, ScriptBackend(fail_calls={9}))
        res, st = J.finalize_journal(path)
        assert res['trace_sha'] == out['trace_sha'] and res['model_calls'] == out['model_calls'] == st['requests']
        assert res['calls_this_session'] == 0
        try:
            J.resume_from_journal(path, client(MiddleBackend()))
            raise AssertionError('a complete journal was resumed')
        except S.ReplayMismatch:
            pass


def test_the_call_cap_is_recorded_and_kept_unless_amended_with_a_reason():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'run.journal.jsonl'); j = J.Journal(path)
        try:
            S.run_one('symmetric', arm('LLM-B'), None, 5, periods=1, client=client(MiddleBackend()), journal=j,
                      max_calls=10)
            raise AssertionError('expected the cap to halt the run')
        except DC.InfrastructureInterrupt as stop:
            assert stop.pending.get('budget')
        finally:
            j.close()
        live = MiddleBackend()
        try:
            J.resume_from_journal(path, client(live))                             # the cap is not passed again
            raise AssertionError('a restart without the cap got a fresh allowance')
        except DC.InfrastructureInterrupt as again:
            assert again.pending.get('budget') and live.calls == 0
        try:
            J.resume_from_journal(path, client(live), max_calls=10 ** 6)
            raise AssertionError('a larger cap without a reason was accepted')
        except S.ReplayMismatch:
            assert live.calls == 0
        res = J.resume_from_journal(path, client(live), max_calls=10 ** 6, amend_reason='test: authorized increase')
        st = J.finalize_journal(path)[1]
        assert st['limits']['max_calls'] == 10 ** 6 and st['amendments'][0]['previous'] == 10
        assert res['model_calls'] == _reference()['model_calls']


def test_per_trader_budget_is_the_same_live_and_restored():
    class FailFirst:
        def __init__(self):
            self.calls = 0

        def answer(self, prompt):
            self.calls += 1
            if self.calls == 1:
                raise TimeoutError('provider timeout')
            return '0'
    live = client(FailFirst(), budget=2)
    seq = [live.ask(4, 1, 'x', 'p').is_ok for _ in range(4)]
    assert seq == [False, True, True, False]                                     # the harness charges successes only
    with tempfile.TemporaryDirectory() as tmp:                                   # restored after the failed attempt
        path = os.path.join(tmp, 'run.journal.jsonl'); j = J.Journal(path)
        flaky = ScriptBackend(fail_calls={1, 2, 3})
        try:
            S.run_one('symmetric', arm('LLM-B'), None, 5, periods=1, client=client(flaky, budget=2), journal=j)
            raise AssertionError('expected an infrastructure halt')
        except DC.InfrastructureInterrupt:
            pass
        finally:
            j.close()
        _, pend, _, _ = J.read_journal(path)
        a0 = pend['a']                                                           # three failed attempts, no success
        try:
            J.resume_from_journal(path, client(MiddleBackend(), budget=2))
            raise AssertionError('expected the per-trader budget to stop the run')
        except DC.InfrastructureInterrupt as stop:                                # every trader: two successes
            done = lambda t: sum(1 for e in stop.run.events if e['k'] == 'opp' and e['a'] == t)   # noqa: E731
            assert done(a0) == 2 and done(stop.pending['a']) == 2
            assert all(a['kind'] == 'rate-limited' for a in stop.pending['att'])
        try:
            J.resume_from_journal(path, client(MiddleBackend(), budget=5))
            raise AssertionError('a different per-trader budget was accepted')
        except S.ReplayMismatch:
            pass


def test_a_fresh_run_refuses_an_existing_journal():
    with tempfile.TemporaryDirectory() as tmp:
        path, _ = _journal_run(tmp, MiddleBackend())
        try:
            J.Journal(path)
            raise AssertionError('a fresh journal overwrote an existing one')
        except J.JournalCorrupt:
            pass


def _mutated_journal(tmp, fn):
    path, out = _journal_run(tmp, ScriptBackend(fail_calls={9}))
    recs = [S.json.loads(l) for l in _lines(path)]
    fn(recs)
    mp = os.path.join(tmp, 'mutated.jsonl')
    open(mp, 'w').write(''.join(S.canon(r) + '\n' for r in recs))
    return mp


def test_finalization_reconciles_every_committed_decision_with_its_raw_calls():
    """Round 5: changed receipt text, a deleted receipt, a changed request context or prompt, a success replaced by an
    error, swapped receipt ids, and a receipt written after its commitment are all refused."""
    def first(recs, pred):
        return next(i for i, r in enumerate(recs) if pred(r))
    muts = {
        'receipt text': lambda r: r[first(r, lambda x: x.get('j') == 'recv' and 'reply' in x)].update(reply='999'),
        'receipt deleted': lambda r: r.pop(first(r, lambda x: x.get('j') == 'recv' and 'reply' in x)),
        'request trader': lambda r: r[first(r, lambda x: x.get('j') == 'req')]['ctx'].update(a=99),
        'request prompt': lambda r: r[first(r, lambda x: x.get('j') == 'req')].update(ps='0' * 64),
        'success to error': lambda r: r[first(r, lambda x: x.get('j') == 'recv' and 'reply' in x)].update(
            reply=None) or r[first(r, lambda x: x.get('j') == 'recv' and 'reply' in x)].pop('reply'),
        'error changed': lambda r: r[first(r, lambda x: x.get('j') == 'recv' and 'err' in x)]['err'].update(kind='x'),
    }

    def swap(r):
        a, b = [i for i, x in enumerate(r) if x.get('j') == 'recv' and 'reply' in x][:2]
        r[a]['rid'], r[b]['rid'] = r[b]['rid'], r[a]['rid']
    muts['receipt ids swapped'] = swap

    def late(r):
        i = first(r, lambda x: x.get('j') == 'recv' and 'reply' in x)
        rec = r.pop(i); j = first(r, lambda x: x.get('k') == 'opp'); r.insert(j + 1, rec)
    muts['receipt after its commitment'] = late
    for name, fn in muts.items():
        with tempfile.TemporaryDirectory() as tmp:
            mp = _mutated_journal(tmp, fn)
            try:
                J.finalize_journal(mp)
                raise AssertionError(f'finalization accepted: {name}')
            except (J.JournalCorrupt, S.ReplayMismatch):
                pass
    with tempfile.TemporaryDirectory() as tmp:                                    # and the unmutated journal passes
        path, out = _journal_run(tmp, ScriptBackend(fail_calls={9}))
        res, st = J.finalize_journal(path)
        assert res['trace_sha'] == out['trace_sha'] and st['raw_accounting'] == J.call_accounting(out['events'])
        assert st['raw_accounting']['provider_or_transport_errors'] == 1


class Gate:
    """A stand-in coordinator: refuses requests after `allow`, settles every call at 1.0, and stops the run when a
    receipt names another model version."""
    def __init__(self, allow=10 ** 9, stop_on=None):
        self.allow = allow; self.stop_on = stop_on; self.n = 0

    def before_request(self, run, rid, text):
        self.n += 1
        return {'reserve': 2.0} if self.n <= self.allow else None

    def settle(self, run, req, recv):
        return {'cost': 1.0}

    def after_receipt(self, run, recv):
        if self.stop_on is not None and self.n == self.stop_on:
            raise RuntimeError('provider changed')


def test_the_coordinator_gate_halts_before_a_request_and_can_stop_after_a_receipt():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'run.journal.jsonl'); j = J.Journal(path)
        try:
            S.run_one('symmetric', arm('LLM-B'), None, 5, periods=1, client=client(MiddleBackend()), journal=j,
                      gate=Gate(allow=20))
            raise AssertionError('the gate did not halt the run')
        except DC.InfrastructureInterrupt as stop:
            assert stop.pending.get('gate') and stop.pending['oid'] == 21 and not stop.pending['att']
        finally:
            j.close()
        recs = [S.json.loads(l) for l in _lines(path)]
        assert sum(1 for r in recs if r.get('j') == 'req') == 20 and all(r.get('reserve') == 2.0 for r in recs if r.get('j') == 'req')
        assert all(r.get('cost') == 1.0 for r in recs if r.get('j') == 'recv')
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'run.journal.jsonl'); j = J.Journal(path)
        try:
            S.run_one('symmetric', arm('LLM-B'), None, 5, periods=1, client=client(MiddleBackend()), journal=j,
                      gate=Gate(stop_on=7))
            raise AssertionError('the gate did not stop the run')
        except RuntimeError:
            pass
        finally:
            j.close()
        _, pend, _, _ = J.read_journal(path)
        assert pend['oid'] == 7 and pend['reply'] is not None                   # the receipt is kept; nothing asked again
        live = MiddleBackend()
        res = J.resume_from_journal(path, client(live))
        assert live.calls == res['opportunities'] - 7


def test_fixture_status_is_recorded_when_the_run_starts():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'run.journal.jsonl'); j = J.Journal(path)
        S.run_one('symmetric', arm('LLM-B'), None, 5, periods=1, client=client(MiddleBackend()), journal=j, fixture=True)
        j.close()
        lim = J.finalize_journal(path)[1]['limits']
        assert lim['fixture'] is True and lim['harness_verified'] is bool(S.CODE_ID['harness_head'])


# ------------------------------------------------------------------------------------ (8) arms, isolation, identity
def test_arms_are_declared_not_inferred():
    try:
        S.resolve_arm('ZIP-typo')
        raise AssertionError('unknown arm accepted')
    except KeyError:
        pass
    assert S.resolve_arm('ZIP-tuned')['zip_params'] == S.CFG['informed_controls']['zip_tuned']['params']
    assert S.resolve_arm('ZIP-posted')['zip_learning'] == 'posted'
    assert S.resolve_arm(arm('LLM-B-U'))['unconstrained'] is True and S.resolve_arm('ZI-U')['unconstrained'] is True
    assert S.resolve_arm(arm('LLM-B'))['unconstrained'] is False


def test_runs_do_not_share_state():
    a = S.Run('symmetric', 'ZI-C', None, 3, periods=2)
    S.Run('lopsided', 'GD', 5, 4, periods=2)          # constructed in between; must not capture a's traders
    x = a.run()
    y = S.run_one('symmetric', 'ZI-C', None, 3, periods=2)
    assert x['trace_sha'] == y['trace_sha']


def test_code_identity_covers_the_harness_files():
    cid = S.CODE_ID
    assert set(ID.HARNESS_FILES) <= set(cid['harness_files'])
    assert all(f.startswith(ID.HARNESS_DIRS) for f in set(cid['harness_files']) - set(ID.HARNESS_FILES))
    assert cid['harness_head'] is None or cid['harness_head'].startswith(S.CFG['harness']['commit'])


def test_paid_runs_require_a_verified_harness_checkout():
    S.require_verified_harness()                                                 # this checkout is the declared commit
    saved = S.CODE_ID['harness_head']
    S.CODE_ID['harness_head'] = None                                             # not a checkout, or git failed
    try:
        S.require_verified_harness()
        raise AssertionError('an unverified harness was accepted for paid runs')
    except RuntimeError:
        pass
    finally:
        S.CODE_ID['harness_head'] = saved


# ------------------------------------------------------------------------------------ (9) prompts
def test_golden_prompts_unchanged():
    for name, s in MG.STATES.items():
        text, _ = MG.render_state(s)
        gold = open(os.path.join(HERE, 'golden', name + '.txt')).read()
        assert text + '\n' == gold, name


def test_every_prompt_has_one_option_list_and_the_declared_rules():
    for name, s in MG.STATES.items():
        text, options = MG.render_state(s)
        assert text.count('Reply with ONLY') == 1 and text.count('Your options.') == 1, name
        assert 'if there is no standing' in text and 'does not cancel' in text and 'turns in a row' in text, name
        assert n_options(text) == len(options), name
        assert ('At most 5 trades' in text) == ('cap' in s), name


def test_descending_menu_maps_indices_to_the_prices_shown():
    text, options = MG.render_state(MG.STATES['B_buyer_descending'])
    first = next(line for line in text.splitlines() if line.startswith('0: '))
    assert options[0] == 100 and first.startswith('0: bid 100,')


def test_the_pinned_harness_includes_the_backends_and_their_snapshots():
    """v15: the harness is pinned at harness-a12-v5 (v14: harness-a12-v4; v13: harness-a12-v3; v12: harness-a12-v2; v9 to v11: harness-a12-v1 and the interim pins); the model backends and the frozen endpoint snapshots they check
    profiles against are part of the simulation's identity and of the dirty check."""
    for f in ('augment/backends/__init__.py', 'augment/backends/openrouter.py', 'augment/backends/reply.py'):
        assert f in ID.HARNESS_FILES and f in S.CODE_ID['harness_files']
    snaps = [f for f in S.CODE_ID['harness_files'] if f.startswith('augment/backends/snapshots/')]
    assert snaps and all(f.endswith('.endpoints.json') for f in snaps)
    assert S.CODE_ID['harness_commit'] == '281a8def88e91143d6722989c0718cadc51548ed'
    assert S.CODE_ID['harness_head'] == S.CODE_ID['harness_commit']


def test_the_execution_identity_is_rechecked_before_paid_work():
    """Round 6: require_verified_harness recomputes the pinned files' hashes instead of trusting the import-time check."""
    rel = 'augment/backends/openrouter.py'; p = os.path.join(S.BA, rel)
    orig = open(p, 'rb').read()
    try:
        open(p, 'ab').write(b'\n# a local edit\n')
        try:
            S.require_verified_harness()
            raise AssertionError('an edited backend passed the check')
        except RuntimeError:
            pass
    finally:
        open(p, 'wb').write(orig)                 # restore the bytes; no git checkout, which could discard edits in a live repo
    S.require_verified_harness()


if __name__ == '__main__':
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith('test_') and callable(v)]
    failed = 0
    for name, fn in tests:
        try:
            fn(); print('PASS', name)
        except Exception as exc:                      # noqa: BLE001
            failed += 1; print('FAIL', name, type(exc).__name__, str(exc)[:400])
    print(f'{len(tests) - failed}/{len(tests)} passed')
    sys.exit(1 if failed else 0)
