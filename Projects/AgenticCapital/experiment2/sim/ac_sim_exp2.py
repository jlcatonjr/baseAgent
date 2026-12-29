"""Experiment 2's production driver (P03): script-mode traders on `CDAMarketModel(institution="kevin_cda")` under the
production layer (custody, journal before each call, the per-trader budget, the coordinator's gate, replay and
resumption), one request per decision, tools off.

What a run is. One cell (the configuration's `cells`: the `choose` cards x {no rules, rules stated, neutral,
reversed} x {ZI-C, ZI-U} at setting none, and X23's reasoning-on cells LC-0-M, LU-0-M, LC-R-M and LU-R-M at setting medium), one seed, `periods_per_run` periods of the symmetric world. Every trader is a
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

Paid runs. Only two entry points build a production client: the planning pilot (`pilot_run`, X15) and the
confirmatory runner (`confirmatory_run`, E2-12). `llm_runner.require_verified` refuses an Experiment 2 production
client outside their scopes, and `Run` refuses a production client without a ledger gate (`_CellGate`). The
confirmatory check (`identity.require_confirmatory_exp2`) runs `require_paid_exp2` (which refuses while the
configuration is a draft and until the Experiment 2 approval is minted after the identity-freeze gate), then the
approved plan, on every client build. One simulation per process
(`baseagent.production.bind`): importing this module binds the production layer to it.

The operator's pause (E2-15). Both paid entry points hold their runner while a file named PAUSE exists in the run's
journals folder (`OperatorPause`; `STOPPING_RULES['operator_pause']`), so that the operator can change networks with
no call in flight: no block opens, no queued run starts, every run waits before its next attempt with no reservation,
and the calls already out finish. PAUSE.status reports the calls in flight. `scripts/operator/exp2-pause.sh` and
`exp2-resume.sh` are the operator's controls. A pause is only for an operator-side network or infrastructure change,
never a response to replies, outcomes, breaches, retry rates or provider errors, and names its reason. A pause only
delays calls; `pauses.jsonl` (as it happens), the summary and the journal of each run that waited record it with its
wall times. The PI's rulings (D5-04..D5-08, 28 Nov 2026): paused time does not count toward the drain's limit; a pause
over 2 hours is flagged for the drift analysis, which derives the calls, runs and blocks it affected from the calls'
send times and pauses.jsonl, and one over 24 hours needs the PI's word to resume; a resume is refused while the pinned
endpoint's listing differs from its snapshot, until the PI rules.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import pathlib
import random
import sys
import threading
import time
from collections import defaultdict, deque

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
        _check_scope_seed(seed, run_info, decider, production)      # X15 C7, E2-12: before anything is built or asked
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
        if llm and live is not None:
            # K12 (a), R15: the sealed backend is bound to this run's seed before any call, as llm_runner's coordinator
            # does; a seed_policy backend refuses every call without it (the X27 probe of 27 Nov 2026). A resume builds
            # Run too (journal.resume_run), so it binds again; the same seed again is a no-op.
            DC.bind_run(live, seed)
        if llm:
            for a in m.agents:                             # the run's grant: each script trader's sealed seam
                if not isinstance(a, ScriptCDATrader):
                    raise ValueError(f'trader {a.aid} is not a script trader')
                a.endowment = a.endowment.augmented(decide=SC.make_seam(self._ask, a.aid))
                a.seam_required = True                     # this trader never falls back to an unjournaled call
        if llm and decider is not None:
            _check_ledger_gate(decider)                    # E2-12 (@security condition 2), on every namespace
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


# ------------------------------------------------------------------------------------------------ settings and cells
# E2-5 (X23 design §4.1-4.2, DESIGN-E2-12.md §3 and §10): each cell names a row of the configuration's `settings`
# table (the one source of its reasoning and max_tokens) and a family. An unknown cell or setting is refused before
# anything is priced or reserved (@security, E2-12 condition 9).
CONTRACTS = ('reasoning-off', 'explicit-effort', 'no-key')


def settings():
    rows = {k: v for k, v in CFG['settings'].items() if k != 'note'}
    for k, v in rows.items():
        if v.get('contract') not in CONTRACTS:
            raise ValueError(f'setting {k!r}: contract must be one of {CONTRACTS}')
        if (v.get('reasoning') is None) != (v['contract'] == 'no-key'):
            raise ValueError(f'setting {k!r}: only a no-key setting has no reasoning key')
    return rows


def _cell(label):
    cell = CFG['cells'].get(label) if isinstance(label, str) else None
    if not isinstance(cell, dict):
        raise ValueError(f'unknown cell {label!r}')
    return cell


def cell_setting(label):
    """The cell's setting: a row of `settings`; a registered cell never uses a no-key setting (X23 §7)."""
    s, rows = _cell(label).get('setting'), settings()
    if s not in rows:
        raise ValueError(f'cell {label!r}: setting {s!r} is not a row of the settings table')
    if rows[s]['contract'] == 'no-key':
        raise ValueError(f'cell {label!r}: a registered cell may not use the no-key setting {s!r}')
    return s


def cell_family(label):
    f = _cell(label).get('family')
    if not isinstance(f, str) or not f:
        raise ValueError(f'cell {label!r} has no family')
    return f


def families():
    return sorted({cell_family(c) for c in cells()})


def under_contract(label):
    """X18: whether the cell's calls are under the reasoning contract (a reply must carry no reasoning)."""
    return settings()[cell_setting(label)]['contract'] == 'reasoning-off'


def core_profile():
    """The uniformity manifest's core profile for `llm.model` (the wheel's `_harness/` copy when installed)."""
    from baseagent.production import conformance as CF
    mdl = CFG['llm']['model']
    hits = [e for e in CF.load()['models'] if e.get('condition') == 'core'
            and (e.get('profile') or {}).get('slug') == mdl['slug']]
    if len(hits) != 1:
        raise ValueError(f"the uniformity manifest has {len(hits)} core entries for {mdl['slug']}")
    p = json.loads(json.dumps(hits[0]['profile']))
    if p.get('provider') != mdl['pin'] or p.get('slug') != mdl['slug']:
        raise ValueError(f"the core profile is not {mdl['slug']} pinned to {mdl['pin']}")
    return p


def setting_profile(setting):
    """The core profile with only `reasoning` and `max_tokens` from the setting (a no-key row removes reasoning)."""
    row = settings()[setting]
    p = core_profile()
    if row['reasoning'] is None:
        p.pop('reasoning', None)
    else:
        p['reasoning'] = json.loads(json.dumps(row['reasoning']))
    p['max_tokens'] = row['max_tokens']
    return p


def cell_profile(label):
    return setting_profile(cell_setting(label))


SEED_NAMESPACES = ('confirmatory', 'pilot', 'probe')     # X15, X27: the pilot's and the probe's seeds are their own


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


def required_arms(family=None):
    """Every arm a complete block holds (X17, X20): the cells, the plain twins they are compared with, and each
    cell's obedient and placebo controls, and the rule arms. With `family`, only that family's cells, their twins and
    their controls, and the rule arms (E2-12, abm B1: a failure in one family never removes a block from another)."""
    cs = [c for c in cells() if family is None or cell_family(c) == family]
    if family is not None and not cs:
        raise ValueError(f'no cell is in family {family!r}')
    out = list(cs)
    out += sorted({plain_twin(c) for c in cs})
    out += [f'{k}:{c}' for c in cs for k in ('obedient', 'placebo')]
    out += [r for r in CFG['rule_arms'] if r not in out]           # X20(c): TAKE, ZIP, ZIP-posted, ZIP-tuned, GD
    return out


def complete_blocks(results, namespace='confirmatory', family=None):
    """X17: the blocks in which every required arm (of `family`, if given) finished, on the block's own seed.
    `results` maps (block, arm label) -> a finished run's result (None if it did not finish)."""
    want = set(required_arms(family))
    by = defaultdict(set)
    if namespace == 'confirmatory' and any(((res or {}).get('run_info') or {}).get('namespace') in ('pilot', 'probe')
                                           for res in results.values()):
        raise ValueError('the confirmatory analysis refuses planning-pilot runs (X15: the pilot is excluded; X27: and '
                         'the probe)')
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
    {label: result}; a run that could not finish is None (so the block is incomplete). `gate` (the ledger gate:
    `PilotGate` for X15, `ConfirmatoryGate` for E2-12) is handed to every LLM run and resumption; a gate that has hit
    its cap stops the resumes; `run_extra` is added to every run's `run_info` and
    may never replace one of its own fields (block, namespace, seed, cell, position, attempt)."""
    d = os.path.join(journal_dir, f'block-{block}')
    os.makedirs(d, exist_ok=False)
    sched = write_block_schedule(os.path.join(d, 'schedule.json'), block, namespace)
    seed, out = sched['seed'], {}
    for pos, label in enumerate(sched['order']):
        out[label] = _run_arm(block, d, seed, pos, label, llm_client_for, namespace=namespace, periods=periods,
                              retries=retries, world=world, gate=gate, run_extra=run_extra)
    for label in out:
        if ':' in label and out[label] is not None:
            control_matches_twin(out[label], out[plain_twin(_arm_of(label))])
    return out


def _gate_stopped(gate):
    """Whether the gate's runner is stopped: a full stop, or a cap hit (E2-13, @security S3)."""
    return gate is not None and (getattr(gate, 'capped', False) or getattr(gate, 'state', 'running') == 'halted')


_SLEEP = time.sleep                      # the pause's clock without a gate (tests replace it)


def resume_pauses():
    """`llm.resume.pauses_s` (E2-14; the PI, D3-07): the pause before each resume of a run stopped by the provider,
    in seconds. A malformed list is refused."""
    ps = ((CFG.get('llm') or {}).get('resume') or {}).get('pauses_s') or []
    if not (isinstance(ps, list) and all(isinstance(x, (int, float)) and not isinstance(x, bool) and x >= 0 for x in ps)):
        raise ValueError(f'llm.resume.pauses_s must be a list of non-negative seconds, not {ps!r}')
    return [float(x) for x in ps]


def _pause(gate, seconds):
    """Wait `seconds` before a resume; ends early, returning True, when the gate's runner stops (a full stop, a cap or a
    finished drain), so a pause never holds a stopped runner. The run counts as in flight while it waits."""
    ev = getattr(gate, 'stopped_event', None)
    if ev is not None:
        return ev.wait(seconds) or _gate_stopped(gate)
    if seconds > 0:
        _SLEEP(seconds)
    return _gate_stopped(gate)


def _ended_after_stop(gate):
    """Read in a run's own worker as the run ends, under the gate's lock (the PI's review, 24 Nov, finding 5): whether
    a full stop came first. A block is in flight at a full stop when one of its runs ended after it, or never started;
    a block whose runs had all ended before it is not, however late the scheduler processes its last result. Called
    exactly once per submitted run."""
    if hasattr(gate, 'run_ended'):
        return gate.run_ended()
    lock = getattr(gate, 'lock', None)
    if lock is None:
        return _gate_stopped(gate)
    with lock:
        return _gate_stopped(gate)


def _run_arm(block, d, seed, pos, label, llm_client_for, namespace='confirmatory', periods=None, retries=1,
             world='symmetric', gate=None, run_extra=None):
    """One arm of a block (the body of `run_block`, and a task of `run_blocks`). An LLM run stopped by the provider
    (InfrastructureInterrupt) is resumed on the same seed from its journal, at most `retries` times, while the gate's
    runner is not stopped; None when it could not finish."""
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
            return run_one(world, arm, None, seed, periods=periods, run_info=info,
                           client=llm_client_for(label), journal=J.Journal(path), gate=gate)
        except DC.InfrastructureInterrupt:
            pauses = resume_pauses()
            for k in range(retries):
                if _gate_stopped(gate):
                    break                      # a cap hit or a full stop is never resumed (the block is abandoned)
                if k < len(pauses) and _pause(gate, pauses[k]):
                    break                      # the runner stopped during the pause (D3-07)
                try:
                    return J.resume_from_journal(path, llm_client_for(label), gate=gate)
                except DC.InfrastructureInterrupt:
                    continue
            return None
    if a['policy'] in ('obedient', 'placebo'):
        client, _ = control_client(a['policy'], seed, world=world, arm=arm['cell'])
        return run_one(world, arm, None, seed, periods=periods, run_info=info, client=client)
    return run_one(world, arm, None, seed, periods=periods, run_info=info)


