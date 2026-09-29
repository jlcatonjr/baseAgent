#!/usr/bin/env python3
"""llm_runner.py v8: the paid-run coordinator and writer (spec Part B), one model at a time (round-5 repairs).

Identity. A run is identified by its manifest: the model profile, the cell (world, arm, cap, grid spacing and, for
the temperature-zero extension, the required temperature, as declared in the configuration's llm_cells), the phase,
the seed and the number of periods. The manifest is in the start event of the run's journal. A published result or
a journal whose identity differs from the request stops the writer; nothing is skipped or resumed under another
identity. Results are published only from the journal, after it has been reconciled and replayed from disk
(ac_sim.finalize_journal), atomically, one file per run; runs.jsonl is rebuilt from them. Whether a run is a fixture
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
    reservation. Every request and receipt records these amounts, so the ledger is rebuilt from the records;
  * compares the upstream provider and model version in every receipt's metadata with the model's first ones; a
    change halts the directory at once (the changed receipt is kept) until a resolution with its reason is recorded.
    Runs on each side of a change are separate cohorts: the later cohort is descriptive unless a new prospective plan
    governs it.
The directory state (MODEL_STATE.json: the model, the call ceiling, the allocation and pricing rule, the first
provider, any halt and every amendment or resolution with its reason) is written atomically.

Production entry points require their preconditions: run_pilot needs a passed reliability screen for the model;
run_confirmatory needs the model's approved frozen plan (its hash recorded by approve_plan and verified on
loading) and a passed screen, and takes its seeds only from the plan. run_cell is the low-level interface the
tests and entry points use."""
import os, sys, json, glob, time, hashlib, threading, tempfile, fcntl
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ac_sim as S

CELLS = S.CFG['llm_cells']
RESULT_VERSION = 'v8'
MANIFEST_KEYS = ('model', 'cell', 'phase', 'seed', 'world', 'arm', 'tier', 'unconstrained', 'Q', 'grid_step', 'periods')
STATE = 'MODEL_STATE.json'


class InvalidExecution(Exception):
    pass


class IdentityConflict(Exception):
    """The requested run is not the recorded one (another model, cell, phase, grid or number of periods)."""


class ProviderDrift(Exception):
    """A receipt names another upstream provider or model version than the model's first ones."""


class Halted(Exception):
    """The model directory is halted (a provider change) until a resolution is recorded."""


class DirectoryBusy(Exception):
    """Another process holds the model directory."""


class PreconditionMissing(Exception):
    """A production entry point was called without its required artifact (a passed screen, an approved plan)."""


# ------------------------------------------------------------------------------------------------ identity
def model_key(profile):
    """The model a directory belongs to: the profile without its temperature (the temperature-zero extension is the
    same model and shares its budget)."""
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
    return sorted(p for p in glob.glob(os.path.join(out_dir, '*'))
                  if ('.journal.jsonl' in p or '.calllog.jsonl' in p) and '.torn-' not in p)


def recorded_usage(out_dir):
    """(requests, dollars) recorded in all of the directory's call records. A receipt's settled cost counts; a request
    without a receipt counts its reservation."""
    calls, usd = 0, 0.0
    for p in _record_files(out_dir):
        recs, _, _ = S.scan_journal(p)
        cost = {r['rid']: r.get('cost', 0.0) for r in recs if r.get('j') == 'recv'}
        for q in (r for r in recs if r.get('j') == 'req'):
            calls += 1
            usd += cost[q['rid']] if q['rid'] in cost else q.get('reserve', 0.0)
    return calls, usd


def recorded_attempts(out_dir):
    return recorded_usage(out_dir)[0]


def _set_aside(path, why):
    k = 1
    while os.path.exists(f'{path}.{why}-{k}'):
        k += 1
    os.replace(path, f'{path}.{why}-{k}')


def _unstarted(jpath):
    """A journal the process left before its first model call: no request and no end."""
    recs, _, _ = S.scan_journal(jpath)
    return not any(r.get('j') == 'req' or r.get('k') == 'end' for r in recs)


# ------------------------------------------------------------------------------------------------ the directory state
def load_state(out_dir):
    p = os.path.join(out_dir, STATE)
    return _read_json(p) if os.path.exists(p) else None


def _cost_of(pricing, text):
    tokens_in = len(text.encode()) * pricing.get('input_copies', 1) + pricing.get('overhead_tokens', 64)
    return (tokens_in * pricing['input_usd_per_mtok'] + pricing['max_output_tokens'] * pricing['output_usd_per_mtok']) / 1e6


