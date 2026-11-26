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
  * the custody of the traders' model handles: client custody (MediatedClient, the 0.1 driver's) or endowment custody
    (EndowedClient, T2-5: each trader holds its ModelAccess in its Endowment, the run grants it, a finite per-trader
    budget is required or an opt-out recorded), the journal records below the same in both;
  * the journal: a request record with a run-unique request id is written (and synced) before every call, so a stop
    during the call leaves an attempt of unknown outcome, and the receipt is written before the reply is returned to
    the simulation, so a reply is on disk before it is parsed or applied.
When the model cannot be reached after the declared retries, or the call cap or the gate refuses, `decide` raises
InfrastructureInterrupt (not a model decision). The decider also writes the run's limits and runtime when a fresh
journal starts, and is the sink of the run's events (from `journal_from` on)."""
import contextlib
import contextvars
import time
from collections import defaultdict

from augment._cause import scrub_cause as failure_cause

from . import science

PENDING_KEYS = ('oid', 'p', 't', 's', 'a', 'bk', 'n', 'st')   # the opportunity context a resumption must match

# P3 deliverable 6 (harness-a12-v3): the reasoning contract. HARNESS_CONTRACT is this production layer's monotonic
# contract version (an integer, never a tag name): llm_runner.execution_identity records it in every execution identity,
# so a cohort's contract is the one recorded at its screen. The per-call reasoning check applies only to cohorts whose
# recorded contract is at least REASONING_CHECK_FROM (harness-a12-v3 and later); a cohort recorded without it (v2 and
# earlier) is never judged by it. A fixture cohort (no execution identity) is judged only when its driver recorded the
# contract at the cohort's start (llm_runner.Coordinator.record_fixture_contract, AC-G1 item 5).
HARNESS_CONTRACT = 3
REASONING_CHECK_FROM = 3
REASONING_BREACH = 'reasoning-breach'                    # the error kind; its receipt keeps the reply's meta as evidence
META_KEEPING_ERRORS = (REASONING_BREACH,)                # error kinds whose receipt carries the reply's meta

# Whether the call being made is in a cohort under the reasoning contract: set by the decider and the call log around
# each call from the coordinator's own verdict (reasoning_scope), read by MediatedClient.ask. Context-local, like the
# call identity, so concurrent worker threads never see each other's setting; off outside a scope.
_REASONING_CHECK = contextvars.ContextVar('reasoning_check', default=False)

# E2-13 (@security S7): an opt-in pause before retrying a failed attempt. The decider reads `llm.retry_backoff` from the
# bound configuration ({base_s, factor, cap_s, jitter}); Experiment 1's configurations have none, so its behaviour is
# unchanged. Only infrastructure failures wait: a transport exception (a provider 429 arrives as one, `HTTP 429` in its
# cause) and backend-unavailable. A `retry_after` the error reports is honoured up to the cap (the harness backend
# reports none today); a malformed one is ignored. The number of attempts stays 1 + infra_retries. The gate is asked
# again before the next attempt, so a stop during the wait refuses it.
BACKOFF_KINDS = ('exception', 'backend-unavailable')
_sleep = time.sleep                                     # tests replace it with a fake clock
_JITTER = __import__('random').Random()                 # its own stream: never the model's


def backoff_delay(cfg, retry, err):
    """The wait before retry number `retry` (1, 2, ...) after the failed attempt `err`, or 0."""
    if not isinstance(cfg, dict) or not isinstance(err, dict) or err.get('kind') not in BACKOFF_KINDS:
        return 0.0
    try:
        base, factor, cap = float(cfg['base_s']), float(cfg['factor']), float(cfg['cap_s'])
        jitter = float(cfg.get('jitter', 0.0))
    except (KeyError, TypeError, ValueError):
        return 0.0
    ra = err.get('retry_after')
    if isinstance(ra, (int, float)) and not isinstance(ra, bool) and 0 <= ra < float('inf'):
        return min(cap, float(ra))
    delay = min(cap, base * factor ** (retry - 1))
    return max(0.0, min(cap, delay * (1 + _JITTER.uniform(-jitter, jitter))))

