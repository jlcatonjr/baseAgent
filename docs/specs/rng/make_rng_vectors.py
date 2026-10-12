"""Generate rng-vectors.json from CPython's `random` and check rng_reference.py against it draw for draw.

    python3 docs/specs/rng/make_rng_vectors.py           # write rng-vectors.json
    python3 docs/specs/rng/make_rng_vectors.py --check   # exit 1 unless the file regenerates byte-identically

Every integer output is a decimal string (ports in languages without big integers must not lose precision); every float
is given as float.hex (exact) and repr (Python's shortest round-trip text, which the v15 event stream uses).
The file names no Python version, so any CPython that implements these operations the same way regenerates it exactly.
"""
import json
import pathlib
import random
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from rng_reference import MT19937, substream_seed  # noqa: E402

OUT = pathlib.Path(__file__).resolve().parent / "rng-vectors.json"
S = str


def f(x):
    return {"hex": x.hex(), "repr": repr(x)}


def ops(seed):
    """The same operation script on a fresh generator; returns the list of (op, args, result)."""
    def script(g):
        out = []
        out += [("getrandbits", [32], S(g.getrandbits(32))) for _ in range(6)]
        out += [("random", [], f(g.random())) for _ in range(6)]
        for k in (1, 7, 31, 32, 33, 53, 64, 100):
            out.append(("getrandbits", [k], S(g.getrandbits(k))))
        for a, b in ((1, 100), (0, 0), (0, 1), (5, 2 ** 40), (-50, 50), (1, 2 ** 70)):
            out.append(("randint", [S(a), S(b)], S(g.randint(a, b))))
        seq = ["a", "b", "c", "d", "e", "f", "g"]
        out += [("choice", [seq], g.choice(seq)) for _ in range(3)]
        for n in (2, 10, 25):
            x = list(range(n)); g.shuffle(x)
            out.append(("shuffle", [S(n)], [S(v) for v in x]))
        return out
    return script


def experiment1_like(model_seed, n_traders=6, ticks=4):
    """Draws in Experiment 1's pattern: per-trader substreams (three random() for ZIP parameters, then randint bids)
    and the model's integer-seeded stream shuffling the activation order each tick."""
    def run(make):
        m = make(model_seed)
        subs = {aid: make(substream_seed(model_seed, aid)) for aid in range(n_traders)}
        out = []
        for aid, r in subs.items():
            out.append(("substream", [S(aid), "random x3"], [f(r.random()) for _ in range(3)]))
        for t in range(ticks):
            order = list(range(n_traders)); m.shuffle(order)
            out.append(("model.shuffle", [S(t)], [S(v) for v in order]))
            for aid in order:
                out.append(("substream.randint", [S(aid), "1", "200"], S(subs[aid].randint(1, 200))))
        return out
    return run


INT_SEEDS = [0, 1, 42, 101, -7, 2 ** 32 + 5, 12345678901234567890]
STR_SEEDS = [substream_seed(0, 0), substream_seed(42, 3), substream_seed(101, 17), substream_seed(42, ("harness", 3)), substream_seed(7, "trader-3"),
             "", "baseAgent"]


def build():
    cases = []
    for seed in INT_SEEDS + STR_SEEDS:
        want = ops(seed)(random.Random(seed))
        got = ops(seed)(MT19937(seed))
        assert want == got, f"reference differs from CPython for seed {seed!r}"
        cases.append({"seed": {"type": "int", "value": S(seed)} if isinstance(seed, int) else {"type": "str", "value": seed},
                      "ops": [{"op": o, "args": a, "result": r} for o, a, r in want]})
    scenarios = []
    for ms in (0, 42, 101):
        want = experiment1_like(ms)(random.Random)
        got = experiment1_like(ms)(MT19937)
        assert want == got, f"reference differs from CPython in the Experiment 1 pattern, seed {ms}"
        scenarios.append({"model_seed": S(ms), "n_traders": "6", "ticks": "4",
                          "steps": [{"op": o, "args": a, "result": r} for o, a, r in want]})
    return {"schema": "baseagent-rng-vectors/v1",
            "spec": "docs/specs/rng-cpython-mt19937.spec.md",
            "substream_seed": "f\"{model_seed}\\x00{key!r}\" (baseagent/model.py:72 at v0.1.0, 281a8de)",
            "note": "Each case runs its ops in order on ONE fresh generator seeded with `seed`; state carries from op to op.",
            "cases": cases, "experiment1_pattern": scenarios}


def main():
    text = json.dumps(build(), indent=1, ensure_ascii=False) + "\n"
    if "--check" in sys.argv:
        ok = OUT.exists() and OUT.read_text() == text
        print("rng-vectors.json:", "regenerates byte-identically" if ok else "DIFFERS")
        sys.exit(0 if ok else 1)
    OUT.write_text(text)
    print("wrote", OUT.name, len(text), "bytes; reference matches CPython on every draw")


if __name__ == "__main__":
    main()
