"""Acceptance gates for serve/telemetry.py (OP5 / A6 reference exporter + hooks + alert-rule defs).

These prove the reference behaviour AND its honest ceiling: the exporter ships only what the durable
ledger recorded, once each, fail-closed on a sink failure; the OTel-shaped hooks are no-ops observed only
by shape; the alert-rule defs are DATA validated by a fail-closed gate (RB2 binds them live, OOB). Nothing
here is a live collector, and no test asserts a residual is closed. No secret-shaped literal is committed;
id fixtures are built at runtime.
"""
import pytest

from serve.store import PersistentPolicyStore
from serve.telemetry import (
    AlertRule, AlertRuleError, DEFAULT_ALERT_RULES, InMemoryLedgerSink, LedgerExportError,
    LedgerExporter, NoopMetricsRecorder, NoopTracerHook, default_alert_rules,
    load_alert_rules, validate_alert_rules,
)

# built at runtime — never a committed secret/id-shaped literal
TENANT = "tenant-" + "0" * 4
AGENT = "agent-" + "1" * 4


def _store_with(n: int, *, tenant: str = TENANT) -> PersistentPolicyStore:
    store = PersistentPolicyStore(":memory:")
    for i in range(n):
        store.append_audit(tenant, AGENT, "ask", {"ok": True, "seq": i}, ts=float(i + 1))
    return store


# --- ledger shipping -------------------------------------------------------
def test_ships_all_events_once_in_ts_order():
    store = _store_with(3)
    sink = InMemoryLedgerSink()
    exporter = LedgerExporter(store, sink, tenant=TENANT)
    assert exporter.export() == 3
    assert [e["detail"]["seq"] for e in sink.received] == [0, 1, 2]
    assert [e["ts"] for e in sink.received] == sorted(e["ts"] for e in sink.received)
    assert exporter.shipped == 3


def test_cursor_advances_no_double_export():
    store = _store_with(2)
    sink = InMemoryLedgerSink()
    exporter = LedgerExporter(store, sink, tenant=TENANT)
    assert exporter.export() == 2
    # a second export with no new events ships nothing (cursor already past them)
    assert exporter.export() == 0
    assert len(sink.received) == 2
    # new events arrive -> only the new ones ship
    store.append_audit(TENANT, AGENT, "ask", {"ok": True, "seq": 99}, ts=100.0)
    assert exporter.export() == 1
    assert sink.received[-1]["detail"]["seq"] == 99
    assert len(sink.received) == 3


def test_fail_closed_on_sink_error_reships_no_drop():
    store = _store_with(2)

    class BoomSink:
        def __init__(self):
            self.calls = 0

        def emit(self, events):
            self.calls += 1
            raise RuntimeError("sink down")

    sink = BoomSink()
    exporter = LedgerExporter(store, sink)
    with pytest.raises(RuntimeError):
        exporter.export()
    assert exporter.cursor is None  # cursor did NOT advance
    assert exporter.shipped == 0
    # recover: a working sink re-ships the SAME events (at-least-once, no loss)
    good = InMemoryLedgerSink()
    exporter._sink = good  # swap in a healthy sink
    assert exporter.export() == 2
    assert len(good.received) == 2


def test_partial_ack_holds_cursor_at_acked_prefix():
    store = _store_with(3)

    class HalfSink:
        def emit(self, events):
            self.last = events
            return 1  # acknowledge only the first

    exporter = LedgerExporter(store, HalfSink())
    with pytest.raises(LedgerExportError):
        exporter.export()
    # cursor advanced only over the acked prefix; the tail re-ships
    assert exporter.shipped == 1
    good = InMemoryLedgerSink()
    exporter._sink = good
    assert exporter.export() == 2  # the two unacked events re-ship
    assert exporter.shipped == 3