def _settled_cost(pricing, reserve, recv):
    meta = recv.get('meta') if isinstance(recv.get('meta'), dict) else {}
    if 'cost' in meta:
        return float(meta['cost'])
    if 'prompt_tokens' in meta or 'completion_tokens' in meta:
        return (meta.get('prompt_tokens', 0) * pricing['input_usd_per_mtok']
                + meta.get('completion_tokens', 0) * pricing['output_usd_per_mtok']) / 1e6
    if 'err' in recv and recv['err'].get('kind') in S.MEDIATION_DENIALS:
        return 0.0                                                     # denied before the provider was reached
    return reserve


class Coordinator:
    def __init__(self, out_dir, profile, call_ceiling=None, allocation_usd=None, pricing=None, amend_reason=None):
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
        if st is None:
            st = dict(model=model_key(profile), call_ceiling=call_ceiling, allocation_usd=allocation_usd,
                      pricing=pricing, served_by=None, halt=None, amendments=[], resolutions=[], approved_plan=None)
        else:
            for k, v in (('call_ceiling', call_ceiling), ('allocation_usd', allocation_usd), ('pricing', pricing)):
                if v is not None and v != st.get(k):
                    if not amend_reason:
                        self.close()
                        raise IdentityConflict(f'the recorded {k} is {st.get(k)}; changing it to {v} needs a recorded reason')
                    st['amendments'].append(dict(field=k, previous=st.get(k), value=v, reason=amend_reason, wall=time.time()))
                    st[k] = v
        if st.get('allocation_usd') is not None and not st.get('pricing'):
            self.close()
            raise IdentityConflict('a dollar allocation needs a pricing rule')
        self.state = st
        self._save()
        self.calls_recorded, self.usd_recorded = recorded_usage(out_dir)
        self.reserved_calls, self.inflight_usd, self.owners = 0, 0.0, set()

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

    # ---------------------------------------------------------------- the gate the simulation calls (ac_sim.Run)
    def before_request(self, run, rid, text):
        with self.lock:
            if self.state.get('halt'):
                return None
            if self.state.get('allocation_usd') is None:
                return {}
            r = _cost_of(self.state['pricing'], text)
            if self.usd_recorded + self.inflight_usd + r > self.state['allocation_usd']:
                return None
            self.inflight_usd += r
            return {'reserve': r}

    def settle(self, run, req, recv):
        with self.lock:
            if self.state.get('allocation_usd') is None:
                return {}
            r = req.get('reserve', 0.0)
            c = _settled_cost(self.state['pricing'], r, recv)
            self.inflight_usd -= r; self.usd_recorded += c
            return {'cost': c}

    def after_receipt(self, run, recv):
        meta = recv.get('meta') if isinstance(recv.get('meta'), dict) else None
        if not meta or not ('provider' in meta or 'model' in meta):
            return
        pair = [meta.get('provider'), meta.get('model')]
        with self.lock:
            if self.state.get('served_by') is None:
                self.state['served_by'] = pair; self._save()
            elif pair != self.state['served_by']:
                where = f"{(getattr(run, 'run_info', None) or {}).get('cell')} seed {getattr(run, 'seed', None)}, request {recv['rid']}"
                self.state['halt'] = dict(reason=f"served by {pair}; the model's first runs were served by "
                                                 f"{self.state['served_by']}", at=where, wall=time.time())
                self._save()
                raise ProviderDrift(f'{where}: {self.state["halt"]["reason"]}')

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
                recs, _, _ = S.scan_journal(jpath)
                self.calls_recorded += sum(1 for r in recs if r.get('j') == 'req') - before

    def publish(self, jpath):
        with self.lock:
            res, st = S.finalize_journal(jpath)                  # reconciled, then replayed from disk, without the model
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
        with self.lock:
            if not self.state.get('halt'):
                return
            self.state['resolutions'].append(dict(halt=self.state['halt'], reason=reason, wall=time.time()))
            self.state['halt'] = None; self.state['served_by'] = None
            self._save()

    # ---------------------------------------------------------------- one run
    def run_task(self, profile, cell, phase, seed, client_factory, max_calls_per_run=S.KEEP, periods=None,
                 amend_reason=None, fixture=False):
        if not fixture:
            S.require_verified_harness()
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
            if rec['violations']:
                raise InvalidExecution(f'{_key(want)} was published as invalid: {rec["violation_detail"][:3]}')
            return dict(status='complete', cell=cell, seed=seed)
        fresh = not (os.path.exists(jpath) and os.path.getsize(jpath) > 0)
        if not fresh and _unstarted(jpath):
            _set_aside(jpath, 'unstarted'); fresh = True            # stopped before its first model call: nothing asked
        if not fresh:
            start, st = S.journal_header(jpath)
            diff = _differences(want, manifest_of_start(start))
            if diff:
                raise IdentityConflict(f'{_key(want)}: the journal records a different run: {diff}')
            if st['complete']:
                rec = self.publish(jpath)
                if rec['violations']:
                    raise InvalidExecution(f'{_key(want)}: {rec["violation_detail"][:3]}')
                return dict(status='complete', cell=cell, seed=seed)
            cap = st['limits'].get('max_calls')
            new_cap = cap if max_calls_per_run is S.KEEP else max_calls_per_run
            before = st['requests']
            remaining = None if new_cap is None else new_cap - before
        else:
            new_cap = None if max_calls_per_run is S.KEEP else max_calls_per_run
            before, remaining = 0, new_cap
        key = _key(want)
        if not self.admit(key, remaining):
            return dict(status='ceiling', cell=cell, seed=seed, recorded=self.calls_recorded,
                        ceiling=self.state.get('call_ceiling'), run_cap=new_cap)
        try:
            if fresh:
                j = S.Journal(jpath)
                try:
                    S.run_one(want['world'], S.llm_arm(CELLS[cell]['arm'], profile), want['Q'], seed,
                              client=client_factory(), journal=j, max_calls=new_cap, periods=want['periods'],
                              grid_step=want['grid_step'], run_info={'cell': cell, 'phase': phase}, gate=self,
                              fixture=fixture)
                finally:
                    j.close()
            else:
                S.resume_from_journal(jpath, client_factory(), max_calls=new_cap, amend_reason=amend_reason, gate=self)
        except S.InfrastructureInterrupt as stop:
            return dict(status='halted', cell=cell, seed=seed, pending_oid=stop.pending['oid'],
                        budget=bool(stop.pending.get('budget')), gate=bool(stop.pending.get('gate')),
                        attempts=stop.pending['att'])
        finally:
            self.release(key, remaining, jpath, before)
        rec = self.publish(jpath)
        if rec['violations']:
            raise InvalidExecution(f'{_key(want)}: {rec["violation_detail"][:3]}')
        return dict(status='complete', cell=cell, seed=seed)

    def run(self, profile, tasks, client_factory, workers=1, **kw):
        """Run (cell, phase, seed) tasks in the given order with `workers` threads; a task starts only when a worker
        is free, so the order is the order of starting. After a halt, a spent allocation or a ceiling, no further task
        starts. Returns the statuses of the tasks that ran, in task order."""
        statuses = [None] * len(tasks); stop = threading.Event(); errors = []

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
def _served_pairs(jpath):
    pairs = set()
    for r in S.scan_journal(jpath)[0]:
        meta = r.get('meta') if r.get('j') == 'recv' else None
        if isinstance(meta, dict) and ('provider' in meta or 'model' in meta):
            pairs.add((meta.get('provider'), meta.get('model')))
    return sorted([list(p) for p in pairs], key=str)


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
                code_sha=hashlib.sha256(S.canon(start['code']).encode()).hexdigest(),
                journal=os.path.basename(jpath), journal_sha=_sha(jpath), writer_sha=_sha(os.path.abspath(__file__)),
                published=time.time())


