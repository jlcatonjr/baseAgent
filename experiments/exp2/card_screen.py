#!/usr/bin/env python3
"""X9: the Experiment 2 card screen (built 25 November 2026; NOT run by its author). REPORT-ONLY.

It is not Experiment 1's reliability screen (`llm_runner.run_screen_for_model`, A8, with its pass threshold): it screens
Experiment 2's frozen cell cards, reports per cell and gates nothing.

Scope: delivery only. It asks whether a reply lands on the card's menu; it does not test comprehension (that is X10's
battery), and it has no threshold.

What it sends: for each registered cell of the configuration (`cells`: its seam, extras and strategy), the card that
cell's trader would be shown, rendered for a fixed panel of synthetic states, to `openai/gpt-6-luna` through the
canonical `ChatBackend`, pinned to the `openai` endpoint with fallbacks off (Experiment 1's frozen core profile with
only `reasoning` and `max_tokens` changed), at the cell's OWN setting (`settings[cell.setting]`: `none` or `medium`).

The call path (recorded in the plan as `call_path`): `ChatBackend.from_profile(_paid_pilot.profile_for(setting))`,
`bind_run(RUN_SEED)`, then `answer(card.text)` under `call_identity(cell index, 0, state index)`. The driver sends the
same card text through its decider and custody client to the sealed `ChatBackend` built from
`ac_sim_exp2.setting_profile(setting)`; for the same card and setting the request body is the same, byte for byte,
except the per-call `seed`, which the call identity sets (`tests/test_exp2_card_screen.py` checks this against the
driver in a child process).

The panel: `PANEL_SIZE` (20) states per cell, half buyers and half sellers. Each half holds two fixed edge states and
eight states drawn once from `PANEL_SEED` (recorded in the plan). Both come from the configuration's price grid and the
world's band (`c_min`..`v_max`).
  * The edge states (`EDGE_BUYERS` 13 and 17, `EDGE_SELLERS` 103 and 107) give the run world's smallest ZI-C menus: a
    buyer valued 13 or 17 sees [10] or [10, 15], as the run world's buyers valued 12 and 19 do; a seller costing 103 or
    107 sees [105, 110] or [110], as its sellers costing 101 and 108 do.
  * The drawn states cover the rest of the band.
  * Every state is off the run world. A buyer's valuation is no world's value and avoids 5 mod 7, and a seller's cost
    is no world's cost and avoids 3 mod 7 (the symmetric world's residues). The plan also refuses if any panel card's
    hash equals a run card's. The run cards (`run_card_hashes`) are rendered here, from the screen's own cells, the
    configuration's worlds, grid, period facts and `llm.tools`; a test renders a real run card through the driver and
    finds it in that set, so the check is not true by construction.
ZI-C cells see the constrained menu (a buyer's prices up to its valuation, a seller's from its cost), ZI-U cells the
whole band, and the reversed seams show it in descending order. Every cell of a strategy sees the same states, so cells
compare on the same panel. The `-M` cells send the same card text as their `none` twins (same seam, extras and
strategy), at the `medium` setting: only the setting differs (`twin_of` in the summary). The cards are rendered with
the configuration's `llm.tools` and the cell's extras. Their text, and so the card hash, does not depend on
`llm.draws`; the pin records it.

The key check (the cell's `template_sha256`, from `augment.script.pins.pin_for` with the configuration's tools and
draws and the cell's extras): once the configuration's `script.pins` is non-empty (the battery freeze, EP5), the plan
refuses unless every cell has a pin and `augment.script.pins.require_pin` passes for it (the driver's own check,
`ac_sim_exp2.script_record`). Before the freeze it records the computed hashes and marks the plan `pins_frozen: false`;
such a plan can be dry-run but never run live.

What it records per call (each row tagged `source: "X9 screen"`): the cell, the state, the setting and its contract,
`template_sha256` and `card_sha256`, the reply (bounded to 256 characters; a reply that is not a string is '', as the
decider makes it), the DRIVER's verdict, the tokens, `reasoning_present`, the finish reason (`length` = the cap was
hit), the served provider and model, the cost and the time. The verdict is the driver's, in the decider's order
(`decider._SealedClient._checked`), not a second notion:
  * a reply whose metadata is an invalid response (`decider.invalid_response`, round 7) is `invalid-usage`;
  * in a cell under the reasoning contract (`reasoning-off`), a reply that breaches it (`decider.reasoning_breach`, with
    the uniformity manifest's reporting table) is `reasoning-breach`.
  In the driver neither of those reaches the card: it is neither usable nor unusable (`usable: null`,
  `reached_card: false`).
  * Every other reply reaches the card and is classified against the card's own contract by
    `augment.script.decide_via_seam`: `usable` is `decided_by == "llm"`, and the reason is the driver's ("ok",
    "off_menu", "unparseable", "empty").
The text's own classification is kept as `text_reason` for every reply, breached ones included.

A reasoning breach is RECORDED, not a stop: the card screen follows the paid pilots' rule (X22 `reasoning_pilot.py`
and X10 `comprehension_pilot.py` record `reasoning_present` and never stop on it), because the card screen measures how
often a `none` cell's replies breach; the driver's halt-on-breach (the `reasoning-off` contract's "a breach stops the
run") is a rule of the registered runs, which this card screen is not.

The summary, per cell:
  * `usable_rate` over the replies that reach the card, with a Clopper-Pearson 95% interval;
  * the unusable replies by cause, and the breached and invalid-usage replies counted separately;
  * `usable_if_breach_ignored`: the text's own classification over every reply but the invalid-usage ones;
  * for each `none` cell, the X26 evidence: the calls under the contract, `breach_by_reason`, and the one-sided 95%
    Clopper-Pearson upper bound on the breach rate;
  * the cap hits, tokens and cost; and the failed attempts by kind (their causes are in the failures file).
Per-call values stay in the calls file. Cells are also grouped by (template hash, setting). Twins differ only in
setting; a difference between them is not an estimate (20 states, one reply each).
It is a report: no pass rule, no gate, and nothing here stops on a low usable rate (a pass rule or gate is registration
content, the PI's; X6 set the precedent). It stops only where every paid runner stops: a reply served by another
provider or model, a transport error, or the cap.

Spend control: `_paid_pilot.py`'s, unchanged. Without `--live` it prints the plan, its worst case and its sha256, and
exits WITHOUT reading any key; it aborts if the worst case exceeds `SCREEN_CAP_CEILING_USD`, and never trims the plan.
With `--live`, every call reserves its worst case in X9's FIXED ledger (`<main checkout>/tmp/exp2-screen/ledger.jsonl`)
before the transport may be used. `--live` refuses unless:
  0. the cards are frozen: the configuration's `script.pins` is non-empty and every cell's computed `template_sha256`
     equals its pin (`pins_frozen: true`; X10: "freeze before any paid screen"); the dry run stays allowed before it;
  1. stdin and stdout are a terminal (an operator runs it, not an agent session);
  2. `Projects/AgenticCapital/experiment2/approvals/X9-screen.json` exists and is byte-identical to its copy on
     `origin/main` (run `git fetch` first);
  3. it names item X9, the operator's go and the PI's D26 approval (who, date, channel), a spend cap within
     `SCREEN_CAP_CEILING_USD`, and the sha256 of exactly this plan (printed by the dry run);
  4. the `@security` live-spend row it names is on `origin/main`'s log, by `security`, names X9 and this plan's sha256,
     with PASS (or CONDITIONAL PASS with its conditions verified); no HALT row on X9 is in the log (C-2).
Then it reads ONLY the simulation key from the repository-root `.env`. Run
`experiments/harness/check_snapshot_drift.py --pinned openai/gpt-6-luna` first.

The plan's hash covers the cells, their settings and pins, the panel (its seed, edge states and every prompt's hash),
the call path, the ceiling and `gate_sources()`. Those are:
  * the shared controls' sources (`_paid_pilot.gate_sources`, which include the configuration);
  * this module;
  * the driver (`ac_sim_exp2.py`), whose cell, setting, contract and card rules this module mirrors; a test checks the
    mirror against the driver;
  * the two files that decide "usable" (`augment/script/decide.py` and `baseagent/production/decider.py`).
`--live` recomputes the plan from the code it runs, so a change to any of them names another plan and refuses.

Resume: the same command again skips the calls already recorded in `tmp/exp2-screen/calls-<sha12>.jsonl`.

Usage:
  python experiments/exp2/card_screen.py           # dry run: cells, calls, worst case, plan sha256
  python experiments/exp2/card_screen.py --live    # only with the approval
"""
from __future__ import annotations

