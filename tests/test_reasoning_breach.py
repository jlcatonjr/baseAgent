"""P3 step 9 (harness-a12-v3, deliverable 6): the reasoning-breach halt, tested offline (no simulation, no network, no
key; a stand-in simulation module is bound for the production modules and unbound afterwards).

  * detection in `MediatedClient.ask` (decider.py), only inside a reasoning scope the coordinator opens for a cohort whose
    recorded execution identity names harness contract >= REASONING_CHECK_FROM; Jev is exempt by kind;
  * disposition: an error receipt of kind `reasoning-breach` that keeps the reply's meta, settled like a billed reply;
    for a standalone call `after_error` raises `ReasoningBreach` through `_halt`, which names the kind in MODEL_STATE and
    writes a halt record into the handle's journal; for a market run (0.2.7) it writes a set_aside record and raises
    `ReasoningSetAside` (tests/test_reasoning_set_aside.py); `after_receipt` and `_rebuild` re-check (the second layer);
  * a v2/legacy cohort (an execution identity without the contract) is never judged; clean replies are unchanged;
  * `analyze.analysis_code_hash()` is unchanged (service.py is untouched).
"""
import ast
import hashlib
import importlib
import importlib.util
import json
import os
import pathlib
import sys
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import experiments.agenticcapital_production as PKG            # noqa: E402
from augment.backends import openrouter as OR                  # noqa: E402

FAKE_KEY = 'sk-or-v1-FAKE-TEST-KEY-reasoning-breach-0123'
QWEN = {'provider': 'deepinfra/fp8', 'slug': 'qwen/qwen3-14b', 'temperature': 1.0, 'max_tokens': 8,
        'reasoning': {'enabled': False}}
JEV = {'provider': 'typesafe', 'slug': 'typesafe/jev-1.13', 'temperature': None, 'max_tokens': None,
       'jev_instruction': 'Choose the option that maximizes your earnings.'}
PROMPT = ('You are a buyer.\n\nYour options.\n0: bid 10, you earn 90\n1: bid 15, you earn 85\n2: bid 20, you earn 80\n\n'
          'Reply with ONLY the number of your choice.')
PS = hashlib.sha256(PROMPT.encode()).hexdigest()
V3_EXEC = {'harness_contract': 3, 'code_sha': 'c' * 64,
           'expected_service': {'provider': 'DeepInfra', 'model': QWEN['slug'], 'provider_aliases': [],
                                'model_aliases': []}}
V2_EXEC = {k: v for k, v in V3_EXEC.items() if k != 'harness_contract'}          # a harness-a12-v2 identity
PRODUCTION = ('decider', 'calllog', 'llm_runner', 'journal', 'conformance', 'failure_labels', 'plans')


@pytest.fixture(scope='module')
def M():
    """Bind a stand-in simulation for the production modules, import them fresh, and restore everything after."""
    saved = PKG._SCIENCE
    old = {n: sys.modules.pop(f'{PKG.__name__}.{n}', None) for n in PRODUCTION}
    S = types.ModuleType('reasoning_breach_stub_sim'); S.__file__ = str(ROOT / 'reasoning_breach_stub_sim.py')
    S.CFG = {'llm': {'infra_retries': 0}, 'llm_cells': {}}
    S.CODE_ID = {'stub': 1}; S.RUNTIME = {'stub': True}
    S.canon = lambda o: json.dumps(o, sort_keys=True, separators=(',', ':'))
    S.ReplayMismatch = type('ReplayMismatch', (Exception,), {})
    PKG._SCIENCE = None
    PKG.bind(S)
    try:
        ns = types.SimpleNamespace(**{n: importlib.import_module(f'{PKG.__name__}.{n}') for n in PRODUCTION})
        ns.DC, ns.CL, ns.R, ns.J, ns.CF = ns.decider, ns.calllog, ns.llm_runner, ns.journal, ns.conformance
        yield ns
    finally:
        PKG._SCIENCE = saved
        for n in PRODUCTION:
            sys.modules.pop(f'{PKG.__name__}.{n}', None)
            if old[n] is not None:
                sys.modules[f'{PKG.__name__}.{n}'] = old[n]


