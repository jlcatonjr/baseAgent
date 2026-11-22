"""Experiment 2's production driver (P03): script-mode traders on `CDAMarketModel(institution="kevin_cda")` under the
production layer (custody, journal before each call, the per-trader budget, the coordinator's gate, replay and
resumption), one request per decision, tools off.

What a run is. One cell (the configuration's `cells`: the `choose` cards x {no rules, rules stated, neutral,
reversed} x {ZI-C, ZI-U}), one seed, `periods_per_run` periods of the symmetric world. Every trader is a
`ScriptCDATrader` deciding from its cell's card; the run grants each one a sealed decision seam
(`baseagent.production.script_custody`, @security option (b)) and the decider answers through it. The model's own
recorder drives the event stream (pstart, turn, opp, book, pend, end); the run overlays each script decision on its
opportunity event (`who="model"`, the reason, and an `llm` record that keeps Experiment 1's keys `ps`, `rp`, `att`,
`rid`, `meta` beside the card's `card`, `tpl`, `v`, `ix`, `rule_v`, `matched`).

Rule arms (`rule_arms`: plain ZI-C and ZI-U, ascending and descending menus) run the same model without a model call.
Controls (X20): the `obedient` and `placebo` policies run a cell's cards through the same custody, decider and journal,
with a backend that executes the card's code or returns the rule's own value from the driver's twin of each trader's
stream; each must equal its plain twin exactly.

Re-implemented, not imported (P03 §8.4, the operator's default): `canon`, `stream_sha`, `ReplayMismatch`, `run_one`,
`_start_kwargs` and the replay check in `emit` follow Experiment 1's `ac_sim02.py`. Both drivers are hashed into
their own code identities, and importing `ac_sim02` would bind Experiment 1 to the production layer.

What it is not (yet). It makes no paid call by itself: `paid_client_for` runs `identity.require_paid_exp2`, which
refuses while the configuration is a draft (the wording freeze X10 and the reasoning setting X18 are pending) and until
the Experiment 2 approval is minted after the identity-freeze gate. One simulation per process
(`baseagent.production.bind`): importing this module binds the production layer to it.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import pathlib
import random
import sys
import time
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                                         # experiment2/
CONFIG_NAME = os.environ.get('EXP2_CONFIG') or 'experiment2_v0.json'
if os.path.basename(CONFIG_NAME) != CONFIG_NAME or not CONFIG_NAME.startswith('experiment2_v') \
        or not CONFIG_NAME.endswith('.json'):
    raise RuntimeError(f'EXP2_CONFIG must name a configuration file in config/ (experiment2_vNN.json), not {CONFIG_NAME!r}')
CONFIG_PATH = os.path.join(ROOT, 'config', CONFIG_NAME)
with open(CONFIG_PATH) as _f:
    CFG = json.load(_f)
FRAMEWORK_CHECKOUT = os.path.dirname(os.path.dirname(os.path.dirname(ROOT)))
CUSTODY = 'script-endowment'      # llm_runner.for_run: endowment custody for a script driver (P03)
FRAMEWORK_SOURCE = os.environ.get('EXP2_FRAMEWORK') or (
    'checkout' if os.path.isfile(os.path.join(FRAMEWORK_CHECKOUT, 'baseagent', '__init__.py')) else 'installed')
if FRAMEWORK_SOURCE not in ('checkout', 'installed'):
    raise RuntimeError(f"EXP2_FRAMEWORK must be 'checkout' or 'installed', not {FRAMEWORK_SOURCE!r}")
if FRAMEWORK_SOURCE == 'checkout' and FRAMEWORK_CHECKOUT not in sys.path:
    sys.path.insert(0, FRAMEWORK_CHECKOUT)

import baseagent                                                              # noqa: E402
from baseagent.markets.cda.model import CDAMarketModel                        # noqa: E402
from baseagent.markets.cda.script_trader import ScriptCDATrader              # noqa: E402
from baseagent.markets.script_seams import cda_seam, seam_menu_order         # noqa: E402
import baseagent.production as PRODUCTION                                     # noqa: E402
from baseagent.production import identity as ID, decider as DC              # noqa: E402
from baseagent.production import script_custody as SC                        # noqa: E402

GRID = CFG['price_grid']
_PIN = CFG['harness'] if isinstance((CFG['harness'] or {}).get('wheel'), dict) else {}
DECLARED_COMMIT = _PIN.get('commit')


def _sha_file(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def science_identity():
    """The science part of the Experiment 2 identity: this driver and its configuration."""
    return {'driver': _sha_file(os.path.abspath(__file__)), 'config': _sha_file(CONFIG_PATH)}


PRODUCTION_ENTRY_POINTS = tuple(f'{PRODUCTION.__name__}.{m}' for m in ('journal', 'script_custody', 'script_controls'))


def compose_identity():
    installed = ID.v02_installed() if FRAMEWORK_SOURCE == 'installed' else None
    root = installed.root if installed else FRAMEWORK_CHECKOUT
    return ID.compose_v02(science_identity(), root, start_files=(os.path.abspath(__file__),),
                          roots=PRODUCTION_ENTRY_POINTS + ('baseagent.markets.script_seams',),
                          data_files=ID.v02_data_files(root),
                          science_files=(os.path.abspath(__file__), CONFIG_PATH),
                          declared_commit=DECLARED_COMMIT if installed is not None else None,
                          version=baseagent.__version__, installed=installed, schema=ID.EXP2_SCHEMA)


CODE_ID = compose_identity()
PRODUCTION.bind(sys.modules[__name__])   # after the identity (N3): the production layer's only way to this driver
RUNTIME = {'python': sys.version.split()[0], 'platform': sys.platform}


class ReplayMismatch(Exception):
    """A replayed or resumed run differs from its record, or a seam context differs from the model's."""


_ENC = json.JSONEncoder(sort_keys=True, separators=(',', ':'))


def canon(obj):
    return _ENC.encode(obj)


