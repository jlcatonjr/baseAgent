#!/usr/bin/env python3
"""llm_runner.py v11, moved from Experiment 1's sim/ into the harness (K9 step 3, unchanged in behaviour then but for
K-c, a handle's kind instead of its class, and K-d, the approved plan recorded relative to the model directory) and
converged onto the harness in K12 (the sealed backends, the conformance gate and session assertion, the params digest,
the drift reader, endpoint_tariff, screening at both temperatures, R28; see K12-revision-breadcrumbs.md):
the paid-run coordinator and writer (spec Part B), one model at a time (round-6 and round-7 repairs:
production entry points that build their own clients and check their authorizations under the directory lock; a
screen recomputed from its record; cohorts binding handles, results, pilots and plans; pricing revisions bound to
every request; validated allocations, prices and usage; the expected service; protected diagnostic and extension
entry points; an execution transition for a new cohort).

Identity. A run is identified by its manifest: the model profile, the cell (world, arm, cap, grid spacing and, for
the temperature-zero robustness cells, the required temperature, as declared in the configuration's llm_cells), the phase,
the seed and the number of periods. The manifest is in the start event of the run's journal. A published result or
a journal whose identity differs from the request stops the writer; nothing is skipped or resumed under another
identity. Results are published only from the journal, after it has been reconciled and replayed from disk
(journal.finalize_journal), atomically, one file per run; runs.jsonl is rebuilt from them. Whether a run is a fixture
is recorded in its journal when it starts and is never upgraded at publication.

The coordinator (round 5). All runs of one model directory go through one Coordinator, which holds an exclusive
lock on the directory for as long as it lives, so no second process can run, publish or count in it. Runs are
executed by a pool of worker threads (workers = 1 is serial). Under one lock the coordinator:
  * admits a run only if the calls already recorded in the directory (every market journal and every screen or
    diagnostic call log, including runs set aside) plus the remaining call caps of all admitted runs fit under the
    model's call ceiling, and releases the reservation when the run ends;
  * reserves, before every request, a conservative dollar cost (the request's UTF-8 bytes, times the number of
    copies the backend sends, plus a fixed overhead, as input tokens, and the profile's maximum output tokens) against
    the model's dollar allocation, and settles it on the receipt at the provider's reported cost, or at the cost of
    the reported tokens, or at the reservation when neither is reported; a request without a receipt keeps its
    reservation. Every request and receipt records these amounts, and every receipt the source of its settled cost
    (reported, tokens, reservation, or denied when the harness refused the call before the provider), so the ledger
    is rebuilt from the records and estimated dollars are reported apart from reported ones;
  * compares the upstream provider and the model version in every receipt's metadata, each on its own, with the first
    ones reported in the directory; a reported value that differs halts the directory at once (the changed receipt is
    kept) until a resolution with its reason is recorded. A receipt that does not report a value (OpenRouter omits
    the served provider on some replies) neither fixes nor changes the recorded one; such receipts are counted in
    each run's published record. Runs on each side of a change are separate cohorts: the later cohort is descriptive
    unless a new prospective plan governs it.
The directory state (MODEL_STATE.json: the model, the call ceiling, the allocation and pricing rule, the first
provider, any halt and every amendment or resolution with its reason) is written atomically.

Process constraints (K12 step 3; D1: one process per model directory). The directory lock is a POSIX fcntl lock held
per process: it excludes other processes, not threads, so all the threads of one model's work share one Coordinator
(its RLock orders them), and two Coordinators of one directory in one process are not supported. The production layer
is bound to one simulation module per process (`baseagent.production.bind`), and the code identity is
composed once per process, so one process runs one simulation (one configuration), one model directory at a time. The
worker threads share nothing else that is mutable and global: each run builds its market with its own schedule
(ac_sim.market_model), each run has its own sealed backend bound to its run seed with a context-local call identity,
the reply validation is the backend's (no per-thread transport verdict), and the redaction secrets are the
coordinator's own.

Production entry points require their preconditions: run_pilot needs a passed reliability screen for the model;
run_confirmatory needs the model's approved frozen plan (its hash recorded by approve_plan and verified on
loading) and a passed screen, and takes its seeds only from the plan; run_robustness (K13, R34: the temperature-zero
cells, phase 'robustness') needs the passed temperature-zero screen; run_extensions (phase 'extension') needs only the
core screen. run_cell is the low-level interface the tests and entry points use."""
import os, json, glob, math, time, hashlib, threading, tempfile, fcntl
from concurrent.futures import ThreadPoolExecutor
from . import science, science_module
from . import service as SV
from . import calllog as CL
from . import identity as ID
from . import journal as J
from . import decider as DC
from . import plans as PLANS
from . import conformance as CF
from . import failure_labels as FL   # P3 step 5: descriptive labels of the screen's unusable replies (never the count)
from augment.backends import uniformity as U   # K12: the harness's receipt and manifest checks (pinned harness files)

S = science()                                   # the experiment's simulation (bound when ac_sim was imported)

CELLS = S.CFG['llm_cells']
RESULT_VERSION = 'v11'
MANIFEST_KEYS = ('model', 'cell', 'phase', 'seed', 'world', 'arm', 'tier', 'unconstrained', 'Q', 'grid_step', 'periods')
STATE = 'MODEL_STATE.json'
HANDLE_KINDS = frozenset({'market run', 'standalone'})
REASONING_LEDGER = 'REASONING_SET_ASIDE.jsonl'          # 0.2.7: one line per market run set aside for reasoning
REASONING_SET_ASIDE_SHARE = 0.05
_RERUN = object()                                      # 0.2.7: _run_task_once's signal that the run was set aside                       # 0.2.7: halt when a cell's set-asides exceed 5% of its planned runs   # K-c: ac_sim.Run.kind and calllog.CallLog.kind


class InvalidExecution(Exception):
    pass


class IdentityConflict(Exception):
    """The requested run is not the recorded one (another model, cell, phase, grid or number of periods)."""


class ProviderDrift(Exception):
    """A receipt names another upstream provider or model version than the model's first ones."""


class Halted(Exception):
    """The model directory is halted (a provider change) until a resolution is recorded."""


class AccountingHalt(Exception):
    """A receipt reported an invalid accounting value, or a settled cost above its request's reservation."""


class ReasoningBreach(Halted):
    """P3 deliverable 6 (harness-a12-v3): a chat reply in a cohort under the reasoning contract reported reasoning
    (reasoning_tokens > 0, reasoning_present not False, or a field the contract requires left unreported). The directory
    is halted; the receipt (an error receipt of kind reasoning-breach, its meta kept) and a halt record are on disk."""


# Provenance (P09): the run-level rule is Kevin Vallier's (the Experiment 1 PI), 22 Oct 2026.
class ReasoningSetAside(Exception):
    """0.2.7 (Experiment 1, the PI's run-level rule of 22 Oct 2026): a reply in a MARKET RUN reported reasoning.
    The run stops (the reply never reaches the market), its journal is set aside as 'reasoning' with a set_aside record,
    the case is counted in REASONING_SET_ASIDE.jsonl, and run_task starts a fresh run on the same seed. The directory is
    NOT halted, unless the cell's set-asides exceed REASONING_SET_ASIDE_SHARE of its planned runs. A standalone call
    (a screen, a diagnostic record) still halts the directory (ReasoningBreach)."""
    def __init__(self, where, reason):
        super().__init__(f'{where}: {reason}')
        self.where, self.reason = where, reason


class LedgerMismatch(Exception):
    """A receipt's recorded settled cost is not the one its metadata and reservation give."""


class SecretInReply(Exception):
    """A reply contains the API key: the receipt is not written (the request stays an attempt of unknown outcome)."""


class DirectoryBusy(Exception):
    """Another process holds the model directory."""


class PreconditionMissing(Exception):
    """A production entry point was called without its required artifact (a passed screen, an approved plan)."""


class NonConforming(PreconditionMissing):
    """K12 (e): the conformance gate refused: the uniformity manifest does not pass check_manifest under the approved
    policy pin, or the model's profile has no entry in it for the condition of the work (and is not a model the
    manifest declares outside itself)."""


class UnknownHandleKind(RuntimeError):
    """N4: a handle reached the coordinator's gate without a declared kind (HANDLE_KINDS)."""


PlanPathError = PLANS.PlanPathError   # B2: a plan path that may not be recorded (approve_plan) or resolved


# ------------------------------------------------------------------------------------------------ identity
def model_key(profile):
    """The model a directory belongs to: the profile without its temperature (the temperature-zero robustness cells
    are the same model and share its budget)."""
    return {k: v for k, v in profile.items() if k != 'temperature'}


def manifest(profile, cell, phase, seed, periods=None):
    c = CELLS[cell]
    if 'temperature' in c and profile.get('temperature') != c['temperature']:
        raise IdentityConflict(f"{cell} requires temperature {c['temperature']}; the profile has {profile.get('temperature')}")
    arm = S.resolve_arm(S.llm_arm(c['arm'], profile))
    return dict(model=dict(profile), cell=cell, phase=phase, seed=seed, world=c['world'], arm=c['arm'],
                tier=arm['tier'], unconstrained=arm['unconstrained'], Q=c['Q'], grid_step=c['grid_step'],
                periods=periods or S.CFG['periods_per_run'])


def manifest_of_start(start):
    run = start.get('run') or {}
    arm = start['arm']
    return dict(model=arm.get('model'), cell=run.get('cell'), phase=run.get('phase'), seed=start['seed'],
                world=start['world'], arm=arm['label'], tier=arm.get('tier'), unconstrained=arm['unconstrained'],
                Q=start['Q'], grid_step=start['grid_step'], periods=start['periods'])


def _key(m):
    return f"{m['cell']}_{m['phase']}_{m['seed']}"


def _differences(want, have):
    return {k: (want.get(k), have.get(k)) for k in MANIFEST_KEYS if want.get(k) != have.get(k)}


# ------------------------------------------------------------------------------------------------ files
def _write_atomic(path, obj):
    d = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(dir=d, prefix='.tmp-', suffix='.json')
    with os.fdopen(fd, 'w') as f:
        json.dump(obj, f, sort_keys=True, separators=(',', ':')); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)
    dfd = os.open(d, os.O_RDONLY)
    try:
        os.fsync(dfd)
    finally:
        os.close(dfd)


def _read_json(path):
    with open(path) as f:
        return json.load(f)