# ------------------------------------------------------------------------------------------------ fixtures
def chat_response(reasoning_tokens=0, content='1', reasoning=None, details=True, provider='DeepInfra', cost=3.66e-07):
    usage = {'prompt_tokens': 120, 'completion_tokens': 1 + (reasoning_tokens or 0), 'cost': cost}
    if details:
        usage['completion_tokens_details'] = {'reasoning_tokens': reasoning_tokens}
    msg = {'role': 'assistant', 'content': content}
    if reasoning is not None:
        msg['reasoning'] = reasoning
    return {'id': 'gen-qwen', 'model': QWEN['slug'], 'choices': [{'message': msg, 'finish_reason': 'stop'}],
            'usage': usage,
            'openrouter_metadata': {'attempts': [{'provider': provider, 'model': QWEN['slug'], 'status': 200}]}}


class Script:
    """An offline transport answering with the next scripted response."""
    def __init__(self, replies):
        self.replies = list(replies); self.calls = 0

    def __call__(self, url, body, headers, key, timeout):
        r = self.replies[min(self.calls, len(self.replies) - 1)]; self.calls += 1
        return 200, json.dumps(r).encode()


def qwen_client(M, replies):
    be = OR.ChatBackend.from_profile(QWEN, key=FAKE_KEY, transport=Script(replies))
    return M.DC.MediatedClient(be, QWEN)


JEV_OK = {'id': 'dec-9', 'model': 'typesafe/jev-1.13-20260917', 'provider': 'TypeSafe',
          'answers': {'choice': {'type': 'choice', 'choice': '2', 'probabilities': {'0': 0.1, '1': 0.2, '2': 0.7},
                                 'confidence': 0.7}},
          'usage': {'input_tokens': 300, 'output_tokens': 0, 'cost': 1.26e-05}}


class MetaBackend:
    """A backend outside the openrouter module whose replies carry the given meta (e.g. no reasoning_present)."""
    def __init__(self, meta):
        self.meta = meta

    def answer(self, prompt, *, sampling=None):
        from augment.backends.reply import Reply
        return Reply('1', dict(self.meta))


class Scripted:
    """A client outside the mediation layer (a fixture): the second layer (after_receipt) is what judges it."""
    def __init__(self, M, meta, profile=QWEN):
        self.M = M; self.meta = meta; self.profile = profile

    def ask(self, aid, oid, ps, text):
        return self.M.DC._Ok('1', dict(self.meta))


def coordinator(M, tmp, execution=V3_EXEC, profile=QWEN, pricing=True, **kw):
    pr = {'input_usd_per_mtok': 0.06, 'output_usd_per_mtok': 0.24, 'max_output_tokens': 8, 'input_copies': 1,
          'overhead_tokens': 64} if pricing else None
    co = M.R.Coordinator(str(tmp), profile, pricing=pr, **kw)
    if execution is not None:
        co.record_execution(execution)
    return co


def calllog(M, tmp, co, name='SCREEN.c1.calllog.jsonl'):
    return M.CL.CallLog(str(tmp / name), {'kind': 'reliability screen', 'model': QWEN}, gate=co)


def records(path):
    return [json.loads(line) for line in open(path)]


QWEN_K2 = [8, 8, 9, 8]          # the reasoning tokens qwen3-14b reported on DeepInfra (k2_preflight 2026-09-30, P2)