# The cause of a failed call is kept on its receipt (20 Nov 2026; the PI's plan B report: a stop recorded only the
# exception's type), redacted by `augment._cause.scrub_cause`. The decider holds no key, so the
# credential-shape patterns do the redaction.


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
        """Attach the run; in endowment custody (EndowedClient, T2-5) the live client binds the run's traders here, after
        the run has built them and before its first event."""
        self.run = run
        fn = getattr(self.live, 'attach_run', None)
        if fn is not None:
            fn(run)
        return self

    def sink(self, ev):
        """The run's event sink: every event from `journal_from` on is written, synced to disk."""
        if self.journal is not None and ev['e'] >= self.journal_from:
            self.journal.write(ev)

    def _j(self, rec):
        if self.journal is not None:
            self.journal.write(rec)

    def started(self, fixture, harness_verified):
        """After the start event: a fresh journal receives the run's limits and its session start record (runtime, wall time)."""
        if self.journal is not None and self.journal_from == 0:
            self.limits = {'max_calls': self.max_calls, 'trader_budget': getattr(self.live, 'budget', None),
                           'fixture': bool(fixture), 'harness_verified': bool(harness_verified)}
            opt_out = getattr(self.live, 'budget_opt_out', None)       # T2-5: an opt-out from the budget is recorded
            if opt_out is not None:
                self.limits['trader_budget_opt_out'] = opt_out
            self._j(dict({'j': 'limits'}, **self.limits))
            self._j({'j': 'session', 'kind': 'start', 'runtime': science().RUNTIME, 'wall': time.time()})

    def decide(self, ctx, text, ps):
        """Decide one opportunity `ctx` from the prompt `text` (hash `ps`); returns `(reply, meta, attempts, rid)`. A
        recorded opportunity is replayed, and a resumed run's interrupted one is checked field by field first.
        Otherwise each attempt is journaled before the call and its receipt after it, under the call cap, the
        coordinator's gate and the infrastructure retries; running out of retries or reaching the cap raises
        `InfrastructureInterrupt`."""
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
        check = getattr(_live(cl), 'check_custody', None)
        if check is not None:                           # T2-5: the trader holds its handle, before anything is journaled
            check(aid)
        tries = 0
        backoff = (S.CFG.get('llm') or {}).get('retry_backoff')
        while tries < 1 + S.CFG['llm']['infra_retries']:
            if tries and backoff and attempts:
                wait = backoff_delay(backoff, tries, attempts[-1])
                if getattr(self.gate, 'state', None) == 'halted':
                    wait = 0                              # @security (3): no wait once the runner is stopped
                if wait > 0:
                    _sleep(wait)                          # E2-13: the gate is asked again just below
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
                with call_identity(cl, aid, ctx['p'], rid), reasoning_scope(self.gate):   # R15; P3 deliverable 6
                    res = cl.ask(aid, oid, ps, text)
            except (S.ReplayMismatch, CustodyError):
                raise
            except Exception as exc:                  # noqa: BLE001  (a transport failure is infrastructure)
                res = None
                err = {'kind': 'exception', 'detail': type(exc).__name__, 'cause': failure_cause(exc), 'rid': rid}
            else:
                if getattr(res, 'is_ok', False):
                    err = None
                else:
                    e = getattr(res, 'error', None)
                    err = {'kind': getattr(e, 'kind', 'unknown'), 'detail': getattr(e, 'reason', ''), 'rid': rid}
            if err is not None:
                attempts.append(err)
                recv = {'j': 'recv', 'rid': rid, 'oid': oid, 'err': err, 'latency_ms': round(1000 * (time.time() - t0))}
                keep_error_meta(recv, res)                # a reasoning breach keeps the reply's meta as evidence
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


@contextlib.contextmanager
def reasoning_scope(gate):
    """P3 deliverable 6: the context of one call, carrying whether its cohort is under the reasoning contract. The
    verdict is the coordinator's (`gate.reasoning_check()`: the cohort's recorded execution identity names a contract of
    at least REASONING_CHECK_FROM); without a gate, or a gate without that verdict, the check is off."""
    fn = getattr(gate, 'reasoning_check', None)
    tok = _REASONING_CHECK.set(bool(fn()) if fn is not None else False)
    try:
        yield
    finally:
        _REASONING_CHECK.reset(tok)


def keep_error_meta(recv, res):
    """An error receipt of a kind in META_KEEPING_ERRORS keeps the reply's meta (unlike invalid-usage, whose meta is
    None): the breach's evidence, settled like a billed reply (llm_runner._settle_receipt). Other kinds are unchanged."""
    if (recv.get('err') or {}).get('kind') in META_KEEPING_ERRORS and isinstance(getattr(res, 'meta', None), dict):
        recv['meta'] = res.meta


