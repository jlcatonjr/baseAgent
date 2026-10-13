#!/usr/bin/env python3
"""ac_sim02.py: Experiment 1's driver on baseAgent 0.2 (integration plan T3-1; decisions D7, D14, D21).

The market, the strategies, the period rules and the event stream are models/cda's: `CDAMarketModel` with Kevin
Vallier's institution (`kevin_cda`), the v15 recorder (T2-3) and, for the LLM arms, the tier A or B information views
(`exp1:A`, `exp1:B`; T2-4) read by an LLM trader class that renders its prompt with
`baseagent.markets.cda.exp1_prompt` (Kevin's `prompts.py`, loaded by hash). What stays Kevin's: the configuration
(`config/experiment1_v15.json`), the prompts, the production layer (`baseagent.production`, was
`experiments/agenticcapital_production`: the decider, the journal, the coordinator), the reply
classification (`classify_reply`, now `augment.llm_choice.classify_reply`, T2-6), the per-period checks and measures,
and the records (the v15 event stream, docs/specs/cda-v15.spec.md §8; the result dictionary `run_measures` reads).
`ac_sim.py` (0.1) is left as it is: its pilot, screens and control runs stay attached to v0.1.0 (D21).

What this driver does not do, against the four 0.1 workarounds the integration review named:
  * no constructor rebuild: the model is `CDAMarketModel(schedule, ...)`, the world's schedule passed as an argument
    (0.1 re-ran `ZIMarketModel.__init__` with a replaced `make_schedule` global);
  * no class swap: the strategies are chosen by name, and the LLM traders are built by the model as
    `Exp1LLMTrader` (`llm_agent_cls`); no instance's `__class__` is reassigned (0.1 swapped every trader to a
    per-run subclass whose `step` called back into the driver);
  * no private reads: fills are read with `Market.fill_for`, the book with `CDAMarketModel.native_book`, and a trader
    books through `baseagent.markets.cda.strategies.settle` (0.1 read `Market._fills` and called `ZITrader._settle`);
  * no direct book writes: the model expires the book at period end (`ObservedMarket.expire_standing`; 0.1 set
    `best_bid`/`best_ask` to None itself).
The driver is the model's recorder: it receives every v15 event as the model emits it, checks it (the transition of
every submission against the declared institution, the quote-id mirror against the model's, the ledgers and the
formal checks, spec §7), computes the period measures, and adds the LLM arm's decision record to each `opp` event.

The LLM seam. Each LLM trader holds, besides its market handle and its views, one `Exp1Decision` capability: the
run's decision seam for that trader. At its turn the trader renders its prompt from its own views and hands the text
and the options to the seam; the seam builds the opportunity context (the same one the model records), asks the
production layer's decider (journal, call cap, coordinator's gate, retries), classifies the reply and returns the
price, or None for an unusable reply (no substitution: the trader submits nothing). Custody is the 0.2 mode (T2-5):
`decider.endowment_custody` grants each LLM trader its `ModelAccess` in its endowment when the run attaches the
decider (the model is built with `llm_access="external"` and grants nothing); the client asks through that trader's
own handle. A live client in client custody (`MediatedClient`, the 0.1 mode) is refused. The per-trader budget of a
paid run is a parameter of `endowment_custody` (a finite budget, or an explicit opt-out with its reason, which the
journal records); which one the final runs use is Jim's and Kevin's decision.

Replay. `replay_run(events)` re-runs a recorded run comparing every event. For LLM arms the default mode serves each
recorded reply to a byte-identical re-rendered prompt (as 0.1). For rule arms the strategy re-derives each decision,
which must equal the recorded one (0.1 served the recorded decision instead; the stream is the same either way,
because each strategy draws only from its own trader's stream and ZIP's quote draws nothing).

Records (D7): every run keeps its full event stream (`record` defaults to True here); `write_stream` writes one in
run_controls' format. The code identity (`CODE_ID`, in every start event) is `identity.compose_v02`: this driver, the
prompts and the configuration; every repository module in the static import closure of this driver and of the
production entry points (journal, llm_runner, calllog), wherever T2-8 puts them (models/cda included); the data files
the production layer reads (the uniformity manifest, its policy pin, the endpoint snapshots); and the checkout's HEAD
when all of those files, this driver, the prompts and the configuration are unmodified. Since T3-2 the framework may be
an installed, non-editable baseAgent 0.2 pinned to a commit (EXP1_FRAMEWORK, below; docs/operator/install-0.2.md):
the identity then has the same keys and values, and its head is the installed commit when every framework file
matches the distribution's RECORD. A framework module found outside the repository or the installed distribution is
refused.

T5-1 (draft for Kevin's and John's approval, D26). The configuration is `config/experiment1_v15.json` unless
EXP1_CONFIG names another version in config/ (the draft `experiment1_v16.json` pins baseAgent 0.2.0). DECLARED_COMMIT
and DECLARED_WHEEL_SHA256 are read from the configuration's `harness` block (v16: the 0.2.0 commit and its wheel's
SHA-256); v15 declares neither, so paid runs on v15 stay refused. Paid work goes through
`identity.require_paid_v02`: the installed wheel verified against both declarations (direct_url.json
archive_info.hashes.sha256 included), the identity recomputed, and the approval artifact the configuration names
(plan/T5-1-APPROVED.json: the approvers, the date, this configuration's SHA-256 and the identity's hash), which no
agent creates. The science modules beside this driver (SIM_MODULES: run_controls02, screen02, diagnostics02) are in the
identity's science part, as ac_sim.py's are in 0.1's; the production layer loads them by their 0.1 names
(SCIENCE_MODULES).
"""
import gzip
import hashlib
import json
import math
import os
import statistics as st
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                                        # experiment1/
CONFIG_NAME = os.environ.get('EXP1_CONFIG') or 'experiment1_v16.json'   # T5-1: the 0.2 pin (v0.2.1); amendment step 3
if os.path.basename(CONFIG_NAME) != CONFIG_NAME or not CONFIG_NAME.startswith('experiment1_v') \
        or not CONFIG_NAME.endswith('.json'):
    raise RuntimeError(f'EXP1_CONFIG must name a configuration file in config/ (experiment1_vNN.json), not {CONFIG_NAME!r}')