def _sha(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def _record_files(out_dir):
    """Every file in the directory that records model calls: market journals and call logs, including runs set aside
    (a torn tail's cut bytes are partial records and are not files of this kind)."""
    return sorted(p for p in glob.glob(os.path.join(out_dir, '*')) + glob.glob(os.path.join(out_dir, 'cohort*', '*'))
                  if ('.journal.jsonl' in p or '.calllog.jsonl' in p) and '.torn-' not in p)


def _current_record_files(out_dir):
    """The call records of the current cohort (earlier cohorts' records are kept in cohort<k>/ folders)."""
    return sorted(p for p in glob.glob(os.path.join(out_dir, '*'))
                  if ('.journal.jsonl' in p or '.calllog.jsonl' in p) and '.torn-' not in p)


def _secrets(registered=()):
    """The secrets a receipt is redacted of: those registered with one coordinator (the keys its client factories
    carry; K12 step 3: per coordinator, never a module-global set shared by every coordinator in the process) and the
    environment's key."""
    s = set(registered)
    if os.environ.get('OPENROUTER_API_KEY'):
        s.add(os.environ['OPENROUTER_API_KEY'])
    return [x for x in s if isinstance(x, str) and len(x) >= 8]


def _redact_meta(meta, secrets):
    """Replace every occurrence of a secret in the metadata's strings, dictionary keys included (round 7), in place
    (the event holds the same dict); a redacted key that would collide with an existing one gets a numbered suffix."""
    hit = False
    if isinstance(meta, dict):
        for k in list(meta):
            if isinstance(k, str) and any(s in k for s in secrets):
                nk = k
                for s in secrets:
                    nk = nk.replace(s, '***')
                base, i = nk, 1
                while nk in meta:
                    nk = f'{base}#{i}'; i += 1
                meta[nk] = meta.pop(k); k = nk; hit = True
            v = meta[k]
            if isinstance(v, str):
                for s in secrets:
                    if s in v:
                        v = v.replace(s, '***'); hit = True
                meta[k] = v
            elif isinstance(v, (dict, list)):
                hit = _redact_meta(v, secrets) or hit
    elif isinstance(meta, list):
        for i, v in enumerate(meta):
            if isinstance(v, str):
                for s in secrets:
                    if s in v:
                        v = v.replace(s, '***'); hit = True
                meta[i] = v
            elif isinstance(v, (dict, list)):
                hit = _redact_meta(v, secrets) or hit
    return hit


def service_verdict(meta, expected, pinned):
    """K12 (d): the drift reader's verdict on one successful receipt, as (missing, unexpected) field lists.

    `missing` is Kevin's unreported-identity rule, exactly (service.unreported_identity): a pinned backend may leave a
    field unreported (counted, not decisive); an unpinned one (the decisions-only model) must report both. `unexpected`
    comes from the harness's uniformity.check_receipt against the expected service (the snapshot's provider name, with
    the declared provider aliases, and the profile's slug): a REPORTED field that is not the expected one. Values count
    as reported only as non-empty strings after stripping (service.valid; round 7), so the strings are normalized before
    check_receipt sees them. Kevin's model rule also accepts a declared model alias and a -YYYY-MM-DD version suffix,
    which check_receipt does not know; a model check_receipt calls a mismatch is accepted when service.model_matches
    accepts it, so the verdict is the one the service rule gave before (service.unexpected_service). With no expected
    service (no execution identity recorded: fixtures) only `missing` applies."""
    meta = meta if isinstance(meta, dict) else {}
    missing = SV.unreported_identity(meta, pinned)
    if not expected:
        return missing, []
    plain = {f: (meta.get(f) if SV.valid(meta.get(f)) else None) for f in ('provider', 'model', 'system_fingerprint')}
    names = [expected['provider']] + [a for a in (expected.get('provider_aliases') or ()) if a != expected['provider']]
    v = U.check_receipt(plain, {'provider_names': names, 'slug': expected['model']}, require_report=not pinned)
    unexpected = [f for f in SV.FIELDS if f in v['mismatch'] and not (
        f == 'model' and SV.model_matches(plain['model'], expected['model'], expected.get('model_aliases') or ()))]
    return missing, unexpected


def require_verified():
    """The paid path's identity check (T5-1). The 0.2 driver (its CODE_ID carries identity.V02_SCHEMA):
    identity.require_paid_v02, which reads the declared commit, wheel SHA-256 and approval from the configuration
    file, checks the approval artifact and verifies the installed wheel and the recomputed identity; without a T5-1
    configuration and approval it refuses. An Experiment 2 driver (identity.EXP2_SCHEMA, P02):
    identity.require_paid_exp2, or, while the driver carries a `PILOT_SCOPE` (its planning pilot, X15),
    identity.require_pilot_exp2; while it carries a `CONFIRMATORY_SCOPE` (E2-12), identity.require_confirmatory_exp2;
    while it carries a `PROBE_SCOPE` (the throughput probe, X27), identity.require_probe_exp2. The scope only selects
    the check: each re-verifies everything on every client build, and refuses a malformed scope (@security,
    exp2-planning-pilot-gate-2026-11-20, C1). With no scope set, an Experiment 2 production client is refused (E2-12
    condition 1). Otherwise the 0.1 check (identity.require_verified_harness), unchanged."""
    try:
        S = science()
    except RuntimeError:
        S = None
    cid = getattr(S, 'CODE_ID', None)
    if isinstance(cid, dict) and cid.get('identity') == ID.V02_SCHEMA:
        return ID.require_paid_v02(S)
    if isinstance(cid, dict) and cid.get('identity') == ID.EXP2_SCHEMA:
        if getattr(S, 'PILOT_SCOPE', None) is not None:
            return ID.require_pilot_exp2(S)       # X15: the planning pilot's own complete check
        if getattr(S, 'CONFIRMATORY_SCOPE', None) is not None:
            return ID.require_confirmatory_exp2(S)    # E2-12: require_paid_exp2, then the approved plan, every build
        if getattr(S, 'PROBE_SCOPE', None) is not None:
            return ID.require_probe_exp2(S)           # X27: the throughput probe's own complete check
        # E2-12 (@security, e2-12-confirmatory-runner-design-2026-11-23, condition 1): an Experiment 2 production
        # client is built only inside a scope, so the ledger gate and the plan binding cannot be left out
        raise RuntimeError('paid runs refuse: an Experiment 2 production client is built only by the planning '
                           "pilot's, the confirmatory runner's or the throughput probe's entry point (no scope is set)")
    return ID.require_verified_harness()


def run_trader_budget():
    """T5-1-c: the per-trader budget of a market run in endowment custody, from the bound driver's configuration
    (`llm.trader_budget_paid`, a whole number of successful calls). v16 declares 100, the most opportunities a trader
    can have in a run (20 quote turns x 5 periods, one per turn), so it never stops a legitimate run. A configuration
    without it is refused (decider.check_trader_budget)."""
    b = (S.CFG.get('llm') or {}).get('trader_budget_paid')
    DC.check_trader_budget(b, None)
    return b


def canonical(profile):
    """A deep, JSON-plain, frozen copy of a model profile."""
    return json.loads(json.dumps(profile, sort_keys=True))


def code_sha():
    return hashlib.sha256(S.canon(S.CODE_ID).encode()).hexdigest()


def recorded_usage(out_dir):
    """(requests, dollars) recorded in all of the directory's call records. A receipt's settled cost counts; a request
    without a receipt counts its reservation."""
    calls, usd = 0, 0.0
    for p in _record_files(out_dir):
        recs, _, _ = J.scan_journal(p)
        cost = {r['rid']: r.get('cost', 0.0) for r in recs if r.get('j') == 'recv'}
        for q in (r for r in recs if r.get('j') == 'req'):
            calls += 1
            usd += cost[q['rid']] if q['rid'] in cost else q.get('reserve', 0.0)
    return calls, usd


def recorded_attempts(out_dir):
    return recorded_usage(out_dir)[0]


def _set_aside_target(path, why):
    """The name _set_aside will give `path`: the first free `<path>.<why>-<k>`."""
    k = 1
    while os.path.exists(f'{path}.{why}-{k}'):
        k += 1
    return f'{path}.{why}-{k}'


def _set_aside(path, why):
    target = _set_aside_target(path, why)
    os.replace(path, target)
    return target


def reasoning_set_asides(out_dir):
    """0.2.7: the market runs set aside for reasoning, from REASONING_SET_ASIDE.jsonl (every cohort), in order."""
    path = os.path.join(out_dir, REASONING_LEDGER)
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def _reasoning_marker(recs):
    """0.2.7: the set_aside record a market run's journal carries when a reply in it reported reasoning, or None."""
    for r in recs:
        if r.get('j') == 'set_aside' and r.get('why') == 'reasoning':
            return r
    return None


def _unstarted(jpath):
    """A journal the process left before its first model call: no request and no end."""
    recs, _, _ = J.scan_journal(jpath)
    return not any(r.get('j') == 'req' or r.get('k') == 'end' for r in recs)


# ------------------------------------------------------------------------------------------------ the directory state
def load_state(out_dir):
    p = os.path.join(out_dir, STATE)
    return _read_json(p) if os.path.exists(p) else None


def _cost_of(pricing, text):
    tokens_in = len(text.encode()) * pricing.get('input_copies', 1) + pricing.get('overhead_tokens', 64)
    return (tokens_in * pricing['input_usd_per_mtok'] + pricing['max_output_tokens'] * pricing['output_usd_per_mtok']) / 1e6


COST_SOURCES = ('reported', 'tokens', 'reservation', 'denied', 'invalid')


def _valid_usd(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0


def _valid_tokens(v):
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def _settle_receipt(pricing, reserve, recv):
    """(settled cost, its source), round 6: an invalid accounting value (negative, not finite, a non-integer token
    count) keeps the reservation ('invalid'); the provider's reported cost ('reported'); else the tokens, only when
    every priced component is reported ('tokens'); else nothing for a call the harness refused before the provider
    was reached ('denied'); else the reservation ('reservation'). An unreported priced component is never read as
    zero."""
    meta = recv.get('meta') if isinstance(recv.get('meta'), dict) else {}
    if meta.get('usage_invalid'):
        return reserve, 'invalid'                                      # K12 (f): named invalid by the sealed backend
    acct = {k: meta[k] for k in ('cost', 'prompt_tokens', 'completion_tokens') if k in meta}
    if any(not (_valid_usd(v) if k == 'cost' else _valid_tokens(v)) for k, v in acct.items()):
        return reserve, 'invalid'
    if 'cost' in acct:
        return float(acct['cost']), 'reported'
    need = [k for k, price in (('prompt_tokens', pricing['input_usd_per_mtok']),
                               ('completion_tokens', pricing['output_usd_per_mtok'] if pricing.get('max_output_tokens') else 0))
            if price > 0]
    if acct and all(k in acct for k in need):
        return (acct.get('prompt_tokens', 0) * pricing['input_usd_per_mtok']
                + acct.get('completion_tokens', 0) * pricing['output_usd_per_mtok']) / 1e6, 'tokens'
    if 'err' in recv and recv['err'].get('kind') == 'invalid-usage':
        return reserve, 'invalid'                                      # caught by the mediated client (round 7; K12 (f))
    if 'err' in recv and recv['err'].get('kind') == DC.REASONING_BREACH:
        return reserve, 'reservation'          # P3 deliverable 6: billed; its kept meta settled it above if it could
    if 'err' in recv and recv['err'].get('kind') in J.MEDIATION_DENIALS:
        return 0.0, 'denied'                                           # denied before the provider was reached
    return reserve, 'reservation'


def _settled_cost(pricing, reserve, recv):
    return _settle_receipt(pricing, reserve, recv)[0]


def recorded_usage_by_source(out_dir):
    """The directory's dollars by the source of each settled cost, and the requests without a receipt (which keep
    their reservation). The total equals recorded_usage's; 'reported' is the only part the provider stated."""
    out = {s: dict(receipts=0, usd=0.0) for s in COST_SOURCES + ('unlabelled',)}
    out['no_receipt'] = dict(requests=0, usd=0.0)
    for p in _record_files(out_dir):
        recs, _, _ = J.scan_journal(p)
        recv = {r['rid']: r for r in recs if r.get('j') == 'recv'}
        for q in (r for r in recs if r.get('j') == 'req'):
            r = recv.get(q['rid'])
            if r is None:
                out['no_receipt']['requests'] += 1; out['no_receipt']['usd'] += q.get('reserve', 0.0)
                continue
            src = r.get('cost_source', 'unlabelled')
            out[src]['receipts'] += 1; out[src]['usd'] += r.get('cost', 0.0)
    return out


PRICING_RATES = ('input_usd_per_mtok', 'output_usd_per_mtok')
PRICING_COUNTS = {'max_output_tokens': 0, 'input_copies': 1, 'overhead_tokens': 0}


def validate_pricing(p):
    """Round 7: a pricing recipe's rates must be finite and nonnegative numbers, its limits whole numbers (input copies
    at least 1); anything else is refused before any request."""
    if not isinstance(p, dict) or set(p) != set(PRICING_RATES) | set(PRICING_COUNTS):
        raise ValueError(f'a pricing recipe needs exactly {sorted(set(PRICING_RATES) | set(PRICING_COUNTS))}')
    for k in PRICING_RATES:
        if not _valid_usd(p[k]):
            raise ValueError(f'pricing {k} must be a finite, nonnegative number, not {p[k]!r}')
    for k, lo in PRICING_COUNTS.items():
        if not (isinstance(p[k], int) and not isinstance(p[k], bool) and p[k] >= lo):
            raise ValueError(f'pricing {k} must be a whole number of at least {lo}, not {p[k]!r}')
    return p


def _valid_allocation(a):
    return _valid_usd(a) and a > 0


def _handle_journal(run):
    """P3 deliverable 6: the journal a handle writes its records into (a market run's decider journal, a call log's
    record), or None."""
    if run is None:
        return None
    if getattr(run, 'kind', None) == 'market run':
        return getattr(getattr(run, 'decider', None), 'journal', None)
    return getattr(run, 'journal', None)


class Coordinator:
    def __init__(self, out_dir, profile, call_ceiling=None, allocation_usd=None, pricing=None, amend_reason=None,
                 fixture_contract=None):
        os.makedirs(out_dir, exist_ok=True)
        self.out_dir = out_dir
        self._lockf = open(os.path.join(out_dir, 'LOCK'), 'a')
        try:
            fcntl.flock(self._lockf.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            self._lockf.close()
            raise DirectoryBusy(f'{out_dir} is held by another process')
        self.lock = threading.RLock()
        st = load_state(out_dir)
        if st is not None and st['model'] != model_key(profile):
            self.close()
            raise IdentityConflict(f"{out_dir} belongs to model {st['model']}, not {model_key(profile)}")
        try:
            if pricing is not None:
                validate_pricing(pricing)
            if allocation_usd is not None and not _valid_allocation(allocation_usd):
                raise ValueError(f'the allocation must be a finite, positive number of dollars, not {allocation_usd!r}')
            if call_ceiling is not None and not (isinstance(call_ceiling, int) and not isinstance(call_ceiling, bool)
                                                 and call_ceiling >= 0):
                raise ValueError('the call ceiling must be a whole number')
        except ValueError:
            self.close(); raise
        if st is None:
            st = dict(model=model_key(profile), call_ceiling=call_ceiling, allocation_usd=allocation_usd,
                      pricing=pricing, pricing_revisions=[pricing] if pricing is not None else [], served_by=None,
                      halt=None, amendments=[], resolutions=[], approved_plan=None, cohort=1, execution=None,
                      extension_execution=None, parallel_runs=[])
        else:
            st.setdefault('pricing_revisions', [st['pricing']] if st.get('pricing') is not None else [])
            for k, v in (('call_ceiling', call_ceiling), ('allocation_usd', allocation_usd), ('pricing', pricing)):
                if v is not None and v != st.get(k):
                    if not amend_reason:
                        self.close()
                        raise IdentityConflict(f'the recorded {k} is {st.get(k)}; changing it to {v} needs a recorded reason')
                    if k == 'pricing' and st.get('pricing') is None and any(
                            any(r.get('j') == 'req' for r in J.scan_journal(p)[0]) for p in _record_files(out_dir)):
                        self.close()
                        raise IdentityConflict('pricing cannot be added to a directory that already has unpriced calls')
                    st['amendments'].append(dict(field=k, previous=st.get(k), value=v, reason=amend_reason, wall=time.time()))
                    st[k] = v
                    if k == 'pricing':
                        st['pricing_revisions'].append(v)          # a new revision; earlier requests keep theirs
        if st.get('allocation_usd') is not None and not st.get('pricing'):
            self.close()
            raise IdentityConflict('a dollar allocation needs a pricing rule')
        for k, v in (('cohort', 1), ('execution', None), ('extension_execution', None), ('parallel_runs', [])):
            st.setdefault(k, v)
        self.state = st
        self.pinned = 'jev_instruction' not in profile                # the chat backend pins its provider; Jev cannot
        self._manifest = None                                         # the uniformity manifest, loaded on first use
        self._save()
        try:
            self._rebuild()
            if fixture_contract is not None:                     # AC-G1 item 5: a fixture cohort's marker, at its start
                self.record_fixture_contract(fixture_contract)
        except BaseException:
            self.close(); raise
        self.calls_recorded, self.usd_recorded = recorded_usage(out_dir)
        self.reserved_calls, self.inflight_usd, self.owners = 0, 0.0, set()
        self.standalone_inflight = 0
        self.planned = {}                 # 0.2.7: {(cell, phase): planned runs}, set by run() from its task list
        self.sessions = None              # K12 (b): {condition: the conformance gate's session spec}, set by the gate
        self.secrets = set()              # K12 step 3: the keys of this coordinator's client factories (register_secrets)

    def _unreachable_tariff(self):
        """F4: whether the production model's pinned tariff has a component R28 classifies unreachable (None-safe; read
        once from the execution identity's profile and its frozen snapshot)."""
        if not hasattr(self, '_r28'):
            prof = (self.state.get('execution') or {}).get('profile')
            try:
                from augment.backends import openrouter as OR
                pr = OR.endpoint_tariff(OR.load_snapshot(prof['slug']), prof['provider']) if prof else {}
            except Exception:                                   # noqa: BLE001  (no production identity: no flag)
                pr = {}
            self._r28 = any(k in TARIFF_UNREACHABLE for k in pr)
        return self._r28

    def register_secrets(self, client_factory):
        """Register the keys a client factory (client_for(key=...)) or a standalone client carries (`secrets`) for this
        coordinator's redaction."""
        keys = getattr(client_factory, 'secrets', ())
        if keys:
            with self.lock:
                self.secrets |= set(keys)

    def expect_sessions(self, specs):
        """K12 (b): the sessions production work in this directory must run under, {condition: (spec, profile)}, from
        the conformance gate. Here, in the coordinator's thread, each profile's sealed backend (built offline) must
        match its spec (uniformity.assert_session); every worker then asserts its own backend, bound to its run's seed,
        before its first call (run_task). Fixture runs are not asserted."""
        checked = {}
        for cond, (spec, prof) in specs.items():
            if spec.get('condition') != cond:
                raise NonConforming(f'the session spec for {cond!r} names condition {spec.get("condition")!r}')
            CF.assert_session(backend_for(prof), spec)
            checked[cond] = spec
        with self.lock:
            self.sessions = dict(self.sessions or {}, **checked)

    def assert_worker_session(self, client, condition, run_seed):
        """K12 (b), in the worker's thread: the client's sealed backend, bound to `run_seed`, is the session the gate
        admitted for `condition` (its params_digest and context_digest, and the run seed); raises before any call."""
        with self.lock:
            spec = (self.sessions or {}).get(condition)
        if spec is None:
            raise NonConforming(f'no conformance session was admitted for condition {condition!r}')
        be = getattr(DC._live(client), 'backend', None)
        if be is None:
            raise U.UniformityError('the production client exposes no sealed backend to assert')
        return CF.assert_session(be, spec, run_seed=run_seed)

    def _rebuild(self):
        """Rounds 6 and 7: whenever the directory is opened, the ledger and the service identity are recomputed from
        every record. Every priced request must carry its pricing revision and a reservation, and its receipt the
        settled cost and its source: the settlement is recomputed under that revision only, and a missing field stops
        the reconciliation (LedgerMismatch), in every cohort. The successful receipts of the current cohort must
        satisfy the one service-identity rule (and, from an unpinned backend, report both fields), must be the expected
        service when the model's execution identity names one, and no receipt of the current cohort may carry an
        accounting halt (an earlier cohort's was resolved when that cohort ended). A violation halts the
        directory before any work, so a process stopped between a receipt's durable write and its check cannot carry
        a change or an unchecked cost into a resumed run."""
        revs = self.state.get('pricing_revisions') or []
        expected = (self.state.get('execution') or {}).get('expected_service')
        current = set(_current_record_files(self.out_dir))
        # P3 deliverable 6: only a cohort recorded under the reasoning contract
        check_reasoning = self.reasoning_check()
        pairs, problems = [], []
        for p in _record_files(self.out_dir):
            recs, _, _ = J.scan_journal(p)
            set_aside = _reasoning_marker(recs) is not None          # 0.2.7: a run set aside for reasoning is resolved
            reqs = {r['rid']: r for r in recs if r.get('j') == 'req'}
            for q in reqs.values():
                if revs and 'pricing_rev' not in q:
                    raise LedgerMismatch(f"{os.path.basename(p)} request {q['rid']}: no pricing revision in a priced directory")
                if 'pricing_rev' in q and not (isinstance(q['pricing_rev'], int) and 0 <= q['pricing_rev'] < len(revs)):
                    raise LedgerMismatch(f"{os.path.basename(p)} request {q['rid']}: unknown pricing revision {q['pricing_rev']!r}")
            for r in recs:
                if r.get('j') != 'recv':
                    continue
                q = reqs.get(r.get('rid')) or {}
                if 'pricing_rev' in q:
                    if 'cost' not in r or 'cost_source' not in r or 'reserve' not in q:
                        raise LedgerMismatch(f"{os.path.basename(p)} receipt {r.get('rid')}: a priced call without its "
                                             "reservation, settled cost or source")
                    c, src = _settle_receipt(revs[q['pricing_rev']], q['reserve'], r)
                    if abs(c - r['cost']) > 1e-12 or r['cost_source'] != src:
                        raise LedgerMismatch(f"{os.path.basename(p)} receipt {r.get('rid')}: the recorded cost {r['cost']} "
                                             f"({r['cost_source']}) is not the one its metadata and pricing revision give")
                if p not in current:                     # earlier cohorts: in the ledger, resolved, never a new halt
                    continue
                if r.get('usage_invalid') or r.get('bound_exceeded') or r.get('usage_unreachable') or \
                        (r.get('err') or {}).get('kind') == 'invalid-usage':
                    problems.append(f"{os.path.basename(p)} receipt {r.get('rid')}: an accounting halt")
                if (r.get('err') or {}).get('kind') == DC.REASONING_BREACH and not set_aside:
                    problems.append(f"{os.path.basename(p)} receipt {r.get('rid')}: a reasoning breach")
                if 'err' in r:
                    continue
                why = self._reasoning_breach_of(r) if check_reasoning and not set_aside else None
                if why:                                  # the second layer, on reopening: an unchecked receipt
                    problems.append(f"{os.path.basename(p)} receipt {r.get('rid')}: a reasoning breach ({why})")
                meta = r.get('meta') if isinstance(r.get('meta'), dict) else None
                missing, unexpected = service_verdict(meta, expected, self.pinned)          # K12 (d)
                if missing:
                    problems.append(f"{os.path.basename(p)} receipt {r.get('rid')}: no reported {missing} from an unpinned backend")
                pair = [meta.get('provider'), meta.get('model')] if meta else [None, None]
                if unexpected:
                    problems.append(f"{os.path.basename(p)} receipt {r.get('rid')}: served by {pair}, not the expected {expected}")
                pairs.append(pair)
        conflict = SV.service_conflicts([pairs])
        if conflict:
            problems.append(f'the records of this cohort report conflicting {conflict}')
        if problems and not self.state.get('halt'):
            self.state['halt'] = dict(reason='found when the directory was opened: ' + '; '.join(problems[:3]),
                                      at='opening the directory', wall=time.time())
        if not conflict:
            rep = SV.reported(pairs)
            first = dict(self.state.get('served_by') or {'provider': None, 'model': None})
            for f, vals in rep.items():
                if vals and first.get(f) is None:
                    first[f] = sorted(vals)[0]
            self.state['served_by'] = first if any(first.values()) else self.state.get('served_by')
        self._save()

    def halted(self):
        with self.lock:
            return bool(self.state.get('halt'))

    def current_cohort(self):
        with self.lock:
            return self.state.get('cohort', 1)

    def reasoning_check(self):
        """P3 deliverable 6: whether the current cohort is under the reasoning contract, i.e. an execution identity
        recorded in it (the core one or the temperature-zero one) names a harness contract (decider.HARNESS_CONTRACT, a
        monotonic integer recorded by execution_identity) of at least decider.REASONING_CHECK_FROM. A cohort recorded
        without it (harness-a12-v2 and earlier) is never judged by the check. A fixture cohort (no execution identity) is
        judged when it recorded the contract at its start (FIXTURE_KEY, record_fixture_contract: AC-G1 item 5, from
        Kevin's v13 switch-over); an unmarked fixture cohort is not. The fixture marker can only turn the check on, and it
        never coexists with an execution identity (record_fixture_contract and record_execution refuse each other), so a
        production cohort's verdict is its execution identity's alone. The verdict reaches each call through
        decider.reasoning_scope."""
        with self.lock:
            for key in tuple(EXECUTION_KEYS.values()) + (FIXTURE_KEY,):
                if _under_contract((self.state.get(key) or {}).get('harness_contract')):
                    return True
            return False

    def record_fixture_contract(self, contract):
        """AC-G1 item 5: record, at the start of a fixture cohort, the harness contract its scripted replies are written
        to (an integer, at most decider.HARNESS_CONTRACT; pass DC.HARNESS_CONTRACT), so that reasoning_check judges the
        cohort's replies. Refused (IdentityConflict) in a cohort that recorded an execution identity (a production
        cohort), in a cohort that already recorded calls without the marker (an old fixture directory reopened is never
        re-judged: start a new cohort), and when another contract is already recorded. Recording the same contract
        again is a no-op. The marker is withdrawn by the next cohort (_new_cohort), like the execution identities."""
        if not (isinstance(contract, int) and not isinstance(contract, bool) and 1 <= contract <= DC.HARNESS_CONTRACT):
            raise ValueError(f'the fixture contract must be a whole number from 1 to {DC.HARNESS_CONTRACT} '
                             f'(decider.HARNESS_CONTRACT), not {contract!r}')
        with self.lock:
            have = self.state.get(FIXTURE_KEY)
            if have is not None:
                if have.get('harness_contract') != contract:
                    raise IdentityConflict(f"this cohort recorded fixture contract {have.get('harness_contract')}, "
                                           f'not {contract}')
                return
            if any(self.state.get(k) is not None for k in EXECUTION_KEYS.values()):
                raise IdentityConflict('this cohort recorded an execution identity (a production cohort): a fixture '
                                       'contract cannot be recorded in it')
            if any(any(r.get('j') == 'req' for r in J.scan_journal(p)[0]) for p in _current_record_files(self.out_dir)):
                raise IdentityConflict('this cohort already recorded calls without a fixture contract: it is recorded '
                                       'only at a cohort\'s start (new_cohort starts the next one)')
            self.state[FIXTURE_KEY] = dict(harness_contract=contract, cohort=self.state.get('cohort', 1),
                                           wall=time.time())
            self._save()

    def _expected_provider_name(self):
        for key in EXECUTION_KEYS.values():
            name = ((self.state.get(key) or {}).get('expected_service') or {}).get('provider')
            if name:
                return name
        return None

    def _reasoning_breach_of(self, recv):
        """The second layer (after_receipt, _rebuild): the reason a successful chat receipt breaches the reasoning
        contract, or None. The caller decides whether the cohort is under it; Jev (an unpinned backend) is exempt."""
        if not self.pinned or 'err' in recv:
            return None
        return DC.reasoning_breach(recv.get('meta'),
                                   DC.provider_reports_tokens(self._load_manifest, self._expected_provider_name()))

    def _load_manifest(self):
        if self._manifest is None:
            self._manifest = CF.load()
        return self._manifest

    def record_execution(self, ident, key='execution'):
        """The model's execution identity (the frozen profile, the backend's effective settings, the snapshot's
        content hash, the expected service, the pricing recipe and the simulation identity), recorded once per
        cohort; a different one is refused (a code correction starts a new cohort: new_cohort)."""
        with self.lock:
            if self.state.get(FIXTURE_KEY) is not None:
                raise IdentityConflict(f'this cohort recorded a fixture contract: the {key} identity of a production '
                                       'run cannot be recorded in it')
            if self.state.get(key) is None:
                self.state[key] = ident; self._save()
            elif self.state[key] != ident:
                raise IdentityConflict(f'the {key} identity differs from the one recorded in this cohort: '
                                       + str(_differences(self.state[key], ident))[:300])

    def close(self):
        try:
            fcntl.flock(self._lockf.fileno(), fcntl.LOCK_UN)
        finally:
            self._lockf.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _save(self):
        _write_atomic(os.path.join(self.out_dir, STATE), self.state)

    # ---------------------------------------------------------------- the gate the decider calls for a run (decider.Decider)
    @staticmethod
    def _is_market_run(run):
        """K-c: a handle is a market run by its declared kind, not by its class (a call log is a standalone handle).
        N4: fail closed: a handle that declares no kind, or another one, raises UnknownHandleKind (it would otherwise
        pass as standalone and skip the cohort gate of a market run); the gate before a request turns that into a
        refusal (no call is made), as for a halt or a stale cohort."""
        kind = getattr(run, 'kind', None)
        if kind not in HANDLE_KINDS:
            raise UnknownHandleKind(f'a handle of kind {kind!r} reached the coordinator; the declared kinds are '
                                    f'{sorted(HANDLE_KINDS)}')
        return kind == 'market run'

    def _handle_cohort(self, run):
        if self._is_market_run(run):
            return (getattr(run, 'run_info', None) or {}).get('cohort', 1)
        return getattr(run, 'cohort', None)

    def before_request(self, run, rid, text):
        """The gate before every request: a halt or a handle from an earlier cohort refuses; a standalone call (screen
        or diagnostic record) must fit under the call ceiling with the admitted runs' reserved caps and is counted at
        once; with a pricing recipe the conservative dollar reservation is always recorded, under the revision in
        force, and must fit under the allocation when one is set."""
        with self.lock:
            if self.state.get('halt'):
                return None
            try:
                self._is_market_run(run)
            except UnknownHandleKind:
                return None                                   # N4: an undeclared handle is refused, never admitted
            cohort = self._handle_cohort(run)
            if cohort is not None and cohort != self.state.get('cohort', 1):
                return None
            standalone = not self._is_market_run(run)
            ceiling = self.state.get('call_ceiling')
            if standalone and ceiling is not None and self.calls_recorded + self.reserved_calls + 1 > ceiling:
                return None
            extra = {}
            if self.state.get('pricing') is not None:
                r = _cost_of(self.state['pricing'], text)
                if self.state.get('allocation_usd') is not None and \
                        self.usd_recorded + self.inflight_usd + r > self.state['allocation_usd']:
                    return None
                self.inflight_usd += r
                extra = {'reserve': r, 'pricing_rev': len(self.state['pricing_revisions']) - 1}
            if standalone:
                self.calls_recorded += 1                      # the request is written next: an attempt from now on
                self.standalone_inflight += 1
            return extra

    def settle(self, run, req, recv):
        """Settles the receipt before it is written: redacts a secret found in its metadata (keys and values, in place,
        so the event holds the same redacted dict), refuses a reply containing one, settles the cost under the
        request's own pricing revision, and marks an invalid accounting value or a settled cost above the reservation,
        which after_receipt or after_error turns into a halt."""
        with self.lock:
            secrets = _secrets(self.secrets)
        out = {}
        if unreachable_usage(recv.get('meta')):
            out['usage_unreachable'] = True              # R28: usage the seal cannot trigger; after_receipt halts
        if secrets:
            if isinstance(recv.get('reply'), str) and any(s in recv['reply'] for s in secrets):
                raise SecretInReply('a reply contained the API key; its receipt was not written')
            if _redact_meta(recv.get('meta'), secrets):
                out['redacted'] = True
        with self.lock:
            if not self._is_market_run(run):
                self.standalone_inflight = max(0, self.standalone_inflight - 1)
            if 'pricing_rev' not in req:
                return out
            r = req.get('reserve', 0.0)
            c, src = _settle_receipt(self.state['pricing_revisions'][req['pricing_rev']], r, recv)
            self.inflight_usd -= r; self.usd_recorded += c
            out.update(cost=c, cost_source=src)
            if src != 'reported' and 'err' not in recv and self._unreachable_tariff():
                # F4 (flag, no halt): the R28 cost guard sees a cache-write, web-search or modality surcharge only in
                # the provider's reported cost; a 'tokens' or 'reservation' settlement of a model whose tariff has
                # unreachable components cannot see it, so the receipt says so.
                out['cost_unreported_r28'] = True
            if src == 'invalid':
                out['usage_invalid'] = True
            if src in ('reported', 'tokens') and c > r + 1e-12:
                out['bound_exceeded'] = True
            return out

    def _stop_for_reasoning(self, reason, where, run, recv):
        """0.2.7: a reasoning breach. In a market run the run stops and is set aside (ReasoningSetAside; run_task
        records it, checks the cap and reruns the seed): a set_aside record is written into the run's journal first, so
        a process stopped before the move is resolved the same way. A standalone call halts the directory, as before."""
        if run is not None and self._is_market_run(run):
            j = _handle_journal(run)
            if j is not None:
                j.write({'j': 'set_aside', 'why': 'reasoning', 'rid': (recv or {}).get('rid'), 'reason': reason,
                         'at': where, 'wall': time.time()})
            raise ReasoningSetAside(where, reason)
        self._halt(reason, where, ReasoningBreach, run=run, recv=recv)

    def _halt(self, reason, where, exc, run=None, recv=None):
        self.state['halt'] = dict(reason=reason, at=where, wall=time.time())
        if exc is ReasoningBreach:
            # P3 deliverable 6: this kind is named in the directory state and recorded in the handle's own journal (a
            # halt record beside the receipt, whose meta is the evidence); the record is written before the raise.
            self.state['halt']['kind'] = DC.REASONING_BREACH
            j = _handle_journal(run)
            if j is not None:
                j.write({'j': 'halt', 'kind': DC.REASONING_BREACH, 'rid': (recv or {}).get('rid'), 'reason': reason,
                         'at': where, 'wall': self.state['halt']['wall']})
        self._save()
        raise exc(f'{where}: {reason}')

    def after_error(self, run, recv):
        """After an error receipt is on disk (round 7): an invalid response caught by the mediated client (a present usage
        field that is invalid, or decisions-model probabilities outside the offered options) halts the directory,
        whether or not the directory is priced."""
        if recv.get('usage_invalid') or (recv.get('err') or {}).get('kind') == 'invalid-usage':
            where = f"{(getattr(run, 'run_info', None) or {}).get('cell')} seed {getattr(run, 'seed', None)}, request {recv['rid']}"
            with self.lock:
                self._halt(f"invalid usage reported: {(recv.get('err') or {}).get('detail')}", where, AccountingHalt)
        if (recv.get('err') or {}).get('kind') == DC.REASONING_BREACH:
            # P3 deliverable 6: the mediated client caught a reasoning breach (its receipt keeps the meta); the reply
            # never reached the simulation. The directory halts, and a halt record goes into the handle's journal.
            where = f"{(getattr(run, 'run_info', None) or {}).get('cell')} seed {getattr(run, 'seed', None)}, request {recv['rid']}"
            with self.lock:
                self._stop_for_reasoning(f"reasoning breach: {(recv.get('err') or {}).get('detail')}", where, run, recv)

    def after_receipt(self, run, recv):
        """After a successful receipt is on disk: an accounting halt (an invalid value, a settled cost above its
        reservation), then the one service-identity rule (service.py): the served provider and the model version,
        each on its own, against the first ones reported in this cohort and, when the execution identity names one,
        against the expected service. A value the receipt does not report neither fixes nor changes the recorded one,
        unless the backend is unpinned (the decisions-only model), which must report both; a reported value that
        differs halts the directory. A receipt from a handle of an earlier cohort never sets this cohort's baseline."""
        meta = recv.get('meta') if isinstance(recv.get('meta'), dict) else None
        where = f"{(getattr(run, 'run_info', None) or {}).get('cell')} seed {getattr(run, 'seed', None)}, request {recv['rid']}"
        with self.lock:
            acct = [x for x, flag in (('an invalid accounting value', recv.get('usage_invalid')),
                                      (f"a settled cost {recv.get('cost')} above its reservation", recv.get('bound_exceeded')),
                                      (f"cache-write, web-search, audio or image usage {unreachable_usage(meta)} "
                                       "the sealed request cannot trigger", recv.get('usage_unreachable')))
                    if flag]
            if acct:
                self._halt('; '.join(acct), where, AccountingHalt)
            # P3 deliverable 6, the second layer: a chat receipt the mediated client did not turn into a breach (a client
            # outside the mediation layer, or one called outside a reasoning scope) is re-checked here; the receipt is
            # kept, the halt raised before the reply reaches the simulation.
            why = self._reasoning_breach_of(recv) if self.reasoning_check() else None
            if why:
                self._stop_for_reasoning(f'reasoning breach: {why}', where, run, recv)
            cohort = self._handle_cohort(run)
            if cohort is not None and cohort != self.state.get('cohort', 1):
                return
            got = [meta.get('provider'), meta.get('model')] if meta else [None, None]
            expected = (self.state.get('execution') or {}).get('expected_service')
            missing, unexpected = service_verdict(meta, expected, self.pinned)             # K12 (d)
            first = dict(self.state.get('served_by') or {'provider': None, 'model': None})
            conflict = SV.service_conflicts([[[first['provider'], first['model']]], [got]])
            if missing or unexpected or conflict:
                why = (f'no reported {missing} from an unpinned backend' if missing else
                       f'served by {got}, not the expected service {expected}' if unexpected else
                       f"served by {got}; the first reported service in this cohort was {first} ({', '.join(conflict)} changed)")
                self._halt(why, where, ProviderDrift)
            new = {k: first[k] if first.get(k) is not None else (v if SV.valid(v) else None) for k, v in zip(SV.FIELDS, got)}
            if new != self.state.get('served_by'):
                self.state['served_by'] = new; self._save()

    # ---------------------------------------------------------------- admission and publication
    def admit(self, key, remaining):
        with self.lock:
            if self.state.get('halt'):
                raise Halted(self.state['halt']['reason'])
            if key in self.owners:
                raise IdentityConflict(f'{key} is already running')
            ceiling = self.state.get('call_ceiling')
            if ceiling is not None:
                if remaining is None:
                    raise IdentityConflict('a model with a call ceiling needs a call cap on every run')
                if self.calls_recorded + self.reserved_calls + remaining > ceiling:
                    return False
            self.reserved_calls += remaining or 0
            self.owners.add(key)
            return True

    def release(self, key, remaining, jpath, before):
        with self.lock:
            self.reserved_calls -= remaining or 0
            self.owners.discard(key)
            if jpath and os.path.exists(jpath):
                recs, _, _ = J.scan_journal(jpath)
                self.calls_recorded += sum(1 for r in recs if r.get('j') == 'req') - before

    def publish(self, jpath):
        with self.lock:
            res, st = J.finalize_journal(jpath)                  # reconciled, then replayed from disk, without the model
            rec = result_record(res, st, jpath)
            _write_atomic(jpath.replace('.journal.jsonl', '.result.json'), rec)
            self._rebuild_index()
            return rec

    def _rebuild_index(self):
        rows = collect_results(self.out_dir)
        fd, tmp = tempfile.mkstemp(dir=self.out_dir, prefix='.tmp-', suffix='.jsonl')
        with os.fdopen(fd, 'w') as f:
            for r in rows:
                f.write(json.dumps(r, sort_keys=True, separators=(',', ':')) + '\n')
            f.flush(); os.fsync(f.fileno())
        os.replace(tmp, os.path.join(self.out_dir, 'runs.jsonl'))

    def resolve_halt(self, reason):
        """Lift a halt with a recorded reason: starts the next cohort (new_cohort)."""
        with self.lock:
            if not self.state.get('halt'):
                return
            self._new_cohort(reason)

    def new_cohort(self, reason):
        """Start the next cohort without a halt, with a recorded reason: the documented transition for a code
        correction (Part B, B2 item 5), which needs a new execution identity."""
        with self.lock:
            if self.state.get('halt'):
                raise Halted('the directory is halted: resolve_halt records the resolution and starts the next cohort')
            self._new_cohort(reason)

    def _new_cohort(self, reason):
        """Rounds 6 and 7: the current cohort's records (market journals, results, screen and diagnostic records, the
        screen result) move to cohort<k>/ and stay in the ledger; the screen, the approved plan and the execution
        identities are withdrawn (kept in the resolution record), so the new cohort needs its own screen, execution
        identity, pilot and prospective plan. Work in flight must be finished first: a resolution is refused while a
        run is admitted or a standalone call is outstanding, and handles opened in the earlier cohort are refused
        afterwards (their cohort is recorded)."""
        if self.owners or self.standalone_inflight:
            raise IdentityConflict(f'work is in flight ({len(self.owners)} runs, {self.standalone_inflight} standalone calls): '
                                   'finish or stop it before starting a new cohort')
        k = self.state.get('cohort', 1)
        folder = os.path.join(self.out_dir, f'cohort{k}')
        os.makedirs(folder, exist_ok=True)
        moved = []
        for p in sorted(glob.glob(os.path.join(self.out_dir, '*'))):
            bn = os.path.basename(p)
            if os.path.isfile(p) and (bn.endswith(('.journal.jsonl', '.result.json', '.calllog.jsonl')) or
                                      '.journal.jsonl.' in bn or       # 0.2.7: set-aside journals (reasoning, unstarted)
                                      '.torn-' in bn or bn.startswith('SCREEN_RESULT') or bn == 'runs.jsonl'):
                os.replace(p, os.path.join(folder, bn)); moved.append(bn)
        self.state['resolutions'].append(dict(halt=self.state.get('halt'), reason=reason, wall=time.time(), cohort_from=k,
                                              cohort_to=k + 1, withdrawn_plan=self.state.get('approved_plan'),
                                              withdrawn_execution=self.state.get('execution'),
                                              withdrawn_extension_execution=self.state.get('extension_execution'),
                                              withdrawn_fixture_contract=self.state.get(FIXTURE_KEY),
                                              moved=len(moved)))
        self.state['halt'] = None; self.state['served_by'] = None; self.state['approved_plan'] = None
        self.state['execution'] = None; self.state['extension_execution'] = None; self.state[FIXTURE_KEY] = None
        self.state['cohort'] = k + 1
        self._save()

    # ---------------------------------------------------------------- one run
    def run_task(self, profile, cell, phase, seed, client_factory, max_calls_per_run=J.KEEP, periods=None,
                 amend_reason=None, fixture=False):
        """One (cell, phase, seed) task, to completion, publication or a stop. 0.2.7: a run set aside for reasoning is
        followed by a fresh run on the same seed, in a loop (bounded by the set-aside cap, which halts)."""
        while True:
            st = self._run_task_once(profile, cell, phase, seed, client_factory, max_calls_per_run=max_calls_per_run,
                                     periods=periods, amend_reason=amend_reason, fixture=fixture)
            if st is not _RERUN:
                return st

    def _run_task_once(self, profile, cell, phase, seed, client_factory, max_calls_per_run=J.KEEP, periods=None,
                       amend_reason=None, fixture=False):
        # Round 6: a client that is not the production builder's (client_for with the real transport) runs only as a
        # fixture, and that status is recorded when the run starts and never upgraded.
        if fixture:
            refuse_production_fixture(client_factory)            # F1: never a production factory labelled a fixture
        fixture = fixture or not getattr(client_factory, 'production', False)
        spec = None
        if not fixture:
            require_verified()
            # K12 merge review (blocking): production work runs only under a session the conformance gate admitted for
            # the cell's condition (the entry points admit it after the screen and the gate). A production client handed
            # to run_cell, run_interleaved or Coordinator.run without one is refused before anything is read, written or
            # asked: there is no production path around the gate.
            spec = (self.sessions or {}).get(condition_of_cell(cell))
            if spec is None:
                raise NonConforming(f'production work on {cell} needs a session admitted by the conformance gate for '
                                    f'condition {condition_of_cell(cell)!r}; use a production entry point')
        want = manifest(profile, cell, phase, seed, periods)
        base = os.path.join(self.out_dir, _key(want))
        rpath, jpath = base + '.result.json', base + '.journal.jsonl'
        if self.state.get('halt'):
            raise Halted(self.state['halt']['reason'])
        if os.path.exists(rpath):
            rec = _read_json(rpath)
            diff = _differences(want, rec['manifest'])
            if diff:
                raise IdentityConflict(f'{_key(want)}: the published run differs from the request: {diff}')
            if rec.get('cohort', 1) != self.state.get('cohort', 1):          # round 7: a result of another cohort
                raise IdentityConflict(f"{_key(want)}: the published run belongs to cohort {rec.get('cohort', 1)}")
            if bool(rec.get('fixture')) != fixture:
                raise IdentityConflict(f"{_key(want)}: the published run is {'a fixture' if rec.get('fixture') else 'a production run'}; "
                                       f"this request is {'a fixture' if fixture else 'production'}")
            if rec['violations']:
                raise InvalidExecution(f'{_key(want)} was published as invalid: {rec["violation_detail"][:3]}')
            if spec is not None:                       # adopted only if made under the admitted session's digest
                _check_adopted(os.path.join(self.out_dir, rec['journal']), spec, _key(want))
            return dict(status='complete', cell=cell, seed=seed)
        fresh = not (os.path.exists(jpath) and os.path.getsize(jpath) > 0)
        if not fresh and _unstarted(jpath):
            _set_aside(jpath, 'unstarted'); fresh = True            # stopped before its first model call: nothing asked
        if not fresh and _reasoning_marker(J.scan_journal(jpath)[0]) is not None:
            # 0.2.7: a run stopped for reasoning whose journal was not yet moved (the process ended in between)
            self._set_aside_for_reasoning(jpath, _key(want), cell, phase, seed)
            return _RERUN
        if not fresh:
            start, st = J.journal_header(jpath)
            if (start.get('run') or {}).get('cohort', 1) != self.state.get('cohort', 1):
                raise IdentityConflict(f"{_key(want)}: the journal was started in cohort {(start.get('run') or {}).get('cohort', 1)}, "
                                       f"the directory is in cohort {self.state.get('cohort', 1)}")
            diff = _differences(want, manifest_of_start(start))
            if diff:
                raise IdentityConflict(f'{_key(want)}: the journal records a different run: {diff}')
            if spec is not None:                       # published or continued only under the admitted digest
                _check_adopted(jpath, spec, _key(want))
            # Round 7: provenance on continuation. An injected client cannot continue (or publish) a production journal;
            # a fixture journal stays a fixture whoever finishes it, and a production request cannot publish it.
            recorded_fixture = bool(st['limits'].get('fixture'))
            if recorded_fixture != fixture:
                raise IdentityConflict(f"{_key(want)}: the journal was started as {'a fixture' if recorded_fixture else 'a production run'}; "
                                       f"it can be continued or published only by a {'fixture' if recorded_fixture else 'production'} client")
            if st['complete']:
                rec = self.publish(jpath)
                if rec['violations']:
                    raise InvalidExecution(f'{_key(want)}: {rec["violation_detail"][:3]}')
                return dict(status='complete', cell=cell, seed=seed)
            cap = st['limits'].get('max_calls')
            new_cap = cap if max_calls_per_run is J.KEEP else max_calls_per_run
            before = st['requests']
            remaining = None if new_cap is None else new_cap - before
        else:
            new_cap = None if max_calls_per_run is J.KEEP else max_calls_per_run
            before, remaining = 0, new_cap
        key = _key(want)
        if not self.admit(key, remaining):
            return dict(status='ceiling', cell=cell, seed=seed, recorded=self.calls_recorded,
                        ceiling=self.state.get('call_ceiling'), run_cap=new_cap)
        stopped = None
        try:
            self.register_secrets(client_factory)
            client = getattr(client_factory, 'for_run', client_factory)()   # T5-1: a run's custody (client_for)
            if fixture:
                refuse_production_fixture(client)                # F1: a fixture's client must not reach the provider
            DC.bind_run(client, seed)                  # K12 (a), R15: the sealed backend is bound to this run's seed
            if not fixture:                            # K12 (b): this worker's session, before its first call
                self.assert_worker_session(client, condition_of_cell(cell), seed)
            if fresh:
                j = J.Journal(jpath)
                try:
                    S.run_one(want['world'], S.llm_arm(CELLS[cell]['arm'], profile), want['Q'], seed,
                              decider=DC.make(client=client, journal=j, max_calls=new_cap, gate=self),   # K12 step 4
                              periods=want['periods'], grid_step=want['grid_step'],
                              run_info={'cell': cell, 'phase': phase, 'cohort': self.state.get('cohort', 1)},
                              fixture=fixture)
                finally:
                    j.close()
            else:
                J.resume_from_journal(jpath, client, max_calls=new_cap, amend_reason=amend_reason, gate=self)
        except DC.InfrastructureInterrupt as stop:
            return dict(status='halted', cell=cell, seed=seed, pending_oid=stop.pending['oid'],
                        budget=bool(stop.pending.get('budget')), gate=bool(stop.pending.get('gate')),
                        attempts=stop.pending['att'])
        except ReasoningSetAside as exc:
            stopped = exc                                         # 0.2.7: set aside once the call count is released
        finally:
            self.release(key, remaining, jpath, before)
        if stopped is not None:
            self._set_aside_for_reasoning(jpath, _key(want), cell, phase, seed)
            return _RERUN
        rec = self.publish(jpath)
        if rec['violations']:
            raise InvalidExecution(f'{_key(want)}: {rec["violation_detail"][:3]}')
        return dict(status='complete', cell=cell, seed=seed)

    def _set_aside_for_reasoning(self, jpath, key, cell, phase, seed):
        """0.2.7: move a run's journal aside as 'reasoning', append the case to REASONING_SET_ASIDE.jsonl (cohort, cell,
        phase, seed, the set-aside journal, the receipt and reason), and halt the directory when the cell's set-asides in
        this cohort and phase exceed REASONING_SET_ASIDE_SHARE of its planned runs (or when no plan size is known)."""
        with self.lock:
            marker = _reasoning_marker(J.scan_journal(jpath)[0]) or {}
            target = _set_aside_target(jpath, 'reasoning')
            cohort = self.state.get('cohort', 1)
            # The ledger row is written BEFORE the move, under the name the move gives (the first free one, so a process
            # stopped between the two finds the same name next time and writes no second row): a set-aside is never lost
            # from the count, and never counted twice.
            if not any(x.get('journal') == os.path.basename(target) and x.get('cohort') == cohort
                       for x in reasoning_set_asides(self.out_dir)):
                row = dict(cohort=cohort, cell=cell, phase=phase, seed=seed, key=key,
                           journal=os.path.basename(target), rid=marker.get('rid'), reason=marker.get('reason'),
                           at=marker.get('at'), wall=time.time())
                ledger = os.path.join(self.out_dir, REASONING_LEDGER)
                with open(ledger, 'a') as f:
                    f.write(json.dumps(row, sort_keys=True, separators=(',', ':')) + '\n')
                    f.flush(); os.fsync(f.fileno())
            os.replace(jpath, target)
            n = sum(1 for x in reasoning_set_asides(self.out_dir)
                    if x.get('cohort') == cohort and x.get('cell') == cell and x.get('phase') == phase)
            planned = self.planned.get((cell, phase))
            if planned is None or n > REASONING_SET_ASIDE_SHARE * planned:
                limit = 'no planned size is known' if planned is None else \
                    f'{n} of {planned} planned runs exceeds {REASONING_SET_ASIDE_SHARE:.0%}'
                self._halt(f'reasoning set-asides in {cell} ({phase}): {limit}', f'{cell} seed {seed}', ReasoningBreach)

    def run(self, profile, tasks, client_factory, workers=1, **kw):
        """Run (cell, phase, seed) tasks in the given order with `workers` threads; a task starts only when a worker
        is free, so the order is the order of starting. After a halt, a spent allocation or a ceiling, no further task
        starts. Returns the statuses of the tasks that ran, in task order."""
        statuses = [None] * len(tasks); stop = threading.Event(); errors = []
        if len(set(tasks)) != len(tasks):                 # 0.2.7: one task per (cell, phase, seed), so the cap's
            raise IdentityConflict('the task list names a (cell, phase, seed) more than once')   # count is exact
        planned = {}
        for cell, phase, _ in tasks:                      # 0.2.7: the denominator of the reasoning set-aside cap: every
            planned[(cell, phase)] = planned.get((cell, phase), 0) + 1   # entry point passes its stage's whole seed list
        self.planned = {**self.planned, **planned}

        def one(i):
            if stop.is_set():
                return
            cell, phase, seed = tasks[i]
            try:
                st = self.run_task(profile, cell, phase, seed, client_factory, **kw)
            except BaseException as exc:                        # noqa: BLE001  (re-raised below, first one wins)
                stop.set(); errors.append((i, exc)); return
            statuses[i] = st
            if st['status'] != 'complete':
                stop.set()
        if workers == 1:
            for i in range(len(tasks)):
                one(i)
                if stop.is_set():
                    break
        else:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                list(pool.map(one, range(len(tasks))))
        if errors:
            raise sorted(errors, key=lambda t: t[0])[0][1]
        return [s for s in statuses if s is not None]


# ------------------------------------------------------------------------------------------------ results
def _receipt_digests(jpath):
    """The params_digest of every successful receipt of a journal (None where a receipt reports none)."""
    out = []
    for r in J.scan_journal(jpath)[0]:
        if r.get('j') == 'recv' and 'err' not in r:
            out.append(r['meta'].get('params_digest') if isinstance(r.get('meta'), dict) else None)
    return out


def _check_adopted(jpath, spec, key):
    """K12 merge review: a recorded production run (published, complete or interrupted) is adopted, published or
    continued only if every successful receipt in its journal was made under the admitted session's params_digest; a
    run made under another request (or one whose receipts state none) is refused, never adopted by a later entry point
    (run_confirmatory's approved digest is the admitted session's)."""
    other = sorted({str(d)[:12] for d in _receipt_digests(jpath) if d != spec['params_digest']})
    if other:
        raise IdentityConflict(f'{key}: the recorded run was made under params_digest {other}, not the admitted session\'s '
                               f'{spec["params_digest"][:12]}: not adopted')


def _served_pairs(jpath):
    pairs = set()
    for r in J.scan_journal(jpath)[0]:
        meta = r.get('meta') if r.get('j') == 'recv' else None
        if isinstance(meta, dict) and ('provider' in meta or 'model' in meta):
            pairs.add((meta.get('provider'), meta.get('model')))
    return sorted([list(p) for p in pairs], key=str)


def _fingerprints(jpath):
    """The distinct system fingerprints the provider reported (described, not a halt condition: the model version is
    the returned model string)."""
    fp = set()
    for r in J.scan_journal(jpath)[0]:
        meta = r.get('meta') if r.get('j') == 'recv' else None
        if isinstance(meta, dict) and meta.get('system_fingerprint') is not None:
            fp.add(meta['system_fingerprint'])
    return sorted(fp)


def _receipt_summary(jpath):
    """Per run: receipts with reply metadata that do not report the served provider or the model, and dollars by
    the source of each settled cost."""
    unreported = dict(provider=0, model=0, receipts_with_meta=0, successful_receipts=0, identity_missing=0)
    cost = {}
    for r in J.scan_journal(jpath)[0]:
        if r.get('j') != 'recv':
            continue
        meta = r.get('meta')
        if 'err' not in r:
            unreported['successful_receipts'] += 1
            m = meta if isinstance(meta, dict) else {}
            unreported['identity_missing'] += not (SV.valid(m.get('provider')) and SV.valid(m.get('model')))
        if isinstance(meta, dict):
            unreported['receipts_with_meta'] += 1
            unreported['provider'] += not SV.valid(meta.get('provider'))
            unreported['model'] += not SV.valid(meta.get('model'))
        if 'cost' in r:
            c = cost.setdefault(r.get('cost_source', 'unlabelled'), dict(receipts=0, usd=0.0))
            c['receipts'] += 1; c['usd'] += r['cost']
    return unreported, cost


def result_record(res, st, jpath):
    start = st['events'][0]
    m = manifest_of_start(start)
    return dict(m, version=RESULT_VERSION, manifest=m, fixture=bool(st['limits'].get('fixture')),
                harness_verified=bool(st['limits'].get('harness_verified')), trace_sha=res['trace_sha'],
                n_events=res['n_events'], model_calls=res['model_calls'], opportunities=res['opportunities'],
                usable=res['usable'], no_quote=res['no_quote'], violations=sum(res['violations'].values()),
                violation_detail=res['violation_detail'][:5], replay='ok', measures=S.run_measures(res),
                wealth=res['wealth'], call_accounting=st['raw_accounting'], limits=st['limits'],
                amendments=st['amendments'], sessions=st['sessions'], served_by=_served_pairs(jpath),
                unreported=_receipt_summary(jpath)[0], cost_by_source=_receipt_summary(jpath)[1],
                cohort=(start.get('run') or {}).get('cohort', 1), fingerprints=_fingerprints(jpath),
                code_sha=hashlib.sha256(S.canon(start['code']).encode()).hexdigest(),
                journal=os.path.basename(jpath), journal_sha=_sha(jpath), writer_sha=_sha(os.path.abspath(__file__)),
                published=time.time())


def collect_results(out_dir):
    rows = [_read_json(p) for p in glob.glob(os.path.join(out_dir, '*.result.json'))]
    return sorted(rows, key=lambda r: (r['cell'], r['phase'], r['seed']))


# ------------------------------------------------------------------------------------------------ low-level interface
def run_cell(profile, cell, phase, seeds, client_factory, out_dir, max_calls_per_run=J.KEEP, periods=None,
             amend_reason=None, call_ceiling=None, allocation_usd=None, pricing=None, fixture=False, workers=1,
             fixture_contract=None):
    """Run (or finish) the listed seeds of one cell for one model through a coordinator (serial when workers is 1).
    max_calls_per_run: the cap for fresh runs (KEEP means none); for a resumed run the recorded cap holds, and a
    different value needs amend_reason. fixture_contract: Coordinator.record_fixture_contract. Not a production entry
    point: it checks no screen or plan."""
    with Coordinator(out_dir, profile, call_ceiling, allocation_usd, pricing, amend_reason,
                     fixture_contract=fixture_contract) as co:
        sts = co.run(profile, [(cell, phase, s) for s in seeds], client_factory, workers=workers,
                     max_calls_per_run=max_calls_per_run, periods=periods, amend_reason=amend_reason, fixture=fixture)
    bad = [s for s in sts if s['status'] != 'complete']
    return bad[0] if bad else dict(status='complete', cell=cell, phase=phase, runs=len(seeds))


def interleave(seeds_by_cell, order=None):
    order = order or [c for c in S.CFG['core_cells'] if c in seeds_by_cell]
    return [(c, seeds_by_cell[c][i]) for i in range(max(len(v) for v in seeds_by_cell.values()))
            for c in order if i < len(seeds_by_cell[c])]


def run_interleaved(profile, seeds_by_cell, phase, client_factory, out_dir, order=None, workers=1, call_ceiling=None,
                    allocation_usd=None, pricing=None, amend_reason=None, fixture_contract=None, **kw):
    """Runs started in the fixed interleaved order of Part B (run 1 of each cell, then run 2 of each, ...), by
    `workers` threads under one coordinator. fixture_contract: Coordinator.record_fixture_contract."""
    tasks = [(c, phase, s) for c, s in interleave(seeds_by_cell, order)]
    with Coordinator(out_dir, profile, call_ceiling, allocation_usd, pricing, amend_reason,
                     fixture_contract=fixture_contract) as co:
        sts = co.run(profile, tasks, client_factory, workers=workers, amend_reason=amend_reason, **kw)
    bad = [s for s in sts if s['status'] != 'complete']
    return bad[0] if bad else dict(status='complete', phase=phase)


# ------------------------------------------------------------------------------------------------ production entry points
MAX_CALLS_PER_RUN = 3600                      # the planner's cap; diagnostics and extensions use the same


def screen_path(out_dir, cohort, condition='core'):
    """The screen's call record for one condition (R25): the core screen keeps its name; the temperature-zero screen's
    record is SCREEN.t0.c<cohort>.calllog.jsonl."""
    tag = '' if condition == 'core' else f'{condition}.'
    return os.path.join(out_dir, f'SCREEN.{tag}c{cohort}.calllog.jsonl')


def screen_result_path(out_dir, condition='core'):
    """The screen's result for one condition (R25): SCREEN_RESULT.json (core), SCREEN_RESULT.t0.json (temperature 0)."""
    return os.path.join(out_dir, 'SCREEN_RESULT.json' if condition == 'core' else f'SCREEN_RESULT.{condition}.json')


def screen_labels_path(out_dir, condition='core'):
    """P3 step 5: the screen's failure labels beside its result: SCREEN_RESULT.labels.json (core),
    SCREEN_RESULT.t0.labels.json (temperature 0). The SCREEN_RESULT prefix makes _new_cohort move it with the result.
    The file is descriptive only: verify_screen, the pass rule and the counts never read it."""
    return screen_result_path(out_dir, condition)[:-len('.json')] + '.labels.json'


def _screen_grid():
    """The screen's price grid (the configuration's price_grid), for the labels' out-of-range split."""
    g = S.CFG['price_grid']
    return dict(low=g['low'], high=g['high'], step=g['step'])


def write_screen_labels(out_dir, condition, record_path, prompts):
    """P3 step 5, NON-FATAL: write the screen's labels file. The labels are descriptive only, so a failure here never
    changes what the screen returns or raises: if building the labels raises, the file holds
    {"error": "<type>: <message>"} instead (recompute_labels then reports it as not the rebuilt one); if even that
    write fails, the file is skipped. Returns True when the labels themselves were written."""
    path = screen_labels_path(out_dir, condition)
    try:
        _write_atomic(path, FL.screen_labels(record_path, [len(p['options']) for p in prompts], condition,
                                             grid=_screen_grid()))
        return True
    except Exception as exc:                                     # noqa: BLE001 -- descriptive file; never fatal
        err = f"{type(exc).__name__}: {exc}"[:500]
    try:
        _write_atomic(path, {'error': err})
    except Exception:                                            # noqa: BLE001
        pass
    return False


def recompute_labels(record_path, condition=None, labels_path=None):
    """P3 step 5: rebuild a screen's labels file from its call record (the receipts' replies and meta) and say whether
    the stored file is the rebuilt one. The condition is read from the record's name (SCREEN.t0.c<k>... is 't0')
    unless given; the labels file is the condition's screen_labels_path in the record's directory unless given."""
    if condition is None:
        bn = os.path.basename(record_path)
        condition = bn.split('.')[1] if bn.startswith('SCREEN.') and not bn.split('.')[1].startswith('c') else 'core'
    if labels_path is None:
        labels_path = screen_labels_path(os.path.dirname(os.path.abspath(record_path)), condition)
    prompts, _ = science_module('screen').select_prompts()
    return FL.recompute(labels_path, record_path, [len(p['options']) for p in prompts], condition, grid=_screen_grid())[0]


EXECUTION_KEYS = {'core': 'execution', 't0': 'extension_execution'}   # where each condition's execution identity is kept
# AC-G1 item 5: where a fixture cohort's harness contract is kept (Coordinator.record_fixture_contract); never alongside an
# execution identity.
FIXTURE_KEY = 'fixture_contract'


def _under_contract(c):
    """Whether a recorded harness contract is one the reasoning check applies to (an integer, never a bool or string)."""
    return isinstance(c, int) and not isinstance(c, bool) and c >= DC.REASONING_CHECK_FROM
# K13: the t0 key's name 'extension_execution' is kept ON PURPOSE. It is part of the MODEL_STATE.json format (written by
# every coordinator since round 7, read by analyze_directory and withdrawn by _new_cohort), so renaming it would orphan
# recorded directories; it now holds the robustness cells' (temperature-zero) execution identity (R34).


def profile_for_condition(profile, condition):
    """R25: the profile the model runs under in a condition, or None when the model has no such variant. 'core' is the
    model's own profile. 't0' is the uniformity manifest's temperature-zero entry of the same model when the manifest
    lists the model (for claude-haiku-4.5 that is the R20 carve-out: temperature 0 sent alone, top_p at Bedrock's
    default); otherwise none for the decisions-only model or a model that sends no temperature (Jev has no
    temperature-zero variant), and the same profile at temperature 0 for any other (fixtures; in production such a
    profile is not the manifest's and the conformance gate refuses it)."""
    frozen = canonical(profile)
    if condition == 'core':
        return frozen
    if condition != 't0':
        raise NonConforming(f'unknown uniformity condition {condition!r}')
    try:
        t0 = CF.condition_profile(CF.load(), frozen, 't0')
    except (OSError, ValueError):
        # An unreadable manifest falls back to the fixture rule below. This matters for fixtures only: production work
        # passes the conformance gate, which reads the manifest itself and refuses when it cannot (NonConforming).
        t0 = None
    if t0 is not None:
        return canonical(t0)
    if 'jev_instruction' in frozen or frozen.get('temperature') is None:
        return None
    return dict(frozen, temperature=0.0)


def verify_screen(out_dir, r):
    """Round 7: the screen result is a checked summary of its record, not an authority. The record must be the
    unaltered call log of a reliability screen made by the current screen code, on the frozen prompt panel; every
    prompt's reply is re-classified without any new call, and the unusable count, the cutoff and the pass decision
    recomputed. Returns None when the result is the record's, otherwise the reason it is not."""
    SC = science_module('screen')
    rp = os.path.join(out_dir, r.get('record') or '')
    if not os.path.isfile(rp) or _sha(rp) != r.get('record_sha'):
        return 'the record is missing or altered'
    recs, _, _ = J.scan_journal(rp)
    hdr = recs[0] if recs else {}
    if hdr.get('j') != 'header' or hdr.get('kind') != 'reliability screen':
        return 'the record is not a reliability screen'
    if hdr.get('cohort') != r.get('cohort'):
        return 'the record belongs to another cohort'
    if hdr.get('code') != CL._code_identity([SC.__file__]):
        return 'the record was made by other code'
    prompts, _ = SC.select_prompts()
    panel = CL.item_set_hash([p['ps'] for p in prompts])
    if hdr.get('prompt_set') != panel or r.get('panel') != panel or hdr.get('prompts') != len(prompts):
        return 'the record or the result names another prompt panel'
    replies = {x['key']: x['reply'] for x in recs if x.get('j') == 'recv' and 'reply' in x}
    unusable = 0
    for i, p in enumerate(prompts):
        if str(i) not in replies:
            return f'prompt {i} has no reply in the record'
        unusable += S.classify_reply(replies[str(i)], len(p['options']))[1] is not None
    k = SC.cutoff(len(prompts))
    if (r.get('prompts'), r.get('unusable'), r.get('cutoff'), bool(r.get('passed'))) != (len(prompts), unusable, k, unusable <= k):
        return 'the result does not match its record'
    return None


def screen_passed(out_dir, profile, fixture=False, condition='core'):
    """Rounds 6 and 7: a passed screen authorizes this model only if its result names this model, the directory's
    cohort, the current simulation identity and the same fixture status, its record's header names the same model
    and status, and the result is the one its record gives (verify_screen). R25: per condition; the temperature-zero
    screen names the model's temperature-zero profile (profile_for_condition) and the condition."""
    p = screen_result_path(out_dir, condition)
    frozen = profile_for_condition(profile, condition)
    if frozen is None or not os.path.exists(p):
        return False
    r = _read_json(p); st = load_state(out_dir) or {}
    if r.get('condition', 'core') != condition:
        return False
    if not r.get('passed') or bool(r.get('fixture')) != bool(fixture) or canonical(r.get('model')) != frozen:
        return False
    if r.get('cohort') != st.get('cohort', 1) or r.get('code_sha') != code_sha():
        return False
    rp = os.path.join(out_dir, r.get('record') or '')
    if not os.path.isfile(rp):
        return False
    with open(rp) as f:
        hdr = json.loads(f.readline())
    if canonical(hdr.get('model')) != frozen or bool(hdr.get('fixture')) != bool(fixture):
        return False
    return verify_screen(out_dir, r) is None


def _state_checks(co, ident, key='execution'):
    """Production, under the directory lock: a finite allocation; the gate's pricing recipe is the one derived from
    the pinned endpoint (after any amendment); the execution identity recorded in this cohort under `key` (the core
    condition's, or the temperature-zero condition's, R25), if any, is the current one."""
    if not _valid_allocation(co.state.get('allocation_usd')):
        raise PreconditionMissing('production work needs a finite, positive dollar allocation for the model')
    if co.state.get('pricing') != ident['pricing']:
        raise IdentityConflict('the pricing recipe in force is not the one derived from the pinned endpoint and profile')
    if co.state.get(key) is not None and co.state[key] != ident:
        raise IdentityConflict(f'the {key} identity differs from the one recorded at this cohort\'s screen')


# ------------------------------------------------------------------------------------------------ fixtures (K12 F1)
def is_production(obj):
    """K12 review F1: whether a client factory or a client reaches the real provider: a factory marked production
    (client_for with the real transport and snapshot), a client marked so, or a client whose sealed backend uses the
    default (real) transport. T5-1 (@security): an object carrying a production factory's run builder (`for_run`) is
    production, and an EndowedClient's sealed backend is looked up through its SealView."""
    if obj is None:
        return False
    if getattr(obj, 'production', False) or getattr(getattr(obj, 'for_run', None), 'production', False):
        return True
    from augment.backends import openrouter as OR
    for c in (obj, getattr(obj, 'live', None)):
        be = getattr(c, 'backend', None)
        be = getattr(be, '_b', be) if isinstance(be, DC.SealView) else be
        t = getattr(be, '_transport', None) if be is not None else None
        if t is not None and (t is OR.curl_transport or getattr(t, '__wrapped__', None) is OR.curl_transport):
            return True
    return False


def refuse_production_fixture(*objs):
    """F1: a production factory or client may not be labelled a fixture (fixture=True, offline_factory,
    offline_factories, offline_client): that would make real paid calls with no gate, session or screen. Raised before
    any call."""
    for o in objs:
        for x in (o.values() if isinstance(o, dict) else (o,)):
            if is_production(x):
                raise NonConforming('a production client or factory cannot run as a fixture: use the production entry '
                                    'point, which runs the conformance gate and asserts the session')


# ------------------------------------------------------------------------------------------------ conformance (K12)
def condition_of_cell(cell):
    """The uniformity condition a cell runs under: 't0' for a cell that declares temperature 0, otherwise 'core'."""
    t = CELLS[cell].get('temperature')
    return 't0' if t is not None and t == 0 else 'core'


def conformance_gate(profile, condition):
    """K12 (e): the conformance gate, a precondition of production work. The harness's uniformity manifest must pass
    check_manifest with the approved policy pin, and the frozen profile must be exactly the manifest's entry for this
    model and condition; the decisions-only model, which the manifest declares outside itself, is accepted for the core
    condition only, with the digests of its own sealed backend. Returns the session spec the workers are asserted
    against (K12 (b)): {'model', 'condition', 'params_digest', 'context_digest', 'source'}."""
    frozen = canonical(profile)
    if condition not in CF.CONDITIONS:
        raise NonConforming(f'unknown uniformity condition {condition!r}')
    try:
        v = CF.verdict()
    except CF.GateError as e:
        raise NonConforming(str(e)) from None
    if not v['ok']:
        raise NonConforming(f"the uniformity manifest does not pass check_manifest under the approved policy pin: "
                            f"{v['failures'][:3]}")
    m = CF.load()
    e = CF.entry(m, frozen, condition)
    if e is not None:
        return dict(model=e['model'], condition=condition, params_digest=e['params_digest'],
                    context_digest=e['context_digest'], source='manifest')
    if CF.declared_outside(m, frozen, condition):
        be = backend_for(frozen)
        return dict(model=frozen['slug'], condition=condition, params_digest=be.params_digest,
                    context_digest=be.context_digest, source='declared outside the manifest')
    raise NonConforming(f"the profile of {frozen.get('slug')} @ {frozen.get('provider')} is not the uniformity "
                        f"manifest's entry for condition {condition!r}: production work refused")


def conditions_of(cells):
    """The uniformity conditions the cells run under, the core one always included (the model directory's execution
    identity is the core screen's), in the declared order."""
    used = {'core'} | {condition_of_cell(c) for c in cells}
    return [c for c in CF.CONDITIONS if c in used]


def _authorize(co, frozen, fixture, cells):
    """The checks every collection entry point makes after acquiring the directory lock (round 7): this model's
    passed screen in the current cohort FOR EVERY CONDITION THE CELLS USE (R25: the core cells need the core screen,
    the temperature-zero cells the t0 screen) and, for production, a verified harness, the recorded execution
    identities (the core one; the temperature-zero one for t0 cells), the allocation and the recipe in force, and the
    conformance gate for each condition (K12 (e)), whose sessions the workers are then asserted against (K12 (b)).
    Returns the core execution identity in production (None for fixtures)."""
    if co.state.get('halt'):
        raise Halted(co.state['halt']['reason'])
    conds = conditions_of(cells)
    for cond in conds:
        if not screen_passed(co.out_dir, frozen, fixture=fixture, condition=cond):
            raise PreconditionMissing(f'the model has no passed {cond} reliability screen bound to this model, cohort and '
                                      'identity')
    if fixture:
        return None
    require_verified()
    ident = execution_identity(frozen)
    if co.state.get('execution') is None:
        raise PreconditionMissing('no execution identity was recorded at this cohort\'s screen')
    _state_checks(co, ident)
    specs = {}
    for cond in conds:
        prof = profile_for_condition(frozen, cond)
        if cond != 'core':
            if co.state.get(EXECUTION_KEYS[cond]) is None:
                raise PreconditionMissing(f'no {cond} execution identity was recorded at this cohort\'s {cond} screen')
            _state_checks(co, execution_identity(prof), key=EXECUTION_KEYS[cond])
        specs[cond] = (conformance_gate(prof, cond), prof)                       # K12 (e)
    co.expect_sessions(specs)                                                    # K12 (b)
    return ident


def check_approved_digest(ap, ident):
    """K12 (c): a plan approved under one params_digest refuses runs under another. `ap` is the recorded approval,
    `ident` the execution identity the runs would be made under (None for fixtures, whose approval records none)."""
    want = ap.get('params_digest')
    have = None if ident is None else ident.get('params_digest')
    if want != have:
        raise IdentityConflict(f'the plan was approved under params_digest {str(want)[:12]}; the runs would be made '
                               f'under {str(have)[:12]}: a changed request needs a new screen, pilot and approval')


def _run_tasks(co, frozen, tasks, factory, workers, fixture, max_calls_per_run, **kw):
    co.state['parallel_runs'].append(dict(workers=workers, phase=tasks[0][1] if tasks else None, wall=time.time()))
    co._save()
    sts = co.run(frozen, tasks, factory, workers=workers, max_calls_per_run=max_calls_per_run, fixture=fixture, **kw)
    bad = [s for s in sts if s['status'] != 'complete']
    return bad[0] if bad else dict(status='complete', runs=len(tasks))


def run_screen_for_model(profile, out_dir, offline_client=None, condition='core', **coord):
    """The reliability screen (A8) with its record in the model directory, under the model's coordinator (spending,
    ceiling and service checks); SCREEN_RESULT.json is bound to the model, the cohort, the simulation identity, the
    prompt panel and the record's hash. The production screen needs a verified harness and a finite allocation,
    builds its own client from the frozen profile (client_for), derives the pricing recipe from the pinned endpoint,
    and records the model's execution identity, all under the directory lock; an injected offline_client runs only as
    a fixture, and a fixture screen authorizes only fixture runs.

    R25 (screening at both temperatures): the screen runs per (model, condition). `profile` is always the model's own
    (core) profile, which names the directory; condition 't0' screens the model's temperature-zero profile
    (profile_for_condition: the manifest's t0 entry, for haiku the R20 carve-out; Jev has none and is refused) with its own
    record (SCREEN.t0.c<k>.calllog.jsonl), result (SCREEN_RESULT.t0.json) and execution identity
    (MODEL_STATE.extension_execution), on the same prompt panel."""
    SC = science_module('screen')
    frozen = canonical(profile)
    sprof = profile_for_condition(frozen, condition)
    if sprof is None:
        raise NoTemperatureZeroVariant(f"{frozen.get('slug')} has no T=0 variant to screen (no {condition} profile; R32)")
    if condition == 't0' and _t0_closure(out_dir, offline_client is not None) is not None:
        raise PreconditionMissing('the temperature-zero screen of this cohort was closed as not completed '
                                  '(close_t0_screen); a new screen needs a new cohort')
    fixture = offline_client is not None
    refuse_production_fixture(offline_client)                    # F1
    if not fixture and coord.get('fixture_contract') is not None:
        raise IdentityConflict('a fixture contract is recorded only by a fixture (offline) screen; a production screen '
                               'records the contract in its execution identity')
    ident = None
    if fixture:
        client = offline_client
    else:
        require_verified()
        ident = execution_identity(sprof)
        coord['pricing'] = coord.get('pricing') or ident['pricing']
        client = client_for(sprof)()
    if canonical(getattr(client, 'profile', None)) != sprof:
        raise IdentityConflict('the client is not the model to be screened')
    prompts, shortfall = SC.select_prompts()
    with Coordinator(out_dir, frozen, **coord) as co:
        if co.state.get('halt'):
            raise Halted(co.state['halt']['reason'])
        co.register_secrets(client)                       # a key the screen's client carries is redacted here too
        if ident is not None:
            _state_checks(co, ident, key=EXECUTION_KEYS[condition])
            spec = conformance_gate(sprof, condition)                         # K12 (e): before anything is recorded
            co.expect_sessions({condition: (spec, sprof)})                    # K12 (b)
            CF.assert_session(client.backend, spec)       # the screen's own client (its call record binds the seed)
            co.record_execution(ident, key=EXECUTION_KEYS[condition])
        rec = screen_path(out_dir, co.state['cohort'], condition)
        res = SC.run_screen(client, prompts, rec, gate=co, fixture=fixture, cohort=co.state['cohort'])
        # R25 threshold: each condition is judged by the existing rule, the same cutoff for the same panel (SC.cutoff,
        # the configuration's screen.max_unusable: 6 of 240). FLAGGED for alignment with Kevin's spec v2.9 screening
        # rule for the temperature-zero cells, which is authoritative when it arrives.
        _write_atomic(screen_result_path(out_dir, condition),
                      dict(model=sprof, condition=condition, passed=res['passed'], unusable=res['unusable'],
                           prompts=res['prompts'], cutoff=res['cutoff'], shortfall=shortfall,
                           record=os.path.basename(rec), record_sha=_sha(rec), panel=res['panel'],
                           cohort=co.state['cohort'], fixture=fixture, code_sha=code_sha()))
        # P3 step 5: the descriptive labels of the unusable replies, from the record's receipts (never the count).
        write_screen_labels(out_dir, condition, rec, prompts)
    return res


def pilot_seeds(cell):
    b = S.CFG['seed_blocks']['pilot']; k = S.CFG['core_cells'].index(cell)
    return [b['first'] + b['per_cell_offset'] * k + i for i in range(b['runs'])]


def run_pilot(profile, out_dir, offline_factory=None, workers=1, max_calls_per_run=None, **coord):
    """The planning pilot (B2 item 2), authorized under the directory lock: this model's passed screen in the current
    cohort and, for production, the recorded execution identity, allocation and recipe; builds its clients from the
    frozen profile unless an offline factory is injected, which runs as a fixture."""
    frozen = canonical(profile); fixture = offline_factory is not None
    refuse_production_fixture(offline_factory)                   # F1
    seeds = {c: pilot_seeds(c) for c in S.CFG['core_cells']}
    tasks = [(c, 'pilot', s) for c, s in interleave(seeds)]
    with Coordinator(out_dir, frozen, **coord) as co:
        _authorize(co, frozen, fixture, [c for c, _, _ in tasks])
        return _run_tasks(co, frozen, tasks, offline_factory or client_for(frozen), workers, fixture, max_calls_per_run)


def _pilot_of_cohort(out_dir, frozen, cohort):
    """The published pilot results of the current cohort, by (cell, seed)."""
    out = {}
    for c in S.CFG['core_cells']:
        for s in pilot_seeds(c):
            rp = os.path.join(out_dir, _key(manifest(frozen, c, 'pilot', s)) + '.result.json')
            if os.path.exists(rp):
                r = _read_json(rp)
                if r.get('cohort', 1) == cohort:
                    out[(c, s)] = r
    return out


def plan_ref(out_dir, plan_path):
    """K-d: the approved plan is recorded relative to the model directory (never as an absolute path, which would
    carry the machine's directory layout into MODEL_STATE.json and break on relocation). B2: a plan outside the model
    directory (absolute elsewhere, through "..", or a link leading out) is refused (plans.PlanPathError); readers
    resolve the record with plans.resolve_plan_path, which accepts an absolute path only as the named legacy case."""
    return PLANS.plan_ref(out_dir, plan_path)


def approve_plan(out_dir, profile, plan_path, reason, diagnostics_share_usd=None):
    """Record the frozen plan's hash as the model's approved plan for the current cohort (a change of an approved plan
    needs its reason). Round 7: the plan must have been made from this cohort's own pilot: its cohort, its simulation
    identity, and every pilot run it cites (cell, seed, trace hash) must be this cohort's published pilot run, with
    the same fixture status as a passed screen of this cohort; a production pilot is validated again by the planner's
    validator with the expected service of this cohort's execution identity; the approval records the screen's record
    hash and the execution identity it was granted under. A production plan must itself name this cohort's screen
    record and execution identity (planner.plan_model's screen_record_sha and execution_sha); a fixture plan that names
    them must name the current ones. K13 (R34, R31): the temperature-zero screen must have a recorded outcome first
    (t0_screen_outcome: passed, failed, or closed as not completed by close_t0_screen; in production for every chat
    model, for fixtures once one was started). When it passed, the plan's reserve (budget.diagnostics_usd) must cover
    the temperature-zero reserve (robustness_reserve_usd: the declared cells' remaining runs at the plan's pilot cost per
    run and T0_COST_MARGIN) plus the diagnostics' own share (diagnostics_share_usd, required then); the approval records
    both and the outcome."""
    Z = science_module('analyze')
    frozen = canonical(profile)
    ref = plan_ref(out_dir, plan_path)                  # B2: refused before anything is read or recorded
    plan = Z.verify_plan(_read_json(plan_path))
    with Coordinator(out_dir, frozen) as co:
        k = co.state['cohort']
        if plan.get('cohort') != k:
            raise IdentityConflict(f"the plan was made from cohort {plan.get('cohort')}'s pilot; the directory is in cohort {k}")
        if plan.get('simulation_code') != code_sha():
            raise IdentityConflict('the plan was made with another simulation identity than the current one')
        pilot = _pilot_of_cohort(out_dir, frozen, k)
        cited = plan.get('identities', {}).get('pilot') or []
        if len(cited) != len(pilot) or any(pilot.get((c, s), {}).get('trace_sha') != t for c, s, t in cited):
            raise IdentityConflict('the plan\'s pilot is not this cohort\'s published pilot')
        fixtures = {bool(r.get('fixture')) for r in pilot.values()}
        if len(fixtures) != 1:
            raise IdentityConflict('the pilot mixes fixture and production runs')
        fixture = fixtures.pop()
        conds = conditions_of([c for c in (plan.get('cells') or {}) if c in CELLS])
        for cond in conds:                                                       # R25: every condition of the plan
            if not screen_passed(out_dir, frozen, fixture=fixture, condition=cond):
                raise PreconditionMissing(f'no passed {cond} screen of this cohort with the pilot\'s status')
        screen_sha = _read_json(os.path.join(out_dir, 'SCREEN_RESULT.json'))['record_sha']
        screens = {c: _read_json(screen_result_path(out_dir, c))['record_sha'] for c in conds if c != 'core'}
        exec_sha = None if co.state.get('execution') is None else \
            hashlib.sha256(S.canon(co.state['execution']).encode()).hexdigest()
        for f, want in (('screen_record_sha', screen_sha), ('execution_sha', exec_sha)):
            if (plan.get(f) is not None or not fixture) and plan.get(f) != want:
                raise IdentityConflict(f'the plan names another {f} than this cohort\'s (or, in production, none)')
        # K13 (R34, R31; merge review #1, #2): the temperature-zero screen must have a recorded OUTCOME before the plan is
        # approved (passed, failed, or closed as not completed by an operator resolution, close_t0_screen), so that the
        # reserve is fixed first. In production this holds for every chat model; for fixtures, once a t0 screen was
        # started. Only a passed screen adds the reserve: the remaining runs of the declared t0 cells, at the margin, and
        # the plan's diagnostics_usd must cover it together with the diagnostics' own share, recorded apart.
        t0_reserve = None
        outcome = t0_screen_outcome(out_dir, frozen, fixture)
        if profile_for_condition(frozen, 't0') is not None and outcome['outcome'] is None and \
                (not fixture or outcome['started']):
            raise PreconditionMissing('the temperature-zero screen of this cohort has no recorded outcome: finish it '
                                      '(passed or failed), or, if it stopped and will not be completed, close it with '
                                      'close_t0_screen(out_dir, profile, reason); the reserve is fixed first (R31)')
        if outcome['outcome'] == 'passed':
            b = plan.get('budget') or {}
            t0_reserve = robustness_reserve_usd(b.get('cost_per_run'), done=_robustness_done(out_dir, frozen, fixture))
            if not _valid_usd(diagnostics_share_usd):
                raise PreconditionMissing('with a passed temperature-zero screen, approve_plan needs the diagnostics\' own '
                                          'reserve (diagnostics_share_usd), checked apart from the temperature-zero one')
            if not (_valid_usd(b.get('diagnostics_usd'))
                    and b['diagnostics_usd'] + 1e-9 >= t0_reserve + diagnostics_share_usd):
                raise IdentityConflict(f"the plan's reserve (budget.diagnostics_usd {b.get('diagnostics_usd')}) does not "
                                       f'cover the temperature-zero cells\' cost {t0_reserve:.4f} plus the diagnostics\' '
                                       f'share {diagnostics_share_usd:.4f} (plan_reserve_usd gives the reserve to plan with)')
        if not fixture:
            if co.state.get('execution') is None:
                raise PreconditionMissing('no execution identity recorded in this cohort')
            PL = science_module('planner')             # the planner's own pilot validation, with the expected service
            try:
                PL.validate_pilot(list(pilot.values()), frozen, code_sha(), co.state['execution']['expected_service'])
            except PL.PlanError as e:
                raise IdentityConflict(f'the pilot does not validate: {e}') from None
        if co.state.get('approved_plan') and co.state['approved_plan']['sha'] != plan['plan_sha']:
            co.state['amendments'].append(dict(field='approved_plan', previous=co.state['approved_plan'],
                                               value=plan['plan_sha'], reason=reason, wall=time.time()))
        co.state['approved_plan'] = dict(
            sha=plan['plan_sha'], path=ref, reason=reason, wall=time.time(), cohort=k,
            fixture=fixture, screen_record_sha=screen_sha, execution_sha=(None if fixture else exec_sha),
            params_digest=(None if fixture else co.state['execution'].get('params_digest')),   # K12 (c)
            screen_records=screens,                                                             # R25
            robustness_reserve_usd=t0_reserve, t0_screen_outcome=outcome['outcome'],             # K13 (R34)
            diagnostics_share_usd=diagnostics_share_usd)
        co._save()
    return plan['plan_sha']


def run_confirmatory(profile, out_dir, offline_factory=None, workers=1, **coord):
    """The confirmatory runs of the approved plan of the current cohort, in the interleaved order, with the plan's
    per-run cap, authorized under the directory lock: the approval must be this cohort's, with the same screen record
    and execution identity it was granted under; the plan's model, cohort and simulation identity must be the current
    ones before any call."""
    frozen = canonical(profile); fixture = offline_factory is not None
    refuse_production_fixture(offline_factory)                   # F1
    Z = science_module('analyze')
    with Coordinator(out_dir, frozen, **coord) as co:
        ident = _authorize(co, frozen, fixture, S.CFG['core_cells'])
        ap = co.state.get('approved_plan')
        if not ap:
            raise PreconditionMissing('the model has no approved frozen plan')
        if ap.get('cohort') != co.state['cohort'] or bool(ap.get('fixture')) != fixture:
            raise PreconditionMissing('the approved plan belongs to an earlier cohort or to another run status')
        if ap.get('screen_record_sha') != _read_json(os.path.join(out_dir, 'SCREEN_RESULT.json')).get('record_sha'):
            raise IdentityConflict('the screen changed since the plan was approved')
        for cond, sha in (ap.get('screen_records') or {}).items():               # R25: every condition's screen
            if sha != _read_json(screen_result_path(out_dir, cond)).get('record_sha'):
                raise IdentityConflict(f'the {cond} screen changed since the plan was approved')
        if not fixture and ap.get('execution_sha') != hashlib.sha256(S.canon(co.state['execution']).encode()).hexdigest():
            raise IdentityConflict('the execution identity changed since the plan was approved')
        check_approved_digest(ap, ident)                                     # K12 (c)
        try:
            plan_file = PLANS.resolve_plan_path(out_dir, ap, Z.plan_digest)   # K-d/B2 (absolute only as legacy)
        except PLANS.PlanPathError as e:
            raise IdentityConflict(str(e)) from None
        plan = Z.verify_plan(_read_json(plan_file), approved_sha=ap['sha'])
        if canonical(plan['model']) != frozen:
            raise IdentityConflict('the approved plan is for another model profile')
        if plan.get('simulation_code') != code_sha() or plan.get('cohort') != co.state['cohort']:
            raise IdentityConflict('the approved plan was made with another simulation identity or cohort')
        seeds = {c: plan['cells'][c]['seeds'] for c in S.CFG['core_cells']}
        tasks = [(c, 'confirmatory', s) for c, s in interleave(seeds)]
        if conditions_of(c for c, _, _ in tasks) != conditions_of(S.CFG['core_cells']):
            _authorize(co, frozen, fixture, [c for c, _, _ in tasks])           # R25: the conditions the runs use
        return _run_tasks(co, frozen, tasks, offline_factory or client_for(frozen), workers, fixture,
                          plan.get('max_calls_per_run'))


def run_finer_grid(profile, out_dir, offline_factory=None, workers=1, **coord):
    """The mandatory finer-grid diagnostic (B2 item 6; round 7: a protected entry point): cell LL-B-g1 at spacing 1,
    phase 'diagnostic', its declared seeds, authorized like the pilot, under the model's coordinator and budget."""
    frozen = canonical(profile); fixture = offline_factory is not None
    refuse_production_fixture(offline_factory)                   # F1
    b = S.CFG['seed_blocks']['finer_grid']
    tasks = [(b['cell'], 'diagnostic', b['first'] + i) for i in range(b['runs'])]
    with Coordinator(out_dir, frozen, **coord) as co:
        _authorize(co, frozen, fixture, [b['cell']])
        return _run_tasks(co, frozen, tasks, offline_factory or client_for(frozen), workers, fixture, MAX_CALLS_PER_RUN)


def run_reversed_menu_for_model(profile, out_dir, offline_client=None, **coord):
    """The mandatory reversed-menu diagnostic (B2 item 6; round 7: a protected entry point): the states come from
    this cohort's published, complete LS-B pilot journals; the client is built from the frozen profile unless an
    offline client is injected (then everything is a fixture); the durable record is cohort-specific and runs under
    the model's coordinator (ceiling, budget, service checks)."""
    D = science_module('diagnostics')
    frozen = canonical(profile); fixture = offline_client is not None
    refuse_production_fixture(offline_client)                    # F1
    client = offline_client if fixture else client_for(frozen)()
    if canonical(getattr(client, 'profile', None)) != frozen:
        raise IdentityConflict('the client is not the model whose pilot produced the states')
    with Coordinator(out_dir, frozen, **coord) as co:
        co.register_secrets(client)
        _authorize(co, frozen, fixture, ['LS-B'])
        if not fixture:
            co.assert_worker_session(client, 'core', None)       # K12 (b): the diagnostic's own client
        k = co.state['cohort']
        pilot = _pilot_of_cohort(out_dir, frozen, k)
        streams = []
        for s in pilot_seeds('LS-B'):
            r = pilot.get(('LS-B', s))
            if r is None or bool(r.get('fixture')) != fixture:
                raise PreconditionMissing(f'LS-B pilot run {s} of this cohort is missing or has another status')
            ev, _, _, complete = J.read_journal(os.path.join(out_dir, r['journal']))
            if not complete or S.stream_sha(ev) != r['trace_sha']:
                raise IdentityConflict(f'LS-B pilot run {s}: its journal is not its published run')
            streams.append(ev)
        states, info = D.reversed_menu_states(streams)
        out = D.run_reversed_menu(states, client, os.path.join(out_dir, f'REVERSED_MENU.c{k}.calllog.jsonl'), gate=co,
                                  fixture=fixture, cohort=k)
        out.update(selection=info, cohort=k, fixture=fixture)
        _write_atomic(os.path.join(out_dir, f'REVERSED_MENU_RESULT.c{k}.json'), {x: y for x, y in out.items() if x != 'rows'})
    return out


# ------------------------------------------------------------------------------------------------ extensions and robustness
# K13 (R34): the mandatory temperature-zero robustness cells (spec Part A, A6 and A10; Part B, B2 item 6) are apart from
# the optional extensions: their own entry point (run_robustness) and their own phase. Each runs a world, no-loss,
# Tier B, no cap, at the model's temperature-zero profile (the uniformity manifest's t0 entry; haiku: the R20
# carve-out), on the declared seed blocks, and only for a model whose temperature-zero screen passed (A8). Their cost is
# a required reserve of the plan whenever that screen passed (approve_plan; robustness_reserve_usd), and
# robustness_complete reports whether every declared cell finished. Jev has no temperature-zero variant and runs none.
EXTENSION_PHASE = 'extension'
ROBUSTNESS_PHASE = 'robustness'
EXTENSION_CELLS = ('LS-B-cap', 'LL-B-cap', 'LL-A')     # the optional extensions only; no temperature-zero cell
T0_CELLS = ('LS-B-t0', 'LT-B-t0', 'LL-B-t0')            # the spec's robustness cells (v12 declares all three)
T0_BASE = {'LS-B-t0': 'LS-B', 'LT-B-t0': 'LT-B', 'LL-B-t0': 'LL-B'}   # the core cell of the same world, arm, cap, grid
# FLAGGED FOR KEVIN'S REVIEW (merge review #2d): the temperature-zero reserve prices a run at the pilot's measured cost
# per run of the same world's core cell (temperature 1) times this margin, because the calls per run at temperature 0
# can differ (another trading path, more or fewer opportunities). 1.25 is a declared planning margin, not an estimate.
T0_COST_MARGIN = 1.25


class NoTemperatureZeroVariant(NonConforming):
    """K13 (R34, R32): the model has no temperature-zero variant (the decisions-only model, Jev): it is screened once,
    runs no robustness cell, and its contrasts read "no T=0 variant", not the failed-screen wording."""


def robustness_spec(cfg=None):
    """K13 (merge review #3): THE definition of the robustness cells and their runs, from a configuration (default: the
    bound one). With seed_blocks.temperature_zero (v12): its cells and runs. Without it (v11): the cells of
    seed_blocks.extensions whose llm_cells entry declares temperature 0, and extensions.runs. The analysis
    (analyze._robustness_spec) applies the same rule; a test holds the two equal under v11 and v12."""
    cfg = S.CFG if cfg is None else cfg
    sb = cfg['seed_blocks']
    tz = sb.get('temperature_zero')
    if tz is not None:
        return tuple(tz['cells']), tz.get('runs', sb['extensions']['runs'])
    return (tuple(k for k in sb['extensions'] if k != 'runs' and cfg['llm_cells'].get(k, {}).get('temperature') == 0),
            sb['extensions']['runs'])


def robustness_cells():
    """The robustness cells the active configuration declares (v11: LS-B-t0 only; v12: all three)."""
    return robustness_spec()[0]


def robustness_runs():
    """The runs per robustness cell the active configuration declares (60)."""
    return robustness_spec()[1]


def robustness_seeds(cell):
    """The declared seeds of one robustness cell (seed_blocks.extensions[cell] onward, robustness_runs() of them). A cell
    outside T0_CELLS, one the active configuration does not declare (v11 declares only LS-B-t0), or one declared other
    than as the temperature-0 twin of its core cell, is refused before anything runs."""
    if cell not in T0_CELLS:
        raise ValueError(f'{cell} is not a temperature-zero robustness cell ({list(T0_CELLS)})')
    if cell not in robustness_cells():
        raise PreconditionMissing(f'the configuration does not declare the robustness cell {cell} (configuration v12 '
                                  'declares all three)')
    c, base = CELLS.get(cell), CELLS.get(T0_BASE[cell])
    first = S.CFG['seed_blocks']['extensions'].get(cell)
    if c is None or first is None:
        raise PreconditionMissing(f'the configuration declares {cell} without its llm_cells entry or its seed block')
    if c.get('temperature') != 0 or base is None or any(c.get(k) != base.get(k) for k in ('world', 'arm', 'Q', 'grid_step')):
        raise IdentityConflict(f'{cell} is not declared as the temperature-zero twin of {T0_BASE[cell]}')
    return [first + i for i in range(robustness_runs())]


def run_extensions(profile, out_dir, cells=EXTENSION_CELLS, offline_factory=None, workers=1, offline_factories=None,
                   **coord):
    """The optional extensions (B2 item 7; round 7: a protected entry point): the declared cells and seed blocks,
    phase 'extension', authorized like the pilot, under the model's coordinator and budget. K13 (R34): the extensions
    are the capped symmetric and lopsided cells and the lopsided Tier A cell, all at the core condition: they need the
    passed core screen only, so a failed (or absent) temperature-zero screen never blocks them. The temperature-zero
    cells are not extensions; they run through run_robustness. Fixtures: offline_factory serves every cell unless
    offline_factories names one for the cell."""
    frozen = canonical(profile); fixture = offline_factory is not None or bool(offline_factories)
    refuse_production_fixture(offline_factory, offline_factories or {})    # F1
    offline_factories = dict(offline_factories or {})
    blocks = S.CFG['seed_blocks']['extensions']
    for cell in cells:
        if cell not in EXTENSION_CELLS:
            raise ValueError(f'{cell} is not a declared extension'
                             + (' (a temperature-zero cell runs through run_robustness)' if cell in T0_CELLS else ''))
        if condition_of_cell(cell) != 'core':
            raise ValueError(f'{cell}: an extension runs at the core condition only')
    with Coordinator(out_dir, frozen, **coord) as co:
        _authorize(co, frozen, fixture, cells)                       # the core screen only (R34)
        out = {}
        for cell in cells:
            factory = offline_factories.get(cell, offline_factory)
            if fixture and factory is None:
                raise ValueError(f'{cell}: a fixture run of the extensions needs a fixture client for every cell')
            factory = factory or client_for(frozen)
            tasks = [(cell, EXTENSION_PHASE, blocks[cell] + i) for i in range(blocks['runs'])]
            out[cell] = _run_tasks(co, frozen, tasks, factory, workers, fixture, MAX_CALLS_PER_RUN)
        return out


def _t0_profile_or_refuse(frozen):
    """The model's temperature-zero profile (profile_for_condition: the manifest's t0 entry), or, for a model with no
    temperature-zero variant (the decisions-only model), NoTemperatureZeroVariant with the "no T=0 variant" wording
    (R32), raised before any directory or call is touched."""
    prof = profile_for_condition(frozen, 't0')
    if prof is None:
        raise NoTemperatureZeroVariant(
            f"{frozen.get('slug')} has no T=0 variant (the decisions-only model returns its argmax over whole options): it "
            'runs no robustness cell, and its contrasts read "no T=0 variant" (A10; R32)')
    return prof


def run_robustness(profile, out_dir, cells=None, offline_factory=None, workers=1, **coord):
    """K13 (R34): the mandatory temperature-zero robustness cells, a protected entry point with its own phase
    ('robustness'). `profile` is the model's own (core) profile, which names the directory; the runs use its
    temperature-zero profile (profile_for_condition: the manifest's t0 entry). Authorized under the directory lock like
    the pilot, and ONLY if the model's temperature-zero screen passed in this cohort (with its core screen: a model that
    fails at temperature 1 is excluded, A8); in production every cell also needs the t0 manifest entry and the t0
    session admitted by the conformance gate, and the t0 execution identity recorded at the t0 screen. The decisions-only
    model is refused (NoTemperatureZeroVariant). `cells` (default: every robustness cell the configuration declares) may
    name a subset, to resume. Fixtures: offline_factory must build clients of the temperature-zero profile. Returns
    {cell: status}."""
    frozen = canonical(profile); fixture = offline_factory is not None
    refuse_production_fixture(offline_factory)                   # F1
    cells = robustness_cells() if cells is None else tuple(cells)
    prof = _t0_profile_or_refuse(frozen)
    tasks = [(c, ROBUSTNESS_PHASE, s) for c in cells for s in robustness_seeds(c)]   # refuses an undeclared cell
    with Coordinator(out_dir, frozen, **coord) as co:
        _authorize(co, frozen, fixture, cells)            # the core and the t0 screens; production: the t0 gate session
        factory = offline_factory or client_for(prof)
        probe = factory()                                 # builds a client (no call) to check whose profile it is
        if canonical(getattr(probe, 'profile', None)) != prof:
            raise IdentityConflict('the robustness cells need clients of the model\'s temperature-zero profile')
        out = {}
        for cell in cells:
            out[cell] = _run_tasks(co, prof, [t for t in tasks if t[0] == cell], factory, workers, fixture,
                                   MAX_CALLS_PER_RUN)
        return out


def _t0_screen_record(out_dir, frozen, fixture):
    """The temperature-zero screen's result of this cohort for this model and run status, if one was made and is the
    one its record gives (verify_screen), else None. Unlike screen_passed it also returns a failed screen."""
    p = screen_result_path(out_dir, 't0')
    prof = profile_for_condition(frozen, 't0')
    if prof is None or not os.path.exists(p):
        return None
    r = _read_json(p); st = load_state(out_dir) or {}
    if r.get('condition') != 't0' or canonical(r.get('model')) != prof or bool(r.get('fixture')) != bool(fixture) \
            or r.get('cohort') != st.get('cohort', 1) or r.get('code_sha') != code_sha() or verify_screen(out_dir, r):
        return None
    return r


def _t0_closure(out_dir, fixture):
    """The operator's resolution closing this cohort's temperature-zero screen as not completed (close_t0_screen), for
    this run status, or None."""
    st = load_state(out_dir) or {}
    c = st.get('t0_screen_closed')
    if c and c.get('cohort') == st.get('cohort', 1) and bool(c.get('fixture')) == bool(fixture):
        return c
    return None


def close_t0_screen(out_dir, profile, reason, fixture=False):
    """K13 (merge review #1): the operator's resolution for a temperature-zero screen that will not be completed (for
    example one stopped by persistent infrastructure failures, which keeps its durable record but writes no result).
    Recorded in MODEL_STATE (t0_screen_closed, with the record's hash and its replies so far, and in the amendments) under
    the directory lock, with its reason; refused when the screen already has a result. The model then runs its core
    cells, its plan reserves nothing for the temperature-zero cells, and its contrasts are "not checked at T=0" with this
    reason. A closed screen cannot be resumed in this cohort; a new cohort withdraws the closure."""
    frozen = canonical(profile)
    if not (isinstance(reason, str) and reason.strip()):
        raise ValueError('closing the temperature-zero screen needs a recorded reason')
    _t0_profile_or_refuse(frozen)
    with Coordinator(out_dir, frozen) as co:
        if co.state.get('halt'):
            raise Halted(co.state['halt']['reason'])
        k = co.state.get('cohort', 1)
        if os.path.exists(screen_result_path(out_dir, 't0')) and \
                _read_json(screen_result_path(out_dir, 't0')).get('cohort') == k:
            raise IdentityConflict('the temperature-zero screen of this cohort has a result: it is not closed by a resolution')
        rec = screen_path(out_dir, k, 't0')
        replies = sum(1 for r in J.scan_journal(rec)[0] if r.get('j') == 'recv' and 'reply' in r) if os.path.exists(rec) else 0
        closure = dict(cohort=k, fixture=bool(fixture), reason=reason, wall=time.time(), replies=replies,
                       record=os.path.basename(rec) if os.path.exists(rec) else None,
                       record_sha=_sha(rec) if os.path.exists(rec) else None)
        co.state['t0_screen_closed'] = closure
        co.state['amendments'].append(dict(field='t0_screen', previous=None, value='not completed', reason=reason,
                                           wall=closure['wall']))
        co._save()
    return closure


def t0_screen_outcome(out_dir, profile, fixture=False):
    """K13: the temperature-zero screen's recorded outcome in this cohort: {'outcome': 'passed' | 'failed' |
    'not completed' | None, 'started': whether its record exists, 'result': the result (passed or failed), 'closure':
    the resolution (not completed)}. None means no outcome yet (not started, or stopped and not closed)."""
    frozen = canonical(profile)
    k = (load_state(out_dir) or {}).get('cohort', 1)
    out = dict(outcome=None, started=os.path.exists(screen_path(out_dir, k, 't0')), result=None, closure=None)
    if profile_for_condition(frozen, 't0') is None:
        return out
    r = _t0_screen_record(out_dir, frozen, fixture)
    if r is not None:
        ok = bool(r.get('passed')) and screen_passed(out_dir, frozen, fixture=fixture, condition='t0')
        return dict(out, outcome='passed' if ok else 'failed', result=r)
    c = _t0_closure(out_dir, fixture)
    if c is not None:
        return dict(out, outcome='not completed', closure=c)
    return out


def _robustness_done(out_dir, frozen, fixture):
    """{cell: completed robustness runs} in this cohort (published, phase 'robustness', declared seeds, the run status
    asked, the temperature-zero profile, no violation), for every declared robustness cell."""
    prof = profile_for_condition(frozen, 't0')
    cohort = (load_state(out_dir) or {}).get('cohort', 1)
    rows = collect_results(out_dir) if os.path.isdir(out_dir) else []
    done = {}
    for c in robustness_cells():
        seeds = set(robustness_seeds(c))
        done[c] = len({r['seed'] for r in rows if r.get('cell') == c and r.get('phase') == ROBUSTNESS_PHASE
                       and r.get('seed') in seeds and r.get('cohort', 1) == cohort
                       and bool(r.get('fixture')) == bool(fixture) and not r.get('violations')
                       and canonical(r.get('model')) == prof})
    return done


def robustness_reserve_usd(cost_per_run, done=None):
    """K13 (merge review #2): the temperature-zero cells' reserve: for each robustness cell the active configuration
    declares, its REMAINING runs (robustness_runs() less `done[cell]`, the runs already completed, so nothing is counted
    twice), each priced at the pilot's measured cost per run of the core cell of the same world (T0_BASE; the plan's
    budget.cost_per_run) times T0_COST_MARGIN."""
    cells = robustness_cells()
    missing = [T0_BASE[c] for c in cells if not _valid_usd((cost_per_run or {}).get(T0_BASE[c]))]
    if missing:
        raise PreconditionMissing(f'the temperature-zero reserve needs the pilot\'s cost per run of {missing}')
    done = done or {}
    return sum(max(0, robustness_runs() - done.get(c, 0)) * cost_per_run[T0_BASE[c]] * T0_COST_MARGIN for c in cells)


def plan_reserve_usd(out_dir, profile, cost_per_run, diagnostics_usd, fixture=False):
    """K13 (R34, R31): the reserve to hand the planner (planner.plan_model's diagnostics_usd): the mandatory diagnostics'
    own share (the caller's; pass the same value to approve_plan as diagnostics_share_usd) plus, when the model's
    temperature-zero screen PASSED in this cohort, the temperature-zero reserve (robustness_reserve_usd, the remaining
    runs). A failed or not-completed screen reserves nothing for those cells: that money stays unallocated (R31)."""
    frozen = canonical(profile)
    if t0_screen_outcome(out_dir, frozen, fixture)['outcome'] != 'passed':
        return diagnostics_usd
    return diagnostics_usd + robustness_reserve_usd(cost_per_run, done=_robustness_done(out_dir, frozen, fixture))


def robustness_complete(out_dir, profile, fixture=False):
    """K13 (R34, R31): whether the model's robustness cells are complete in the directory's current cohort: every cell
    the active configuration declares has robustness_runs() completed runs (_robustness_done). The status is
      * 'complete' or 'incomplete' (with each cell's count) when the temperature-zero screen passed;
      * 'not checked at T=0' when it failed (with that screen's count of unusable replies, R31: worded apart from C6
        and C7, which have no temperature-zero cell) or was closed as not completed (with the resolution's reason);
      * 'T=0 screen not run' when it has no outcome in this cohort;
      * 'no T=0 variant' for the decisions-only model (R32)."""
    frozen = canonical(profile)
    base = dict(model=frozen.get('slug'), required_runs=None, cells={}, complete=None, t0_screen=None)
    if profile_for_condition(frozen, 't0') is None:
        return dict(base, status='no T=0 variant')
    base['required_runs'] = robustness_runs()
    oc = t0_screen_outcome(out_dir, frozen, fixture)
    if oc['outcome'] is None:
        return dict(base, status='T=0 screen not run')
    if oc['outcome'] == 'not completed':
        c = oc['closure']
        return dict(base, status='not checked at T=0', t0_screen=dict(outcome='not completed', replies=c.get('replies')),
                    reason=f"the temperature-zero screen was not completed: {c.get('reason')}")
    scr = oc['result']
    base['t0_screen'] = dict({k: scr.get(k) for k in ('passed', 'unusable', 'prompts', 'cutoff', 'cohort')},
                             outcome=oc['outcome'])
    if oc['outcome'] == 'failed':
        return dict(base, status='not checked at T=0',
                    reason=f"the temperature-zero screen failed: {scr.get('unusable')} unusable replies in "
                           f"{scr.get('prompts')} (the pass rule allows at most {scr.get('cutoff')})")
    need = robustness_runs()
    cells = {c: dict(completed=n, required=need, complete=n == need)
             for c, n in _robustness_done(out_dir, frozen, fixture).items()}
    ok = all(v['complete'] for v in cells.values())
    return dict(base, status='complete' if ok else 'incomplete', complete=ok, cells=cells)


# ------------------------------------------------------------------------------------------------ model access
def _check_reasoning(r):
    spec = S.CFG['llm']['reasoning_values']
    if not isinstance(r, dict) or not r or set(r) - set(spec):
        raise ValueError(f'the reasoning setting must be a non-empty object over {sorted(spec)}')
    if 'effort' in r and r['effort'] not in spec['effort']:
        raise ValueError(f"reasoning effort {r['effort']!r} is not one of {spec['effort']}")
    if 'max_tokens' in r and not (isinstance(r['max_tokens'], int) and not isinstance(r['max_tokens'], bool)
                                  and r['max_tokens'] > 0):
        raise ValueError('reasoning max_tokens must be a positive integer')
    for k in ('exclude', 'enabled'):
        if k in r and not isinstance(r[k], bool):
            raise ValueError(f'reasoning {k} must be true or false')


def backend_for(profile, key=None, transport=None, endpoint_snapshot=None):
    """The pinned harness backend for a frozen profile (harness-a12-v1, augment/backends/openrouter.py): the
    decisions-only model's JevBackend when the profile carries the fixed instruction sentence, otherwise the chat
    backend (provider pinned, fallbacks off). Either is built from a deep, JSON-plain copy of the profile and checked
    against the pinned endpoint's frozen snapshot before any call. The profile may use only the configuration's
    declared keys; the instruction sentence must be the configuration's; a reasoning setting must use the declared
    values. The key is read from OPENROUTER_API_KEY when a call is made unless one is passed; the backend redacts it
    from every reply's metadata, and a client factory carries it for its coordinator's own redaction (client_for)."""
    frozen = canonical(profile)
    unknown = sorted(set(frozen) - set(S.CFG['llm']['profile_keys']) - set(S.CFG['llm']['optional_profile_keys']))
    if unknown:
        raise ValueError(f'profile keys {unknown} are not declared in the configuration')
    if 'jev_instruction' in frozen and frozen['jev_instruction'] != S.CFG['llm']['jev_instruction']:
        raise ValueError('the profile\'s instruction sentence is not the configuration\'s')
    if frozen.get('reasoning') is not None:
        _check_reasoning(frozen['reasoning'])
    from augment.backends import openrouter as OR
    cls = OR.JevBackend if 'jev_instruction' in frozen else OR.ChatBackend
    return cls.from_profile(frozen, key=key, transport=transport, endpoint_snapshot=endpoint_snapshot)


def armed_transport(permit):
    """E2-12 (@security condition 3): the real transport, behind a one-shot permit. Each call consumes the permit its
    reservation armed (spend.Permit), or is refused before the provider is reached. `is_production` still sees the
    real transport through `__wrapped__`."""
    from augment.backends import openrouter as OR

    def guarded(url, body, headers, k, timeout):
        permit.consume()
        return OR.curl_transport(url, body, headers, k, timeout)
    guarded.__wrapped__ = OR.curl_transport
    return guarded


def client_for(profile, key=None, transport=None, endpoint_snapshot=None, permit=None):
    """A client factory for one model (pass it as client_factory): each call builds the harness's sealed backend
    (K12 (a): `ChatBackend`/`JevBackend.from_profile`, checked against the pinned endpoint's frozen snapshot, its
    request sealed at construction) behind a fresh CapabilityManager, one ModelAccess capability per trader, from the
    profile frozen when the factory was made. The backend validates every raw response itself (K12 (f): an invalid
    usage field is named in `meta['usage_invalid']`), so no validating transport wraps it any more; the mediated
    client turns that verdict into an invalid-usage error receipt (round 7). One backend per run: the coordinator binds
    it to the run's seed. The factory is a production one only with the real transport and snapshot;
    with a scripted transport or snapshot its runs are fixtures. T5-1 (@security): a production factory runs the paid
    path's check (require_verified) each time it builds a client, so a production client handed straight to a science
    entry point (screen02.run_screen(client_for(p)(), ...)) cannot skip the gate."""
    frozen = canonical(profile)
    production = transport is None and endpoint_snapshot is None
    # E2-12: `permit` (a spend.Permit) arms the real transport, so a production call without a reservation is refused
    # at the transport; the factory stays a production one. A permit with a scripted transport is refused.
    if permit is not None and not production:
        raise ValueError('a permit arms only the real transport')
    send = armed_transport(permit) if permit is not None else transport

    def sealed():                                  # the gate, then the sealed backend: one place for both builders
        if production:
            require_verified()
        return backend_for(frozen, key=key, transport=send, endpoint_snapshot=endpoint_snapshot)

    def factory():
        return DC.MediatedClient(sealed(), canonical(frozen))

    def for_run():
        # T5-1: the client one market run takes. A driver that declares endowment custody (CUSTODY = 'endowment', the
        # 0.2 driver) gets an EndowedClient: each LLM trader receives its own ModelAccess with the per-trader budget its
        # configuration declares (run_trader_budget). The manager is not kept: nothing revokes mid-run on this path.
        # Any other driver gets the factory's client. Screens and diagnostics ask without a market, so they call factory().
        # P03: the Experiment 2 driver declares CUSTODY = 'script-endowment' (its script traders hold their handles and
        # decide through the run's sealed seams); it gets the same endowment custody as the 0.2 driver.
        if getattr(S, 'CUSTODY', 'client') not in ('endowment', 'script-endowment'):
            return factory()
        budget = run_trader_budget()
        client, _manager = DC.endowment_custody(sealed(), canonical(frozen), budget=budget)
        client.production = production             # is_production sees it however the builder was reached
        return client
    factory.production = for_run.production = production
    factory.for_run = for_run
    factory.secrets = frozenset({key}) if key else frozenset()     # registered with the coordinator that uses it
    return factory


TARIFF_AT_MOST = {'input_cache_read': 'prompt', 'input_cache_write': 'prompt', 'input_cache_write_1h': 'prompt',
                  'internal_reasoning': 'completion'}
TARIFF_ZERO = ('request', 'image', 'web_search', 'audio', 'input_audio_cache')
# R28 (Jim, 2026-10-01; a production-layer change to Kevin's spending rule, for his approval): components the sealed
# request cannot trigger are UNREACHABLE and bounded by no price. Cache writes need cache_control markers in the
# messages; web search needs tools, plugins, web_search_options or an :online slug. The seal fixes the message structure
# (N2) and the settings, so request_features() reads them from the sealed backend itself; a request that could trigger
# a component makes it count again under the rules above. The settlement guard (unreachable_usage) halts on any receipt
# reporting such usage, and a cost above its reservation halts as before.
# R28 modality extension (harness-a12-v4; requested by Kevin on 5 Oct 2026 for gemini-2.5-flash-lite, whose pinned
# google-ai-studio tariff prices audio, image and input_audio_cache; adopted by Jim): audio, image and audio-cache
# prices need non-text input or output, which a sealed text-only request (every message content one plain string; no
# tools or plugins; no modalities or audio setting; no image, audio, file or video part anywhere) cannot carry. A
# per-request price is not modal: `request` stays in TARIFF_ZERO, so a nonzero one is still refused.
TARIFF_UNREACHABLE = {'input_cache_write': 'cache', 'input_cache_write_1h': 'cache', 'web_search': 'search',
                      'audio': 'modality', 'image': 'modality', 'input_audio_cache': 'modality'}
# F5: only the components R28 classifies unreachable: cache WRITES, web search and (the modality extension) audio and
# image usage. Cache READS (cached_tokens, cache_read_*) are allowed by the recipe (input_cache_read is bounded by the
# prompt price) and never halt; nested fields (prompt_tokens_details.cache_write_tokens) are found wherever they sit.
# audio_tokens and image_tokens are OpenRouter's documented usage fields (its OpenAPI schema, fetched 2026-10-05:
# ChatUsage prompt_tokens_details.audio_tokens and completion_tokens_details.audio_tokens; image_tokens in
# completion_tokens_details of its image-generation and batch usage and in prompt_tokens_details of its embeddings and
# batch usage); a zero value, as OpenRouter's usage example reports audio_tokens, is not usage.
UNREACHABLE_USAGE_KEYS = frozenset({'cache_creation_input_tokens', 'cache_write_tokens', 'cache_creation',
                                    'web_search', 'web_search_requests', 'num_search_results', 'server_tool_use',
                                    'search_results', 'audio_tokens', 'image_tokens'})
# R28 modality: request keys and content-part types that carry, or ask for, non-text input or output.
MODALITY_KEYS = frozenset({'modalities', 'audio', 'input_audio', 'image_url', 'file', 'video_url', 'image_config'})
MODALITY_PART_TYPES = frozenset({'image_url', 'input_audio', 'file', 'video_url', 'image', 'audio', 'video'})


def _keys(obj):
    out = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.add(k); out |= _keys(v)
    elif isinstance(obj, list):
        for v in obj:
            out |= _keys(v)
    return out


def _part_types(obj):
    """The string values of every `type` key, at any depth (content parts name their modality there)."""
    out = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == 'type' and isinstance(v, str):
                out.add(v)
            out |= _part_types(v)
    elif isinstance(obj, list):
        for v in obj:
            out |= _part_types(v)
    return out


def request_features(settings, prompt_shape, slug):
    """R28: what a sealed request (its prompt-free settings and its declared prompt shape) can trigger. Cache writes:
    cache_control anywhere, a message whose content is not one plain string (content parts can carry cache markers),
    or tools/plugins. Web search: tools/plugins, web_search_options, or an :online slug. Modality (audio, image,
    audio-cache prices): a message whose content is not one plain string, tools/plugins, a modalities or audio setting,
    or an image, audio, file or video key or part type anywhere."""
    keys = _keys(settings) | _keys(prompt_shape)
    tools = bool({'tools', 'tool_choice', 'plugins'} & keys)
    msgs = prompt_shape.get('messages') if isinstance(prompt_shape, dict) else None
    plain = all(isinstance(m, dict) and isinstance(m.get('content'), str) for m in msgs) if isinstance(msgs, list) else True
    parts = bool(MODALITY_PART_TYPES & (_part_types(settings) | _part_types(prompt_shape)))
    return {'cache': tools or 'cache_control' in keys or not plain,
            'search': tools or 'web_search_options' in keys or str(slug).endswith(':online'),
            'modality': tools or not plain or bool(MODALITY_KEYS & keys) or parts}


def unreachable_usage(meta):
    """R28 settlement guard: the cache-write, web-search, audio or image usage fields a receipt's metadata reports
    with a nonzero value."""
    def nonzero(v):
        if isinstance(v, bool):
            return v
        if isinstance(v, (int, float)):
            return v != 0
        if isinstance(v, dict):
            return any(nonzero(x) for x in v.values())
        return bool(v)
    found = set()

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in UNREACHABLE_USAGE_KEYS and nonzero(v):
                    found.add(k)
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(meta if isinstance(meta, dict) else {})
    return sorted(found)


def pricing_for(profile):
    """The reservation recipe derived from the pinned endpoint's frozen snapshot and the profile (rounds 6 and 7): the
    snapshot must state both prices, each a finite, nonnegative number (an absent price is refused, never read as 0);
    every other tariff component must be one the recipe bounds (a cache or reasoning price no higher than the price
    the recipe charges, a per-request price of 0, an image, search or audio price of 0 when the sealed request can
    trigger it, a discount in [0, 1)) or, R28, one the sealed request cannot trigger (cache writes, web search, audio,
    image, audio cache: TARIFF_UNREACHABLE), and an unknown component is refused; the decisions-only model is priced
    as input-only, so its snapshot's output price must be 0;
    the profile's maximum output tokens (none billed for the decisions-only model); the copies of the prompt the
    backend sends (two for the decisions-only model: the state and, again, the options as criteria) and an overhead."""
    from augment.backends import openrouter as OR
    frozen = canonical(profile)
    jev = 'jev_instruction' in frozen
    # K12 (f): the harness's endpoint_tariff reads and validates every component of the pinned endpoint's tariff (each a
    # finite number >= 0, prompt and completion required; an absent, unreadable or negative price fails closed with
    # ProfileMismatch, a ValueError), in USD per token; the recipe's own bounds follow, unchanged.
    pr = OR.endpoint_tariff(OR.load_snapshot(frozen['slug']), frozen['provider'])
    features = {}

    def reachable(kind):                                  # R28: read from the sealed backend, built only when needed
        if not features:
            be = backend_for(frozen)
            features.update(request_features(be.effective_settings()['request'], type(be).PROMPT_SHAPE, frozen['slug']))
        return features[kind]
    return recipe_from_tariff(pr, jev, frozen.get('max_tokens'), reachable)


def recipe_from_tariff(pr, jev, max_tokens, reachable):
    """The reservation recipe from a validated tariff (USD per unit). `reachable(kind)` says whether the sealed request
    can trigger a 'cache', 'search' or 'modality' component (R28)."""
    ip, op = pr['prompt'] * 1e6, pr['completion'] * 1e6
    for k in pr:
        if k in ('prompt', 'completion'):
            continue
        if k in TARIFF_UNREACHABLE and not reachable(TARIFF_UNREACHABLE[k]):
            continue                                      # R28: unreachable by the seal; the settlement guard backs it
        if k == 'discount':
            if not (0 <= pr[k] < 1):
                raise ValueError('the pinned endpoint\'s discount must be in [0, 1)')
        elif k in TARIFF_AT_MOST:
            if pr[k] * 1e6 > (ip if TARIFF_AT_MOST[k] == 'prompt' else op):
                raise ValueError(f'the pinned endpoint\'s {k} price exceeds the price the reservation charges')
        elif k in TARIFF_ZERO:
            if pr[k] != 0:
                raise ValueError(f'the pinned endpoint charges a {k} price the reservation does not cover')
        else:
            raise ValueError(f'the pinned endpoint\'s snapshot has a tariff component {k!r} the recipe does not know')
    if jev and op != 0:
        raise ValueError('the decisions-only model is priced as input-only, but its snapshot states an output price')
    return validate_pricing({'input_usd_per_mtok': ip, 'output_usd_per_mtok': op,
                             'max_output_tokens': 0 if jev else int(max_tokens),
                             'input_copies': 2 if jev else 1, 'overhead_tokens': 128 if jev else 64})


def execution_identity(profile):
    """The model's execution identity: the frozen profile, the backend's effective settings (the serialized request
    without the prompt, the backend module's hash, the snapshot's date), the seal's params_digest and context_digest
    (K12 (c)), the snapshot's content hash, the expected
    service (the provider named for the pinned endpoint in the snapshot, and the model slug), the pricing recipe, the
    simulation identity and (P3 deliverable 6) the harness contract version, which puts the cohort under the per-call
    reasoning check (Coordinator.reasoning_check)."""
    from augment.backends import openrouter as OR
    frozen = canonical(profile)
    snap = OR.load_snapshot(frozen['slug'])
    # K12 (d): the harness's expected_service reads the pinned endpoint's provider name from the frozen snapshot and
    # fails closed (ProfileMismatch, a ValueError) when the snapshot names none or is another model's
    names = U.expected_service(frozen, snap)['provider_names']
    provider = names[0]
    al = S.CFG['llm']['expected_service_aliases']
    be = backend_for(frozen)
    # K12 (c): the seal's two digests, named at the top level: params_digest (what is sent, prompt aside) and
    # context_digest (the snapshot, the pinned endpoint, the backend module). The approved plan records the first.
    return dict(profile=frozen, effective=be.effective_settings(),
                params_digest=be.params_digest, context_digest=be.context_digest,
                snapshot_sha=hashlib.sha256(S.canon(snap).encode()).hexdigest(),
                expected_service={'provider': provider, 'model': frozen['slug'],
                                  'provider_aliases': sorted(set(al['provider'].get(provider, []))
                                                             | set(names[1:])),
                                  'model_aliases': sorted(al['model'].get(frozen['slug'], []))},
                pricing=pricing_for(frozen), code_sha=code_sha(),
                harness_contract=DC.HARNESS_CONTRACT)   # P3 deliverable 6: the cohort's reasoning contract