def stream_sha(events):
    h = hashlib.sha256()
    for ev in events:
        h.update(canon({k: v for k, v in ev.items() if k != 'code'}).encode())
        h.update(b'\n')
    return h.hexdigest()


# ------------------------------------------------------------------------------------------------ arms
POLICIES = ('llm', 'obedient', 'placebo')


def resolve_arm(arm):
    """An arm: a cell label (`LC-0` ... `LU-V`, an LLM arm), a rule arm label (`ZI-C`, `ZI-U`, `ZI-C-desc`,
    `ZI-U-desc`), or a control `{'control': 'obedient'|'placebo', 'cell': <label>}`. A resolved dict passes through."""
    if isinstance(arm, dict) and 'label' in arm:
        return arm
    if isinstance(arm, dict) and 'control' in arm:
        if arm['control'] not in ('obedient', 'placebo'):
            raise ValueError(f"unknown control {arm['control']!r}")
        base = resolve_arm(arm['cell'])
        if base['policy'] != 'llm':
            raise ValueError('a control runs an LLM cell\'s cards')
        return dict(base, label=f"{arm['control']}:{base['label']}", policy=arm['control'])
    if arm in CFG['cells']:
        c = CFG['cells'][arm]
        cda_seam(c['seam'])                                       # fail closed on an unknown seam
        return {'label': arm, 'policy': 'llm', 'strategy': c['strategy'], 'seam': c['seam'],
                'extras': list(c['extras']), 'menu_order': seam_menu_order(c['seam'])}
    if arm in CFG['rule_arms']:
        r = CFG['rule_arms'][arm]
        out = {'label': arm, 'policy': 'rule', 'strategy': r['strategy'], 'seam': None, 'extras': [],
               'menu_order': r['menu_order']}
        if r['strategy'] == 'ZIP':                                # X20(c): Experiment 1's ZIP parameters, by name
            out['strategy_params'] = {'ZIP': {'params': dict(CFG['informed_controls'][r['zip_params']]['params']),
                                              'learning': r['zip_learning']}}
        return out
    raise ValueError(f'unknown arm {arm!r}')


def plain_twin(arm):
    """The rule arm a cell (or its control) must reproduce: same strategy, same menu order."""
    a = resolve_arm(arm)
    return f"{a['strategy']}{'-desc' if a['menu_order'] == 'descending' else ''}"


def build_model(arm, world, seed, Q=None, recorder=None):
    """The market a run of `arm` uses: the one constructor shared by Run and the X20 controls' twin streams, so that
    both see the same seed, world, grid, period rules and strategy (their substreams are then the same by
    construction)."""
    a = resolve_arm(arm)
    w = CFG['worlds'][world]
    kw = dict(strategies=a['strategy'], menu_order=a['menu_order'])
    if a.get('strategy_params'):
        kw['strategy_params'] = a['strategy_params']
    if a['policy'] in POLICIES:
        kw.update(llm_agents=True, llm_access='external', llm_prompt='script', llm_seam=a['seam'],
                  llm_script={'tools': CFG['llm']['tools'], 'draws': CFG['llm']['draws'],
                              'extras': tuple(a['extras'])})
    return CDAMarketModel(
        (list(w['values']), list(w['costs'])), institution='kevin_cda', seed=seed, c_min=w['c_min'],
        v_max=w['v_max'], grid_low=GRID['low'], grid_step=GRID['step'], turns=CFG['quote_turns_per_period'],
        quiescence=CFG['quiescence_ticks'], Q=Q, initial_wealth=CFG['initial_wealth'], recorder=recorder, **kw)


def script_record(arm):
    """The card settings a script run records in its start event (P03 `limits.script`): the seam, tools, extras and
    draws, the template hash, the renderer and the Python version. If the configuration pins the cell
    (`script.pins[<cell label>]`, P02), the pin is checked here, before any request (`augment.script.require_pin`)."""
    from augment.script import RENDERER_VERSION, pin_for, require_pin
    a = resolve_arm(arm)
    spec = cda_seam(a['seam'])
    options = {'tools': CFG['llm']['tools'], 'extras': list(a['extras']), 'draws': CFG['llm']['draws']}
    cell = a['label'].split(':', 1)[-1]                       # a control carries its cell's cards and pin
    pin = (CFG.get('script') or {}).get('pins', {}).get(cell)
    if pin is not None:
        require_pin(spec, options, pin)
    p = pin_for(spec, options)
    return {'seam': p.seam, 'tools': p.tools, 'extras': list(p.extras), 'draws': p.draws,
            'template_sha256': p.template_sha256, 'renderer': RENDERER_VERSION,
            'python': sys.version.split()[0], 'pinned': pin is not None}


