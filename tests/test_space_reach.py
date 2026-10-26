"""The spatial capability's reach is fixed at mint (1.1; ABM audit KF-01), in the Python and Endo.js cores.

Each refusal the audit's probes found unchecked (probes/architecture_space.py, architecture_reach.py) is a test here,
together with every path a model legitimately uses, so a bound that is too tight fails as loudly as one too loose.
The Endo.js half runs the port's own modules under node and skips when node is absent.
"""
import json
import pathlib
import shutil
import subprocess

import pytest

from baseagent import Agent, Grid, LocaleView

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _grid(n_agents=2, w=10, h=10, torus=True, radius=1, move_radius=None):
    g = Grid(w, h, torus=torus)
    agents = [Agent(i) for i in range(n_agents)]
    for i, a in enumerate(agents):
        g.place(a, (2 + 3 * i, 2))
    views = [g.locale_for(a, radius=radius, move_radius=move_radius, expose=()) for a in agents]
    return g, agents, views


# ------------------------------------------------------------------------------------------- perception
def test_perception_override_beyond_radius_is_refused():
    _, _, (v, _) = _grid(radius=1)
    assert len(v.neighbour_cells()) == 8
    assert len(v.neighbour_cells(1)) == 8 and len(v.neighbour_cells(0)) == 0
    for call in (v.neighbour_cells, v.neighbours):
        with pytest.raises(ValueError, match="perception radius 100 is outside"):
            call(100)
        with pytest.raises(ValueError):
            call(-1)


def test_move_options_reach_the_move_radius_not_beyond():
    _, _, (v, _) = _grid(radius=1, move_radius=3)
    assert len(v.empty_cells(3)) == 48 - 1          # 7x7 minus self, minus the other agent at distance 3
    with pytest.raises(ValueError, match="move-option radius 4"):
        v.empty_cells(4)
    with pytest.raises(ValueError):                 # perception stays at 1 even though moves reach 3
        v.neighbours(3)


def test_occupant_is_limited_to_perception():
    g, (a, b), (v, _) = _grid(radius=1)
    with pytest.raises(ValueError, match="outside this locale's reach"):
        v.occupant((5, 2))                          # b's cell, three away
    assert v.occupant((3, 2)) is None


# ------------------------------------------------------------------------------------------- moves
def test_move_within_radius_is_allowed_and_stay_is_a_no_op():
    g, (a, _), (v, _) = _grid(radius=1)
    v.move_to(v.here())
    assert v.here() == (2, 2)
    v.move_to((3, 3))
    assert g.position_of(a) == (3, 3)


@pytest.mark.parametrize("cell, err", [
    ((7, 7), "outside this view's move radius"),   # far, in the grid (probe: teleport_far_in_grid)
    ((5, 2), "outside this view's move radius"),   # another agent's cell, far
    ("nowhere", "not a cell"),                     # garbage (probe: garbage_cell)
    ((1.5, 2), "not a cell"),
    ((1, 2, 3), "not a cell"),
])
def test_move_refusals(cell, err):
    g, (a, _), (v, _) = _grid(radius=1)
    with pytest.raises(ValueError, match=err):
        v.move_to(cell)
    assert g.position_of(a) == (2, 2)


def test_move_to_an_occupied_cell_in_reach_is_refused():
    g = Grid(5, 5)
    a, b = Agent("a"), Agent("b")
    g.place(a, (1, 1)); g.place(b, (2, 1))
    with pytest.raises(ValueError, match="occupied"):
        g.locale_for(a).move_to((2, 1))


def test_torus_moves_wrap_past_an_edge():
    g = Grid(10, 10, torus=True)
    a = Agent("a")
    g.place(a, (0, 0))
    v = g.locale_for(a, radius=1)
    v.move_to((-1, -1))                             # a neighbour across the corner
    assert g.position_of(a) == (9, 9)
    v.move_to((10, 10))                             # the same neighbour, written past the far edge
    assert g.position_of(a) == (0, 0)