CONFIG_PATH = os.path.join(ROOT, 'config', CONFIG_NAME)
with open(CONFIG_PATH) as _f:
    CFG = json.load(_f)
PROMPTS_PATH = os.path.realpath(os.path.join(HERE, 'prompts.py'))           # Kevin's renderer (loaded by hash)
# The framework (T3-2): this repository's checkout (Projects/AgenticCapital/experiment1/sim -> the repository root), or
# baseAgent 0.2 installed as a non-editable package pinned to a commit (docs/operator/install-0.2.md). EXP1_FRAMEWORK
# chooses ('checkout' or 'installed'); unset, it is 'checkout' when this driver sits in a checkout holding baseagent/,
# else 'installed'. Only packaged names are imported (no models.* or experiments.* alias), so both work; the identity
# follows whatever was imported, and is the same for both at the same commit.
FRAMEWORK_CHECKOUT = os.path.dirname(os.path.dirname(os.path.dirname(ROOT)))
CUSTODY = 'endowment'   # T5-1: the production layer's client_for gives a run endowment custody (llm_runner.for_run)
FRAMEWORK_SOURCE = os.environ.get('EXP1_FRAMEWORK') or (
    'checkout' if os.path.isfile(os.path.join(FRAMEWORK_CHECKOUT, 'baseagent', '__init__.py')) else 'installed')
if FRAMEWORK_SOURCE not in ('checkout', 'installed'):
    raise RuntimeError(f"EXP1_FRAMEWORK must be 'checkout' or 'installed', not {FRAMEWORK_SOURCE!r}")
if FRAMEWORK_SOURCE == 'checkout' and FRAMEWORK_CHECKOUT not in sys.path:
    sys.path.insert(0, FRAMEWORK_CHECKOUT)

import baseagent                                                             # noqa: E402
from baseagent import Capability                                             # noqa: E402
import augment.llm_choice as LC                                              # noqa: E402  (the strict parser, T2-6)
from baseagent.markets.cda import exp1_prompt as XP                          # noqa: E402  (Kevin's renderer, by hash)
from baseagent.markets.cda.model import CDAMarketModel                       # noqa: E402
from baseagent.markets.cda.strategies import settle                          # noqa: E402
from baseagent.markets.zi_traders import LLMTrader                           # noqa: E402
import baseagent.production as PRODUCTION                                    # noqa: E402
from baseagent.production import identity as ID, decider as DC              # noqa: E402