# ------------------------------------------------------------------------------------------------ the run
class Run:
    kind = 'market run'

    def __init__(self, world, arm, Q, seed, periods=None, record=True, decider=None, expect=None, run_info=None,
                 fixture=False, **production):
        _check_pilot_seed(seed, run_info, decider, production)      # X15, C7: before anything is built or asked
        self.arm = resolve_arm(arm); self.label = self.arm['label']
        # every script arm (an LLM cell or an X20 control) is an 'llm' run to the production layer (endowment custody
        # grants its traders their handles); `control` names the control, if any
        self.control = self.arm['policy'] if self.arm['policy'] in ('obedient', 'placebo') else None
        self.pol = 'llm' if self.arm['policy'] in POLICIES else 'rule'
        self.world = world; self.w = w = CFG['worlds'][world]; self.Q = Q; self.seed = seed
        self.periods = periods or CFG['periods_per_run']
        llm = self.pol == 'llm'
        self.model = m = build_model(self.arm, world, seed, Q, recorder=self._record)
        self.by_aid = {a.aid: a for a in m.agents}
        if decider is None and production:
            decider = DC.make(**production)
        if llm and getattr(decider, 'client', None) is None:
            raise ValueError('an LLM arm or control needs a client')
        live = decider.live if decider is not None else None
        if self.control and isinstance(getattr(decider, 'client', None), DC.RecordedClient) \
                and decider.client.live is not None:
            # the controls' twin streams advance only when their backend is asked, which a recorded prefix never does
            raise ValueError('an X20 control run is re-run from its start, never resumed')
        if llm and live is not None and not isinstance(live, DC.EndowedClient):
            raise ValueError('the Experiment 2 driver takes endowment custody (decider.endowment_custody): each script '
                             'trader holds its own ModelAccess')
        if llm:
            for a in m.agents:                             # the run's grant: each script trader's sealed seam
                if not isinstance(a, ScriptCDATrader):
                    raise ValueError(f'trader {a.aid} is not a script trader')
                a.endowment = a.endowment.augmented(decide=SC.make_seam(self._ask, a.aid))
                a.seam_required = True                     # this trader never falls back to an unjournaled call
        self.decider = decider.attach(self) if decider is not None else None   # endowment custody grants here
        if llm and self.decider is not None:
            SC.check_single_path(m.agents, self.decider.live)
        self.sink = self.decider.sink if self.decider is not None else None
        self.record = bool(record) or llm
        self.events = []; self.prompts = {}; self.n_events = 0; self.expect = expect
        self.calls_committed = 0
        self.next_rid = self.decider.next_rid if self.decider is not None else 1
        self.run_info = dict(run_info) if run_info else None
        self.period = -1; self.cur_turn = None; self.cur_order = None
        self.opportunities = 0; self.no_quote = 0; self.usable = 0; self.unusable = defaultdict(int)
        self.matched = 0
        self._dec = None
        self.script = script_record(self.arm) if llm else None      # also checks the cell's pin, before any call
        self._ran = False
        extra = {'run': self.run_info} if self.run_info else {}
        if self.script is not None:
            extra.update(script=self.script, spend_cap_usd_per_run=CFG.get('spend_cap_usd_per_run'))
        self.emit('start', world=world, arm=self.arm, Q=Q, seed=seed, periods=self.periods, code=CODE_ID, **extra)
        if self.decider is not None:
            self.decider.started(fixture, CODE_ID['harness_head'])

    # ---------------------------------------------------------------- the record
    def emit(self, k, **data):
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

    def _record(self, kind, fields):
        if kind == 'pstart':
            self.period = fields['p']
            self.emit('pstart', **fields)
        elif kind == 'turn':
            self.cur_turn, self.cur_order = fields['t'], fields['order']
            self.emit('turn', **fields)
        elif kind == 'book':
            self.emit('book', **fields)
        elif kind == 'opp':
            self._opp(dict(fields))
        elif kind == 'pend':
            self.emit('pend', **fields)
        elif kind == 'end':
            self.emit('end', **fields)
        else:
            raise ReplayMismatch(f'an event of unknown kind {kind!r} from the model')

    # ---------------------------------------------------------------- the seam (behind each trader's facet)
    def context(self, aid):
        """The opportunity context of `aid`'s current turn, as the model records it in its opp event."""
        m = self.model
        return {'oid': self.opportunities + 1, 'p': self.period, 't': self.cur_turn, 's': self.cur_order.index(aid),
                'a': aid, 'bk': m.native_book(), 'n': len(m.market.transactions)}

    def _ask(self, aid, text, ps):
        """One decision through the decider: the record, the interrupted opportunity, the call cap, the gate and the
        retries; the request is journaled before the call and the reply before it is returned to the card."""
        ctx = self.context(aid)
        self.prompts[ps] = text
        reply, meta, attempts, rid = self.decider.decide(ctx, text, ps)
        rec = {'ps': ps, 'rp': reply, 'att': attempts, 'rid': rid}
        if meta is not None:
            rec['meta'] = meta
        self._dec = {'oid': ctx['oid'], 'ctx': ctx, 'llm': rec}
        return reply

    # ---------------------------------------------------------------- one decision opportunity
    def _opp(self, ev):
        if ev['oid'] != self.opportunities + 1:
            raise ReplayMismatch(f"opportunity count: the model's {ev['oid']}, the run's {self.opportunities + 1}")
        self.opportunities += 1
        if self.pol == 'llm':
            a = self.by_aid[ev['a']]
            dec, self._dec = self._dec, None
            if dec is None or dec['oid'] != ev['oid']:
                raise ReplayMismatch(f"opportunity {ev['oid']}: the script trader decided without its seam")
            if any(ev.get(k) != v for k, v in dec['ctx'].items()):
                raise ReplayMismatch(f"opportunity {ev['oid']}: the seam's context differs from the model's")
            ch = a.last_script
            if ch is None or ch.card_sha256 != dec['llm']['ps']:
                raise ReplayMismatch(f"opportunity {ev['oid']}: the decision is not the card the seam carried")
            asc = sorted(a.menu)
            meta = dec['llm'].get('meta') or {}
            llm = dict(dec['llm'], card=ch.card_sha256, tpl=ch.template_sha256, v=ch.value, ix=ch.index,
                       rule_v=ch.rule_value, matched=ch.matched_rule, role=a.role, n_menu=len(asc),
                       # the reply's rank in the menu in ascending terms, whatever order the card shows (X8)
                       rank_asc=(asc.index(ch.value) if ch.value is not None else None),
                       cap_hit=(meta.get('finish_reason') == 'length'))
            ev.update(who='model', r=None if ch.decided_by == 'llm' else ch.reason, llm=llm)
            if ch.decided_by == 'llm':
                self.usable += 1
                if ch.matched_rule:
                    self.matched += 1
            else:
                self.unusable[ch.reason] += 1
        if ev['d'] is None:
            self.no_quote += 1
        self.emit('opp', **ev)
        if 'llm' in ev:
            self.calls_committed += len(ev['llm']['att']) + 1

    def run(self):
        if self._ran:            # never continue a run after it stopped: a halted run's streams have moved on
            raise RuntimeError('a Run is run once; resume a halted run from its journal (journal.resume_from_journal)')
        self._ran = True
        try:
            self.model.run(self.periods)
        except SC.ScriptHalt as halt:                     # the card path carried a production failure: re-raise it
            raise halt.original from None
        if self.expect is not None and self.n_events != len(self.expect):
            raise ReplayMismatch(f'the replay produced {self.n_events} events, the record {len(self.expect)}')
        if self.decider is not None:
            self.decider.check_complete()
        d = self.decider
        recs = self.model.period_records
        effs = [r['efficiency'] for r in recs]
        return dict(world=self.world, arm=self.label, Q=self.Q, seed=self.seed, n_periods=self.periods,
                    run_info=self.run_info, next_rid=(d.next_rid if d is not None else self.next_rid),
                    periods=[{'period': r['period'], 'trades': r['trades'], 'efficiency': r['efficiency'],
                              'stop': r['stop'], 'ticks': r['ticks'], 'prices': r['prices']} for r in recs],
                    efficiency_mean=(sum(effs) / len(effs)) if effs else None,
                    opportunities=self.opportunities, no_quote=self.no_quote, usable=self.usable,
                    unusable=dict(self.unusable), matched=self.matched, model_calls=self.calls_committed,
                    calls_this_session=(d.calls_session if d is not None else 0),
                    trace_sha=stream_sha(self.events), n_events=self.n_events, runtime=RUNTIME,
                    events=(self.events if self.record else None), prompts=(self.prompts if self.record else None))


