#!/usr/bin/env python3
"""screen02.py: screen.py v11 on the 0.2 driver (T5-1 draft; ac_sim02 on baseagent.markets.cda, the production
layer imported by its packaged name). Every function is screen.py's, unchanged (tests/test_t51_prep.py compares
them statement by statement); the prompts are rendered by ac_sim02.state_prompt, ac_sim.py's code.

screen.py v11: the reliability screen of spec A8 (L3), for one model before it enters any cell.

240 fixed prompts: for each of the eight combinations of tier (A, B), menu (constrained, unconstrained) and cap
(none, 5), 30 recorded market states = 2 roles x 5 book types (empty, bid only, ask only, both sides, own quote
standing) x 3 states, drawn with the declared seed from the recorded ZI-C control streams (the configuration's screen.states_from;
uncapped streams for uncapped combinations, capped streams with fewer than 5 trades so far for capped ones). Each
prompt is asked once. The screen keeps a durable record (calllog.py): a header binding it to the model profile and
the prompt set, and a request and a receipt for every call. Infrastructure failures are retried up to twice and
never counted; if they persist the screen stops with its record on disk, and a restart asks only the prompts
without a reply. An unusable reply counts. The model passes if the number of unusable replies is at most the
largest k whose one-sided 95% Clopper-Pearson upper bound is at most 5% (6 of 240). The target is the average
unusable-reply probability over this fixed panel of prompts: prompts may differ in difficulty, and the binomial
bound still holds for independent calls with unequal probabilities in this range (Hoeffding 1956, Theorem 4:
P(S <= c) <= P(Bin(n, p) <= c) for c + 1 <= np - 1, p the average). It says nothing about the states a model's own
trading produces. If a stratum has fewer than 3 eligible states, all are used, the shortfall is reported, and the
cutoff is recomputed for the actual count."""
import os, sys, json, gzip, random, hashlib
from scipy import stats
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ac_sim02 as S                                         # T5-1: the 0.2 driver (T3-1)
import baseagent.production as PRODUCTION                    # the durable call record, through the production
                                                           # layer's entry point (K9; K12 step 4)

EVDIR = os.path.join(S.ROOT, S.CFG['screen']['states_from'])
BOOK_TYPES = ('empty', 'bid only', 'ask only', 'both', 'own quote standing')
SC = S.CFG['screen']


def cutoff(n, bound=0.05, conf=0.95):
    k = -1
    while k + 1 <= n and stats.beta.ppf(conf, k + 2, n - k - 1) <= bound:
        k += 1
    return k


def role_of(start, opp):
    return 'buyer' if opp['a'] < len(S.CFG['worlds'][start['world']]['values']) else 'seller'


def book_type(opp):
    bbp, bbo, bap, bao = opp['bk']
    if opp['a'] in (bbo, bao):
        return 'own quote standing'
    if bbp is None and bap is None:
        return 'empty'
    if bap is None:
        return 'bid only'
    if bbp is None:
        return 'ask only'
    return 'both'


def _streams(capped):
    tag = '_Q5_' if capped else '_Qnone_'
    for fn in sorted(os.listdir(EVDIR)):
        if '_ZI-C_' in fn and tag in fn and '_g5_' in fn:
            with gzip.open(os.path.join(EVDIR, fn), 'rt') as f:
                ev = [json.loads(l) for l in f]
            yield ev[0], [e for e in ev if e['k'] == 'opp']


def select_prompts(seed=SC['seed'], per=3):
    rng = random.Random(seed)
    pools = {cap: [(s, o) for s, opps in _streams(cap) for o in opps] for cap in (False, True)}
    prompts, shortfall = [], []
    for tier in ('A', 'B'):
        for unc in (False, True):
            for cap in (None, 5):
                pool = [(s, o) for (s, o) in pools[cap is not None] if cap is None or o['n'] < cap]
                for role in ('buyer', 'seller'):
                    for bt in BOOK_TYPES:
                        cands = [(s, o) for (s, o) in pool if role_of(s, o) == role and book_type(o) == bt]
                        pick = rng.sample(cands, min(per, len(cands)))
                        if len(pick) < per:
                            shortfall.append(dict(tier=tier, unconstrained=unc, cap=cap, role=role, book=bt, found=len(pick)))
                        for s, o in pick:
                            text, options = S.state_prompt(s, o, tier=tier, unconstrained=unc, cap=cap)
                            prompts.append(dict(tier=tier, unconstrained=unc, cap=cap, role=role, book=bt,
                                                world=s['world'], seed=s['seed'], oid=o['oid'], text=text,
                                                options=options, ps=hashlib.sha256(text.encode()).hexdigest()))
    return prompts, shortfall


class ScreenHalted(Exception):
    pass


def run_screen(client, prompts, record_path, retries=S.CFG['llm']['infra_retries'], gate=None, fixture=False, cohort=None):
    """Ask every screening prompt once, durably (record_path). A restart with the same model and prompt set resumes;
    a different model or prompt set is refused (calllog.CallLogMismatch). The header states whether the screen is a
    fixture and, under a coordinator, the model directory's cohort (round 7)."""
    items = [p['ps'] for p in prompts]
    log = PRODUCTION.call_record(record_path, dict(kind='reliability screen', model=dict(client.profile),
                                        prompt_set=PRODUCTION.item_set_hash(items), prompts=len(items),
                                        cutoff=cutoff(len(items)), fixture=bool(fixture), cohort=cohort), aid='screen',
                     code_files=[__file__], gate=gate)
    try:
        rows = []
        for i, p in enumerate(prompts):
            reply, attempts = log.ask(client, str(i), p['ps'], p['text'], retries)
            if reply is None:
                raise ScreenHalted(f'prompt {i} could not reach the model after {len(attempts)} attempts; the record is '
                                   f'kept in {record_path} and a restart resumes it')
            idx, why = S.classify_reply(reply, len(p['options']))
            rows.append(dict(i=i, ps=p['ps'], tier=p['tier'], unconstrained=p['unconstrained'], cap=p['cap'],
                             role=p['role'], book=p['book'], world=p['world'], seed=p['seed'], oid=p['oid'],
                             reply=reply, index=idx, unusable=why, attempts=attempts))
    finally:
        log.close()
    n = len(rows); bad = sum(1 for r in rows if r['unusable'])
    k = cutoff(n)
    return dict(prompts=n, unusable=bad, cutoff=k, passed=bad <= k, rows=rows, record=record_path, panel=PRODUCTION.item_set_hash(items),
                upper_bound=float(stats.beta.ppf(0.95, bad + 1, n - bad)) if bad < n else 1.0,
                infrastructure_attempts=sum(len(r['attempts']) for r in rows))