import argparse
import collections
import functools
import hashlib
import json
import math
import pathlib
import random
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from augment.backends import openrouter as OR  # noqa: E402
from augment.script import registry, render  # noqa: E402
from augment.script.decide import decide_via_seam  # noqa: E402
from augment.script.pins import PinMismatch, pin_for, require_pin  # noqa: E402
from baseagent.markets import script_seams as SS  # noqa: E402
from baseagent.markets.cda.strategies import grid_menu  # noqa: E402
from baseagent.production import decider as DC  # noqa: E402
from experiments.exp2 import _paid_pilot as PP  # noqa: E402
from experiments.harness.k2_preflight import worst_case  # noqa: E402

ITEM = "X9"
SOURCE = "X9 screen"               # the tag on every recorded row (X26 evidence names its source)
PANEL_SIZE = 20                    # states per cell (EP02's proposal): half buyers, half sellers
EDGE_BUYERS = (13, 17)             # the run world's smallest buyer menus ([10], [10, 15]), off its values
EDGE_SELLERS = (103, 107)          # the run world's smallest seller menus ([105, 110], [110]), off its costs
# Two seeds for two purposes, deliberately different: PANEL_SEED draws the panel's valuations (here, once, in the
# plan); RUN_SEED is the backend's run seed, from which each call's `seed` derives with its call identity.
PANEL_SEED = 20261125
RUN_SEED = 20261126
CALL_PATH = ("ChatBackend.from_profile(_paid_pilot.profile_for(setting)); bind_run(RUN_SEED); "
             "answer(card.text) under call_identity(cell index, 0, state index)")
