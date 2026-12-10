"""P5: draw-level parity between Python models/cda and the JS wasm `cda` host world.

The side-by-side (wasm_cda_side_by_side.py) compares the two sides in distribution only, because Python draws from
random.Random substreams and the JS host from mulberry32 streams. This script removes that difference WITHOUT
changing models/cda: it builds `CDAMarketModel` (institution "harness") through a subclass that swaps in the JS
random generators —

* the model RNG (`model.rng`, which only drives `RandomActivation`'s shuffle) becomes the JS activation-order
  stream `mulberry32((seed ^ 0x5eedcda) >>> 0)`, whose `shuffle` is the JS Fisher-Yates
  (`for i = n-1..1: j = floor(r() * (i + 1)); swap`);
* each trader's substream (`rng_substream(aid)`) becomes the JS trader stream
  `mulberry32((seed ^ ((aid + 1) * 2654435761)) >>> 0)`, with `random()` = the mulberry32 float and
  `randint(a, b)` = `a + floor(random() * (b - a + 1))` (the JS `uniformInt`).

With the draws aligned, every period's transaction prices, efficiency, stop reason and tick count must be EQUAL on
both sides. Any mismatch is a semantic difference between the port and models/cda, not noise.

    python3 experiments/harness/wasm_cda_draw_parity.py [--seeds 20] [--periods 5] [--out <json>]
"""
from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from baseagent.model import RNGStream  # noqa: E402
from models.cda.model import CDAMarketModel  # noqa: E402

FIXTURE = ROOT / "experiments/harness/fixtures/cda_symmetric_schedule.json"
DEFAULT_OUT = ROOT / "experiments/harness/evidence/wasm_cda_draw_parity_2026-09-29.json"
M32 = 0xFFFFFFFF


def _imul(a: int, b: int) -> int:
    return (a * b) & M32


class Mulberry32:
    """wasm/demo/model-hosts.mjs `mulberry32`, bit for bit (all arithmetic mod 2^32)."""

    def __init__(self, seed: int) -> None:
        self.s = seed & M32

    def random(self) -> float:
        self.s = (self.s + 0x6D2B79F5) & M32
        s = self.s
        t = _imul(s ^ (s >> 15), 1 | s)
        t = ((t + _imul(t ^ (t >> 7), 61 | t)) & M32) ^ t
        return ((t ^ (t >> 14)) & M32) / 4294967296

    def randint(self, a: int, b: int) -> int:
        return a + int(self.random() * (b - a + 1))

    def choice(self, seq):
        return seq[int(self.random() * len(seq))]

    def shuffle(self, seq) -> None:
        for i in range(len(seq) - 1, 0, -1):
            j = int(self.random() * (i + 1))
            seq[i], seq[j] = seq[j], seq[i]


class JSStreamsCDAModel(CDAMarketModel):
    """`CDAMarketModel` drawing from the JS host's streams (test/evidence only; models/cda is unchanged)."""

    def rng_substream(self, key):
        return RNGStream(Mulberry32((self.seed ^ ((int(key) + 1) * 2654435761)) & M32))

    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        # Construction makes no model-RNG draw with the LLM tier off, so swapping it here is exact.
        self.rng = Mulberry32((self.seed ^ 0x5EEDCDA) & M32)


CDA_STRATEGIES = ("ZI-C", "ZI-U", "TAKE", "ZIP")      # the JS `mix`: these four cycled over population order


def python_strategies(strategy: str, n: int):
    return [CDA_STRATEGIES[i % 4] for i in range(n)] if strategy == "mix" else strategy


def python_records(fx: dict, strategy: str, seed: int, periods: int) -> list[dict]:
    n = len(fx["values"]) + len(fx["costs"])
    m = JSStreamsCDAModel((fx["values"], fx["costs"]), institution="harness", strategies=python_strategies(strategy, n),
                          seed=seed,
                          ceiling=fx["ceiling"], quiescence=fx["quiescence"], max_ticks=fx["max_ticks"])
    return [{"period": r["period"], "prices": r["prices"], "efficiency": r["efficiency"], "stop": r["stop"],
             "ticks": r["ticks"]} for r in m.run(periods)]


def js_records(strategy: str, seeds: int, periods: int) -> dict[int, list[dict]]:
    cmd = ["node", str(ROOT / "wasm/experiments/cda-stats.mjs"), "--fixture", str(FIXTURE), "--strategy", strategy,
           "--seeds", str(seeds), "--periods", str(periods), "--records"]
    out = json.loads(subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1])
    return {s["seed"]: s["records"] for s in out["per_seed"]}


def compare(strategy: str, seeds: int, periods: int) -> dict:
    fx = json.loads(FIXTURE.read_text())
    js = js_records(strategy, seeds, periods)
    mismatches, trades = [], 0
    for seed in range(seeds):
        py = python_records(fx, strategy, seed, periods)
        trades += sum(len(r["prices"]) for r in py)
        if py != js[seed]:
            first = next(i for i, (a, b) in enumerate(zip(py, js[seed])) if a != b) if len(py) == len(js[seed]) else None
            mismatches.append({"seed": seed, "first_differing_period": first})
    return {"strategy": strategy, "seeds": seeds, "periods_per_seed": periods, "trades_compared": trades,
            "identical_seeds": seeds - len(mismatches), "mismatches": mismatches}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--periods", type=int, default=5)
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    a = ap.parse_args()
    rows = [compare(s, a.seeds, a.periods) for s in ("ZI-C", "ZIP", "mix")]
    commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip() or None
    doc = {"schema": "baseagent-evidence/v1",
           "what": "P5: draw-level parity, Python models/cda (harness) vs the JS wasm cda world, with the JS random "
                   "streams injected into the Python model (test-only subclass; models/cda unchanged)",
           "commit": commit, "fixture": str(FIXTURE.relative_to(ROOT)),
           "compared": "per period: transaction prices (in order), efficiency, stop reason, tick count",
           "js_side": "wasm/experiments/cda-stats.mjs --records (cda world + Endo.js makeGuest in node)",
           "python_side": "experiments/harness/wasm_cda_draw_parity.py JSStreamsCDAModel",
           "rows": rows, "all_identical": all(not r["mismatches"] for r in rows)}
    pathlib.Path(a.out).write_text(json.dumps(doc, indent=1) + "\n")
    for r in rows:
        print(f"{r['strategy']:5} identical seeds {r['identical_seeds']}/{r['seeds']}  trades compared {r['trades_compared']}"
              f"  mismatches {r['mismatches'][:3]}")
    print(f"-> {a.out}")


if __name__ == "__main__":
    main()
