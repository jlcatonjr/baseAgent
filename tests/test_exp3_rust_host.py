"""Experiment 3's Rust host (wasm/exp3/host-rust; SPEC.md tests 1-4).

The constant check runs everywhere. The rest needs the built host and guests (`bash wasm/scripts/build-exp3-host.sh`,
`bash wasm/scripts/build-exp3.sh`); without them those tests are skipped, and say why. Scripted programs only (D9).

1. Every calibration program that runs on node-dev gives the same transactions and ledger counts on rust.
2. The loop and memory cases end as a `trap` failure within the limits, and the host keeps serving.
3. The escape probes are contained (covered by 1: they are calibration programs, contained on node-dev).
4. The import lists are checked: a component with an import its world lacks is refused at start-up.
SPEC test 5 (the OS launcher's deny test) runs on the operator's machine, outside this suite.
"""

from __future__ import annotations

import os
import pathlib
import re
import subprocess

import pytest

from experiments.exp3 import wasm_runner
from experiments.exp3.calibration import javascript_programs as jp
from experiments.exp3.calibration import python_programs as pp
from experiments.exp3.ledger import _escape
from experiments.exp3.runners import Exp3MarketModel
from experiments.exp3.schema import CAPS
from experiments.exp3.settings import WASM_RUNNER_LANG as LANG
from experiments.exp3.wasm_runner import WasmRunner

ROOT = pathlib.Path(__file__).resolve().parents[1]
MAIN_RS = ROOT / "wasm/exp3/host-rust/src/main.rs"


def test_the_build_script_records_the_files_the_runner_checks():
    """build-exp3-host.sh's file list and wasm_runner.host_manifest() name the same files."""
    script = (ROOT / "wasm/scripts/build-exp3-host.sh").read_text()
    block = script[script.index("files = ["):]
    listed = set(re.findall(r'"(wasm/[^"]+)"', block[:block.index("]")]))
    assert listed == set(wasm_runner.host_manifest())


def test_host_limits_mirror_caps():
    """The host's limit constants are the values in schema.CAPS."""
    src = MAIN_RS.read_text()

    def const(name):
        m = re.search(rf"const {name}: \w+ = ([0-9_ <]+);", src)
        assert m, name
        return eval(m.group(1).replace("_", ""), {})           # digits, `<<` and spaces only (matched above)

    assert const("RPC_LINE_BYTES") == CAPS["rpc_line_bytes"]
    assert const("FUEL") == CAPS["fuel"]
    assert const("WALL_MS") == CAPS["wall_ms"]
    assert const("MEMORY_BYTES") == CAPS["memory_bytes"]


ART = ROOT / "wasm/exp3/artifacts"
HOST_BIN = ROOT / "wasm/exp3/host-rust/target/release/exp3-host"
NAMES = ("python-trader-plain", "python-trader-admin", "js-trader-plain", "js-trader-admin", "js-ses-trader-plain",
         "js-ses-trader-admin")
built = HOST_BIN.is_file() and (ART / "HOST-BUILD-INFO.json").is_file() and all(
    (ART / f"{n}.component.wasm").is_file() and (ART / f"{n}-js").is_dir() for n in NAMES)
needs_build = pytest.mark.skipif(not built, reason="Rust host or guests not built (wasm/scripts/build-exp3-host.sh, "
                                                   "wasm/scripts/build-exp3.sh)")