# Sized from the dry run of 25 Nov 2026 (dev/main, 12 cells, 240 calls): worst case about $0.21, almost all of it the
# four `medium` cells' 4096-token cap. The ceiling bounds X9's WHOLE ledger (every X9 plan shares it, as X10's does),
# so $0.50 covers one full card screen twice over plus wording that grows before the freeze (EP3); the operator sets
# the approved cap under X28, at most this ceiling.
SCREEN_CAP_CEILING_USD = 0.5
APPROVAL = pathlib.Path("Projects/AgenticCapital/experiment2/approvals/X9-screen.json")
LEDGER_DIR = "exp2-screen"
LEDGER = None          # resolved at first use: <main checkout>/tmp/exp2-screen/ledger.jsonl
OUT_DIR = ROOT / "tmp" / "exp2-screen"
DRIVER = ROOT / "Projects" / "AgenticCapital" / "experiment2" / "sim" / "ac_sim_exp2.py"
CONTRACTS = ("reasoning-off", "explicit-effort")        # a registered cell never uses the no-key setting (X23 §7)
SCOPE = "delivery only: does the reply land on the card's menu; not comprehension (X10); no threshold"
TWINS_NOTE = ("twins send the same card text on the same panel at different settings; a difference between twins is "
              "not an estimate (20 states, one reply each)")
Refused = PP.Refused


# ---------------------------------------------------------------------------------------------- the configuration
def config() -> dict:
    return json.loads(PP.CONFIG.read_text())


def cells(cfg: dict) -> dict:
    """{label: {strategy, seam, extras, setting, contract}} for every registered cell, read as the driver reads them
    (`ac_sim_exp2.cell_setting`, `under_contract`; the driver is not imported, because importing it binds the
    production layer: a test checks this mirror against it). An unknown seam or setting, a no-key setting or an unknown
    contract is refused (fail-closed)."""
    rows = {k: v for k, v in cfg["settings"].items() if k != "note"}
    out = {}
    for label, c in cfg["cells"].items():
        SS.cda_seam(c["seam"])                                    # an unknown seam refuses (ValueError)
        s = c.get("setting")
        if s not in rows:
            raise Refused(f"ABORT: cell {label!r}: setting {s!r} is not a row of the settings table")
        contract = rows[s].get("contract")
        if contract not in CONTRACTS:
            raise Refused(f"ABORT: cell {label!r}: setting {s!r} has contract {contract!r}")
        if c.get("strategy") not in ("ZI-C", "ZI-U"):
            raise Refused(f"ABORT: cell {label!r}: strategy {c.get('strategy')!r} is not ZI-C or ZI-U")
        out[label] = dict(strategy=c["strategy"], seam=c["seam"], extras=list(c["extras"]), setting=s,
                          contract=contract)
    if not out:
        raise Refused("ABORT: the configuration registers no cells")
    return out


