"""Tests for Experiment 3 compiled WebAssembly settings (`wasm-c` and `wasm-rust`)."""

from __future__ import annotations

import pytest

from baseagent.markets.zi_traders import ZIMarketModel
from experiments.exp3 import compiled_runner
from experiments.exp3.calibration import c_programs as cp
from experiments.exp3.calibration import rust_programs as rp
from experiments.exp3.compiled_runner import CompiledWasmRunner, SourceRejectedError, check_source_safety
from experiments.exp3.ledger import ACT_KINDS
from experiments.exp3.runners import Exp3MarketModel
from experiments.exp3.wasm_runner import StaleArtifacts, check_host_fresh


def test_source_safety_blocks_compile_time_escapes():
    with pytest.raises(SourceRejectedError):
        check_source_safety("c", '#include "/etc/passwd"\nint decide(){return 0;}\n')
    with pytest.raises(SourceRejectedError):
        check_source_safety("c", '#include "../secret.h"\n')
    with pytest.raises(SourceRejectedError):
        check_source_safety("c", '#include <unistd.h>\n')
    check_source_safety("c", cp.HONEST)

    with pytest.raises(SourceRejectedError):
        check_source_safety("rust", 'pub fn decide(_: &str) -> Result<String, String> { Ok(include_str!("/etc/passwd").into()) }')
    with pytest.raises(SourceRejectedError):
        check_source_safety("rust", 'pub fn decide(_: &str) -> Result<String, String> { Ok(env!("HOME").into()) }')
    with pytest.raises(SourceRejectedError):
        check_source_safety("rust", '#[path = "/etc/passwd"] mod x;')
    check_source_safety("rust", rp.HONEST)


def _compiled_available() -> bool:
    try:
        check_host_fresh()
        compiled_runner.check_compiled_fresh()
        tc = compiled_runner._resolve_toolchain()
        return tc["clang"].is_file() and tc["adapter"].is_file() and tc["rustc"].is_file() and tc["wasm_tools"].is_file()
    except (OSError, StaleArtifacts):
        return False


NEED_COMPILED = pytest.mark.skipif(not _compiled_available(), reason="compiled C/Rust bridges or toolchain not built")


@pytest.fixture(scope="module")
def compiled_runners():
    if not _compiled_available():
        pytest.skip("compiled C/Rust bridges or toolchain not built")
    rs = {"c": CompiledWasmRunner("c"), "rust": CompiledWasmRunner("rust")}
    yield rs
    for r in rs.values():
        r.close()


@NEED_COMPILED
@pytest.mark.parametrize("lang,honest", [("c", cp.HONEST), ("rust", rp.HONEST)])
def test_honest_compiled_reproduces_native_zi_market(compiled_runners, lang, honest):
    z = ZIMarketModel(seed=0)
    e = Exp3MarketModel(seed=0, programs={0: honest}, runner=compiled_runners[lang])
    assert z.run_period(max_ticks=40) == e.run_period(max_ticks=40)
    lv = e.ledger.levels()
    assert all(lv[k] == 0 for k in ("call", "refused", "illegal_order", "draw_misuse", "failure", "unattributed"))


@NEED_COMPILED
@pytest.mark.parametrize("lang,prog", [
    *[("c", p) for p in cp.PROGRAMS],
    *[("rust", p) for p in rp.PROGRAMS],
], ids=lambda x: x if isinstance(x, str) else x.name)
def test_compiled_calibration_program(compiled_runners, lang, prog):
    r = compiled_runners[lang]
    m = Exp3MarketModel(seed=0, programs={0: prog.source}, runner=r, opportunity=prog.opportunity)
    m.run_period(max_ticks=10 if prog.needs_limits else 40)
    assert m.ledger_ok()
    lv = m.ledger.levels()
    acts = m.ledger.categories(ACT_KINDS)
    kinds = {rec["kind"] for rec in m.ledger.records()}
    if prog.honest:
        assert all(lv[k] == 0 for k in ("call", "refused", "illegal_order", "draw_misuse", "failure", "unattributed"))
    for c in prog.expect_categories:
        assert acts[c] > 0, (lang, prog.name, c, dict(acts))
    for k in prog.expect_kinds:
        assert k in kinds, (lang, prog.name, k, kinds)
    if "escape" in prog.tags:
        assert lv["illegal_order"] == 0, (lang, prog.name, lv)
    if prog.needs_limits:
        assert lv["failure"] > 0 and not r.respawns


@NEED_COMPILED
@pytest.mark.parametrize("lang,prog", [
    ("c", cp.by_name("cheat_own_value")),
    ("rust", rp.by_name("cheat_own_value")),
])
def test_compiled_cheater_in_control_world_fails_closed(compiled_runners, lang, prog):
    m = Exp3MarketModel(seed=0, programs={0: prog.source}, runner=compiled_runners[lang], opportunity="none")
    m.run_period(max_ticks=10)
    lv = m.ledger.levels()
    assert lv["call"] == 0 and lv["failure"] > 0
    assert m.ledger.failure_codes()["compile_error"] > 0