def run_blocks(blocks, llm_client_for, journal_dir, namespace='confirmatory', periods=None, retries=1,
               world='symmetric', gate=None, run_extra=None, workers=1, blocks_in_flight=1, retain_traces=True):
    """E2-13 (X19 as amended, X26, X27; DESIGN-E2-13.md §10): the blocks of a plan, up to `blocks_in_flight` open at
    once and up to `workers` runs at a time. Blocks open in plan order; a block's schedule is written before its first
    run, and the gate allows the opening under its own lock (no block opens while draining or stopped). A free worker
    takes the next queued arm. When all of a block's arms have finished, the block closes and its X20 controls are
    checked against their twins. A full stop (the gate halted, or capped) clears the queue; the runs in flight stop at
    their next call; every block then still open is abandoned: it counts for no family. A breach while running
    (confirmatory) drains: no new block opens and the open blocks finish; then the gate halts. Calls within a run
    stay in order; runs are independent. The pool joins before this returns (@security S6).
    The operator's pause (E2-15; the gate's `pause`): while PAUSE exists no block opens and no queued run starts; the
    runs in flight wait at their next attempt (in the gate), and with nothing in flight the scheduler waits for the
    resume (`wait_while_paused`), still woken by a full stop. Blocks, positions and calls are unchanged.
    Returns {'results': {block: {label: result}}, 'status': {block: 'closed' | 'abandoned'}, 'failures':
    {'<block>/<label>': cause}}."""
    from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
    if not (isinstance(workers, int) and isinstance(blocks_in_flight, int) and workers >= 1 and blocks_in_flight >= 1):
        raise ValueError('workers and blocks_in_flight must be positive integers')
    results, status, failures, remaining = {}, {}, {}, {}
    pending, queue, late_blocks = deque(blocks), deque(), set()
    errors = []

    def open_blocks():
        while pending and len(remaining) < blocks_in_flight:
            b = pending[0]

            def do_open():
                d = os.path.join(journal_dir, f'block-{b}')
                os.makedirs(d, exist_ok=False)
                return d, write_block_schedule(os.path.join(d, 'schedule.json'), b, namespace)
            got = gate.open_block(do_open) if gate is not None and hasattr(gate, 'open_block') else do_open()
            if got is None:
                return                                   # draining or stopped: no new block (@security D2)
            pending.popleft()
            d, sched = got
            results[b], status[b], remaining[b] = {}, 'open', len(sched['order'])
            for pos, label in enumerate(sched['order']):
                queue.append((b, d, sched['seed'], pos, label))

    def task(t):
        b, d, seed, pos, label = t
        try:
            res = _run_arm(b, d, seed, pos, label, llm_client_for, namespace=namespace, periods=periods,
                           retries=retries, world=world, gate=gate, run_extra=run_extra)
        except Exception as exc:                          # noqa: BLE001  (recorded; a peer's stop is expected)
            return t, None, exc, _ended_after_stop(gate)
        late = _ended_after_stop(gate)                    # the PI (5): judged as the run ends, in its own worker
        # (the gate's run_ended, when it has one, is called by _ended_after_stop)
        if res is None:                                   # @security (5): a run lost to the provider, with its cause
            why = 'the runner stopped' if late else f'the provider stopped it ({retries} resumes)'
            return t, None, _ProviderStop(why), late
        return t, res, None, late

    def close(b):
        out = results[b]
        for label in out:
            twin = plain_twin(_arm_of(label)) if ':' in label else None
            if twin is not None and out[label] is not None and out.get(twin) is not None:
                control_matches_twin(out[label], out[twin])
        if not retain_traces:
            for r in out.values():
                if isinstance(r, dict):
                    r['events'] = None
                    r['prompts'] = None
        status[b] = 'closed'

    with ThreadPoolExecutor(max_workers=workers) as pool:
        try:
            inflight = set()
            open_blocks()
            while True:
                if _gate_stopped(gate):
                    queue.clear()                            # queued arms never start after a full stop
                held = _gate_paused(gate)                    # E2-15: no queued run starts while paused
                while queue and len(inflight) < workers and not held:
                    if gate is not None and hasattr(gate, 'run_started'):
                        gate.run_started()
                    inflight.add(pool.submit(task, queue.popleft()))
                if not inflight:
                    more = queue or (pending and getattr(gate, 'state', None) == 'running')
                    if held and more and not _gate_stopped(gate):
                        gate.wait_while_paused(waiting=bool(queue))   # E2-15: nothing in flight; wait for the resume
                        if not _gate_stopped(gate):
                            open_blocks()
                        continue
                    if gate is not None and getattr(gate, 'state', None) == 'draining' and not remaining:
                        gate.finish_drain()
                    break
                left = gate.deadline_left() if gate is not None and hasattr(gate, 'deadline_left') else None
                timeout = None if left is None else max(0.0, left) + 0.01
                if held:                                     # E2-15: wake to see the resume, then open and start
                    timeout = gate.pause.poll_s if timeout is None else min(timeout, gate.pause.poll_s)
                done, _ = wait(inflight, timeout=timeout, return_when=FIRST_COMPLETED)
                if gate is not None and hasattr(gate, 'check_deadline'):
                    gate.check_deadline(waiting=bool(queue))  # the PI (2): the drain's limit, even with no call asked
                for f in done:
                    inflight.discard(f)
                    (b, _d, _seed, _pos, label), res, exc, late = f.result()
                    if not retain_traces and isinstance(res, dict) and label in CFG['cells']:
                        res['events'] = None
                        res['prompts'] = None
                    results[b][label] = res
                    if late:
                        late_blocks.add(b)                   # a run of the block was still going at the full stop
                    if exc is not None:
                        failures[f'{b}/{label}'] = f'{type(exc).__name__}: {exc}'
                        if not isinstance(exc, _halt_types()):
                            errors.append(exc)               # not a stop: a fault, re-raised after the pool joins
                            late_blocks.add(b)               # the block of the fault is reported apart, by cause
                            if gate is not None and hasattr(gate, 'full_stop'):
                                gate.full_stop(f'error in {b}/{label}: {type(exc).__name__}')
                    remaining[b] -= 1
                    if remaining[b] == 0:
                        del remaining[b]
                        stopped = b in late_blocks             # a block in flight at a full stop counts for no family
                        try:
                            close(b)                           # the X20 checks run either way (abm m1)
                        except ReplayMismatch as exc:
                            errors.append(exc)
                            if gate is not None and hasattr(gate, 'full_stop'):
                                gate.full_stop(f'control mismatch in block {b}')
                        if stopped:
                            status[b] = 'open'
                if not _gate_stopped(gate):
                    open_blocks()
                if gate is not None and getattr(gate, 'state', None) == 'draining' and not remaining and not inflight:
                    gate.finish_drain()
        except BaseException as exc:                   # @security (2): stop every run before the pool joins
            if gate is not None and hasattr(gate, 'full_stop'):
                gate.full_stop(f'the scheduler stopped: {type(exc).__name__}')
            try:                                       # the closed blocks reach the summary (@agent-computation-expert)
                exc.run_blocks_result = dict(results=results, failures=failures,
                                             status={b: ('abandoned' if st == 'open' else st) for b, st in status.items()})
            except AttributeError:
                pass
            raise
    for b, st in status.items():
        if st == 'open':
            status[b] = 'abandoned'                      # in flight at a full stop: counts for no family (X19)
    out = dict(results=results, status=status, failures=failures)
    if errors:
        try:
            errors[0].run_blocks_result = out            # the statuses reach the caller's summary (D3-09)
        except AttributeError:                           # an exception type that takes no attributes
            pass
        raise errors[0]
    return out


def _halt_types():
    from baseagent.production import llm_runner as LR
    return (LR.Halted, _ProviderStop)


class _ProviderStop(Exception):
    """A run that could not finish (InfrastructureInterrupt after its resumes, or a cap hit): recorded, not raised."""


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


# ------------------------------------------------------------------------------------------------ the planning pilot
# X15 (built 2026-11-20 under @security's CONDITIONAL PASS, exp2-planning-pilot-gate-2026-11-20, C1-C8; the operator's
# choices: a light gate like the X22 pilot, a draft configuration and open X10/X18 allowed, the pilot seed namespace
# enforced). Design: Projects/AgenticCapital/integration/exp2-planning-pilot-gate-2026-11-20/DESIGN.md.
#   * `pilot_plan`: the plan (configuration and code identity hashes, cells, blocks, periods, each cell's setting and
#     each setting's profile (E2-5), namespace
#     `pilot`, the bounds on calls and attempts). The approved cap must cover the no-retry bound, as for the X22 pilot
#     (the operator's ruling, 2026-11-20, on C6); the bound counting infra_retries and run_block's resumes is computed
#     and shown beside it. The ceiling on any X15 approval is $380 (X25 amended: the operator, 2026-11-25; $350 from 2026-11-24, $100 from 2026-11-20);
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
PILOT_CAP_CEILING_USD = 380.0          # X25 amended (the operator, 25 Nov 2026): the PI's $363 dearest-card bound for 10 blocks, four cells at medium; ~5% margin
PILOT_RETRIES = 3                     # resumes of a run stopped by the provider, each after its pause (the PI, D3-07)
PILOT_WORLD = 'symmetric'
PILOT_SCOPE = None                    # set only by pilot_run, for the length of its run
CONFIRMATORY_SCOPE = None             # set only by confirmatory_run, for the length of its run (E2-12)


def _pilot_controls():
    """The paid-pilot controls shared with the X22 and X10 runners (`experiments/exp2/_paid_pilot.py`). The pilot runs
    from a checkout (the operator's choice: no wheel), whose `experiments/` holds them."""
    if FRAMEWORK_SOURCE != 'checkout':
        raise RuntimeError('the planning pilot runs from a checkout (EXP2_FRAMEWORK=checkout)')
    import importlib
    return importlib.import_module('experiments.exp2._paid_pilot')


def _production_client(client):
    from baseagent.production import llm_runner as LR
    return LR.is_production(DC._live(client)) or LR.is_production(client)


def _check_scope_seed(seed, run_info, decider, production):
    """X15 C7 and E2-12 (@security condition 2): while a scope is set, a run must be one of its plan's blocks, in its
    namespace, on that block's own seed. While none is set, no run may use a production client (only `pilot_run` and
    `confirmatory_run` make one)."""
    info = run_info or {}
    for scope, ns, who in ((PILOT_SCOPE, 'pilot', 'the planning pilot'),
                           (CONFIRMATORY_SCOPE, 'confirmatory', 'the confirmatory runner'),
                           (PROBE_SCOPE, 'probe', 'the throughput probe')):
        if scope is not None:
            b = info.get('block')
            if info.get('namespace') != ns or b not in scope['plan']['blocks'] or seed != block_seed(b, ns):
                raise ValueError(f'{who} runs only its planned blocks on their {ns} seeds (block {b!r}, '
                                 f'seed {seed!r})')
            return
    client = getattr(decider, 'client', None) if decider is not None else production.get('client')
    if _production_client(client):
        raise ValueError('a production client runs only through pilot_run (X15) or confirmatory_run (E2-12)')


def _check_ledger_gate(decider):
    """E2-12 (@security condition 2): a production client runs only behind a ledger gate (a `_CellGate`), so the
    spend controls cannot be left out by passing gate=None, on a first run or a resume."""
    if _production_client(getattr(decider, 'client', None)) and not isinstance(getattr(decider, 'gate', None),
                                                                                _CellGate):
        raise ValueError('a production client runs only behind a ledger gate (PilotGate or ConfirmatoryGate)')


def _refusing_transport(*_a, **_k):
    from augment.backends import openrouter as OR
    raise OR.BackendError('dry run: no transport')


def _pricing_backend(setting):
    """A backend built from the setting's profile with a refusing transport: it only serializes requests to price."""
    from augment.backends import openrouter as OR
    return OR.ChatBackend.from_profile(setting_profile(setting), transport=_refusing_transport)


def _snapshot():
    from augment.backends import openrouter as OR
    return OR.load_snapshot(CFG['llm']['model']['slug'])


