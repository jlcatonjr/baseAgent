"""The benchmark action "y N" is capped identically in every WebAssembly guest that has one: C
(wasm/ccpp/src/guest.c), C++ (wasm/cxx/src/guest.cpp), Rust (wasm/rust/src/lib.rs), Endo.js (wasm/endojs/guest.mjs),
Python (wasm/python/guest.py) and Julia (wasm/julia/guest.jl).

"y N" makes a guest run an N-iteration compute loop and post the result (wasm/bench/bench-compute.mjs). N comes from
the model's reply, which is untrusted, so before the cap a reply such as "y 4000000000" made a guest spin about four
billion times. Only wasmtime fuel bounded that, and the node path had no bound at all. The cap is a liveness bound:
Y_MAX_ITERS = 1,000,000, fifty times the benchmark's largest N, so the benchmark is unchanged.

Checks:
1. The parity check (all six guests, from source).
   - Each guest declares Y_MAX_ITERS = 1,000,000.
   - Each guest's "y" handler applies it to N before the loop.
2. The cap leaves the benchmark alone: it is at least 50 times the benchmark's W.
3. The behaviour of the two guests that run outside their Wasm builds.
   - Endo.js runs in node, with stub imports; it is skipped when node is absent.
   - Python runs in a subprocess, with stub `wit_world` modules.
   - For N at, below and above the cap, the posted value equals a Python reference of the integer-mix loop run
     min(N, cap) times. That includes N = 3,000,000,000, where the guests agree because every N below 2^32 is
     parsed the same way.
   - A huge N returns promptly.

The C, C++, Rust and Julia guests compile only through their operator-run Wasm builds (generated bindings), so their
behaviour is checked there (wasm/scripts/, then wasm/bench/bench-compute.mjs), not in this file. Above 2^32 the
guests' existing number parsing differs (C and C++ wrap modulo 2^32, Rust drops the number, the others read it
whole), but every guest still runs at most Y_MAX_ITERS iterations."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
CAP = 1_000_000
NUM = r"([\d_]+)u?"
# guest -> (file, the cap's declaration, the y handler's start, a use of the cap in the handler, the loop)
GUESTS = {
    "c": ("wasm/ccpp/src/guest.c", rf"#define\s+Y_MAX_ITERS\s+{NUM}", r"a\s*==\s*'y'",
          r"\bY_MAX_ITERS\b", r"\bfor\s*\("),
    "cpp": ("wasm/cxx/src/guest.cpp", rf"constexpr\s+std::uint32_t\s+Y_MAX_ITERS\s*=\s*{NUM}\s*;", r"a\s*==\s*'y'",
            r"\bY_MAX_ITERS\b", r"\bfor\s*\("),
    "rust": ("wasm/rust/src/lib.rs", rf"const\s+Y_MAX_ITERS\s*:\s*u32\s*=\s*{NUM}\s*;", r"'y'\s*=>",
             r"\bY_MAX_ITERS\b", r"\bfor\s+_\s+in\b"),
    "endojs": ("wasm/endojs/guest.mjs", rf"export\s+const\s+Y_MAX_ITERS\s*=\s*{NUM}\s*;", r"case\s+121\b",
               r"\bY_MAX_ITERS\b", r"\bfor\s*\("),
    "python": ("wasm/python/guest.py", rf"^Y_MAX_ITERS\s*=\s*{NUM}\s*$", r"if\s+a\s*==\s*\"y\"",
               r"\bY_MAX_ITERS\b", r"\bfor\s+_\s+in\b"),
    # Julia applies the cap inside the call: bench(min(N, Y_MAX_ITERS)); no separate loop to order against.
    "julia": ("wasm/julia/guest.jl", rf"^const\s+Y_MAX_ITERS\s*=\s*{NUM}\s*$", r"c\s*==\s*0x79",
              r"\bbench\s*\(\s*min\s*\([^()]*\([^()]*\)\s*,\s*Y_MAX_ITERS\s*\)\s*\)", None),
}


@pytest.mark.parametrize("lang", sorted(GUESTS))
def test_each_guest_declares_the_same_cap_and_applies_it_before_the_loop(lang):
    rel, decl, start, use, loop = GUESTS[lang]
    src = (REPO / rel).read_text()
    m = re.search(decl, src, re.M)
    assert m and int(m.group(1).replace("_", "")) == CAP, f"{rel}: Y_MAX_ITERS must be {CAP:,}"
    h = re.search(start, src)
    assert h, f"{rel}: no 'y' handler found"
    block = src[h.end():h.end() + 1500]
    u = re.search(use, block)
    lp = re.search(loop, block) if loop else None
    assert u and (loop is None or (lp and u.start() < lp.start())), \
        f"{rel}: the 'y' handler must apply Y_MAX_ITERS before its loop"


def test_the_cap_leaves_the_benchmark_unchanged():
    w = int(re.search(r"\bW = ([\d_]+)", (REPO / "wasm/bench/bench-compute.mjs").read_text()).group(1).replace("_", ""))
    assert CAP >= 50 * w


def mix(x: int, y: int, n: int) -> int:
    """The guests' integer-mix loop (uint32 arithmetic), and the value they post: h % 1000."""
    m = 0xFFFFFFFF
    h = ((x * 73856093) & m) ^ ((y * 19349663) & m) ^ 0x9E3779B9
    for _ in range(n):
        h ^= (h << 13) & m
        h ^= h >> 17
        h ^= (h << 5) & m
        h = (h * 0x9E3779B1) & m
    return h % 1000