def _valid_count(v):
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def reasoning_breach(meta, reports_tokens):
    """P3 deliverable 6: the reason a chat reply's metadata breaches the reasoning contract, or None. Fail-closed:
      * `reasoning_present` missing (the v3 backend always writes it), or anything but False;
      * `reasoning_tokens` above 0, or present but not a count;
      * `reasoning_tokens` missing for a provider that reports it (`reports_tokens(provider_name)`: the uniformity
        manifest's `reasoning_reporting` table, where a provider with no row counts as reporting).
    The served provider is `meta['provider']`; `reports_tokens` receives it (None when unreported) and supplies the
    expected service itself. Call it only for a chat reply in a cohort under the contract; Jev is exempt by kind."""
    if not isinstance(meta, dict):
        return 'the reply carries no metadata (reasoning_present is not reported)'
    if 'reasoning_present' not in meta:
        return 'reasoning_present is not reported'
    if meta['reasoning_present'] is not False:
        return f"reasoning_present is {meta['reasoning_present']!r}"
    if 'reasoning_tokens' in meta:
        rt = meta['reasoning_tokens']
        if not _valid_count(rt):
            return f'reasoning_tokens is not a count: {rt!r}'
        if rt > 0:
            return f'reasoning_tokens {rt} > 0'
        return None
    prov = meta.get('provider') if isinstance(meta.get('provider'), str) and meta.get('provider').strip() else None
    if reports_tokens(prov):
        return f'reasoning_tokens is not reported by {prov or "the expected provider"}, which reports it'
    return None


def provider_reports_tokens(manifest_loader, expected_name):
    """`reports_tokens` for reasoning_breach: the provider name (the served one, else `expected_name`) looked up in the
    manifest's `reasoning_reporting` table (augment.backends.uniformity_manifest.reports_reasoning_tokens). Fail-closed:
    a manifest that cannot be read, or no name at all, counts as reporting."""
    def reports(served):
        name = served or expected_name
        if not name:
            return True
        try:
            from augment.backends import uniformity_manifest as UM
            return bool(UM.reports_reasoning_tokens(manifest_loader(), name))
        except Exception:                               # noqa: BLE001  (fail-closed: treated as reporting)
            return True
    return reports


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


class _ReasoningBreach:
    """P3 deliverable 6: a chat reply that breaches the reasoning contract in a cohort under it: recorded as an error
    receipt of kind reasoning-breach that KEEPS the reply's meta as evidence (keep_error_meta); the reply never reaches
    the simulation (it is neither usable nor unusable), its cost is settled from that meta like a billed reply, and the
    coordinator halts the directory (llm_runner.ReasoningBreach)."""
    __slots__ = ('is_ok', 'value', 'error', 'meta')

    class _E:
        kind = REASONING_BREACH

        def __init__(self, reason):
            self.reason = reason

    def __init__(self, reason, meta):
        self.is_ok = False; self.value = None; self.error = _ReasoningBreach._E(reason); self.meta = meta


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
        """Whether opportunity `oid` has a recorded reply."""
        return oid in self.rec

    def recorded_attempts(self, oid):
        """The failed attempts recorded for opportunity `oid`."""
        return self.rec[oid]['llm']['att']

    def recorded_rid(self, oid):
        """The request id of opportunity `oid`'s recorded reply, or None when the record has none."""
        return self.rec[oid]['llm'].get('rid')

    def replay(self, aid, oid, ps):
        """Opportunity `oid`'s recorded reply as a successful result; raises `ReplayMismatch` unless it was recorded for
        trader `aid` with the prompt hash `ps`."""
        rec = self.rec[oid]
        if rec['a'] != aid or rec['llm']['ps'] != ps:
            raise science().ReplayMismatch(f"opportunity {oid}: recorded prompt {rec['llm']['ps'][:12]} for trader "
                                           f"{rec['a']}, replayed {ps[:12]} for trader {aid}")
        return _Ok(rec['llm']['rp'], rec['llm'].get('meta'))

    def ask(self, aid, oid, ps, text):
        """Ask the live client, for an opportunity past the record; raises `ReplayMismatch` when there is no live
        client."""
        if self.live is None:
            raise science().ReplayMismatch(f'no recorded reply for opportunity {oid}')
        return self.live.ask(aid, oid, ps, text)


