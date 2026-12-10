"""Acceptance gates for serve/deploy/alert_binding.py (RB2 / A6 — reference AlertBinder).

These prove the reference behaviour AND its honest ceiling: the binder subscribes OP5's `AlertRule`
DEFINITIONS (imported from `serve.telemetry`, never redefined here) onto an INJECTED fake telemetry
stream and fires alerts to an INJECTED fake sink. It fires when a rule's windowed peak meets threshold,
stays silent below threshold, respects the window boundary, and is fail-closed on an unknown signal or a
malformed event. Nothing here is a live collector; no test asserts a residual is closed — RB2 BOUNDS T6
monitoring, it never closes T6 or host-as-TCB. No secret-shaped literal is committed; every fixture is
built at runtime.

Import is via the full serve.deploy path — serve/deploy/ modules are NOT re-exported from
serve/__init__ (consistent with egress_proxy.py et al.), so this doubles as the confirmation that no
__init__ change is needed.
"""
import pytest

# full-path import: confirms serve.deploy.alert_binding needs no serve/__init__ export
from serve.deploy.alert_binding import (
    Alert, AlertBinder, AlertBindingError, InMemoryAlertSink,
)
# the schema is OP5's — imported, never redefined
from serve.telemetry import AlertRule, AlertRuleError, default_alert_rules


# built at runtime — never a committed secret/token-shaped literal
SYNTHETIC_MARKER = "synthetic-" + "x" * 6  # non-secret stand-in for a "DLP hit" payload


def _rule(**kw) -> AlertRule:
    """Build one AlertRule from OP5's schema, with sane reference defaults."""
    base = dict(id="r", signal="s", threshold=1, window=60, severity="warning")
    base.update(kw)
    return AlertRule(**base)


def _event(signal: str, ts: float, value=None, **extra) -> dict:
    """A telemetry event dict shaped like the store.py audit row plus a metric value."""
    e = {"ts": ts, "signal": signal}
    if value is not None:
        e["value"] = value
    e.update(extra)
    return e


# --- schema binding --------------------------------------------------------
def test_binds_against_telemetry_alertrule_not_a_local_schema():
    # the binder consumes the exact OP5 dataclass; this test would fail if it redefined the schema
    rules = default_alert_rules()
    assert all(isinstance(r, AlertRule) for r in rules)
    binder = AlertBinder(rules, sink=InMemoryAlertSink())
    assert binder.watched_signals == frozenset(r.signal for r in rules)


def test_malformed_rule_set_rejected_at_construction_fail_closed():
    # a duplicate id is a malformed set — OP5's validator rejects the whole set (fail-closed).
    with pytest.raises(AlertRuleError):
        AlertBinder(
            [_rule(id="dup", signal="a"), _rule(id="dup", signal="b")],
            sink=InMemoryAlertSink(),
        )


# --- firing / silence ------------------------------------------------------
def test_fake_stream_fires_a_rule_alert_emitted_to_sink():
    sink = InMemoryAlertSink()
    binder = AlertBinder([_rule(id="rate-trip", signal="egress.ratelimit.trip", threshold=1)], sink=sink)
    # a fake stream with one trip event
    stream = [_event("egress.ratelimit.trip", ts=10.0, value=1, detail={"marker": SYNTHETIC_MARKER})]
    assert binder.run(stream) == 1
    assert len(sink.alerts) == 1
    fired = sink.alerts[0]
    assert isinstance(fired, Alert)
    assert fired.rule_id == "rate-trip"
    assert fired.observed >= fired.threshold
    assert fired.detail["marker"] == SYNTHETIC_MARKER  # non-secret synthetic payload carried through


def test_below_threshold_does_not_fire():
    sink = InMemoryAlertSink()
    binder = AlertBinder(
        [_rule(id="entropy", signal="egress.payload.entropy", threshold=7.5, comparison=">=")],
        sink=sink,
    )
    # a value under the threshold -> silent
    assert binder.consume(_event("egress.payload.entropy", ts=1.0, value=4.0)) == []
    assert sink.alerts == []
    # crossing the threshold -> fires
    fired = binder.consume(_event("egress.payload.entropy", ts=2.0, value=7.9))
    assert len(fired) == 1
    assert fired[0].severity == "warning"


def test_peak_in_window_aggregation_fires_on_the_high_observation():
    sink = InMemoryAlertSink()
    binder = AlertBinder([_rule(id="vol", signal="host.ask.rate", threshold=100, window=60)], sink=sink)
    assert binder.consume(_event("host.ask.rate", ts=1.0, value=50)) == []   # below
    fired = binder.consume(_event("host.ask.rate", ts=2.0, value=120))       # peak crosses
    assert len(fired) == 1
    assert fired[0].observed == 120


# --- window boundary -------------------------------------------------------
def _peak_rule():
    return _rule(id="peak", signal="host.ask.rate", threshold=100, window=60, comparison=">=")


def test_window_boundary_excludes_observation_at_exclusive_lower_bound():
    # window 60s, peak aggregation. A high observation at t=0 that fired must fall OUT of a later event's
    # window at exactly ts - window = 0.0 (exclusive lower bound), leaving only the low current value.
    sink = InMemoryAlertSink()
    binder = AlertBinder([_peak_rule()], sink=sink)
    assert len(binder.consume(_event("host.ask.rate", ts=0.0, value=150))) == 1  # fires alone
    sink.alerts.clear()
    # current event exactly `window` seconds later: t=0 value is AT the exclusive bound -> out of window.
    assert binder.consume(_event("host.ask.rate", ts=60.0, value=5)) == []
    assert sink.alerts == []