def run_one(world, arm, Q, seed, **kw):
    return Run(world, arm, Q, seed, **kw).run()


# ------------------------------------------------------------------------------------------------ replay, resume
def _start_kwargs(start):
    return dict(world=start['world'], arm=start['arm'], Q=start['Q'], seed=start['seed'], periods=start['periods'],
                run_info=start.get('run'))


def replay_run(events):
    """Re-run a recorded run comparing every event: an LLM arm or control re-renders each card (its hash must equal the
    recorded `ps`) and is served its recorded reply; a rule arm re-derives every decision. Returns the replayed result,
    whose model_calls is the recorded history."""
    start = events[0]
    if start['k'] != 'start' or start['code'] != CODE_ID:
        raise ReplayMismatch('the record was made with different code or configuration')
    opps = [e for e in events if e['k'] == 'opp']
    kw = _start_kwargs(start)
    prod = {}
    if start['arm']['policy'] in POLICIES:
        prod = dict(client=DC.RecordedClient(opps))
    r = Run(kw.pop('world'), kw.pop('arm'), kw.pop('Q'), kw.pop('seed'), record=True, expect=events, **prod, **kw)
    return r.run()


# ------------------------------------------------------------------------------------------------ cells and blocks
def cells():
    return list(CFG['cells'])


SEED_NAMESPACES = ('confirmatory', 'pilot')     # X15: the planning pilot's seeds never meet the confirmatory ones


def block_schedule(block, labels=None, namespace='confirmatory'):
    """X19: the cells of block `block` in their run order, drawn from a generator of its own (never the model's),
    keyed by the namespace and the block, so the schedule is reproducible and recorded before the block's first run
    (`write_block_schedule`)."""
    if namespace not in SEED_NAMESPACES:
        raise ValueError(f'namespace must be one of {SEED_NAMESPACES}')
    order = list(labels if labels is not None else cells())
    random.Random(f'exp2-block\x00{namespace}\x00{block}').shuffle(order)
    return order


def block_seed(block, namespace='confirmatory'):
    """The seed every arm of block `block` runs on: a block is one seed run in every cell (X17), with its rule arms and
    controls on the same seed (common random numbers; analyse the contrasts paired or with a block effect)."""
    if namespace not in SEED_NAMESPACES:
        raise ValueError(f'namespace must be one of {SEED_NAMESPACES}')
    return int(hashlib.sha256(f'exp2-seed\x00{namespace}\x00{block}'.encode()).hexdigest()[:8], 16)


def block_run_info(block, label, position, attempt=1, namespace='confirmatory'):
    """The `run_info` every run of a block carries in its start event (X19, X17)."""
    return {'block': block, 'namespace': namespace, 'cell': label, 'position': position, 'attempt': attempt,
            'seed': block_seed(block, namespace)}


def write_block_schedule(path, block, namespace='confirmatory'):
    """X19: write the block's schedule (its order and seed) to `path` before its first run. Refuses to overwrite."""
    if os.path.exists(path):
        raise FileExistsError(f'{path}: a block schedule is written once')
    rec = {'block': block, 'namespace': namespace, 'seed': block_seed(block, namespace),
           'order': block_schedule(block, required_arms(), namespace=namespace), 'code': CODE_ID.get('harness_head')}
    with open(path, 'x') as f:
        f.write(canon(rec) + '\n')
    return rec


def required_arms():
    """Every arm a complete block holds (X17, X20): the eight cells, the plain twins they are compared with, and each
    cell's obedient and placebo controls."""
    out = list(cells())
    out += sorted({plain_twin(c) for c in cells()})
    out += [f'{k}:{c}' for c in cells() for k in ('obedient', 'placebo')]
    out += [r for r in CFG['rule_arms'] if r not in out]           # X20(c): TAKE, ZIP, ZIP-posted, ZIP-tuned, GD
    return out


def complete_blocks(results, namespace='confirmatory'):
    """X17: the blocks in which every required arm finished, on the block's own seed. `results` maps
    (block, arm label) -> a finished run's result (None if it did not finish)."""
    want = set(required_arms())
    by = defaultdict(set)
    if namespace == 'confirmatory' and any(((res or {}).get('run_info') or {}).get('namespace') == 'pilot'
                                           for res in results.values()):
        raise ValueError('the confirmatory analysis refuses planning-pilot runs (X15: the pilot is excluded)')
    for (block, label), res in results.items():
        if res is not None and res.get('seed') == block_seed(block, namespace):
            by[block].add(label)
    return sorted(b for b, got in by.items() if got >= want)


