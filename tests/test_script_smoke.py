"""Smoke tests for the script harness: one quick check per seam (ABM) and per language implementation of it.

Cheap on purpose; the rigorous tests are tests/test_script_seams.py and tests/test_script_harness.py.

Part A, per seam (Python, where script mode lives). Each of the five seams, in its real model:
  * script mode with an obedient stand-in LLM (it runs the card's code through the RNG tool): decisions are made by
    the card (`llm_decisions > 0`, none unusable) and each decision records its card hash;
  * script mode with a backend that answers nonsense: nothing is substituted (`no_decisions > 0`, `llm_decisions == 0`);
  * aligned draws run too.

Part B, per language. Only `cda.zi` (the Experiment 2 core, the v15 market's ZI-C/ZI-U trader) has implementations
that match Python draw for draw in every language (conformance/PROTOCOL.md). For each language the test runs that
port's own ZI trader and checks that its event-stream hash equals the hash of a Python run in which every trader is
in script mode and follows its card. In other words, an agent following the card behaves exactly like that language's
trader. A port whose binary is not built, or whose toolchain is missing, is skipped with the build command, except
where SCRIPT_SMOKE_REQUIRE_PORT names that port (conformance.yml's port job sets it to the port it just built): there
the cell fails instead, so CI can never pass it by skipping.

The other four seams have ports in C, C++, Rust, Julia and Endo.js, but those ports have no script mode, and their
runs are not expected to match Python bit for bit (viz/trace-schema.md, rule 5). Their cells are listed and skipped
with that reason, so the matrix shows what is and is not covered.
"""
import json
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from test_script_seams import Garbage, Obedient  # noqa: E402

from baseagent.markets.cda import v15  # noqa: E402
from baseagent.markets.cda.model import CDAMarketModel  # noqa: E402
from baseagent.markets.zi_traders import ZIMarketModel  # noqa: E402
from models.axtell_firms import AxtellModel, ModelParams  # noqa: E402
from models.schelling import SchellingModel  # noqa: E402
from models.sugarscape import SugarscapeModel  # noqa: E402

SYM = v15.WORLDS["symmetric"]

# seam -> (build a model from backend and llm_script options, advance it once)
SEAMS = {
    "zi.quote": (lambda b, o: ZIMarketModel(seed=3, llm_agents=True, backend=b, llm_prompt="script", llm_script=o),
                 lambda m: m.run_period()),
    "cda.zi": (lambda b, o: CDAMarketModel(SYM, institution="kevin_cda", c_min=10, v_max=110, seed=3, llm_agents=True,
                                           backend=b, llm_prompt="script", llm_script=o),
               lambda m: m.run_period()),
    "schelling.relocate": (lambda b, o: SchellingModel(width=12, height=12, seed=3, llm_agents=True, backend=b,
                                                       llm_prompt="script", llm_script=o),
                           lambda m: m.step()),
    "sugarscape.rule_m": (lambda b, o: SugarscapeModel(n=40, seed=3, llm_agents=True, backend=b, llm_prompt="script",
                                                       llm_script=o),
                          lambda m: m.run(2)),
    "axtell.firm": (lambda b, o: AxtellModel(seed=3, params=ModelParams(n_max=40), llm_agents=True, backend=b,
                                             llm_prompt="script", llm_script=o),
                    lambda m: m.run_period()),
}


# ---------------------------------------------------------------- Part A: per seam (Python)
@pytest.mark.parametrize("seam", sorted(SEAMS))
def test_seam_smoke_cards_decide(seam):
    build, advance = SEAMS[seam]
    m = build(Obedient(), {"tools": True})
    advance(m)
    assert m.llm_decisions > 0 and m.no_decisions == 0, (m.llm_decisions, m.no_decisions)
    shown = [a.last_script for a in m.agents if getattr(a, "last_script", None)]
    assert shown and all(s.seam == seam and len(s.card_sha256) == 64 for s in shown)


@pytest.mark.parametrize("seam", sorted(SEAMS))
def test_seam_smoke_unusable_reply_substitutes_nothing(seam):
    build, advance = SEAMS[seam]
    m = build(Garbage(), None)
    advance(m)
    assert m.no_decisions > 0 and m.llm_decisions == 0 and m.fallback_decisions == 0


@pytest.mark.parametrize("seam", sorted(SEAMS))
def test_seam_smoke_aligned_draws(seam):
    build, advance = SEAMS[seam]
    m = build(Obedient(), {"tools": True, "draws": "aligned"})
    advance(m)
    shown = [a.last_script for a in m.agents if getattr(a, "last_script", None)]
    assert shown and all(s.draws == "aligned" for s in shown)
    assert all(s.matched_rule for s in shown if s.decided_by == "llm")    # following the card = the rule's own value