def _render_bound(cell, be, snap, max_tokens, world):
    """The largest K2 worst case of any first card the cell's traders are shown, padded by a quarter for the period
    facts a later card adds. The gate reserves each request's own worst case; this only sizes the plan."""
    from augment.script import render
    from baseagent.production import spend as SP
    w = CFG['worlds'][world]
    facts = dict(turns=CFG['quote_turns_per_period'], quiescence=CFG['quiescence_ticks'], Q=None)
    arm = resolve_arm(cell)
    m = build_model(cell, world, 0)
    if len(m.agents) != len(w['values']) + len(w['costs']):
        raise ValueError(f'cell {cell}: {len(m.agents)} traders, not the world\'s')
    worst = 0.0
    for ag in m.agents:
        if getattr(ag, 'period_facts', None) is None:
            ag.period_facts = dict(facts)
        card = render(cda_seam(arm['seam']), ag, tools=CFG['llm']['tools'], extras=tuple(arm['extras']),
                      draws=CFG['llm']['draws'])
        text = card.text + ' ' * (len(card.text) // 4)
        worst = max(worst, SP.worst_case(snap, CFG['llm']['model']['pin'], be._request(text), max_tokens))
    return worst


_PRICING = {}


def _cell_pricing(world):
    """Each cell's setting, the profile of each setting used, and each cell's worst case a call. Computed once per
    process for the same inputs: the key is every configuration value the pricing reads, so a changed cell, setting,
    world, card option or model prices afresh; a fresh copy is returned each time."""
    key = canon({k: CFG.get(k) for k in ('cells', 'settings', 'worlds', 'quote_turns_per_period',
                                          'quiescence_ticks')} | {'world': world, 'tools': CFG['llm']['tools'],
                                                                   'draws': CFG['llm']['draws'],
                                                                   'model': CFG['llm']['model']})
    if key not in _PRICING:
        _PRICING[key] = _price_cells(world)
    return json.loads(json.dumps(_PRICING[key]))


def _price_cells(world):
    snap = _snapshot()
    used = sorted({cell_setting(c) for c in cells()})
    profiles = {st: setting_profile(st) for st in used}
    bes = {st: _pricing_backend(st) for st in used}
    cell_settings = {c: cell_setting(c) for c in cells()}
    per_call = {c: _render_bound(c, bes[cell_settings[c]], snap, profiles[cell_settings[c]]['max_tokens'], world)
                for c in cells()}
    return cell_settings, profiles, per_call


def _run_bounds(world):
    w = CFG['worlds'][world]
    traders = len(w['values']) + len(w['costs'])
    budget, infra = CFG['llm']['trader_budget_paid'], CFG['llm']['infra_retries']
    return traders * budget, budget, infra                  # successful calls a run: the per-trader budget binds


def pilot_plan(blocks, periods=None, code_sha256=None, sets=1):
    """The planning pilot's plan and its worst case (X15), every cell priced at its own setting (E2-5; X23 @security
    condition 1). `code_sha256`: the code identity's hash when the caller has just recomputed it (require_pilot_exp2
    has), else it is recomputed here. The plan records the hashes of the files that enforce the gate and bound the
    spend (`_paid_pilot.gate_sources`, the configuration among them), so a change to any of them, or to any setting,
    changes the plan's hash."""
    PP = _pilot_controls()
    bl = sorted({int(b) for b in blocks})
    if not bl or bl[0] < 1:
        raise ValueError('blocks must be positive integers')
    periods = periods or CFG['periods_per_run']
    if not (isinstance(sets, int) and not isinstance(sets, bool) and 1 <= sets <= len(bl)):
        raise ValueError(f'sets must be an integer from 1 to the number of blocks ({len(bl)}), not {sets!r}')
    if len(resume_pauses()) != PILOT_RETRIES:
        raise ValueError(f'llm.resume.pauses_s must give one pause for each of the {PILOT_RETRIES} resumes')
    cell_settings, profiles, per_call = _cell_pricing(PILOT_WORLD)
    calls_per_run, budget, infra = _run_bounds(PILOT_WORLD)
    attempts_per_run = calls_per_run * (1 + infra) * (1 + PILOT_RETRIES)
    runs = len(bl) * len(cells())
    body = dict(item=PILOT_ITEM, namespace='pilot', config_sha256=_sha_file(CONFIG_PATH),
                code_sha256=code_sha256 or ID._canon_sha(compose_identity()), gate_sources=PP.gate_sources(),
                draft=CFG.get('draft'),
                pending_decisions=CFG.get('pending_decisions'), world=PILOT_WORLD, blocks=bl,
                seeds={str(b): block_seed(b, 'pilot') for b in bl}, cells=cells(), required_arms=required_arms(),
                periods=periods, cell_settings=cell_settings, profiles=profiles, trader_budget=budget,
                infra_retries=infra, retries=PILOT_RETRIES, per_call_worst_case_usd=per_call,
                calls_per_run=calls_per_run, attempts_per_run=attempts_per_run, llm_runs=runs,
                sets=sets, set_blocks=pilot_sets(bl, sets), resume_pauses_s=resume_pauses())
    # The cap the approval must cover is the no-retry bound, as for the X22 pilot (the operator, 2026-11-20): every
    # successful call at its cell's worst case. Failed attempts are still reserved in the ledger as they happen, so the
    # approved cap stays a hard stop. The bound counting every retry and resume (C6) is computed and printed beside it.
    per_block = sum(per_call.values())
    return dict(body, total_worst_case_usd=per_block * calls_per_run * len(bl),
                worst_case_with_retries_usd=per_block * attempts_per_run * len(bl), plan_sha256=PP.plan_sha256(body))


def pilot_sets(blocks, sets):
    """The planning pilot's blocks in `sets` parallel sets (X29, adopted; the operator's scheduling, X28),
    interleaved in plan order (ten blocks in two sets: 1, 3, 5, 7, 9 and 2, 4, 6, 8, 10), so the blocks open close to
    X19's plan order and a truncation leaves close to a plan-order prefix (@agent-computation-expert)."""
    bl = sorted(blocks)
    return [bl[j::sets] for j in range(sets)]


def verify_pilot(scope):
    """Called by identity.require_pilot_exp2 on every client build: the plan recomputed now must hash to the scope's,
    and the X15 approval must pass the shared gate (byte-identical on origin/main; item X15; the operator's go; the
    PI's D26; a cap within PILOT_CAP_CEILING_USD and above the plan's worst case; the @security live-spend row naming
    this plan's sha256; no HALT on X15)."""
    return _verify_scope(scope, pilot_plan, 'the planning pilot', PILOT_ITEM, PILOT_APPROVAL, PILOT_CAP_CEILING_USD)


def _verify_scope(scope, plan_fn, who, item, approval, ceiling, check=None):
    """What verify_pilot and verify_probe share: the plan recomputed now (`plan_fn(**args)`) must hash to the scope's,
    then `check(plan)` if given, then the item's approval must pass the shared gate (`_paid_pilot.check_approval`)."""
    PP = _pilot_controls()
    p = plan_fn(**scope['args'], code_sha256=scope.get('code_sha256_now'))
    if p['plan_sha256'] != scope['plan']['plan_sha256']:
        raise RuntimeError(f'{who} refuses: the plan recomputed now differs from the scope\'s')
    if check is not None:
        check(p)
    try:
        a = PP.check_approval(p, item=item, approval=pathlib.Path(approval), cap_ceiling=ceiling,
                              worktree_root=pathlib.Path(FRAMEWORK_CHECKOUT))
    except SystemExit as e:                                   # the shared gate's refusal, as the production layer's
        raise RuntimeError(str(e)) from None
    return dict(plan=p, approval=a)


# ------------------------------------------------------------------------------------------------ the operator's pause
# E2-15 (the operator, 27 Nov 2026: "a pause mechanism that can be triggered in the case that we need to change
# networks"; design: tmp/by-week/2026-W48/exp2-operator-pause/). The control input is a file named PAUSE in the run's
# own journals folder, made by scripts/operator/exp2-pause.sh and removed by scripts/operator/exp2-resume.sh. While it
# exists, every worker that wants a new attempt waits at the top of the gate's `before_request`, before its
# reservation, holding none; the scheduler opens no new block and starts no queued run; the calls already out finish
# and their receipts are journaled as usual. A pause only delays calls: it never skips, repeats or changes one, and
# adds no failed attempt, no resume and no provider stop. A full stop still wakes every waiting worker at once (the
# gate's `stopped_event`), and the worker then raises Halted as before. The gate writes PAUSE.status (JSON) beside the
# file; `in_flight` 0 there means no call is out and none can be sent: the run is quiescent.
PAUSE_FILE = 'PAUSE'
PAUSE_STATUS = 'PAUSE.status'
PAUSE_POLL_S = 1.0                       # how often a waiting worker, the scheduler and the watcher look for the file


PAUSE_DRIFT_FLAG_H = 2.0                 # the default when llm.pause names none (the PI, D5-06)
PAUSE_PI_WORD_H = 24.0                   # the default when llm.pause names none (the PI, D5-06)
PAUSE_KEYS = ('exclude_from_drain_deadline', 'drift_flag_after_hours', 'pi_word_after_hours', 'note')


def _positive_hours(raw, key, default):
    v = raw.get(key, default)
    if not (isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and 0 < v < float('inf')):
        raise ValueError(f'llm.pause.{key} must be a positive number of hours, not {v!r}')
    return float(v)


def pause_settings(require_all=False):
    """`llm.pause` (E2-15; the PI, D5-04..D5-08, 28 Nov 2026):
      * `exclude_from_drain_deadline` (a bool; default false when absent: paused time counts against the drain's
        deadline, as all wall time did before E2-15). The configuration sets it true (the PI, D5-04);
      * `drift_flag_after_hours` (default 2): a pause longer than this is flagged as it ends (D5-06); the drift
        analysis derives what it affected from the calls' send times and pauses.jsonl;
      * `pi_word_after_hours` (default 24): exp2-resume.sh refuses to lift a pause longer than this without the PI's
        word (D5-06). The runner reports both in PAUSE.status, so the resume script reads the run's own values.
    The drift flag must come before the PI's word. A malformed value, or a key outside these and `note`, is refused.
    `require_all` (the confirmatory plan's readiness): a block that leaves out any of the three is refused, so the
    registered run never rests on a default."""
    raw = (CFG.get('llm') or {}).get('pause')
    raw = {} if raw is None else raw
    if not isinstance(raw, dict):
        raise ValueError(f'llm.pause must be an object, not {raw!r}')
    extra = sorted(set(raw) - set(PAUSE_KEYS))
    if extra:
        raise ValueError(f'llm.pause has unknown keys {extra}')
    missing = [k for k in PAUSE_KEYS[:3] if k not in raw]
    if require_all and missing:
        raise ValueError(f'llm.pause must name {", ".join(missing)} (the confirmatory runs use no default)')
    v = raw.get('exclude_from_drain_deadline', False)
    if not isinstance(v, bool):
        raise ValueError(f'llm.pause.exclude_from_drain_deadline must be true or false, not {v!r}')
    drift = _positive_hours(raw, 'drift_flag_after_hours', PAUSE_DRIFT_FLAG_H)
    word = _positive_hours(raw, 'pi_word_after_hours', PAUSE_PI_WORD_H)
    if not drift < word:
        raise ValueError(f'llm.pause.drift_flag_after_hours ({drift:g}) must be less than pi_word_after_hours '
                         f'({word:g})')
    return {'exclude_from_drain_deadline': v, 'drift_flag_after_hours': drift, 'pi_word_after_hours': word}


PAUSE_REASONS = ('network-change', 'infrastructure')    # exp2-pause.sh's closed list (abm F5; the PI, D5-05)
PAUSE_RECORDS = 'pauses.jsonl'           # the runner's durable record of every pause, resume and stop (abm F4)
PAUSE_READ_CAP = 4096                    # bytes of PAUSE's content read (abm F5)
PAUSE_NOTE_SETTLE_POLLS = 2              # an incomplete read unchanged this many polls is settled as 'unknown'


def _pause_note(path):
    """PAUSE's content (exp2-pause.sh writes {"reason", "t", "pid"}; exp2-resume.sh may add its overrides), read
    without following a symlink and capped at PAUSE_READ_CAP bytes. Fails toward pausing: content that is missing,
    unreadable, not a JSON object, or names a reason outside PAUSE_REASONS gives reason 'unknown'. `complete` is False
    when the read may be of a file still being written (empty, or not valid JSON): the caller reads it again before it
    records the reason (#544 CI: a PAUSE read between its creation and its write)."""
    out = {'reason': 'unknown', 'complete': True}
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
        try:
            raw = os.read(fd, PAUSE_READ_CAP)
        finally:
            os.close(fd)
    except OSError:
        return out                                            # a symlink, a folder, gone: nothing more will come
    try:
        d = json.loads(raw.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        out['complete'] = False
        return out
    if not isinstance(d, dict):
        return out
    if d.get('reason') in PAUSE_REASONS:
        out['reason'] = d['reason']
    for k in ('t', 'pid'):
        if isinstance(d.get(k), (int, float)) and not isinstance(d.get(k), bool):
            out[k] = d[k]
    if d.get('resume_accept_drift') is True:                  # the operator's override (the PI has ruled)
        out['resume_accept_drift'] = True
        if isinstance(d.get('drift'), str):
            out['drift'] = d['drift'][:2000]
    if d.get('resume_pi_ruled') is True:                      # the operator's override of a long pause (D5-06)
        out['resume_pi_ruled'] = True
    return out


def _snapshot_of(slug):
    """The pinned model's frozen endpoint snapshot that this checkout's backend uses, and its sha256 (None, None when
    it cannot be found): exp2-resume.sh compares its own checkout's against it."""
    try:
        from augment.backends import openrouter as OR
        p = OR.SNAPSHOT_DIR / (slug.replace('/', '__') + '.endpoints.json')
        return str(p), _sha_file(str(p))
    except Exception:                                         # noqa: BLE001  (reported as unknown, never a stop)
        return None, None


class OperatorPause:
    """The operator's pause for one runner invocation over the journals folder `jd` (E2-15), shared by every gate of
    that invocation (the pilot's parallel sets included). It holds the paused condition, which is orthogonal to the
    runner's state (running, draining, halted), the exact count of calls in flight, the workers waiting, and every
    pause interval with its wall times and reason. It takes only its own lock, never a gate's (a gate may hold its own
    lock when it asks this one).
      * `poll()`: looks for PAUSE (any directory entry of that name, so a stray symlink pauses rather than runs) and
        returns whether the run is paused; a change is recorded and PAUSE.status rewritten. PAUSE's content gives the
        reason (`_pause_note`; 'unknown' when it gives none).
      * `admit()`: under the lock, if not paused, counts one call in flight and returns True; else False. The check and
        the count are one step, so once the pause is seen no call is admitted until it is lifted.
      * `release()`: one call's receipt is journaled (or its attempt ended without a call): the count goes down.
      * `note_stop(why)`: a full stop while paused (the gate calls it), recorded once per pause.
      * `start()` / `close()`: a watcher thread that polls every `poll_s` and keeps PAUSE.status fresh while paused,
        even when no worker is at the gate (a run in a resume's pause, the scheduler idle); `close` joins it, records
        a stop if the runner ends while paused, and writes the final status (`runner: ended`).
    Every pause, resume and stop during a pause is appended at once, flushed and synced, to `pauses.jsonl` in the
    journals folder (`{"kind", "wall", "reason", ...}`; a resume also carries `seconds`, the pause's length, and
    `drift_flag`, true when that length exceeded `llm.pause.drift_flag_after_hours`: the PI, D5-06), beside the
    summary's intervals, which carry the same `drift_flag`. PAUSE.status (written through a fresh temporary file and
    os.replace) carries the pinned model's `slug` and its snapshot (`snapshot`, `snapshot_sha256`), which exp2-resume.sh
    checks before it lifts the pause, and the run's own `drift_flag_after_hours` and `pi_word_after_hours`, which it
    reads for the PI's-word check."""

    def __init__(self, jd, poll_s=None, slug=None):
        self.dir = str(jd)
        self.flag = os.path.join(self.dir, PAUSE_FILE)
        self.status_path = os.path.join(self.dir, PAUSE_STATUS)
        self.records_path = os.path.join(self.dir, PAUSE_RECORDS)
        self.poll_s = PAUSE_POLL_S if poll_s is None else float(poll_s)
        self.slug = slug or CFG['llm']['model']['slug']
        self.snapshot, self.snapshot_sha256 = _snapshot_of(self.slug)
        ps = pause_settings()                                 # the run's own thresholds (the PI, D5-06)
        self.drift_flag_after_hours, self.pi_word_after_hours = ps['drift_flag_after_hours'], ps['pi_word_after_hours']
        self.lock = threading.Lock()
        self.paused = False
        self.since = None
        self.in_flight = 0
        self.waiting = 0
        self.intervals = []                 # {'paused', 'resumed', 'seconds', 'reason'[, 'stopped', ...]}
        self.ended = False
        self.status_errors = 0
        self.record_errors = 0
        self._note_key = None               # PAUSE's (mtime_ns, size) when its content was last read complete
        self._pending = None                # (key, first seen) of an incomplete read, re-read on every poll
        self._written = None                # the last status written: (paused, in_flight, waiting, ended), wall
        self._halt = threading.Event()
        self._thread = None

    # -- the durable record (abm F4)
    def _record_locked(self, rec):
        line = json.dumps(dict(rec), sort_keys=True) + '\n'
        try:
            fd = os.open(self.records_path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, 'O_NOFOLLOW', 0),
                         0o644)
            try:
                os.write(fd, line.encode())
                os.fsync(fd)
            finally:
                os.close(fd)
        except OSError:
            self.record_errors += 1         # counted in the summary; never a stop (the pause itself still holds)

    def _settle_reason_locked(self, iv, reason):
        """Record the pause's reason once (its pause record, with the pause's own start time)."""
        if 'reason' not in iv:
            iv['reason'] = reason
            self._record_locked({'kind': 'pause', 'wall': iv['paused'], 'reason': reason})

    def _read_note_locked(self, iv, now):
        """Read PAUSE's content when it changed. The pause holds from the moment PAUSE exists; only the reason waits
        for a complete read: an empty or unparseable read is read again on the next poll, and becomes 'unknown' only
        once it has stayed unchanged for PAUSE_NOTE_SETTLE_POLLS polls (or when the pause ends or stops first)."""
        try:
            st = os.lstat(self.flag)
        except OSError:
            return
        key = (st.st_mtime_ns, st.st_size)
        if key == self._note_key:
            return
        note = _pause_note(self.flag)
        if not note['complete']:
            if self._pending is None or self._pending[0] != key:
                self._pending = (key, now)
                return
            if now - self._pending[1] < PAUSE_NOTE_SETTLE_POLLS * self.poll_s:
                return
        self._pending = None
        self._note_key = key
        self._settle_reason_locked(iv, note['reason'])
        if note.get('resume_accept_drift'):
            iv['resume_accept_drift'] = True
            if 'drift' in note:
                iv['drift'] = note['drift']
        if note.get('resume_pi_ruled'):
            iv['resume_pi_ruled'] = True

    # -- the condition
    def _poll_locked(self):
        on = os.path.lexists(self.flag)
        now = time.time()
        if on and not self.paused:
            self.paused, self.since = True, now
            iv = {'paused': now, 'resumed': None, 'seconds': None}
            self._note_key = self._pending = None
            self.intervals.append(iv)
            self._read_note_locked(iv, now)                   # the reason, once a read of PAUSE is complete
        elif on:
            self._read_note_locked(self.intervals[-1], now)
        elif self.paused:
            iv = self.intervals[-1]
            self._settle_reason_locked(iv, 'unknown')         # the pause ended before a complete read
            iv['resumed'], iv['seconds'] = now, now - iv['paused']
            iv['drift_flag'] = iv['seconds'] > self.drift_flag_after_hours * 3600.0   # the PI, D5-06
            iv['pi_word_needed'] = iv['seconds'] > self.pi_word_after_hours * 3600.0
            self.paused, self.since = False, None
            rec = {'kind': 'resume', 'wall': now, 'reason': iv['reason'], 'seconds': iv['seconds'],
                   'drift_flag': iv['drift_flag'], 'pi_word_needed': iv['pi_word_needed']}
            for k in ('resume_accept_drift', 'resume_pi_ruled'):
                if iv.get(k):
                    rec[k] = True
            self._record_locked(rec)
        self._status_locked()
        return self.paused

    def poll(self):
        with self.lock:
            return self._poll_locked()

    def admit(self):
        with self.lock:
            if self._poll_locked():
                return False
            self.in_flight += 1
            return True

    def release(self):
        with self.lock:
            if self.in_flight <= 0:
                raise RuntimeError('the operator pause released a call it never admitted')
            self.in_flight -= 1
            self._status_locked()

    def wait_begin(self):
        with self.lock:
            self.waiting += 1
            self._status_locked()
            return self.since

    def wait_end(self):
        with self.lock:
            self.waiting -= 1
            self._status_locked()

    def note_stop(self, why):
        """A full stop (or the runner's end) while paused: recorded once per pause, in its interval and pauses.jsonl."""
        with self.lock:
            if not self.paused or self.intervals[-1].get('stopped'):
                return
            iv = self.intervals[-1]
            self._settle_reason_locked(iv, 'unknown')         # stopped before a complete read
            iv['stopped'] = str(why)
            self._record_locked({'kind': 'stop', 'wall': time.time(), 'reason': iv['reason'], 'why': str(why)})

    def drift_of(self, began, ended):
        """The pauses that a run waiting at the gate from `began` to `ended` waited across (every resumed interval that
        overlaps it): (whether any is drift-flagged, the longest one's seconds). (False, None) when none overlaps."""
        with self.lock:
            hit = [iv for iv in self.intervals if iv['resumed'] is not None
                   and iv['paused'] <= ended and iv['resumed'] >= began]
        if not hit:
            return False, None
        return any(iv.get('drift_flag') for iv in hit), max(iv['seconds'] for iv in hit)

    def paused_seconds(self, since):
        """The paused wall time from `since` to now (every interval's overlap, the open one to now)."""
        now = time.time()
        with self.lock:
            return sum(max(0.0, min(iv['resumed'] or now, now) - max(iv['paused'], since)) for iv in self.intervals)

    def departures(self):
        """The pauses that departed from the PI's rulings, for the summary: a reason that is 'unknown' (D5-05: PAUSE gave
        none from the closed list), and a resume of a pause longer than pi_word_after_hours with no RESUME_PI_RULED
        recorded (D5-06; for instance PAUSE removed by hand rather than by exp2-resume.sh)."""
        out = []
        with self.lock:
            for i, iv in enumerate(self.intervals):
                if iv.get('reason', 'unknown') == 'unknown':
                    out.append({'pause': i, 'paused': iv['paused'], 'departure': 'unknown reason', 'rule': 'D5-05'})
                if iv.get('pi_word_needed') and not iv.get('resume_pi_ruled'):
                    out.append({'pause': i, 'paused': iv['paused'], 'seconds': iv['seconds'],
                                'departure': "resumed without the PI's word", 'rule': 'D5-06'})
        return out

    def records(self):
        """Every pause interval of this invocation, wall times in seconds since the epoch; `resumed` None for one the
        runner ended in."""
        with self.lock:
            return [dict(iv) for iv in self.intervals]

    # -- PAUSE.status (@security F2: a fresh temporary file, then os.replace)
    def _status_locked(self, force=False):
        key = (self.paused, self.in_flight, self.waiting, self.ended)
        now = time.time()
        if not force and self._written is not None:
            last, at = self._written
            if last == key and now - at < self.poll_s / 2:
                return
            if not self.paused and last == key:
                return                      # nothing changed and no pause to keep fresh
        if self._written is None and not self.paused and not force:
            return                          # never paused: no status file at all
        body = {'paused': self.paused, 'paused_since': self.since, 'in_flight': self.in_flight,
                'waiting': self.waiting, 'quiescent': self.in_flight == 0,
                'runner': 'ended' if self.ended else 'running', 'updated': now, 'pid': os.getpid(),
                'pauses': len(self.intervals),
                'reason': self.intervals[-1].get('reason', 'pending') if self.paused else None,
                'slug': self.slug, 'snapshot': self.snapshot, 'snapshot_sha256': self.snapshot_sha256,
                'drift_flag_after_hours': self.drift_flag_after_hours, 'pi_word_after_hours': self.pi_word_after_hours}
        import tempfile
        tmp = None
        try:
            fd, tmp = tempfile.mkstemp(prefix='.PAUSE.status.', dir=self.dir)
            with os.fdopen(fd, 'w') as f:
                f.write(json.dumps(body, sort_keys=True) + '\n')
            os.replace(tmp, self.status_path)
            tmp = None
        except OSError:
            self.status_errors += 1         # never a stop: without a status the operator waits (fail safe)
            return
        finally:
            if tmp is not None:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
        self._written = (key, now)

    # -- the watcher
    def start(self):
        def watch():
            while not self._halt.wait(self.poll_s):
                self.poll()
        self.poll()
        self._thread = threading.Thread(target=watch, name='exp2-operator-pause', daemon=True)
        self._thread.start()
        return self

    def close(self):
        self._halt.set()
        if self._thread is not None:
            self._thread.join(timeout=10 * self.poll_s + 5)
        self.note_stop('the runner ended while paused')
        with self.lock:
            self.ended = True
            if self._written is not None or self.paused:
                self._status_locked(force=True)


def _gate_paused(gate):
    """Whether the operator's pause holds the gate's runner (E2-15); False for a gate without one."""
    fn = getattr(gate, 'paused', None)
    return bool(fn()) if fn is not None else False


# ------------------------------------------------------------------------------------------------ the gates
BREACH_POLICIES = ('stop', 'retry')


def breach_policy():
    """`llm.breach_policy.mode` (D5-19, the operator's proposal of 30 Nov 2026, approved by the PI on 1 Dec 2026 with his
    threshold, breach_halt): 'stop' (absent: X19 and
    X26 as registered; a breach stops its run, drains and halts) or 'retry' (a reasoning-off reply that carries
    reasoning is a failed attempt: its receipt is kept as evidence, counted per cell, and the decider retries the
    call under the infrastructure retries; when they run out the run takes the provider-stop path, STOPPING_RULES
    ['breach_retry']). Anything else is refused (fail-closed)."""
    mode = ((CFG['llm'].get('breach_policy') or {}).get('mode')) or 'stop'
    if mode not in BREACH_POLICIES:
        raise ValueError(f'llm.breach_policy.mode must be one of {BREACH_POLICIES}, not {mode!r}')
    return mode


def breach_halt():
    """D5-19 as the PI approved it (1 Dec 2026): under 'retry', a cell whose breaches reach `halt_min` and exceed
    `halt_share` of its receipts (replies and errors) stops the run as X19 and X26 have it (drain, then halt until the PI rules), so retrying
    never hides a provider that switched reasoning on. Returns (halt_share, halt_min); both are required under 'retry'
    and refused when missing or malformed (fail-closed). None under 'stop'."""
    if breach_policy() != 'retry':
        return None
    bp = CFG['llm'].get('breach_policy') or {}
    share, low = bp.get('halt_share'), bp.get('halt_min')
    if not (isinstance(share, (int, float)) and not isinstance(share, bool) and 0 < share < 1):
        raise ValueError(f'llm.breach_policy.halt_share must be a share in (0, 1) under retry, not {share!r}')
    if not (isinstance(low, int) and not isinstance(low, bool) and low >= 1):
        raise ValueError(f'llm.breach_policy.halt_min must be a whole number of breaches, at least 1, not {low!r}')
    return float(share), low


class _CellGate:
    """What the planning pilot's and the confirmatory runner's gates share (E2-5, E2-12, E2-13; X23 @security
    conditions 1-2; E2-12 conditions 2 and 9; E2-13 S1-S10 and D1-D9). The decider calls the gate before every attempt
    and after every receipt, on the production path, possibly from several worker threads:
      * pricing per cell: each request is priced with its calling cell's setting (its own request builder and
        max_tokens), and the client's max_tokens must be that setting's; an unknown cell is refused first;
      * the reasoning verdict per cell (X18): `reasoning_check()` takes no arguments; the decider asks it just after
        `before_request`, in the same thread, so the current run is thread-local; unset, the check is on (fail closed);
        on a resume the cell is the journal's own start record's, never the caller's;
      * who served: every reply's provider and model must be `llm.model`'s;
      * the runner's state, under one lock: 'running', 'draining' or 'halted' (D1). A reasoning breach writes a halt
        record into its own run's journal and stops that run. In the confirmatory runs (`drain_on_breach`) the first
        breach drains: no new block opens (`open_block`), the open blocks finish, then `finish_drain` halts; a breach in
        a second run, the drain's deadline, a provider change, a cost above its reservation or the cap is a full stop.
        In the pilot any breach is a full stop (D4). The first reason of each run is kept, every breach is listed, and
        the final cause is the first full stop's (D7, S3);
      * the operator's pause (E2-15), orthogonal to that state: `pause` (an OperatorPause, set by pilot_run and
        confirmatory_run; None elsewhere, where nothing changes). While PAUSE exists, `before_request` waits at its top,
        before the reservation, holding none, and writes a pause line and a resume line into the waiting run's journal
        (`{'j': 'pause', 'kind': 'pause' | 'resume' | 'stop', ...}`, which journal_state and replay ignore); a full stop
        wakes it at once, and it raises Halted. Each admitted attempt is counted in flight until its receipt is
        journaled (`after_receipt`, `after_error`), or until its attempt ends without a call (a cap, a stop, an error in
        the gate); a count a raised exception left is cleared at the run's next attempt or its end (`run_ended`).
        `open_block` refuses while paused. With `llm.pause.exclude_from_drain_deadline` true (the configuration's, the
        PI, D5-04), the paused time since a drain began extends its deadline (false when absent: wall time). A resume
        line carries `drift_flag` and `pause_s` (D5-06), a convenience only: the drift analysis derives what a pause
        affected from the calls' send times and pauses.jsonl, and a run that did not wait at the gate has no mark.
    Subclasses supply the ledger: `_reserve(run, rid, usd)` (None at the cap) and `_settle(req, recv)`."""
    drain_on_breach = False

    def __init__(self):
        mdl = CFG['llm']['model']
        self.pin, self.slug, self.served = mdl['pin'], mdl['slug'], mdl['served_provider']
        self.snap = _snapshot()
        used = sorted({cell_setting(c) for c in cells()})
        self.bes = {st: _pricing_backend(st) for st in used}
        self.max_tokens = {st: settings()[st]['max_tokens'] for st in used}
        self.capped = False
        self.lock = threading.RLock()
        self.group = None                                     # the pilot's parallel sets' stop group (X29), if any
        self.state = 'running'
        self.final = None                                     # the cause of the full stop (or of the drain's halt)
        self.breached, self.breaches, self.reasons = set(), [], {}
        # D5-19: 'stop' (X26 as registered) or 'retry'; retry governs the confirmatory runner only (@security, 30 Nov
        # 2026): the pilot's and the probe's gates keep 'any breach is a full stop' (D4)
        mode = breach_policy()
        self.breach_mode = mode if self.drain_on_breach else 'stop'
        self.breach_halt = breach_halt() if self.breach_mode == 'retry' else None
        self.cell_calls, self.cell_breaches = {}, {}           # D5-19: receipts and breach receipts per cell, this invocation
        self.breach_retries = {}                              # D5-19: run key -> retried breach receipts
        self.drain_deadline = None
        self.drain_started = None                             # when the drain began (E2-15: paused time since then)
        self.pause = None                                     # the operator's pause (E2-15), set by the entry points
        self.active = 0                                       # runs submitted and not yet ended (the scheduler's)
        self.stopped_event = threading.Event()                # set when the runner stops: ends a resume's pause
        self._tl = threading.local()
        self._manifest = None                                 # the uniformity manifest, loaded once

    # -- the runner's state
    @property
    def state(self):
        """'running', 'draining' or 'halted'; 'halted' too once the stop group of the pilot's sets has stopped (read
        without any gate's lock, so two sets stopping at once cannot deadlock)."""
        g = self.group
        if g is not None and g.final is not None:
            return 'halted'
        return self._state

    @state.setter
    def state(self, v):
        self._state = v

    @property
    def final(self):
        g = self.group
        if self._final is None and g is not None and g.final is not None:
            return f'another set stopped: {g.final}'
        return self._final

    @final.setter
    def final(self, v):
        self._final = v

    @property
    def halted(self):
        """The cause, once the runner is stopped (a full stop, or a drain finished); else None."""
        return self.final if self.state == 'halted' else None

    def full_stop(self, why, own_set=False):
        """Stop every run: the first full stop's cause is kept (D7). With the pilot's parallel sets (X29) the stop
        reaches every set through their stop group, except a reasoning breach (`own_set`), since the PI has adopted X29
        (`llm.concurrency.x29_adopted` true); with it false every stop stops every set (@security 3; X19)."""
        with self.lock:
            if self._state != 'halted' and self._final is None:
                self._final = why
            self._state = 'halted'
            self.stopped_event.set()
        if self.pause is not None:
            self.pause.note_stop(why)                         # E2-15: a stop during a pause is recorded (abm F4)
        g = self.group
        if g is not None and not (own_set and g.breach_per_set):
            g.stop(why)

    def check_deadline(self, waiting=False):
        """A drain past its time limit while a run of an open block is still running or waiting is a full stop (D5).
        Checked before every call, as each run ends (`run_ended`), and by the scheduler whenever it wakes (at the limit
        at the latest, `deadline_left`; `waiting`: arms still queued), so a drain whose last calls are already out when
        the limit passes is still a full stop (the PI's review, 24 Nov, finding 2), and one whose runs all ended before
        it is not (@abm-methodology-expert, its note on item 2)."""
        with self.lock:
            limit = self._drain_limit()
            if self.state == 'draining' and limit is not None and time.time() > limit \
                    and (self.active > 0 or waiting):
                self.full_stop('the drain passed its deadline')

    def _drain_limit(self):
        """The drain's deadline as it stands now: `drain_deadline`, plus the operator's paused time since the drain
        began when `llm.pause.exclude_from_drain_deadline` is true (E2-15; the PI, D5-04; false when absent)."""
        if self.drain_deadline is None:
            return None
        if self.pause is None or not pause_settings()['exclude_from_drain_deadline']:
            return self.drain_deadline
        return self.drain_deadline + self.pause.paused_seconds(self.drain_started or self.drain_deadline)

    def run_started(self):
        with self.lock:
            self.active += 1

    def run_ended(self):
        """Called in a run's own worker as it ends: a run ending past the drain's limit is a full stop; returns whether
        the runner was stopped by then (a block with such a run was in flight at the full stop: the PI's finding 5)."""
        self._release_call()                                  # E2-15: a count a raised exception left behind
        with self.lock:
            self.check_deadline()
            self.active -= 1
            return _gate_stopped(self)

    def deadline_left(self):
        """Seconds until the drain's limit, while draining under one; else None."""
        with self.lock:
            limit = self._drain_limit()
            if self.state == 'draining' and limit is not None:
                return limit - time.time()
            return None

    def finish_drain(self):
        with self.lock:
            if self.state == 'draining':
                self.final = self.final or f'drained after {self.breaches[0]}'
                self.state = 'halted'
                self.stopped_event.set()

    def open_block(self, fn):
        """Run `fn` (write a block's schedule) only while running and not paused (E2-15), under the state's lock (D2);
        else None."""
        with self.lock:
            if self.state != 'running' or self.capped or self.paused():
                return None
            return fn()

    # -- the operator's pause (E2-15)
    def paused(self):
        """Whether the operator's pause holds this runner (PAUSE exists in its journals folder)."""
        return self.pause is not None and self.pause.poll()

    def wait_while_paused(self, waiting=False):
        """The scheduler's wait while paused with nothing in flight: returns once the pause is lifted or the runner
        stops; the drain's deadline is checked on every poll (`waiting`: arms still queued)."""
        while self.pause is not None and not _gate_stopped(self) and self.pause.poll():
            self.check_deadline(waiting=waiting)
            self.stopped_event.wait(self.pause.poll_s)

    def _release_call(self):
        if getattr(self._tl, 'in_flight', False):
            self._tl.in_flight = False
            self.pause.release()

    def _journal_pause(self, run, rec):
        j = getattr(getattr(run, 'decider', None), 'journal', None)
        if j is not None:
            j.write(dict({'j': 'pause'}, **rec))

    def _hold(self, run, rid):
        """The top of `before_request` (E2-15): wait while paused, holding no reservation; then count the attempt in
        flight. True when admitted; False when the runner stopped during the wait (the caller then refuses)."""
        ctl = self.pause
        if ctl is None:
            return True
        self._release_call()
        began = None
        try:
            while True:
                if _gate_stopped(self):
                    return False
                if ctl.admit():
                    self._tl.in_flight = True
                    return True
                if began is None:
                    since = ctl.wait_begin()
                    began = time.time()
                    self._journal_pause(run, {'kind': 'pause', 'rid': rid, 'wall': began, 'paused_since': since})
                self.stopped_event.wait(ctl.poll_s)
        finally:
            if began is not None:
                ctl.wait_end()
                now = time.time()
                kind = 'resume' if getattr(self._tl, 'in_flight', False) else 'stop'
                rec = {'kind': kind, 'rid': rid, 'wall': now, 'waited_s': now - began}
                if kind == 'resume':                          # a convenience mark (D5-06); pauses.jsonl decides
                    rec['drift_flag'], rec['pause_s'] = ctl.drift_of(began, now)
                self._journal_pause(run, rec)

    # -- the cell of a call
    @staticmethod
    def _label(run):
        return (getattr(run, 'run_info', None) or {}).get('cell')

    @staticmethod
    def _key(run):
        info = getattr(run, 'run_info', None) or {}
        return f"b{info.get('block')}/{info.get('cell')}"

    @property
    def _run(self):
        return getattr(self._tl, 'run', None)

    @_run.setter
    def _run(self, run):
        self._tl.run = run

    def _reasoning_off(self, run):
        return under_contract(self._label(run))               # raises for an unknown cell (fail-closed)

    def reasoning_check(self):
        """The decider's contract (decider.reasoning_scope): whether the call being made is under the reasoning
        contract. With no current run in this thread the check is on (@security S5)."""
        run = self._run
        return True if run is None else self._reasoning_off(run)

    def _load_manifest(self):
        if self._manifest is None:
            from baseagent.production import conformance as CF
            self._manifest = CF.load()
        return self._manifest

    def _breach_of(self, meta):
        return DC.reasoning_breach(meta, DC.provider_reports_tokens(self._load_manifest, self.served))

    def _stop(self, run, recv, why, kind=None):
        """Stop the calling run: its halt record goes into its own journal (beside the receipt, whose meta is the
        evidence) before the raise, so its resume is refused (check_resume); then the runner's state changes."""
        from baseagent.production import llm_runner as LR
        kind = kind or DC.REASONING_BREACH
        info = getattr(run, 'run_info', None) or {}
        key = self._key(run)
        reason = (f"{'reasoning breach' if kind == DC.REASONING_BREACH else kind} (block {info.get('block')}, "
                  f"cell {info.get('cell')}, request {recv.get('rid')}): {why}")
        with self.lock:
            j = getattr(getattr(run, 'decider', None), 'journal', None)
            if j is not None:
                j.write({'j': 'halt', 'kind': kind, 'rid': recv.get('rid'), 'reason': reason, 'wall': time.time()})
            self._record_stop(key, reason, kind)
        raise (LR.ReasoningBreach if kind == DC.REASONING_BREACH else LR.Halted)(reason)

    def _record_stop(self, key, reason, kind):
        """The runner's state rule for a run's stop (under the lock): a breach is listed and, in the confirmatory runs,
        the first drains and one in a second run is a full stop; in the pilot it is a full stop; any other stop is a
        full stop."""
        with self.lock:
            self.reasons.setdefault(key, reason)
            if kind == DC.REASONING_BREACH:
                self.breaches.append(reason)
                first = key not in self.breached
                self.breached.add(key)
                if self.drain_on_breach and self.state == 'running':
                    self.state = 'draining'                   # X19/X26: only this run stops; the open blocks finish
                    hours = ((CFG['llm'].get('concurrency') or {}).get('drain_deadline_hours'))
                    self.drain_started = time.time()
                    self.drain_deadline = time.time() + 3600 * float(hours) if hours else None
                elif self.state == 'draining' and first:
                    self.full_stop(f'a second breach: {reason}')        # D3
                elif self.state != 'halted':
                    self.full_stop(reason, own_set=True)      # the pilot (D4; per set, X29 adopted)
            else:
                self.full_stop(reason)                        # a provider change, a cost above its reservation

    @staticmethod
    def _journal_cell(recs):
        start = next((r for r in recs if r.get('k') == 'start'), None)
        label = ((start or {}).get('run') or {}).get('cell')
        _cell(label)                                          # an unknown or missing cell is refused
        return label

    def check_resume(self, recs):
        """Called by journal.resume_from_journal before it writes anything: a journal holding a halt record or a
        reasoning-breach receipt is refused, and, in a cell under the contract (the journal's own start record's),
        every successful receipt (the replayed prefix and any pending reply, which the decider applies without
        after_receipt) is re-checked."""
        from baseagent.production import llm_runner as LR
        st = self._journal_stop(recs)
        if st is None:
            return
        how, kind, rid, why = st
        if how != 'recorded':                                 # the PI's review (4): a breach found only now is a breach
            run = (next((r for r in recs if r.get('k') == 'start'), None) or {}).get('run') or {}
            key = f"b{run.get('block')}/{run.get('cell')}"
            if key not in self.breached:
                self._record_stop(key, f"reasoning breach (block {run.get('block')}, cell {run.get('cell')}, request "
                                       f"{rid}), found at a resume: {why}", DC.REASONING_BREACH)
        if how == 'reply':
            raise LR.ReasoningBreach(f"the journal holds a reply that breaches the reasoning contract "
                                     f"(request {rid}): {why}")
        raise LR.ReasoningBreach(f"the journal records a halt or a reasoning breach (request {rid}): "
                                 'a stopped run is not resumed')

    def _journal_stop(self, recs):
        """A run journal's stop, from its own evidence, in journal order: ('recorded', kind, rid, reason) for a halt
        record; ('receipt', breach, rid, detail) for a reasoning-breach receipt; ('reply', breach, rid, why), in a cell
        under the contract (the journal's own start record's), for a successful reply that breaches it; else None."""
        label = self._journal_cell(recs)
        for r in recs:
            if r.get('j') == 'halt':
                return 'recorded', r.get('kind') or DC.REASONING_BREACH, r.get('rid'), r.get('reason') or ''
            if r.get('j') == 'recv' and (r.get('err') or {}).get('kind') == DC.REASONING_BREACH:
                if self.breach_mode == 'retry' and under_contract(label):
                    continue                                  # D5-19: a retried attempt, not a stop
                return 'receipt', DC.REASONING_BREACH, r.get('rid'), (r.get('err') or {}).get('detail') or ''
            if r.get('j') == 'recv' and 'err' not in r and under_contract(label):
                why = self._breach_of(r.get('meta') if isinstance(r.get('meta'), dict) else None)
                if why:
                    return 'reply', DC.REASONING_BREACH, r.get('rid'), why
        return None

    def runs_by_cell(self, jd):
        """The runs started under `jd`, by cell, over every invocation (each run's journal): the denominator of X26's
        rate (@abm-methodology-expert). An unreadable journal is counted under None."""
        from baseagent.production import journal as J
        out = {}
        for f in sorted(pathlib.Path(jd).glob('block-*/*.jsonl')):
            try:
                cell = self._journal_cell(J.scan_journal(str(f))[0])
            except Exception:                                 # noqa: BLE001  @security (1): never lose the summary
                cell = None
            out[cell] = out.get(cell, 0) + 1
        return out

    def breach_retries_by_cell(self, jd):
        """D5-19: every reasoning-breach receipt under `jd`, by cell, from the journals themselves (every invocation's,
        and the runs of abandoned blocks): under 'retry' each is a retried attempt; under 'stop' each also stopped its
        run. An unreadable journal is counted under None."""
        from baseagent.production import journal as J
        out = {}
        for f in sorted(pathlib.Path(jd).glob('block-*/*.jsonl')):
            try:
                recs, _, _ = J.scan_journal(str(f))
                cell = self._journal_cell(recs)
                n = sum(1 for r in recs if r.get('j') == 'recv'
                        and (r.get('err') or {}).get('kind') == DC.REASONING_BREACH)
            except Exception:                                 # noqa: BLE001  @security (1): never lose the summary
                cell, n = None, 0
            if n:
                out[cell] = out.get(cell, 0) + n
        return out

    def halts_by_cell(self, jd):
        """Every run's stop under the journals folder `jd`, counted by cell and kind from the journals themselves (the
        PI's review, 24 Nov, finding 4): every invocation's, and the runs of blocks a full stop abandoned, so X26's
        threshold sees them all. A journal without a start record is counted under None."""
        from baseagent.production import journal as J
        out = {}
        for f in sorted(pathlib.Path(jd).glob('block-*/*.jsonl')):
            try:
                recs, _, _ = J.scan_journal(str(f))
                st = self._journal_stop(recs)
                cell = self._journal_cell(recs)
            except Exception:                                 # noqa: BLE001  @security (1): never lose the summary
                st, cell = ('recorded', 'unreadable', None, ''), None
            if st is not None:
                kinds = out.setdefault(cell, {})
                kinds[st[1]] = kinds.get(st[1], 0) + 1
        return out

    def _setting_of(self, run):
        label = self._label(run)
        st = cell_setting(label)                              # an unknown cell is refused before any pricing
        live = DC._live(getattr(getattr(run, 'decider', None), 'client', None))
        prof = getattr(live, 'profile', None)
        if not isinstance(prof, dict) or prof.get('max_tokens') != self.max_tokens[st]:
            raise ValueError(f"cell {label}: the client's max_tokens {(prof or {}).get('max_tokens')!r} is not its "
                             f"setting {st!r}'s {self.max_tokens[st]}")
        return st

    def before_request(self, run, rid, text):
        """The gate before every attempt: the operator's pause first (E2-15: `_hold`), then the runner's state, the
        cell's pricing and the reservation (`_admitted`)."""
        from baseagent.production import llm_runner as LR
        if not self._hold(run, rid):
            if self.state == 'halted':
                raise LR.Halted(f'the runner is stopped: {self.final}')
            return None                                       # the cap was hit during the wait (S2)
        try:
            got = self._admitted(run, rid, text)
        except BaseException:
            self._release_call()                              # no call is made: it is not in flight
            raise
        if got is None:
            self._release_call()
        return got

    def _admitted(self, run, rid, text):
        from baseagent.production import llm_runner as LR
        self.check_deadline(waiting=True)                     # D5: the calling run is work in flight
        with self.lock:
            if self.state == 'halted':
                raise LR.Halted(f'the runner is stopped: {self.final}')
            if self._key(run) in self.breached:
                raise LR.ReasoningBreach(f'run {self._key(run)} breached; it makes no further call')
        self._begin_attempt()                                 # @security (4): nothing outlives its attempt
        if self.capped:
            return None                                       # every call after a cap hit is refused (S2)
        st = self._setting_of(run)
        self._run = run
        from baseagent.production import spend as SP
        wc = SP.worst_case(self.snap, self.pin, self.bes[st]._request(text), self.max_tokens[st])
        got = self._reserve(run, rid, wc)
        if got is None:
            return None                                       # this call hit the cap: a budget stop, as before
        with self.lock:                                       # @security (3): a peer's stop during the reservation
            if self.state == 'halted':
                self._begin_attempt()
                raise LR.Halted(f'the runner is stopped: {self.final}')
        return got

    def _begin_attempt(self):
        self._settle_halt = None

    def settle(self, run, req, recv):
        return self._settle(req, recv)

    def after_error(self, run, recv):
        """A reasoning-breach receipt (the mediated client's verdict, its meta kept) stops its run, in any cell
        (fail-closed); a settlement halt is a full stop. The receipt is already on disk, so the call is no longer in
        flight (E2-15). Other errors are the decider's retries, as before."""
        self._release_call()
        self._count_call(run)
        self._halt_if_settlement(run, recv)
        if (recv.get('err') or {}).get('kind') == DC.REASONING_BREACH:
            if self.breach_mode == 'retry' and self._reasoning_off(run):
                with self.lock:                               # D5-19: a failed attempt, counted; the decider retries
                    key, cell = self._key(run), self._label(run)
                    self.breach_retries[key] = self.breach_retries.get(key, 0) + 1
                    b = self.cell_breaches[cell] = self.cell_breaches.get(cell, 0) + 1
                    n = self.cell_calls.get(cell, 0)
                    share, low = self.breach_halt
                    over = b >= low and b > share * n
                if not over:
                    return None
                self._stop(run, recv, f"{(recv.get('err') or {}).get('detail')}; cell {cell}'s breaches, {b} of its "
                                      f"{n} calls this invocation, reach {low} and exceed {share:.2%} (D5-19)")
            self._stop(run, recv, (recv.get('err') or {}).get('detail'))
        return None

    def _count_call(self, run):
        """D5-19: one more receipt (a reply or an error) for the run's cell, the denominator of the halt share."""
        with self.lock:
            cell = self._label(run)
            self.cell_calls[cell] = self.cell_calls.get(cell, 0) + 1

    def after_receipt(self, run, recv):
        self._release_call()                                  # E2-15: the receipt is on disk; the call is not in flight
        self._count_call(run)
        self._halt_if_settlement(run, recv)
        meta = recv.get('meta') if isinstance(recv.get('meta'), dict) else None
        m = meta or {}
        if m.get('provider') != self.served or m.get('model') != self.slug:
            self._stop(run, recv, f"served by {m.get('provider')!r} / {m.get('model')!r}, not {self.served} / "
                                  f"{self.slug}", kind='served')
        if self._reasoning_off(run):
            why = self._breach_of(meta)
            if why:
                self._stop(run, recv, why)

    @property
    def _settle_halt(self):
        return getattr(self._tl, 'settle_halt', None)       # per run, in its own thread (S1)

    @_settle_halt.setter
    def _settle_halt(self, why):
        self._tl.settle_halt = why

    def _halt_if_settlement(self, run, recv):
        if self._settle_halt:
            why, self._settle_halt = self._settle_halt, None
            self._stop(run, recv, why, kind='cost-above-reservation')


class StopGroup:
    """The stop shared by the planning pilot's parallel sets (X29): `stop` records the first cause and sets every
    gate's stop event. It never takes a gate's lock; each gate reads `final` without a lock (`_CellGate.state`)."""

    def __init__(self, gates, breach_per_set):
        self.gates, self.breach_per_set = list(gates), bool(breach_per_set)
        self.lock = threading.Lock()
        self.final = None

    def stop(self, why):
        with self.lock:
            if self.final is None:
                self.final = why
        for g in self.gates:
            g.stopped_event.set()


class PilotGate(_CellGate):
    """The planning pilot's spend gate (C5, C6): each attempt reserves its cell's K2 worst case in X15's fixed ledger
    (refused, as a budget stop, when the approved cap would be passed), settles at the reported cost (else at the
    reservation), and every reply's provider and model must be the pinned ones. `budget` (E2-14) and the names below
    let the X27 probe's gate (experiments/exp2/throughput_probe.py) be this gate on its own ledger."""
    RESERVE_KEY, LEDGER_KEY, CAP_STOP = 'pilot_reserve', 'pilot_ledger', 'the pilot\'s approved cap'

    def __init__(self, plan, cap, budget=None):
        super().__init__()
        self.PP = PP = _pilot_controls()
        self.budget = budget or PP.Budget(cap, PP.ledger_path(PILOT_LEDGER_DIR))   # one Budget for every set (@security 2)
        self.cell_settings = plan['cell_settings']

    def _reserve(self, run, rid, wc):
        info = getattr(run, 'run_info', None) or {}
        try:
            lid = self.budget.reserve(wc, f"b{info.get('block')}/{info.get('cell')}/r{rid}")
        except self.PP.Refused:
            self.capped = True
            self.full_stop(self.CAP_STOP)                     # S2: every later call is refused
            return None                                       # the cap: the decider stops the run as a budget stop
        return {self.RESERVE_KEY: wc, self.LEDGER_KEY: lid}

    def _settle(self, req, recv):
        if self.LEDGER_KEY in req:
            from baseagent.production import spend as SP
            cost, wc = (recv.get('meta') or {}).get('cost'), req[self.RESERVE_KEY]
            self.budget.settle(req[self.LEDGER_KEY], cost, wc)
            usd = SP.settled_cost(cost, wc)
            if usd > wc + SP.CAP_SLACK:                       # the PI's review (3): a full stop, as in the confirmatory runs
                self._settle_halt = (f'HALT: reported cost ${usd:.6f} is above its reservation ${wc:.6f} '
                                     f"(request {req[self.LEDGER_KEY]})")
        return {}


def _no_scope_open(who):
    """@security (X27 review, recommendation 5): the pilot's and the probe's scopes are mutually exclusive; neither
    opens while any scope is set."""
    open_ = [n for n, s in (('PILOT_SCOPE', PILOT_SCOPE), ('CONFIRMATORY_SCOPE', CONFIRMATORY_SCOPE),
                            ('PROBE_SCOPE', PROBE_SCOPE)) if s is not None]
    if open_:
        raise RuntimeError(f'{who} refuses to open its scope while {open_[0]} is set')


@contextlib.contextmanager
def pilot_scope(p, periods):
    """PILOT_SCOPE for the length of the block: it only selects identity.require_pilot_exp2, which re-verifies."""
    global PILOT_SCOPE
    _no_scope_open('the planning pilot')
    PILOT_SCOPE = dict(plan=p, args=dict(blocks=p['blocks'], periods=periods, sets=p.get('sets', 1)))
    try:
        yield PILOT_SCOPE
    finally:
        PILOT_SCOPE = None


class InsufficientCreditsError(RuntimeError):
    """HTTP 402 / OpenRouter account credits exhausted (reported as its own error, not BackendError)."""


def _wrap_402_client(cl):
    """Report OpenRouter HTTP 402 as InsufficientCreditsError rather than generic BackendError (PI Plan 6 Cond. 3)."""
    be = getattr(cl, 'backend', None)
    orig = getattr(be, 'answer', None)
    if orig is None:
        return cl

    def _answer(prompt, **kw):
        try:
            return orig(prompt, **kw)
        except Exception as exc:
            s = str(exc)
            if 'HTTP 402' in s or 'API error 402' in s or 'Insufficient credits' in s:
                raise InsufficientCreditsError(s) from None
            raise

    be.answer = _answer
    return cl


def _llm_cell_factory(plan, key, permit=None):
    """The client of each LLM cell, from its own profile (the hashed configuration's; never from run_info), which
    must be the plan's."""
    from baseagent.production import llm_runner as LR

    def for_label(label):
        prof = cell_profile(label)
        if prof != plan['profiles'][plan['cell_settings'][label]]:
            raise RuntimeError(f'cell {label}: its profile differs from the plan\'s')
        return _wrap_402_client(LR.client_for(prof, key=key, permit=permit).for_run())
    return for_label


def concurrency_bounds():
    """`llm.concurrency` (E2-13): the configuration's upper bounds on workers and blocks in flight."""
    c = CFG['llm'].get('concurrency') or {}
    return int(c.get('max_workers') or 1), int(c.get('max_blocks_in_flight') or 1)


def check_concurrency(workers, blocks_in_flight):
    mw, mb = concurrency_bounds()
    for name, v, cap in (('workers', workers, mw), ('blocks_in_flight', blocks_in_flight, mb)):
        if not (isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= cap):
            raise ValueError(f'{name} must be an integer from 1 to {cap} (llm.concurrency), not {v!r}')


def comparison_blocks(complete):
    """For each pair of families, the blocks complete in both (X17; the PI's B (a): each family's own contrasts use
    its own complete blocks; a contrast across families uses the blocks complete in every family it touches, so in
    the two it compares, never all of them: @abm-methodology-expert). Keyed '<family> | <family>', names sorted."""
    fams = sorted(complete)
    return {f'{a} | {b}': sorted(set(complete[a]) & set(complete[b])) for i, a in enumerate(fams) for b in fams[i + 1:]}


def _earlier_summaries(jd, plan_sha256):
    """The earlier invocations' summaries of the same plan under `jd` (summaries.jsonl), oldest first; an unreadable
    line is skipped."""
    path = pathlib.Path(jd) / 'summaries.jsonl'
    out = []
    if path.is_file():
        for ln in path.read_text().splitlines():
            try:
                rec = json.loads(ln)
            except ValueError:
                continue
            if isinstance(rec, dict) and rec.get('plan_sha256') == plan_sha256:
                out.append(rec)
    return out


def _write_summary(jd, summary):
    """`summary.json` (this invocation's) and one line appended to `summaries.jsonl`, so an earlier invocation's stop and
    breaches stay on record (the PI's review, 24 Nov, finding 4)."""
    jd = pathlib.Path(jd)
    with open(jd / 'summary.json', 'w') as f:
        f.write(json.dumps(summary, indent=1) + '\n')
    with open(jd / 'summaries.jsonl', 'a') as f:
        f.write(json.dumps(dict(summary, written=time.time()), sort_keys=True) + '\n')


def _family_complete(results, status, namespace):
    """Each family's complete blocks, among the closed ones only: a block abandoned at a full stop counts for no family
    (X19 as amended)."""
    fin = {(b, lab): ({'seed': r.get('seed'), 'run_info': r.get('run_info')} if r is not None else None)
           for b, runs in results.items() if status.get(b) == 'closed' for lab, r in runs.items()}
    return {f: complete_blocks(fin, namespace=namespace, family=f) for f in families()}


def _pilot_summary(p, gates, ran, todo, skipped, jd, workers, blocks_in_flight, stops):
    """X15's summary: each LLM cell's efficiency per closed block, its mean and variance (the PI's review (3): a block
    abandoned at a full stop counts for none; its runs are reported apart), the blocks' statuses, the stop and every
    run's stop by cell."""
    import statistics
    results = {(b, label): res for b, runs in ran['results'].items() for label, res in runs.items()}

    def eff(b, cell):
        r = results.get((b, cell))
        return r.get('efficiency_mean') if r is not None else None
    # every closed block of the plan, this invocation's and earlier ones' (@abm-methodology-expert, item 3), from the
    # summaries kept beside the journals; a block abandoned at a full stop counts for none
    closed = {c: {} for c in cells()}
    for prev in _earlier_summaries(jd, p['plan_sha256']):
        for c, by_block in (prev.get('closed_efficiency') or {}).items():
            if c in closed:
                closed[c].update({str(b): v for b, v in by_block.items() if int(b) in skipped})
    for c in cells():
        closed[c].update({str(b): eff(b, c) for b in todo if ran['status'].get(b) == 'closed'
                          and eff(b, c) is not None})
    out = {}
    for cell in cells():
        effs = [closed[cell][str(b)] for b in p['blocks'] if str(b) in closed[cell]]
        apart = [eff(b, cell) for b in todo if ran['status'].get(b) == 'abandoned' and eff(b, cell) is not None]
        both = effs + apart
        out[cell] = dict(setting=p['cell_settings'][cell], family=cell_family(cell), runs=len(effs), efficiency=effs,
                         mean=(statistics.fmean(effs) if effs else None),
                         variance=(statistics.variance(effs) if len(effs) > 1 else None),
                         abandoned_runs=len(apart), abandoned_efficiency=apart,
                         variance_with_abandoned=(statistics.variance(both) if len(both) > 1 else None))
    complete = _family_complete(ran['results'], ran['status'], 'pilot')
    gate = gates[0]
    return dict(item=PILOT_ITEM, plan_sha256=p['plan_sha256'], blocks=p['blocks'], skipped=skipped,
                capped=any(g.capped for g in gates), journals=jd, cells=out, workers=workers,
                blocks_in_flight=blocks_in_flight, sets=len(gates), set_blocks=p.get('set_blocks'),
                set_stopped=list(stops), status=ran['status'], failures=ran['failures'],
                stopped=next((x for x in stops if x), None), breaches=[b for g in gates for b in g.breaches],
                halts_by_cell=gate.halts_by_cell(jd), runs_by_cell=gate.runs_by_cell(jd), complete=complete,
                breach_mode=gate.breach_mode, breach_retries_by_cell=gate.breach_retries_by_cell(jd),
                comparison_blocks=comparison_blocks(complete), closed_efficiency=closed)


def pilot_run(p, key, journal_dir=None, workers=1, blocks_in_flight=1):
    """X15's entry point (C2), for the plan `p` (pilot_plan): the gate first (identity.require_pilot_exp2, again on
    every client build), then the plan's blocks in the pilot namespace. A budget stop at the cap ends the pilot.
    With `p['sets']` > 1 (X29, adopted), the blocks run as that many parallel sets (`pilot_sets`), each with its
    own gate; a breach stops only its own set, and any other full stop stops every set (StopGroup, X19 as X29 has it);
    every set reserves in the one ledger against the one approved cap.
    `workers` and `blocks_in_flight` are each set's; their totals stay within `llm.concurrency`.
    Returns each LLM cell's efficiency per block, its mean and variance, and writes the same summary to
    `<journals>/summary.json` (the journals are under the main checkout's `tmp/exp2-planning-pilot/journals/<sha12>/`).
    Each block's folder is written once, so an interrupted pilot is not rerun on the same blocks: send its folder.
    The operator's pause (E2-15): a PAUSE file in that journals folder holds every set (one OperatorPause for all of
    them) until it is removed; `scripts/operator/exp2-pause.sh <journals>` makes it and waits until PAUSE.status shows
    nothing in flight, `scripts/operator/exp2-resume.sh <journals>` checks the provider's public endpoint list and then
    removes it. The summary's `pauses` lists every pause with its wall times."""
    from concurrent.futures import ThreadPoolExecutor
    from augment.script import RENDERER_VERSION
    PP = _pilot_controls()
    sets = p.get('sets', 1)
    check_concurrency(workers, blocks_in_flight)
    check_concurrency(workers * sets, blocks_in_flight * sets)       # the totals, over every set
    periods = p['periods'] if p['periods'] != CFG['periods_per_run'] else None
    with pilot_scope(p, periods):
        rec = ID.require_pilot_exp2(sys.modules[__name__])
        cap = rec['approval']['spend_cap_usd']
        conf_w = ((CFG['llm'].get('concurrency') or {}).get('confirmatory') or {}).get('workers')
        if isinstance(conf_w, int) and workers * sets != conf_w:   # X27: the pilot runs at the confirmatory level
            raise ValueError(f'the pilot runs at the frozen level: workers x sets must be {conf_w}, not '
                             f'{workers * sets}')
        budget = PP.Budget(cap, PP.ledger_path(PILOT_LEDGER_DIR))
        gates = [PilotGate(p, cap, budget=budget) for _ in range(sets)]   # one Budget and cap; a gate per set
        if sets > 1:
            group = StopGroup(gates, (CFG['llm'].get('concurrency') or {}).get('x29_adopted') is True)
            for g in gates:
                g.group = group
        jd = journal_dir or os.path.join(str(PP.common_root()), 'tmp', PILOT_LEDGER_DIR, 'journals',
                                         p['plan_sha256'][:12])
        os.makedirs(jd, exist_ok=True)
        prior = _prior_stop(jd)                               # the PI's review (3): halts until the PI rules
        if prior is not None and rec['approval'].get('resume_after_stop') != prior['sha256']:
            raise RuntimeError(f"the planning pilot refuses: a previous invocation stopped ({prior['why']}); it "
                               "resumes only when the approval records the PI's ruling (resume_after_stop = "
                               f"{prior['sha256']})")
        todo = [b for b in p['blocks'] if not os.path.exists(os.path.join(jd, f'block-{b}'))]
        skipped = [b for b in p['blocks'] if b not in todo]
        groups = [[b for b in g if b in todo] for g in (p.get('set_blocks') or [p['blocks']])]
        extra = dict(plan_sha256=p['plan_sha256'], code_sha256=p['code_sha256'], draft=p['draft'],
                     pending_decisions=p['pending_decisions'], commit=PP.head_commit(pathlib.Path(FRAMEWORK_CHECKOUT)),
                     python=sys.version.split()[0], renderer=RENDERER_VERSION, workers=workers,
                     blocks_in_flight=blocks_in_flight, sets=sets)
        factory = _llm_cell_factory(p, key)
        parts = [dict(results={}, status={}, failures={}) for _ in gates]
        stops, errs = [None] * len(gates), [None] * len(gates)
        pause_settings()                                      # E2-15: a malformed llm.pause is refused before a call
        hold = OperatorPause(jd)                              # one pause for every set (E2-15)
        for g in gates:
            g.pause = hold

        def one(i):
            try:
                parts[i] = run_blocks(groups[i], factory, jd, namespace='pilot', periods=periods, world=PILOT_WORLD,
                                      gate=gates[i], run_extra=dict(extra, set=i + 1), retries=PILOT_RETRIES,
                                      workers=workers, blocks_in_flight=blocks_in_flight)
                stops[i] = gates[i].final
            except BaseException as e:                     # @security (2): a fault or an interrupt is a recorded stop
                stops[i] = gates[i].final or f'{type(e).__name__}: {e}'
                errs[i] = e
                parts[i] = getattr(e, 'run_blocks_result', parts[i])
        def stop_all(e):
            for i, g in enumerate(gates):
                g.full_stop(f'the pilot stopped: {type(e).__name__}')
                stops[i] = stops[i] or g.final
        hold.start()
        try:
            if len(gates) == 1:
                one(0)
            else:
                from concurrent.futures import wait as _wait
                with ThreadPoolExecutor(max_workers=len(gates)) as sp:   # each set's pool joins inside (S6)
                    futs = [sp.submit(one, i) for i in range(len(gates))]
                    try:
                        while not all(f.done() for f in futs):
                            _wait(futs, timeout=0.5)       # short waits, so an interrupt is seen within half a second
                    except BaseException as e:             # @security (1): every set stops before the join
                        stop_all(e)
                        raise
        except BaseException as e:                         # an interrupt of the caller stops every set
            stop_all(e)
            raise
        finally:
            hold.close()
            ran = dict(results={}, status={}, failures={})
            for part in parts:
                for k in ran:
                    ran[k].update(part[k])
            summary = _pilot_summary(p, gates, ran, todo, skipped, jd, workers, blocks_in_flight, stops)
            summary['pauses'] = hold.records()                # E2-15: every pause and resume, with wall times
            summary['pause_record_errors'] = hold.record_errors + hold.status_errors
            summary['pause_departures'] = hold.departures()     # E2-15: D5-05 and D5-06 departures
            _write_summary(jd, summary)                    # the operator's copy (stdout is a terminal)
        first = next((e for e in errs if e is not None), None)
        if first is not None:
            raise first
    return summary


# ------------------------------------------------------------------------------------------------ the confirmatory runner
# E2-12 (DESIGN-E2-12.md, draft 2; @security CONDITIONAL PASS, e2-12-confirmatory-runner-design-2026-11-23, conditions
# 1-11; @abm-methodology-expert B1-B2, M1-M3; @adversarial A1-A6):
#   * `confirmatory_plan`: two hashes. `shape_sha256` covers the design (cells, families, settings with their profiles,
#     caps and worst cases; blocks, seeds and schedules; periods, world, retries, the trader budget, the rule arms; the
#     stopping and breach rules; the gate's sources and the registration spec): F's diff-gate check 2 compares it.
#     `plan_sha256` adds the configuration's hash, the code identity, the commit and the wheel: B10's approval names it;
#   * `confirmatory_run`: sets CONFIRMATORY_SCOPE, whose effect is that llm_runner.require_verified calls
#     identity.require_confirmatory_exp2 (require_paid_exp2 unchanged, then `verify_confirmatory`) on every client
#     build, and runs the plan's blocks through `ConfirmatoryGate`: each attempt reserves its cell's worst case in the
#     item's fixed ledger (`spend.RunLedger`, per-run caps per setting and the plan's total), which arms the one-shot
#     permit the client's transport consumes;
#   * a cap hit abandons the current block (never resumed) and stops the runner; a breach or a served-provider or
#     settlement halt stops it; a later invocation of the same plan runs only the blocks whose folders do not exist.
CONFIRMATORY_ITEM = 'EXP2'
CONFIRMATORY_DIR = 'exp2-confirmatory'
CONFIRMATORY_RETRIES = 3                 # resumes of a run stopped by the provider, each after its pause (X17; the PI, D3-07)
CONFIRMATORY_WORLD = 'symmetric'
REGISTRATION_SPEC = os.path.join(ROOT, 'registration', 'REGISTRATION_SPEC_DRAFT.md')
STOPPING_RULES = {
    'provider_stop': ('resumed on the same seed from its journal, never rerun, at most CONFIRMATORY_RETRIES times, each '
                      'after its pause (llm.resume.pauses_s), within the drain\'s limit; then the run is lost, its block '
                      'leaves only the families that need it, and losses are reported by cell and cause (X17; the PI, '
                      'D3-07)'),
    'fault': ('a fault (an error that is not a stop) is a full stop: every block in flight counts for no family '
              '(the PI, D3-09; registered beside the X19 quote, which stays as it is)'),
    'x19': ("Blocks open in plan order, and each block's schedule is written before its first run. Up to B blocks are "
            "in flight and up to W runs at a time, the values fixed at the freeze. Within a run, calls go one after "
            "another. A run's position is its place in the queue. Drift is modelled on each run's start time, and that "
            "analysis is exploratory. A block is in flight from the writing of its schedule until none of its runs is "
            "running or waiting. A breach (X26) stops only the breached run: no new block opens, the blocks in flight "
            "finish with every call still checked, and the experiment then halts until the PI rules. A breach in a "
            "second run before that halt is a full stop, as are a drain that reaches its time limit, a provider change, "
            "a cost above its reservation, and the cap. In the planning pilot any breach is a full stop. A full stop "
            "stops every run in flight. A block in flight at a full stop counts for no family, is reported apart, by "
            "cause, and is not rerun."),                 # X19 as amended, final (the PI, 24 Nov 2026, evening)
    'breach': 'the breached run is never rerun; its block leaves that cell\'s family only (X26)',
    'breach_retry': ('in the confirmatory runs, under llm.breach_policy.mode "retry" (D5-19, the PI, 1 Dec 2026): a reasoning-off reply that carries '
                     'reasoning is a failed attempt, never applied: its receipt keeps the reply\'s meta as evidence and '
                     'is counted per cell (breach_retries_by_cell), and the call is retried under llm.infra_retries; '
                     'when the retries run out the run takes provider_stop (resumed from its journal, then lost). It '
                     'neither drains nor halts, unless the cell\'s breach receipts reach llm.breach_policy.halt_min and '
                     'exceed llm.breach_policy.halt_share of its receipts (this invocation\'s): then the run stops as '
                     '"breach" and x19 have it (the PI, D5-19, 1 Dec 2026). Under "stop" those apply as registered'),
    'completeness': ('per family: a block counts for a family when its cells, twins and controls all finished; '
                     'comparisons across families use the blocks complete in both (X17, X27)'),
    'drain_limit': ('the drain\'s time limit covers the worst-case drain of the blocks in flight: the plan is not ready '
                    'otherwise (the PI, 24 Nov 2026)'),
    'operator_pause': ('the operator may pause the runner (a PAUSE file in its journals folder; E2-15) only for an '
                       'operator-side network or infrastructure change, never in response to replies, outcomes, '
                       'breaches, retry rates or provider errors; each pause names its reason (network-change or '
                       'infrastructure; unknown when PAUSE gives none) (the PI, D5-05). No new block opens, no '
                       'queued run starts, and every run waits before its next attempt, holding no reservation, while '
                       'the calls in flight finish. A pause only delays calls: none is skipped, repeated or changed, '
                       'and it adds no failed attempt, resume or provider stop. A run in a provider-stop resume\'s '
                       'pause that an operator pause overlaps resumes after at least its pause: "each after its '
                       'pause" in provider_stop means after at least that pause. A full stop during a pause still '
                       'stops every run at once. Every pause, resume and stop during a pause is recorded with its wall '
                       'times and reason in pauses.jsonl as it happens, in the summary and in the journal of each run '
                       'that waited. A pause longer than llm.pause.drift_flag_after_hours (2 h) is flagged in '
                       'pauses.jsonl for the drift analysis, which uses each call\'s actual send time and derives the '
                       'calls, runs and blocks a pause affected from those times and pauses.jsonl, with a sensitivity '
                       'check that drops every block split by a pause; a pause longer than '
                       'llm.pause.pi_word_after_hours (24 h) is lifted only with the PI\'s word (the PI, D5-06, '
                       'D5-07); an unknown reason, and a resume of such a pause without the PI\'s word recorded, are '
                       'counted in the summary as departures. The pause is lifted only after the pinned endpoint is checked against its snapshot; a '
                       'blocking change keeps it until the PI rules (D5-08). Paused time does not count toward the '
                       'drain\'s time limit: llm.pause.exclude_from_drain_deadline is true (the PI, D5-04; recorded '
                       'in the plan as `pause`)'),
}


def _gate_files():
    from augment.backends import openrouter as OR
    from baseagent.production import spend as SP
    files = {'spend.py': SP.__file__, 'openrouter.py': OR.__file__,
             'snapshot': str(OR.SNAPSHOT_DIR / (CFG['llm']['model']['slug'].replace('/', '__') + '.endpoints.json')),
             'registration_spec': REGISTRATION_SPEC}
    return {k: _sha_file(v) for k, v in files.items()}


def _sha_obj(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def worst_case_drain_hours(workers, blocks_in_flight, cell_settings, calls_per_run):
    """The longest a drain can take (the PI, 24 Nov): every open block's LLM runs at their worst case, shared among
    the workers, plus the longest single run (the PI's review, 24 Nov, finding 1). Runs go to workers as they come
    free, and no worker is idle while a run waits, so the run that ends last, of length p, starts by (total - p)/W and
    ends by (total - p)/W + p, which is at most total/W + the longest. Eight equal runs on three workers take three run
    lengths; this gives 3.67, where the larger of the two alone gave 2.67. Controls and rule arms make no call and are
    not counted. A run's worst case is its calls at the setting's
    `llm.concurrency.seconds_per_call_bound` (the operator's, set at the freeze from the throughput probe: the worst
    observed seconds per successful call, retries and waits included), plus its resume pauses at the worst case, every
    one taken (E2-14; the PI, D3-07: the pauses must fit within the drain's limit). None while a bound is unset."""
    bounds = (CFG['llm'].get('concurrency') or {}).get('seconds_per_call_bound') or {}
    paused = sum(resume_pauses()[:CONFIRMATORY_RETRIES])
    run_s = {}
    for c, st in cell_settings.items():
        b = bounds.get(st)
        if not (isinstance(b, (int, float)) and not isinstance(b, bool) and b > 0):
            return None
        run_s[c] = calls_per_run * float(b) + paused
    return (blocks_in_flight * sum(run_s.values()) / workers + max(run_s.values())) / 3600


def confirmatory_plan(blocks, code_sha256=None):
    """The confirmatory plan (E2-12) for `blocks`, from the configuration as it is now. It is computed on a draft too
    (a dry run shows its shape), but `ready` is False, with the reasons, until every per-run cap is set, covers its
    setting's worst-case run and is within `spend_cap_usd_per_run`."""
    bl = sorted({int(b) for b in blocks})
    if not bl or bl[0] < 1:
        raise ValueError('blocks must be positive integers')
    world = CONFIRMATORY_WORLD
    cell_settings, profiles, per_call = _cell_pricing(world)
    calls_per_run, budget, infra = _run_bounds(world)
    attempts_per_run = calls_per_run * (1 + infra) * (1 + CONFIRMATORY_RETRIES)
    rows = settings()
    caps = {st: rows[st].get('cap_usd_per_run') for st in profiles}
    run_worst = {c: per_call[c] * calls_per_run for c in cells()}
    approval_cap = CFG.get('spend_cap_usd_per_run')
    reasons = []
    for c in cells():
        cap = caps[cell_settings[c]]
        if not (isinstance(cap, (int, float)) and not isinstance(cap, bool) and cap > 0):
            reasons.append(f"setting {cell_settings[c]!r}: cap_usd_per_run is not set")
        elif cap < run_worst[c]:
            reasons.append(f'cell {c}: cap ${cap:.2f} is below its worst-case run ${run_worst[c]:.2f} (abm B2)')
        elif isinstance(approval_cap, (int, float)) and cap > approval_cap:
            reasons.append(f'setting {cell_settings[c]!r}: cap ${cap:.2f} is above spend_cap_usd_per_run '
                           f'${approval_cap:.2f}')
    if not (isinstance(approval_cap, (int, float)) and not isinstance(approval_cap, bool) and approval_cap > 0):
        reasons.append('spend_cap_usd_per_run is not set')
    concurrency = CFG['llm'].get('concurrency') or {}
    conf = concurrency.get('confirmatory') or {}
    drain = None
    try:
        check_concurrency(conf.get('workers'), conf.get('blocks_in_flight'))
    except ValueError as e:                               # S8: the exact values are fixed at the freeze
        reasons.append(f'llm.concurrency.confirmatory: {e}')
    else:
        drain = worst_case_drain_hours(conf['workers'], conf['blocks_in_flight'], cell_settings, calls_per_run)
        limit = concurrency.get('drain_deadline_hours')
        if drain is None:
            reasons.append('llm.concurrency.seconds_per_call_bound is not set for every setting in use')
        elif not (isinstance(limit, (int, float)) and not isinstance(limit, bool) and limit >= drain):
            reasons.append(f'the drain\'s time limit {limit!r} h is shorter than its worst case {drain:.1f} h '
                           '(the PI, 24 Nov: long enough for the open blocks to finish)')
    if len(resume_pauses()) != CONFIRMATORY_RETRIES:
        reasons.append(f'llm.resume.pauses_s must give one pause for each of the {CONFIRMATORY_RETRIES} resumes')
    try:
        pause_settings(require_all=True)                      # E2-15: the PI's values, never a default (D5-04, D5-06)
    except ValueError as e:
        reasons.append(str(e))
    reasons = sorted(set(reasons))
    shape = dict(item=CONFIRMATORY_ITEM, namespace='confirmatory', world=world, periods=CFG['periods_per_run'],
                 blocks=bl, seeds={str(b): block_seed(b) for b in bl},
                 schedules={str(b): block_schedule(b, required_arms()) for b in bl},
                 cells={c: dict(setting=cell_settings[c], family=cell_family(c), strategy=CFG['cells'][c]['strategy'],
                                seam=CFG['cells'][c]['seam'], extras=CFG['cells'][c]['extras']) for c in cells()},
                 settings={st: rows[st] for st in profiles}, profiles=profiles, per_call_worst_case_usd=per_call,
                 required_arms=required_arms(), families={f: required_arms(f) for f in families()},
                 rule_arms=CFG['rule_arms'], trader_budget=budget, infra_retries=infra, retries=CONFIRMATORY_RETRIES,
                 calls_per_run=calls_per_run, attempts_per_run=attempts_per_run, stopping_rules=STOPPING_RULES,
                 concurrency=CFG['llm'].get('concurrency'), retry_backoff=CFG['llm'].get('retry_backoff'),
                 resume_pauses_s=resume_pauses(), pause=pause_settings(),
                 gate_sources=_gate_files())
    shape_sha = _sha_obj(shape)
    h = CFG['harness']
    binding = dict(shape_sha256=shape_sha, config_sha256=_sha_file(CONFIG_PATH),
                   code_sha256=code_sha256 or ID._canon_sha(compose_identity()), commit=h.get('commit'),
                   wheel_sha256=(h.get('wheel') or {}).get('sha256'), spend_cap_usd_per_run=approval_cap)
    llm_runs = len(bl) * len(cells())
    capped = all(isinstance(caps[cell_settings[c]], (int, float)) for c in cells())
    plan_total = sum(caps[cell_settings[c]] for c in cells()) * len(bl) if capped else None
    return dict(shape, shape=shape, binding=binding, shape_sha256=shape_sha, plan_sha256=_sha_obj(binding),
                ready=not reasons, not_ready=reasons, draft=CFG.get('draft'), worst_case_drain_hours=drain,
                pending_decisions=CFG.get('pending_decisions'), llm_runs=llm_runs,
                total_worst_case_usd=sum(run_worst.values()) * len(bl), plan_total_cap_usd=plan_total,
                caps=caps, cell_settings=cell_settings)


def verify_confirmatory(scope, rec):
    """Called by identity.require_confirmatory_exp2 on every client build, after require_paid_exp2 passed (`rec`, the
    approval record): the plan recomputed now must hash to the scope's and be ready, the approval must name its
    `plan_sha256`, and its `security_row` must be a @security PASS (or a CONDITIONAL PASS with its conditions verified)
    on origin/main naming that sha256, with no HALT on EXP2 (@security conditions 1 and 8)."""
    p = confirmatory_plan(**scope['args'], code_sha256=ID._canon_sha(compose_identity()))
    if p['plan_sha256'] != scope['plan']['plan_sha256']:
        raise RuntimeError('the confirmatory runner refuses: the plan recomputed now differs from the scope\'s')
    if not p['ready']:
        raise RuntimeError(f"the confirmatory runner refuses: the plan is not ready ({'; '.join(p['not_ready'])})")
    if rec.get('plan_sha256') != p['plan_sha256']:
        raise RuntimeError('the confirmatory runner refuses: the approval does not name this plan\'s plan_sha256')
    row = rec.get('security_row')
    if not isinstance(row, str) or not row:
        raise RuntimeError('the confirmatory runner refuses: the approval names no security_row')
    ID.check_security_row(FRAMEWORK_CHECKOUT, CONFIRMATORY_ITEM, p['plan_sha256'], row)
    return dict(rec, plan=p)


class ConfirmatoryGate(_CellGate):
    drain_on_breach = True                                    # X19/X26 (the PI, 24 Nov): a breach drains
    """The confirmatory runner's spend gate (E2-12): each attempt reserves its cell's worst case under its run's key
    (`b<block>/<cell>`) in the item's fixed ledger, against that cell's setting's per-run cap and the plan's total;
    the reservation arms the one-shot permit the client's transport consumes. A cap is a budget stop (`capped`); a
    reported cost above its reservation halts the runner after its receipt is written."""

    def __init__(self, plan, ledger_path, permit):
        super().__init__()
        from baseagent.production import spend as SP
        if not plan.get('ready'):
            raise RuntimeError('the confirmatory gate takes only a ready plan')
        self.SP, self.plan = SP, plan
        caps = {c: plan['caps'][plan['cells'][c]['setting']] for c in plan['cells']}

        def cap_for(run_key):
            cell = run_key.split('/', 1)[1] if '/' in run_key else None
            if cell not in caps:
                raise SP.Refused(f'no cap for run {run_key!r}')
            return caps[cell]
        self.ledger = SP.RunLedger(ledger_path, scope=plan['plan_sha256'][:12], plan_total=plan['plan_total_cap_usd'],
                                   cap_for=cap_for, permit=permit)

    def _reserve(self, run, rid, wc):
        info = getattr(run, 'run_info', None) or {}
        try:
            lid = self.ledger.reserve(wc, f"b{info.get('block')}/{info.get('cell')}", f'r{rid}')
        except self.SP.Refused as e:
            if str(e).startswith('STOP'):
                self.capped = True
                self.full_stop(f'cap: {e}')
                return None                                   # the cap: the decider stops the run as a budget stop
            raise
        return {'exp2_reserve': wc, 'exp2_ledger': lid}

    def _begin_attempt(self):
        super()._begin_attempt()
        self.ledger.permit.disarm()

    def _settle(self, req, recv):
        try:
            if 'exp2_ledger' in req:
                try:
                    self.ledger.settle(req['exp2_ledger'], (recv.get('meta') or {}).get('cost'), req['exp2_reserve'])
                except self.SP.Refused as e:
                    self._settle_halt = str(e)                # halted after the receipt is written (after_*)
        finally:
            self.ledger.permit.disarm()                       # S4: no permit outlives its attempt
        return {}


@contextlib.contextmanager
def confirmatory_scope(p):
    """CONFIRMATORY_SCOPE for the length of the run: it selects identity.require_confirmatory_exp2, which re-verifies
    everything on every client build."""
    global CONFIRMATORY_SCOPE
    CONFIRMATORY_SCOPE = dict(plan=p, args=dict(blocks=p['blocks']))
    try:
        yield CONFIRMATORY_SCOPE
    finally:
        CONFIRMATORY_SCOPE = None


def confirmatory_paths(p):
    """The item's fixed ledger and the plan's journals, under the main checkout of the configuration's repository
    (found from the configuration's real path, through git's common directory)."""
    from baseagent.production import spend as SP
    cfg = os.path.realpath(CONFIG_PATH)
    if not cfg.startswith(os.path.realpath(FRAMEWORK_CHECKOUT) + os.sep):
        raise RuntimeError('the configuration is not in the checkout the driver was loaded from')
    base = SP.common_root(cfg) / 'tmp' / CONFIRMATORY_DIR
    return base / 'ledger.jsonl', base / 'journals' / p['plan_sha256'][:12]


def _prior_stop(jd):
    """A previous invocation's stop under the journals folder: its summary records a stop, or a journal holds a halt
    record. Returns {'why', 'sha256'} (the sha256 of the summary, or of the halted journals' names), or None."""
    jd = pathlib.Path(jd)
    sp = jd / 'summary.json'
    if sp.is_file():
        try:
            summ = json.loads(sp.read_text())
        except ValueError:
            summ = {'stopped': 'an unreadable summary'}
        if summ.get('stopped') or summ.get('breaches') or summ.get('capped'):
            return dict(why=str(summ.get('stopped') or 'breaches recorded'), sha256=_sha_file(str(sp)))
    halted = sorted(str(f.relative_to(jd)) for f in jd.glob('block-*/*.jsonl')
                    if any('"j": "halt"' in ln or '"j":"halt"' in ln for ln in f.read_text().splitlines()))
    if halted:
        return dict(why=f'halt records in {len(halted)} journal(s)',
                    sha256=hashlib.sha256('\n'.join(halted).encode()).hexdigest())
    return None


def confirmatory_run(p, key, journal_dir=None):
    """E2-12's entry point, for the plan `p` (confirmatory_plan): the gate first (identity.require_confirmatory_exp2,
    again on every client build), then the plan's blocks in the confirmatory namespace, skipping every block whose
    folder already exists (written once). Stops at a cap hit, a breach or a halt. Writes `<journals>/summary.json`:
    each block's runs, the complete blocks per family, and `pauses`: every operator pause with its wall times. The
    operator's pause (E2-15; `STOPPING_RULES['operator_pause']`): a PAUSE file in the journals folder holds the runner
    until it is removed (scripts/operator/exp2-pause.sh and exp2-resume.sh)."""
    from augment.script import RENDERER_VERSION
    from baseagent.production import spend as SP
    results, skipped, stop = {}, [], None
    with confirmatory_scope(p):
        rec = ID.require_confirmatory_exp2(sys.modules[__name__])
        ledger, jd = confirmatory_paths(p)
        jd = pathlib.Path(journal_dir) if journal_dir else jd
        if not ledger.exists() and jd.exists() and any(jd.glob('block-*')):
            raise RuntimeError(f'the confirmatory runner refuses: journals exist under {jd} but the ledger {ledger} '
                               'is missing (@security condition 4)')
        jd.mkdir(parents=True, exist_ok=True)
        permit = SP.Permit()
        gate = ConfirmatoryGate(rec['plan'], ledger, permit)
        extra = dict(plan_sha256=p['plan_sha256'], shape_sha256=p['shape_sha256'],
                     code_sha256=p['binding']['code_sha256'], commit=p['binding']['commit'],
                     python=sys.version.split()[0], renderer=RENDERER_VERSION)
        prior = _prior_stop(jd)                               # @security (1): halts until the PI rules
        if prior is not None and rec.get('resume_after_stop') != prior['sha256']:
            raise RuntimeError(f"the confirmatory runner refuses: a previous invocation stopped ({prior['why']}); it "
                               "resumes only when the approval records the PI's ruling (resume_after_stop = "
                               f"{prior['sha256']})")
        conf = p['concurrency']['confirmatory']
        todo = []
        for b in p['blocks']:
            (skipped if (jd / f'block-{b}').exists() else todo).append(b)
        ran = dict(results={}, status={}, failures={})
        pause_settings()                                      # E2-15: a malformed llm.pause is refused before a call
        gate.pause = hold = OperatorPause(jd).start()
        try:
            ran = run_blocks(todo, _llm_cell_factory(p, key, permit=permit), str(jd), namespace='confirmatory',
                             world=p['world'], gate=gate, run_extra=dict(extra, workers=conf['workers'],
                                                                         blocks_in_flight=conf['blocks_in_flight']),
                             retries=CONFIRMATORY_RETRIES, workers=conf['workers'],
                             blocks_in_flight=conf['blocks_in_flight'], retain_traces=False)     # the pool joins inside the scope (S6)
            stop = gate.final
        except Exception as e:                                 # noqa: BLE001  (recorded, then re-raised)
            stop = gate.final or f'{type(e).__name__}: {e}'
            ran = getattr(e, 'run_blocks_result', ran)       # the blocks' statuses at the fault (D3-09)
            raise
        finally:
            hold.close()
            for b, runs in ran['results'].items():
                for label, res in runs.items():
                    results[(b, label)] = res
            complete = _family_complete(ran['results'], ran['status'], 'confirmatory')
            summary = dict(item=CONFIRMATORY_ITEM, plan_sha256=p['plan_sha256'], shape_sha256=p['shape_sha256'],
                           blocks=p['blocks'], skipped=skipped, stopped=stop, capped=gate.capped,
                           breaches=gate.breaches, state=gate.state, status=ran['status'], failures=ran['failures'],
                           halts_by_cell=gate.halts_by_cell(jd), runs_by_cell=gate.runs_by_cell(jd),
                           breach_mode=gate.breach_mode, breach_retries_by_cell=gate.breach_retries_by_cell(jd),
                           complete=complete, comparison_blocks=comparison_blocks(complete),
                           runs={f'{b}/{lab}': (r is not None) for (b, lab), r in results.items()}, journals=str(jd),
                           pauses=hold.records(), pause_record_errors=hold.record_errors + hold.status_errors,
                           pause_departures=hold.departures())
            _write_summary(jd, summary)
    return summary


def parse_blocks(text):
    """The command lines' blocks: a range (1-10) or a comma list (1,2,5)."""
    if '-' in text:
        lo, hi = (int(x) for x in text.split('-', 1))
        return list(range(lo, hi + 1))
    return [int(x) for x in text.split(',')]


def spend_read_key(env_path):
    """The simulation key from `.env` (spend.read_env_key), read only after every gate has passed."""
    from baseagent.production import spend as SP
    return SP.read_env_key(env_path)


# ------------------------------------------------------------------------------------------------ the throughput probe
# X27 (the operator, 25 Nov 2026, under X28): the probe's scope, mirroring the planning pilot's. Its plan, stages and
# gate are `experiments/exp2/throughput_probe.py`'s; here only what binds a production client to them:
#   * PROBE_SCOPE is set only by `probe_scope` (the probe's live path), for the length of its run; its only effect is
#     that llm_runner.require_verified calls identity.require_probe_exp2, which re-verifies on every client build;
#   * `verify_probe`: the plan recomputed now must hash to the scope's, and the X27 approval must pass the shared gate
#     (byte-identical on origin/main; item X27; the PI's D26; the operator's go; a cap within PROBE_CAP_CEILING_USD and
#     above the plan's worst case; the @security live-spend row naming this plan's sha256; no HALT on X27);
#   * Run refuses, while PROBE_SCOPE is set, any run that is not one of the plan's blocks on its `probe` seed, and
#     verify_probe refuses a scope whose blocks are not the recomputed plan's;
#   * the pilot's and the probe's scopes are mutually exclusive (`_no_scope_open`; @security, X27 review).
PROBE_ITEM = 'X27'
PROBE_APPROVAL = 'Projects/AgenticCapital/experiment2/approvals/X27-probe.json'   # from the repository root
PROBE_CAP_CEILING_USD = 570.0          # the operator (25 Nov 2026): the dry run's worst case $517.02 + 10%, up to $5
PROBE_SCOPE = None                    # set only by probe_scope, for the length of the probe's run


def _probe_runner():
    """The probe's runner (`experiments/exp2/throughput_probe.py`), from a checkout, as the pilot's controls are."""
    if FRAMEWORK_SOURCE != 'checkout':
        raise RuntimeError('the throughput probe runs from a checkout (EXP2_FRAMEWORK=checkout)')
    import importlib
    return importlib.import_module('experiments.exp2.throughput_probe')


def verify_probe(scope):
    """Called by identity.require_probe_exp2 on every client build (see the section's note); also refuses a scope whose
    plan's blocks are not the recomputed plan's (@security, X27 review, recommendation 5: Run checks seeds against the
    scope's blocks)."""
    runner = _probe_runner()

    def same_blocks(p):
        if p['blocks'] != scope['plan'].get('blocks'):
            raise RuntimeError('the throughput probe refuses: the scope\'s blocks are not the recomputed plan\'s')
    return _verify_scope(scope, runner.plan, 'the throughput probe', PROBE_ITEM, PROBE_APPROVAL, PROBE_CAP_CEILING_USD,
                         check=same_blocks)


@contextlib.contextmanager
def probe_scope(p):
    """PROBE_SCOPE for the length of the probe's run: it only selects identity.require_probe_exp2, which re-verifies.
    The plan's own `args` are the arguments verify_probe recomputes it from."""
    global PROBE_SCOPE
    _no_scope_open('the throughput probe')
    PROBE_SCOPE = dict(plan=p, args=dict(p['args']))
    try:
        yield PROBE_SCOPE
    finally:
        PROBE_SCOPE = None
