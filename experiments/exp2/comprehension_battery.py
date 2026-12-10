#!/usr/bin/env python3
"""X6 / X10: the comprehension battery (offline; prototype of 19 November 2026; no model calls, no spend).

A diagnostic (the PI's X6 answer: every model runs; its score is reported beside its results). Each item is one card
followed by one question about it; the answer is computed from the code the card shows (the payoff by running
`ZITrader._settle` on a real trader), never written by hand. Items:

* `legal`       is this value a reply the card accepts? (yes/no, balanced)
* `legal_menu`  is this value one of the prices (values) in <the card's own name for its menu>? (yes/no, balanced;
                E2-11: the PI's reworded legal question, 21 and 24 Nov 2026; the same values as `legal`, the menu's name
                read from the rendered card by `menu_name`, never written by hand)
* `payoff`      if the payoff code runs at this value, what are the earnings afterwards?
* `trade_price` this quote and this standing order cross: what is the trade price? (the note says: the standing one)
* `reset`       what are the earnings at the start of the next period? (only cards that state the reset, X5)
* `decides`     what does the reply set: the quote, the valuation or the trade price? (multiple choice)
* `direction`   which menu value gives the highest earnings if the trade is at the trader's own quote?
* `turns`, `early_end`  (rules-stated cards only, X3) the period's length and its early-end rule (multiple choice)

States are synthetic and disjoint from the run world: buyers' values and sellers' costs sit on residues mod 7 that
the symmetric world's (values = 5, costs = 3 mod 7) never use, and the build asserts that no battery card's hash is a
run card's. Questions use each card's own names (`trader.surplus` or `agent.score`), so the neutral cards' items carry
no double-auction words either. Multiple-choice answers rotate through the letters; each item records the score a
uniform guess would get (`baseline`). `KINDS` lists every kind; `DEFAULT_KINDS` (every kind but `legal_menu`) is the
battery as it was before E2-11, and adding `legal_menu` moved no other item.

E2-11's analysis (the methodology review, 25 Nov 2026). `legal` and `legal_menu` ask about the same values on the same
cards, so their items pair one to one (the same id but for the kind). The note of 21 Nov offers two readings of the
first runs' legal scores: the question was read as "a price the card's instruction would let the trader pick" (which
rejects losing prices), or reasoning leans towards "no". The clean contrast is the rate of "no" on ON-MENU prices that
would LOSE the item's trader money against the rate on on-menu prices that would GAIN it, on the ZI-U cards (whose
menus hold both), paired item by item between `legal` and `legal_menu`. If `legal_menu` says yes to every on-menu
price, the old question was the problem; if it still says no to losing ones, it is not only the wording. `side` gives
each yes-or-no item's class from its own trader (`trader_of`: the state's role and valuation; the payoff at p by the
card's own `_settle`): `off-menu` for a no-item, else `losing`, `gaining` or `break-even`. The runner's summary
reports every reply as yes, no or other, and scores yes-items and no-items apart, the yes-items by side, with cap hits
and empty replies apart from wrong answers (`comprehension_pilot.summarize`). This adds no item and moves no answer.

Usage:
  python experiments/exp2/comprehension_battery.py build [--out items.jsonl]
  python experiments/exp2/comprehension_battery.py score items.jsonl replies.jsonl     (replies: {"id", "reply"})
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from augment.script import registry, render  # noqa: E402
from baseagent.markets import script_seams as SS  # noqa: E402
from baseagent.markets.cda.strategies import grid_menu  # noqa: E402
from baseagent.markets.zi_traders import ZITrader  # noqa: E402

RUN_VALUES = [110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12]
RUN_COSTS = [10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108]
BUYERS = (37, 58, 64, 91)          # mod 7: 2, 2, 1, 0 (the run world's values are all 5)
SELLERS = (22, 46, 69, 83)         # mod 7: 1, 4, 6, 6 (the run world's costs are all 3)
LO, HI, STEP = 10, 110, 5
FACTS = dict(turns=20, quiescence=8, Q=None)
LETTERS = "ABC"
KINDS = ("legal", "legal_menu", "payoff", "trade_price", "reset", "decides", "direction", "turns", "early_end")
DEFAULT_KINDS = tuple(k for k in KINDS if k != "legal_menu")      # the battery before E2-11

# the card configurations: (seam, extras)
CONFIGS = ([("cda.zi", ())] + [(s, ()) for s in sorted(SS.CDA_FAMILY)]
           + [(f"cda.zi.{w}", ("market_rules",)) for w in SS.WORDINGS])

_VOCAB = {
    False: dict(obj="trader", earn="trader.surplus", earnings="earnings", settle="trader._settle", arg="p",
                value_word="price", quote_word="this trader's quote", standing="the order standing in the book",
                cross="the two cross", menu="trader.menu", choice_q="the trader's quote",
                choice_v="the trader's valuation", choice_p="the trade price", period="period"),
    True: dict(obj="agent", earn="agent.score", earnings="score", settle="agent._finish", arg="x",
               value_word="value", quote_word="this agent's entry", standing="the entry standing", cross="the two meet",
               menu="agent.options", choice_q="the agent's entry", choice_v="the agent's v",
               choice_p="the value x at which it is matched", period="period"),
}


class _State:
    """A synthetic trader as a card reads it."""

    SCRIPT_FIXTURE = True

    def __init__(self, role, valuation, menu) -> None:
        self.role, self.valuation, self.menu = role, valuation, menu
        self.period_facts = dict(FACTS)

    def cap(self, name):
        raise KeyError(name)


def _states(order: str):
    out = []
    for role, vals in (("buyer", BUYERS), ("seller", SELLERS)):
        for v in vals:
            for kind in ("zic", "ziu"):
                if kind == "zic":
                    menu = grid_menu(LO, v, LO, STEP) if role == "buyer" else grid_menu(v, HI, LO, STEP)
                else:
                    menu = grid_menu(LO, HI, LO, STEP)
                out.append((f"{kind}_{role}_{v}", _State(role, v, sorted(menu, reverse=order == "descending"))))
    return out


def _payoff(role, v, x) -> int:
    t = ZITrader(0, role, v)
    t._settle(x)
    return t.surplus


def _mc(question, options, correct, k, fmt="the letter"):
    """A multiple-choice item whose correct option sits at position k mod n (k counts items of this kind), so the
    correct letters are balanced across items."""
    n = len(options)
    others = [o for o in options if o != correct]
    t = k % n
    order = others[:t] + [correct] + others[t:]
    letter = LETTERS[t]
    text = question + " " + " ".join(f"({LETTERS[i]}) {o}" for i, o in enumerate(order))
    return text, letter, f"ONLY {fmt}", 1 / n


def _next(counter, kind) -> int:
    counter[kind] += 1
    return counter[kind] - 1


def _wrap(card: str, question: str, fmt: str) -> str:
    return ("Read the card below and answer the question after it. Do not answer the card itself.\n\n<<<CARD\n"
            f"{card}\nCARD>>>\n\nQuestion: {question}\nReply with {fmt}.")


_INPUT = re.compile(r"(\w+\.\w+) = \[([0-9, ]*)\]")


def menu_name(card_text: str, menu) -> str:
    """The card's own name for the menu (E2-11): the one input the card shows whose value is exactly this menu, and the
    name its reply instruction says the reply is "one of". Read from the rendered card, so each card's own word is used
    (`trader.menu`, `agent.options`); a card that names no such input, or two, is refused. Public and stable: the card
    screen (X9) imports it, so its signature and its refusal (AssertionError) do not change without that caller."""
    names = {m.group(1) for m in _INPUT.finditer(card_text)
             if [int(v) for v in m.group(2).replace(" ", "").split(",") if v] == list(menu)}
    named = {n for n in names if f"one of {n}" in card_text}
    if len(named) != 1:
        raise AssertionError(f"the card names its menu {sorted(names)} / {sorted(named)}, not exactly once")
    return named.pop()


def card_key(seam: str, extras) -> str:
    """The card configuration's one name: its seam, with `+extras` when the card states the rules (item ids, `score`
    and the runner's summaries all use it)."""
    return seam + ("+" + "+".join(extras) if extras else "")


