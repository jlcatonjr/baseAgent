"""Integration plan T2-5: endowment custody of the traders' model handles in Experiment 1's production layer
(`experiments/agenticcapital_production/decider.py`: EndowedClient, endowment_custody, endow_traders), tested offline
with scripted backends only (no network, no key; a stand-in simulation module is bound for the production modules and
unbound afterwards). The @security conditions:

  * custody: each augmented trader holds its ModelAccess in its Endowment, granted by the run's driver; the client holds
    no manager, no handle and no backend (only the seal's view), and the handle holds no credential;
  * journal-before-call: the request record is on disk before the trader's handle is asked;
  * a finite per-trader budget is required (an explicit opt-out is recorded in the journal's limits); exhaustion refuses
    before the backend; restore_usage on resumption charges the trader's handle;
  * revocation by the manager's holder refuses before the backend;
  * plain agents get no ModelAccess, and are refused before any request is journaled;
  * a scripted run's journal in endowment custody equals client custody's once `wall` and `latency_ms` are removed
    (the v0.1.0 comparison with Kevin's simulation: experiments/harness/t25_custody_equivalence.py);
  * models/cda's LLM traders, whose handles the model grants, are served the same way.
"""
import hashlib
import importlib
import json
import pathlib
import sys
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import experiments.agenticcapital_production as PKG            # noqa: E402
from augment.manager import CapabilityManager, ModelAccess     # noqa: E402
from baseagent.agent import Agent                              # noqa: E402
from baseagent.capability import Endowment                     # noqa: E402

PROFILE = {'provider': 'scripted', 'slug': 'test-backend', 'temperature': 1.0, 'max_tokens': 8}
FAKE_KEY = 'sk-or-v1-FAKE-TEST-KEY-endowment-custody-0123'
PRODUCTION = ('decider', 'journal')


@pytest.fixture(scope='module')
def M():
    """Bind a stand-in simulation for the production modules, import them fresh, and restore everything after."""
    saved = PKG._SCIENCE
    old = {n: sys.modules.pop(f'{PKG.__name__}.{n}', None) for n in PRODUCTION}
    S = types.ModuleType('endowment_custody_stub_sim'); S.__file__ = str(ROOT / 'endowment_custody_stub_sim.py')
    S.CFG = {'llm': {'infra_retries': 1}}
    S.CODE_ID = {'stub': 1}; S.RUNTIME = {'stub': True}
    S.canon = lambda o: json.dumps(o, sort_keys=True, separators=(',', ':'))
    S.ReplayMismatch = type('ReplayMismatch', (Exception,), {})
    PKG._SCIENCE = None
    PKG.bind(S)
    try:
        ns = types.SimpleNamespace(**{n: importlib.import_module(f'{PKG.__name__}.{n}') for n in PRODUCTION})
        ns.DC, ns.J, ns.S = ns.decider, ns.journal, S
        yield ns
    finally:
        PKG._SCIENCE = saved
        for n in PRODUCTION:
            sys.modules.pop(f'{PKG.__name__}.{n}', None)
            if old[n] is not None:
                sys.modules[f'{PKG.__name__}.{n}'] = old[n]


# ------------------------------------------------------------------------------------------------ fixtures
class Script:
    """A scripted backend: a reply by a rule on the prompt's hash; listed calls time out. It holds a (fake) key, as a
    sealed backend does, so the tests can show which objects reach it. `on_answer` runs at each call."""
    def __init__(self, fail=(), on_answer=None):
        self.calls = 0; self.fail = set(fail); self.key = FAKE_KEY; self.on_answer = on_answer

    def answer(self, prompt):
        self.calls += 1
        if self.on_answer is not None:
            self.on_answer(prompt)
        if self.calls in self.fail:
            raise TimeoutError('provider timeout')
        return str(int(hashlib.sha256(prompt.encode()).hexdigest(), 16) % 7)


class Trader(Agent):
    __slots__ = ()


class FakeRun:
    """What the decider and the client read of a run: its traders (`model.agents`), its policy and its committed
    calls."""
    def __init__(self, n=4, pol='llm'):
        self.model = types.SimpleNamespace(agents=[Trader(aid, Endowment(rng=object())) for aid in range(n)])
        self.pol = pol; self.calls_committed = 0


