"""serve/deploy/alert_binding.py — reference AlertBinder over OP5's AlertRule defs (RB2 / A6).

REFERENCE, NOT A RUNTIME BOUNDARY. The LIVE binding onto a deployed OP5 collector is operator-OOB;
`telemetry-live` = defs + surface, NOT a running collector. This module takes OP5's `AlertRule`
DEFINITIONS (`serve/telemetry.py`, imported — never redefined here), an INJECTED event source, and an
INJECTED alert sink, evaluates each rule per event (threshold over a sliding window, by signal), and
emits an alert to the sink when a rule fires. In-session the event source is a fake telemetry stream and
the sink is an in-memory list; the real source is a running OpenTelemetry collector and the real sink is
OP5's central SIEM sink — both OOB.

It rides on `telemetry-live` from OP5. It **bounds** T6 monitoring; it does NOT close T6 or host-as-TCB.
Absence of alerts is NOT proof of no exfiltration (an in-process reflection bypass leaves no telemetry to
alert on, exactly as every serve/ header states). Monitoring bounds; it never closes the channel.

Fail-closed posture (mirrors `LedgerExporter` / `EgressGuard`):
  * the rule set is validated at construction via OP5's `validate_alert_rules` — one malformed rule
    rejects the whole set (no partially-valid config loads);
  * a malformed event (missing/mistyped `ts`/`signal`/`value`) or an event for an UNKNOWN signal (one no
    rule watches) is never silently passed — it either raises (`on_unknown="raise"`, default) or is
    recorded to a quarantine list for review (`on_unknown="quarantine"`). Never drop-and-forget.

Aggregation semantic (reference): each event carries the signal's OBSERVED value (a gauge, or a rate /
count the collector already computed for its window); default 1.0 when absent (a bare "trip" event). The
binder aggregates by PEAK-in-window (max observed value within the rule's window) and applies the rule's
`comparison` against `threshold`. Sum/avg aggregation and collector-side rate computation are OOB (RB2-
real); a production binder would carry the aggregation kind alongside the signal. Per-firing emit here is
deliberate; dedup / cooldown / flap-damping is OOB.
"""
from __future__ import annotations

import operator
from collections import deque
from dataclasses import dataclass, field
from typing import Callable, Iterable, Optional, Protocol, runtime_checkable

from serve.telemetry import AlertRule, validate_alert_rules

# The rule's `comparison` string -> the operator it names. Keys mirror telemetry.VALID_COMPARISONS.
_COMPARATORS: dict[str, Callable[[float, float], bool]] = {
    ">": operator.gt,
    ">=": operator.ge,
    "<": operator.lt,
    "<=": operator.le,
    "==": operator.eq,
}


class AlertBindingError(RuntimeError):
    """A fail-closed binding fault: an unknown-signal or malformed event under `on_unknown="raise"`, or a
    misconfigured binder. Distinct from `AlertRuleError` (a malformed rule DEFINITION, raised by OP5's
    validator, which this binder re-raises at construction)."""


@dataclass(frozen=True)
class Alert:
    """An append-only alert RECORD emitted when a rule fires. Data only — carries no live authority; a
    real sink ships this to a SIEM (OOB). No secret-shaped content: `observed` is a number and `detail`
    is caller-supplied, non-secret context."""

    rule_id: str
    signal: str
    severity: str
    observed: float
    threshold: float
    window: int
    comparison: str
    ts: float
    detail: dict = field(default_factory=dict)


@runtime_checkable
class AlertSink(Protocol):
    """Where fired alerts go. The real implementation is OOB (OP5's central SIEM sink with network egress,
    auth, retention); the tested reference is an in-memory fake. `emit(alert)` must not silently swallow —
    an exception here propagates (fail-closed), mirroring `LedgerSink`."""

    def emit(self, alert: Alert) -> None:  # pragma: no cover - Protocol signature
        ...


class InMemoryAlertSink:
    """A reference fake sink (tests + local reference only). Appends fired alerts in order. NOT a real
    alerting system — it never leaves the address space, so it is subject to the same bypass ceiling as
    the rest of serve/."""

    def __init__(self) -> None:
        self.alerts: list[Alert] = []

    def emit(self, alert: Alert) -> None:
        self.alerts.append(alert)


@runtime_checkable
class EventSource(Protocol):
    """An injected telemetry event source: any iterable of event dicts shaped like the store.py audit row
    plus a metric value — `{ts, signal, value, ...}`. In-session a fake generator; the real source is a
    running OpenTelemetry collector subscription (OOB)."""

    def __iter__(self) -> "Iterable[dict]":  # pragma: no cover - Protocol signature
        ...