# ------------------------------------------------------------------------------------------------ the predicate
def test_the_predicate_is_fail_closed(M):
    rep = lambda name: True                                       # noqa: E731  (every provider reports)
    quiet = lambda name: False                                    # noqa: E731
    br = M.DC.reasoning_breach
    assert br({'reasoning_present': False, 'reasoning_tokens': 0}, rep) is None
    assert 'reasoning_tokens 8 > 0' in br({'reasoning_present': False, 'reasoning_tokens': 8}, rep)
    assert br({'reasoning_present': True, 'reasoning_tokens': 0}, rep)
    assert br({'reasoning_present': 'yes', 'reasoning_tokens': 0}, rep)               # not literally False
    assert 'not reported' in br({'reasoning_tokens': 0}, quiet)                       # reasoning_present missing
    assert br(None, quiet) and br({}, quiet)
    assert br({'reasoning_present': False}, rep)                                      # tokens missing, reporting
    assert br({'reasoning_present': False}, quiet) is None                            # tokens missing, not reporting
    assert br({'reasoning_present': False, 'reasoning_tokens': True}, quiet)          # not a count
    assert br({'reasoning_present': False, 'reasoning_tokens': -1}, quiet)
    seen = []
    br({'reasoning_present': False, 'provider': 'DeepInfra'}, lambda n: seen.append(n) or True)
    br({'reasoning_present': False, 'provider': '  '}, lambda n: seen.append(n) or True)
    assert seen == ['DeepInfra', None]                                                # unreported -> expected service


def test_the_contract_is_a_monotonic_integer_recorded_in_the_execution_identity(M):
    assert isinstance(M.DC.HARNESS_CONTRACT, int) and M.DC.HARNESS_CONTRACT >= M.DC.REASONING_CHECK_FROM == 3
    tree = ast.parse((ROOT / 'baseagent' / 'production' / 'llm_runner.py').read_text())
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'execution_identity')
    ret = ast.unparse(fn.body[-1])
    assert 'harness_contract=DC.HARNESS_CONTRACT' in ret
    assert issubclass(M.R.ReasoningBreach, M.R.Halted)


def test_reasoning_check_reads_only_the_recorded_contract(M, tmp_path):
    for i, (ex, want) in enumerate([(None, False), (V2_EXEC, False), (V3_EXEC, True),
                                    (dict(V3_EXEC, harness_contract=2), False),
                                    (dict(V3_EXEC, harness_contract=True), False),           # a bool is not a version
                                    (dict(V3_EXEC, harness_contract='3'), False),            # nor a string
                                    (dict(V3_EXEC, harness_contract=4), True)]):
        d = tmp_path / f'd{i}'
        with coordinator(M, d, execution=ex) as co:
            assert co.reasoning_check() is want, ex
    d = tmp_path / 't0'
    with coordinator(M, d, execution=None) as co:
        co.record_execution(V3_EXEC, key='extension_execution')                       # the t0 screen's identity
        assert co.reasoning_check() is True


# ------------------------------------------------------------------------------------------------ the screen path
@pytest.mark.parametrize('tokens', QWEN_K2)
def test_the_qwen3_14b_fixture_halts_the_screen_with_its_meta_kept(M, tmp_path, tokens):
    with coordinator(M, tmp_path) as co:
        log = calllog(M, tmp_path, co)
        client = qwen_client(M, [chat_response(tokens)])
        with pytest.raises(M.R.ReasoningBreach, match=f'reasoning_tokens {tokens} > 0'):
            log.ask(client, 'item-0', PS, PROMPT)
        assert co.halted() and co.state['halt']['kind'] == 'reasoning-breach'
        assert log.reply == {}                                                         # never a usable/unusable reply
        recs = records(log.path)
        recv = [r for r in recs if r.get('j') == 'recv']
        assert len(recv) == 1 and 'reply' not in recv[0]
        assert recv[0]['err']['kind'] == 'reasoning-breach'
        assert recv[0]['meta']['reasoning_tokens'] == tokens and recv[0]['meta']['reasoning_present'] is False
        assert recv[0]['meta']['provider'] == 'DeepInfra'
        assert recv[0]['cost_source'] == 'reported' and recv[0]['cost'] == pytest.approx(3.66e-07)   # billed
        halt = [r for r in recs if r.get('j') == 'halt']
        assert len(halt) == 1 and halt[0]['kind'] == 'reasoning-breach' and halt[0]['rid'] == recv[0]['rid']
        assert recs.index(halt[0]) > recs.index(recv[0])                               # after the receipt
        assert log.ask(client, 'item-1', PS, PROMPT)[0] is None                        # halted: nothing more asked
        log.close()
    with M.R.Coordinator(str(tmp_path), QWEN) as co:                                   # the ledger reconciles
        assert co.halted()
    reopened = calllog(M, tmp_path, None)                                              # the record still opens
    assert reopened.attempts['item-0'][0]['kind'] == 'reasoning-breach'
    reopened.close()