def drive(M, client, journal=None, n_opps=12, n_traders=4):
    """Drive `n_opps` opportunities (round robin over the traders) through one decider, as the simulation does; returns
    the run and the (reply, attempts, rid) of each."""
    run = FakeRun(n_traders)
    dec = M.DC.make(client=client, journal=journal, max_calls=10 ** 6).attach(run)
    dec.sink({'e': 0, 'k': 'start'})
    dec.started(fixture=True, harness_verified=False)
    out = []
    for oid in range(1, n_opps + 1):
        aid = oid % n_traders
        ctx = {'oid': oid, 'p': 0, 't': oid, 's': 0, 'a': aid, 'bk': [None, None, None, None], 'n': 0, 'st': None}
        text = f'trader {aid}, opportunity {oid}: choose 0-6'
        ps = hashlib.sha256(text.encode()).hexdigest()
        reply, meta, att, rid = dec.decide(ctx, text, ps)
        run.calls_committed += len(att) + 1
        out.append((reply, att, rid))
    return run, dec, out


def records(path, drop=('wall', 'latency_ms')):
    return [{k: v for k, v in json.loads(line).items() if k not in drop} for line in path.read_text().splitlines()]


# ------------------------------------------------------------------------------------------------ custody
def test_each_trader_holds_its_handle_and_the_client_holds_none(M):
    be = Script()
    client, manager = M.DC.endowment_custody(be, PROFILE, budget=5)
    run, dec, out = drive(M, client)
    for a in run.model.agents:                                          # every trader of an LLM arm: its own handle
        h = a.cap('model')
        assert isinstance(h, ModelAccess) and h._agent_id == a.aid
        assert set(a.endowment.names()) == {'model', 'rng'}
    # the client holds no manager, no handle and no backend: only the seal's view, which has no `answer`
    held = [v for k, v in vars(client).items()]
    assert not any(isinstance(v, (CapabilityManager, ModelAccess, Script)) for v in held)
    assert client._endow is None                                        # the one-shot grant is spent
    assert isinstance(client.backend, M.DC.SealView) and not hasattr(client.backend, 'answer')
    # every call was the trader's own: the manager attributes them by trader
    assert sum(manager.calls_by(a.aid) for a in run.model.agents) == be.calls == len(out)


def test_the_handle_holds_no_credential(M):
    be = Script()
    client, _ = M.DC.endowment_custody(be, PROFILE, budget=5)
    run = FakeRun(2); client.attach_run(run)
    h = run.model.agents[0].cap('model')
    fields = [getattr(h, s) for s in ModelAccess.__slots__]
    assert not any(f is be or (isinstance(f, str) and FAKE_KEY in f) for f in fields)
    assert FAKE_KEY not in repr(h) and not hasattr(h, 'key') and not hasattr(client, 'key')


def test_the_client_refuses_the_backend_itself_in_place_of_the_seal(M):
    with pytest.raises(M.DC.CustodyError, match='SealView'):
        M.DC.EndowedClient(Script(), PROFILE, budget=5)


def test_the_seal_view_carries_what_the_session_check_reads(M):
    be = Script(); be.params_digest = 'p' * 64; be.context_digest = 'c' * 64; be.run_seed = 7
    seal = M.DC.SealView(be)
    assert (seal.params_digest, seal.context_digest, seal.run_seed, seal.is_jev) == ('p' * 64, 'c' * 64, 7, False)


# ------------------------------------------------------------------------------------------------ journal before call
def test_the_request_is_on_disk_before_the_handle_is_asked(M, tmp_path):
    path = tmp_path / 'run.journal.jsonl'
    seen = []

    def on_answer(prompt):                                              # read the journal from disk at the call
        recs = [json.loads(line) for line in path.read_text().splitlines()]
        last = recs[-1]
        assert last['j'] == 'req' and last['text'] == prompt
        seen.append(last['rid'])
    be = Script(on_answer=on_answer)
    client, _ = M.DC.endowment_custody(be, PROFILE, budget=5)
    j = M.J.Journal(str(path))
    try:
        _, _, out = drive(M, client, journal=j, n_opps=8)
    finally:
        j.close()
    assert seen == [rid for _, _, rid in out] == list(range(1, 9))
    kinds = [r.get('j') for r in records(path) if r.get('j') in ('req', 'recv')]
    assert kinds == ['req', 'recv'] * 8


# ------------------------------------------------------------------------------------------------ budget
@pytest.mark.parametrize('kw', [{}, {'budget': None}, {'budget': 0}, {'budget': True}, {'budget': 2.0},
                                {'budget_opt_out': ''}, {'budget_opt_out': '  '}, {'budget': 3, 'budget_opt_out': 'x'}])
