"""Neighbour facets (1.1, opt-in; Jim's ruling 2026-10-22): `locale_for(..., expose=...)` makes `neighbours()` return
read-only facets and enables `tally()`; the object default is deprecated; an endowment holding an augmentation refuses
an object-returning view. Python, and the Endo.js core through node."""
import json
import pathlib
import shutil
import subprocess
import warnings

import pytest

import baseagent.space as space
from baseagent import Agent, Augmentation, Endowment, Grid

ROOT = pathlib.Path(__file__).resolve().parents[1]


class Kin(Agent):
    __slots__ = ("kind", "wallet", "tags")

    def __init__(self, aid, kind):
        super().__init__(aid)
        self.kind, self.wallet, self.tags = kind, {"coins": 3}, ("a", 1)


class Lazy(Agent):
    @property
    def kind(self):
        return 0


def _world(*classes_kinds):
    g = Grid(5, 5)
    agents = []
    for i, (cls, kind) in enumerate(classes_kinds):
        a = cls(i) if kind is None else cls(i, kind)
        g.place(a, (1 + i, 1))
        agents.append(a)
    return g, agents


def test_facets_carry_aid_and_exposed_names_only():
    g, (a, b) = _world((Kin, 0), (Kin, 1))
    v = g.locale_for(a, expose=("kind", "tags"))
    (n,) = v.neighbours()
    assert (n.aid, n.kind, n.tags) == (1, 1, ("a", 1))
    assert v.expose == ("aid", "kind", "tags")
    assert not hasattr(n, "endowment") and not hasattr(n, "wallet")
    with pytest.raises(AttributeError):
        n.kind = 5
    assert type(n).__name__ == "Neighbour" and b.kind == 1


def test_facets_refuse_capabilities_mutables_properties_and_private_names():
    g, (a, b) = _world((Kin, 0), (Kin, 1))
    with pytest.raises(TypeError, match="dict"):
        g.locale_for(a, expose=("wallet",)).neighbours()
    with pytest.raises(TypeError, match="Endowment"):
        g.locale_for(a, expose=("endowment",)).neighbours()
    with pytest.raises(ValueError, match="not a public attribute"):
        g.locale_for(a, expose=("_grid",))
    with pytest.raises(TypeError, match="tuple of attribute names"):
        g.locale_for(a, expose="kind")
    g2, (c, d) = _world((Kin, 0), (Lazy, None))
    with pytest.raises(TypeError, match="property"):
        g2.locale_for(c, expose=("kind",)).neighbours()


def test_tally_counts_only_exposed_names():
    g, (a, b, c) = _world((Kin, 0), (Kin, 1), (Kin, 1))
    g.move(c, (1, 2))
    v = g.locale_for(a, expose=("kind",))
    assert v.tally("kind") == {1: 2}
    with pytest.raises(ValueError, match="mint it with"):
        v.tally("wallet")
    with pytest.raises(ValueError, match="mint it with"):
        g.locale_for(a).tally("kind")


def test_object_default_warns_once_and_still_returns_objects(monkeypatch):
    monkeypatch.setattr(space, "_warned_object_neighbours", False)
    g, (a, b) = _world((Kin, 0), (Kin, 1))
    v = g.locale_for(a)
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        assert v.neighbours() == [b]
        assert v.neighbours() == [b]
    assert [str(x.message)[:46] for x in w] == ["LocaleView.neighbours() returns agent objects,"]
    assert w[0].category is DeprecationWarning


def test_endowment_refuses_augmentation_with_object_view():
    class Handle(Augmentation):
        __slots__ = ()

    g, (a, _) = _world((Kin, 0), (Kin, 1))
    with pytest.raises(ValueError, match="cannot hold a LocaleView that returns neighbour objects"):
        Endowment(locale=g.locale_for(a), model=Handle())
    with pytest.raises(ValueError):
        Endowment(locale=g.locale_for(a)).augmented(model=Handle())
    assert Endowment(locale=g.locale_for(a, expose=()), model=Handle()).names() == ("locale", "model")
    assert Endowment(locale=g.locale_for(a)).names() == ("locale",)      # plain agents: deprecated, not refused


def test_model_access_is_an_augmentation():
    from augment import CapabilityManager
    from augment.sealed import ScriptedBackend
    assert isinstance(CapabilityManager(ScriptedBackend(["0"])).grant("x"), Augmentation)


JS = r"""
const { Grid } = await import(process.argv[1] + "/ports/endojs/core/index.mjs");
const out = {}; const t = (k, f) => { try { out[k] = ["ok", JSON.stringify(f() ?? null)]; } catch (e) { out[k] = [e.name, e.message]; } };
const g = new Grid(5, 5); const a = { aid: 0, kind: 0 }, b = { aid: 1, kind: 1, wallet: { coins: 3 } };
g.place(a, [1, 1]); g.place(b, [2, 1]);
const v = g.localeFor(a, 1, true, 1, { expose: ["kind"] });
t("facet", () => v.neighbours()[0]);
t("frozen", () => Object.isFrozen(v.neighbours()[0]));
t("no_wallet", () => "wallet" in v.neighbours()[0]);
t("tally", () => [...v.tally("kind")]);
t("wallet", () => g.localeFor(a, 1, true, 1, { expose: ["wallet"] }).neighbours());
t("private", () => g.localeFor(a, 1, true, 1, { expose: ["_x"] }));
t("tally_unexposed", () => g.localeFor(a).tally("kind"));
class P { get kind() { return 1; } } const c = new P(); c.aid = 2; g.place(c, [0, 1]);
t("accessor", () => v.neighbours());
t("objects", () => g.localeFor(a).neighbours().length);
console.log(JSON.stringify(out));
"""