class _SealedClient:
    """What both custody modes do around one mediated call: the sealed backend's run seed and call identity, and the
    checks of a successful reply (an invalid response, round 7; a reasoning breach, P3 deliverable 6). `backend` is the
    client's view of the seal, never called for a model call; `profile` is the frozen model profile. Subclasses set all
    three in their constructors; the class defaults below only declare them."""
    backend = None                                      # the sealed backend (client custody) or its SealView
    profile = None                                      # the frozen model profile (a dict, set per instance)
    _manifest = None                                    # the uniformity manifest, loaded on first use

    @property
    def is_chat(self):
        """P3 deliverable 6: whether this client's backend is a chat model. Jev (the decisions-only model) is exempt from
        the reasoning check by kind: its profile carries the fixed instruction sentence (the same discriminator by which
        llm_runner.backend_for builds a JevBackend and the coordinator treats a backend as unpinned), or its backend is a
        JevBackend."""
        if 'jev_instruction' in self.profile:
            return False
        if isinstance(self.backend, SealView):
            return not self.backend.is_jev
        try:
            from augment.backends import openrouter as OR
            return not isinstance(self.backend, OR.JevBackend)
        except Exception:                               # noqa: BLE001  (no harness backend module: a chat client)
            return True

    def _expected_provider_name(self):
        """The pinned endpoint's provider name in the backend's frozen snapshot (the expected service), or None."""
        try:
            return self.backend._pinned_endpoints()[0].get('provider_name')
        except Exception:                               # noqa: BLE001  (unknown: reasoning_breach treats it as reporting)
            return None

    def _load_manifest(self):
        if self._manifest is None:
            from . import conformance as CF
            self._manifest = CF.load()
        return self._manifest

    def _breach(self, meta):
        return reasoning_breach(meta, provider_reports_tokens(self._load_manifest, self._expected_provider_name()))

    def bind_run(self, run_seed):
        fn = getattr(self.backend, 'bind_run', None)
        if fn is not None:
            fn(run_seed)

    def call_identity(self, aid, period, number):
        fn = getattr(self.backend, 'call_identity', None)
        return fn(aid, period, number) if fn is not None else contextlib.nullcontext()

    def _checked(self, res):
        """A mediated result, with a successful reply's metadata checked: an invalid response becomes an invalid-usage
        error, and, in a cohort under the reasoning contract, a chat reply that breaches it a reasoning-breach error."""
        if not getattr(res, 'is_ok', False):
            return res
        meta = getattr(res, 'meta', None)
        bad = invalid_response(meta)
        if bad:
            return _InvalidUsage(bad)
        # P3 deliverable 6: in a cohort under the reasoning contract (the caller's reasoning_scope), a chat reply that
        # breaches it becomes a reasoning-breach error receipt, its meta kept; Jev is exempt by kind.
        if _REASONING_CHECK.get() and self.is_chat:
            why = self._breach(meta)
            if why:
                return _ReasoningBreach(why, meta)
        return res


class MediatedClient(_SealedClient):
    """Client custody (Experiment 1's 0.1 driver). Each trader's calls go through the harness's mediation layer
    (augment.manager.CapabilityManager): one ModelAccess capability per trader, granted and held by this client; the
    backend is reached only through it. K12 (a): the backend is the harness's
    sealed backend (augment/backends/openrouter.py, `from_profile`), kept here as `backend` only for what the
    production layer asks of the seal itself (its digests for assert_session, the run seed, the call identity), never
    for a call. Errors come back as the harness's
    Ask errors (rate-limited, refused, backend-unavailable), which the decider treats as infrastructure. `profile`
    is the frozen model profile the backend implements. An optional per-trader budget is the harness's own: it
    counts successful mediated calls (a backend failure is not charged). restore_usage() charges a resumed client in
    that same unit, so a restart neither refreshes nor shrinks a trader's allowance. Paid runs set no per-trader
    budget; the run's call cap (all attempts) is the cost control. Endowment custody (EndowedClient) is the 0.2 mode."""
    def __init__(self, backend, profile, budget=None):
        from augment.manager import CapabilityManager
        self.manager = CapabilityManager(backend); self.caps = {}; self.budget = budget
        self.backend = backend
        self.profile = dict(profile); self.used = defaultdict(int)
        self._manifest = None

    def restore_usage(self, successes_by_aid):
        """Charge a resumed client with each trader's committed successful calls (`successes_by_aid`), so a restart
        neither refreshes nor shrinks a trader's budget."""
        for aid, k in successes_by_aid.items():
            self.used[aid] += k

    def ask(self, aid, oid, ps, text):
        """Ask through trader `aid`'s ModelAccess, granted on first use with its remaining budget; returns the checked
        mediated result."""
        cap = self.caps.get(aid)
        if cap is None:
            b = None if self.budget is None else max(0, self.budget - self.used[aid])
            cap = self.caps[aid] = self.manager.grant(aid, budget=b)
        return self._checked(cap.ask(text))          # inside the caller's call_identity, on this same thread


