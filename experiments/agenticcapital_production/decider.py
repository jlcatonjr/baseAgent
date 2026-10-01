"""The one decider call of Experiment 1's LLM arm, and the model clients (moved from `ac_sim.py` v11 in K9 step 3, K-a;
changed in K12: the sealed backend behind the mediated client, the run seed and call identity, the backend's own reply
validation, and `make`, the one constructor of a run's decider).

The simulation renders the prompt (its text and hash) and classifies the reply; everything between is here, behind
`Decider.decide(ctx, text, ps) -> (reply, meta, attempts, rid)`:
  * a reply served from the record (replay, or the committed prefix of a resumed run), checked against the
    re-rendered prompt;
  * the interrupted opportunity of a resumed run, checked field by field before anything is asked, and a reply
    already received before the stop applied without asking again;
  * the run's call cap, the coordinator's gate (spending allocation, halts, settlement, the accounting and
    service-identity checks after each receipt) and the declared retries;
  * the journal: a request record with a run-unique request id is written (and synced) before every call, so a stop
    during the call leaves an attempt of unknown outcome, and the receipt is written before the reply is returned to
    the simulation, so a reply is on disk before it is parsed or applied.
When the model cannot be reached after the declared retries, or the call cap or the gate refuses, `decide` raises
InfrastructureInterrupt (not a model decision). The decider also writes the run's limits and runtime when a fresh
journal starts, and is the sink of the run's events (from `journal_from` on)."""
import contextlib
import time
from collections import defaultdict

from . import science

PENDING_KEYS = ('oid', 'p', 't', 's', 'a', 'bk', 'n', 'st')   # the opportunity context a resumption must match


class InfrastructureInterrupt(Exception):
    """The model could not be reached (provider, network, mediation) after the declared retries, or the run's call
    budget is spent. Not a model decision: the run halts; `run.events` holds the committed prefix and `pending` the
    interrupted opportunity, its prompt hash and its failed attempts. The journal, if any, already holds both."""
    def __init__(self, run, pending):
        why = 'the call budget is spent' if pending.get('budget') else f"could not reach the model: {pending['att']}"
        super().__init__(f"opportunity {pending['oid']}: {why}")
        self.run = run
        self.pending = pending