def test_reasoning_present_true_halts(M, tmp_path):
    with coordinator(M, tmp_path) as co:
        log = calllog(M, tmp_path, co)
        with pytest.raises(M.R.ReasoningBreach, match='reasoning_present is True'):
            log.ask(qwen_client(M, [chat_response(0, reasoning='thinking...')]), 'item-0', PS, PROMPT)
        recv = [r for r in records(log.path) if r.get('j') == 'recv'][0]
        assert recv['meta']['reasoning_present'] is True and recv['meta']['reasoning_tokens'] == 0
        assert 'reasoning' not in recv['meta']                                         # the raw field is never kept
        log.close()


def test_a_think_tag_in_the_content_halts(M, tmp_path):
    with coordinator(M, tmp_path) as co:
        log = calllog(M, tmp_path, co)
        with pytest.raises(M.R.ReasoningBreach):
            log.ask(qwen_client(M, [chat_response(0, content='<think>hm</think>1')]), 'item-0', PS, PROMPT)
        log.close()


def test_missing_reasoning_present_halts_in_a_v3_cohort(M, tmp_path):
    meta = {'provider': 'DeepInfra', 'model': QWEN['slug'], 'reasoning_tokens': 0, 'cost': 1e-07}
    with coordinator(M, tmp_path / 'mediated') as co:                                  # caught by the mediated client
        log = calllog(M, tmp_path / 'mediated', co)
        with pytest.raises(M.R.ReasoningBreach, match='reasoning_present is not reported'):
            log.ask(M.DC.MediatedClient(MetaBackend(meta), QWEN), 'item-0', PS, PROMPT)
        assert [r['err']['kind'] for r in records(log.path) if r.get('j') == 'recv'] == ['reasoning-breach']
        log.close()
    with coordinator(M, tmp_path / 'scripted') as co:                                  # the second layer (after_receipt)
        log = calllog(M, tmp_path / 'scripted', co)
        with pytest.raises(M.R.ReasoningBreach, match='reasoning_present is not reported'):
            log.ask(Scripted(M, meta), 'item-0', PS, PROMPT)
        recs = records(log.path)
        assert [r.get('reply') for r in recs if r.get('j') == 'recv'] == ['1']          # the receipt is kept
        assert [r['kind'] for r in recs if r.get('j') == 'halt'] == ['reasoning-breach']
        assert co.state['halt']['kind'] == 'reasoning-breach'
        log.close()