def twins(cs: dict) -> dict:
    """{label: [the other cells with the same seam, extras and strategy]}: they send the same card text."""
    key = {k: (c["seam"], tuple(c["extras"]), c["strategy"]) for k, c in cs.items()}
    return {k: sorted(o for o in cs if o != k and key[o] == key[k]) for k in cs}


def options(cfg: dict, cell: dict) -> dict:
    """The script options the driver renders the cell with (`ac_sim_exp2.script_record`)."""
    return {"tools": cfg["llm"]["tools"], "extras": list(cell["extras"]), "draws": cfg["llm"]["draws"]}


def template_pins(cfg: dict, cs: dict) -> tuple:
    """({label: template pin record}, frozen?). Before the freeze (`script.pins` empty) the computed pins; after it,
    every cell must be pinned and `require_pin` must pass for each (the key check), or the plan refuses."""
    frozen = dict((cfg.get("script") or {}).get("pins") or {})
    out = {}
    for label, c in sorted(cs.items()):
        spec = registry.get(c["seam"])
        if frozen:
            if label not in frozen:
                raise Refused(f"REFUSED: the configuration's script.pins has no pin for cell {label!r}")
            try:
                out[label] = require_pin(spec, options(cfg, c), frozen[label]).record()
            except PinMismatch as e:
                raise Refused(f"REFUSED: cell {label!r}: {e}") from None
        else:
            out[label] = pin_for(spec, options(cfg, c)).record()
    return out, bool(frozen)


# ---------------------------------------------------------------------------------------------- states and menus
class _State:
    """A trader as a card reads it: role, valuation, menu and the period facts (`SCRIPT_FIXTURE`: a stand-in agent)."""

    SCRIPT_FIXTURE = True

    def __init__(self, role, valuation, menu, facts) -> None:
        self.role, self.valuation, self.menu = role, valuation, menu
        self.period_facts = dict(facts)

    def cap(self, name):
        raise KeyError(name)


def _facts(cfg: dict) -> dict:
    """The period facts a run's card states (`ac_sim_exp2._render_bound`)."""
    return dict(turns=cfg["quote_turns_per_period"], quiescence=cfg["quiescence_ticks"], Q=None)


def _band(cfg: dict) -> tuple:
    bands = {(w["c_min"], w["v_max"]) for w in cfg["worlds"].values()}
    if len(bands) != 1:
        raise Refused(f"ABORT: the worlds' bands differ ({sorted(bands)}): the panel assumes one band")
    return bands.pop()


def _menu(cfg: dict, strategy: str, role: str, v: int, c_min: int, v_max: int) -> list:
    """A trader's ascending menu as `CDAMarketModel._menu` builds it (kevin_cda): grid points in its legal range."""
    lo, hi = c_min, v_max
    if strategy == "ZI-C":
        lo, hi = (c_min, v) if role == "buyer" else (v, v_max)
    g = cfg["price_grid"]
    return grid_menu(lo, hi, g["low"], g["step"])


def panel_states(cfg: dict) -> dict:
    """{"ZI-C"|"ZI-U": [(state id, role, valuation, ascending menu)]}: per strategy the fixed edge states and the drawn
    ones (PANEL_SEED), off the run world. The same valuations serve both strategies."""
    c_min, v_max = _band(cfg)
    run_values = {v for w in cfg["worlds"].values() for v in w["values"]}
    run_costs = {c for w in cfg["worlds"].values() for c in w["costs"]}
    half = PANEL_SIZE // 2
    rng = random.Random(PANEL_SEED)
    pool_b = [v for v in range(c_min, v_max + 1) if v % 7 != 5 and v not in run_values and v not in EDGE_BUYERS]
    pool_s = [c for c in range(c_min, v_max + 1) if c % 7 != 3 and c not in run_costs and c not in EDGE_SELLERS]
    buyers = sorted(EDGE_BUYERS + tuple(rng.sample(pool_b, half - len(EDGE_BUYERS))))
    sellers = sorted(EDGE_SELLERS + tuple(rng.sample(pool_s, PANEL_SIZE - half - len(EDGE_SELLERS))))
    for v in buyers:
        if v % 7 == 5 or v in run_values:
            raise Refused(f"ABORT: panel buyer {v} is on the run world")
    for c in sellers:
        if c % 7 == 3 or c in run_costs:
            raise Refused(f"ABORT: panel seller {c} is on the run world")
    out = {}
    for strat in ("ZI-C", "ZI-U"):
        rows = []
        for role, vals in (("buyer", buyers), ("seller", sellers)):
            for v in vals:
                menu = _menu(cfg, strat, role, v, c_min, v_max)
                if not menu:
                    raise Refused(f"ABORT: panel {role} {v} has an empty {strat} menu")
                rows.append((f"{strat.lower().replace('-', '')}_{role}_{v}", role, v, menu))
        out[strat] = rows
    return out