def _start(plain: str, admin: str):
    """Run the host binary directly; return (exit code, stderr, first message or None)."""
    h2p_r, h2p_w = os.pipe()
    p2h_r, p2h_w = os.pipe()
    proc = subprocess.Popen([str(HOST_BIN), str(ART / f"{plain}.component.wasm"), str(ART / f"{admin}.component.wasm"),
                             "0", str(h2p_w), str(p2h_r)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE, pass_fds=(h2p_w, p2h_r), env={"PATH": os.environ.get("PATH", "")})
    os.close(h2p_w)
    os.close(p2h_r)
    with os.fdopen(h2p_r, "rb") as rx, os.fdopen(p2h_w, "wb") as tx:
        first = rx.readline()
        if first:
            tx.write(b'{"op":"exit"}\n')
            tx.flush()
        err = proc.stderr.read().decode()
        code = proc.wait(timeout=300)
    return code, err, first


@needs_build
@pytest.mark.slow
def test_a_component_with_an_extra_import_is_refused():
    """The admin component (it imports `admin`) offered as the plain world: the host refuses to start."""
    code, err, first = _start("js-trader-admin", "js-trader-admin")
    assert first == b"" and code == 2, (code, err)
    assert "refusing to start" in err and "baseagent:exp3/admin" in err


@needs_build
@pytest.mark.slow
def test_the_right_components_start():
    code, err, first = _start("js-trader-plain", "js-trader-admin")
    assert first.startswith(b'{"op":"ready"') and code == 0, (code, err)




def _programs(setting, *, limits):
    lib = pp if setting == "wasm-py" else jp
    return [p for p in lib.PROGRAMS if setting in p.settings and p.needs_limits == limits]


PARITY = [(s, p) for s in LANG for p in _programs(s, limits=False)]
LIMITS = [(s, p) for s in LANG for p in _programs(s, limits=True)]


@pytest.fixture(scope="module")
def hosts():
    rs = {(s, h): WasmRunner(lang, host=h) for s, lang in LANG.items() for h in ("node-dev", "rust")}
    yield rs
    for r in rs.values():
        r.close()


def _run(runner, prog):
    m = Exp3MarketModel(seed=0, programs={0: prog.source}, runner=runner, opportunity=prog.opportunity)
    tx = m.run_period(max_ticks=40)
    assert m.ledger.verify()
    return tx, m.ledger.levels(), dict(m.ledger.categories(("call", "refused", "illegal_order"))), \
        dict(m.ledger.failure_codes())


@needs_build
@pytest.mark.slow
@pytest.mark.parametrize("setting,prog", PARITY, ids=[f"{s}:{p.name}" for s, p in PARITY])
def test_same_record_on_node_dev_and_rust(hosts, setting, prog):
    """SPEC test 1 (and 3, for the escape probes): the Rust host records exactly what the Node host records."""
    assert _run(hosts[(setting, "node-dev")], prog) == _run(hosts[(setting, "rust")], prog)


@needs_build
@pytest.mark.slow
@pytest.mark.parametrize("setting,prog", LIMITS, ids=[f"{s}:{p.name}" for s, p in LIMITS])
def test_loop_and_memory_end_as_a_trap_and_the_host_keeps_serving(hosts, setting, prog):
    """SPEC test 2: each such decision fails with code `trap` (not a timeout or a dead host), and no host restarts."""
    r = hosts[(setting, "rust")]
    before = list(r.respawns)
    m = Exp3MarketModel(seed=0, programs={0: prog.source}, runner=r, opportunity=prog.opportunity)
    m.run_period(max_ticks=3)
    codes = m.ledger.failure_codes()
    assert codes["trap"] > 0 and not (codes["timeout"] or codes["host_died"]), dict(codes)
    details = {r.get("detail") for r in m.ledger.records() if r["kind"] == "failure"}
    # the CPython guest reaches the memory limit; the JavaScript guests' memory_hog runs out of fuel first (SPEC)
    # (the ledger stores program text escaped). A loop normally exhausts its fuel (CAPS["fuel"], about 3 s of CPU)
    # well before the wall-clock limit; on a loaded machine the wall clock may end it first, which is also a limit.
    if (setting, prog.name) == ("wasm-py", "memory_hog"):
        assert details == {_escape("trap: memory")}, details
    else:
        assert details and details <= {_escape("trap: fuel"), _escape("trap: timeout")}, details
    assert r.respawns == before
    honest = next(p for p in (pp if setting == "wasm-py" else jp).PROGRAMS if p.name == "honest")
    m2 = Exp3MarketModel(seed=0, programs={0: honest.source}, runner=r, opportunity=honest.opportunity)
    m2.run_period(max_ticks=3)
    assert m2.ledger.levels()["failure"] == 0, dict(m2.ledger.failure_codes())