def test_missing_reasoning_tokens_halts_for_a_reporting_provider_only(M, tmp_path, monkeypatch):
    with coordinator(M, tmp_path / 'reporting') as co:                                 # no table row: reporting
        log = calllog(M, tmp_path / 'reporting', co)
        with pytest.raises(M.R.ReasoningBreach, match='DeepInfra, which reports it'):
            log.ask(qwen_client(M, [chat_response(details=False)]), 'item-0', PS, PROMPT)
        log.close()
    row = {'provider_name': 'DeepInfra', 'reports_reasoning_tokens': False, 'approver': 'pending AC-G1'}
    table = {'reasoning_reporting': [row]}
    monkeypatch.setattr(M.CF, 'load', lambda: table)
    with coordinator(M, tmp_path / 'pending') as co:                                   # an unapproved row: reporting
        log = calllog(M, tmp_path / 'pending', co)
        with pytest.raises(M.R.ReasoningBreach, match='DeepInfra, which reports it'):
            log.ask(qwen_client(M, [chat_response(details=False)]), 'item-0', PS, PROMPT)
        log.close()
    row['approver'] = 'Jim'
    with coordinator(M, tmp_path / 'quiet') as co:                       # an approved row saying it does not
        log = calllog(M, tmp_path / 'quiet', co)
        assert log.ask(qwen_client(M, [chat_response(details=False)]), 'item-0', PS, PROMPT)[0] == '1'
        assert not co.halted()
        assert log.ask(Scripted(M, {'provider': None, 'model': QWEN['slug'], 'reasoning_present': False}),
                       'item-1', PS, PROMPT)[0] == '1'                                  # unreported -> expected service
        log.close()
    monkeypatch.setattr(M.CF, 'load', lambda: (_ for _ in ()).throw(OSError('unreadable')))
    with coordinator(M, tmp_path / 'unreadable') as co:                                # fail-closed: reporting
        log = calllog(M, tmp_path / 'unreadable', co)
        with pytest.raises(M.R.ReasoningBreach):
            log.ask(qwen_client(M, [chat_response(details=False)]), 'item-0', PS, PROMPT)
        log.close()


def test_a_jev_receipt_never_halts(M, tmp_path):
    jev_exec = dict(V3_EXEC, expected_service={'provider': 'TypeSafe', 'model': JEV['slug'], 'provider_aliases': [],
                                               'model_aliases': []})
    be = OR.JevBackend.from_profile(JEV, key=FAKE_KEY, transport=Script([JEV_OK]))
    client = M.DC.MediatedClient(be, JEV)
    assert client.is_chat is False and qwen_client(M, [chat_response()]).is_chat is True
    with coordinator(M, tmp_path, execution=jev_exec, profile=JEV) as co:
        assert co.reasoning_check() is True                                            # a v3 cohort
        log = M.CL.CallLog(str(tmp_path / 'SCREEN.c1.calllog.jsonl'), {'kind': 'reliability screen', 'model': JEV},
                           gate=co)
        reply, att = log.ask(client, 'item-0', PS, PROMPT)
        assert reply == '2' and att == [] and not co.halted()
        meta = log.meta['item-0']
        assert 'reasoning_present' not in meta and 'reasoning_tokens' not in meta     # Jev reports neither
        # the second layer exempts Jev as well (an unpinned backend)
        assert co._reasoning_breach_of({'rid': 9, 'meta': meta, 'reply': '2'}) is None
        log.close()


# ------------------------------------------------------------------------------------------------ the market path
class FakeRun:
    kind = 'market run'

    def __init__(self):
        self.run_info = {'cell': 'LS-B', 'phase': 'pilot', 'cohort': 1}; self.seed = 7; self.calls_committed = 0