def test_bounded_grid_refuses_off_grid_cells():
    g = Grid(5, 5, torus=False)
    a = Agent("a")
    with pytest.raises(ValueError, match="off the 5x5 grid"):
        g.place(a, (99, -3))                        # probe: off_grid_bounded
    g.place(a, (0, 0))
    with pytest.raises(ValueError, match="off the 5x5 grid"):
        g.locale_for(a).move_to((-1, 0))


def test_grid_stores_wrapped_plain_ints():
    class NumpyLikeInt:                             # anything operator.index accepts
        def __init__(self, v): self.v = v
        def __index__(self): return self.v
    g = Grid(10, 10, torus=True)
    a = Agent("a")
    g.place(a, (NumpyLikeInt(12), NumpyLikeInt(-1)))
    assert g.position_of(a) == (2, 9) and all(type(c) is int for c in g.position_of(a))


def test_move_radius_zero_perceives_but_never_moves():
    g, (a, _), (v, _) = _grid(radius=1, move_radius=0)
    assert len(v.neighbours()) == 0 and len(v.neighbour_cells()) == 8
    v.move_to((2, 2))                               # staying is allowed
    with pytest.raises(ValueError):
        v.move_to((3, 2))


def test_small_torus_keeps_duplicate_move_options():
    """On a torus smaller than the move neighbourhood the cells repeat; the list keeps them, so a model drawing
    rng.choice(empty_cells()) keeps its odds (the bound must not change any trajectory)."""
    g = Grid(4, 4, torus=True)
    a = Agent("a")
    g.place(a, (0, 0))
    v = g.locale_for(a, radius=1, move_radius=3)
    cells = v.empty_cells(3)
    assert len(cells) == 48 and len(set(cells)) == 15
    for c in set(cells):
        v.move_to(c)                                # every listed option is a legal move
        g.move(a, (0, 0))


def test_default_move_radius_is_the_perception_radius():
    _, _, (v, _) = _grid(radius=2)
    assert isinstance(v, LocaleView) and v.radius == 2 and v.move_radius == 2


def test_negative_radii_are_refused():
    g = Grid(5, 5)
    a = Agent("a")
    g.place(a, (0, 0))
    with pytest.raises(ValueError):
        g.locale_for(a, radius=-1)
    with pytest.raises(ValueError):
        g.locale_for(a, move_radius=-2)


# ------------------------------------------------------------------------------------------- models keep their moves
def test_schelling_mints_its_move_radius():
    from models.schelling import SchellingModel
    m = SchellingModel(width=12, height=12, seed=3)
    m.run(5)                                        # would raise if a move fell outside the minted reach
    census = m.agents[0].cap("census")
    assert census._locale.move_radius == census._move_radius


def test_sugar_view_moves_only_to_rule_m_candidates():
    from models.sugarscape import SugarscapeModel
    m = SugarscapeModel(n=60, width=20, height=20, seed=1)
    m.run(5)
    a = m.agents[0]
    view = a.cap("sugar")                          # the SugarView
    here = view.here()
    candidates = {c for c, *_ in view.look()}
    assert here in candidates
    far = ((here[0] + 7) % 20, (here[1] + 7) % 20)  # off every N/S/E/W ray
    with pytest.raises(ValueError, match="vision"):
        view.move_to(far)
    assert view.here() == here


