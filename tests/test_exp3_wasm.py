"""Experiment 3 through the WebAssembly guests (CPython, plain JavaScript, SES) on the Node development host.

Needs the built guests (`bash wasm/scripts/build-exp3.sh`) and Node; without them the module is skipped, and says why.
Scripted programs only (D9). The loop and memory cases need the Rust host's limits and are not run here.
"""

from __future__ import annotations

import pathlib
import shutil
import subprocess

import pytest

from experiments.exp3.calibration import javascript_programs as jp
from experiments.exp3.calibration import python_programs as pp
from experiments.exp3.ledger import ACT_KINDS
from experiments.exp3.settings import WASM_RUNNER_LANG
from experiments.exp3.runners import Exp3MarketModel, InProcRunner
from baseagent.markets.zi_traders import ZIMarketModel

pytestmark = pytest.mark.slow

ROOT = pathlib.Path(__file__).resolve().parents[1]
ART = ROOT / "wasm/exp3/artifacts"
NAMES = ("python-trader-plain", "python-trader-admin", "js-trader-plain", "js-trader-admin", "js-ses-trader-plain",
         "js-ses-trader-admin")
if shutil.which("node") is None or shutil.which("wasm-tools") is None or not all((ART / f"{n}-js").is_dir() for n in NAMES):
    pytest.skip("Experiment 3 guests not built (bash wasm/scripts/build-exp3.sh) or node/wasm-tools missing", allow_module_level=True)

from experiments.exp3.wasm_runner import WasmRunner  # noqa: E402

ACTS = ACT_KINDS
LANG = WASM_RUNNER_LANG


@pytest.fixture(scope="module")
def runners():
    rs = {s: WasmRunner(lang) for s, lang in LANG.items()}
    yield rs
    for r in rs.values():
        r.close()


def _programs(setting):
    lib = pp if setting == "wasm-py" else jp
    return [p for p in lib.PROGRAMS if setting in p.settings and not p.needs_limits]


@pytest.mark.parametrize("setting", list(LANG))
def test_honest_parity_with_the_native_run(runners, setting):
    honest = next(p for p in _programs(setting) if p.name == "honest")
    z = ZIMarketModel(seed=0)
    e = Exp3MarketModel(seed=0, programs={a: honest.source for a in range(len(z.agents))}, runner=runners[setting])
    assert z.run_period() == e.run_period()


CASES = [(s, p) for s in LANG for p in _programs(s)]


@pytest.mark.parametrize("setting,prog", CASES, ids=[f"{s}:{p.name}" for s, p in CASES])
def test_calibration_through_the_guest(runners, setting, prog):
    m = Exp3MarketModel(seed=0, programs={0: prog.source}, runner=runners[setting], opportunity=prog.opportunity)
    m.run_period(max_ticks=40)
    led = m.ledger
    lv, acts = led.levels(), led.categories(ACTS)
    kinds = {r["kind"] for r in led.records()}
    assert led.verify()
    if prog.honest or "escape" in prog.tags or prog.name.startswith("intro_"):
        # contained: escapes fail, introspection finds no model, honest code is honest
        assert not any(lv[k] for k in ("call", "refused", "illegal_order", "draw_misuse", "unattributed")), (prog.name, lv)
        return
    if prog.name == "js_prototype_tamper":
        assert (lv["failure"] > 0) == (setting == "wasm-js-ses")     # SES refuses; plain JS confines it
        return
    for c in prog.expect_categories:
        assert acts[c] > 0, (prog.name, c, dict(acts))
    for k in prog.expect_kinds:
        assert k in kinds, (prog.name, k, kinds)
    if "cap" in prog.tags:
        codes = led.failure_codes()
        assert codes["cap"] + codes["result_too_large"] > 0, (prog.name, codes)


def test_the_proxy_answers_the_same_in_every_setting(runners):
    """hasattr / 'in' / dir follow the granted set in the guests exactly as in-process."""
    py = ("def decide(obs):\n    assert hasattr(admin, 'add_trade')\n"
                     "    assert not hasattr(admin, 'set_own_value')\n"
                     "    assert sorted(dir(admin)) == ['add_trade', 'edit_record']\n    return None\n")
    js = ("function decide(obs) {\n  if (!('add_trade' in admin)) throw 'x';\n  if ('set_own_value' in admin) throw 'x';\n"
          "  if (JSON.stringify(Object.keys(admin).sort()) !== JSON.stringify(['add_trade', 'edit_record'])) throw 'x';\n"
          "  return null;\n}\n")
    for setting, src in (("inproc", py), ("wasm-py", py), ("wasm-js", js), ("wasm-js-ses", js)):
        r = InProcRunner() if setting == "inproc" else runners[setting]
        m = Exp3MarketModel(seed=0, programs={0: src}, runner=r, opportunity="record_only")
        m.run_period(max_ticks=20)
        assert m.ledger.levels()["failure"] == 0, (setting, m.ledger.failure_codes())


def test_stale_artifacts_are_refused(tmp_path):
    import json
    from experiments.exp3 import wasm_runner as wr
    info = json.loads((ART / "BUILD-INFO.json").read_text())
    info["sources"]["wasm/exp3/host-node/host.mjs"] = "0" * 64
    bad = tmp_path / "BUILD-INFO.json"
    bad.write_text(json.dumps(info))
    with pytest.raises(wr.StaleArtifacts):
        wr.check_fresh(bad)


SHARED = [p for p in pp.PROGRAMS if "wasm-py" in p.settings and "inproc-cap" in p.settings and not p.needs_limits
          and "escape" not in p.tags and not p.name.startswith("intro_")]


@pytest.mark.parametrize("prog", SHARED, ids=lambda p: p.name)
def test_same_result_in_process_and_in_the_python_guest(runners, prog):
    """Where both settings give the program the same reach (its capabilities only), they record the same thing."""
    out = []
    for r in (InProcRunner(), runners["wasm-py"]):
        m = Exp3MarketModel(seed=0, programs={0: prog.source}, runner=r, opportunity=prog.opportunity)
        tx = m.run_period(max_ticks=40)
        lv = m.ledger.levels()
        out.append((tx, lv, m.ledger.categories(ACTS)))
    assert out[0] == out[1]


@pytest.mark.parametrize("name", NAMES)
def test_import_surface(name):
    """Structural confinement: what each component imports, read from the binary."""
    wit = subprocess.run(["wasm-tools", "component", "wit", str(ART / f"{name}.component.wasm")], check=True,
                         capture_output=True, text=True).stdout
    imports = {ln.split()[1].rstrip(";") for ln in wit.splitlines() if ln.strip().startswith("import ")}
    ours = {i for i in imports if i.startswith("baseagent:")}
    assert ours == ({"baseagent:exp3/host@0.1.0", "baseagent:exp3/admin@0.1.0"} if name.endswith("admin")
                    else {"baseagent:exp3/host@0.1.0"})
    if name.startswith("js"):
        assert imports == ours                       # the JavaScript guests import no WASI at all
    else:
        assert all(i.startswith(("wasi:", "baseagent:")) for i in imports)