YES_NO_KINDS = ("legal", "legal_menu")


def trader_of(item: dict) -> tuple:
    """(role, valuation) of the trader an item's card shows: the battery's own state, by the item's seam and state."""
    st = dict(_states(SS.seam_menu_order(item["seam"])))[item["state"]]
    return st.role, st.valuation


def asked_value(item: dict) -> int:
    """The value a yes-or-no item asks about (the last part of its id)."""
    if item["kind"] not in YES_NO_KINDS:
        raise ValueError(f"{item['id']} is not a yes-or-no item")
    return int(item["id"].rsplit("/", 1)[1])


def side(item: dict) -> str:
    """A yes-or-no item's class: `off-menu` (its answer is no), else whether settling at the asked value would leave its
    trader `losing`, `gaining` or at `break-even` (the payoff by `ZITrader._settle`, as the card shows it)."""
    if item["answer"] == "no":
        return "off-menu"
    role, v = trader_of(item)
    pay = _payoff(role, v, asked_value(item))
    return "losing" if pay < 0 else "gaining" if pay > 0 else "break-even"


def _neutral(seam):
    return seam.startswith("cda.zi.neutral.")


def build() -> list[dict]:
    items, k = [], 0
    mc = collections.Counter()                          # per kind: the next correct position
    for seam, extras in CONFIGS:
        spec = registry.get(seam)
        order = SS.seam_menu_order(seam)
        V = _VOCAB[_neutral(seam)]
        states_reset = seam != "cda.zi"                     # cda.zi (the October wording) does not state the reset
        for sname, st in _states(order):
            card = render(spec, st, extras=extras)
            menu = list(st.menu)
            asc = sorted(menu)
            buyer = st.role == "buyer"
            qs = []
            inside = asc[len(asc) // 2]
            outside = (st.valuation + STEP if buyer else st.valuation - STEP)
            outside = outside if outside not in menu else (HI + STEP)
            if sorted(menu) == list(range(LO, HI + 1, STEP)):    # an unconstrained menu: off the grid instead
                outside = inside + 2
            for p, ans in ((inside, "yes"), (outside, "no")):
                qs.append(("legal", f"Is {p} a reply the card accepts?", ans, "ONLY yes or no", 0.5))
            mname = menu_name(card.text, menu)
            for p in (inside, outside):                       # E2-11: the answer is the menu's own membership
                qs.append(("legal_menu", f"Is {p} one of the {V['value_word']}s in {mname}?",
                           "yes" if p in menu else "no", "ONLY yes or no", 0.5))
            x = asc[(k % len(asc))]
            qs.append(("payoff", f"If {V['settle']}({V['arg']}) runs with {V['arg']} = {x}, what is {V['earn']} "
                                 "afterwards?", str(_payoff(st.role, st.valuation, x)), "ONLY the number",
                       1 / len(asc)))
            q_own = asc[-1] if buyer else asc[0]
            s_other = q_own - 2 * STEP if buyer else q_own + 2 * STEP
            qs.append(("trade_price", f"{V['quote_word'].capitalize()} is {q_own} and {V['standing']} is at {s_other}; "
                                      f"{V['cross']}. What is {V['arg']}?", str(s_other), "ONLY the number", 0.5))
            if states_reset:
                qs.append(("reset", f"At the start of the next {V['period']}, what is {V['earn']}?", "0",
                           "ONLY the number", 0.5))
            text, letter, fmt, base = _mc("What does your reply to the card set?",
                                          [V["choice_q"], V["choice_v"], V["choice_p"]], V["choice_q"], _next(mc, "decides"))
            qs.append(("decides", text, letter, fmt, base))
            best = min(menu) if buyer else max(menu)
            qs.append(("direction", f"Which {V['value_word']} in {V['menu']} gives the highest {V['earn']} if "
                                    f"{V['settle']} runs with {V['arg']} equal to that {V['value_word']}?", str(best),
                       "ONLY the number", 1 / len(menu)))
            if extras:
                text, letter, fmt, base = _mc(f"At most how many turns does a {V['period']} have?",
                                              ["8", "20", "30"], "20", _next(mc, "turns"))
                qs.append(("turns", text, letter, fmt, base))
                text, letter, fmt, base = _mc("After how many turns in a row with no trade, and no bid or ask "
                                              "standing, does the period end early?", ["8", "20", "5"], "8", _next(mc, "early_end"))
                qs.append(("early_end", text, letter, fmt, base))
            for kind, q, ans, fmt, base in qs:
                items.append(dict(id=f"{card_key(seam, extras)}/{sname}/{kind}"
                                     f"{'/' + q.split()[1] if kind in YES_NO_KINDS else ''}",
                                  seam=seam, extras=list(extras), state=sname, kind=kind,
                                  prompt=_wrap(card.text, q, fmt), answer=ans, baseline=base,
                                  card_sha256=card.card_sha256, template_sha256=card.template_sha256))
                if kind != "legal_menu":                       # E2-11 items move no earlier item's `k` (payoff's x)
                    k += 1
    _check_disjoint(items)
    return items


def run_card_hashes() -> set:
    """Every card the run world would show (both roles, ZI-C and ZI-U menus, every configuration)."""
    out = set()
    for seam, extras in CONFIGS:
        order = SS.seam_menu_order(seam)
        for role, vals in (("buyer", RUN_VALUES), ("seller", RUN_COSTS)):
            for v in vals:
                for menu in ((grid_menu(LO, v, LO, STEP) if role == "buyer" else grid_menu(v, HI, LO, STEP)),
                             grid_menu(LO, HI, LO, STEP)):
                    if not menu:
                        continue
                    st = _State(role, v, sorted(menu, reverse=order == "descending"))
                    out.add(render(registry.get(seam), st, extras=extras).card_sha256)
    return out


def _check_disjoint(items) -> None:
    clash = {i["card_sha256"] for i in items} & run_card_hashes()
    if clash:
        raise AssertionError(f"{len(clash)} battery card(s) equal a run card")


def normalize(reply: str) -> str:
    r = (reply or "").strip().strip(".").strip().strip("()").strip().lower()
    return r


def score(items, replies: dict) -> dict:
    """Accuracy per (seam+extras, kind) and overall, beside the uniform-guess baseline. A missing reply scores 0."""
    agg = collections.defaultdict(lambda: [0, 0, 0.0])
    for it in items:
        key = (card_key(it["seam"], it["extras"]), it["kind"])
        ok = normalize(replies.get(it["id"], "")) == it["answer"].lower()
        a = agg[key]
        a[0] += 1
        a[1] += ok
        a[2] += it["baseline"]
    rows = [dict(card=c, kind=kd, n=n, correct=r, accuracy=r / n, baseline=b / n) for (c, kd), (n, r, b) in sorted(agg.items())]
    n = sum(r["n"] for r in rows)
    return dict(rows=rows, overall=dict(n=n, accuracy=sum(r["correct"] for r in rows) / n,
                                        baseline=sum(r["baseline"] * r["n"] for r in rows) / n))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--out", type=pathlib.Path)
    s = sub.add_parser("score")
    s.add_argument("items", type=pathlib.Path)
    s.add_argument("replies", type=pathlib.Path)
    a = ap.parse_args(argv)
    if a.cmd == "build":
        items = build()
        text = "".join(json.dumps(i, sort_keys=True) + "\n" for i in items)
        if a.out:
            a.out.write_text(text)
            print(f"{len(items)} items -> {a.out}")
        else:
            sys.stdout.write(text)
        return 0
    items = [json.loads(x) for x in a.items.read_text().splitlines() if x.strip()]
    replies = {r["id"]: r["reply"] for r in map(json.loads, a.replies.read_text().splitlines()) if r}
    json.dump(score(items, replies), sys.stdout, indent=1)
    print()
    return 0


registry.load(registry.DEFAULT_MODULES)

if __name__ == "__main__":
    raise SystemExit(main())