def control_matches_twin(control, twin):
    """X20 (a) and (b): a control run must equal its plain twin exactly in everything the market did (each decision's
    trader, context and price, every trade, every period's prices and efficiency); only the model overlay (`who`, `r`,
    `llm`) differs. Raises ReplayMismatch at the first difference: any mismatch halts the experiment until explained."""
    def proj(res):
        evs = [{k: v for k, v in e.items() if k not in ('who', 'r', 'llm', 'e', 'code', 'arm', 'run')}
               for e in res['events'] if e['k'] != 'start']
        return evs, [(p['prices'], p['efficiency']) for p in res['periods']]
    ce, cp = proj(control)
    te, tp = proj(twin)
    if cp != tp:
        raise ReplayMismatch('the control\'s periods differ from its plain twin\'s')
    for i, (a, b) in enumerate(zip(ce, te)):
        if a != b:
            raise ReplayMismatch(f'event {i}: the control differs from its plain twin\n control {canon(a)}\n twin {canon(b)}')
    if len(ce) != len(te):
        raise ReplayMismatch('the control and its plain twin have different numbers of events')
    return True


def _arm_of(label):
    """An arm label of `required_arms` as resolve_arm takes it ('obedient:LC-0' -> a control)."""
    if ':' in label:
        kind, cell = label.split(':', 1)
        return {'control': kind, 'cell': cell}
    return label


def run_block(block, llm_client_for, journal_dir, namespace='confirmatory', periods=None, retries=1, world='symmetric',
              gate=None, run_extra=None):
    """One block (X17, X19, X20): its schedule written first, then every required arm on the block's seed in the
    scheduled order. LLM cells are journaled (`<journal_dir>/block-<b>/<label>.jsonl`); a run stopped by the provider
    (InfrastructureInterrupt) is resumed on the same seed from its journal, at most `retries` times, with a fresh
    client from `llm_client_for(label)`. Controls and rule arms run unjournaled (no model is called). After the block,
    each control must equal its plain twin exactly (`control_matches_twin`), or the block halts. Returns
    {label: result}; a run that could not finish is None (so the block is incomplete). `gate` (the planning pilot's
    spend gate, X15) is handed to every LLM run and resumption; `run_extra` is added to every run's `run_info` and
    may never replace one of its own fields (block, namespace, seed, cell, position, attempt)."""
    d = os.path.join(journal_dir, f'block-{block}')
    os.makedirs(d, exist_ok=False)
    sched = write_block_schedule(os.path.join(d, 'schedule.json'), block, namespace)
    seed, out = sched['seed'], {}
    for pos, label in enumerate(sched['order']):
        arm = _arm_of(label)
        info = block_run_info(block, label, pos, 1, namespace)
        clash = set(run_extra or {}) & set(info)
        if clash:
            raise ValueError(f'run_extra may not replace a run\'s own fields: {sorted(clash)}')
        info.update(run_extra or {})
        a = resolve_arm(arm)
        if a['policy'] == 'llm':
            path = os.path.join(d, f'{label}.jsonl')
            from baseagent.production import journal as J
            try:
                out[label] = run_one(world, arm, None, seed, periods=periods, run_info=info,
                                     client=llm_client_for(label), journal=J.Journal(path), gate=gate)
            except DC.InfrastructureInterrupt:
                out[label] = None
                for _ in range(retries):
                    try:
                        out[label] = J.resume_from_journal(path, llm_client_for(label), gate=gate)
                        break
                    except DC.InfrastructureInterrupt:
                        continue
        elif a['policy'] in ('obedient', 'placebo'):
            client, _ = control_client(a['policy'], seed, world=world, arm=arm['cell'])
            out[label] = run_one(world, arm, None, seed, periods=periods, run_info=info, client=client)
        else:
            out[label] = run_one(world, arm, None, seed, periods=periods, run_info=info)
    for label in out:
        if ':' in label and out[label] is not None:
            control_matches_twin(out[label], out[plain_twin(_arm_of(label))])
    return out


# ------------------------------------------------------------------------------------------------ the controls (X20)
def control_client(kind, model_seed, world='symmetric', arm=None, Q=None, budget=None):
    """The client of an X20 control run: endowment custody over a control backend (`script_controls`) that sees the
    driver's twin of each trader's stream. The twins come from a model built by the run's own constructor
    (`build_model`) with the same arm, world, seed and Q, so its substreams are the run's."""
    from baseagent.production import script_controls as CTL
    if kind not in ('obedient', 'placebo'):
        raise ValueError(f'unknown control {kind!r}')
    twins = CTL.TwinStreams(build_model(arm, world, model_seed, Q))
    backend = CTL.PlaceboBackend(twins) if kind == 'placebo' else CTL.ObedientBackend(twins)
    budget = budget if budget is not None else CFG['llm']['trader_budget_paid']
    client, _manager = DC.endowment_custody(backend, CONTROL_PROFILE, budget=budget)
    return client, backend


CONTROL_PROFILE = {'provider': 'control', 'slug': 'exp2-control', 'temperature': None, 'max_tokens': None}


# ------------------------------------------------------------------------------------------------ paid path
def paid_client_for(profile, **kw):
    """The client of a paid run: the Experiment 2 paid gate (`identity.require_paid_exp2`) first, then the production
    layer's own client factory, which gives this driver endowment custody (`CUSTODY = 'script-endowment'`). Refused
    while the configuration is a draft or its pending decisions are open."""
    ID.require_paid_exp2(sys.modules[__name__])
    from baseagent.production import llm_runner as LR
    return LR.client_for(profile, **kw).for_run()