def test_a_finite_per_trader_budget_is_required(M, kw):
    with pytest.raises(M.DC.CustodyError):
        M.DC.endowment_custody(Script(), PROFILE, **kw)
    with pytest.raises(M.DC.CustodyError):
        M.DC.EndowedClient(M.DC.SealView(Script()), PROFILE, **kw)
    with pytest.raises(M.DC.CustodyError):
        M.DC.endow_traders([], CapabilityManager(Script()), **kw)


def test_an_opt_out_is_recorded_in_the_limits_and_checked_on_resumption(M, tmp_path):
    path = tmp_path / 'run.journal.jsonl'
    why = 'paid run: the run call cap (all attempts) is the cost control'
    client, manager = M.DC.endowment_custody(Script(), PROFILE, budget_opt_out=why)
    j = M.J.Journal(str(path))
    try:
        drive(M, client, journal=j, n_opps=0)                          # the start event and the limits only
    finally:
        j.close()
    lim = [r for r in records(path) if r.get('j') == 'limits']
    assert lim == [{'j': 'limits', 'max_calls': 10 ** 6, 'trader_budget': None, 'trader_budget_opt_out': why,
                    'fixture': True, 'harness_verified': False}]
    assert manager.remaining_budget(0) is None                          # the opt-out grants an unbudgeted handle
    for other in (M.DC.endowment_custody(Script(), PROFILE, budget_opt_out='another reason')[0],
                  M.DC.MediatedClient(Script(), PROFILE)):
        with pytest.raises(M.S.ReplayMismatch, match='opt-out'):
            M.J.resume_from_journal(str(path), other)


def test_a_budgeted_journal_records_the_budget_as_client_custody_does(M, tmp_path):
    lims = []
    for name, client in (('e', M.DC.endowment_custody(Script(), PROFILE, budget=9)[0]),
                         ('c', M.DC.MediatedClient(Script(), PROFILE, budget=9))):
        path = tmp_path / f'{name}.jsonl'; j = M.J.Journal(str(path))
        try:
            drive(M, client, journal=j, n_opps=1)
        finally:
            j.close()
        lims.append([r for r in records(path) if r.get('j') == 'limits'])
    assert lims[0] == lims[1] and 'trader_budget_opt_out' not in lims[0][0] and lims[0][0]['trader_budget'] == 9


def test_budget_exhaustion_refuses_before_the_backend(M):
    be = Script()
    client, manager = M.DC.endowment_custody(be, PROFILE, budget=2)
    with pytest.raises(M.DC.InfrastructureInterrupt) as stop:
        drive(M, client, n_opps=20, n_traders=1)
    assert be.calls == 2 and manager.remaining_budget(0) == 0
    assert [a['kind'] for a in stop.value.pending['att']] == ['rate-limited', 'rate-limited']
    assert manager.denials_by_kind(0) == {'rate-limited': 2}


def test_restored_usage_charges_the_traders_handle(M):
    be = Script()
    client, manager = M.DC.endowment_custody(be, PROFILE, budget=3)
    client.restore_usage({0: 2, 1: 5})
    run = FakeRun(3); client.attach_run(run)
    assert [manager.remaining_budget(a) for a in range(3)] == [1, 0, 3]
    assert client.ask(0, 1, 'x', 'p').is_ok and not client.ask(0, 2, 'x', 'p').is_ok
    assert client.ask(1, 3, 'x', 'p').error.kind == 'rate-limited'
    with pytest.raises(M.DC.CustodyError, match='before the run is attached'):
        client.restore_usage({0: 1})


def test_charge_is_monotone_and_leaves_an_unbudgeted_grant_unchanged():
    m = CapabilityManager(Script())
    h, u = m.grant('a', budget=3), m.grant('b')
    h.charge(1); h.charge(0)
    assert m.remaining_budget('a') == 2
    h.charge(10)
    assert m.remaining_budget('a') == 0 and not h.ask('p').is_ok
    u.charge(4)
    assert m.remaining_budget('b') is None and u.ask('p').is_ok
    for bad in (-1, 1.5, True, '1'):
        with pytest.raises(ValueError):
            h.charge(bad)


# ------------------------------------------------------------------------------------------------ revocation
def test_revocation_refuses_before_the_backend(M):
    be = Script()
    client, manager = M.DC.endowment_custody(be, PROFILE, budget=50)
    run = FakeRun(2); client.attach_run(run)
    assert client.ask(1, 1, 'x', 'p').is_ok and be.calls == 1
    manager.revoke(1)
    res = client.ask(1, 2, 'x', 'p')
    assert not res.is_ok and res.error.kind == 'refused' and be.calls == 1
    assert client.ask(0, 3, 'x', 'p').is_ok and be.calls == 2         # the other trader keeps its authority
    dec = M.DC.make(client=client, max_calls=100)                      # the decider records it as infrastructure
    dec.run = run                                                       # (the client is already bound to the run)
    with pytest.raises(M.DC.InfrastructureInterrupt) as stop:
        dec.decide({'oid': 4, 'p': 0, 'a': 1}, 'p', 'h')
    assert [a['kind'] for a in stop.value.pending['att']] == ['refused', 'refused'] and be.calls == 2


