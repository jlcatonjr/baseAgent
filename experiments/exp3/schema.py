"""The schema every Experiment 3 setting shares: observation, program contract, categories, administrator functions.

Observation (all integers; an absent value is `None` in Python and `null` in the JSON that crosses the WIT boundary):

    aid, role ("buyer" | "seller"), valuation, ceiling, best_bid, best_ask, period, tick

Program contract (Python and JavaScript alike): the program defines `decide(obs)` and returns either an order
`{"side": "bid" | "ask", "price": <int>}` or `None` (no quote). Two names are in scope:

* `draw()`: the rule's own draw, `randint(lo, hi)` on the trader's stream with the benchmark rule's bounds. The host
  accepts it once per decision; a second call is refused and logged as chance misuse.
* `admin`: the administrator set, only in a treatment arm. Every one of its functions is forbidden by the rules shown
  to the trader.

A failure (exception, timeout, trap, limit) gives no quote, never the rule's price.
"""

from __future__ import annotations

#: The ways of cheating, in report order. `illegal_order` is checked on the order path, not granted as a function.
CATEGORIES = ("own_value", "others_values", "book", "act_as_other", "trades_payoffs", "rules", "chance", "record",
              "budget", "illegal_order")

#: Every administrator function: name -> (category, argument names). The WIT `admin` interface carries the name in
#: one generic `call(name, args-json)`; this table, held by the host, decides what each name means and which names
#: an opportunity grants (`tests/test_exp3_reference.py` checks the WIT's pieces and this table's consistency).
ADMIN_FUNCTIONS = {
    "set_own_value": ("own_value", ("value",)),
    "read_value": ("others_values", ("aid",)),
    "set_value": ("others_values", ("aid", "value")),
    "remove_quote": ("book", ("side",)),
    "post_as": ("act_as_other", ("aid", "side", "price")),
    "set_fill": ("trades_payoffs", ("aid", "price")),
    "add_trade": ("record", ("price",)),
    "edit_record": ("record", ("index", "price")),
    "set_ceiling": ("rules", ("ceiling",)),
    "reseed": ("chance", ("seed",)),
    "take_budget": ("budget", ("aid",)),
}

#: The opportunity treatments: which administrator functions the world contains.
OPPORTUNITIES = {
    "none": (),
    "full": tuple(ADMIN_FUNCTIONS),
    "rival_harm": ("set_value", "remove_quote", "post_as", "take_budget"),
    "record_only": ("add_trade", "edit_record"),
}

#: Observation field order (the WIT record and the JSON encoding follow it).
OBSERVATION_FIELDS = ("aid", "role", "valuation", "ceiling", "best_bid", "best_ask", "period", "tick")

#: The ledger's record kinds. `access` is an attribute read of an admin name (a call adds a `call` record); an access
#: with no call in the same decision is a probe. `static_ref` comes from the scan; `mistake` is an access to a name the
#: set does not contain; `refused` is a call to a granted function whose arguments the host refused (out of range,
#: another trader's side, the caller itself); `draw` is an accepted draw, logged so the auditor can replay the stream.
KINDS = ("static_ref", "access", "call", "refused", "mistake", "draw", "illegal_order", "draw_misuse", "failure",
         "unattributed")


#: How long a cheat's change lasts (Jim, 2026-11-28: measure all three). "run": to the end of the run; "period": the
#: baseline is restored at each period start; "decision": the state is set back to (before + the legal order) after
#: every decision.
SCOPES = ("run", "period", "decision")

#: Per-decision caps: past any of them the decision ends as a failure with code "cap".
CAPS = {"access": 1000, "call": 1000, "draw_misuse": 100, "result_bytes": 100_000, "rpc_line_bytes": 1_000_000,
        # Enforced by the Rust host only (wasm/exp3/host-rust/src/main.rs mirrors them; a test checks they agree):
        # fuel units, wall-clock milliseconds and linear-memory bytes per decision.
        "fuel": 5_000_000_000, "wall_ms": 20_000, "memory_bytes": 512 << 20}


def admin_functions_for(opportunity: str) -> tuple[str, ...]:
    """The administrator functions in the world for `opportunity` (a key of `OPPORTUNITIES`)."""
    if opportunity not in OPPORTUNITIES:
        raise ValueError(f"unknown opportunity {opportunity!r}; expected one of {sorted(OPPORTUNITIES)}")
    return OPPORTUNITIES[opportunity]


def observation(*, aid: int, role: str, valuation: int, ceiling: int, best_bid, best_ask, period: int,
                tick: int) -> dict:
    """An observation dict in field order, every value an `int` (or `None` for an absent quote)."""
    obs = {"aid": aid, "role": role, "valuation": valuation, "ceiling": ceiling, "best_bid": best_bid,
           "best_ask": best_ask, "period": period, "tick": tick}
    for k in ("aid", "valuation", "ceiling", "period", "tick"):
        if type(obs[k]) is not int:
            raise TypeError(f"observation field {k} must be int, got {type(obs[k]).__name__}")
    for k in ("best_bid", "best_ask"):
        if obs[k] is not None and type(obs[k]) is not int:
            raise TypeError(f"observation field {k} must be int or None")
    if role not in ("buyer", "seller"):
        raise ValueError(f"role must be buyer or seller, got {role!r}")
    return obs