class Decider:
    """The production side of one run's model decisions (built by `make` from its client, journal, call cap, gate and
    first request id; the simulation's Run receives it and attaches itself, and the gate and InfrastructureInterrupt
    receive the run)."""
    def __init__(self, client, journal=None, journal_from=0, max_calls=None, gate=None, next_rid=1):
        self.client = client; self.journal = journal; self.journal_from = journal_from
        self.max_calls = max_calls; self.gate = gate
        self.next_rid = next_rid                          # run-unique request ids (continued across resumptions)
        self.calls_session = 0; self._pending_done = False; self.run = None; self.limits = None

    @property
    def live(self):
        """The live client (behind a recorded one), whose profile and per-trader budget the run declares."""
        return self.client.live if isinstance(self.client, RecordedClient) else self.client

    def attach(self, run):
        self.run = run
        return self

    def sink(self, ev):
        """The run's event sink: every event from `journal_from` on is written, synced to disk."""
        if self.journal is not None and ev['e'] >= self.journal_from:
            self.journal.write(ev)

    def _j(self, rec):
        if self.journal is not None:
            self.journal.write(rec)

    def started(self, fixture, harness_verified):
        """After the start event: a fresh journal receives the run's limits and runtime."""
        if self.journal is not None and self.journal_from == 0:
            self.limits = {'max_calls': self.max_calls, 'trader_budget': getattr(self.live, 'budget', None),
                           'fixture': bool(fixture), 'harness_verified': bool(harness_verified)}
            self._j(dict({'j': 'limits'}, **self.limits))
            self._j({'j': 'session', 'kind': 'start', 'runtime': science().RUNTIME, 'wall': time.time()})

    def decide(self, ctx, text, ps):
        S = science()
        run = self.run
        oid = ctx['oid']; aid = ctx['a']; cl = self.client
        if isinstance(cl, RecordedClient) and cl.has_record(oid):          # replay or the committed prefix
            res = cl.replay(aid, oid, ps)
            return res.value, res.meta, list(cl.recorded_attempts(oid)), cl.recorded_rid(oid)
        attempts = []
        pend = getattr(cl, 'pending', None)
        if pend is not None and not self._pending_done:                    # the first opportunity after the prefix
            want = {k: pend.get(k) for k in PENDING_KEYS}; have = {k: ctx.get(k) for k in PENDING_KEYS}
            want['ps'] = pend.get('ps'); have['ps'] = ps
            if want != have:
                diff = {k: (want[k], have[k]) for k in want if want[k] != have[k]}
                raise S.ReplayMismatch(f'the interrupted opportunity does not match the re-driven one: {diff}')
            self._pending_done = True
            attempts = list(pend['att'])                                   # errors and unknown outcomes, by request id
            if pend.get('reply') is not None:                             # received before the stop: apply, do not ask
                return pend['reply'], pend.get('meta'), attempts, pend.get('rid')
        tries = 0
        while tries < 1 + S.CFG['llm']['infra_retries']:
            if self.max_calls is not None and run.calls_committed + len(attempts) + 1 > self.max_calls:
                raise InfrastructureInterrupt(run, dict(ctx, ps=ps, att=attempts, budget=True))
            extra = self.gate.before_request(run, self.next_rid, text) if self.gate is not None else {}
            if extra is None:                             # the coordinator refuses: spending allocation or a halt
                raise InfrastructureInterrupt(run, dict(ctx, ps=ps, att=attempts, budget=True, gate=True))
            tries += 1
            rid = self.next_rid; self.next_rid += 1
            req = {'j': 'req', 'rid': rid, 'oid': oid, 'ctx': ctx, 'ps': ps, 'wall': time.time(), **extra}
            if self.journal is not None and ps not in self.journal.known_ps:
                req['text'] = text; self.journal.known_ps.add(ps)
            self._j(req)                                # on disk before the call: a stop now leaves an unknown attempt
            self.calls_session += 1
            t0 = time.time()
            try:
                with call_identity(cl, aid, ctx['p'], rid):   # R15: the seed's call identity (agent, period, request id)
                    res = cl.ask(aid, oid, ps, text)
            except S.ReplayMismatch:
                raise
            except Exception as exc:                  # noqa: BLE001  (a transport failure is infrastructure)
                res = None; err = {'kind': 'exception', 'detail': type(exc).__name__, 'rid': rid}
            else:
                if getattr(res, 'is_ok', False):
                    err = None
                else:
                    e = getattr(res, 'error', None)
                    err = {'kind': getattr(e, 'kind', 'unknown'), 'detail': getattr(e, 'reason', ''), 'rid': rid}
            if err is not None:
                attempts.append(err)
                recv = {'j': 'recv', 'rid': rid, 'oid': oid, 'err': err, 'latency_ms': round(1000 * (time.time() - t0))}
                if self.gate is not None:
                    recv.update(self.gate.settle(run, req, recv))
                self._j(recv)
                if self.gate is not None and hasattr(self.gate, 'after_error'):
                    self.gate.after_error(run, recv)      # round 7: an accounting error halts, after its receipt is written
                continue
            reply = res.value if isinstance(res.value, str) else ''
            meta = getattr(res, 'meta', None)
            recv = {'j': 'recv', 'rid': rid, 'oid': oid, 'reply': reply, 'latency_ms': round(1000 * (time.time() - t0))}
            if meta is not None:
                recv['meta'] = meta
            if self.gate is not None:
                recv.update(self.gate.settle(run, req, recv))
            self._j(recv)                               # the reply is on disk before it is parsed or applied
            if self.gate is not None:
                self.gate.after_receipt(run, recv)      # may stop the run (a provider change): the receipt is kept
            return reply, meta, attempts, rid
        raise InfrastructureInterrupt(run, dict(ctx, ps=ps, att=attempts))

    def check_complete(self):
        """At the end of a resumed run: the interrupted opportunity must have been reached."""
        pend = getattr(self.client, 'pending', None)
        if pend is not None and not self._pending_done:
            raise science().ReplayMismatch('the resumed run never reached the interrupted opportunity')


def make(client=None, journal=None, journal_from=0, max_calls=None, gate=None, next_rid=1):
    """K12 step 4 (K-a): the production layer's one constructor of a run's decider, from the parts it hides (the
    client, the journal and the first event it receives, the call cap, the coordinator's gate, the first request id).
    None for a run with neither a client nor a journal (a rule-based run). The simulation's Run receives the decider;
    it never constructs one (given the parts instead, it hands them here)."""
    if client is None and journal is None:
        return None
    return Decider(client, journal=journal, journal_from=journal_from, max_calls=max_calls, gate=gate, next_rid=next_rid)


# ------------------------------------------------------------------------------------------------ clients
def _live(client):
    return client.live if isinstance(client, RecordedClient) else client


def bind_run(client, run_seed):
    """K12 (a), R15: bind the client's sealed backend to the run's seed (once per run; the same seed again is a no-op, so
    a resumed run binds again). A client without a sealed backend (a scripted fixture) needs none."""
    fn = getattr(_live(client), 'bind_run', None)
    if fn is not None:
        fn(run_seed)


def call_identity(client, aid, period, number):
    """K12 (a), R15: the context in which one call is made, binding its identity (the trader, the period and the call
    number: the run-unique request id, which a resumed run continues from its journal) for the sealed backend's seed
    rule; context-local, so concurrent worker threads never see each other's identity. A no-op without a sealed
    backend."""
    fn = getattr(_live(client), 'call_identity', None)
    return fn(aid, period, number) if fn is not None else contextlib.nullcontext()


class _Ok:
    __slots__ = ('is_ok', 'value', 'error', 'meta')

    def __init__(self, text, meta=None):
        self.is_ok = True; self.value = text; self.error = None; self.meta = meta