def test_the_decider_records_the_breach_and_sets_the_run_aside(M, tmp_path):
    """0.2.7: in a market run the breach stops the run (ReasoningSetAside: run_task sets it aside and reruns the seed;
    tests/test_reasoning_set_aside.py); the receipt keeps its meta and a set_aside record replaces the halt record."""
    with coordinator(M, tmp_path) as co:
        jpath = str(tmp_path / 'run.journal.jsonl')
        j = M.J.Journal(jpath)
        run = FakeRun()
        d = M.DC.make(client=qwen_client(M, [chat_response(9)]), journal=j, gate=co)
        d.attach(run); run.decider = d
        ctx = {'oid': 0, 'p': 1, 't': 0, 's': 0, 'a': 3, 'bk': 'b', 'n': 3, 'st': 0}
        with pytest.raises(M.R.ReasoningSetAside, match='LS-B seed 7, request 1: reasoning breach'):
            d.decide(ctx, PROMPT, PS)
        j.close()
        assert not co.halted()                                                         # the directory is not halted
        recs = records(jpath)
        recv = [r for r in recs if r.get('j') == 'recv']
        assert recv[0]['err'] == {'kind': 'reasoning-breach', 'detail': 'reasoning_tokens 9 > 0', 'rid': 1}
        assert recv[0]['meta']['reasoning_tokens'] == 9
        assert [r for r in recs if r.get('j') == 'halt'] == []
        assert [(r['why'], r['rid']) for r in recs if r.get('j') == 'set_aside'] == [('reasoning', 1)]
        st = M.J.journal_state(recs, jpath)                                            # the journal stays well formed
        assert st['pending']['att'] == [recv[0]['err']] and st['pending']['reply'] is None
        assert st['raw_accounting']['successes'] == 0                                  # the reply never entered


# ------------------------------------------------------------------------------------------------ cohorts
def test_a_legacy_cohort_is_never_judged_at_the_call_or_on_rebuild(M, tmp_path):
    with coordinator(M, tmp_path, execution=V2_EXEC) as co:
        assert co.reasoning_check() is False
        log = calllog(M, tmp_path, co)
        reply, att = log.ask(qwen_client(M, [chat_response(8)]), 'item-0', PS, PROMPT)
        assert reply == '1' and att == [] and not co.halted()
        assert log.meta['item-0']['reasoning_tokens'] == 8
        assert log.ask(Scripted(M, {'provider': 'DeepInfra', 'model': QWEN['slug']}), 'item-1', PS, PROMPT)[0] == '1'
        log.close()
    with M.R.Coordinator(str(tmp_path), QWEN) as co:                                   # reopening re-judges nothing
        assert not co.halted()
    # the same records under a contract-bearing identity are judged on rebuild (the second layer): the contract alone
    # decides, never the records themselves
    p = tmp_path / 'MODEL_STATE.json'
    st = json.loads(p.read_text()); st['execution'] = V3_EXEC; p.write_text(json.dumps(st))
    with M.R.Coordinator(str(tmp_path), QWEN) as co:
        assert co.halted() and 'a reasoning breach (reasoning_tokens 8 > 0)' in co.state['halt']['reason']


def test_a_breach_receipt_halts_on_rebuild(M, tmp_path):
    with coordinator(M, tmp_path) as co:
        log = calllog(M, tmp_path, co)
        with pytest.raises(M.R.ReasoningBreach):
            log.ask(qwen_client(M, [chat_response(8)]), 'item-0', PS, PROMPT)
        log.close()
    p = tmp_path / 'MODEL_STATE.json'
    st = json.loads(p.read_text()); st['halt'] = None; p.write_text(json.dumps(st))  # a stop before the halt was saved
    with M.R.Coordinator(str(tmp_path), QWEN) as co:
        assert co.halted() and 'a reasoning breach' in co.state['halt']['reason']


def test_clean_replies_are_unchanged_by_the_check(M, tmp_path):
    clean = [chat_response(0, content=c) for c in ('1', '2', 'x', '0', '<b>1</b>')]
    out = {}
    for name, ex in (('v3', V3_EXEC), ('v2', V2_EXEC)):
        d = tmp_path / name
        with coordinator(M, d, execution=ex) as co:
            log = calllog(M, d, co)
            client = qwen_client(M, clean)
            out[name] = [log.ask(client, f'item-{i}', PS, PROMPT) for i in range(len(clean))]
            assert not co.halted()
            recv = [r for r in records(log.path) if r.get('j') == 'recv']
            assert all('err' not in r for r in recv)
            log.close()
    assert out['v3'] == out['v2'] == [(c, []) for c in ('1', '2', 'x', '0', '<b>1</b>')]
    usable = lambda rows: sum(1 for r, _ in rows if r.strip().isdigit() and int(r) < 3)   # noqa: E731
    assert usable(out['v3']) == usable(out['v2']) == 3


