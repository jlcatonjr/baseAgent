"""The WASM hosts refuse a hostile guest's requests (1.1; ABM audit KF-01, @security conditions C1-C3).

A guest is possibly adversarial. `wasm/demo/model-hosts.mjs`'s View and `wasm/host/host.mjs`'s wrappers must refuse a
far, occupied, malformed or second move, a dead agent's move, a read outside the agent's sight and an illegal market
price: nothing changes, nothing throws (a throwing import traps the whole guest), and each refusal is counted host-side.
Honest runs are unaffected (checked separately: every world's output is byte-identical with zero refusals).
Runs the hosts under node; skips when node is absent.
"""
import json
import pathlib
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]

JS = r"""
const root = process.argv[1];
const { createWorld } = await import(root + "/wasm/demo/model-hosts.mjs");

const out = {};
const view = (w) => w.imports["baseagent:abm/locale"].getView();
const handle = (w) => w.imports["baseagent:abm/market"].getHandle();
const pos = (w) => JSON.stringify(w.agents.map((a) => [a.x, a.y]));

// Schelling: one hostile activation per agent-0 step; everything else steps honestly via no-op.
{
  const w = createWorld("schelling", { seed: 1 }); const v = view(w); const before = pos(w);
  let threw = null, results = [];
  w.tick(() => {
    if (w.ctx.cur !== 0) return;
    const a = w.agents[0];
    try {
      const far = { x: (a.x + 15) % 30, y: (a.y + 15) % 30 };
      const other = w.agents[1];
      for (const c of [far, { x: other.x, y: other.y }, { x: NaN, y: 1 }, { x: 1.5, y: 2 }, null, "x", { x: -1, y: 0 },
                       { x: 30, y: 0 }]) { v.moveTo(c); results.push(w.ctx.refusedMoves); }
      v.moveTo({ x: a.x, y: a.y });                      // staying: allowed, not counted
      results.push(w.ctx.refusedMoves);
    } catch (e) { threw = e.message; }
  });
  out.schelling = { threw, results, unchanged: pos(w) === before };
}
// Schelling: a second move in the same activation is refused; a fresh activation may move again.
{
  const w = createWorld("schelling", { seed: 2 }); const v = view(w);
  const empties = [];
  const occ = new Set(w.agents.map((a) => a.x + "," + a.y));
  let moved = 0, second = null;
  w.tick(() => {
    if (w.ctx.cur !== 0 || moved) return;
    const a = w.agents[0];
    const near = [];
    for (let dx = -2; dx <= 2; dx++) for (let dy = -2; dy <= 2; dy++) {
      const x = (a.x + dx + 30) % 30, y = (a.y + dy + 30) % 30;
      if (!occ.has(x + "," + y)) near.push({ x, y });
    }
    v.moveTo(near[0]); const r1 = w.ctx.refusedMoves;
    v.moveTo(near[1]); second = { r1, r2: w.ctx.refusedMoves, at: [w.agents[0].x, w.agents[0].y], first: near[0] };
    moved = 1;
  });
  out.double_move = second;
}
// Sugarscape: a dead agent cannot move; reads outside the rays of vision are refused.
{
  const w = createWorld("sugarscape", { seed: 1 }); const v = view(w);
  let r = null;
  w.tick(() => {
    if (w.ctx.cur !== 0) return;
    const a = w.agents[0];
    const inSight = v.resourceAt({ x: a.x, y: a.y });
    const far = v.resourceAt({ x: (a.x + 3) % 50, y: (a.y + 3) % 50 });   // off every N/S/E/W ray
    const readsAfter = w.ctx.refusedReads;
    a.alive = false; const at = [a.x, a.y];
    v.moveTo({ x: (a.x + 1) % 50, y: a.y });
    r = { inSight: typeof inSight, far, readsAfter, deadMoveRefused: w.ctx.refusedMoves, stayed: a.x === at[0] && a.y === at[1] };
    a.alive = true;
  });
  out.sugarscape = r;
}
// DGA split map (bounded): a wrapped cell across the edge is not a candidate.
{
  const w = createWorld("dga", { seed: 1, split: true }); const v = view(w);
  let r = null;
  w.tick(() => {
    if (r) return;
    const a = w.agents[w.ctx.cur];
    if (a.alive === false || a.x !== 0 || a.vision < 1) return;
    const wrapped = { x: 49, y: a.y };                      // one step "left" only on a torus
    const occupied = w.agents.some((b) => b !== a && b.alive !== false && b.x === 49 && b.y === a.y);
    if (occupied) return;
    v.moveTo(wrapped);
    r = { refused: w.ctx.refusedMoves, x: a.x };
  });
  out.dga_split = r ?? "no agent at x=0 in the first tick";
}
// ZI market: only integers in the poster's no-loss band, on its own side.
{
  const w = createWorld("zi", { seed: 1 }); const h = handle(w);
  w.tick(() => {
    const i = w.ctx.cur; const a = w.agents[i];
    if (i !== 0 && i !== 20) return;
    if (a.role === "buyer") for (const p of [NaN, Infinity, -5, 0, a.val + 1, 2.5, "10"]) h.postBid(p);
    if (a.role === "buyer") h.postAsk(50);                 // wrong side
    if (a.role === "seller") for (const p of [a.val - 1, 201, NaN]) h.postAsk(p);
  });
  out.zi = { rejected: w.rejectedPosts(), bestBid: w.imports["baseagent:abm/market"].getHandle().bestBid() };
}
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def r():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    p = subprocess.run([node, "--input-type=module", "-e", JS, str(ROOT)], capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def test_schelling_refuses_far_occupied_and_malformed_moves_without_throwing(r):
    s = r["schelling"]
    assert s["threw"] is None
    assert s["results"] == [1, 2, 3, 4, 5, 6, 7, 8, 8]       # eight refusals, then staying is free
    assert s["unchanged"]


def test_one_move_per_activation(r):
    d = r["double_move"]
    assert d["r1"] == 0 and d["r2"] == 1
    assert d["at"] == [d["first"]["x"], d["first"]["y"]]


def test_sugarscape_refuses_dead_moves_and_reads_out_of_sight(r):
    s = r["sugarscape"]
    assert s["inSight"] == "number" and s["far"] == 0 and s["readsAfter"] == 1
    assert s["deadMoveRefused"] == 1 and s["stayed"]


def test_dga_split_map_does_not_wrap(r):
    d = r["dga_split"]
    if isinstance(d, str):
        pytest.skip(d)
    assert d["refused"] == 1 and d["x"] == 0


def test_zi_market_rejects_illegal_prices(r):
    assert r["zi"]["rejected"] == 7 + 1 + 3


HOST_JS = r"""
const { makeHost } = await import(process.argv[1] + "/wasm/host/host.mjs");
const here = { x: 2, y: 2 }; const moves = [];
const grid = { here: () => ({ ...here }), census: () => [0, 0], emptyCells: () => [{ x: 3, y: 2 }],
  resourceAt: () => 1, moveTo: (c) => { moves.push(c); here.x = c.x; here.y = c.y; } };
