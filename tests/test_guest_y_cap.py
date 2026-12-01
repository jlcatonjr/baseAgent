"""The benchmark action "y N" is capped identically in all four WebAssembly guests: C (wasm/ccpp/src/guest.c), C++
(wasm/cxx/src/guest.cpp), Rust (wasm/rust/src/lib.rs) and Endo.js (wasm/endojs/guest.mjs).

"y N" makes a guest run an N-iteration integer-mix loop and post the result (wasm/bench/bench-compute.mjs). N comes
from the model's reply, which is untrusted, so before the cap a reply such as "y 4000000000" made a guest spin about
four billion times. Only wasmtime fuel bounded that, and the node path had no bound at all. The cap is a liveness
bound: Y_MAX_ITERS = 1,000,000, fifty times the benchmark's largest N, so the benchmark is unchanged.

Checks:
1. The parity check (all four guests, from source).
   - Each guest declares Y_MAX_ITERS = 1,000,000.
   - Each guest's "y" handler applies it to N before the loop.
2. The cap leaves the benchmark alone: it is at least 50 times the benchmark's W.
3. The Endo.js guest's behaviour, run in node with stub imports.
   - For N at, below and above the cap, the posted value equals a Python reference of the loop run min(N, cap)
     times.
   - A huge N returns promptly.
   - This check is skipped when node is absent.

The C, C++ and Rust guests compile only through their operator-run Wasm builds (generated bindings), so their
behaviour is checked there (wasm/scripts/, then wasm/bench/bench-compute.mjs), not in this file."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
CAP = 1_000_000
GUESTS = {
    "c": (REPO / "wasm/ccpp/src/guest.c", r"#define\s+Y_MAX_ITERS\s+([\d_]+)u?\b",
          r"if \(n > Y_MAX_ITERS\) n = Y_MAX_ITERS;", r"for \(uint32_t i = 0; i < n; i\+\+\)"),
    "cpp": (REPO / "wasm/cxx/src/guest.cpp", r"constexpr std::uint32_t Y_MAX_ITERS = ([\d_]+)u?;",
            r"if \(n > Y_MAX_ITERS\) n = Y_MAX_ITERS;", r"for \(std::uint32_t i = 0; i < n; \+\+i\)"),
    "rust": (REPO / "wasm/rust/src/lib.rs", r"const Y_MAX_ITERS: u32 = ([\d_]+);",
             r"nums\.next\(\)\.unwrap_or\(0\)\.min\(Y_MAX_ITERS\)", r"for _ in 0\.\.n"),
    "endojs": (REPO / "wasm/endojs/guest.mjs", r"export const Y_MAX_ITERS = ([\d_]+);",
               r"Math\.min\(nums\.length \? nums\[0\] : 0, Y_MAX_ITERS\)", r"for \(let i = 0; i < n; i\+\+\)"),
}


@pytest.mark.parametrize("lang", sorted(GUESTS))
def test_each_guest_declares_the_same_cap_and_applies_it_before_the_loop(lang):
    path, decl, clamp, loop = GUESTS[lang]
    src = path.read_text()
    m = re.search(decl, src)
    assert m and int(m.group(1).replace("_", "")) == CAP, f"{path.name}: Y_MAX_ITERS must be {CAP}"
    y_block = src[src.index("'y'") if "'y'" in src else src.index("121 /* 'y' */"):]
    c, lp = re.search(clamp, y_block), re.search(loop, y_block)
    assert c and lp and c.start() < lp.start(), f"{path.name}: the cap must be applied to N before the loop"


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


NODE_DRIVER = r"""
import { makeGuest } from %s;
const [x, y] = [3, 5];
const out = [];
for (const n of JSON.parse(process.argv[1])) {
  let posted = null;
  const g = makeGuest({
    "baseagent:abm/locale": { getView: () => ({ here: () => ({ x, y }), moveTo: () => {}, census: () => [0, 0] }) },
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
    ns = [0, 7, 20_000, CAP - 1, CAP, CAP + 1, 2_000_000_000]
    url = json.dumps((REPO / "wasm/endojs/guest.mjs").as_uri())
    r = subprocess.run(["node", "--input-type=module", "-e", NODE_DRIVER % url, json.dumps(ns)],
                       capture_output=True, text=True, timeout=120, cwd=REPO)
    assert r.returncode == 0, r.stderr[-2000:]
    got = {row["n"]: row for row in json.loads(r.stdout)}
    capped = mix(3, 5, CAP)
    for n in ns:
        assert got[n]["posted"] == (capped if n >= CAP else mix(3, 5, n)), n
    assert got[2_000_000_000]["ms"] < 5_000, "a huge N must run at most the cap's iterations"