def _render(cfg: dict, cell: dict, role: str, v: int, menu: list):
    desc = SS.seam_menu_order(cell["seam"]) == "descending"
    st = _State(role, v, sorted(menu, reverse=desc), _facts(cfg))
    return render(registry.get(cell["seam"]), st, tools=cfg["llm"]["tools"], extras=tuple(cell["extras"]))


def run_card_hashes(cfg: dict) -> set:
    """Every card a registered cell's trader is shown at a decision in the configuration's worlds: each cell, each
    world's buyers and sellers with the cell's strategy's menu and the seam's order, the run's period facts and
    `llm.tools` (the inputs a card shows are the trader's role, valuation and menu, and the period facts)."""
    c_min, v_max = _band(cfg)
    out = set()
    for c in cells(cfg).values():
        for w in cfg["worlds"].values():
            for role, vals in (("buyer", w["values"]), ("seller", w["costs"])):
                for v in vals:
                    menu = _menu(cfg, c["strategy"], role, v, c_min, v_max)
                    if menu:
                        out.add(_render(cfg, c, role, v, menu).card_sha256)
    return out


@functools.lru_cache(maxsize=4)
def _cards(cfg_json: str) -> tuple:
    """Every (cell, state) card, as (label, state id, Card): rendered once per process for the same configuration."""
    cfg = json.loads(cfg_json)
    cs = cells(cfg)
    panel = panel_states(cfg)
    out = []
    for label, c in sorted(cs.items()):
        for sid, role, v, menu in panel[c["strategy"]]:
            out.append((label, sid, _render(cfg, c, role, v, menu)))
    run = run_card_hashes(cfg)
    if not run:
        raise Refused("ABORT: no run card rendered (the disjointness check would pass vacuously)")
    clash = {card.card_sha256 for _l, _s, card in out} & run
    if clash:
        raise Refused(f"ABORT: {len(clash)} panel card(s) equal a run card (the panel is not disjoint)")
    return tuple(out)


def cards(cfg: dict) -> list:
    return list(_cards(json.dumps(cfg, sort_keys=True)))


# ---------------------------------------------------------------------------------------------- the plan
def gate_sources() -> dict:
    """The shared controls' sources (`_paid_pilot.gate_sources`, the configuration included), this module, the driver
    whose rules it mirrors, and the two files that decide "usable"."""
    own = {"card_screen.py": pathlib.Path(__file__).resolve(),
           "ac_sim_exp2.py": DRIVER,
           "decide.py": pathlib.Path(sys.modules[decide_via_seam.__module__].__file__).resolve(),
           "decider.py": pathlib.Path(DC.__file__).resolve()}
    return dict(PP.gate_sources(), **{k: hashlib.sha256(f.read_bytes()).hexdigest() for k, f in own.items()})


def plan() -> dict:
    cfg = config()
    cs = cells(cfg)
    pins, frozen = template_pins(cfg, cs)
    snap = OR.load_snapshot(PP.SLUG)
    used = sorted({c["setting"] for c in cs.values()})
    bes = {s: OR.ChatBackend.from_profile(PP.profile_for(s), transport=PP.refusing_transport) for s in used}
    rows, total = [], 0.0
    for label, sid, card in cards(cfg):
        c = cs[label]
        if card.template_sha256 != pins[label]["template_sha256"]:
            raise Refused(f"REFUSED: cell {label!r}: a rendered card's template_sha256 is not the cell's pin")
        wc = worst_case(snap, PP.PIN, bes[c["setting"]]._request(card.text), PP.SETTINGS[c["setting"]]["max_tokens"])
        rows.append(dict(cell=label, state=sid, setting=c["setting"], worst_case_usd=wc,
                         template_sha256=card.template_sha256, card_sha256=card.card_sha256,
                         prompt_sha256=hashlib.sha256(card.text.encode()).hexdigest()))
        total += wc
    body = dict(item=ITEM, model=PP.SLUG, pin=PP.PIN, run_seed=RUN_SEED, panel_seed=PANEL_SEED, panel_size=PANEL_SIZE,
                edge_states=dict(buyers=list(EDGE_BUYERS), sellers=list(EDGE_SELLERS)), call_path=CALL_PATH,
                cells=cs, twins=twins(cs), settings={s: PP.SETTINGS[s] for s in used},
                params_digests={s: be.params_digest for s, be in bes.items()}, template_pins=pins, pins_frozen=frozen,
                cap_ceiling_usd=SCREEN_CAP_CEILING_USD, gate_sources=gate_sources(), rows=rows)
    return dict(body, total_worst_case_usd=total, cap_usd=SCREEN_CAP_CEILING_USD, plan_sha256=PP.plan_sha256(body))


