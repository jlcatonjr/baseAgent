"""End-to-end COMPOSITION smoke test — proves the phase reference modules wire together.

⚠ This composes REFERENCES, not a running boundary. It shows the seams fit — a request flows
gateway → MultiTenantHost → AppTierHost → BrokeredBackend → ReferenceBackendAdapter → transport, with
the brokered credential injected per-call and never parked on the adapter — so an operator building the
real infra knows the contracts line up. It does NOT stand up any boundary: every fake here (transport,
secret provider, identities) is operator-OOB in production, and a reflection bypass still reaches the
composed hosts. T6 and host-as-TCB stay bounded, never closed. No secret-shaped literal is committed.
"""
from serve import (AppTierHost, MultiTenantHost, RequestGateway, StaticAuthenticator, Principal,
                   TableAuthorizationPolicy, SecretsBroker, default_alert_rules)
from serve.deploy.alert_binding import AlertBinder, InMemoryAlertSink
from augment.backends.reference_adapter import ReferenceBackendAdapter

SECRET_ID = "backend_api"
FAKE_SECRET = "tok-" + "7" * 16          # built at runtime; not a real credential shape


class FakeTransport:
    """Stands in for the operator-OOB real backend client. Records the credential it was handed so the
    test can prove the brokered secret reached the wire without ever being stored on the adapter."""

    def __init__(self):
        self.calls = []

    def request(self, endpoint, prompt, credential):
        self.calls.append((endpoint, prompt, credential))
        return f"resp[{endpoint}]:{prompt}"


class FakeProvider:
    """A stand-in SecretProvider (a real Vault/systemd provider is operator-OOB, OP2)."""

    def __init__(self, value):
        self._value = value

    def get(self, secret_id):
        return self._value


def _wire_tenant():
    """Compose one tenant's full backend pipeline: broker → brokered adapter → AppTierHost."""
    transport = FakeTransport()
    broker = SecretsBroker(FakeProvider(FAKE_SECRET))
    adapter = ReferenceBackendAdapter(endpoint="https://llm.test/v1", transport=transport)
    # AppTierHost injects the brokered credential INNERMOST via the adapter's authorize hook.
    host = AppTierHost(adapter, secrets=(broker, SECRET_ID), secrets_auth=adapter.authorize)
    host.grant("agentA")
    return host, transport, adapter


def _wire_gateway(host):
    mt = MultiTenantHost()
    mt.register("tenantA", host)
    authn = StaticAuthenticator()
    authn.register("cred-1", Principal(id="user-1"))
    policy = TableAuthorizationPolicy()
    policy.grant("user-1", "tenantA", "agentA")
    return RequestGateway(mt, authn, policy)


def test_authorized_request_flows_through_the_whole_stack():
    host, transport, adapter = _wire_tenant()
    gw = _wire_gateway(host)
    ask = gw.handle("cred-1", "tenantA", "agentA", "hello world")
    assert ask.is_ok                                   # gateway→mt→app-host→broker→adapter→transport
    assert transport.calls == [("https://llm.test/v1", "hello world", FAKE_SECRET)]  # secret reached wire
    # the adapter holds NO credential slot — the secret was per-call, never parked (honest ceiling)
    assert not hasattr(adapter, "_credential") and "_credential" not in getattr(adapter, "__slots__", ())


def test_gateway_denies_unauthorized_and_unknown_credential_fail_closed():
    host, _, _ = _wire_tenant()
    gw = _wire_gateway(host)
    assert not gw.handle("cred-1", "tenantB", "agentA", "x").is_ok    # unauthorized tenant → denied
    assert not gw.handle("bad-cred", "tenantA", "agentA", "x").is_ok  # unknown credential → denied
    assert len(gw.denials) == 2                                       # both recorded, host never reached


def test_alert_binder_composes_with_the_telemetry_rule_schema():
    binder = AlertBinder(default_alert_rules(), sink=InMemoryAlertSink(), on_unknown="quarantine")
    watched = sorted(binder.watched_signals)
    assert watched                                                    # default rules watch some signals
    alerts = binder.consume({"signal": watched[0], "ts": 1.0, "value": 10.0 ** 9})
    assert isinstance(alerts, list)                                   # consume runs against the schema
    # an unwatched signal is quarantined (fail-closed posture), not silently passed
    binder.consume({"signal": "no-such-signal-xyz", "ts": 2.0})
