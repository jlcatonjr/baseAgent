"""test_parser_unification.py — merge gate for the v1-strict parser unification (report #12 / plan
parser-fix-test-first). Asserts ALL host parsers agree on the fixtures AND that the full python
pipeline (backend returns raw -> parse_index) rejects a chain-of-thought preamble.

Run: python3 experiments/battery/tests/test_parser_unification.py
Covers: (1) python llm_choice.parse_index/parse_int_in_range vs fixtures; (2) native + WASM host inline
parseIndexStrict + JS reference, 3-way identical vs fixtures (via node); (3) the P1 pipeline fallback.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))   # baseAgent (tests/->battery/->experiments/->repo)
sys.path.insert(0, REPO)
FX = json.load(open(os.path.join(HERE, "parse_index.fixtures.json")))
fails = 0


def _expect(c):
    return None if c["expect"] == "" else int(c["expect"])


# (1) python shared protocol parsers
from augment.llm_choice import parse_index, parse_int_in_range  # noqa: E402
for i, c in enumerate(FX):
    got = parse_index(c["raw"], c["n"])
    if got != _expect(c):
        fails += 1
        print(f"PY parse_index FAIL [{i}] {c['raw']!r} n={c['n']} exp={_expect(c)} got={got}", file=sys.stderr)
# parse_int_in_range mirrors parse_index over [0, n-1]
for i, c in enumerate(FX):
    got = parse_int_in_range(c["raw"], 0, c["n"] - 1)
    if got != _expect(c):
        fails += 1
        print(f"PY parse_int_in_range FAIL [{i}] {c['raw']!r} exp={_expect(c)} got={got}", file=sys.stderr)
print(f"(1) python parse_index/parse_int_in_range: {'PASS' if fails == 0 else 'FAIL'}")

# (2) JS 3-way (native host + wasm host + reference) vs fixtures — identical
js = r"""
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url"; import { resolve } from "node:path";
const nat = await import(pathToFileURL(resolve("experiments/battery/native_augmented_host.mjs")).href);
const wasm = await import(pathToFileURL(resolve("wasm/demo/model-hosts.mjs")).href);
const ref = await import(pathToFileURL(resolve("experiments/battery/tests/parse_index_ref.mjs")).href);
const fx = JSON.parse(readFileSync("experiments/battery/tests/parse_index.fixtures.json","utf8"));
let bad=0;
for (const c of fx){ const e=c.expect;
  const rn=nat.parseIndexStrict(c.raw,c.n), rw=wasm.parseIndexStrict(c.raw,c.n), rr=ref.parseIndex(c.raw,c.n);
  if(!(rn===e&&rw===e&&rr===e)){bad++;console.error("JS FAIL",JSON.stringify(c.raw),{e,rn,rw,rr});}}
console.log(bad===0 ? "JS-OK" : ("JS-FAIL "+bad)); process.exit(bad?1:0);
"""
r = subprocess.run(["node", "--input-type=module"], input=js, capture_output=True, text=True, cwd=REPO)
print(f"(2) native+wasm+ref JS 3-way: {r.stdout.strip() or r.stderr.strip()}")
if r.returncode != 0:
    fails += 1
    print(r.stderr.strip(), file=sys.stderr)

# (3) full python pipeline: RAW backend -> strict parse -> preamble must FALL BACK, bare int must be llm
import models.schelling as sch  # noqa: E402


class _RawStub:
    def __init__(self, t): self.t = t
    def ask(self, prompt):
        class R:
            is_ok = True
            def __init__(s, t): s.t = t
            def unwrap_or(s, d): return s.t
        return R(self.t)


m = sch.SchellingModel(width=8, height=8, density=0.80, threshold=0.55, seed=1)
target = next((a for a in m.agents if not a.happy() and a.cap("census").empty_cells()), None)


def _decided(text):
    llm = sch.LLMSchellingAgent(aid=901, kind=target.kind, threshold=0.55)
    llm.endowment = m.endow(census=target.cap("census"), rng=target.cap("rng"), model=_RawStub(text))
    llm.step()
    return llm.decided_by


pre = _decided("## Step 1: We need to")
bare = _decided("0")
p3_ok = (pre == "default" and bare == "llm")
if not p3_ok:
    fails += 1
    print(f"(3) PIPELINE FAIL: preamble->{pre} (want default), bare->{bare} (want llm)", file=sys.stderr)
print(f"(3) python pipeline preamble-fallback: {'PASS' if p3_ok else 'FAIL'} (preamble->{pre}, bare->{bare})")

print(f"\nPARSER UNIFICATION: {'ALL PASS' if fails == 0 else str(fails)+' FAILURES'}")
sys.exit(1 if fails else 0)