# ------------------------------------------------------------------------------------------------ the planning pilot
# X15 (built 2026-11-20 under @security's CONDITIONAL PASS, exp2-planning-pilot-gate-2026-11-20, C1-C8; the operator's
# choices: a light gate like the X22 pilot, a draft configuration and open X10/X18 allowed, the pilot seed namespace
# enforced). Design: Projects/AgenticCapital/integration/exp2-planning-pilot-gate-2026-11-20/DESIGN.md.
#   * `pilot_plan`: the plan (configuration and code identity hashes, cells, blocks, periods, profile, namespace
#     `pilot`, the bounds on calls and attempts). The approved cap must cover the no-retry bound, as for the X22 pilot
#     (the operator's ruling, 2026-11-20, on C6); the bound counting infra_retries and run_block's resumes is computed
#     and shown beside it. The ceiling on any X15 approval is $100 (the operator, 2026-11-20);
#   * `pilot_run`: its own entry point (C2): sets PILOT_SCOPE, whose only effect is that llm_runner.require_verified
#     calls identity.require_pilot_exp2 (which re-verifies everything, on every client build: C1, C3, C4), and runs the
#     plan's blocks in the pilot namespace through `PilotGate`, which reserves every attempt in the item's fixed USD
#     ledger on the production path and checks who served each reply (C5, C6);
#   * Run refuses a seed that is not a planned pilot block's while PILOT_SCOPE is set, and a pilot-namespace run with
#     a production client while it is not; complete_blocks refuses pilot runs on the confirmatory analysis (C7);
#   * every run's run_info records the plan, the code identity, `draft` and the open `pending_decisions`, and the
#     commit, interpreter and renderer (C3, C8). The pilot writes no pins, approvals or configuration (C8).
PILOT_ITEM = 'X15'
PILOT_APPROVAL = 'Projects/AgenticCapital/experiment2/approvals/X15-planning-pilot.json'   # from the repository root
PILOT_LEDGER_DIR = 'exp2-planning-pilot'
PILOT_CAP_CEILING_USD = 100.0
PILOT_RETRIES = 1                     # run_block's resumes of a stopped run
PILOT_WORLD = 'symmetric'
PILOT_SCOPE = None                    # set only by pilot_run, for the length of its run
REASONING_OFF_SETTING = 'none'        # X18: the reasoning-off setting, under the reasoning contract


def _pilot_controls():
    """The paid-pilot controls shared with the X22 and X10 runners (`experiments/exp2/_paid_pilot.py`). The pilot runs
    from a checkout (the operator's choice: no wheel), whose `experiments/` holds them."""
    if FRAMEWORK_SOURCE != 'checkout':
        raise RuntimeError('the planning pilot runs from a checkout (EXP2_FRAMEWORK=checkout)')
    import importlib
    return importlib.import_module('experiments.exp2._paid_pilot')


def _check_pilot_seed(seed, run_info, decider, production):
    """C7: while PILOT_SCOPE is set, a run must be a planned pilot block's, on that block's own pilot seed; while it is
    not, a run labelled with the pilot namespace may not use a production client."""
    info = run_info or {}
    if PILOT_SCOPE is not None:
        plan = PILOT_SCOPE['plan']
        b = info.get('block')
        if info.get('namespace') != 'pilot' or b not in plan['blocks'] or seed != block_seed(b, 'pilot'):
            raise ValueError(f'the planning pilot runs only its planned blocks on their pilot seeds (block {b!r}, '
                             f'seed {seed!r})')
        return
    if info.get('namespace') == 'pilot':
        client = getattr(decider, 'client', None) if decider is not None else production.get('client')
        if getattr(DC._live(client), 'production', False):
            raise ValueError('a pilot-namespace run with a production client runs only through pilot_run (X15)')