# ---------------------------------------------------------------------------------------------- usable (the driver's)
class _Said:
    """A decision seam that returns the reply already received, so `decide_via_seam` classifies it exactly as the
    driver's seam does."""

    def __init__(self, text: str) -> None:
        self.text = text

    def ask(self, _text, _card_sha256):
        return self.text


def _manifest() -> dict:
    """The uniformity manifest as the decider reads it (`baseagent.production.conformance.load`), imported when first
    used, as `decider._SealedClient._load_manifest` imports it. Not at module import: importing `conformance` before the
    `experiments.agenticcapital_production` alias package leaves two copies of it in the process, so a test that
    patches one (`tests/test_reasoning_breach.py`) would miss the other."""
    from baseagent.production import conformance
    return conformance.load()


def _reports_tokens():
    return DC.provider_reports_tokens(_manifest, PP.SERVED_PROVIDER)


def reply_text(reply) -> str:
    """The reply as the decider passes it on: a string, or '' (`decider.Decider.decide`)."""
    return str(reply) if isinstance(reply, str) else ""


def classify(card, text: str, meta: dict, contract: str, reports_tokens=None) -> dict:
    """The driver's verdict on one reply, in the decider's order (`_SealedClient._checked`): an invalid response, then
    a breach (cells under the reasoning contract only); either stops the reply before the card (`reached_card` False,
    `usable` None). Otherwise the card's contract decides (`decide_via_seam`). `text_reason` is the text's own
    classification, whatever the metadata."""
    ch = decide_via_seam(_Said(text), card)
    invalid = DC.invalid_response(meta)
    breach = None
    if contract == "reasoning-off":
        breach = DC.reasoning_breach(meta, reports_tokens if reports_tokens is not None else _reports_tokens())
    if invalid:
        reached, usable, why = False, None, "invalid-usage"
    elif breach:
        reached, usable, why = False, None, DC.REASONING_BREACH
    else:
        reached, usable, why = True, ch.decided_by == "llm", ch.reason
    return dict(reached_card=reached, usable=usable, why=why, value=ch.value, text_reason=ch.reason, breach=breach,
                invalid=invalid)


# ---------------------------------------------------------------------------------------------- intervals
def _binom_cdf(k: int, n: int, p: float) -> float:
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


def _solve(f, target: float) -> float:
    """The p in [0, 1] where the decreasing function f(p) equals target (bisection to 1e-10)."""
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if f(mid) > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def cp_upper(k: int, n: int, alpha: float) -> float:
    """The Clopper-Pearson upper bound at level alpha (one-sided): the p with P(X <= k | p) = alpha."""
    return 1.0 if k >= n else _solve(lambda p: _binom_cdf(k, n, p), alpha)


def cp_lower(k: int, n: int, alpha: float) -> float:
    """The Clopper-Pearson lower bound at level alpha (one-sided): the p with P(X >= k | p) = alpha."""
    return 0.0 if k <= 0 else 1.0 - cp_upper(n - k, n, alpha)


def cp_interval(k: int, n: int) -> list:
    """The two-sided Clopper-Pearson 95% interval for k of n, or None for n = 0."""
    if n <= 0:
        return None
    return [round(cp_lower(k, n, 0.025), 6), round(cp_upper(k, n, 0.025), 6)]


def _rate(k: int, n: int) -> dict:
    return dict(count=k, of=n, rate=(k / n) if n else None, ci95=cp_interval(k, n))


# ---------------------------------------------------------------------------------------------- the live run
def require_frozen(p: dict) -> None:
    """A paid card screen only on frozen cards (X10: "freeze before any paid screen"): the plan must be `pins_frozen`,
    which `template_pins` sets only when `script.pins` is non-empty and every cell's computed hash equals its pin."""
    if p.get("pins_frozen") is not True:
        raise Refused("REFUSED: --live needs the frozen cards: script.pins is empty or not this plan's (run the screen "
                      "after the battery freeze, EP5)")