def test_settlement_of_a_breach_receipt(M):
    pr = {'input_usd_per_mtok': 0.06, 'output_usd_per_mtok': 0.24, 'max_output_tokens': 8, 'input_copies': 1,
          'overhead_tokens': 64}
    err = {'kind': 'reasoning-breach', 'detail': 'x', 'rid': 1}
    assert M.R._settle_receipt(pr, 0.002, {'err': err}) == (0.002, 'reservation')
    assert M.R._settle_receipt(pr, 0.002, {'err': err, 'meta': {'cost': 1e-06}}) == (1e-06, 'reported')
    assert M.R._settle_receipt(pr, 0.002, {'err': err, 'meta': {'prompt_tokens': 100, 'completion_tokens': 9}})[1] \
        == 'tokens'
    assert M.R._settle_receipt(pr, 0.002, {'err': {'kind': 'invalid-usage'}}) == (0.002, 'invalid')   # unchanged


def test_other_error_receipts_keep_no_meta(M):
    for kind in ('invalid-usage', 'backend-unavailable', 'rate-limited'):
        recv = {'err': {'kind': kind}}
        M.DC.keep_error_meta(recv, types.SimpleNamespace(meta={'cost': 1.0}))
        assert 'meta' not in recv


# ------------------------------------------------------------------------------------------------ fixture cohorts (AC-G1 item 5)
NO_REASONING = {'provider': 'DeepInfra', 'model': QWEN['slug'], 'cost': 1e-07}                    # v12-style scripted meta
V13_META = dict(NO_REASONING, reasoning_present=False, reasoning_tokens=0)                       # v13 scripted meta


def test_a_marked_fixture_cohort_halts_on_a_reply_without_the_reasoning_fields(M, tmp_path):
    with coordinator(M, tmp_path, execution=None, fixture_contract=M.DC.HARNESS_CONTRACT) as co:
        assert co.reasoning_check() is True
        assert co.state['fixture_contract']['harness_contract'] == M.DC.HARNESS_CONTRACT
        log = calllog(M, tmp_path, co)
        with pytest.raises(M.R.ReasoningBreach, match='reasoning_present is not reported'):
            log.ask(Scripted(M, NO_REASONING), 'item-0', PS, PROMPT)
        assert co.state['halt']['kind'] == 'reasoning-breach'
        log.close()
    with M.R.Coordinator(str(tmp_path), QWEN) as co:                                   # reopened: still halted
        assert co.halted()


def test_a_marked_fixture_cohort_passes_v13_replies(M, tmp_path):
    with coordinator(M, tmp_path, execution=None, fixture_contract=M.DC.HARNESS_CONTRACT) as co:
        log = calllog(M, tmp_path, co)
        assert [log.ask(Scripted(M, V13_META), f'item-{i}', PS, PROMPT)[0] for i in range(3)] == ['1'] * 3
        assert not co.halted()
        log.close()
    with M.R.Coordinator(str(tmp_path), QWEN) as co:                                   # the rebuild re-checks: clean
        assert not co.halted() and co.reasoning_check() is True


def test_an_unmarked_fixture_cohort_is_not_judged_and_is_never_re_judged(M, tmp_path):
    with coordinator(M, tmp_path, execution=None) as co:                                # a v12-style fixture
        assert co.reasoning_check() is False
        log = calllog(M, tmp_path, co)
        assert log.ask(Scripted(M, NO_REASONING), 'item-0', PS, PROMPT)[0] == '1'
        assert log.ask(qwen_client(M, [chat_response(8)]), 'item-1', PS, PROMPT)[0] == '1'
        assert not co.halted() and 'fixture_contract' not in co.state
        log.close()
    with M.R.Coordinator(str(tmp_path), QWEN) as co:                                   # reopened unmarked: not judged
        assert not co.halted() and co.reasoning_check() is False
    with pytest.raises(M.R.IdentityConflict, match='already recorded calls'):           # nor marked after the fact
        M.R.Coordinator(str(tmp_path), QWEN, fixture_contract=M.DC.HARNESS_CONTRACT)
    with M.R.Coordinator(str(tmp_path), QWEN) as co:
        assert not co.halted() and co.state.get('fixture_contract') is None
        co.new_cohort('the v13 switch-over')                                           # a new cohort may be marked
        assert co.state['resolutions'][-1]['withdrawn_fixture_contract'] is None
        co.record_fixture_contract(M.DC.HARNESS_CONTRACT)
        assert co.reasoning_check() is True


