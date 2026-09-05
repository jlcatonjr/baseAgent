"""Acceptance gates for the failure-path OBSERVABILITY remediation (2026-W36).

Proves the harness can now tell the operator WHAT the model did: strict vs clamp-rescued accepts, the
three fallback CLASSES (free rate-limit vs BILLED backend-error vs parse-fail), the genuine-failure
DEGRADED signal (excludes free rate-limits), and opt-in raw-completion logging — all WITHOUT weakening
fail-closed or determinism. Zero spend (stub / fake caps only).
"""
import importlib.util
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from augment.llm_choice import request_value, request_choice  # noqa: E402
from augment.manager import CapabilityManager, Ask, AskError  # noqa: E402
from augment import validity as V                             # noqa: E402

_spec = importlib.util.spec_from_file_location("run_live", ROOT / "experiments" / "live" / "run_live.py")
R = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(R)


class _StrCap:
    """Duck-typed cap returning ONLY unwrap_or (a bare string stub) — no .is_ok. Exercises the legacy
    coarse path (SC2 graceful fallback)."""
    def __init__(self, answer): self._a = answer

    def ask(self, prompt):
        a = self._a
        return type("_R", (), {"unwrap_or": lambda self, d: a if a is not None else d})()


class _AskCap:
    """Cap returning a REAL Ask (ok or err) so the mediated error kind is visible to request_value."""
    def __init__(self, ask_obj): self._o = ask_obj

    def ask(self, prompt): return self._o


# -- C1: strict vs clamped accept ------------------------------------------------------------------
def test_strict_accept_is_ok():
    c = request_value(_StrCap("7"), 5, 10, default=lambda: 5, clamp=True)
    assert c.decided_by == "llm" and c.reason == "ok" and c.value == 7


def test_clamp_rescue_is_flagged_clamped_not_ok():
    c = request_value(_StrCap("999"), 5, 10, default=lambda: 5, clamp=True)
    assert c.decided_by == "llm" and c.value == 10 and c.reason == "clamped"  # accepted BUT flagged weak


def test_out_of_range_without_clamp_stays_out_of_range():
    c = request_value(_StrCap("999"), 5, 10, default=lambda: 5)   # legacy reason preserved
    assert c.decided_by == "default" and c.reason == "out-of-range"


# -- C1: mediated error kind surfaces on the fallback (only for a real Ask) ------------------------
def test_mediated_rate_limited_reason():
    c = request_value(_AskCap(Ask.err(AskError(AskError.RATE_LIMITED))), 5, 10, default=lambda: 5)
    assert c.decided_by == "default" and c.reason == "rate-limited"


def test_mediated_backend_unavailable_reason():
    c = request_value(_AskCap(Ask.err(AskError(AskError.BACKEND_UNAVAILABLE, "Timeout"))),
                      5, 10, default=lambda: 5)
    assert c.decided_by == "default" and c.reason == "backend-unavailable"


# -- C1/SC1: recorder observes but can NEVER change the decision -----------------------------------
def test_recorder_receives_bounded_raw_and_choice():
    seen = []
    request_value(_StrCap("x" * 5000 + "7"), 5, 10, default=lambda: 5, clamp=True,
                  recorder=lambda ch, raw: seen.append((ch.reason, len(raw))))
    assert seen and seen[0][1] <= 256           # raw bounded to the anti-DoS scan cap


def test_recorder_exception_is_swallowed_failclosed():
    def boom(ch, raw): raise RuntimeError("recorder blew up")
    c = request_value(_StrCap("7"), 5, 10, default=lambda: 5, recorder=boom)
    assert c.decided_by == "llm" and c.value == 7    # decision intact despite the throwing recorder


# -- C2: manager splits free rate-limit from BILLED backend-error; denials_by stays the sum --------
def test_manager_denials_by_kind_splits_free_from_billed():
    m = CapabilityManager(type("B", (), {"answer": lambda self, p: "2"})(), default_budget=1)
    cap = m.grant("a", budget=1)
    cap.ask("q")                       # 1 successful call → budget now 0
    r = cap.ask("q")                   # rate-limited (FREE — never reached backend)
    assert not r.is_ok and r.error.kind == AskError.RATE_LIMITED
    assert m.denials_by_kind("a").get("rate-limited") == 1
    assert m.calls_by("a") == 1        # the rate-limited call did NOT decrement into a new success

    mb = CapabilityManager(type("B", (), {"answer": lambda self, p: (_ for _ in ()).throw(TimeoutError())})())
    capb = mb.grant("b")
    rb = capb.ask("q")                 # backend raised → BILLED backend-unavailable
    assert not rb.is_ok and rb.error.kind == AskError.BACKEND_UNAVAILABLE
    assert mb.denials_by_kind("b").get("backend-unavailable") == 1
    assert mb.denials_by("b") == 1     # legacy total still equals the sum


# -- C6: genuine_failure_share ignores free rate-limits --------------------------------------------
def test_genuine_failure_share_excludes_rate_limits():
    # 10 provider-reaching calls: 4 ok + 4 clamped + 1 parse_fail + 1 backend_error; plus 100 free RLs.
    gfs = V.genuine_failure_share(strict_ok=4, clamped=4, parse_fail=1, backend_error=1)
    assert abs(gfs - 0.2) < 1e-9        # (1+1)/(4+4+1+1) — rate-limits are NOT in the denominator
    assert V.genuine_failure_share(strict_ok=0, clamped=0, parse_fail=0, backend_error=0) == 0.0


# -- C5: runner surfaces the class breakdown + quality fields --------------------------------------
def test_runner_reports_class_breakdown_and_quality():
    r = R.run_s3(R.stub_backend_factory(), [1, 2], 150, 30, 20)   # budget<<births ⇒ many free RLs
    for key in ("class_breakdown", "genuine_failure_share", "clamped_share", "reasons"):
        assert key in r
    c = r["class_breakdown"]
    assert c["strict_ok"] > 0                     # the stub answers "2" (in range) → strict ok
    assert r["genuine_failure_share"] == 0.0      # stub never fails at the provider
    assert c["rate_limited"] > 0                  # budget<<births ⇒ free rate-limits dominate
    assert "LOW-COVERAGE" in r["report"] and "DEGRADED" not in r["report"]   # under-spend, not failure


# -- C5/SC3: --log-raw writes bounded JSONL, opt-in --------------------------------------------------
def test_raw_logger_writes_jsonl(tmp_path):
    path = tmp_path / "raw.jsonl"
    factory, fh = R.make_raw_logger(str(path))
    try:
        R.run(["s3"], R.stub_backend_factory(), [1], 150, 20, 20,
              out_dir=tmp_path / "live", recorder=factory, meta={"provider": "stub"})
    finally:
        fh.close()
    lines = path.read_text().strip().splitlines()
    assert lines
    rec = json.loads(lines[0])
    assert {"tier", "seed", "decided_by", "reason", "value", "raw"} <= set(rec)
    assert rec["tier"] == "S3" and len(rec["raw"]) <= 256
    assert (tmp_path / "live" / "RUN_META.json").exists()