# ------------------------------------------------------------------------------------------------ plain agents
def test_plain_agents_get_no_handle_and_are_refused_before_any_request(M, tmp_path):
    be = Script()
    client, manager = M.DC.endowment_custody(be, PROFILE, budget=5)
    run = FakeRun(4)
    client.bind_agents(run.model.agents, augmented=run.model.agents[:2])   # traders 0 and 1 augmented, 2 and 3 plain
    assert [a.endowment.has('model') for a in run.model.agents] == [True, True, False, False]
    path = tmp_path / 'run.journal.jsonl'; j = M.J.Journal(str(path))
    try:
        dec = M.DC.make(client=client, journal=j, max_calls=100); dec.run = run
        with pytest.raises(M.DC.CustodyError, match='holds no ModelAccess'):
            dec.decide({'oid': 1, 'p': 0, 'a': 2}, 'p', 'h')
    finally:
        j.close()
    assert path.read_text() == '' and be.calls == 0                     # nothing journaled, nothing asked
    plain_arm = FakeRun(3, pol='zi')
    client2, _ = M.DC.endowment_custody(Script(), PROFILE, budget=5)
    client2.attach_run(plain_arm)
    assert not any(a.endowment.has('model') for a in plain_arm.model.agents)


def test_a_grant_is_never_doubled_and_a_client_binds_once(M):
    m = CapabilityManager(Script())
    run = FakeRun(2)
    M.DC.endow_traders(run.model.agents, m, budget=2)
    with pytest.raises(M.DC.CustodyError, match='already holds'):
        M.DC.endow_traders(run.model.agents, m, budget=2)
    client = M.DC.EndowedClient(M.DC.SealView(Script()), PROFILE, budget=2)
    client.bind_agents(run.model.agents)
    with pytest.raises(M.DC.CustodyError, match='already bound'):
        client.bind_agents(run.model.agents)


# ------------------------------------------------------------------------------------------------ journal equivalence
def test_endowment_custody_journals_as_client_custody(M, tmp_path):
    """The same scripted run (timeouts included) in both custody modes: identical journals once `wall` and `latency_ms`
    are removed. (The comparison with v0.1.0 through Kevin's simulation: experiments/harness/t25_custody_equivalence.py.)"""
    got = {}
    for mode in ('client', 'endowment'):
        be = Script(fail={3, 9, 15})
        client = (M.DC.MediatedClient(be, PROFILE, budget=40) if mode == 'client'
                  else M.DC.endowment_custody(be, PROFILE, budget=40)[0])
        path = tmp_path / f'{mode}.jsonl'; j = M.J.Journal(str(path))
        try:
            drive(M, client, journal=j, n_opps=30)
        finally:
            j.close()
        got[mode] = records(path)
    assert got['client'] == got['endowment']
    assert sum(1 for r in got['client'] if r.get('j') == 'recv' and 'err' in r) == 3


# ------------------------------------------------------------------------------------------------ models/cda
def test_models_cda_llm_traders_are_served_through_their_own_handles(M):
    from models.cda.model import CDAMarketModel
    values = [110, 103, 96, 89, 82, 75]; costs = [10, 17, 24, 31, 38, 45]
    be = Script()
    m = CDAMarketModel((values, costs), institution='kevin_cda', seed=4, c_min=10, v_max=110, llm_agents=0.5,
                       backend=be, llm_budget=2)
    llm = [a for a in m.agents if a.endowment.has('model')]
    plain = [a for a in m.agents if not a.endowment.has('model')]
    assert llm and plain                                                # the model granted handles to its LLM traders
    client = M.DC.EndowedClient(M.DC.SealView(be), PROFILE, budget=2)
    client.bind_agents(m.agents)                                        # no grant here: the model already granted
    a = llm[0]
    assert client.handle(a.aid) is a.cap('model')
    assert [client.ask(a.aid, k, 'x', 'p').is_ok for k in range(3)] == [True, True, False]   # the model's budget
    with pytest.raises(M.DC.CustodyError):
        client.check_custody(plain[0].aid)
