"""T1-7: the CPython generator specification (docs/specs/rng-cpython-mt19937.spec.md) and its vectors.

The vectors regenerate byte-identically from this interpreter's `random`; the self-contained reference
(docs/specs/rng/rng_reference.py) reproduces them; and baseAgent's own Model draws what the reference draws for the
same seeds and substream keys, so a port that passes the vectors reproduces baseAgent's Python draws."""
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
RNG = ROOT / "docs/specs/rng"
sys.path.insert(0, str(RNG))
from rng_reference import MT19937, substream_seed  # noqa: E402

from baseagent import Model  # noqa: E402


def test_vectors_regenerate_byte_identically():
    r = subprocess.run([sys.executable, str(RNG / "make_rng_vectors.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def _replay(g, op, args):
    if op == "getrandbits":
        return str(g.getrandbits(int(args[0])))
    if op == "random":
        x = g.random(); return {"hex": x.hex(), "repr": repr(x)}
    if op == "randint":
        return str(g.randint(int(args[0]), int(args[1])))
    if op == "choice":
        return g.choice(args[0])
    if op == "shuffle":
        x = list(range(int(args[0]))); g.shuffle(x); return [str(v) for v in x]
    raise AssertionError(op)


def test_reference_reproduces_every_vector():
    data = json.loads((RNG / "rng-vectors.json").read_text())
    for case in data["cases"]:
        s = case["seed"]
        g = MT19937(int(s["value"]) if s["type"] == "int" else s["value"])
        for step in case["ops"]:
            assert _replay(g, step["op"], step["args"]) == step["result"], (s, step)


def test_model_streams_equal_the_reference():
    for seed in (0, 42, 101):
        m = Model(seed=seed)
        ref = MT19937(seed)
        a, b = list(range(12)), list(range(12))
        m.rng.shuffle(a); ref.shuffle(b)
        assert a == b
        for key in (0, 5, ("harness", 3), "trader-3"):
            sub, rsub = m.rng_substream(key), MT19937(substream_seed(seed, key))
            assert [sub.random() for _ in range(5)] == [rsub.random() for _ in range(5)]
            assert [sub.randint(1, 300) for _ in range(20)] == [rsub.randint(1, 300) for _ in range(20)]