const posts = []; const market = { postBid: (p) => posts.push(p), postAsk: (p) => posts.push(p), bestBid: () => null,
  bestAsk: () => null, myFill: () => null };
const { imports, control } = makeHost({ backend: { answer: () => "0" }, world: { grid, market } });
const v = imports["baseagent:abm/locale"].getView(), h = imports["baseagent:abm/market"].getHandle();
let threw = null;
try {
  v.moveTo({ x: 9, y: 9 }); v.moveTo({ x: NaN, y: 1 }); v.moveTo(null); v.moveTo({ x: 2, y: 2 }); v.moveTo({ x: 3, y: 2 });
  v.resourceAt({ x: "a", y: 1 }); h.postBid(NaN); h.postAsk(Infinity); h.postBid(7);
} catch (e) { threw = e.message; }
console.log(JSON.stringify({ threw, moves, posts, refused: control.stats().refused }));
"""


def test_host_mjs_wrappers_refuse_and_count():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    p = subprocess.run([node, "--input-type=module", "-e", HOST_JS, str(ROOT)], capture_output=True, text=True,
                       timeout=60)
    assert p.returncode == 0, p.stderr
    r = json.loads(p.stdout)
    assert r["threw"] is None
    assert r["moves"] == [{"x": 3, "y": 2}]                  # only the grid's own candidate
    assert r["posts"] == [7]
    assert r["refused"] == {"moves": 3, "reads": 1, "posts": 2}


GETTER_JS = r"""
const root = process.argv[1];
const { createWorld } = await import(root + "/wasm/demo/model-hosts.mjs");
const { makeHost } = await import(root + "/wasm/host/host.mjs");
const out = {};
// model-hosts: a cell whose getters answer a legal neighbour when checked and a far cell afterwards
{
  const w = createWorld("schelling", { seed: 3 }); const v = w.imports["baseagent:abm/locale"].getView();
  w.tick(() => {
    if (w.ctx.cur !== 0 || out.mh) return;
    const a = w.agents[0]; const occ = new Set(w.agents.map((b) => b.x + "," + b.y));
    let near = null;
    for (let dx = -1; dx <= 1 && !near; dx++) for (let dy = -1; dy <= 1 && !near; dy++) {
      const x = (a.x + dx + 30) % 30, y = (a.y + dy + 30) % 30; if (!occ.has(x + "," + y)) near = { x, y };
    }
    let reads = 0; const far = { x: (a.x + 15) % 30, y: (a.y + 15) % 30 };
    const sly = { get x() { return reads++ < 1 ? near.x : far.x; }, get y() { return reads++ < 2 ? near.y : far.y; } };
    v.moveTo(sly);
    out.mh = { at: [a.x, a.y], near: [near.x, near.y], refused: w.ctx.refusedMoves };
  });
}
// host.mjs: the same trick, and one move per activation
{
  const here = { x: 2, y: 2 }; const moves = [];
  const grid = { here: () => ({ ...here }), census: () => [0, 0], emptyCells: () => [{ x: 3, y: 2 }, { x: 2, y: 3 }],
    resourceAt: () => 1, canSee: (c) => c.x === 2 || c.y === 2,
    moveTo: (c) => { moves.push([c.x, c.y]); here.x = c.x; here.y = c.y; } };
  const { imports, control } = makeHost({ backend: { answer: () => "0" }, world: { grid } });
  const v = imports["baseagent:abm/locale"].getView();
  let reads = 0;
  v.moveTo({ get x() { return reads++ < 1 ? 3 : 9; }, get y() { return 2; } });
  v.moveTo({ x: 2, y: 3 });                    // a second move in the same activation
  control.activate(); v.moveTo({ x: 2, y: 3 }); // a fresh activation (the grid still offers (2,3))
  const seen = v.resourceAt({ x: 2, y: 9 }), unseen = v.resourceAt({ x: 4, y: 4 });
  out.host = { moves, refused: control.stats().refused, seen, unseen };
}
console.log(JSON.stringify(out));
"""


def test_hosts_read_a_cell_once_and_limit_moves_per_activation():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    p = subprocess.run([node, "--input-type=module", "-e", GETTER_JS, str(ROOT)], capture_output=True, text=True,
                       timeout=60)
    assert p.returncode == 0, p.stderr
    r = json.loads(p.stdout)
    assert r["mh"]["at"] == r["mh"]["near"] and r["mh"]["refused"] == 0      # moved to the cell that was checked
    assert r["host"]["moves"] == [[3, 2], [2, 3]]                             # checked value; second move refused
    assert r["host"]["refused"] == {"moves": 1, "reads": 1, "posts": 0}
    assert r["host"]["seen"] == 1 and r["host"]["unseen"] == 0
