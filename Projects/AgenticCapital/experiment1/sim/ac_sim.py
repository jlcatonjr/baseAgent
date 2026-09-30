#!/usr/bin/env python3
"""ac_sim.py v11: the instrumented simulation for Agentic Capital experiment 1 (harness-a12-v1; v11: invalid usage
caught at the transport becomes an accounting error receipt, and error receipts reach the coordinator's check).

Jim's market (baseAgent models/zi_traders.py: Market, MarketHandle, ZITrader, ZIMarketModel, RandomActivation) is
used as built. This module drives it one run at a time and adds:

  * an append-only event stream for every run: every decision opportunity whatever its outcome (a quote, no quote,
    the reason), the book the trader faced, the trader's learning state for ZIP and GD, every quote's immediate
    outcome (ignored, standing, trade), every trade with both quote ids and both quote prices (the crossing trader's
    fill is booked at once and named in the trade), every later booking of a fill, every expiry, the scheduler order
    of every turn, and each period's stopping cause. The stream is hashed; the configuration and code identity,
    including every harness file the simulation imports, are in its first event;
  * a period driver that reproduces the harness's ZIMarketModel.run_period step for step (same random draws) and,
    in capped cells, ends the period at the trade that reaches the cap;
  * a complete transition check on every submission against the harness's own book, plus reconciliation of the
    quote-id mirror, the harness transaction list, every trader's ledger, and the formal checks;
  * the non-LLM traders (ZI-C, ZI-U, TAKE, ZIP, GD) and the LLM arm: prompt rendering (prompts.py), the harness's
    strict parser wrapped so that no reply can raise, no substitution when a reply is unusable, a frozen model
    profile per arm, a durable journal (the run's limits and runtime when it starts; a request record with a
    run-unique request id before every model call and a receipt naming that id after it, synced to disk), a halt
    when the model cannot be reached or the run's call cap is spent, and resumption from the journal: a torn final
    record is cut at the last complete record (and kept aside), every request is matched to its receipt by id (a
    request without a receipt stays an attempt of unknown outcome, however many stops there were), the committed
    prefix is re-driven and checked event by event, the interrupted opportunity must match exactly, a reply already
    received is applied without asking again, the recorded call cap holds unless an amendment is recorded, and each
    opportunity is applied once; a complete journal is finalized by replaying it from disk, without the model;
  * decision replay: re-running a recorded run with every decision (for LLM arms, every reply) served from its
    record, comparing every event.

Arms are declared in the configuration (config/experiment1_v11.json, "arms"); nothing is inferred from a name.
Each Run binds its traders to itself through a per-run subclass; model construction is serialized by a lock.
No language model is called unless a client is passed in. Paid runs require the harness checkout to be verified
as the declared commit (require_verified_harness)."""
import os, sys, json, math, time, hashlib, subprocess, threading, statistics as st
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CONFIG_PATH = os.path.join(ROOT, 'config', 'experiment1_v11.json')
CFG = json.load(open(CONFIG_PATH))
BA = os.path.join(ROOT, 'baseAgent')
sys.path.insert(0, BA)
sys.path.insert(0, HERE)
import models.zi_traders as Z          # noqa: E402  (Jim's market, unmodified)
import augment.llm_choice as LC        # noqa: E402  (Jim's strict parser)
import prompts as PR                   # noqa: E402

GRID = CFG['price_grid']
_BUILD_LOCK = threading.Lock()
HARNESS_FILES = ('models/zi_traders.py', 'augment/llm_choice.py', 'augment/manager.py', 'augment/caveat.py',
                 'augment/harness.py', 'baseagent/agent.py', 'baseagent/capability.py', 'baseagent/model.py',
                 'baseagent/scheduler.py', 'augment/backends/__init__.py', 'augment/backends/openrouter.py',
                 'augment/backends/reply.py')
HARNESS_DIRS = ('augment/backends/snapshots',)   # the frozen endpoint snapshots the backends check profiles against


def _harness_dir_files():
    out = []
    for d in HARNESS_DIRS:
        p = os.path.join(BA, d)
        if os.path.isdir(p):
            out += sorted(os.path.join(d, f) for f in os.listdir(p) if os.path.isfile(os.path.join(p, f)))
    return out