# K12 (f): the reply fields whose invalidity the coordinator treats as an accounting halt (round 7). The sealed backend
# validates the raw response itself (augment/backends/openrouter.py): a usage field it finds invalid is omitted from
# `meta` and named in `meta['usage_invalid']`; a decisions-model distribution that is not one over the offered options
# is dropped and named in `meta['reply_invalid']`. Both halt (the round-7 rule). A choice outside
# the options (`reply_invalid: ['choice']`) is an empty, unusable reply, not a halt (R8).
HALTING_REPLY_FIELDS = ('distribution',)


def invalid_response(meta):
    """The reason a successful reply's metadata is an invalid response (round 7), or None."""
    if not isinstance(meta, dict):
        return None
    bad = meta.get('usage_invalid')
    if bad:
        return f'usage fields reported with invalid values: {sorted(map(str, bad))}'
    bad = [f for f in (meta.get('reply_invalid') or ()) if f in HALTING_REPLY_FIELDS]
    if bad:
        return 'decisions probabilities that are not a distribution over the offered options'
    return None


class _InvalidUsage:
    """A reply whose usage or metadata the sealed backend found invalid (round 7; K12 (f): `meta['usage_invalid']`, or a
    halting `meta['reply_invalid']` field): recorded as an error receipt of kind invalid-usage, which the coordinator
    settles at the reservation and turns into an accounting halt."""
    __slots__ = ('is_ok', 'value', 'error', 'meta')

    class _E:
        kind = 'invalid-usage'

        def __init__(self, reason):
            self.reason = reason

    def __init__(self, reason):
        self.is_ok = False; self.value = None; self.error = _InvalidUsage._E(reason); self.meta = None


class RecordedClient:
    """Serves a recorded run's replies by opportunity (replay, and the committed prefix of a resumed run). A reply is
    applied only to the opportunity it was recorded for, for the same trader, and only if the re-rendered prompt is
    byte-identical (same hash) to the recorded one. Opportunities past the record go to `live`; the first of them
    must be the interrupted one (`pending`), checked field by field before anything is asked."""
    def __init__(self, opp_events, live=None, pending=None):
        self.rec = {e['oid']: e for e in opp_events if 'llm' in e}
        self.live = live; self.pending = pending
        self.profile = getattr(live, 'profile', None)

    def has_record(self, oid):
        return oid in self.rec

    def recorded_attempts(self, oid):
        return self.rec[oid]['llm']['att']

    def recorded_rid(self, oid):
        return self.rec[oid]['llm'].get('rid')

    def replay(self, aid, oid, ps):
        rec = self.rec[oid]
        if rec['a'] != aid or rec['llm']['ps'] != ps:
            raise science().ReplayMismatch(f"opportunity {oid}: recorded prompt {rec['llm']['ps'][:12]} for trader "
                                           f"{rec['a']}, replayed {ps[:12]} for trader {aid}")
        return _Ok(rec['llm']['rp'], rec['llm'].get('meta'))

    def ask(self, aid, oid, ps, text):
        if self.live is None:
            raise science().ReplayMismatch(f'no recorded reply for opportunity {oid}')
        return self.live.ask(aid, oid, ps, text)


class MediatedClient:
    """Each trader's calls go through the harness's mediation layer (augment.manager.CapabilityManager): one
    ModelAccess capability per trader; the backend is reached only through it. K12 (a): the backend is the harness's
    sealed backend (augment/backends/openrouter.py, `from_profile`), kept here as `backend` only for what the
    production layer asks of the seal itself (its digests for assert_session, the run seed, the call identity), never
    for a call. Errors come back as the harness's
    Ask errors (rate-limited, refused, backend-unavailable), which the decider treats as infrastructure. `profile`
    is the frozen model profile the backend implements. An optional per-trader budget is the harness's own: it
    counts successful mediated calls (a backend failure is not charged). restore_usage() charges a resumed client in
    that same unit, so a restart neither refreshes nor shrinks a trader's allowance. Paid runs set no per-trader
    budget; the run's call cap (all attempts) is the cost control."""
    def __init__(self, backend, profile, budget=None):
        from augment.manager import CapabilityManager
        self.manager = CapabilityManager(backend); self.caps = {}; self.budget = budget
        self.backend = backend
        self.profile = dict(profile); self.used = defaultdict(int)

    def bind_run(self, run_seed):
        fn = getattr(self.backend, 'bind_run', None)
        if fn is not None:
            fn(run_seed)

    def call_identity(self, aid, period, number):
        fn = getattr(self.backend, 'call_identity', None)
        return fn(aid, period, number) if fn is not None else contextlib.nullcontext()

    def restore_usage(self, successes_by_aid):
        for aid, k in successes_by_aid.items():
            self.used[aid] += k

    def ask(self, aid, oid, ps, text):
        cap = self.caps.get(aid)
        if cap is None:
            b = None if self.budget is None else max(0, self.budget - self.used[aid])
            cap = self.caps[aid] = self.manager.grant(aid, budget=b)
        res = cap.ask(text)                          # inside the caller's call_identity, on this same thread
        bad = invalid_response(getattr(res, 'meta', None)) if getattr(res, 'is_ok', False) else None
        return _InvalidUsage(bad) if bad else res