def _render_bound(PP, be, snap, max_tokens):
    """The largest K2 worst case of any first card a cell's trader is shown, padded by a quarter for the period facts
    a later card adds. The gate reserves each request's own worst case; this only sizes the plan."""
    from augment.script import render
    from experiments.harness.k2_preflight import worst_case
    w = CFG['worlds'][PILOT_WORLD]
    facts = dict(turns=CFG['quote_turns_per_period'], quiescence=CFG['quiescence_ticks'], Q=None)
    worst = 0.0
    for cell in cells():
        arm = resolve_arm(cell)
        m = build_model(cell, PILOT_WORLD, 0)
        if len(m.agents) != len(w['values']) + len(w['costs']):
            raise ValueError(f'cell {cell}: {len(m.agents)} traders, not the world\'s')
        for ag in m.agents:
            if getattr(ag, 'period_facts', None) is None:
                ag.period_facts = dict(facts)
            card = render(cda_seam(arm['seam']), ag, tools=CFG['llm']['tools'], extras=tuple(arm['extras']),
                          draws=CFG['llm']['draws'])
            text = card.text + ' ' * (len(card.text) // 4)
            worst = max(worst, worst_case(snap, PP.PIN, be._request(text), max_tokens))
    return worst


def pilot_plan(blocks, setting, periods=None, code_sha256=None):
    """The planning pilot's plan and its worst case (X15). `setting` is the reasoning setting (X18 may still be open:
    the plan names the one it runs). `code_sha256`: the code identity's hash when the caller has just recomputed it
    (require_pilot_exp2 has), else it is recomputed here. The plan records the hashes of the files that enforce the
    gate and bound the spend (`_paid_pilot.gate_sources`), so a change to any of them changes the plan's hash."""
    PP = _pilot_controls()
    if setting not in PP.SETTINGS:
        raise ValueError(f'setting must be one of {sorted(PP.SETTINGS)}')
    bl = sorted({int(b) for b in blocks})
    if not bl or bl[0] < 1:
        raise ValueError('blocks must be positive integers')
    periods = periods or CFG['periods_per_run']
    prof = PP.profile_for(setting)
    be = PP.OR.ChatBackend.from_profile(prof, transport=PP.refusing_transport)
    snap = PP.OR.load_snapshot(PP.SLUG)
    per_call = _render_bound(PP, be, snap, PP.SETTINGS[setting]['max_tokens'])
    w = CFG['worlds'][PILOT_WORLD]
    traders = len(w['values']) + len(w['costs'])
    budget, infra = CFG['llm']['trader_budget_paid'], CFG['llm']['infra_retries']
    calls_per_run = traders * budget                      # successful calls: the per-trader budget binds them
    attempts_per_run = calls_per_run * (1 + infra) * (1 + PILOT_RETRIES)
    runs = len(bl) * len(cells())
    body = dict(item=PILOT_ITEM, namespace='pilot', config_sha256=_sha_file(CONFIG_PATH),
                code_sha256=code_sha256 or ID._canon_sha(compose_identity()), gate_sources=PP.gate_sources(),
                draft=CFG.get('draft'),
                pending_decisions=CFG.get('pending_decisions'), world=PILOT_WORLD, blocks=bl,
                seeds={str(b): block_seed(b, 'pilot') for b in bl}, cells=cells(), required_arms=required_arms(),
                periods=periods, setting=setting, profile=prof, trader_budget=budget, infra_retries=infra,
                retries=PILOT_RETRIES, per_call_worst_case_usd=per_call, calls_per_run=calls_per_run,
                attempts_per_run=attempts_per_run, llm_runs=runs)
    # The cap the approval must cover is the no-retry bound, as for the X22 pilot (the operator, 2026-11-20): every
    # successful call at its worst case. Failed attempts are still reserved in the ledger as they happen, so the
    # approved cap stays a hard stop. The bound counting every retry and resume (C6) is computed and printed beside it.
    return dict(body, total_worst_case_usd=per_call * calls_per_run * runs,
                worst_case_with_retries_usd=per_call * attempts_per_run * runs, plan_sha256=PP.plan_sha256(body))


def verify_pilot(scope):
    """Called by identity.require_pilot_exp2 on every client build: the plan recomputed now must hash to the scope's,
    and the X15 approval must pass the shared gate (byte-identical on origin/main; item X15; the operator's go; the
    PI's D26; a cap within PILOT_CAP_CEILING_USD and above the plan's worst case; the @security live-spend row naming
    this plan's sha256; no HALT on X15)."""
    import pathlib
    PP = _pilot_controls()
    p = pilot_plan(**scope['args'], code_sha256=scope.get('code_sha256_now'))
    if p['plan_sha256'] != scope['plan']['plan_sha256']:
        raise RuntimeError('the planning pilot refuses: the plan recomputed now differs from the scope\'s')
    try:
        a = PP.check_approval(p, item=PILOT_ITEM, approval=pathlib.Path(PILOT_APPROVAL),
                              cap_ceiling=PILOT_CAP_CEILING_USD, worktree_root=pathlib.Path(FRAMEWORK_CHECKOUT))
    except SystemExit as e:                                   # the shared gate's refusal, as the production layer's
        raise RuntimeError(str(e)) from None
    return dict(plan=p, approval=a)


class PilotGate:
    """The planning pilot's spend gate (C5, C6): the decider calls it before every attempt and after every receipt, on
    the production path. Each attempt reserves its own K2 worst case in X15's fixed ledger (refused, as a budget stop,
    when the cap would be passed), settles at the reported cost (else at the reservation), and every reply's provider
    and model must be the pinned ones."""

    def __init__(self, plan, cap):
        self.PP = PP = _pilot_controls()
        from experiments.harness.k2_preflight import worst_case
        self._wc = worst_case
        self.budget = PP.Budget(cap, PP.ledger_path(PILOT_LEDGER_DIR))
        self.be = PP.OR.ChatBackend.from_profile(plan['profile'], transport=PP.refusing_transport)
        self.snap = PP.OR.load_snapshot(PP.SLUG)
        self.max_tokens = plan['profile']['max_tokens']
        self.setting = plan['setting']
        self.capped = False
        self.halted = None                                    # the reason, once a reasoning breach has stopped the pilot
        self._run = None                                      # the run of the call being made (set by before_request)
        self._manifest = None                                 # the uniformity manifest, loaded once

    # X18's reasoning contract (@security 2026-11-21T15:14:42Z, condition 2): a reply in a reasoning-off cell must carry
    # no reasoning. The verdict reaches each call through decider.reasoning_scope, so the mediated client turns a
    # breaching reply into a reasoning-breach error receipt (its meta kept); after_receipt re-checks every successful
    # receipt (the second layer, as Experiment 1's coordinator). The decider asks `reasoning_check()` without
    # arguments, just after `before_request` for the same call, so the gate keeps that call's run; `_reasoning_off(run)`
    # is the one predicate. One setting per plan today; X23's per-cell settings (E2-5) change only `_reasoning_off`,
    # which then reads the run's cell.
    def _reasoning_off(self, run):
        return self.setting == REASONING_OFF_SETTING

    def reasoning_check(self):
        """The decider's contract (decider.reasoning_scope): whether the call being made is under the reasoning
        contract."""
        return self._reasoning_off(self._run)

    def _load_manifest(self):
        if self._manifest is None:
            from baseagent.production import conformance as CF
            self._manifest = CF.load()
        return self._manifest

    def _breach_of(self, meta):
        return DC.reasoning_breach(meta, DC.provider_reports_tokens(self._load_manifest, self.PP.SERVED_PROVIDER))

    def _stop(self, run, recv, why):
        """Stop the pilot: a halt record goes into the run's journal (beside the receipt, whose meta is the evidence)
        before the raise, so a resume of that journal is refused (check_resume), as Experiment 1's coordinator."""
        from baseagent.production import llm_runner as LR
        info = getattr(run, 'run_info', None) or {}
        self.halted = (f"reasoning breach (block {info.get('block')}, cell {info.get('cell')}, "
                       f"request {recv.get('rid')}): {why}")
        j = getattr(getattr(run, 'decider', None), 'journal', None)
        if j is not None:
            j.write({'j': 'halt', 'kind': DC.REASONING_BREACH, 'rid': recv.get('rid'), 'reason': self.halted,
                     'wall': time.time()})
        raise LR.ReasoningBreach(self.halted)

    def check_resume(self, recs):
        """Called by journal.resume_from_journal before it writes anything: a pilot journal holding a reasoning-breach
        halt record or receipt is refused, and every successful receipt (the replayed prefix and any pending reply,
        which the decider applies without after_receipt) is re-checked under the contract."""
        from baseagent.production import llm_runner as LR
        for r in recs:
            if (r.get('j') == 'halt' and r.get('kind') == DC.REASONING_BREACH) or \
                    (r.get('j') == 'recv' and (r.get('err') or {}).get('kind') == DC.REASONING_BREACH):
                raise LR.ReasoningBreach(f"the journal records a reasoning breach (request {r.get('rid')}): "
                                         'a stopped pilot run is not resumed')
            if r.get('j') == 'recv' and 'err' not in r and self._reasoning_off(None):
                why = self._breach_of(r.get('meta') if isinstance(r.get('meta'), dict) else None)
                if why:
                    raise LR.ReasoningBreach(f"the journal holds a reply that breaches the reasoning contract "
                                             f"(request {r.get('rid')}): {why}")

    def before_request(self, run, rid, text):
        if self.halted:
            from baseagent.production import llm_runner as LR
            raise LR.ReasoningBreach(f'the planning pilot is stopped: {self.halted}')
        self._run = run
        wc = self._wc(self.snap, self.PP.PIN, self.be._request(text), self.max_tokens)
        info = getattr(run, 'run_info', None) or {}
        try:
            lid = self.budget.reserve(wc, f"b{info.get('block')}/{info.get('cell')}/r{rid}")
        except self.PP.Refused:
            self.capped = True
            return None                                       # the cap: the decider stops the run as a budget stop
        return {'pilot_reserve': wc, 'pilot_ledger': lid}

    def settle(self, run, req, recv):
        if 'pilot_ledger' in req:
            self.budget.settle(req['pilot_ledger'], (recv.get('meta') or {}).get('cost'), req['pilot_reserve'])
        return {}

    def after_error(self, run, recv):
        """A reasoning-breach receipt (the mediated client's verdict, its meta kept) stops the pilot, in any cell
        (fail-closed, as Experiment 1's coordinator); the receipt is already on disk. Other errors are the decider's
        retries, as before."""
        if (recv.get('err') or {}).get('kind') == DC.REASONING_BREACH:
            self._stop(run, recv, (recv.get('err') or {}).get('detail'))
        return None

    def after_receipt(self, run, recv):
        meta = recv.get('meta') if isinstance(recv.get('meta'), dict) else None
        self.PP.check_served(meta or {})
        if self._reasoning_off(run):
            why = self._breach_of(meta)
            if why:
                self._stop(run, recv, why)


@contextlib.contextmanager
def pilot_scope(p, setting, periods):
    """PILOT_SCOPE for the length of the block: it only selects identity.require_pilot_exp2, which re-verifies."""
    global PILOT_SCOPE
    PILOT_SCOPE = dict(plan=p, args=dict(blocks=p['blocks'], setting=setting, periods=periods))
    try:
        yield PILOT_SCOPE
    finally:
        PILOT_SCOPE = None


def pilot_run(p, key, journal_dir=None):
    """X15's entry point (C2), for the plan `p` (pilot_plan): the gate first (identity.require_pilot_exp2, again on
    every client build), then the plan's blocks in the pilot namespace. A budget stop at the cap ends the pilot.
    Returns each LLM cell's efficiency per block, its mean and variance, and writes the same summary to
    `<journals>/summary.json` (the journals are under the main checkout's `tmp/exp2-planning-pilot/journals/<sha12>/`).
    Each block's folder is written once, so an interrupted pilot is not rerun on the same blocks: send its folder."""
    import statistics
    from augment.script import RENDERER_VERSION
    from baseagent.production import llm_runner as LR
    PP = _pilot_controls()
    setting, periods = p['setting'], (p['periods'] if p['periods'] != CFG['periods_per_run'] else None)
    results = {}
    with pilot_scope(p, setting, periods):
        rec = ID.require_pilot_exp2(sys.modules[__name__])
        gate = PilotGate(p, rec['approval']['spend_cap_usd'])
        jd = journal_dir or os.path.join(str(PP.common_root()), 'tmp', PILOT_LEDGER_DIR, 'journals',
                                         p['plan_sha256'][:12])
        os.makedirs(jd, exist_ok=True)
        extra = dict(plan_sha256=p['plan_sha256'], code_sha256=p['code_sha256'], draft=p['draft'],
                     pending_decisions=p['pending_decisions'], commit=PP.head_commit(pathlib.Path(FRAMEWORK_CHECKOUT)),
                     python=sys.version.split()[0], renderer=RENDERER_VERSION)
        for b in p['blocks']:
            for label, res in run_block(b, lambda _label: LR.client_for(p['profile'], key=key).for_run(), jd,
                                        namespace='pilot', periods=periods, world=PILOT_WORLD, gate=gate,
                                        run_extra=extra).items():
                results[(b, label)] = res
            if gate.capped:
                break                                         # the cap was reached: no later block can call
    out = {}
    for cell in cells():
        effs = [results[(b, cell)]['efficiency_mean'] for b in p['blocks']
                if results.get((b, cell)) is not None and results[(b, cell)].get('efficiency_mean') is not None]
        out[cell] = dict(runs=len(effs), efficiency=effs, mean=(statistics.fmean(effs) if effs else None),
                         variance=(statistics.variance(effs) if len(effs) > 1 else None))
    summary = dict(item=PILOT_ITEM, plan_sha256=p['plan_sha256'], blocks=p['blocks'], setting=setting,
                   capped=gate.capped, journals=jd, cells=out)
    with open(os.path.join(jd, 'summary.json'), 'w') as f:          # the operator's copy (stdout is a terminal)
        f.write(json.dumps(summary, indent=1) + '\n')
    return summary