def collect_results(out_dir):
    rows = [_read_json(p) for p in glob.glob(os.path.join(out_dir, '*.result.json'))]
    return sorted(rows, key=lambda r: (r['cell'], r['phase'], r['seed']))


# ------------------------------------------------------------------------------------------------ low-level interface
def run_cell(profile, cell, phase, seeds, client_factory, out_dir, max_calls_per_run=S.KEEP, periods=None,
             amend_reason=None, call_ceiling=None, allocation_usd=None, pricing=None, fixture=False, workers=1):
    """Run (or finish) the listed seeds of one cell for one model through a coordinator (serial when workers is 1).
    max_calls_per_run: the cap for fresh runs (KEEP means none); for a resumed run the recorded cap holds, and a
    different value needs amend_reason. Not a production entry point: it checks no screen or plan."""
    with Coordinator(out_dir, profile, call_ceiling, allocation_usd, pricing, amend_reason) as co:
        sts = co.run(profile, [(cell, phase, s) for s in seeds], client_factory, workers=workers,
                     max_calls_per_run=max_calls_per_run, periods=periods, amend_reason=amend_reason, fixture=fixture)
    bad = [s for s in sts if s['status'] != 'complete']
    return bad[0] if bad else dict(status='complete', cell=cell, phase=phase, runs=len(seeds))


def interleave(seeds_by_cell, order=None):
    order = order or [c for c in S.CFG['core_cells'] if c in seeds_by_cell]
    return [(c, seeds_by_cell[c][i]) for i in range(max(len(v) for v in seeds_by_cell.values()))
            for c in order if i < len(seeds_by_cell[c])]


