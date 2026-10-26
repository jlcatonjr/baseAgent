"""The Endo.js core refuses an augmentation beside a LocaleView that returns neighbour objects (1.1, as the Python core).

`ports/endojs/core/capability.mjs` marks an augmentation (`markAugmentation`) and space.mjs marks a view minted without
`expose`; `makeEndowment`, `augmented()` and `replaced()` refuse an endowment holding both. The marks are registry
symbols, so they hold across two copies of the module (the explorer vendors one), and a mark can only add a refusal.
Runs under node; skips when node is absent.
"""
import json
import pathlib
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]

JS = r"""
const [a, b] = await Promise.all([import(process.argv[1]), import(process.argv[2])]);   // two copies of the core
const out = {};
const tryIt = (f) => { try { f(); return "ok"; } catch (e) { return `${e.name}: ${e.message}`; } };
const grid = new a.Grid(5, 5), agent = new a.Agent("x");
grid.place(agent, [2, 2]);
const objView = grid.localeFor(agent, 1);                       // no expose: neighbours() returns agent objects
const factView = grid.localeFor(agent, 1, true, 1, { expose: ["kind"] });
const model = () => a.markAugmentation({ ask: () => "" });
out.refused = tryIt(() => a.makeEndowment({ locale: objView, model: model() }));
out.facets = tryIt(() => a.makeEndowment({ locale: factView, model: model() }));
out.plain = tryIt(() => a.makeEndowment({ locale: objView, rng: {} }));
out.augmented = tryIt(() => a.makeEndowment({ locale: objView }).augmented({ model: model() }));
out.replaced = tryIt(() => a.makeEndowment({ locale: factView, model: model() }).replaced({ locale: objView }));
out.otherCopy = tryIt(() => b.makeEndowment({ locale: objView, model: model() }));   // marks from copy a, checked by copy b
out.isAug = [a.isAugmentation(model()), b.isAugmentation(model()), a.isAugmentation({ ask: () => "" }), a.isAugmentation(null)];
out.afterFreeze = tryIt(() => a.markAugmentation(Object.freeze({ ask: () => "" })));
const wrapped = { ask: model().ask };                            // a wrapper is a new object: unmarked until marked again
out.wrapperUnmarked = tryIt(() => a.makeEndowment({ locale: objView, model: wrapped }));
out.wrapperMarked = tryIt(() => a.makeEndowment({ locale: objView, model: a.markAugmentation({ ask: wrapped.ask }) }));
out.keys = Object.keys(objView).includes("neighbours") && !Object.keys(objView).some((k) => k.includes("baseagent"));
Object.getOwnPropertyDescriptor = () => undefined;                // a later patch cannot hide a mark
out.patched = tryIt(() => a.makeEndowment({ locale: objView, model: model() }));
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def r():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    a = (ROOT / "ports/endojs/core/index.mjs").as_uri()
    b = (ROOT / "docs_src/explorer/endojs/core/index.mjs").as_uri()
    p = subprocess.run([node, "--input-type=module", "-e", JS, a, b], capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def test_augmentation_beside_an_object_view_is_refused(r):
    assert r["refused"].startswith("TypeError: an endowment holding an augmentation cannot hold a LocaleView")
    assert "'locale'" in r["refused"]


def test_facets_and_plain_agents_are_unaffected(r):
    assert r["facets"] == "ok" and r["plain"] == "ok"


def test_augmented_and_replaced_cannot_create_the_combination(r):
    assert r["augmented"].startswith("TypeError: an endowment holding an augmentation")
    assert r["replaced"].startswith("TypeError: an endowment holding an augmentation")


def test_marks_hold_across_copies_of_the_module(r):
    assert r["otherCopy"].startswith("TypeError: an endowment holding an augmentation")
    assert r["isAug"] == [True, True, False, False]


def test_marking_must_precede_hardening(r):
    assert r["afterFreeze"] == "TypeError: mark an augmentation before hardening it"


def test_a_wrapper_must_be_marked_again(r):
    assert r["wrapperUnmarked"] == "ok" and r["wrapperMarked"].startswith("TypeError")


def test_marks_are_not_enumerable_and_survive_a_later_patch(r):
    assert r["keys"] is True
    assert r["patched"].startswith("TypeError: an endowment holding an augmentation")