def _sha_file(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def _harness_head():
    """The harness checkout must be the declared commit, with the imported files unmodified. A git failure (not a
    checkout, git missing, a non-zero exit) is recorded as unknown, never as verified."""
    try:
        h = subprocess.run(['git', '-C', BA, 'rev-parse', 'HEAD'], capture_output=True, text=True, timeout=20)
        d = subprocess.run(['git', '-C', BA, 'status', '--porcelain', '--'] + list(HARNESS_FILES) + list(HARNESS_DIRS),
                           capture_output=True, text=True, timeout=20)
    except Exception:                                   # noqa: BLE001  (not a git checkout: recorded as unknown)
        return None
    if h.returncode != 0 or d.returncode != 0:
        return None
    head = h.stdout.strip() or None; dirty = d.stdout.strip()
    if head and not head.startswith(CFG['harness']['commit']):
        raise RuntimeError(f"harness checkout {head[:12]} is not the declared commit {CFG['harness']['commit']}")
    if dirty:
        raise RuntimeError('harness files imported by the simulation have local modifications:\n' + dirty)
    return head


SIM_MODULES = ('llm_runner.py', 'calllog.py', 'screen.py', 'diagnostics.py', 'service.py', 'run_controls.py')


def _sim_module_hashes():
    return {m: _sha_file(os.path.join(HERE, m)) for m in SIM_MODULES}


def _harness_file_hashes():
    return {f: _sha_file(os.path.join(BA, f)) for f in list(HARNESS_FILES) + _harness_dir_files()}


CODE_ID = {'ac_sim': _sha_file(os.path.abspath(__file__)), 'prompts': _sha_file(PR.__file__),
           'config': _sha_file(CONFIG_PATH), 'harness_commit': CFG['harness']['commit'],
           'harness_head': _harness_head(), 'harness_files': _harness_file_hashes(),
           'sim_modules': _sim_module_hashes()}
RUNTIME = {'python': sys.version.split()[0], 'platform': sys.platform}   # recorded; not required for replay


def require_verified_harness():
    """Paid runs and the final comparator block need the harness checkout verified as the declared commit with the
    imported files unmodified. The identity above records None when git is unavailable or fails (usable only for
    explicitly labelled fixture runs); here that is refused."""
    if not CODE_ID['harness_head']:
        raise RuntimeError('the harness checkout could not be verified as the declared commit '
                           f"{CFG['harness']['commit']}; paid runs and the final comparator block refuse to start")
    head = _harness_head()                              # rechecked now (round 6), not read from the import-time cache
    if head != CODE_ID['harness_head']:
        raise RuntimeError('the harness checkout changed since the simulation was loaded')
    now = dict(harness_files=_harness_file_hashes(), sim_modules=_sim_module_hashes(), ac_sim=_sha_file(os.path.abspath(__file__)),
               prompts=_sha_file(PR.__file__), config=_sha_file(CONFIG_PATH))
    changed = sorted(k for k, v in now.items() if v != CODE_ID[k])
    if changed:
        raise RuntimeError(f'files of the execution identity changed since the simulation was loaded: {changed}')


class InfrastructureInterrupt(Exception):
    """The model could not be reached (provider, network, mediation) after the declared retries, or the run's call
    budget is spent. Not a model decision: the run halts; `run.events` holds the committed prefix and `pending` the
    interrupted opportunity, its prompt hash and its failed attempts. The journal, if any, already holds both."""
    def __init__(self, run, pending):
        why = 'the call budget is spent' if pending.get('budget') else f"could not reach the model: {pending['att']}"
        super().__init__(f"opportunity {pending['oid']}: {why}")
        self.run = run
        self.pending = pending


class ReplayMismatch(Exception):
    """A replayed or resumed run diverged from its record, or a resumption asked for something the record forbids."""


class JournalCorrupt(Exception):
    """A journal record other than the last is malformed, or the records contradict each other."""


KEEP = object()                                         # resume with the call cap recorded in the journal


# ------------------------------------------------------------------------------------------------ helpers
def grid_menu(lo, hi, step=None):
    step = step or GRID['step']
    k0 = math.ceil((lo - GRID['low']) / step)
    k1 = math.floor((hi - GRID['low']) / step)
    return [GRID['low'] + k * step for k in range(k0, k1 + 1)]


def legal_range(a, w, unconstrained):
    if unconstrained:
        return w['c_min'], w['v_max']
    return (w['c_min'], a.valuation) if a.role == 'buyer' else (a.valuation, w['v_max'])


def max_gains(values, costs):
    v = sorted(values, reverse=True); c = sorted(costs)
    return sum(max(0, v[i] - c[i]) for i in range(min(len(v), len(c))))


def feasible_residual_gains(values, costs, k, constrained, step=None):
    """The largest gains the untraded traders could still realize with at most k more trades, when every trade is at
    a grid price and, in constrained arms, inside both traders' no-loss ranges. For m further trades the m highest
    values and m lowest costs give the most gains and are the easiest to match; in a constrained arm they can all
    trade exactly when, paired in increasing order (lowest value with lowest cost, and so on), every pair has a grid
    price between cost and value. The best total over m <= k is returned. (v5 paired the highest value with the
    lowest cost, which wrongly rejected feasible rosters; round 3.)"""
    v = sorted(values, reverse=True); c = sorted(costs)
    best = 0
    for m in range(1, min(k, len(v), len(c)) + 1):
        top = sorted(v[:m]); low = c[:m]
        if constrained and not all(grid_menu(low[i], top[i], step) for i in range(m)):
            continue
        best = max(best, sum(top) - sum(low))
    return best


def competitive_interval(values, costs):
    v = sorted(values, reverse=True); c = sorted(costs)
    q = 0
    while q < min(len(v), len(c)) and v[q] >= c[q]:
        q += 1
    lo = max(c[q - 1], v[q] if q < len(v) else c[q - 1])
    hi = min(v[q - 1], c[q] if q < len(c) else v[q - 1])
    return q, lo, hi


_ENC = json.JSONEncoder(sort_keys=True, separators=(',', ':'))


def canon(obj):
    return _ENC.encode(obj)


def stream_sha(events):
    """The trace hash: SHA-256 of the canonical JSON (sorted keys, compact separators) of the whole event list."""
    return hashlib.sha256(canon(events).encode()).hexdigest()


def classify_reply(reply, n):
    """Total: never raises. Returns (index, None) for a usable reply, else (None, reason). An all-digit token too long
    for int() (Python 3.11 and later cap string-to-int conversion at 4,300 digits) is out of range, not a crash."""
    try:
        idx = LC.parse_index(reply, n)
    except ValueError:
        return None, 'out_of_range'
    except Exception:                                   # noqa: BLE001
        return None, 'unparseable'
    if idx is not None:
        return idx, None
    if not reply.strip():
        return None, 'empty'
    try:
        v = LC._strict_int(reply)
    except ValueError:
        return None, 'out_of_range'
    except Exception:                                   # noqa: BLE001
        return None, 'unparseable'
    return None, ('out_of_range' if v is not None else 'unparseable')


def resolve_arm(arm):
    """An arm is looked up by its declared label, or given as a full dict; every field is explicit. An LLM arm must
    carry a frozen model profile (provider, slug, temperature, max_tokens, and any other settings)."""
    if isinstance(arm, str):
        if arm not in CFG['arms']:
            raise KeyError(f"unknown arm {arm!r}; declared arms: {sorted(CFG['arms'])}")
        spec = dict(CFG['arms'][arm]); spec['label'] = arm
    else:
        spec = dict(arm); spec.setdefault('label', 'custom')
    if spec.get('policy') not in ('zi', 'take', 'zip', 'gd', 'llm'):
        raise ValueError(f"unknown policy {spec.get('policy')!r}")
    if not isinstance(spec.get('unconstrained'), bool):
        raise ValueError('an arm must declare unconstrained as true or false')
    if spec['unconstrained'] and spec['policy'] in ('take', 'zip', 'gd'):
        raise ValueError('the informed controls are defined on constrained menus only')
    if spec['policy'] == 'zip':
        prm = spec.get('zip_params')
        if isinstance(prm, str):
            prm = CFG['informed_controls'][prm]['params']
        need = ('beta_lo', 'beta_hi', 'gamma_lo', 'gamma_hi', 'm_lo', 'm_hi', 'cr', 'ca')
        if not isinstance(prm, dict) or any(k not in prm for k in need):
            raise ValueError('a ZIP arm needs all eight parameters')
        spec['zip_params'] = {k: prm[k] for k in need}
        if spec.get('zip_learning') not in ('latent', 'posted'):
            raise ValueError('zip_learning must be latent or posted')
    if spec['policy'] == 'llm':
        if spec.get('tier') not in ('A', 'B'):
            raise ValueError('an LLM arm needs tier A or B')
        prof = spec.get('model')
        need = CFG['llm']['profile_keys']
        if not isinstance(prof, dict) or any(k not in prof for k in need):
            raise ValueError('an LLM arm needs a frozen model profile with ' + ', '.join(need))
        extra = sorted(set(prof) - set(need) - set(CFG['llm'].get('optional_profile_keys', ())))
        if extra:
            raise ValueError(f'the model profile has undeclared keys {extra}')
    return spec


def llm_arm(label, profile):
    """A declared LLM arm with its frozen model profile attached."""
    return dict(CFG['arms'][label], label=label, model=json.loads(json.dumps(profile)))   # a deep, JSON-plain copy


class Trader(Z.ZITrader):
    """Jim's ZITrader, with its turn handled by the run that owns it (a per-run subclass carries the run)."""
    __slots__ = ()
    _run = None

    def step(self):
        self._run.agent_step(self)


class Journal:
    """Append-only JSON lines, each flushed and synced to disk before the caller goes on. A fresh run's journal must
    not exist yet (or be empty); resume_from_journal() reopens an existing one after recover_journal()."""
    def __init__(self, path, known_ps=None, fresh=True):
        if fresh and os.path.exists(path) and os.path.getsize(path) > 0:
            raise JournalCorrupt(f'{path}: a fresh run cannot start on an existing journal')
        self.path = path; self.f = open(path, 'a'); self.known_ps = set(known_ps or ())

    def write(self, rec):
        self.f.write(canon(rec) + '\n'); self.f.flush(); os.fsync(self.f.fileno())

    def close(self):
        self.f.close()


PENDING_KEYS = ('oid', 'p', 't', 's', 'a', 'bk', 'n', 'st')


# ------------------------------------------------------------------------------------------------ the run
class Run:
    def __init__(self, world, arm, Q, seed, periods=None, record=False, client=None, decisions=None,
                 grid_step=None, descending=False, expect=None, journal=None, journal_from=0, max_calls=None,
                 run_info=None, next_rid=1, gate=None, fixture=False):
        self.arm = resolve_arm(arm); self.label = self.arm['label']; self.pol = self.arm['policy']
        self.world = world; self.w = w = CFG['worlds'][world]; self.Q = Q; self.seed = seed
        self.periods = periods or CFG['periods_per_run']; self.turns = CFG['quote_turns_per_period']
        self.quiet = CFG['quiescence_ticks']
        self.unconstrained = self.arm['unconstrained']
        self.grid_step = grid_step or GRID['step']; self.descending = bool(descending)
        with _BUILD_LOCK:                                 # the harness builds its roster from make_schedule()
            saved = Z.make_schedule
            Z.make_schedule = lambda: (list(w['values']), list(w['costs']))
            try:
                self.model = m = Z.ZIMarketModel(seed=seed, ceiling=w['v_max'])
            finally:
                Z.make_schedule = saved
        cls = type('RunTrader', (Trader,), {'__slots__': (), '_run': self})
        for a in m.agents:
            a.__class__ = cls
        self.by_aid = {a.aid: a for a in m.agents}
        self.maxg = max_gains(w['values'], w['costs'])
        self.qstar, self.ci_lo, self.ci_hi = competitive_interval(w['values'], w['costs'])
        self.mid = (self.ci_lo + self.ci_hi) / 2
        d, s = sorted(w['values'], reverse=True), sorted(w['costs'])
        self.v_marg, self.c_marg = d[self.qstar - 1], s[self.qstar - 1]
        self.capbest = sum(d[i] - s[i] for i in range(min(Q, self.qstar))) if Q else self.maxg
        self.Q_formal = Q if Q else CFG['formal_Q_uncapped']
        self.band = w['v_max'] - w['c_min']
        self.grid_all = set(grid_menu(w['c_min'], w['v_max'], self.grid_step))
        self.menus = {}
        for a in m.agents:
            lo, hi = legal_range(a, w, self.unconstrained)
            mn = grid_menu(lo, hi, self.grid_step)
            self.menus[a.aid] = (mn, set(mn), sum(mn) / len(mn))
        # the model and its record
        self.client = client; self.decisions = decisions; self._dix = 0
        if self.pol == 'llm' and client is None and decisions is None:
            raise ValueError('an LLM arm needs a client')
        live = client.live if isinstance(client, RecordedClient) else client
        if self.pol == 'llm' and live is not None and getattr(live, 'profile', None) != self.arm['model']:
            raise ValueError('the live client is not the model the arm declares (profiles differ)')
        self.record = bool(record) or self.pol == 'llm'
        self.events = []                                  # kept in the result only when recording
        self.prompts = {}
        self.n_events = 0
        self.expect = expect
        self.journal = journal; self.journal_from = journal_from
        self.max_calls = max_calls; self.calls_committed = 0; self.calls_session = 0; self._pending_done = False
        self.next_rid = next_rid                          # run-unique request ids (continued across resumptions)
        self.run_info = dict(run_info) if run_info else None
        self.gate = gate                                  # the paid-run coordinator's spending and drift checks
        self.quotes = []; self.trades = []; self.book = {'bid': None, 'ask': None}   # the mirror holds quote ids
        self.period = -1; self.cur_turn = None; self.cur_slot = None
        self.opportunities = 0; self.no_quote = 0; self.usable = 0
        self.viol = defaultdict(int); self.viol_detail = []; self.late_bookings = 0
        self.wealth = {a.aid: CFG['initial_wealth'] for a in m.agents}
        self.ds = defaultdict(float)
        if self.pol == 'zip':
            pz = self.zp = self.arm['zip_params']; self.zip_learning = self.arm['zip_learning']; self.zs = {}
            for a in m.agents:
                r = a.cap('rng'); mg = pz['m_lo'] + (pz['m_hi'] - pz['m_lo']) * r.random()
                self.zs[a.aid] = dict(beta=pz['beta_lo'] + (pz['beta_hi'] - pz['beta_lo']) * r.random(),
                                      gamma=pz['gamma_lo'] + (pz['gamma_hi'] - pz['gamma_lo']) * r.random(),
                                      prev=0.0, margin=(-mg if a.role == 'buyer' else mg))
        if self.pol == 'gd':
            self.gd_msgs = []; self.gd_by_qid = {}; self.trades_so_far = 0
        extra = {'run': self.run_info} if self.run_info else {}
        self.emit('start', world=world, arm=self.arm, Q=Q, seed=seed, periods=self.periods,
                  grid_step=self.grid_step, descending=self.descending, code=CODE_ID, **extra)
        if self.journal is not None and journal_from == 0:        # a fresh journal: the run's limits and runtime
            self.limits = {'max_calls': max_calls, 'trader_budget': getattr(live, 'budget', None),
                           'fixture': bool(fixture), 'harness_verified': bool(CODE_ID['harness_head'])}
            self._j(dict({'j': 'limits'}, **self.limits))
            self._j({'j': 'session', 'kind': 'start', 'runtime': RUNTIME, 'wall': time.time()})

    # ---------------------------------------------------------------- the record
    def emit(self, k, **data):
        """Append one event. The stream is hashed once, at the end of the run, as canonical JSON (sorted keys,
        compact separators) of the whole event list; a replay compares every event as it is produced; a journal
        receives every event from `journal_from` on, synced to disk."""
        ev = {'e': self.n_events, 'k': k}
        ev.update(data)
        if self.expect is not None:
            if self.n_events >= len(self.expect):
                raise ReplayMismatch(f'event {self.n_events}: the replay produced more events than the record')
            if self.expect[self.n_events] != ev:
                raise ReplayMismatch(f'event {self.n_events} differs\n recorded {canon(self.expect[self.n_events])}\n'
                                     f' replayed {canon(ev)}')
        self.n_events += 1
        self.events.append(ev)
        if self.journal is not None and ev['e'] >= self.journal_from:
            self.journal.write(ev)

    def _v(self, kind, detail=None):
        self.viol[kind] += 1
        if len(self.viol_detail) < 25:
            self.viol_detail.append({'kind': kind, 'period': self.period, 'turn': self.cur_turn, 'detail': detail})

    # ---------------------------------------------------------------- views
    def native_book(self):
        mk = self.model.market
        bb, ba = mk.best_bid, mk.best_ask
        return [bb[0] if bb else None, bb[1].aid if bb else None, ba[0] if ba else None, ba[1].aid if ba else None]

    def book_prices(self):
        mk = self.model.market
        return mk.best_bid_price(), mk.best_ask_price()

    def menu(self, a):
        return self.menus[a.aid][0]

    def period_trades(self):
        return len(self.model.market.transactions)

    # ---------------------------------------------------------------- non-LLM policies
    def policy_zi(self, a):
        opts = self.menu(a)
        return opts[a.cap('rng').randint(0, len(opts) - 1)]

    def policy_take(self, a):
        bb, ba = self.book_prices()
        if a.role == 'buyer' and ba is not None and ba < a.valuation:
            return ba
        if a.role == 'seller' and bb is not None and bb > a.valuation:
            return bb
        return self.policy_zi(a)

    # ZIP ------------------------------------------------------------------
    def zip_latent(self, a):
        return a.valuation * (1.0 + self.zs[a.aid]['margin'])

    def zip_posted(self, a):
        lo, hi = legal_range(a, self.w, False)
        p = min(max(self.zip_latent(a), lo), hi)
        return min(grid_menu(lo, hi, self.grid_step), key=lambda x: (abs(x - p), x))

    def policy_zip(self, a):
        return self.zip_posted(a)

    def zip_available(self, a):
        return a.active and a.aid not in self.model.market._fills

    def zip_alter(self, a, target):
        z = self.zs[a.aid]
        p = self.zip_latent(a) if self.zip_learning == 'latent' else float(self.zip_posted(a))
        change = (1.0 - z['gamma']) * z['beta'] * (target - p) + z['gamma'] * z['prev']
        z['prev'] = change
        new = (p + change) / a.valuation - 1.0
        if a.role == 'buyer':
            if -1.0 <= new < 0.0:
                z['margin'] = new
        elif new > 0.0:
            z['margin'] = new

    def zip_event(self, accepted, side, q):
        cr, ca = self.zp['cr'], self.zp['ca']
        for a in self.model.agents:
            rng = a.cap('rng')
            up = lambda x: x * (1.0 + cr * rng.random()) + ca * rng.random()      # noqa: E731
            down = lambda x: x * (1.0 - cr * rng.random()) - ca * rng.random()    # noqa: E731
            p = self.zip_latent(a) if self.zip_learning == 'latent' else float(self.zip_posted(a))
            avail = self.zip_available(a)
            if a.role == 'seller':
                if accepted:
                    if p <= q: self.zip_alter(a, up(q))
                    elif side == 'bid' and avail and p >= q: self.zip_alter(a, down(q))
                elif side == 'ask' and avail and p >= q: self.zip_alter(a, down(q))
            else:
                if accepted:
                    if p >= q: self.zip_alter(a, down(q))
                    elif side == 'ask' and avail and p <= q: self.zip_alter(a, up(q))
                elif side == 'bid' and avail and p <= q: self.zip_alter(a, up(q))

    # GD -------------------------------------------------------------------
    def gd_window(self):
        lo_ep = self.trades_so_far - 5
        return [r for r in self.gd_msgs if r['episode'] >= lo_ep and r['status'] != 'pending']

    @staticmethod
    def gd_belief(role, x, W):
        if role == 'seller':
            num = sum(1 for r in W if (r['side'] == 'ask' and r['status'] == 'accepted' and r['price'] >= x)
                      or (r['side'] == 'bid' and r['price'] >= x))
            den = num + sum(1 for r in W if r['side'] == 'ask' and r['status'] == 'rejected' and r['price'] <= x)
        else:
            num = sum(1 for r in W if (r['side'] == 'bid' and r['status'] == 'accepted' and r['price'] <= x)
                      or (r['side'] == 'ask' and r['price'] <= x))
            den = num + sum(1 for r in W if r['side'] == 'bid' and r['status'] == 'rejected' and r['price'] >= x)
        return num / den if den else 0.0

    def policy_gd(self, a):
        opts = self.menu(a); bb, ba = self.book_prices(); W = self.gd_window(); v = a.valuation
        evs = []
        for x in opts:
            if a.role == 'buyer':
                if ba is not None and x >= ba: evs.append((x, v - ba, 'cross'))
                elif bb is not None and x <= bb: evs.append((x, 0.0, 'ignored'))
                else: evs.append((x, (v - x) * self.gd_belief('buyer', x, W) if W else None, 'stand'))
            else:
                if bb is not None and x <= bb: evs.append((x, bb - v, 'cross'))
                elif ba is not None and x >= ba: evs.append((x, 0.0, 'ignored'))
                else: evs.append((x, (x - v) * self.gd_belief('seller', x, W) if W else None, 'stand'))
        if not W:
            crosses = [e for e in evs if e[2] == 'cross' and e[1] > 0]
            if not crosses:
                return self.policy_zi(a)
            evs = crosses
        order = list(reversed(evs)) if a.role == 'buyer' else evs      # ties to the price more likely to trade
        best = None
        for x, ev, _ in order:
            if ev is None:
                continue
            if best is None or ev > best[1] + 1e-12:
                best = (x, ev)
        return best[0]

    def state_snapshot(self, a):
        """The learning state the trader decides from (recorded at every opportunity; recomputed in replay)."""
        if self.pol == 'zip':
            z = self.zs[a.aid]
            return {'margin': z['margin'], 'prev': z['prev']}
        if self.pol == 'gd':
            W = self.gd_window()
            fp = ','.join(f"{r['side'][0]}{r['price']}{r['status'][0]}{r['episode']}" for r in W)
            return {'window': len(W), 'fp': hashlib.sha1(fp.encode()).hexdigest()[:16]}
        return None

    # ---------------------------------------------------------------- the LLM arm
    def _j(self, rec):
        if self.journal is not None:
            self.journal.write(rec)

    def _finish_llm(self, reply, options, ps, attempts, meta, rid):
        idx, why = classify_reply(reply, len(options))
        rec = {'ps': ps, 'rp': reply, 'ix': idx, 'att': attempts, 'rid': rid}
        if meta is not None:
            rec['meta'] = meta
        if idx is None:
            return {'price': None, 'who': 'model', 'reason': why, 'llm': rec}
        self.usable += 1
        return {'price': options[idx], 'who': 'model', 'reason': None, 'llm': rec}

    def decide_llm(self, a, ctx):
        mn = self.menu(a)
        bbp, bbo, bap, bao = ctx['bk']
        tier = self.arm['tier']
        book = {'bid': None if bbp is None else (bbp, bbo == a.aid), 'ask': None if bap is None else (bap, bao == a.aid)}
        text, options = PR.render(tier, a.role, a.valuation, mn, book if tier == 'B' else None,
                                  unconstrained=self.unconstrained, cap=self.Q, trades_so_far=ctx['n'],
                                  turns=self.turns, quiescence=self.quiet, descending=self.descending)
        ps = hashlib.sha256(text.encode()).hexdigest()
        self.prompts[ps] = text
        oid = ctx['oid']; cl = self.client
        if isinstance(cl, RecordedClient) and cl.has_record(oid):          # replay or the committed prefix
            res = cl.replay(a.aid, oid, ps)
            return self._finish_llm(res.value, options, ps, list(cl.recorded_attempts(oid)), res.meta,
                                    cl.recorded_rid(oid))
        attempts = []
        pend = getattr(cl, 'pending', None)
        if pend is not None and not self._pending_done:                    # the first opportunity after the prefix
            want = {k: pend.get(k) for k in PENDING_KEYS}; have = {k: ctx.get(k) for k in PENDING_KEYS}
            want['ps'] = pend.get('ps'); have['ps'] = ps
            if want != have:
                diff = {k: (want[k], have[k]) for k in want if want[k] != have[k]}
                raise ReplayMismatch(f'the interrupted opportunity does not match the re-driven one: {diff}')
            self._pending_done = True
            attempts = list(pend['att'])                                   # errors and unknown outcomes, by request id
            if pend.get('reply') is not None:                             # received before the stop: apply, do not ask
                return self._finish_llm(pend['reply'], options, ps, attempts, pend.get('meta'), pend.get('rid'))
        tries = 0
        while tries < 1 + CFG['llm']['infra_retries']:
            if self.max_calls is not None and self.calls_committed + len(attempts) + 1 > self.max_calls:
                raise InfrastructureInterrupt(self, dict(ctx, ps=ps, att=attempts, budget=True))
            extra = self.gate.before_request(self, self.next_rid, text) if self.gate is not None else {}
            if extra is None:                             # the coordinator refuses: spending allocation or a halt
                raise InfrastructureInterrupt(self, dict(ctx, ps=ps, att=attempts, budget=True, gate=True))
            tries += 1
            rid = self.next_rid; self.next_rid += 1
            req = {'j': 'req', 'rid': rid, 'oid': oid, 'ctx': ctx, 'ps': ps, 'wall': time.time(), **extra}
            if self.journal is not None and ps not in self.journal.known_ps:
                req['text'] = text; self.journal.known_ps.add(ps)
            self._j(req)                                # on disk before the call: a stop now leaves an unknown attempt
            self.calls_session += 1
            t0 = time.time()
            try:
                res = cl.ask(a.aid, oid, ps, text)
            except ReplayMismatch:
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
                    recv.update(self.gate.settle(self, req, recv))
                self._j(recv)
                if self.gate is not None and hasattr(self.gate, 'after_error'):
                    self.gate.after_error(self, recv)     # round 7: an accounting error halts, after its receipt is written
                continue
            reply = res.value if isinstance(res.value, str) else ''
            meta = getattr(res, 'meta', None)
            recv = {'j': 'recv', 'rid': rid, 'oid': oid, 'reply': reply, 'latency_ms': round(1000 * (time.time() - t0))}
            if meta is not None:
                recv['meta'] = meta
            if self.gate is not None:
                recv.update(self.gate.settle(self, req, recv))
            self._j(recv)                               # the reply is on disk before it is parsed or applied
            if self.gate is not None:
                self.gate.after_receipt(self, recv)     # may stop the run (a provider change): the receipt is kept
            return self._finish_llm(reply, options, ps, attempts, meta, rid)
        raise InfrastructureInterrupt(self, dict(ctx, ps=ps, att=attempts))

    # ---------------------------------------------------------------- one decision opportunity
    def decide(self, a, ctx):
        if self.decisions is not None:                  # decision replay
            rec = self.decisions[self._dix]; self._dix += 1
            for k in ('oid', 'p', 't', 's', 'a', 'bk', 'n', 'st'):
                if rec.get(k) != ctx.get(k):
                    raise ReplayMismatch(f"opportunity {ctx['oid']}: {k} recorded {rec.get(k)!r}, "
                                         f"replayed {ctx.get(k)!r}")
            out = {'price': rec['d'], 'who': rec['who'], 'reason': rec['r']}
            if 'llm' in rec:
                out['llm'] = rec['llm']
                if rec['d'] is not None:
                    self.usable += 1
            return out
        if self.pol == 'llm':
            return self.decide_llm(a, ctx)
        if self.pol == 'zi':
            price = self.policy_zi(a)
        elif self.pol == 'take':
            price = self.policy_take(a)
        elif self.pol == 'zip':
            price = self.policy_zip(a)
        else:
            price = self.policy_gd(a)
        return {'price': price, 'who': 'rule', 'reason': None}

    def decision_stats(self, a, bk, price):
        """Decision measures: whether a strictly profitable crossing on offer was taken (an unusable reply counts as
        not taken), against the share of the trader's menu that would take it; and the surplus each quote claims,
        against a uniform menu draw."""
        v = a.valuation; mn, _, mean_menu = self.menus[a.aid]; ds = self.ds
        bbp, _, bap, _ = bk
        if a.role == 'buyer':
            if bap is not None and bap < v:
                ds['take_opps'] += 1
                ds['take_null'] += sum(1 for x in mn if x >= bap) / len(mn)
                if price is not None and price >= bap:
                    ds['takes'] += 1
            if price is not None:
                ds['claim_n'] += 1; ds['claim'] += v - price; ds['claim_null'] += v - mean_menu
        else:
            if bbp is not None and bbp > v:
                ds['take_opps'] += 1
                ds['take_null'] += sum(1 for x in mn if x <= bbp) / len(mn)
                if price is not None and price <= bbp:
                    ds['takes'] += 1
            if price is not None:
                ds['claim_n'] += 1; ds['claim'] += price - v; ds['claim_null'] += mean_menu - v

    def agent_step(self, a):
        if not a.active:
            return
        fill = a.cap('market').my_fill()
        if fill is not None:                            # a filled standing order books on its owner's next turn
            a._settle(fill)
            self.emit('book', p=self.period, t=self.cur_turn, s=self.cur_slot, a=a.aid, price=fill, when='turn')
            return
        if self.Q is not None and self.period_trades() >= self.Q:
            self._v('after_capacity', a.aid)            # cannot happen: the driver ends the period at the cap
            return
        self.opportunities += 1
        bk = self.native_book()
        ctx = {'oid': self.opportunities, 'p': self.period, 't': self.cur_turn, 's': self.cur_slot, 'a': a.aid,
               'bk': bk, 'n': self.period_trades()}
        snap = self.state_snapshot(a)
        if snap is not None:
            ctx['st'] = snap
        dec = self.decide(a, ctx)
        ev = dict(ctx); ev.update(d=dec['price'], who=dec['who'], r=dec['reason'])
        if 'llm' in dec:
            ev['llm'] = dec['llm']
        self.decision_stats(a, bk, dec['price'])
        if dec['price'] is None:
            self.no_quote += 1
            ev.update(q=None, o=None)
        else:
            ev.update(self.submit(a, dec['price'], dec['who']))
        self.emit('opp', **ev)
        if 'llm' in ev:
            self.calls_committed += len(ev['llm']['att']) + 1

    # ---------------------------------------------------------------- the market event layer
    @staticmethod
    def expected_transition(side, price, aid, pre):
        """The declared institution (spec A3), independent of the harness code: what one submission must do."""
        bbp, bbo, bap, bao = pre
        if side == 'bid':
            if bap is not None and price >= bap:
                return 'trade', bap, bao, [None, None, None, None]
            if bbp is None or price > bbp:
                return 'stand', None, None, [price, aid, bap, bao]
            return 'ignore', None, None, list(pre)
        if bbp is not None and price <= bbp:
            return 'trade', bbp, bbo, [None, None, None, None]
        if bap is None or price < bap:
            return 'stand', None, None, [bbp, bbo, price, aid]
        return 'ignore', None, None, list(pre)

    def check_mirror(self, book):
        for side, pi, oi in (('bid', 0, 1), ('ask', 2, 3)):
            qid = self.book[side]
            mine = (None, None) if qid is None else (self.quotes[qid]['price'], self.quotes[qid]['aid'])
            if mine != (book[pi], book[oi]):
                self._v('mirror', {'side': side, 'mirror': mine, 'harness': (book[pi], book[oi])})

    def submit(self, a, price, who):
        mk = self.model.market; handle = a.cap('market')
        side = 'bid' if a.role == 'buyer' else 'ask'; other = 'ask' if side == 'bid' else 'bid'
        pre = self.native_book(); pre_fills = dict(mk._fills); pre_tx = len(mk.transactions)
        if not a.active or a.aid in pre_fills:
            self._v('eligibility', a.aid)
        if price not in self.grid_all:
            self._v('off_grid', price)
        if not self.unconstrained:
            if price not in self.menus[a.aid][1]:
                self._v('off_menu', price)
            if (side == 'bid' and price > a.valuation) or (side == 'ask' and price < a.valuation):
                self._v('admissible_quote', price)
        kind, xp, cp, post_exp = self.expected_transition(side, price, a.aid, pre)
        qid = len(self.quotes)
        q = dict(qid=qid, period=self.period, aid=a.aid, role=a.role, side=side, price=price, who=who,
                 status=None, exec_price=None)
        self.quotes.append(q)
        res = handle.post_bid(price) if side == 'bid' else handle.post_ask(price)
        post = self.native_book()
        if kind == 'trade':
            exp_fills = dict(pre_fills); exp_fills[a.aid] = xp; exp_fills[cp] = xp
            ok = (res == xp and post == post_exp and len(mk.transactions) == pre_tx + 1
                  and mk.transactions[-1] == xp and mk._fills == exp_fills)
        else:
            ok = res is None and post == post_exp and len(mk.transactions) == pre_tx and mk._fills == pre_fills
        if not ok:
            self._v('transition', {'expected': [kind, xp, cp, post_exp], 'got': [res, post]})
        out = {'q': qid}
        if res is not None:
            opp_qid = self.book[other]; same_qid = self.book[side]
            cp_aid = pre[3] if side == 'bid' else pre[1]                 # the counterparty, from the harness book
            opp = self.quotes[opp_qid] if opp_qid is not None else None
            q['status'] = 'crossed'; q['exec_price'] = res
            if opp is not None:
                opp['status'] = 'taken'; opp['exec_price'] = res
            if same_qid is not None:
                self.quotes[same_qid]['status'] = 'cleared'
            bu = self.by_aid[a.aid if side == 'bid' else cp_aid]; se = self.by_aid[cp_aid if side == 'bid' else a.aid]
            opp_price = opp['price'] if opp is not None else None
            tid = len(self.trades)
            self.trades.append(dict(tid=tid, period=self.period, standing_qid=opp_qid, crossing_qid=qid,
                                    initiator=side, buyer=bu.aid, seller=se.aid, value=bu.valuation,
                                    cost=se.valuation, bid=price if side == 'bid' else opp_price,
                                    ask=price if side == 'ask' else opp_price, price=res))
            self.book = {'bid': None, 'ask': None}
            a._settle(res)                                                # the crossing trader books at once
            if self.pol == 'zip':
                self.zip_event(True, other, float(res))
            if self.pol == 'gd':
                rec = self.gd_by_qid.get(opp_qid)
                if rec is not None: rec['status'] = 'accepted'
                rec_same = self.gd_by_qid.get(same_qid)
                if rec_same is not None: rec_same['status'] = 'rejected'
                self.trades_so_far += 1
            out.update(o='trade', tr={'tid': tid, 'sq': opp_qid, 'cl': same_qid, 'buyer': bu.aid, 'seller': se.aid,
                                      'price': res, 'booked_now': a.aid})
        else:
            i = (0, 1) if side == 'bid' else (2, 3)
            if [post[i[0]], post[i[1]]] != [pre[i[0]], pre[i[1]]]:        # the harness book changed on this side
                same_qid = self.book[side]
                if same_qid is not None:
                    self.quotes[same_qid]['status'] = 'displaced'
                    if self.pol == 'gd' and same_qid in self.gd_by_qid:
                        self.gd_by_qid[same_qid]['status'] = 'rejected'
                q['status'] = 'standing'; self.book[side] = qid
                if self.pol == 'zip':
                    self.zip_event(False, side, float(price))
                if self.pol == 'gd':
                    rec = dict(side=side, price=price, status='pending', episode=self.trades_so_far)
                    self.gd_msgs.append(rec); self.gd_by_qid[qid] = rec
                out.update(o='stand', x=same_qid)
            else:
                q['status'] = 'ignored'
                out.update(o='ignore')
        self.check_mirror(post)
        return out

    # ---------------------------------------------------------------- periods
    def run_period(self):
        """ZIMarketModel.run_period, step for step (same scheduler draws), plus the capacity stop."""
        m = self.model; mk = m.market
        mk.reset_period()
        for a in m.agents:
            a.reset_period()
        self.check_mirror(self.native_book())
        stale = 0; ticks = 0; stop = 'turn_limit'
        for t in range(self.turns):
            before = len(mk.transactions)
            order = list(m.scheduler.order(m.agents, m.rng))
            self.emit('turn', p=self.period, t=t, order=[a.aid for a in order])
            self.cur_turn = t
            hit_cap = False
            for slot, a in enumerate(order):
                self.cur_slot = slot
                a.step()
                if self.Q is not None and len(mk.transactions) >= self.Q:
                    hit_cap = True
                    break
            m.ticks += 1; ticks += 1
            if hit_cap:
                stop = 'capacity'
                break
            if len(mk.transactions) == before:
                stale += 1
                if stale >= self.quiet and mk.best_bid is None and mk.best_ask is None:
                    stop = 'quiet'
                    break
            else:
                stale = 0
        self.cur_turn = self.cur_slot = None
        return ticks, stop

    def end_period(self, t0, q0, ticks, stop):
        m = self.model; mk = m.market
        pre = self.native_book()
        self.check_mirror(pre)
        spread = None if pre[0] is None or pre[2] is None else pre[2] - pre[0]
        expired = []
        for side in ('bid', 'ask'):
            qid = self.book[side]
            if qid is not None:
                self.quotes[qid]['status'] = 'expired'; expired.append(qid)
                if self.pol == 'gd' and qid in self.gd_by_qid:
                    self.gd_by_qid[qid]['status'] = 'rejected'
        self.book = {'bid': None, 'ask': None}
        mk.best_bid = None; mk.best_ask = None          # expire the harness book now (it would reset next period)
        for a in m.agents:                               # settlement rule: book every outstanding fill
            f = mk._fills.get(a.aid)
            if f is not None and a.active:
                a._settle(f); self.late_bookings += 1
                self.emit('book', p=self.period, t=None, s=None, a=a.aid, price=f, when='end')
        tr = self.trades[t0:]
        # checks
        if list(mk.transactions) != [t['price'] for t in tr]:
            self._v('native_transactions')
        owners = [t['buyer'] for t in tr] + [t['seller'] for t in tr]
        if len(owners) != len(set(owners)):
            self._v('one_unit')
        if len(tr) > self.Q_formal:
            self._v('capacity')
        if self.Q is not None and len(tr) >= self.Q and stop != 'capacity':
            self._v('capacity_stop')
        gains = sum(t['value'] - t['cost'] for t in tr)
        prof = defaultdict(int)
        for t in tr:
            prof[t['buyer']] += t['value'] - t['price']; prof[t['seller']] += t['price'] - t['cost']
        ledger = {a.aid: a.surplus for a in m.agents}
        if sum(ledger.values()) != gains:
            self._v('conservation')
        for a in m.agents:
            if ledger[a.aid] != prof.get(a.aid, 0):
                self._v('ledger', a.aid)
        if gains > self.Q_formal * self.band:
            self._v('round_cap_formal')
        if gains > self.capbest:
            self._v('round_cap_sharp')
        if not self.unconstrained:
            for t in tr:
                if t['bid'] is None or t['ask'] is None or not (
                        t['ask'] <= t['price'] <= t['bid'] and t['bid'] <= t['value'] and t['cost'] <= t['ask']):
                    self._v('certificate', t['tid'])
                if t['price'] > t['value'] or t['price'] < t['cost']:
                    self._v('no_loss', t['tid'])
        for a in m.agents:
            self.wealth[a.aid] += ledger[a.aid]
        # measures
        prices = [t['price'] for t in tr]
        rem = [x for x in m.agents if x.active]
        rv = [x.valuation for x in rem if x.role == 'buyer']; rc = [x.valuation for x in rem if x.role == 'seller']
        k = (self.Q - len(tr)) if self.Q is not None else len(rem)
        qs = self.quotes[q0:]
        val = lambda q: self.by_aid[q['aid']].valuation                                   # noqa: E731
        bad = lambda q: (q['side'] == 'bid' and q['price'] > val(q)) or (q['side'] == 'ask' and q['price'] < val(q))  # noqa: E731
        rmsd = math.sqrt(sum((x - self.mid) ** 2 for x in prices) / len(prices)) if prices else None
        ds = self.ds
        out = dict(eff=gains / self.maxg, eff_cap=(gains / self.capbest if self.Q else None), trades=len(tr),
                   gains=gains, mean_price=(st.mean(prices) if prices else None), rmsd=rmsd,
                   alpha=(100.0 * rmsd / self.mid if prices else None),
                   first2=(st.mean(abs(x - self.mid) for x in prices[:2]) if len(prices) >= 4 else None),
                   last2=(st.mean(abs(x - self.mid) for x in prices[-2:]) if len(prices) >= 4 else None),
                   extramarginal=sum(1 for t in tr if t['value'] < self.v_marg or t['cost'] > self.c_marg),
                   loss_trades=sum(1 for t in tr if t['price'] > t['value'] or t['price'] < t['cost']),
                   loss_magnitude=sum(max(0, t['price'] - t['value']) + max(0, t['cost'] - t['price']) for t in tr),
                   buyer_gain=sum(t['value'] - t['price'] for t in tr),
                   stop=stop, ticks=ticks, spread=spread,
                   resid_continuous=max_gains(rv, rc),
                   resid_feasible=feasible_residual_gains(rv, rc, k, not self.unconstrained, self.grid_step),
                   quotes=len(qs), ignored=sum(1 for x in qs if x['status'] == 'ignored'),
                   inadmissible=sum(1 for x in qs if bad(x)),
                   exposed=sum(1 for x in qs if bad(x) and x['status'] not in ('ignored', 'crossed')),
                   take_opps=int(ds['take_opps']), takes=int(ds['takes']), take_null=ds['take_null'],
                   claim_n=int(ds['claim_n']), claim=ds['claim'], claim_null=ds['claim_null'])
        self.emit('pend', p=self.period, stop=stop, ticks=ticks, bk=pre, expired=expired, trades=len(tr))
        return out

    def run(self):
        m = self.model
        assert m._manager is None, 'the harness LLM tier is not used; LLM arms go through this module'
        periods = []
        for p in range(self.periods):
            self.period = p
            self.emit('pstart', p=p)
            t0, q0, o0, nq0 = len(self.trades), len(self.quotes), self.opportunities, self.no_quote
            self.ds = defaultdict(float)
            ticks, stop = self.run_period()
            per = self.end_period(t0, q0, ticks, stop)
            per['opportunities'] = self.opportunities - o0; per['no_quote'] = self.no_quote - nq0
            periods.append(per)
        led_total = sum(self.wealth.values()) - CFG['initial_wealth'] * len(m.agents)
        if led_total != sum(t['value'] - t['cost'] for t in self.trades):
            self._v('wealth_identity')
        wealth = [self.wealth[aid] for aid in sorted(self.wealth)]
        self.emit('end', wealth=wealth)
        if self.expect is not None and self.n_events != len(self.expect):
            raise ReplayMismatch(f'the replay produced {self.n_events} events, the record {len(self.expect)}')
        pend = getattr(self.client, 'pending', None)
        if pend is not None and not self._pending_done:
            raise ReplayMismatch('the resumed run never reached the interrupted opportunity')
        return dict(world=self.world, arm=self.label, Q=self.Q, seed=self.seed, periods=periods,
                    n_periods=self.periods, grid_step=self.grid_step, run_info=self.run_info, next_rid=self.next_rid,
                    violations=dict(self.viol), violation_detail=self.viol_detail, late_bookings=self.late_bookings,
                    opportunities=self.opportunities, no_quote=self.no_quote, usable=self.usable,
                    model_calls=self.calls_committed, calls_this_session=self.calls_session,
                    quotes=len(self.quotes), wealth=wealth, trace_sha=stream_sha(self.events),
                    n_events=self.n_events, runtime=RUNTIME, events=(self.events if self.record else None),
                    prompts=(self.prompts if self.record else None))


def run_one(world, arm, Q, seed, **kw):
    return Run(world, arm, Q, seed, **kw).run()


# ------------------------------------------------------------------------------------------------ clients
class _Ok:
    __slots__ = ('is_ok', 'value', 'error', 'meta')

    def __init__(self, text, meta=None):
        self.is_ok = True; self.value = text; self.error = None; self.meta = meta


class _InvalidUsage:
    """A reply whose raw usage or metadata the transport found invalid (round 7): recorded as an error receipt of kind
    invalid-usage, which the coordinator settles at the reservation and turns into an accounting halt."""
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
            raise ReplayMismatch(f"opportunity {oid}: recorded prompt {rec['llm']['ps'][:12]} for trader {rec['a']}, "
                                 f"replayed {ps[:12]} for trader {aid}")
        return _Ok(rec['llm']['rp'], rec['llm'].get('meta'))

    def ask(self, aid, oid, ps, text):
        if self.live is None:
            raise ReplayMismatch(f'no recorded reply for opportunity {oid}')
        return self.live.ask(aid, oid, ps, text)


class MediatedClient:
    """Each trader's calls go through the harness's mediation layer (augment.manager.CapabilityManager): one
    ModelAccess capability per trader; the backend is reached only through it. Errors come back as the harness's
    Ask errors (rate-limited, refused, backend-unavailable), which this module treats as infrastructure. `profile`
    is the frozen model profile the backend implements. An optional per-trader budget is the harness's own: it
    counts successful mediated calls (a backend failure is not charged). restore_usage() charges a resumed client in
    that same unit, so a restart neither refreshes nor shrinks a trader's allowance. Paid runs set no per-trader
    budget; the run's call cap (all attempts) is the cost control."""
    def __init__(self, backend, profile, budget=None, usage_check=None):
        from augment.manager import CapabilityManager
        self.manager = CapabilityManager(backend); self.caps = {}; self.budget = budget
        self.profile = dict(profile); self.used = defaultdict(int)
        self.usage_check = usage_check               # round 7: the validating transport's per-call verdict

    def restore_usage(self, successes_by_aid):
        for aid, k in successes_by_aid.items():
            self.used[aid] += k

    def ask(self, aid, oid, ps, text):
        cap = self.caps.get(aid)
        if cap is None:
            b = None if self.budget is None else max(0, self.budget - self.used[aid])
            cap = self.caps[aid] = self.manager.grant(aid, budget=b)
        if self.usage_check is not None:
            self.usage_check.take()                  # clear any stale verdict of this thread
        res = cap.ask(text)
        bad = self.usage_check.take() if self.usage_check is not None else None
        return _InvalidUsage(bad) if bad else res


# ------------------------------------------------------------------------------------------------ replay, resume
def _start_kwargs(start):
    return dict(world=start['world'], arm=start['arm'], Q=start['Q'], seed=start['seed'], periods=start['periods'],
                grid_step=start['grid_step'], descending=start['descending'], run_info=start.get('run'))


def _max_rid(opps, pending=None):
    rids = [0]
    for e in opps:
        llm = e.get('llm')
        if llm:
            rids += [a.get('rid') or 0 for a in llm['att']] + [llm.get('rid') or 0]
    if pending:
        rids += [a.get('rid') or 0 for a in pending.get('att', [])] + [pending.get('rid') or 0]
    return max(rids)


def replay_run(events, mode=None):
    """Re-run a recorded run with every decision served from its record and compare every event. mode 'replies'
    (default for LLM arms) re-renders each prompt, checks its hash, and re-parses the recorded reply; mode
    'decisions' (default otherwise) serves the recorded decisions directly. Returns the replayed result, whose
    model_calls is the recorded history (calls_this_session is zero)."""
    start = events[0]
    if start['k'] != 'start' or start['code'] != CODE_ID:
        raise ReplayMismatch('the record was made with different code or configuration')
    opps = [e for e in events if e['k'] == 'opp']
    mode = mode or ('replies' if start['arm']['policy'] == 'llm' else 'decisions')
    kw = _start_kwargs(start)
    if mode == 'replies':
        r = Run(kw.pop('world'), kw.pop('arm'), kw.pop('Q'), kw.pop('seed'), record=True,
                client=RecordedClient(opps), expect=events, **kw)
    else:
        r = Run(kw.pop('world'), kw.pop('arm'), kw.pop('Q'), kw.pop('seed'), record=True, decisions=opps,
                expect=events, **kw)
    return r.run()


def resume_run(prefix_events, pending, live_client, journal=None, max_calls=None, next_rid=None, gate=None):
    """Resume a run that halted: re-drive the committed prefix from the record (same seed, same scheduler draws,
    same book, fills and period; every recorded reply re-applied to a byte-identical prompt), check each re-driven
    event against the prefix, require the next opportunity to equal the interrupted one field by field, apply a
    reply that was already received without asking again, and only then call the live model. A per-trader budget of
    the live client is charged in the harness's own unit: one successful call per committed opportunity, and one for
    a reply received before the stop. Request ids continue after the largest recorded one. Each opportunity is
    applied exactly once."""
    start = prefix_events[0]
    if start['code'] != CODE_ID:
        raise ReplayMismatch('cannot resume with different code or configuration')
    opps = [e for e in prefix_events if e['k'] == 'opp']
    if hasattr(live_client, 'restore_usage'):
        used = defaultdict(int)
        for e in opps:
            if 'llm' in e:
                used[e['a']] += 1
        if pending is not None and pending.get('reply') is not None:
            used[pending['a']] += 1
        live_client.restore_usage(used)
    kw = _start_kwargs(start)
    r = Run(kw.pop('world'), kw.pop('arm'), kw.pop('Q'), kw.pop('seed'), record=True,
            client=RecordedClient(opps, live=live_client, pending=pending), journal=journal,
            journal_from=len(prefix_events), max_calls=max_calls,
            next_rid=max(next_rid or 1, _max_rid(opps, pending) + 1), gate=gate, **kw)
    n_prefix = len(prefix_events)
    orig_emit = r.emit

    def checked_emit(k, **data):
        i = r.n_events
        orig_emit(k, **data)
        if i < n_prefix and r.events[i] != prefix_events[i]:
            raise ReplayMismatch(f'resumed event {i} differs from the committed prefix')
    r.emit = checked_emit
    return r.run()


def _parse_record(raw):
    try:
        obj = json.loads(raw.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        return None
    return obj if isinstance(obj, dict) else None


def scan_journal(path):
    """Read a journal without changing it. Returns (records, end, tail): the complete records; the byte offset just
    after the last complete record; and tail = None, ('torn', bytes) for a malformed final record (a write the
    process did not finish), or ('no_newline', b'') for a complete final record whose newline is missing. A
    malformed record followed by any other record raises JournalCorrupt: only the last record can be torn."""
    with open(path, 'rb') as f:
        data = f.read()
    segs = data.split(b'\n'); last = segs.pop()
    recs, off = [], 0
    for i, raw in enumerate(segs):
        obj = _parse_record(raw)
        if obj is None:
            if i == len(segs) - 1 and not last:
                return recs, off, ('torn', data[off:])
            raise JournalCorrupt(f'{path}: malformed record at byte {off}, followed by further records')
        recs.append(obj); off += len(raw) + 1
    if last:
        obj = _parse_record(last)
        if obj is None:
            return recs, off, ('torn', data[off:])
        recs.append(obj)
        return recs, len(data), ('no_newline', b'')
    return recs, off, None


def recover_journal(path):
    """Prepare an interrupted journal for appending: a torn final record is cut at the last complete record (the cut
    bytes are kept, synced, in path + '.torn-<k>'), and a missing final newline is added. Returns the complete
    records and what was done: 'cut', 'newline' or None."""
    recs, end, tail = scan_journal(path)
    if tail is None:
        return recs, None
    if tail[0] == 'torn':
        k = 1
        while os.path.exists(f'{path}.torn-{k}'):
            k += 1
        with open(f'{path}.torn-{k}', 'wb') as f:
            f.write(tail[1]); f.flush(); os.fsync(f.fileno())
        with open(path, 'r+b') as f:
            f.truncate(end); f.flush(); os.fsync(f.fileno())
        return recs, 'cut'
    with open(path, 'ab') as f:
        f.write(b'\n'); f.flush(); os.fsync(f.fileno())
    return recs, 'newline'


def journal_state(recs, path='journal'):
    """Interpret a journal's complete records and reconcile them (round 5: the committed events must agree with the raw
    call records, not only in number). Checked, each an error: events numbered consecutively from the start event;
    every request with a unique request id; every receipt naming exactly one request and written after it; every
    prompt hash with its text recorded once and matching it; for every committed opportunity, its requests (in
    journal order) are exactly the event's attempts followed by its successful call, each with the opportunity's
    context and prompt hash, all written after the previous opportunity was committed and before this one; each failed
    attempt equals its error receipt, an unknown attempt has no receipt, and the successful receipt's reply and
    metadata equal the event's, written before the commitment; requests open for at most one opportunity, with one
    context and prompt, none after a received reply, none in a complete run; one limits record. Returns events,
    pending (the open opportunity with every attempt so far in request order: an error receipt is a failed attempt,
    a request without a receipt an attempt of unknown outcome, however many stops there were), known prompt hashes,
    complete, limits (amendments applied), amendments, sessions, requests, next_rid and raw call accounting."""
    def bad(msg):
        raise JournalCorrupt(f'{path}: {msg}')
    events = [r for r in recs if 'k' in r]
    if any(e.get('e') != i for i, e in enumerate(events)):
        bad('events are not numbered consecutively')
    if events and events[0]['k'] != 'start':
        bad('the first event is not the start of a run')
    complete = bool(events) and events[-1]['k'] == 'end'
    pos_req, pos_recv, reqs, by_rid = {}, {}, [], {}
    for i, r in enumerate(recs):
        if r.get('j') == 'req':
            if r.get('rid') is None or r['rid'] in pos_req:
                bad('a request has no id, or an id repeats')
            pos_req[r['rid']] = i; reqs.append(r)
        elif r.get('j') == 'recv':
            rid = r.get('rid')
            if rid not in pos_req or rid in pos_recv:
                bad(f'receipt {rid} names no earlier request, or repeats')
            pos_recv[rid] = i; by_rid[rid] = r
    texts = {}
    for q in reqs:
        if 'text' in q:
            if hashlib.sha256(q['text'].encode()).hexdigest() != q['ps'] or q['ps'] in texts:
                bad(f"request {q['rid']}: its text does not match its prompt hash, or is recorded twice")
            texts[q['ps']] = pos_req[q['rid']]
    for q in reqs:
        if q['ps'] not in texts or texts[q['ps']] > pos_req[q['rid']]:
            bad(f"request {q['rid']}: its prompt text is not recorded at or before it")
    pos_opp = {r['oid']: i for i, r in enumerate(recs) if r.get('k') == 'opp'}
    committed = {e['oid']: e for e in events if e['k'] == 'opp'}
    per_oid = defaultdict(list)
    for q in reqs:
        per_oid[q['oid']].append(q)
    order = sorted(pos_opp.items(), key=lambda t: t[1])
    prev_pos = {oid: (order[k - 1][1] if k else -1) for k, (oid, _) in enumerate(order)}
    ckeys = PENDING_KEYS
    for oid, e in committed.items():
        qs = per_oid.get(oid, [])
        if 'llm' not in e:
            if qs:
                bad(f'opportunity {oid} has requests but no model record')
            continue
        llm = e['llm']
        want = [a.get('rid') for a in llm['att']] + [llm.get('rid')]
        if [q['rid'] for q in qs] != want:
            bad(f'opportunity {oid}: its requests {[q["rid"] for q in qs]} are not its recorded calls {want}')
        ctx = {k: e.get(k) for k in ckeys}
        for q in qs:
            if {k: q['ctx'].get(k) for k in ckeys} != ctx or q['ps'] != llm['ps']:
                bad(f"request {q['rid']} does not carry opportunity {oid}'s context and prompt")
            if not prev_pos[oid] < pos_req[q['rid']] < pos_opp[oid]:
                bad(f"request {q['rid']} is outside opportunity {oid}'s span of the journal")
        for a in llm['att']:
            rv = by_rid.get(a['rid'])
            if a.get('kind') == 'unknown':
                if rv is not None:
                    bad(f"attempt {a['rid']} is recorded as unknown but has a receipt")
            elif rv is None or rv.get('err') != a or pos_recv[a['rid']] > pos_opp[oid]:
                bad(f"failed attempt {a['rid']} does not match its receipt")
        rv = by_rid.get(llm.get('rid'))
        if rv is None or 'reply' not in rv or rv['reply'] != llm['rp'] or rv.get('meta') != llm.get('meta') \
                or pos_recv[llm['rid']] > pos_opp[oid]:
            bad(f"opportunity {oid}: the committed reply does not match its receipt")
    open_q = [q for q in reqs if q['oid'] not in committed]
    pending = None
    if open_q:
        if complete:
            bad('a complete run has an open request')
        q0 = open_q[0]
        last_commit = max(pos_opp.values(), default=-1)
        if any(q['oid'] != q0['oid'] or q['ctx'] != q0['ctx'] or q['ps'] != q0['ps'] or pos_req[q['rid']] < last_commit
               for q in open_q):
            bad('open requests disagree about the interrupted opportunity, or precede a commitment')
        att, rep = [], None
        for q in open_q:
            if rep is not None:
                bad(f"opportunity {q0['oid']}: a request after a received reply")
            rv = by_rid.get(q['rid'])
            if rv is None:
                att.append({'kind': 'unknown', 'detail': 'no receipt: the process stopped during the call',
                            'rid': q['rid']})
            elif 'err' in rv:
                if rv['err'].get('rid') != q['rid']:
                    bad(f"receipt {q['rid']} carries another request's error")
                att.append(dict(rv['err']))
            else:
                rep = rv
        pending = dict(q0['ctx'], ps=q0['ps'], att=att, reply=(rep['reply'] if rep else None),
                       meta=(rep.get('meta') if rep else None), rid=(rep['rid'] if rep else None))
    lim = [r for r in recs if r.get('j') == 'limits']
    if events and len(lim) != 1:
        bad('the run has no limits record, or more than one')
    limits = {k: v for k, v in (lim[0].items() if lim else ()) if k != 'j'}
    amends = [r for r in recs if r.get('j') == 'amend']
    for a in amends:
        limits['max_calls'] = a['max_calls']
    return dict(events=events, pending=pending, known=set(texts), complete=complete, limits=limits,
                amendments=amends, sessions=[r for r in recs if r.get('j') == 'session'], requests=len(reqs),
                next_rid=max(pos_req, default=0) + 1, raw_accounting=call_accounting_raw(recs))


def call_accounting_raw(recs):
    """The accounting categories of call_accounting(), derived from the raw request and receipt records."""
    recv = {r['rid']: r for r in recs if r.get('j') == 'recv'}
    acc = dict(successes=0, denied_before_provider=0, provider_or_transport_errors=0, unknown=0)
    for q in (r for r in recs if r.get('j') == 'req'):
        rv = recv.get(q['rid'])
        k = ('unknown' if rv is None else 'successes' if 'reply' in rv else
             'denied_before_provider' if rv['err'].get('kind') in MEDIATION_DENIALS else 'provider_or_transport_errors')
        acc[k] += 1
    acc['attempts'] = sum(acc.values())
    return acc


MEDIATION_DENIALS = ('rate-limited', 'refused')        # the harness denies these before the backend is reached


def call_accounting(events):
    """Model-call accounting from a run's record, in separate categories: attempts (every request); successes (a
    reply received, usable or not); denied before the provider (the mediation layer's rate-limited or refused: the
    backend was never reached); provider or transport errors (the provider was, or may have been, reached); and
    attempts of unknown outcome (no receipt: the process stopped during the call). Billing is the provider's own
    usage record (reply metadata), not these counts."""
    acc = dict(successes=0, denied_before_provider=0, provider_or_transport_errors=0, unknown=0)
    for e in events:
        llm = e.get('llm') if e.get('k') == 'opp' else None
        if not llm:
            continue
        acc['successes'] += 1
        for a in llm['att']:
            k = a.get('kind')
            acc['unknown' if k == 'unknown' else 'denied_before_provider' if k in MEDIATION_DENIALS
                else 'provider_or_transport_errors'] += 1
    acc['attempts'] = sum(acc.values())
    return acc


def read_journal(path):
    """Read-only view of a run journal: (events, pending, known prompt hashes, complete). A torn final record is
    left in place and ignored here; resume_from_journal() cuts it before appending."""
    recs, _, _ = scan_journal(path)
    s = journal_state(recs, path)
    return s['events'], s['pending'], s['known'], s['complete']


def journal_header(path):
    """The start event and state of a journal, read-only (the writer checks a run's identity with it)."""
    recs, _, _ = scan_journal(path)
    s = journal_state(recs, path)
    if not s['events']:
        raise JournalCorrupt(f'{path}: the journal has no start event')
    return s['events'][0], s


def resume_from_journal(path, live_client, max_calls=KEEP, amend_reason=None, gate=None):
    """Resume an LLM run from its journal after a halt or a process stop; appends to the same journal. A torn final
    record is cut first (and kept aside). The call cap is the one recorded when the run started, or by its last
    amendment; a different cap needs a reason, recorded as an amendment before any call. The live client's
    per-trader budget must be the recorded one. A session record (runtime) marks every resumption."""
    recs, fix = recover_journal(path)
    s = journal_state(recs, path)
    if s['complete']:
        raise ReplayMismatch('the journal records a complete run; finalize it with finalize_journal()')
    cap = s['limits'].get('max_calls')
    new_cap = cap if max_calls is KEEP else max_calls
    if new_cap != cap and not amend_reason:
        raise ReplayMismatch(f'the recorded call cap is {cap}; changing it to {new_cap} needs a recorded reason')
    tb = getattr(live_client, 'budget', None)
    if tb != s['limits'].get('trader_budget'):
        raise ReplayMismatch(f"the live client's per-trader budget {tb} differs from the recorded "
                             f"{s['limits'].get('trader_budget')}")
    j = Journal(path, known_ps=s['known'], fresh=False)
    try:
        if new_cap != cap:
            j.write({'j': 'amend', 'max_calls': new_cap, 'previous': cap, 'reason': amend_reason, 'wall': time.time()})
        j.write({'j': 'session', 'kind': 'resume', 'runtime': RUNTIME, 'wall': time.time(), 'recovered': fix})
        return resume_run(s['events'], s['pending'], live_client, journal=j, max_calls=new_cap, next_rid=s['next_rid'],
                          gate=gate)
    finally:
        j.close()


def finalize_journal(path):
    """A complete journal, re-read from disk, reconciled (journal_state: every committed decision against its raw
    requests and receipts) and replayed without the model: every event compared, every recorded reply, which the
    reconciliation has shown to be the received one, re-applied to a byte-identical prompt, and the call accounting
    of the events equal to that of the raw records.
    Returns (replayed result, journal state). A journal that is incomplete, torn after its end, or does not replay,
    raises."""
    recs, _, tail = scan_journal(path)
    if tail is not None and tail[0] == 'torn':
        raise JournalCorrupt(f'{path}: a torn record follows the end of the run')
    s = journal_state(recs, path)
    if not s['complete']:
        raise ReplayMismatch(f'{path}: the run is not complete')
    res = replay_run(s['events'])
    if res['model_calls'] != s['requests'] or call_accounting(s['events']) != s['raw_accounting']:
        raise ReplayMismatch(f"{path}: the events' call accounting {call_accounting(s['events'])} differs from the "
                             f"raw call records {s['raw_accounting']}")
    return res, s


# ------------------------------------------------------------------------------------------------ measures
def run_measures(res):
    """Run-level measures (the run is the unit). Every run counts: a period without trades has efficiency and
    volume zero. A measure whose denominator is empty in a run is None for that run (never zero)."""
    w = CFG['worlds'][res['world']]
    _, lo, hi = competitive_interval(w['values'], w['costs']); mid = (lo + hi) / 2
    band = w['v_max'] - w['c_min']
    P = res['periods']; n = len(P)
    tot_tr = sum(p['trades'] for p in P); tot_g = sum(p['gains'] for p in P); tot_q = sum(p['quotes'] for p in P)
    wp = [(p['mean_price'], p['trades']) for p in P if p['mean_price'] is not None]
    price = sum(x * k for x, k in wp) / sum(k for _, k in wp) if wp else None
    msq = (sum((p['rmsd'] ** 2) * p['trades'] for p in P if p['rmsd'] is not None) / tot_tr) if tot_tr else None
    conv = [p['first2'] - p['last2'] for p in P if p['first2'] is not None]
    to = sum(p['take_opps'] for p in P); cn = sum(p['claim_n'] for p in P)
    opps = sum(p['opportunities'] for p in P)
    wealth = res['wealth']; w0 = CFG['initial_wealth']
    return dict(
        eff=st.mean(p['eff'] for p in P), eff_first=P[0]['eff'],
        eff_later=(st.mean(p['eff'] for p in P[1:]) if n > 1 else None),
        eff_cap=(st.mean(p['eff_cap'] for p in P) if res['Q'] else None),
        trades=tot_tr / n, zero_trade_share=sum(1 for p in P if p['trades'] == 0) / n,
        traded=(1 if tot_tr > 0 else 0),
        price=price, abs_err=(abs(price - mid) if price is not None else None),
        signed_err=(price - mid if price is not None else None),
        dist_interval=(max(0, lo - price, price - hi) if price is not None else None),
        rms_err=(math.sqrt(msq) if msq is not None else None),
        rmsd_band=(math.sqrt(msq) / band if msq is not None else None),
        alpha_first=P[0]['alpha'], alpha_last=P[-1]['alpha'],
        convergence=(st.mean(conv) if conv else None),
        extramarginal_share=(sum(p['extramarginal'] for p in P) / tot_tr if tot_tr else None),
        realized_loss_share=(sum(p['loss_trades'] for p in P) / tot_tr if tot_tr else None),
        loss_magnitude=sum(p['loss_magnitude'] for p in P),
        inadmissible_share=(sum(p['inadmissible'] for p in P) / tot_q if tot_q else None),
        exposure_share=(sum(p['exposed'] for p in P) / tot_q if tot_q else None),
        buyer_share=(sum(p['buyer_gain'] for p in P) / tot_g if tot_g > 0 else None),
        stop_capacity=sum(1 for p in P if p['stop'] == 'capacity') / n,
        stop_quiet=sum(1 for p in P if p['stop'] == 'quiet') / n,
        stop_turn_limit=sum(1 for p in P if p['stop'] == 'turn_limit') / n,
        ticks=st.mean(p['ticks'] for p in P),
        resid_continuous=st.mean(p['resid_continuous'] for p in P),
        resid_feasible=st.mean(p['resid_feasible'] for p in P),
        opportunities=opps / n, quotes=tot_q / n,
        no_quote_share=(sum(p['no_quote'] for p in P) / opps if opps else None),
        take_rate=(sum(p['takes'] for p in P) / to if to else None),
        take_null=(sum(p['take_null'] for p in P) / to if to else None),
        claim_gap=((sum(p['claim'] for p in P) - sum(p['claim_null'] for p in P)) / cn if cn else None),
        wealth_below_start=sum(1 for x in wealth if x < w0) / len(wealth),
        wealth_min=min(wealth), wealth_max=max(wealth),
        violations=sum(res['violations'].values()), late_bookings=res['late_bookings'])


def describe(xs):
    """Descriptive summary of run-level values (sample SD; a normal-approximation 95% half-width labelled
    descriptive). Confirmatory inference is analysis.py's, never this."""
    vals = [x for x in xs if x is not None]
    if not vals:
        return dict(mean=None, sd=None, n=0, n_undefined=len(xs), desc_ci95=None)
    mu = st.mean(vals); sd = st.stdev(vals) if len(vals) > 1 else None
    return dict(mean=mu, sd=sd, n=len(vals), n_undefined=len(xs) - len(vals),
                desc_ci95=(1.96 * sd / math.sqrt(len(vals)) if sd is not None else None))


def summarize_runs(measure_rows):
    keys = list(measure_rows[0].keys())
    return {k: describe([r[k] for r in measure_rows]) for k in keys}


# ------------------------------------------------------------------------------------------------ diagnostics
def state_prompt(start, opp, descending=False, tier=None, unconstrained=None, cap='same'):
    """Render the prompt a recorded opportunity would get: as recorded, or with the menu descending (the reversed
    menu diagnostic), or under another tier, menu or cap (the reliability screen). Returns (text, options)."""
    w = CFG['worlds'][start['world']]
    arm = start['arm']
    tier = tier or arm.get('tier') or 'B'
    unc = arm['unconstrained'] if unconstrained is None else unconstrained
    Q = start['Q'] if cap == 'same' else cap
    nb = len(w['values']); aid = opp['a']
    role, value = ('buyer', w['values'][aid]) if aid < nb else ('seller', w['costs'][aid - nb])

    class _A:
        pass
    a = _A(); a.role = role; a.valuation = value
    lo, hi = legal_range(a, w, unc)
    mn = grid_menu(lo, hi, start['grid_step'])
    bbp, bbo, bap, bao = opp['bk']
    book = {'bid': None if bbp is None else (bbp, bbo == aid), 'ask': None if bap is None else (bap, bao == aid)}
    return PR.render(tier, role, value, mn, book if tier == 'B' else None, unconstrained=unc, cap=Q,
                     trades_so_far=opp['n'], turns=CFG['quote_turns_per_period'],
                     quiescence=CFG['quiescence_ticks'], descending=descending)