def test_window_boundary_includes_observation_just_inside():
    # a separate binder (fresh state): the current event lands just under `window` after the high value,
    # so the t=0 peak is still IN window (0.0 > 55.0 - 60 = -5.0) and the rule fires.
    sink = InMemoryAlertSink()
    binder = AlertBinder([_peak_rule()], sink=sink)
    assert len(binder.consume(_event("host.ask.rate", ts=0.0, value=150))) == 1
    sink.alerts.clear()
    fired = binder.consume(_event("host.ask.rate", ts=55.0, value=5))  # within 60s of t=0
    assert len(fired) == 1
    assert fired[0].observed == 150


# --- fail-closed on unknown / malformed ------------------------------------
def test_unknown_signal_fails_closed_raise():
    binder = AlertBinder([_rule(signal="known.signal")], sink=InMemoryAlertSink())
    with pytest.raises(AlertBindingError):
        binder.consume(_event("unknown.signal", ts=1.0, value=1))


def test_unknown_signal_fails_closed_quarantine_never_silent():
    sink = InMemoryAlertSink()
    binder = AlertBinder([_rule(signal="known.signal")], sink=sink, on_unknown="quarantine")
    # unknown signal is recorded for review, NOT silently dropped, and fires nothing
    assert binder.consume(_event("unknown.signal", ts=1.0, value=1)) == []
    assert sink.alerts == []
    assert len(binder.quarantined) == 1
    assert binder.quarantined[0]["event"]["signal"] == "unknown.signal"


def test_malformed_event_fails_closed():
    binder = AlertBinder([_rule(signal="s")], sink=InMemoryAlertSink())
    with pytest.raises(AlertBindingError):
        binder.consume({"signal": "s"})            # no ts
    with pytest.raises(AlertBindingError):
        binder.consume({"ts": 1.0})                # no signal
    with pytest.raises(AlertBindingError):
        binder.consume({"ts": True, "signal": "s"})  # bool ts is not numeric
    with pytest.raises(AlertBindingError):
        binder.consume(_event("s", ts=1.0, value="high"))  # non-numeric value


def test_bad_on_unknown_policy_rejected():
    with pytest.raises(AlertBindingError):
        AlertBinder([_rule()], sink=InMemoryAlertSink(), on_unknown="ignore")


# --- sink failure propagates (fail-closed) ---------------------------------
def test_sink_error_propagates_not_swallowed():
    class BoomSink:
        def emit(self, alert):
            raise RuntimeError("sink down")

    binder = AlertBinder([_rule(id="rt", signal="egress.ratelimit.trip", threshold=1)], sink=BoomSink())
    with pytest.raises(RuntimeError):
        binder.consume(_event("egress.ratelimit.trip", ts=1.0, value=1))


# --- each default rule kind fires on its own synthetic event ---------------
def test_each_default_rule_kind_fires_on_its_signal():
    rules = default_alert_rules()
    sink = InMemoryAlertSink()
    binder = AlertBinder(rules, sink=sink)
    # drive one over-threshold synthetic event per rule (value just past the threshold)
    fired_ids = set()
    for i, r in enumerate(rules):
        over = r.threshold + 1 if r.threshold >= 1 else r.threshold + 0.01
        fired = binder.consume(_event(r.signal, ts=1000.0 + i, value=over))
        for a in fired:
            fired_ids.add(a.rule_id)
    assert fired_ids == {r.id for r in rules}  # every reference monitor kind fired exactly once


# --- bypass honesty (documents the ceiling) --------------------------------
def test_no_event_means_no_alert_monitoring_bounds_never_closes():
    """A stream that emits nothing (e.g. an in-process reflection bypass that never touches the host and
    so produces no telemetry) fires no alert. Absence of alerts is NOT proof of no exfiltration — this
    BOUNDS T6 monitoring, it never closes T6 or host-as-TCB."""
    sink = InMemoryAlertSink()
    binder = AlertBinder(default_alert_rules(), sink=sink)
    assert binder.run(iter(())) == 0
    assert sink.alerts == []


# --- P1.3: out-of-order delivery ------------------------------------------
def test_late_out_of_order_event_excludes_newer_observations():
    """A late (older-ts) event must see only its own (ts-window, ts] window, NOT observations newer than
    itself — otherwise a real collector's out-of-order delivery causes spurious alerts. With the old
    front-pruned, upper-unbounded window the late event below would have peaked at 9 and fired."""
    binder = AlertBinder([_rule(threshold=5, window=10, comparison=">=")], sink=InMemoryAlertSink())
    assert binder.consume(_event("s", 100, 1)) == []            # peak {1} < 5 → silent
    fired = binder.consume(_event("s", 105, 9))                  # window (95,105]: {1,9} → 9 ≥ 5 → fires
    assert len(fired) == 1
    late = binder.consume(_event("s", 92, 1))                    # window (82,92]: only {1@92}; 9@105 is future
    assert late == []                                            # no spurious fire from a future observation
    assert binder.fired == 1
