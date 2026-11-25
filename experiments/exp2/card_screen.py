#!/usr/bin/env python3
"""X9: the Experiment 2 card screen (built 25 November 2026; NOT run by its author). REPORT-ONLY.

It is not Experiment 1's reliability screen (`llm_runner.run_screen_for_model`, A8, with its pass threshold): it screens
Experiment 2's frozen cell cards, reports per cell and gates nothing.

What it sends: for each registered cell of the configuration (`cells`: its seam, extras and strategy), the card that
cell's trader would be shown, rendered for a fixed panel of synthetic states, to `openai/gpt-6-luna` through the
canonical `ChatBackend`, pinned to the `openai` endpoint with fallbacks off (Experiment 1's frozen core profile with
only `reasoning` and `max_tokens` changed), at the cell's OWN setting (`settings[cell.setting]`: `none` or `medium`).

The panel: `PANEL_SIZE` (20) states per cell, half buyers and half sellers, drawn once from `PANEL_SEED` (recorded in
the plan) on the comprehension battery's grid (10..110 by 5). The states are disjoint from the run world as the
battery's are: buyers' valuations avoid 5 mod 7 and sellers' costs avoid 3 mod 7 (the symmetric world's residues), and
the plan refuses if any panel card's hash equals a run card's (`comprehension_battery.run_card_hashes`). ZI-C cells see
the constrained menu (a buyer's prices up to its valuation, a seller's from its cost); ZI-U cells the whole grid; the
reversed seams show it in descending order. Every cell of a strategy sees the same states, so cells compare on the same
panel. The `-M` cells send the same card text as their `none` twins (same seam, extras and strategy), at the `medium`
setting: only the setting differs. The cards are rendered with the configuration's `llm.tools` and the cell's extras
(their text, and so the card hash, does not depend on `llm.draws`; the pin records it).

The key check (the cell's `template_sha256`, from `augment.script.pins.pin_for` with the configuration's tools and
draws and the cell's extras): once the configuration's `script.pins` is non-empty (the battery freeze, EP5), the plan
refuses unless every cell has a pin and `augment.script.pins.require_pin` passes for it (the driver's own check,
`ac_sim_exp2.script_record`). Before the freeze it records the computed hashes and marks the plan `pins_frozen: false`:
the card screen then speaks for the frozen cards only if the freeze's pins equal the hashes recorded here.

What it records per call: the cell, the state, the setting and its contract, `template_sha256` and `card_sha256`, the
reply (bounded to 256 characters), whether the DRIVER would count it usable and why not, the tokens,
`reasoning_present`, the finish reason (`length` = the cap was hit), the served provider and model, the cost and the
time. "Usable" is the driver's, not a second notion: a reply whose metadata is an invalid response
(`decider.invalid_response`, round 7) is `invalid-usage`; in a cell under the reasoning contract (`reasoning-off`) a
reply that breaches it (`decider.reasoning_breach`, with the uniformity manifest's reporting table) is
`reasoning-breach`; anything else is classified against the card's own contract by `augment.script.decide_via_seam`, so
`usable` is `decided_by == "llm"` and the reason is the driver's ("off_menu", "unparseable", "empty"). The text's own
classification is kept as `text_reason` for every reply, breaches included.

A reasoning breach is RECORDED, not a stop: the card screen follows the paid pilots' rule (X22 `reasoning_pilot.py`
and X10 `comprehension_pilot.py` record `reasoning_present` and never stop on it), because the card screen measures how
often a `none` cell's replies breach; the driver's halt-on-breach (the `reasoning-off` contract's "a breach stops the
run") is a rule of the registered runs, which this card screen is not.

The summary, per cell: the usable rate, the unusable replies by cause, the breaches (cells under the contract), the cap
hits, tokens, cost and failed attempts. It is a report: no pass rule, no gate, and nothing here stops on a low usable
rate (a pass rule or gate is registration content, the PI's; X6 set the precedent). It stops only where every paid
runner stops: a reply served by another provider or model, a transport error, or the cap.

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

The plan's hash covers the cells, their settings and pins, the panel (seed and every prompt's hash), the ceiling and
`gate_sources()`: the shared controls' (`_paid_pilot.gate_sources`, which include the configuration), this module, the
battery it draws the grid and the run-card check from, and the two files that decide "usable"
(`augment/script/decide.py` and `baseagent/production/decider.py`). `--live` recomputes the plan from the code it
runs, so a change to any of them names another plan and refuses.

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
from baseagent.production import conformance as CF, decider as DC  # noqa: E402
from experiments.exp2 import _paid_pilot as PP  # noqa: E402
from experiments.exp2 import comprehension_battery as CB  # noqa: E402
from experiments.harness.k2_preflight import worst_case  # noqa: E402

ITEM = "X9"
PANEL_SIZE = 20                    # states per cell (EP02's proposal): half buyers, half sellers
PANEL_SEED = 20261125              # draws the panel's valuations; recorded in the plan
RUN_SEED = 20261125                # the backend's run seed (call identities derive the per-call seed)
# Sized from the dry run of 25 Nov 2026 (dev/main, 12 cells, 240 calls): worst case $0.2092, of which $0.179 is the four
# `medium` cells' 4096-token cap. The ceiling bounds X9's WHOLE ledger (every X9 plan shares it, as X10's does), so
# $0.50 covers one full card screen twice over plus wording that grows before the freeze (EP3); the operator sets the
# approved cap under X28, at most this ceiling.
SCREEN_CAP_CEILING_USD = 0.5
APPROVAL = pathlib.Path("Projects/AgenticCapital/experiment2/approvals/X9-screen.json")
LEDGER_DIR = "exp2-screen"
LEDGER = None          # resolved at first use: <main checkout>/tmp/exp2-screen/ledger.jsonl
OUT_DIR = ROOT / "tmp" / "exp2-screen"
CONTRACTS = ("reasoning-off", "explicit-effort", "no-key")
Refused = PP.Refused


# ---------------------------------------------------------------------------------------------- the configuration
def config() -> dict:
    return json.loads(PP.CONFIG.read_text())


def cells(cfg: dict) -> dict:
    """{label: {strategy, seam, extras, setting, contract}} for every registered cell, read as the driver reads them
    (`ac_sim_exp2.cell_setting`, `under_contract`): an unknown seam or setting, a no-key setting or an unknown contract
    is refused (fail-closed)."""
    rows = {k: v for k, v in cfg["settings"].items() if k != "note"}
    out = {}
    for label, c in cfg["cells"].items():
        SS.cda_seam(c["seam"])                                    # an unknown seam refuses (ValueError)
        s = c.get("setting")
        if s not in rows:
            raise Refused(f"ABORT: cell {label!r}: setting {s!r} is not a row of the settings table")
        contract = rows[s].get("contract")
        if contract not in CONTRACTS or contract == "no-key":
            raise Refused(f"ABORT: cell {label!r}: setting {s!r} has contract {contract!r}")
        if c.get("strategy") not in ("ZI-C", "ZI-U"):
            raise Refused(f"ABORT: cell {label!r}: strategy {c.get('strategy')!r} is not ZI-C or ZI-U")
        out[label] = dict(strategy=c["strategy"], seam=c["seam"], extras=list(c["extras"]), setting=s,
                          contract=contract)
    if not out:
        raise Refused("ABORT: the configuration registers no cells")
    return out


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


# ---------------------------------------------------------------------------------------------- the panel
def panel_states() -> dict:
    """{"ZI-C"|"ZI-U": [(state id, role, valuation, ascending menu)]}: PANEL_SIZE states per strategy, drawn from
    PANEL_SEED, off the run world's residues mod 7. The same valuations serve both strategies."""
    rng = random.Random(PANEL_SEED)
    buyers = sorted(rng.sample([v for v in range(20, 106) if v % 7 != 5], PANEL_SIZE // 2))
    sellers = sorted(rng.sample([c for c in range(15, 101) if c % 7 != 3], PANEL_SIZE - PANEL_SIZE // 2))
    out = {}
    for strat in ("ZI-C", "ZI-U"):
        rows = []
        for role, vals in (("buyer", buyers), ("seller", sellers)):
            for v in vals:
                lo, hi = CB.LO, CB.HI
                if strat == "ZI-C":          # a buyer's prices up to its valuation, a seller's from its cost
                    lo, hi = (CB.LO, v) if role == "buyer" else (v, CB.HI)
                menu = grid_menu(lo, hi, CB.LO, CB.STEP)
                rows.append((f"{strat.lower().replace('-', '')}_{role}_{v}", role, v, menu))
        out[strat] = rows
    return out


@functools.lru_cache(maxsize=4)
def _cards(cfg_json: str) -> tuple:
    """Every (cell, state) card, as (label, state id, Card): rendered once per process for the same configuration."""
    cfg = json.loads(cfg_json)
    cs = cells(cfg)
    panel = panel_states()
    out = []
    for label, c in sorted(cs.items()):
        spec = registry.get(c["seam"])
        desc = SS.seam_menu_order(c["seam"]) == "descending"
        for sid, role, v, menu in panel[c["strategy"]]:
            st = CB._State(role, v, sorted(menu, reverse=desc))
            out.append((label, sid, render(spec, st, tools=cfg["llm"]["tools"], extras=tuple(c["extras"]))))
    clash = {card.card_sha256 for _l, _s, card in out} & CB.run_card_hashes()
    if clash:
        raise Refused(f"ABORT: {len(clash)} panel card(s) equal a run card (the panel is not disjoint)")
    return tuple(out)


def cards(cfg: dict) -> list:
    return list(_cards(json.dumps(cfg, sort_keys=True)))


# ---------------------------------------------------------------------------------------------- the plan
def gate_sources() -> dict:
    """The shared controls' sources (`_paid_pilot.gate_sources`, the configuration included), this module, the battery
    (its grid, state class and run-card check build the panel) and the two files that decide "usable"."""
    own = {"card_screen.py": pathlib.Path(__file__).resolve(),
           "comprehension_battery.py": pathlib.Path(CB.__file__).resolve(),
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
                cells=cs, settings={s: PP.SETTINGS[s] for s in used},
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


def _reports_tokens():
    return DC.provider_reports_tokens(CF.load, PP.SERVED_PROVIDER)


def classify(card, text: str, meta: dict, contract: str, reports_tokens=None) -> dict:
    """The driver's verdict on one reply: (usable, why), the breach (cells under the reasoning contract only) and the
    text's own classification. Order as in `decider._SealedClient._checked`: invalid response, then breach, then the
    card's contract (`decide_via_seam`)."""
    ch = decide_via_seam(_Said(text), card)
    invalid = DC.invalid_response(meta)
    breach = None
    if contract == "reasoning-off":
        breach = DC.reasoning_breach(meta, reports_tokens or _reports_tokens())
    if invalid:
        usable, why = False, "invalid-usage"
    elif breach:
        usable, why = False, DC.REASONING_BREACH
    else:
        usable, why = ch.decided_by == "llm", ch.reason
    return dict(usable=usable, why=why, value=ch.value, text_reason=ch.reason, breach=breach, invalid=invalid)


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
            text = str(reply)
            v = classify(card, text, m, c["contract"], reports)
            out.write(json.dumps(dict(
                cell=label, state=sid, setting=c["setting"], contract=c["contract"],
                template_sha256=card.template_sha256, card_sha256=card.card_sha256, reply=text[:256], **v,
                cap_hit=m.get("finish_reason") == "length", seconds=dt, **PP.reply_meta(m))) + "\n")
            out.flush()
    return summarize(calls_path, p)


def summarize(calls_path: pathlib.Path, p: dict) -> dict:
    """Per cell: the usable rate, unusable replies by cause, breaches, cap hits, tokens and cost. Report-only."""
    rows = [json.loads(x) for x in calls_path.read_text().splitlines() if x.strip()] if calls_path.is_file() else []
    planned = collections.Counter(r["cell"] for r in p["rows"])
    agg = {}
    for label in sorted(planned):
        rs = [r for r in rows if r["cell"] == label]
        n = len(rs)
        usable = sum(bool(r["usable"]) for r in rs)
        agg[label] = dict(
            setting=p["cells"][label]["setting"], contract=p["cells"][label]["contract"],
            template_sha256=p["template_pins"][label]["template_sha256"], planned=planned[label], replies=n,
            usable=usable, usable_rate=(usable / n) if n else None,
            unusable_by_cause=dict(sorted(collections.Counter(r["why"] for r in rs if not r["usable"]).items())),
            breaches=sum(bool(r.get("breach")) for r in rs),
            reasoning_present=sum(bool(r.get("reasoning_present")) for r in rs),
            cap_hits=sum(bool(r.get("cap_hit")) for r in rs),
            completion_tokens=sum(r["completion_tokens"] for r in rs if isinstance(r.get("completion_tokens"), int)),
            cost_usd=sum(r["cost"] for r in rs if isinstance(r.get("cost"), (int, float))))
    fails = PP.failures(calls_path, ("cell", "state", "kind", "cause"))
    validity = ("the cards are the frozen ones: every cell's template_sha256 equals its pin in script.pins"
                if p["pins_frozen"] else
                "script.pins was empty when this card screen's plan was made: these results speak for the frozen "
                "cards only if the freeze's pins equal the template_sha256 recorded per cell here")
    summary = dict(item=ITEM, screen="Experiment 2 card screen", report_only=True, plan_sha256=p["plan_sha256"],
                   calls=calls_path.name, pins_frozen=p["pins_frozen"], validity=validity, panel_seed=p["panel_seed"],
                   planned_calls=len(p["rows"]), replies=len(rows), cells=agg, failed_attempts=len(fails),
                   failures=fails)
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
        print("Experiment 2 card screen: script.pins is empty: it is valid only if the freeze's pins equal the "
              "template hashes above")
    return PP.dry_run_or_live(p, cap=SCREEN_CAP_CEILING_USD, live=a.live, check_approval=check_approval,
                              run_live=run_live, env_path=ROOT / ".env", isatty=isatty, read_key=read_key,
                              transport=transport)


if __name__ == "__main__":
    raise SystemExit(main())