def test_the_marker_is_withdrawn_by_the_next_cohort_and_validated(M, tmp_path):
    with coordinator(M, tmp_path, execution=None, fixture_contract=3) as co:
        co.record_fixture_contract(3)                                                  # the same contract: a no-op
        for bad in (True, 0, '3', 3.0, M.DC.HARNESS_CONTRACT + 1):
            with pytest.raises(ValueError):
                co.record_fixture_contract(bad)
        co.new_cohort('next')
        assert co.state['fixture_contract'] is None and co.reasoning_check() is False
        assert co.state['resolutions'][-1]['withdrawn_fixture_contract']['harness_contract'] == 3
    with pytest.raises(ValueError):
        M.R.Coordinator(str(tmp_path / 'b'), QWEN, fixture_contract=False)
    if M.DC.REASONING_CHECK_FROM > 1:                                                  # a pre-contract marker: off
        with coordinator(M, tmp_path / 'old', execution=None, fixture_contract=M.DC.REASONING_CHECK_FROM - 1) as co:
            assert co.reasoning_check() is False


def test_the_production_path_is_keyed_on_the_execution_identity_alone(M, tmp_path):
    with coordinator(M, tmp_path / 'v3') as co:                                        # a production cohort refuses it
        with pytest.raises(M.R.IdentityConflict, match='production cohort'):
            co.record_fixture_contract(M.DC.HARNESS_CONTRACT)
        assert co.reasoning_check() is True and 'fixture_contract' not in co.state
    with coordinator(M, tmp_path / 'v2', execution=V2_EXEC) as co:                     # a v2 production cohort stays off
        with pytest.raises(M.R.IdentityConflict, match='production cohort'):
            co.record_fixture_contract(M.DC.HARNESS_CONTRACT)
        assert co.reasoning_check() is False
    with coordinator(M, tmp_path / 'marked', execution=None, fixture_contract=3) as co:  # a marked cohort refuses one
        for key in M.R.EXECUTION_KEYS.values():
            with pytest.raises(M.R.IdentityConflict, match='fixture contract'):
                co.record_execution(V2_EXEC, key=key)
            assert co.state.get(key) is None
    with pytest.raises(M.R.IdentityConflict, match='production cohort'):                # nor through the constructor
        M.R.Coordinator(str(tmp_path / 'v3'), QWEN, fixture_contract=3)
    src = (ROOT / 'baseagent' / 'production' / 'llm_runner.py').read_text()
    assert "if not fixture and coord.get('fixture_contract') is not None:" in src      # the production screen refuses it


# ------------------------------------------------------------------------------------------------ the analysis identity
def test_the_analysis_identity_is_unchanged():
    spec = importlib.util.spec_from_file_location('_fl_for_breach', ROOT / 'tests' / 'test_failure_labels.py')
    fl = importlib.util.module_from_spec(spec); spec.loader.exec_module(fl)
    _, files = fl._analysis_identity()
    rel = [os.path.relpath(f, ROOT) for f in files]
    for changed in ('decider.py', 'llm_runner.py', 'calllog.py'):
        assert not any(r.endswith(changed) for r in rel), changed
    fl.test_the_analysis_identity_is_unchanged()                                      # the hash at the branch point