# ------------------------------------------------------------------------------------------------ endowment custody
class CustodyError(Exception):
    """Endowment custody (T2-5) refused: a missing or malformed per-trader budget, a trader asked for that holds no
    ModelAccess (a plain agent), the backend offered where only its seal is allowed, or a run bound twice. Raised before
    any request is journaled; not infrastructure, so the decider never retries it."""


def check_trader_budget(budget, budget_opt_out):
    """The @security condition on T2-5: a finite per-trader budget (a whole number of successful calls, at least 1) is
    required; the only alternative is an explicit opt-out whose reason the run's journal records
    (`limits.trader_budget_opt_out`). Not both."""
    if budget_opt_out is not None:
        if budget is not None:
            raise CustodyError('a per-trader budget and an opt-out from it were both given')
        if not isinstance(budget_opt_out, str) or not budget_opt_out.strip():
            raise CustodyError('an opt-out from the per-trader budget needs its reason, which the journal records')
        return
    if not (isinstance(budget, int) and not isinstance(budget, bool) and budget >= 1):
        raise CustodyError(f'endowment custody needs a finite per-trader budget (a whole number of calls, at least 1) '
                           f'or an explicit opt-out with its reason; got {budget!r}')


class SealView:
    """The production layer's view of a sealed backend in endowment custody: what it asks of the seal itself (the digests
    assert_session checks, the run seed, the call identity, the pinned endpoint, whether it is Jev), and no `answer`.
    The client holding it can bind the seal but cannot call the model; only the traders' handles can. Discipline, not a
    runtime boundary (augment/manager.py's honest ceiling): the view keeps the backend in a private slot."""
    __slots__ = ('_b', 'is_jev')

    def __init__(self, backend):
        self._b = backend
        try:
            from augment.backends import openrouter as OR
            self.is_jev = isinstance(backend, OR.JevBackend)
        except Exception:                               # noqa: BLE001  (no harness backend module: not Jev)
            self.is_jev = False

    params_digest = property(lambda self: getattr(self._b, 'params_digest', None))
    context_digest = property(lambda self: getattr(self._b, 'context_digest', None))
    run_seed = property(lambda self: getattr(self._b, 'run_seed', None))

    def bind_run(self, run_seed):
        fn = getattr(self._b, 'bind_run', None)
        if fn is not None:
            fn(run_seed)

    def call_identity(self, aid, period, number):
        fn = getattr(self._b, 'call_identity', None)
        return fn(aid, period, number) if fn is not None else contextlib.nullcontext()

    def _pinned_endpoints(self):
        return self._b._pinned_endpoints()


def endow_traders(agents, manager, budget=None, budget_opt_out=None):
    """The authority root's grant (the run's or the model's, never the client's): each of `agents` (the augmented
    traders; plain agents are not passed and get nothing) receives a ModelAccess from `manager` in its Endowment
    (`Endowment.augmented(model=...)`), with the per-trader budget (required, or an explicit opt-out). A trader already
    holding one is refused: a grant is never doubled."""
    check_trader_budget(budget, budget_opt_out)
    agents = list(agents)
    for a in agents:
        if a.endowment.has('model'):
            raise CustodyError(f'trader {a.aid} already holds a ModelAccess')
    for a in agents:
        a.endowment = a.endowment.augmented(model=manager.grant(a.aid, budget=budget))


