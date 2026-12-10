"""serve/telemetry.py — reference ledger exporter + OTel-shaped hooks + alert-rule defs (OP5 / A6).

APP-TIER OBSERVABILITY REFERENCE, NOT A BOUNDARY, NOT A LIVE COLLECTOR. This ships the durable app-tier
audit ledger (`serve/store.py` / `serve/audit.py`) to a pluggable sink, exposes OpenTelemetry-*shaped*
metric/trace hook stubs, and carries alert-rule DEFINITIONS as data. It records only what flows through
this host: an agent that bypasses the host in-process (reflection reaches `handle._manager._backend`, per
every serve/ module header) leaves NO trace here, so this is a truthful log of the host's own decisions,
never proof the agent did nothing else.

What is OOB (the real thing, operator-supplied, NOT in this file):
  * a real central log/SIEM sink (network egress, retention, auth) — `LedgerSink` is a Protocol + a fake
    in-memory sink for tests, nothing that leaves the box;
  * a real OpenTelemetry collector + backend (Prometheus/Tempo/…) — `MetricsRecorder`/`TracerHook` are
    no-op reference interfaces the host MAY call, wired to nothing;
  * binding alert rules to LIVE telemetry so events actually fire — that is RB2 (Phase 4), which RIDES ON
    the `AlertRule` definitions here. This file defines the rules as data and validates their schema; it
    does not evaluate them against a running signal.

`telemetry-live` (the signal OP5 emits) = "this export/hook surface + the AlertRule defs EXIST (reference)
and are ready for RB2 to bind." It does NOT assert a live collector. T6 (LLM-endpoint exfiltration) and
host-as-TCB stay bounded-never-closed regardless of anything observability adds.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Optional, Protocol, runtime_checkable


# ---------------------------------------------------------------------------
# Ledger shipping — pluggable sink + cursor-based exporter (fail-closed)
# ---------------------------------------------------------------------------
@runtime_checkable
class LedgerSink(Protocol):
    """Where durable audit rows are shipped. A real implementation is OOB (SIEM/log system with network
    egress, auth, retention); the tested reference is an in-memory fake.

    `emit(events)` returns the count it ACCEPTED. It MUST raise on failure rather than silently drop:
    the exporter advances its cursor only past acknowledged events (fail-closed / at-least-once).
    """

    def emit(self, events: list[dict]) -> int:  # pragma: no cover - Protocol signature
        ...


class InMemoryLedgerSink:
    """A reference fake sink (tests + local reference only). Collects emitted events in order. NOT a real
    log system — it never leaves the address space, so it is subject to the same bypass ceiling as the
    rest of serve/."""

    def __init__(self) -> None:
        self.received: list[dict] = []

    def emit(self, events: list[dict]) -> int:
        self.received.extend(events)
        return len(events)


class LedgerExportError(RuntimeError):
    """Raised when a sink rejects (returns fewer than offered) — the cursor must not advance past the
    unacknowledged tail. Distinct from an exception the sink itself raises, which also blocks advance."""


class LedgerExporter:
    """Ships `PersistentPolicyStore` audit rows to a `LedgerSink`, once each, in `ts` order.

    The cursor is the last acknowledged event's `ts` (monotonic in the store's append order). On each
    `export()` it reads events strictly after the cursor and ships them; the cursor advances ONLY over
    events the sink acknowledged. So a sink error or a restart re-ships rather than loses (at-least-once),
    mirroring `store.py`'s durable, fail-closed posture. The cursor lives here (reference); a production
    deployment would persist it beside the sink's own checkpoint — that persistence is OOB.

    NOT A BOUNDARY: exporting the ledger does not make the authority unforgeable, and does not observe a
    reflection bypass. It ships what the host already durably recorded.
    """

    def __init__(self, store, sink: LedgerSink, *, tenant: Optional[str] = None,
                 metrics: Optional["MetricsRecorder"] = None) -> None:
        self._store = store
        self._sink = sink
        self._tenant = tenant
        self._metrics = metrics
        # cursor = ts of the last acknowledged event; None => nothing shipped yet.
        self._cursor: Optional[float] = None
        self._shipped: int = 0

    @property
    def cursor(self) -> Optional[float]:
        return self._cursor

    @property
    def shipped(self) -> int:
        return self._shipped

    def _pending(self) -> list[dict]:
        events = self._store.audit_events(self._tenant)
        if self._cursor is None:
            return list(events)
        return [e for e in events if e["ts"] > self._cursor]

    def export(self) -> int:
        """Ship all events after the cursor. Returns the number newly shipped. Fail-closed: if the sink
        raises or under-acknowledges, the cursor advances only over the accepted prefix and the caller
        sees the shortfall (exception) so the unacked tail re-ships next time."""
        pending = self._pending()
        if not pending:
            return 0
        accepted = self._sink.emit(pending)  # may raise -> cursor unchanged -> re-ship next time
        if not isinstance(accepted, int) or accepted < 0:
            raise LedgerExportError(f"sink returned a non-count acknowledgement: {accepted!r}")
        acked = pending[:accepted]
        if acked:
            self._cursor = acked[-1]["ts"]
            self._shipped += len(acked)
            if self._metrics is not None:
                self._metrics.counter("ledger.events.shipped", len(acked))
        if accepted < len(pending):
            # partial acknowledgement: the tail is NOT lost; it re-ships next export.
            raise LedgerExportError(
                f"sink acknowledged {accepted}/{len(pending)} events; cursor held at the acked prefix "
                f"so the unacknowledged tail re-ships (at-least-once, no drop)."
            )
        return len(acked)


# ---------------------------------------------------------------------------
# OpenTelemetry-SHAPED hooks — no-op reference interfaces (real OTel = OOB)
# ---------------------------------------------------------------------------
@runtime_checkable
class MetricsRecorder(Protocol):
    """OTel-shaped metric surface the host MAY call at grant/ask/deny/revoke sites. Reference only — a
    real recorder wires to an OpenTelemetry SDK + collector, which is OOB."""

    def counter(self, name: str, value: int = 1, **labels) -> None:  # pragma: no cover
        ...

    def histogram(self, name: str, value: float, **labels) -> None:  # pragma: no cover
        ...


@runtime_checkable
class TracerHook(Protocol):
    """OTel-shaped span surface. `start_span` returns a context-manager-shaped span. Reference only —
    real tracing/export to Tempo/Jaeger is OOB."""

    def start_span(self, name: str, **attributes):  # pragma: no cover
        ...


class _NoopSpan:
    """A span-shaped no-op context manager. Records nothing; exists so host call-sites can be written
    against the OTel shape without a live tracer."""

    def __init__(self, name: str, attributes: dict) -> None:
        self.name = name
        self.attributes = dict(attributes)

    def __enter__(self) -> "_NoopSpan":
        return self

    def __exit__(self, *exc) -> bool:
        return False


class NoopMetricsRecorder:
    """A no-op OTel-shaped recorder. Counts calls in-memory so a test can observe the SHAPE was invoked;
    it exports nothing. Real metric export is OOB."""

    def __init__(self) -> None:
        self.counters: dict[str, int] = {}
        self.histograms: list[tuple[str, float]] = []

    def counter(self, name: str, value: int = 1, **labels) -> None:
        self.counters[name] = self.counters.get(name, 0) + value

    def histogram(self, name: str, value: float, **labels) -> None:
        self.histograms.append((name, value))


class NoopTracerHook:
    """A no-op OTel-shaped tracer. `start_span` returns a no-op span context manager. Exports nothing."""

    def start_span(self, name: str, **attributes) -> _NoopSpan:
        return _NoopSpan(name, attributes)


# ---------------------------------------------------------------------------
# Alert-rule DEFINITIONS as data (+ load / validate). Binding to live telemetry
# so rules actually fire is RB2 (Phase 4, OOB) — it rides on these defs.
# ---------------------------------------------------------------------------
VALID_SEVERITIES = ("info", "warning", "critical")


@dataclass(frozen=True)
class AlertRule:
    """A monitoring rule DEFINITION — data only, evaluated by nothing here.

    Fields (the schema RB2 binds to; keep stable):
      * `id`        — stable unique rule identifier.
      * `signal`    — the metric/counter name the rule watches (e.g. "dlp.block.rate").
      * `threshold` — the numeric level that trips the rule.
      * `window`    — the observation window, seconds (> 0).
      * `severity`  — one of VALID_SEVERITIES.

    `description`/`comparison` are optional metadata; `comparison` (default ">=") documents intent for
    RB2 but is NOT evaluated here.
    """

    id: str
    signal: str
    threshold: float
    window: int
    severity: str
    comparison: str = ">="
    description: str = ""


class AlertRuleError(ValueError):
    """A malformed alert-rule definition. `validate_alert_rules` is fail-closed: one bad rule rejects the
    whole set, so a partially-valid config never silently loads."""


VALID_COMPARISONS = (">", ">=", "<", "<=", "==")


def load_alert_rules(raw: Iterable[dict]) -> list[AlertRule]:
    """Build `AlertRule`s from raw dicts (e.g. parsed config), then validate the whole set. Fail-closed:
    an unknown field or a malformed value raises `AlertRuleError` and NO rules load."""
    rules: list[AlertRule] = []
    allowed = set(AlertRule.__dataclass_fields__)  # type: ignore[attr-defined]
    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            raise AlertRuleError(f"rule #{i} is not a mapping: {type(item).__name__}")
        extra = set(item) - allowed
        if extra:
            raise AlertRuleError(f"rule #{i} has unknown field(s): {sorted(extra)}")
        missing = {"id", "signal", "threshold", "window", "severity"} - set(item)
        if missing:
            raise AlertRuleError(f"rule #{i} missing required field(s): {sorted(missing)}")
        try:
            rules.append(AlertRule(**item))
        except TypeError as exc:  # pragma: no cover - guarded by the checks above
            raise AlertRuleError(f"rule #{i} could not be constructed: {exc}") from exc
    validate_alert_rules(rules)
    return rules


def validate_alert_rules(rules: list[AlertRule]) -> list[AlertRule]:
    """Fail-closed schema gate. Raises `AlertRuleError` on the first violation; returns the rules on a
    clean pass. Checks: non-empty unique id, non-empty signal, numeric threshold, window > 0, known
    severity, known comparison. It does NOT bind rules to a live signal (that is RB2, OOB)."""
    seen: set[str] = set()
    for rule in rules:
        if not isinstance(rule, AlertRule):
            raise AlertRuleError(f"not an AlertRule: {rule!r}")
        if not rule.id or not isinstance(rule.id, str):
            raise AlertRuleError(f"rule id must be a non-empty string: {rule.id!r}")
        if rule.id in seen:
            raise AlertRuleError(f"duplicate rule id: {rule.id!r}")
        seen.add(rule.id)
        if not rule.signal or not isinstance(rule.signal, str):
            raise AlertRuleError(f"rule {rule.id!r}: signal must be a non-empty string")
        if isinstance(rule.threshold, bool) or not isinstance(rule.threshold, (int, float)):
            raise AlertRuleError(f"rule {rule.id!r}: threshold must be numeric, got {rule.threshold!r}")
        if isinstance(rule.window, bool) or not isinstance(rule.window, int) or rule.window <= 0:
            raise AlertRuleError(f"rule {rule.id!r}: window must be a positive int (seconds)")
        if rule.severity not in VALID_SEVERITIES:
            raise AlertRuleError(
                f"rule {rule.id!r}: severity {rule.severity!r} not in {VALID_SEVERITIES}"
            )
        if rule.comparison not in VALID_COMPARISONS:
            raise AlertRuleError(
                f"rule {rule.id!r}: comparison {rule.comparison!r} not in {VALID_COMPARISONS}"
            )
    return rules


#: The reference monitor definitions — the B1/B5 residual monitors (Plan B), as data. RB2 binds these to
#: the live telemetry surface OOB; nothing here evaluates them. Thresholds are placeholder references.
DEFAULT_ALERT_RULES: list[dict] = [
    {"id": "dlp-block-rate", "signal": "egress.dlp.block.rate", "threshold": 0.05,
     "window": 300, "severity": "warning",
     "description": "elevated DLP blocks may indicate an exfiltration attempt through the egress choke point"},
    {"id": "rate-limit-trip", "signal": "egress.ratelimit.trip", "threshold": 1,
     "window": 60, "severity": "warning",
     "description": "egress rate limiter tripping — possible volume anomaly"},
    {"id": "injection-hit", "signal": "manager.injection.blocked", "threshold": 1,
     "window": 60, "severity": "critical",
     "description": "a prompt-injection guard fired at the manager"},
    {"id": "volume-anomaly", "signal": "host.ask.rate", "threshold": 100,
     "window": 60, "severity": "warning",
     "description": "ask volume anomaly vs baseline"},
    {"id": "entropy-anomaly", "signal": "egress.payload.entropy", "threshold": 7.5,
     "window": 300, "severity": "warning",
     "description": "high-entropy egress payload — possible encoded exfiltration (bounds T6, never closes it)"},
]


def default_alert_rules() -> list[AlertRule]:
    """Load and validate the reference monitor definitions. A convenience for RB2 and tests."""
    return load_alert_rules(DEFAULT_ALERT_RULES)


#: O10 config surface. A JSON file of the operator's full rule set (replaces the placeholders), or
#: per-rule threshold overrides BASEAGENT_ALERT_THRESHOLD_<id-with-underscores>=<float>.
ALERT_RULES_FILE_ENV = "BASEAGENT_ALERT_RULES_FILE"
ALERT_THRESHOLD_ENV_PREFIX = "BASEAGENT_ALERT_THRESHOLD_"


def alert_rules_from_config(*, env: Optional[dict] = None) -> list[AlertRule]:
    """O10 — build the live alert rules from OPERATOR configuration (their real SLOs), fail-closed.

    Resolution:
      1. If ``BASEAGENT_ALERT_RULES_FILE`` is set, load the operator's full rule set from that JSON file
         (a list of rule objects) and validate it — this REPLACES the placeholder ``DEFAULT_ALERT_RULES``.
      2. Otherwise start from ``DEFAULT_ALERT_RULES`` and apply per-rule threshold overrides from
         ``BASEAGENT_ALERT_THRESHOLD_<id>=<float>`` (rule id hyphens → underscores), so real SLO
         thresholds can be set without editing code.

    Any unreadable/malformed file, unknown rule id, or non-numeric threshold raises ``AlertRuleError`` and
    NO rules load (a partial or still-placeholder set never silently ships). Setting real values is a
    deployment decision (RB2); LIVE evaluation against a running collector stays operator-OOB. This does
    not touch T6 / host-as-TCB — the residual monitors bound the residual, they do not close it.
    """
    import json
    import os
    from pathlib import Path

    env = dict(os.environ if env is None else env)

    rules_file = env.get(ALERT_RULES_FILE_ENV)
    if rules_file:
        try:
            raw = json.loads(Path(rules_file).read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise AlertRuleError(f"could not read {ALERT_RULES_FILE_ENV}={rules_file!r}: {e}") from e
        if not isinstance(raw, list):
            raise AlertRuleError(f"{ALERT_RULES_FILE_ENV}={rules_file!r} must be a JSON list of rules")
        return load_alert_rules(raw)

    by_id = {r["id"]: dict(r) for r in DEFAULT_ALERT_RULES}
    id_by_key = {r["id"].replace("-", "_"): r["id"] for r in DEFAULT_ALERT_RULES}
    for k, v in env.items():
        if not k.startswith(ALERT_THRESHOLD_ENV_PREFIX):
            continue
        rid = id_by_key.get(k[len(ALERT_THRESHOLD_ENV_PREFIX):])
        if rid is None:
            raise AlertRuleError(
                f"{k}: unknown rule id; known ids: {sorted(id_by_key)}")
        try:
            by_id[rid]["threshold"] = float(v)
        except (TypeError, ValueError) as e:
            raise AlertRuleError(f"{k}: threshold must be numeric, got {v!r}") from e
    return load_alert_rules(list(by_id.values()))