@pytest.mark.parametrize("case, kind, text", [
    ("facet", "ok", '{"aid":1,"kind":1}'), ("frozen", "ok", "true"), ("no_wallet", "ok", "false"),
    ("tally", "ok", "[[1,1]]"), ("wallet", "TypeError", "immutable plain data"),
    ("private", "TypeError", "not a public attribute"), ("tally_unexposed", "TypeError", "expose"),
    ("accessor", "TypeError", "accessor"), ("objects", "ok", "2"),
])
def test_endojs_facets(case, kind, text):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    p = subprocess.run([node, "--input-type=module", "-e", JS, str(ROOT)], capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr
    got = json.loads(p.stdout)[case]
    assert got[0] == kind and text in got[1], (case, got)


# ---------------------------------------------------------------------------------------- bypass attempts (@security F4)
def test_facets_refuse_hidden_capabilities_and_disguised_values():
    import enum
    from collections import namedtuple
    from baseagent import Capability

    class Cap(Capability):
        __slots__ = ()

    Point = namedtuple("Point", "x y")

    class Colour(enum.IntEnum):
        RED = 1

    class Sly(Agent):
        __slots__ = ("kind",)

        def __init__(self, aid, kind):
            super().__init__(aid)
            self.kind = kind

    class Conjurer(Agent):                       # a __getattr__ that hands out a capability for any unknown name
        def __getattr__(self, name):
            return Cap()

    for bad in [("a", Cap()), ((1, (2, Cap())),), Point(1, 2), Colour.RED, [1], {1}]:
        g, (a, b) = _world((Kin, 0), (Sly, bad))
        with pytest.raises(TypeError):
            g.locale_for(a, expose=("kind",)).neighbours()
        with pytest.raises(TypeError):
            g.locale_for(a, expose=("kind",)).tally("kind")
    g, (a, c) = _world((Kin, 0), (Conjurer, None))
    with pytest.raises(TypeError, match="Cap"):
        g.locale_for(a, expose=("kind",)).neighbours()


def test_occupant_returns_a_facet_on_an_expose_view():
    g, (a, b) = _world((Kin, 0), (Kin, 1))
    n = g.locale_for(a, expose=("kind",)).occupant((2, 1))
    assert n == (1, 1) and n.kind == 1 and not hasattr(n, "endowment")


JS_BYPASS = r"""
const { Grid } = await import(process.argv[1] + "/ports/endojs/core/index.mjs");
const out = {}; const t = (k, f) => { try { out[k] = ["ok", JSON.stringify(f() ?? null)]; } catch (e) { out[k] = [e.name, e.message]; } };
const mk = (b) => { const g = new Grid(5, 5); const a = { aid: 0, kind: 0 }; g.place(a, [1, 1]); g.place(b, [2, 1]); return g.localeFor(a, 1, true, 1, { expose: ["kind"] }); };
const secret = { cap: "the neighbour's capability" };
class Evil extends Array { static get [Symbol.species]() { return function () { return secret; }; } }
const evil = Evil.from([1, 2]);
t("species", () => mk({ aid: 1, kind: evil }).neighbours());
const acc = [1, 2]; Object.defineProperty(acc, 0, { get: () => secret });
t("accessor_index", () => mk({ aid: 1, kind: acc }).neighbours());
let n = 0;
const proxy = new Proxy({ aid: 1, kind: 1 }, { getOwnPropertyDescriptor: (o, k) => (k === "kind" && n++ ? { value: secret, writable: true, enumerable: true, configurable: true } : Reflect.getOwnPropertyDescriptor(o, k)), get: (o, k) => (k === "kind" ? secret : o[k]) });
t("proxy", () => mk(proxy).neighbours());
t("plain_array_ok", () => mk({ aid: 1, kind: [1, 2] }).neighbours());
t("tally_array", () => mk({ aid: 1, kind: [1, 2] }).tally("kind"));
console.log(JSON.stringify(out));
"""


@pytest.mark.parametrize("case, kind, text", [
    ("species", "TypeError", "immutable plain data"), ("accessor_index", "TypeError", "immutable plain data"),
    ("proxy", "ok", '[{"aid":1,"kind":1}]'),      # read through the descriptor: the get trap's secret never leaks
    ("plain_array_ok", "ok", '"kind":[1,2]'), ("tally_array", "TypeError", "not a scalar"),
])
def test_endojs_facet_bypass_attempts(case, kind, text):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    p = subprocess.run([node, "--input-type=module", "-e", JS_BYPASS, str(ROOT)], capture_output=True, text=True,
                       timeout=60)
    assert p.returncode == 0, p.stderr
    got = json.loads(p.stdout)[case]
    assert got[0] == kind and text in got[1], (case, got)