def check_approval(p: dict, *, git_show=PP.git_show, worktree_root=ROOT) -> dict:
    require_frozen(p)                         # before the approval and before any key (the dry run is not gated)
    return PP.check_approval(p, item=ITEM, approval=APPROVAL, cap_ceiling=SCREEN_CAP_CEILING_USD, git_show=git_show,
                             worktree_root=worktree_root)


def ledger_path() -> pathlib.Path:
    return LEDGER if LEDGER is not None else PP.ledger_path(LEDGER_DIR)


def run_live(p: dict, approval: dict, key: str, transport=None) -> dict:
    budget = PP.Budget(approval["spend_cap_usd"], ledger_path())
    guarded = PP.armed(budget, transport)
    cfg = config()
    cs = cells(cfg)
    require_frozen(p)
    pins, frozen = template_pins(cfg, cs)     # the configuration now must still pin exactly the plan's cards
    if not frozen or pins != p["template_pins"]:
        raise Refused("REFUSED: --live needs the frozen cards: the configuration's pins are not the plan's")
    by_key = {(label, sid): card for label, sid, card in cards(cfg)}
    for r in p["rows"]:                       # the cards now must be the cards the plan hashed
        card = by_key.get((r["cell"], r["state"]))
        if card is None or hashlib.sha256(card.text.encode()).hexdigest() != r["prompt_sha256"]:
            raise Refused(f"ABORT: card {r['cell']}/{r['state']} differs from the plan (rebuild the plan and approval)")
    calls_path = PP.calls_file(OUT_DIR, p["plan_sha256"])
    done = PP.recorded(calls_path, lambda r: (r["cell"], r["state"]))
    bes = {}
    for s in sorted({c["setting"] for c in cs.values()}):
        bes[s] = OR.ChatBackend.from_profile(PP.profile_for(s), key=key, transport=guarded)
        bes[s].bind_run(RUN_SEED)
    reports = _reports_tokens()
    cell_ix = {label: i for i, label in enumerate(sorted(cs))}
    state_ix = collections.defaultdict(int)
    with open(calls_path, "a") as out:
        for row in p["rows"]:
            label, sid = row["cell"], row["state"]
            si = state_ix[label]
            state_ix[label] += 1
            if (label, sid) in done:
                continue
            c, card = cs[label], by_key[(label, sid)]
            reply, m, dt = PP.attempt(budget, bes[c["setting"]], (cell_ix[label], 0, si), card.text,
                                      row["worst_case_usd"], f"{label}/{sid}", calls_path,
                                      dict(cell=label, state=sid), key)
            text = reply_text(reply)
            v = classify(card, text, m, c["contract"], reports)
            out.write(json.dumps(dict(
                source=SOURCE, cell=label, state=sid, setting=c["setting"], contract=c["contract"],
                template_sha256=card.template_sha256, card_sha256=card.card_sha256, reply=text[:256], **v,
                cap_hit=m.get("finish_reason") == "length", seconds=dt, **PP.reply_meta(m))) + "\n")
            out.flush()
    return summarize(calls_path, p)


def _cell_summary(p: dict, label: str, planned: int, rs: list) -> dict:
    c = p["cells"][label]
    reached = [r for r in rs if r.get("reached_card")]
    breached = [r for r in rs if r.get("why") == DC.REASONING_BREACH]
    invalid = [r for r in rs if r.get("why") == "invalid-usage"]
    not_invalid = [r for r in rs if r.get("why") != "invalid-usage"]
    usable = sum(r.get("usable") is True for r in reached)
    out = dict(
        setting=c["setting"], contract=c["contract"], template_sha256=p["template_pins"][label]["template_sha256"],
        twin_of=p["twins"][label], planned=planned, replies=len(rs), reached_card=len(reached), usable=usable,
        usable_rate=(usable / len(reached)) if reached else None, usable_ci95=cp_interval(usable, len(reached)),
        unusable_by_cause=dict(sorted(collections.Counter(r["why"] for r in reached if r.get("usable") is not True)
                                      .items())),
        breached=len(breached), invalid_usage=len(invalid),
        usable_if_breach_ignored=_rate(sum(r.get("text_reason") == "ok" for r in not_invalid), len(not_invalid)),
        reasoning_present=sum(bool(r.get("reasoning_present")) for r in rs),
        cap_hits=sum(bool(r.get("cap_hit")) for r in rs),
        completion_tokens=sum(r["completion_tokens"] for r in rs if isinstance(r.get("completion_tokens"), int)),
        cost_usd=sum(r["cost"] for r in rs if isinstance(r.get("cost"), (int, float))))
    if c["contract"] == "reasoning-off":       # X26: the reasoning evidence of a `none` cell
        n = len(rs)
        out["x26"] = dict(source=SOURCE, calls_under_contract=n, breaches=len(breached),
                          breach_by_reason=dict(sorted(collections.Counter(r["breach"] for r in breached).items())),
                          breach_rate_upper95_one_sided=(round(cp_upper(len(breached), n, 0.05), 6) if n else None))
    return out