def run_interleaved(profile, seeds_by_cell, phase, client_factory, out_dir, order=None, workers=1, call_ceiling=None,
                    allocation_usd=None, pricing=None, amend_reason=None, **kw):
    """Runs started in the fixed interleaved order of Part B (run 1 of each cell, then run 2 of each, ...), by
    `workers` threads under one coordinator."""
    tasks = [(c, phase, s) for c, s in interleave(seeds_by_cell, order)]
    with Coordinator(out_dir, profile, call_ceiling, allocation_usd, pricing, amend_reason) as co:
        sts = co.run(profile, tasks, client_factory, workers=workers, amend_reason=amend_reason, **kw)
    bad = [s for s in sts if s['status'] != 'complete']
    return bad[0] if bad else dict(status='complete', phase=phase)


# ------------------------------------------------------------------------------------------------ production entry points
def screen_passed(out_dir, profile):
    p = os.path.join(out_dir, 'SCREEN_RESULT.json')
    if not os.path.exists(p):
        return False
    r = _read_json(p)
    return bool(r.get('passed')) and r.get('model') == dict(profile)


def run_screen_for_model(profile, client, out_dir, **coord):
    """The reliability screen (A8) with its record in the model directory, under the model's coordinator (spending
    and drift checks); writes SCREEN_RESULT.json."""
    import screen as SC
    prompts, shortfall = SC.select_prompts()
    with Coordinator(out_dir, profile, **coord) as co:
        res = SC.run_screen(client, prompts, os.path.join(out_dir, 'SCREEN.calllog.jsonl'), gate=co)
        _write_atomic(os.path.join(out_dir, 'SCREEN_RESULT.json'),
                      dict(model=dict(profile), passed=res['passed'], unusable=res['unusable'], prompts=res['prompts'],
                           cutoff=res['cutoff'], shortfall=shortfall, record='SCREEN.calllog.jsonl'))
    return res


def pilot_seeds(cell):
    b = S.CFG['seed_blocks']['pilot']; k = S.CFG['core_cells'].index(cell)
    return [b['first'] + b['per_cell_offset'] * k + i for i in range(b['runs'])]


def run_pilot(profile, client_factory, out_dir, workers=1, max_calls_per_run=None, **coord):
    if not screen_passed(out_dir, profile):
        raise PreconditionMissing('the model has no passed reliability screen in this directory')
    seeds = {c: pilot_seeds(c) for c in S.CFG['core_cells']}
    return run_interleaved(profile, seeds, 'pilot', client_factory, out_dir, workers=workers,
                           max_calls_per_run=max_calls_per_run, **coord)


def approve_plan(out_dir, profile, plan_path, reason):
    """Record the frozen plan's hash as the model's approved plan (a change of an approved plan needs its reason)."""
    sys.path.insert(0, os.path.join(S.ROOT, 'analysis'))
    import analyze as Z
    plan = Z.verify_plan(_read_json(plan_path))
    with Coordinator(out_dir, profile) as co:
        if co.state.get('approved_plan') and co.state['approved_plan']['sha'] != plan['plan_sha']:
            co.state['amendments'].append(dict(field='approved_plan', previous=co.state['approved_plan'],
                                               value=plan['plan_sha'], reason=reason, wall=time.time()))
        co.state['approved_plan'] = dict(sha=plan['plan_sha'], path=os.path.abspath(plan_path), reason=reason,
                                         wall=time.time())
        co._save()
    return plan['plan_sha']


def run_confirmatory(profile, client_factory, out_dir, workers=1, **coord):
    """The confirmatory runs of the approved plan, in the interleaved order, with the plan's per-run cap."""
    if not screen_passed(out_dir, profile):
        raise PreconditionMissing('the model has no passed reliability screen in this directory')
    st = load_state(out_dir) or {}
    ap = st.get('approved_plan')
    if not ap:
        raise PreconditionMissing('the model has no approved frozen plan')
    sys.path.insert(0, os.path.join(S.ROOT, 'analysis'))
    import analyze as Z
    plan = Z.verify_plan(_read_json(ap['path']), approved_sha=ap['sha'])
    if plan['model'] != dict(profile):
        raise IdentityConflict('the approved plan is for another model profile')
    seeds = {c: plan['cells'][c]['seeds'] for c in S.CFG['core_cells']}
    return run_interleaved(profile, seeds, 'confirmatory', client_factory, out_dir, workers=workers,
                           max_calls_per_run=plan.get('max_calls_per_run'), **coord)
