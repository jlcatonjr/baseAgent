"""Differential test: the JS call-market clearing (wasm/demo/model-hosts.mjs `clearCall`) vs the Python reference
(models.cda.institutions.clear_call, P4) on random books.

Books are drawn with a narrow price range so equal quotes (ties) are common, owners are population indices in a
shuffled submission order (so the sort must carry them), Q ranges over None, 0, values below m* and above it, and
k over {0, 1/2, 1}. Only the default price_pair="breakeven" is ported to JS, so only it is compared. Offline and
fast: one node process clears every book. Skipped when node is absent.
"""
from __future__ import annotations

import json
import pathlib
import random
import shutil
import subprocess
from fractions import Fraction

import pytest

from models.cda.institutions import clear_call

ROOT = pathlib.Path(__file__).resolve().parents[1]
HOSTS = (ROOT / "wasm/demo/model-hosts.mjs").as_uri()
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")

NODE = f"""
import {{ clearCall }} from {json.dumps(HOSTS)};
let s = ""; process.stdin.on("data", (d) => (s += d)).on("end", () => {{
  const out = JSON.parse(s).map((c) => {{
    try {{ const r = clearCall(c.bids, c.asks, {{ Q: c.Q, k: c.k }}); return {{ ok: r }}; }}
    catch (e) {{ return {{ error: String(e.message) }}; }}
  }});
  process.stdout.write(JSON.stringify(out));
}});
"""


def js_clear(cases: list[dict]) -> list[dict]:
    r = subprocess.run(["node", "--input-type=module", "-e", NODE], input=json.dumps(cases),
                       capture_output=True, text=True, check=True, timeout=60)
    return json.loads(r.stdout)


def random_cases(n: int, seed: int = 20260929) -> list[dict]:
    rng = random.Random(seed)
    cases = []
    for _ in range(n):
        nb, ns = rng.randint(0, 12), rng.randint(0, 12)
        lo, hi = 1, rng.choice([4, 8, 20])                      # narrow ranges -> many ties
        bids = [[rng.randint(lo, hi), i] for i in range(nb)]
        asks = [[rng.randint(lo, hi), nb + j] for j in range(ns)]
        rng.shuffle(bids)
        rng.shuffle(asks)
        k = rng.choice([0, 0.5, 1])
        q = rng.choice([None, None, 0, 1, 2, 3, 5, 20])
        cases.append({"bids": bids, "asks": asks, "k": k, "Q": q})
    return cases


def test_js_clear_call_matches_python_on_random_books():
    cases = random_cases(600)
    got = js_clear(cases)
    truncated = 0
    for c, g in zip(cases, got):
        k = Fraction(c["k"]).limit_denominator(2)
        py = clear_call([tuple(b) for b in c["bids"]], [tuple(a) for a in c["asks"]], Q=c["Q"], k=k)
        assert "ok" in g, (c, g)
        js = g["ok"]
        assert js["mStar"] == py.m_star, c
        assert js["cleared"] == py.cleared, c
        assert (js["price"] is None) == (py.price is None), c
        if py.price is not None:
            assert js["price"] == float(py.price), c           # k in {0,1/2,1}: exact in binary floating point
        assert tuple(js["buyers"]) == py.buyers, c              # owners through the sort, population-order ties
        assert tuple(js["sellers"]) == py.sellers, c
        truncated += c["Q"] is not None and 0 < c["Q"] < py.m_star
    assert truncated >= 20, "the random books should exercise Q < m* (price on the untruncated marginal pair)"


def test_js_clear_call_refuses_bad_q_like_python():
    bad = [{"bids": [[5, 0]], "asks": [[3, 1]], "k": 0.5, "Q": -1},
           {"bids": [[5, 0]], "asks": [[3, 1]], "k": 0.5, "Q": 1.5},
           {"bids": [[5, 0]], "asks": [[3, 1]], "k": 1.5, "Q": None}]
    got = js_clear(bad)
    assert all("error" in g for g in got), got
    with pytest.raises(ValueError):
        clear_call([(5, 0)], [(3, 1)], Q=-1)
    with pytest.raises(ValueError):
        clear_call([(5, 0)], [(3, 1)], k=Fraction(3, 2))