class EndowedClient(_SealedClient):
    """Endowment custody (integration plan T2-5; augment/README.md, custody): each augmented trader holds its own
    ModelAccess in its Endowment, granted by the run or the model (endow_traders), and this client asks through that
    handle, looked up in the trader's endowment at every call. It holds no CapabilityManager, no handle and no backend
    (only a SealView), so it can neither grant, nor revoke, nor reach the model except as a trader's handle allows. The
    decider is unchanged around it: the request is journaled (and synced) before the handle is asked, the receipt
    before the reply is returned.
      * budget: required and finite (check_trader_budget); `budget_opt_out` (a reason) is the only alternative, and the
        decider records it in the journal's limits. The budget is the manager's own (successful calls only).
      * revocation: the holder of the manager (the run's driver) revokes a trader (`manager.revoke(aid)`); its next
        call is refused before the backend, which the decider records as an infrastructure attempt.
      * resumption: restore_usage() (before the run is attached) charges each trader's handle, once it is bound, with
        its committed successful calls (ModelAccess.charge), so a restart neither refreshes nor shrinks an allowance.
      * plain agents: a trader without a ModelAccess is refused (CustodyError) before any request is written.
      * whose turn it is: the client asks through the handle of whichever trader the scheduler names (`ctx['a']`, the
        run's choice of the opportunity), so it can ask on behalf of any augmented trader of the run. That is the same
        authority MediatedClient had (it granted every trader's handle itself); what changes is that each call spends
        that trader's own budget and is refused if that trader is revoked.
    `endow`, when given, is the run's one-shot grant (endowment_custody builds it): attaching the run calls it once with
    the run's augmented traders and then drops it. Without it, the traders' handles must already be in their
    endowments (the model granted them, as models/cda does), and bind_agents() binds them."""
    def __init__(self, seal, profile, budget=None, budget_opt_out=None, endow=None):
        check_trader_budget(budget, budget_opt_out)
        if not isinstance(seal, SealView):
            raise CustodyError('endowment custody takes the seal\'s view (SealView), never the backend itself')
        self.backend = seal; self.profile = dict(profile)
        self.budget = budget; self.budget_opt_out = budget_opt_out
        self._endow = endow; self._traders = None; self._owed = defaultdict(int)
        self._manifest = None

    def restore_usage(self, successes_by_aid):
        """Record each trader's committed successful calls (`successes_by_aid`), charged to its handle when the run's
        traders are bound; refused once they are bound."""
        if self._traders is not None:
            raise CustodyError('usage is restored before the run is attached')
        for aid, k in successes_by_aid.items():
            self._owed[aid] += k

    def attach_run(self, run):
        """Called by the decider when the run attaches it: an LLM arm's traders are the augmented ones (every trader of
        the run decides through the model); any other arm's are plain and get nothing."""
        agents = list(run.model.agents)
        self.bind_agents(agents, augmented=(agents if run.pol == 'llm' else []))

    def bind_agents(self, agents, augmented=None):
        """Bind the run's traders (once): the one-shot grant first, if any, to `augmented` (default: all of `agents`);
        then each trader's restored usage is charged to its handle."""
        if self._traders is not None:
            raise CustodyError('the client is already bound to a run\'s traders')
        agents = list(agents)
        endow, self._endow = self._endow, None
        if endow is not None:
            endow(agents if augmented is None else list(augmented))
        self._traders = {a.aid: a for a in agents}
        for aid, k in sorted(self._owed.items()):
            if k:
                self.handle(aid).charge(k)

    def handle(self, aid):
        """The trader's own ModelAccess, from its endowment (never cached here)."""
        from augment.manager import ModelAccess
        if self._traders is None:
            raise CustodyError('no run\'s traders are bound to the client')
        a = self._traders.get(aid)
        if a is None or not a.endowment.has('model'):
            raise CustodyError(f'trader {aid} holds no ModelAccess (a plain agent is never asked)')
        h = a.endowment.get('model')
        if not isinstance(h, ModelAccess):
            raise CustodyError(f'trader {aid}\'s model capability is not a ModelAccess')
        return h

    def check_custody(self, aid):
        """Before the decider journals a request: the trader must hold its handle."""
        self.handle(aid)

    def ask(self, aid, oid, ps, text):
        """Ask through trader `aid`'s own ModelAccess, looked up in its endowment; returns the checked mediated
        result."""
        return self._checked(self.handle(aid).ask(text))   # inside the caller's call_identity, on this same thread


def endowment_custody(backend, profile, budget=None, budget_opt_out=None):
    """The driver's constructor of endowment custody (the driver is the authority root): a CapabilityManager over the
    sealed backend, and an EndowedClient that sees only the seal and carries the one-shot grant into the run's
    traders. Returns (client, manager); the driver keeps the manager, for revocation, and gives the client to the run."""
    check_trader_budget(budget, budget_opt_out)
    from augment.manager import CapabilityManager
    manager = CapabilityManager(backend)

    def endow(agents):
        endow_traders(agents, manager, budget=budget, budget_opt_out=budget_opt_out)
    return EndowedClient(SealView(backend), profile, budget=budget, budget_opt_out=budget_opt_out, endow=endow), manager


# The names STABILITY.md documents as public (T2-8); appended at the end so no cited line moves.
__all__ = ['Decider', 'make', 'MediatedClient', 'EndowedClient', 'endowment_custody', 'RecordedClient', 'InfrastructureInterrupt', 'CustodyError', 'check_trader_budget']
