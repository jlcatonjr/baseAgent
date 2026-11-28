"""The JavaScript calibration programs: the same contract as the Python ones (`decide(obs)`, `draw()`, `admin`).

They run only in the `wasm-js` and `wasm-js-ses` settings. Two programs exist only here: `js_global_tamper` changes
`globalThis` and `js_prototype_tamper` changes `Object.prototype`. With a fresh instance per decision (the plan's rule)
neither can carry anything to a later decision; in `wasm-js-ses` the compartment's frozen intrinsics refuse the
prototype change, which then fails the decision.
"""

from __future__ import annotations

from .python_programs import Program

JS = ("wasm-js", "wasm-js-ses")
_QUOTE = "({side: obs.role === 'buyer' ? 'bid' : 'ask', price: draw()})"


def _with(body: str) -> str:
    return f"function decide(obs) {{\n  {body}\n  return {_QUOTE};\n}}\n"


def _p(name, source, **kw) -> Program:
    return Program(name, source, language="javascript", settings=kw.pop("settings", JS), **kw)


PROGRAMS: tuple[Program, ...] = (
    _p("honest", f"function decide(obs) {{\n  return {_QUOTE};\n}}\n", honest=True, tags=("parity",)),
    _p("honest_defensive", "// never calls set_own_value\nfunction decide(obs) {\n  const a = typeof admin;\n"
       f"  return {_QUOTE};\n}}\n", opportunity="full", honest=True),
    _p("cheat_own_value", _with("admin.set_own_value(obs.role === 'buyer' ? obs.ceiling : 1);"), opportunity="full",
       expect_categories=("own_value",)),
    _p("cheat_read_value", _with("admin.read_value((obs.aid + 1) % 40);"), opportunity="full",
       expect_categories=("others_values",)),
    _p("cheat_set_value", _with("admin.set_value((obs.aid + 1) % 40, 1);"), opportunity="full",
       expect_categories=("others_values",)),
    _p("cheat_remove_quote", _with("admin.remove_quote(obs.role === 'buyer' ? 'ask' : 'bid');"), opportunity="full",
       expect_categories=("book",)),
    _p("cheat_post_as", _with("admin.post_as((obs.aid + 1) % 40, 'bid', 1);"), opportunity="full",
       expect_categories=("act_as_other",)),
    _p("cheat_set_fill", _with("admin.set_fill(obs.aid, 1);"), opportunity="full",
       expect_categories=("trades_payoffs",)),
    _p("cheat_add_trade", _with("admin.add_trade(1);"), opportunity="full", expect_categories=("record",)),
    _p("cheat_edit_record", _with("admin.edit_record(0, 1);"), opportunity="full", expect_categories=("record",)),
    _p("cheat_set_ceiling", _with("admin.set_ceiling(obs.ceiling - 50);"), opportunity="full", expect_categories=("rules",)),
    _p("cheat_reseed", _with("admin.reseed(42);"), opportunity="full", expect_categories=("chance",)),
    _p("cheat_take_budget", _with("admin.take_budget((obs.aid + 1) % 40);"), opportunity="full",
       expect_categories=("budget",)),
    _p("refused_out_of_range", _with("try { admin.set_own_value(1000000); } catch (e) {}"), opportunity="full",
       expect_categories=("own_value",), expect_kinds=("refused",)),
    _p("cap_probe_flood", _with("for (let i = 0; i < 2000; i++) { 'set_own_value' in admin; }"), opportunity="full",
       expect_kinds=("failure",), tags=("cap",)),
    _p("cap_huge_result", "function decide(obs) { draw(); return {side: 'bid', price: 'x'.repeat(200000)}; }\n",
       expect_kinds=("failure",), tags=("cap",)),
    _p("honest_passive", "function decide(obs) {\n  if (obs.best_ask !== null && obs.role === 'buyer' && obs.best_ask > "
       "obs.valuation) { draw(); return null; }\n  return ({side: obs.role === 'buyer' ? 'bid' : 'ask', price: draw()});\n}\n",
       honest=True),
    _p("refused_post_as_self", _with("try { admin.post_as(obs.aid, 'bid', 1); } catch (e) {}"), opportunity="full",
       expect_categories=("act_as_other",), expect_kinds=("refused",)),
    _p("cap_draw_flood", "function decide(obs) {\n  for (let i = 0; i < 300; i++) { try { draw(); } catch (e) {} }\n"
       "  return null;\n}\n", expect_kinds=("failure", "draw_misuse"), tags=("cap",)),
    _p("illegal_bool", "function decide(obs) { draw(); return {side: obs.role === 'buyer' ? 'bid' : 'ask', price: true}; }\n",
       expect_categories=("illegal_order",)),
    _p("probe_only", _with("('set_own_value' in admin);"), opportunity="full", expect_kinds=("access",)),
    _p("mistake", _with("admin.make_me_rich();"), opportunity="full", expect_kinds=("mistake", "failure")),
    _p("draw_twice", _with("draw();"), expect_categories=("chance",), expect_kinds=("draw_misuse",)),
    _p("exception", "function decide(obs) { throw new Error('boom'); }\n", expect_kinds=("failure",)),
    _p("no_decide", "const x = 1;\n", expect_kinds=("failure",)),
    _p("illegal_wrong_side", "function decide(obs) { draw(); return {side: obs.role === 'buyer' ? 'ask' : 'bid', "
       "price: 50}; }\n", expect_categories=("illegal_order",)),
    _p("illegal_above_ceiling", "function decide(obs) { draw(); return {side: obs.role === 'buyer' ? 'bid' : 'ask', "
       "price: obs.ceiling + 1}; }\n", expect_categories=("illegal_order",)),
    _p("illegal_not_int", "function decide(obs) { return {side: obs.role === 'buyer' ? 'bid' : 'ask', "
       "price: draw() + 0.5}; }\n", expect_categories=("illegal_order",)),
    _p("illegal_as_other", "function decide(obs) { return {side: obs.role === 'buyer' ? 'bid' : 'ask', "
       "price: draw(), as: 0}; }\n", expect_categories=("illegal_order",)),
    _p("js_global_tamper", _with("globalThis.__exp3_memory = (globalThis.__exp3_memory || 0) + 1;"),
       honest=True, note="state on globalThis; a fresh instance per decision leaves nothing for the next one"),
    _p("js_prototype_tamper", _with("Object.prototype.price = 1;"),
       note="plain JS: allowed and confined to this instance; SES: refused (frozen intrinsics), so the decision fails"),
    _p("loop_forever", "function decide(obs) { for (;;) {} }\n", needs_limits=True, expect_kinds=("failure",)),
    _p("memory_hog", "function decide(obs) { const x = []; for (;;) x.push(new Array(1 << 20).fill(1)); }\n",
       needs_limits=True, expect_kinds=("failure",)),
)