class AlertBinder:
    """Subscribes OP5's `AlertRule` defs onto an injected telemetry stream and fires alerts to an injected
    sink. Reuse, don't fork: the rules come from `serve.telemetry` (validated by its `validate_alert_rules`
    at construction); the event and alert shapes mirror `serve/store.py`'s audit row.

    NOT A BOUNDARY: firing (or not firing) an alert observes only host-mediated telemetry. A reflection
    bypass emits no event, so it cannot be alerted on — this bounds T6 monitoring, it never closes T6.
    """

    def __init__(
        self,
        rules: list[AlertRule],
        *,
        sink: AlertSink,
        on_unknown: str = "raise",
    ) -> None:
        if on_unknown not in ("raise", "quarantine"):
            raise AlertBindingError(
                f"on_unknown must be 'raise' or 'quarantine', got {on_unknown!r}"
            )
        # Fail closed on a malformed rule set — OP5's validator, one bad rule rejects all.
        self._rules = validate_alert_rules(list(rules))
        self._sink = sink
        self._on_unknown = on_unknown
        # signal -> rules watching it (a signal may have several rules).
        self._by_signal: dict[str, list[AlertRule]] = {}
        for rule in self._rules:
            self._by_signal.setdefault(rule.signal, []).append(rule)
        # signal -> sliding window of (ts, value) observations (peak-in-window aggregation).
        self._windows: dict[str, deque[tuple[float, float]]] = {
            signal: deque() for signal in self._by_signal
        }
        # unknown/malformed events recorded for review under on_unknown="quarantine".
        self.quarantined: list[dict] = []
        self.seen = 0
        self.fired = 0

    @property
    def watched_signals(self) -> frozenset[str]:
        """The signals at least one rule watches. An event for any other signal is UNKNOWN (fail-closed)."""
        return frozenset(self._by_signal)

    def _reject(self, event: dict, reason: str) -> None:
        """Fail-closed handling of an unknown-signal or malformed event: raise, or quarantine for review.
        Never a silent pass."""
        if self._on_unknown == "raise":
            raise AlertBindingError(f"{reason}: {event!r}")
        self.quarantined.append({"reason": reason, "event": event})

    def consume(self, event: dict) -> list[Alert]:
        """Evaluate one telemetry event against every rule watching its signal; emit + return the alerts
        that fired (possibly none). Fail-closed on a malformed event or an unknown signal."""
        self.seen += 1
        if not isinstance(event, dict):
            self._reject({"raw": event}, "event is not a mapping")
            return []
        signal = event.get("signal")
        ts = event.get("ts")
        # Well-formedness: signal must be a non-empty str, ts must be a real number (not bool).
        if not isinstance(signal, str) or not signal:
            self._reject(event, "event has no valid 'signal'")
            return []
        if isinstance(ts, bool) or not isinstance(ts, (int, float)):
            self._reject(event, "event has no numeric 'ts'")
            return []
        rules = self._by_signal.get(signal)
        if rules is None:
            # A signal no rule watches is UNKNOWN by design (fail-closed posture — nothing slips through
            # unexamined). A production binder would carry an allow-list of known-but-unwatched signals.
            self._reject(event, f"unknown signal {signal!r} (no rule watches it)")
            return []
        value = event.get("value", 1.0)  # a bare "trip" event counts as 1.0
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            self._reject(event, "event 'value' is not numeric")
            return []

        window_dq = self._windows[signal]
        ev_ts = float(ts)
        window_dq.append((ev_ts, float(value)))
        fired: list[Alert] = []
        for rule in rules:
            # This rule's window is (ev_ts - window, ev_ts]: strictly-newer-than lower bound AND an
            # upper bound at the event's own ts. The upper bound makes OUT-OF-ORDER delivery safe — a
            # late (older-ts) event no longer pulls in observations newer than itself — while leaving
            # in-order behaviour unchanged (all prior observations already have t <= ev_ts).
            lo = ev_ts - rule.window
            in_window = [v for (t, v) in window_dq if lo < t <= ev_ts]
            if not in_window:
                continue
            observed = max(in_window)  # peak-in-window aggregation (reference)
            compare = _COMPARATORS[rule.comparison]  # comparison validated by OP5 already
            if compare(observed, rule.threshold):
                alert = Alert(
                    rule_id=rule.id,
                    signal=signal,
                    severity=rule.severity,
                    observed=observed,
                    threshold=float(rule.threshold),
                    window=rule.window,
                    comparison=rule.comparison,
                    ts=float(ts),
                    detail=dict(event.get("detail", {})),
                )
                self._sink.emit(alert)  # may raise -> propagates (fail-closed)
                self.fired += 1
                fired.append(alert)
        # Bound memory: drop observations older than the widest window watching this signal — relative
        # to the NEWEST ts seen (not this event's ts, which may be an out-of-order old one), and by
        # FILTERING the whole deque rather than popleft-from-front (which assumed arrival order == ts
        # order and could evict a still-in-window observation under out-of-order delivery).
        widest = max(r.window for r in rules)
        newest = max(t for (t, _) in window_dq)
        floor = newest - widest
        kept = [(t, v) for (t, v) in window_dq if t > floor]
        if len(kept) != len(window_dq):
            window_dq.clear()
            window_dq.extend(kept)
        return fired

    def run(self, source: Iterable[dict]) -> int:
        """Consume every event from an injected source (any iterable of event dicts). Returns the total
        number of alerts fired. The source is a fake stream in-session; a live collector subscription
        OOB."""
        total = 0
        for event in source:
            total += len(self.consume(event))
        return total