def test_non_count_ack_is_rejected():
    store = _store_with(1)

    class BadSink:
        def emit(self, events):
            return "yes"  # not a count

    exporter = LedgerExporter(store, BadSink())
    with pytest.raises(LedgerExportError):
        exporter.export()
    assert exporter.cursor is None


# --- OTel-shaped hooks (no-op, observed by shape only) ---------------------
def test_metrics_recorder_counts_by_shape_and_exporter_uses_it():
    store = _store_with(2)
    metrics = NoopMetricsRecorder()
    exporter = LedgerExporter(store, InMemoryLedgerSink(), metrics=metrics)
    exporter.export()
    assert metrics.counters.get("ledger.events.shipped") == 2
    metrics.histogram("latency", 0.1)
    assert metrics.histograms == [("latency", 0.1)]


def test_tracer_hook_span_is_a_noop_context_manager():
    tracer = NoopTracerHook()
    with tracer.start_span("grant", agent=AGENT) as span:
        assert span.name == "grant"
        assert span.attributes["agent"] == AGENT


# --- alert-rule DEFINITIONS (data + fail-closed validate) ------------------
def test_default_rules_load_and_validate():
    rules = default_alert_rules()
    assert len(rules) == len(DEFAULT_ALERT_RULES)
    assert {r.id for r in rules} >= {"dlp-block-rate", "injection-hit", "entropy-anomaly"}
    for r in rules:
        assert isinstance(r, AlertRule)
        assert r.window > 0
        assert r.severity in ("info", "warning", "critical")


def test_malformed_rule_rejected_bad_severity():
    with pytest.raises(AlertRuleError):
        load_alert_rules([
            {"id": "x", "signal": "s", "threshold": 1, "window": 60, "severity": "meltdown"},
        ])


def test_malformed_rule_rejected_missing_field():
    with pytest.raises(AlertRuleError):
        load_alert_rules([{"id": "x", "signal": "s", "threshold": 1, "window": 60}])


def test_malformed_rule_rejected_unknown_field():
    with pytest.raises(AlertRuleError):
        load_alert_rules([
            {"id": "x", "signal": "s", "threshold": 1, "window": 60, "severity": "info", "bogus": 1},
        ])


def test_nonpositive_window_and_nonnumeric_threshold_rejected():
    with pytest.raises(AlertRuleError):
        validate_alert_rules([AlertRule("a", "s", 1, 0, "info")])
    with pytest.raises(AlertRuleError):
        validate_alert_rules([AlertRule("b", "s", "high", 60, "info")])  # type: ignore[arg-type]


def test_duplicate_ids_rejected_fail_closed():
    with pytest.raises(AlertRuleError):
        load_alert_rules([
            {"id": "dup", "signal": "s", "threshold": 1, "window": 60, "severity": "info"},
            {"id": "dup", "signal": "t", "threshold": 2, "window": 30, "severity": "warning"},
        ])


def test_bool_is_not_a_valid_threshold_or_window():
    # bool is an int subclass — the validator must reject it explicitly.
    with pytest.raises(AlertRuleError):
        validate_alert_rules([AlertRule("a", "s", True, 60, "info")])  # type: ignore[arg-type]
    with pytest.raises(AlertRuleError):
        validate_alert_rules([AlertRule("b", "s", 1, True, "info")])  # type: ignore[arg-type]


# --- bypass honesty (documents the ceiling) --------------------------------
def test_bypass_event_never_recorded_is_absent_from_export():
    """An 'ask' that never went through the host writes nothing to the ledger, so the exporter cannot
    ship it. This documents the ceiling: telemetry sees only host-mediated decisions; a reflection
    bypass leaves no trace. It bounds observability; it never closes T6 or host-as-TCB."""
    store = _store_with(1)
    sink = InMemoryLedgerSink()
    LedgerExporter(store, sink, tenant=TENANT).export()
    # only the one recorded event is present; no phantom bypass event appears
    assert len(sink.received) == 1
    assert all(e["event"] == "ask" for e in sink.received)