NS = [0, 7, 20_000, CAP - 1, CAP, CAP + 1, 2_000_000_000, 3_000_000_000]
X, Y = 3, 5


def check(rows):
    got = {row["n"]: row for row in rows}
    capped = mix(X, Y, CAP)
    for n in NS:
        assert got[n]["posted"] == (capped if n >= CAP else mix(X, Y, n)), n
    assert got[3_000_000_000]["ms"] < 5_000, "a huge N must run at most the cap's iterations"


NODE_DRIVER = r"""
import { makeGuest } from %s;
const out = [];
for (const n of JSON.parse(process.argv[1])) {
  let posted = null;
  const g = makeGuest({
    "baseagent:abm/locale": { getView: () => ({ here: () => ({ x: %d, y: %d }), moveTo: () => {}, census: () => [0, 0] }) },
    "baseagent:abm/rng": { getStream: () => ({ next: () => 0, intBelow: () => 0 }) },
    "baseagent:abm/market": { getHandle: () => ({ postBid: (p) => { posted = p; }, postAsk: () => {},
                                                  bestBid: () => null, bestAsk: () => null, myFill: () => null }) },
    "baseagent:abm/model-access": { getModel: () => ({ ask: () => `y ${n}` }) },
  });
  const t0 = performance.now();
  g.step();
  out.push({ n, posted, ms: performance.now() - t0 });
}
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_the_endojs_guest_runs_min_n_cap_iterations():
    url = json.dumps((REPO / "wasm/endojs/guest.mjs").as_uri())
    r = subprocess.run(["node", "--input-type=module", "-e", NODE_DRIVER % (url, X, Y), json.dumps(NS)],
                       capture_output=True, text=True, timeout=120, cwd=REPO)
    assert r.returncode == 0, r.stderr[-2000:]
    check(json.loads(r.stdout))


PY_DRIVER = r"""
import contextlib, json, sys, time, types
ns, guest, x, y = json.loads(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
state = {"reply": "", "posted": None}

class _H:                                              # a context-managed host handle
    def __init__(self, **kw): self.__dict__.update(kw)
    def __enter__(self): return self
    def __exit__(self, *a): return False

ww = types.ModuleType("wit_world"); ww.WitWorld = object
imp = types.ModuleType("wit_world.imports")
loc = types.ModuleType("wit_world.imports.locale"); loc.Cell = lambda a, b: (a, b)
loc.get_view = lambda: _H(here=lambda: types.SimpleNamespace(x=x, y=y), move_to=lambda c: None)
mk = types.ModuleType("wit_world.imports.market")
mk.get_handle = lambda: _H(post_bid=lambda p: state.__setitem__("posted", p), post_ask=lambda p: None)
ma = types.ModuleType("wit_world.imports.model_access")
ma.get_model = lambda: _H(ask=lambda prompt: state["reply"])
imp.locale, imp.market, imp.model_access = loc, mk, ma
sys.modules.update({"wit_world": ww, "wit_world.imports": imp, "wit_world.imports.locale": loc,
                    "wit_world.imports.market": mk, "wit_world.imports.model_access": ma})
import importlib.util
spec = importlib.util.spec_from_file_location("guest", guest); g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
out = []
for n in ns:
    state["reply"], state["posted"] = f"y {n}", None
    t0 = time.perf_counter(); g.WitWorld().step()
    out.append({"n": n, "posted": int(state["posted"]), "ms": (time.perf_counter() - t0) * 1000})
print(json.dumps(out))
"""


def test_the_python_guest_runs_min_n_cap_iterations():
    r = subprocess.run([sys.executable, "-I", "-c", PY_DRIVER, json.dumps(NS), str(REPO / "wasm/python/guest.py"),
                        str(X), str(Y)], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    check(json.loads(r.stdout))