GRID = CFG['price_grid']
# T5-1: the framework pin, from the configuration (never written here). v15 has no wheel: nothing is declared, the HEAD
# is recorded only, and paid runs are refused.
_PIN = CFG['harness'] if isinstance(CFG['harness'].get('wheel'), dict) else {}
DECLARED_COMMIT = _PIN.get('commit')                       # the 0.2.0 release SHA (v16)
DECLARED_WHEEL_SHA256 = (_PIN.get('wheel') or {}).get('sha256')   # the hash-pinned wheel's SHA-256 (v16)
SIM_MODULES = ('screen02.py', 'diagnostics02.py', 'run_controls02.py')   # the science modules beside this driver
SCIENCE_MODULES = {'screen': 'screen02', 'diagnostics': 'diagnostics02'}  # production.science_module: 0.1 name -> 0.2
PR = XP.renderer(PROMPTS_PATH)                             # Kevin's renderer, checked against its recorded hash


def _sha_file(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def science_identity():
    """The science part of the 0.2 identity: this driver, the prompts the renderer loads, the configuration and (T5-1,
    as ac_sim.py's sim_modules) the science modules beside this driver."""
    return {'driver': _sha_file(os.path.abspath(__file__)), 'prompts': _sha_file(XP.renderer(PROMPTS_PATH).__file__),
            'config': _sha_file(CONFIG_PATH), 'sim_modules': {m: _sha_file(os.path.join(HERE, m)) for m in SIM_MODULES}}


# The production entry points that drive this driver's runs (resumption and finalization, the paid coordinator, the
# standalone call record): their import closure is in the identity with the driver's own.
PRODUCTION_ENTRY_POINTS = tuple(f'{PRODUCTION.__name__}.{m}' for m in ('journal', 'llm_runner', 'calllog'))


def compose_identity():
    installed = ID.v02_installed() if FRAMEWORK_SOURCE == 'installed' else None   # refuses editable / mixed loads
    root = installed.root if installed else FRAMEWORK_CHECKOUT
    return ID.compose_v02(science_identity(), root, start_files=(os.path.abspath(__file__),),
                          roots=PRODUCTION_ENTRY_POINTS, data_files=ID.v02_data_files(root),
                          science_files=(os.path.abspath(__file__), XP.renderer(PROMPTS_PATH).__file__, CONFIG_PATH)
                          + tuple(os.path.join(HERE, m) for m in SIM_MODULES),
                          # the declared commit is enforced at composition on an installed framework; a checkout's HEAD
                          # is recorded and checked by require_paid_v02 (which refuses a checkout once a wheel is declared)
                          declared_commit=DECLARED_COMMIT if installed is not None else None,
                          version=baseagent.__version__, installed=installed)


CODE_ID = compose_identity()
PRODUCTION.bind(sys.modules[__name__])   # after the identity (N3): the production layer's only way to this driver
RUNTIME = {'python': sys.version.split()[0], 'platform': sys.platform}

# The decisions-only model (TypeSafe Jev): its one profile, for every 0.2 tool and test. The slug is the one the
# production layer admits outside the uniformity manifest (production.conformance.DECLARED_OUTSIDE); the instruction
# is this configuration's, which llm_runner.client_for requires verbatim. It takes no sampling settings.
JEV_MODEL, JEV_SLUG = 'jev-1.13', 'typesafe/jev-1.13'


def jev_profile():
    return {'provider': 'typesafe', 'slug': JEV_SLUG, 'temperature': None, 'max_tokens': None,
            'jev_instruction': CFG['llm']['jev_instruction']}


def require_verified_harness():
    """Paid 0.2 work and the final comparator block (T5-1): `identity.require_paid_v02`, the same check the paid path
    (llm_runner) makes for this driver: the configuration's declared commit and wheel, the installed wheel verified
    against both, every file of the identity unchanged, and the approval artifact. Returns the approval record."""
    return ID.require_paid_v02(sys.modules[__name__])


class ReplayMismatch(Exception):
    """A replayed or resumed run diverged from its record, or a resumption asked for something the record forbids."""


# ------------------------------------------------------------------------------------------------ helpers (as ac_sim)
# Pure functions copied unchanged from ac_sim.py (which this driver cannot import: it composes the 0.1 identity at
# import); tests/test_ac_sim02.py checks that each is the same code as ac_sim.py's.
def grid_menu(lo, hi, step=None):
    step = step or GRID['step']
    k0 = math.ceil((lo - GRID['low']) / step)
    k1 = math.floor((hi - GRID['low']) / step)
    return [GRID['low'] + k * step for k in range(k0, k1 + 1)]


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


classify_reply = LC.classify_reply      # T2-6: the same outcomes as ac_sim.classify_reply (total; never raises)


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


def write_stream(events, path):
    """D7: save a run's full event stream as gzipped canonical JSON lines (run_controls' format)."""
    with gzip.open(path, 'wt') as f:
        for e in events:
            f.write(canon(e) + '\n')


# ------------------------------------------------------------------------------------------------ the LLM trader
class Exp1Decision(Capability):
    """One LLM trader's decision seam: the run's presentation setting (`descending`) and `choose(text, options)`,
    which asks the production layer's decider for this trader's current opportunity and returns the chosen price, or
    None for an unusable reply. It is bound to its trader's id: it cannot decide for another trader, read the market,
    post, or reach the decider's client. (Discipline in Python, as baseagent/capability.py states.)"""
    __slots__ = ('_run', '_aid')

    def __init__(self, run, aid):
        self._run = run
        self._aid = aid

    def descending(self):
        return self._run.descending

    def choose(self, text, options):
        return self._run.choose(self._aid, text, options)


class Exp1LLMTrader(LLMTrader):
    """Experiment 1's LLM trader (a constrained menu): it renders its prompt from its granted views only
    (`baseagent.markets.cda.exp1_prompt.render_prompt`, tier A or B by the views it holds), hands it to its decision
    seam, and posts the chosen price; an unusable reply submits nothing (no substitution). Its turn otherwise follows
    the harness trader's: inactive does nothing; a filled standing order books on its turn."""
    __slots__ = ()
    READS_EXP1_VIEWS = True        # baseagent.markets.cda.information.mint_exp1: this class renders Exp. 1's prompt
    unconstrained = False          # read by mint_exp1 for the menu in its RulesView

    def step(self):
        self.decided_by = None
        if not self.active:
            return
        market = self.cap('market')
        fill = market.my_fill()
        if fill is not None:
            settle(self, fill)
            return
        seam = self.cap('decide')
        text, options = XP.render_prompt(self, descending=seam.descending(), path=PROMPTS_PATH)
        price = seam.choose(text, options)
        if price is None:
            return
        self.decided_by = 'llm'
        result = market.post_bid(price) if self.role == 'buyer' else market.post_ask(price)
        if result is not None:
            settle(self, result)


class Exp1LLMTraderU(Exp1LLMTrader):
    """Experiment 1's LLM trader on the unconstrained menu (arm LLM-B-U)."""
    __slots__ = ()
    unconstrained = True


_STRATEGY = {'take': 'TAKE', 'zip': 'ZIP', 'gd': 'GD'}


# ------------------------------------------------------------------------------------------------ the run
class Run:
    kind = 'market run'                                   # K-c: the coordinator tests a handle's kind, not its class

    def __init__(self, world, arm, Q, seed, periods=None, record=True, decider=None, decisions=None,
                 grid_step=None, descending=False, expect=None, run_info=None, fixture=False, **production):
        self.arm = resolve_arm(arm); self.label = self.arm['label']; self.pol = self.arm['policy']
        self.world = world; self.w = w = CFG['worlds'][world]; self.Q = Q; self.seed = seed
        self.periods = periods or CFG['periods_per_run']; self.turns = CFG['quote_turns_per_period']
        self.quiet = CFG['quiescence_ticks']
        self.unconstrained = self.arm['unconstrained']
        self.grid_step = grid_step or GRID['step']; self.descending = bool(descending)
        # the model: the world's schedule and the arm's strategies as arguments (no constructor rebuild, no class swap)
        kw = {}
        if self.pol == 'llm':
            kw = dict(strategies='ZI-C', llm_agents=True, llm_access='external', information=f"exp1:{self.arm['tier']}",
                      llm_agent_cls=Exp1LLMTraderU if self.unconstrained else Exp1LLMTrader)
        elif self.pol == 'zi':
            kw = dict(strategies='ZI-U' if self.unconstrained else 'ZI-C')
        elif self.pol == 'zip':
            kw = dict(strategies='ZIP', strategy_params={'ZIP': {'params': dict(self.arm['zip_params']),
                                                                  'learning': self.arm['zip_learning']}})
        else:
            kw = dict(strategies=_STRATEGY[self.pol])
        self.model = m = CDAMarketModel(
            (list(w['values']), list(w['costs'])), institution='kevin_cda', seed=seed, c_min=w['c_min'],
            v_max=w['v_max'], grid_low=GRID['low'], grid_step=self.grid_step, turns=self.turns, quiescence=self.quiet,
            Q=Q, initial_wealth=CFG['initial_wealth'], recorder=self._record, **kw)
        self.by_aid = {a.aid: a for a in m.agents}
        if self.pol == 'llm':
            for a in m.agents:                             # the run's grant: each LLM trader's own decision seam
                a.endowment = a.endowment.augmented(decide=Exp1Decision(self, a.aid))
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
        for a in m.agents:                                 # the model's own menus (a public read of its rules)
            mn = m.menu_for(a.role, a.valuation, self.unconstrained)
            self.menus[a.aid] = (mn, set(mn), sum(mn) / len(mn))
        # the decisions: a record (decision replay), or the production layer's decider (K-a)
        self.decisions = decisions; self._dix = 0
        if decider is None and production:
            decider = DC.make(**production)
        if self.pol == 'llm' and getattr(decider, 'client', None) is None and decisions is None:
            raise ValueError('an LLM arm needs a client')
        live = decider.live if decider is not None else None
        if self.pol == 'llm' and live is not None:
            if not isinstance(live, DC.EndowedClient):
                raise ValueError('the 0.2 driver takes endowment custody (decider.endowment_custody, T2-5): each LLM '
                                 'trader holds its own ModelAccess; client custody (MediatedClient) is the 0.1 mode')
            if getattr(live, 'profile', None) != self.arm['model']:
                raise ValueError('the live client is not the model the arm declares (profiles differ)')
        self.decider = decider.attach(self) if decider is not None else None   # endowment custody grants here
        self.sink = self.decider.sink if self.decider is not None else None
        self.record = bool(record) or self.pol == 'llm'
        self.events = []
        self.prompts = {}
        self.n_events = 0
        self.expect = expect
        self.calls_committed = 0                          # the model calls of the committed opportunities
        self.next_rid = self.decider.next_rid if self.decider is not None else 1
        self.run_info = dict(run_info) if run_info else None
        self.quotes = []; self.trades = []; self.book = {'bid': None, 'ask': None}   # the mirror holds quote ids
        self.period = -1; self.cur_turn = None; self.cur_order = None
        self.opportunities = 0; self.no_quote = 0; self.usable = 0
        self.viol = defaultdict(int); self.viol_detail = []; self.late_bookings = 0
        self.wealth = {a.aid: CFG['initial_wealth'] for a in m.agents}
        self.ds = defaultdict(float)
        self.periods_out = []
        self._dec = None                                  # the LLM decision awaiting its opp event
        self._mark = None
        extra = {'run': self.run_info} if self.run_info else {}
        self.emit('start', world=world, arm=self.arm, Q=Q, seed=seed, periods=self.periods,
                  grid_step=self.grid_step, descending=self.descending, code=CODE_ID, **extra)
        if self.decider is not None:                      # a fresh journal: the run's limits and runtime
            self.decider.started(fixture, CODE_ID['harness_head'])

    # ---------------------------------------------------------------- the record
    def emit(self, k, **data):
        """Append one event; a replay compares it with the record; a journal receives it from `journal_from` on."""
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
        if self.sink is not None:
            self.sink(ev)

    def _v(self, kind, detail=None):
        self.viol[kind] += 1
        if len(self.viol_detail) < 25:
            self.viol_detail.append({'kind': kind, 'period': self.period, 'turn': self.cur_turn, 'detail': detail})

    def _record(self, kind, fields):
        """The model's recorder: every v15 event, in order, as the model emits it."""
        if kind == 'pstart':
            self.period = fields['p']
            self._mark = (len(self.trades), len(self.quotes), self.opportunities, self.no_quote)
            self.ds = defaultdict(float)
            self.emit('pstart', **fields)
        elif kind == 'turn':
            self.cur_turn, self.cur_order = fields['t'], fields['order']
            self.emit('turn', **fields)
        elif kind == 'book':
            if fields['when'] == 'end':
                self.late_bookings += 1
            self.emit('book', **fields)
        elif kind == 'opp':
            self._opp(dict(fields))
        elif kind == 'pend':
            self._pend(fields)
        elif kind == 'end':
            self._end(fields)
        else:
            raise ReplayMismatch(f'an event of unknown kind {kind!r} from the model')

    # ---------------------------------------------------------------- the LLM seam
    def context(self, aid):
        """The opportunity context of `aid`'s current turn (spec §5): the model records the same in its opp event."""
        m = self.model
        return {'oid': self.opportunities + 1, 'p': self.period, 't': self.cur_turn, 's': self.cur_order.index(aid),
                'a': aid, 'bk': m.native_book(), 'n': len(m.market.transactions)}

    def choose(self, aid, text, options):
        ctx = self.context(aid)
        if self.decisions is not None:                     # decision replay: the recorded decision
            rec = self._next_decision(ctx)
            self._dec = {'oid': ctx['oid'], 'ctx': ctx, 'who': rec['who'], 'r': rec['r']}
            if 'llm' in rec:
                self._dec['llm'] = rec['llm']
                if rec['d'] is not None:
                    self.usable += 1
            return rec['d']
        ps = hashlib.sha256(text.encode()).hexdigest()
        self.prompts[ps] = text
        # K-a: one decider call (the record, the interrupted opportunity, the call cap, the gate, the retries; each
        # request is journaled before the call and each reply before it returns here to be classified)
        reply, meta, attempts, rid = self.decider.decide(ctx, text, ps)
        idx, why = classify_reply(reply, len(options))
        rec = {'ps': ps, 'rp': reply, 'ix': idx, 'att': attempts, 'rid': rid}
        if meta is not None:
            rec['meta'] = meta
        self._dec = {'oid': ctx['oid'], 'ctx': ctx, 'who': 'model', 'r': why, 'llm': rec}
        if idx is None:
            return None
        self.usable += 1
        return options[idx]

    def _next_decision(self, ctx):
        rec = self.decisions[self._dix]; self._dix += 1
        for k in DC.PENDING_KEYS:
            if rec.get(k) != ctx.get(k):
                raise ReplayMismatch(f"opportunity {ctx['oid']}: {k} recorded {rec.get(k)!r}, replayed {ctx.get(k)!r}")
        return rec

    # ---------------------------------------------------------------- one decision opportunity
    def _opp(self, ev):
        m = self.model; mk = m.market
        if ev['oid'] != self.opportunities + 1:
            self._v('opportunity_count', ev['oid'])
        self.opportunities += 1
        a = self.by_aid[ev['a']]
        if self.pol == 'llm':
            dec, self._dec = self._dec, None
            if dec is None or dec['oid'] != ev['oid']:
                raise ReplayMismatch(f"opportunity {ev['oid']}: the LLM trader decided without its seam")
            if any(ev.get(k) != v for k, v in dec['ctx'].items()):
                self._v('seam_context', {'seam': dec['ctx'], 'model': {k: ev.get(k) for k in dec['ctx']}})
            ev.update(who=dec['who'], r=dec['r'])
            if 'llm' in dec:
                ev['llm'] = dec['llm']
        elif self.decisions is not None:                   # rule arms: the strategy re-derives the recorded decision
            ctx = {k: ev[k] for k in DC.PENDING_KEYS if k in ev}
            rec = self._next_decision(ctx)
            if (rec['d'], rec['who'], rec['r']) != (ev['d'], ev['who'], ev['r']):
                raise ReplayMismatch(f"opportunity {ev['oid']}: the strategy chose {ev['d']!r}, the record "
                                     f"{rec['d']!r}")
        price = ev['d']
        self.decision_stats(a, ev['bk'], price)
        if price is None:
            self.no_quote += 1
            if ev.get('q') is not None or ev.get('o') is not None or len(mk.transactions) != ev['n']:
                self._v('no_quote_submitted', ev['oid'])
        else:
            self.check_submission(a, price, ev)
        self.emit('opp', **ev)
        if 'llm' in ev:
            self.calls_committed += len(ev['llm']['att']) + 1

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

    def check_mirror(self, book):
        mk = self.model.market
        for side, pi, oi in (('bid', 0, 1), ('ask', 2, 3)):
            qid = self.book[side]
            mine = (None, None) if qid is None else (self.quotes[qid]['price'], self.quotes[qid]['aid'])
            if mine != (book[pi], book[oi]) or qid != mk.standing_qid(side):
                self._v('mirror', {'side': side, 'mirror': mine, 'market': (book[pi], book[oi])})

    def check_submission(self, a, price, ev):
        """The submission the model just made, checked after the fact against the declared institution (spec §4,
        §5.1), the trader's menu and the quote-id mirror; the mirror and the trade record are updated (ac_sim.submit)."""
        mk = self.model.market
        side = 'bid' if a.role == 'buyer' else 'ask'; other = 'ask' if side == 'bid' else 'bid'
        pre = ev['bk']; post = self.model.native_book()
        if price not in self.grid_all:
            self._v('off_grid', price)
        if not self.unconstrained:
            if price not in self.menus[a.aid][1]:
                self._v('off_menu', price)
            if (side == 'bid' and price > a.valuation) or (side == 'ask' and price < a.valuation):
                self._v('admissible_quote', price)
        kind, xp, cp, post_exp = expected_transition(side, price, a.aid, pre)
        qid = len(self.quotes)
        if ev.get('q') != qid:
            self._v('quote_id', {'expected': qid, 'got': ev.get('q')})
        q = dict(qid=qid, period=self.period, aid=a.aid, role=a.role, side=side, price=price, who=ev['who'],
                 status=None, exec_price=None)
        self.quotes.append(q)
        if kind == 'trade':
            tr = ev.get('tr') or {}
            ok = (ev.get('o') == 'trade' and tr.get('price') == xp and post == post_exp
                  and len(mk.transactions) == ev['n'] + 1 and mk.transactions[-1] == xp
                  and mk.fill_for(a) == xp and mk.fill_for(self.by_aid[cp]) == xp and not a.active)
        else:
            ok = (ev.get('o') == kind and post == post_exp and len(mk.transactions) == ev['n']
                  and mk.fill_for(a) is None)
        if not ok:
            self._v('transition', {'expected': [kind, xp, cp, post_exp], 'got': [ev.get('o'), post]})
        if ev.get('o') == 'trade':
            tr = ev['tr']
            opp_qid = self.book[other]; same_qid = self.book[side]
            cp_aid = pre[3] if side == 'bid' else pre[1]
            if (tr['sq'], tr['cl'], tr['booked_now']) != (opp_qid, same_qid, a.aid) or tr['tid'] != len(self.trades):
                self._v('mirror', {'trade': tr, 'mirror': [opp_qid, same_qid]})
            opp = self.quotes[opp_qid] if opp_qid is not None else None
            q['status'] = 'crossed'; q['exec_price'] = tr['price']
            if opp is not None:
                opp['status'] = 'taken'; opp['exec_price'] = tr['price']
            if same_qid is not None:
                self.quotes[same_qid]['status'] = 'cleared'
            bu = self.by_aid[a.aid if side == 'bid' else cp_aid]; se = self.by_aid[cp_aid if side == 'bid' else a.aid]
            if (tr['buyer'], tr['seller']) != (bu.aid, se.aid):
                self._v('trade_parties', tr['tid'])
            opp_price = opp['price'] if opp is not None else None
            self.trades.append(dict(tid=len(self.trades), period=self.period, standing_qid=opp_qid, crossing_qid=qid,
                                    initiator=side, buyer=bu.aid, seller=se.aid, value=bu.valuation,
                                    cost=se.valuation, bid=price if side == 'bid' else opp_price,
                                    ask=price if side == 'ask' else opp_price, price=tr['price']))
            self.book = {'bid': None, 'ask': None}
        elif ev.get('o') == 'stand':
            same_qid = self.book[side]
            if ev.get('x') != same_qid:
                self._v('mirror', {'displaced': ev.get('x'), 'mirror': same_qid})
            if same_qid is not None:
                self.quotes[same_qid]['status'] = 'displaced'
            q['status'] = 'standing'; self.book[side] = qid
        else:
            q['status'] = 'ignored'
        self.check_mirror(post)

    # ---------------------------------------------------------------- periods
    def _pend(self, fields):
        m = self.model; mk = m.market
        t0, q0, o0, nq0 = self._mark
        pre = fields['bk']; stop = fields['stop']; ticks = fields['ticks']
        for side, pi, oi in (('bid', 0, 1), ('ask', 2, 3)):     # the mirror against the book before expiry
            qid = self.book[side]
            mine = (None, None) if qid is None else (self.quotes[qid]['price'], self.quotes[qid]['aid'])
            if mine != (pre[pi], pre[oi]):
                self._v('mirror', {'side': side, 'mirror': mine, 'market': (pre[pi], pre[oi])})
        spread = None if pre[0] is None or pre[2] is None else pre[2] - pre[0]
        expired = []
        for side in ('bid', 'ask'):
            qid = self.book[side]
            if qid is not None:
                self.quotes[qid]['status'] = 'expired'; expired.append(qid)
        self.book = {'bid': None, 'ask': None}
        if fields['expired'] != expired or m.native_book() != [None, None, None, None]:
            self._v('expiry', {'expired': fields['expired'], 'mirror': expired})
        tr = self.trades[t0:]
        # checks
        if list(mk.transactions) != [t['price'] for t in tr] or fields['trades'] != len(tr):
            self._v('native_transactions')
        owners = [t['buyer'] for t in tr] + [t['seller'] for t in tr]
        if len(owners) != len(set(owners)):
            self._v('one_unit')
        if len(tr) > self.Q_formal:
            self._v('capacity')
        if self.Q is not None and len(tr) >= self.Q and stop != 'capacity':
            self._v('capacity_stop')
        if any(mk.fill_for(a) is not None and a.active for a in m.agents):
            self._v('settlement')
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
        self.emit('pend', **fields)
        out['opportunities'] = self.opportunities - o0; out['no_quote'] = self.no_quote - nq0
        self.periods_out.append(out)
        self.cur_turn = self.cur_order = None

    def _end(self, fields):
        led_total = sum(self.wealth.values()) - CFG['initial_wealth'] * len(self.model.agents)
        if led_total != sum(t['value'] - t['cost'] for t in self.trades):
            self._v('wealth_identity')
        if fields['wealth'] != [self.wealth[aid] for aid in sorted(self.wealth)]:
            self._v('wealth_ledger')
        self.emit('end', **fields)

    def run(self):
        self.model.run(self.periods)
        if self.expect is not None and self.n_events != len(self.expect):
            raise ReplayMismatch(f'the replay produced {self.n_events} events, the record {len(self.expect)}')
        if self.decider is not None:                      # a resumed run must reach its interrupted opportunity
            self.decider.check_complete()
        d = self.decider
        wealth = [self.wealth[aid] for aid in sorted(self.wealth)]
        return dict(world=self.world, arm=self.label, Q=self.Q, seed=self.seed, periods=self.periods_out,
                    n_periods=self.periods, grid_step=self.grid_step, run_info=self.run_info,
                    next_rid=(d.next_rid if d is not None else self.next_rid),
                    violations=dict(self.viol), violation_detail=self.viol_detail, late_bookings=self.late_bookings,
                    opportunities=self.opportunities, no_quote=self.no_quote, usable=self.usable,
                    model_calls=self.calls_committed, calls_this_session=(d.calls_session if d is not None else 0),
                    quotes=len(self.quotes), wealth=wealth, trace_sha=stream_sha(self.events),
                    n_events=self.n_events, runtime=RUNTIME, events=(self.events if self.record else None),
                    prompts=(self.prompts if self.record else None))


def run_one(world, arm, Q, seed, **kw):
    return Run(world, arm, Q, seed, **kw).run()


# ------------------------------------------------------------------------------------------------ recorded prompts
# Copied unchanged from ac_sim.py (T5-1: the reliability screen and the reversed-menu diagnostic render prompts for
# recorded opportunities); PR is the same prompts.py, loaded by hash. tests/test_t51_prep.py checks they are its code.
def legal_range(a, w, unconstrained):
    if unconstrained:
        return w['c_min'], w['v_max']
    return (w['c_min'], a.valuation) if a.role == 'buyer' else (a.valuation, w['v_max'])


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


# ------------------------------------------------------------------------------------------------ replay, resume
def _start_kwargs(start):
    return dict(world=start['world'], arm=start['arm'], Q=start['Q'], seed=start['seed'], periods=start['periods'],
                grid_step=start['grid_step'], descending=start['descending'], run_info=start.get('run'))


def replay_run(events, mode=None):
    """Re-run a recorded run comparing every event. mode 'replies' (default for LLM arms) re-renders each prompt,
    checks its hash, and re-parses the recorded reply; mode 'decisions' (default otherwise) serves an LLM arm's
    recorded decisions directly, and has a rule arm's strategy re-derive each decision, which must equal the
    recorded one. Returns the replayed result, whose model_calls is the recorded history (calls_this_session is
    zero)."""
    start = events[0]
    if start['k'] != 'start' or start['code'] != CODE_ID:
        raise ReplayMismatch('the record was made with different code or configuration')
    opps = [e for e in events if e['k'] == 'opp']
    mode = mode or ('replies' if start['arm']['policy'] == 'llm' else 'decisions')
    kw = _start_kwargs(start)
    if mode == 'replies':
        r = Run(kw.pop('world'), kw.pop('arm'), kw.pop('Q'), kw.pop('seed'), record=True,
                client=DC.RecordedClient(opps), expect=events, **kw)
    else:
        r = Run(kw.pop('world'), kw.pop('arm'), kw.pop('Q'), kw.pop('seed'), record=True, decisions=opps,
                expect=events, **kw)
    return r.run()


# ------------------------------------------------------------------------------------------------ measures (as ac_sim)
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