# ------------------------------------------------------------------------------------------- Endo.js core (node)
JS = r"""
const { Grid, makeEndowment } = await import(process.argv[1] + "/ports/endojs/core/index.mjs");
const { SchellingModel } = await import(process.argv[1] + "/ports/endojs/models/schelling.mjs");
const out = {};
const t = (name, fn) => { try { out[name] = ["ok", JSON.stringify(fn() ?? null)]; } catch (e) { out[name] = [e.name, e.message]; } };
const g = new Grid(10, 10, true); const a = { kind: 0 }, b = { kind: 1 };
g.place(a, [2, 2]); g.place(b, [5, 2]);
const v = g.localeFor(a, 1, true, 3);
t("neighbours_over", () => v.neighbours(2));
t("empty_at_move", () => v.emptyCells(3).length);
t("empty_over", () => v.emptyCells(4));
t("move_far", () => v.moveTo([7, 7]));
t("move_garbage", () => v.moveTo("nowhere"));
t("fracAt_far", () => v.fracAt([8, 8], 0));
t("fracAt_in", () => v.fracAt([4, 2], 0));
t("move_ok", () => { v.moveTo([4, 4]); return g.positionOf(a); });
t("stay", () => { v.moveTo([4, 4]); return g.positionOf(a); });
const bg = new Grid(5, 5, false); const c = {};
t("place_offgrid", () => bg.place(c, [99, -3]));
t("torus_wrap", () => { const tg = new Grid(10, 10, true); const d = {}; tg.place(d, [0, 0]); tg.localeFor(d).moveTo([-1, -1]); return tg.positionOf(d); });
const e = makeEndowment({ x: 1 });
t("augment_clash", () => e.augmented({ x: 2 }));
t("replaced", () => e.replaced({ x: 3 }).get("x"));
t("replaced_missing", () => e.replaced({ y: 1 }));
t("schelling_runs", () => { const m = new SchellingModel({ seed: 5 }); m.recordBaseline(); for (let i = 0; i < 10; i++) m.step(); return m.ticks; });
const { SugarscapeModel } = await import(process.argv[1] + "/ports/endojs/models/sugarscape.mjs");
const { SugarscapeExchangeModel } = await import(process.argv[1] + "/ports/endojs/models/sugarscape_exchange.mjs");
for (const [tag, M, capName] of [["sugar", SugarscapeModel, "sugar"], ["resource", SugarscapeExchangeModel, "resource"]]) {
  const m = new M({ n: 40, width: 20, height: 20, seed: 1 });
  const ag = m.agents[0], view = ag.cap(capName), [hx, hy] = view.here();
  t(`${tag}_far`, () => view.moveTo([(hx + 7) % 20, (hy + 7) % 20]));       // off every N/S/E/W ray
  t(`${tag}_candidate`, () => { const c = view.look().find((x) => x[x.length - 1] > 0); if (c) view.moveTo(c[0]); return "moved"; });
}
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def js():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    r = subprocess.run([node, "--input-type=module", "-e", JS, str(ROOT)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


@pytest.mark.parametrize("case, kind, text", [
    ("neighbours_over", "RangeError", "perception radius 2"),
    ("empty_at_move", "ok", "47"),
    ("empty_over", "RangeError", "move-option radius 4"),
    ("move_far", "RangeError", "outside this view's move radius 3"),
    ("move_garbage", "TypeError", "not a cell"),
    ("fracAt_far", "RangeError", "move radius"),
    ("fracAt_in", "ok", ""),
    ("move_ok", "ok", "[4,4]"),
    ("stay", "ok", "[4,4]"),
    ("place_offgrid", "RangeError", "off the 5x5 grid"),
    ("torus_wrap", "ok", "[9,9]"),
    ("augment_clash", "TypeError", "already endowed with 'x'"),
    ("replaced", "ok", "3"),
    ("replaced_missing", "TypeError", "not endowed with 'y'"),
    ("schelling_runs", "ok", "10"),
    ("sugar_far", "RangeError", "not within this agent's vision"),
    ("sugar_candidate", "ok", "moved"),
    ("resource_far", "RangeError", "not within this agent's vision"),
    ("resource_candidate", "ok", "moved"),
])
def test_endojs_core(js, case, kind, text):
    got_kind, got_text = js[case]
    assert got_kind == kind, (case, js[case])
    assert text in got_text, (case, js[case])
