"""serve/ — the application-tier host reference over the `augment/` logic tier.

APPLICATION-TIER, NOT A RUNTIME BOUNDARY. Read `serve/README.md` (it leads with the production-readiness
report §7 verdict) before using anything here. Every control in this package is app-tier discipline +
durability over the frozen Capability-Manager; none of it is a security boundary against an adversarial
agent until Layers A/B/C (SES / WASM / OS — wasmtime ABSENT in-session) confine the agent so it can
reach the model *only* through this host. The one exception in kind is `store.py`, whose durability is
genuinely real at the app tier (it closes the in-memory revocation/budget fail-open residual).
"""
from augment.manager import Ask, AskError, ModelBackend, CapabilityManager, ModelAccess

from serve.store import PersistentPolicyStore, PersistentCapabilityManager
from serve.egress import MediatedBackend, EgressBlocked, default_dlp_patterns
from serve.limits import TimeoutBackend, BackendTimeout, TokenBudget
from serve.tenancy import MultiTenantHost, TenantDenied
from serve.audit import AuditSink
from serve.secrets import (SecretsBroker, SecretProvider, EnvSecretProvider, FileSecretProvider,
                           BrokeredBackend, RedactedSecret, SecretUnavailable)
from serve.secrets_providers import VaultSecretProvider, SystemdCredsProvider
from serve.telemetry import (LedgerSink, InMemoryLedgerSink, LedgerExporter, LedgerExportError,
                             MetricsRecorder, TracerHook, NoopMetricsRecorder, NoopTracerHook,
                             AlertRule, AlertRuleError, load_alert_rules, validate_alert_rules,
                             default_alert_rules, DEFAULT_ALERT_RULES)
from serve.gateway import (Principal, Authenticator, StaticAuthenticator, AuthorizationPolicy,
                           TableAuthorizationPolicy, TenantRateLimiter, DenialRecord, RequestGateway)
from serve.host import AppTierHost, BOUNDARY_NOTE

__all__ = [
    "Ask", "AskError", "ModelBackend", "CapabilityManager", "ModelAccess",
    "PersistentPolicyStore", "PersistentCapabilityManager",
    "MediatedBackend", "EgressBlocked", "default_dlp_patterns",
    "TimeoutBackend", "BackendTimeout", "TokenBudget",
    "MultiTenantHost", "TenantDenied",
    "SecretsBroker", "SecretProvider", "EnvSecretProvider", "FileSecretProvider",
    "BrokeredBackend", "RedactedSecret", "SecretUnavailable",
    "VaultSecretProvider", "SystemdCredsProvider",
    "LedgerSink", "InMemoryLedgerSink", "LedgerExporter", "LedgerExportError",
    "MetricsRecorder", "TracerHook", "NoopMetricsRecorder", "NoopTracerHook",
    "AlertRule", "AlertRuleError", "load_alert_rules", "validate_alert_rules",
    "default_alert_rules", "DEFAULT_ALERT_RULES",
    "Principal", "Authenticator", "StaticAuthenticator", "AuthorizationPolicy",
    "TableAuthorizationPolicy", "TenantRateLimiter", "DenialRecord", "RequestGateway",
    "AuditSink", "AppTierHost", "BOUNDARY_NOTE",
]