def summarize(calls_path: pathlib.Path, p: dict) -> dict:
    """Per cell (and per template hash and setting): delivery rates with intervals, breaches and invalid responses
    apart, and the X26 evidence of the `none` cells. Report-only; per-call values stay in the calls file."""
    rows = [json.loads(x) for x in calls_path.read_text().splitlines() if x.strip()] if calls_path.is_file() else []
    planned = collections.Counter(r["cell"] for r in p["rows"])
    agg = {label: _cell_summary(p, label, planned[label], [r for r in rows if r["cell"] == label])
           for label in sorted(planned)}
    groups = collections.defaultdict(lambda: dict(cells=[], replies=0, reached_card=0, usable=0))
    for label, a in agg.items():
        g = groups[f"{a['template_sha256']}|{a['setting']}"]
        g["cells"].append(label)
        for k in ("replies", "reached_card", "usable"):
            g[k] += a[k]
    fails = PP.failures(calls_path, ("cell", "state", "kind", "cause"))
    validity = ("the cards are the frozen ones: every cell's template_sha256 equals its pin in script.pins"
                if p["pins_frozen"] else
                "script.pins was empty when this card screen's plan was made: these results speak for the frozen "
                "cards only if the freeze's pins equal the template_sha256 recorded per cell here")
    summary = dict(item=ITEM, screen="Experiment 2 card screen", source=SOURCE, scope=SCOPE, report_only=True,
                   plan_sha256=p["plan_sha256"], calls=calls_path.name, pins_frozen=p["pins_frozen"],
                   validity=validity, panel_seed=p["panel_seed"], call_path=p["call_path"],
                   planned_calls=len(p["rows"]), replies=len(rows), cells=agg,
                   by_template_and_setting=dict(sorted(groups.items())), twins_note=TWINS_NOTE,
                   failed_attempts=len(fails),
                   failures_by_kind=dict(sorted(collections.Counter(f["kind"] for f in fails).items())))
    return PP.write_summary(calls_path, summary)


def main(argv=None, *, transport=None, isatty=None, read_key=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--live", action="store_true")
    a = ap.parse_args(argv)
    p = plan()
    by = collections.defaultdict(lambda: [0, 0.0])
    for r in p["rows"]:
        by[r["cell"]][0] += 1
        by[r["cell"]][1] += r["worst_case_usd"]
    for label, (k, wc) in sorted(by.items()):
        c = p["cells"][label]
        print(f"{label:8} {c['seam'] + ('+' + '+'.join(c['extras']) if c['extras'] else ''):40} {c['setting']:7} "
              f"{k:4} calls  worst ${wc:.4f}  template {p['template_pins'][label]['template_sha256'][:16]}")
    print(f"Experiment 2 card screen (X9, report-only): total {len(p['rows'])} calls  "
          f"worst case ${p['total_worst_case_usd']:.4f}  (ceiling ${SCREEN_CAP_CEILING_USD:.2f})  "
          f"panel_seed {PANEL_SEED}  pins_frozen {p['pins_frozen']}")
    if not p["pins_frozen"]:
        print("Experiment 2 card screen: script.pins is empty: --live refuses until the freeze; the template hashes "
              "above must equal the freeze's pins")
    return PP.dry_run_or_live(p, cap=SCREEN_CAP_CEILING_USD, live=a.live, check_approval=check_approval,
                              run_live=run_live, env_path=ROOT / ".env", isatty=isatty, read_key=read_key,
                              transport=transport)


if __name__ == "__main__":
    raise SystemExit(main())