# ---------------------------------------------------------------- Part B: per language
RUNS = ["symmetric ZI-C none 1 5", "lopsided ZI-U 5 7 5", "steep ZI-C none 42 1"]


def _script_mode_sha(line: str) -> str:
    """A Python v15 run with every trader in script mode, following its cda.zi card (obedient, RNG tool, live)."""
    world, arm, Q, seed, g = line.split()
    spec = v15.resolve_arm(arm)
    values, costs = v15.WORLDS[world]
    events = []

    def record(kind, fields):
        events.append({"e": len(events), "k": kind, **fields})

    m = CDAMarketModel((values, costs), institution="kevin_cda", strategies="ZI-U" if spec["unconstrained"] else "ZI-C",
                       seed=int(seed), grid_low=v15.GRID_LOW, grid_step=int(g), turns=v15.TURNS,
                       quiescence=v15.QUIESCENCE, Q=None if Q == "none" else int(Q),
                       initial_wealth=v15.INITIAL_WEALTH, recorder=record,
                       llm_agents=True, backend=Obedient(), llm_prompt="script", llm_script={"tools": True})
    record("start", {"world": world, "arm": spec, "Q": None if Q == "none" else int(Q), "seed": int(seed),
                     "periods": v15.PERIODS, "grid_step": int(g), "descending": False, "code": None})
    m.run(v15.PERIODS)
    assert m.llm_decisions > 0 and m.no_decisions == 0
    return v15.canonical_sha(events)


@pytest.fixture(scope="module")
def script_mode_shas():
    return {line: _script_mode_sha(line) for line in RUNS}


PORTS = json.loads((ROOT / "conformance" / "ports.json").read_text())["ports"]
CODE = json.dumps(json.loads((ROOT / "docs/specs/cda-v15-vectors/vectors.json").read_text())["recorded_code_identity"],
                  sort_keys=True, separators=(",", ":"))


def _runnable(name):
    argv = PORTS[name]["run"]
    exe = argv[0]
    if shutil.which(exe) is None and not (ROOT / exe).exists():
        return f"{exe} not available"
    for a in argv[1:]:
        if a.startswith("ports/") and not (ROOT / a).exists():
            return f"not built: {a} (build: {' '.join(PORTS[name]['build'] or [])})"
    return None


@pytest.mark.parametrize("port", sorted(PORTS))
def test_cda_zi_card_follower_matches_each_language(port, script_mode_shas):
    why = _runnable(port)
    if why:
        if os.environ.get("SCRIPT_SMOKE_REQUIRE_PORT") == port:
            pytest.fail(why)          # required here (conformance.yml's port job): never a skip
        pytest.skip(why)
    r = subprocess.run(PORTS[port]["run"], input="\n".join([CODE, *RUNS]) + "\n", capture_output=True, text=True,
                       cwd=ROOT, timeout=600)
    assert r.returncode == 0, r.stdout[-500:] + r.stderr[-500:]
    got = [ln.split()[0] for ln in r.stdout.splitlines() if ln.strip()]
    assert got == [script_mode_shas[line] for line in RUNS], f"{port}: stream hashes differ from the card follower's"


def _outcome(fn):
    try:
        fn()
    except pytest.fail.Exception:
        return "failed"
    except pytest.skip.Exception:
        return "skipped"
    return "passed"


@pytest.mark.parametrize("port", sorted(PORTS))
def test_required_port_fails_never_skips(port, monkeypatch):
    """The CI gate: a cell that cannot run fails when SCRIPT_SMOKE_REQUIRE_PORT is its port, and skips otherwise."""
    monkeypatch.setattr(sys.modules[__name__], "_runnable", lambda name: "not built: stand-in")
    run = lambda: test_cda_zi_card_follower_matches_each_language(port, {})    # noqa: E731
    monkeypatch.setenv("SCRIPT_SMOKE_REQUIRE_PORT", port)
    assert _outcome(run) == "failed"
    for other in ["", port.upper(), port + " ", *(p for p in PORTS if p != port)]:
        monkeypatch.setenv("SCRIPT_SMOKE_REQUIRE_PORT", other)
        assert _outcome(run) == "skipped", other
    monkeypatch.delenv("SCRIPT_SMOKE_REQUIRE_PORT")
    assert _outcome(run) == "skipped"


OTHER_LANGS = ["c", "cpp", "rust", "julia", "endojs"]


@pytest.mark.parametrize("seam", ["zi.quote", "schelling.relocate", "sugarscape.rule_m", "axtell.firm"])
@pytest.mark.parametrize("lang", OTHER_LANGS)
def test_other_seams_in_other_languages(seam, lang):
    pytest.skip(f"{seam} in {lang}: the port has no script mode and is not draw-identical to Python "
                "(viz/trace-schema.md rule 5); script mode is Python-only for this seam")
