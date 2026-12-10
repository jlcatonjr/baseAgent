"""Acceptance gates for the reference egress-proxy handler (serve/deploy/egress_proxy.py, OP1 / A1).

The proxy choke-point forwards an allowed request exactly once and fails closed (never forwards) on a
denied endpoint, a DLP hit, an oversize payload, or a rate trip. The network-boundary half (this being
the ONLY egress, via OS netns/nftables) is operator-OOB and NOT tested here. T6 stays bounded, never
closed. No credential-shaped literal is committed; the DLP fixture is built at runtime.
"""
import pytest

from serve.deploy.egress_proxy import EgressProxy, NotConfigured
from serve.egress import EgressBlocked

ENDPOINT = "https://api.example-llm.test/v1/chat"
# built at runtime so no credential-shaped literal is committed; matches the AWS DLP regex
_FAKE_AWS = "AKIA" + "Z" * 16
SECRET_PAYLOAD = f"send this: key={_FAKE_AWS}"


def _forwarded():
    sent = []
    return sent, (lambda endpoint, payload: sent.append((endpoint, payload)) or "sent")


def test_allowed_request_forwarded_once():
    sent, fwd = _forwarded()
    p = EgressProxy(ENDPOINT, forwarder=fwd)
    assert p.handle(ENDPOINT, "hello") == "sent"
    assert sent == [(ENDPOINT, "hello")] and p.allowed == 1 and p.denied == 0


def test_non_allowlisted_endpoint_denied_not_forwarded():
    sent, fwd = _forwarded()
    p = EgressProxy(ENDPOINT, forwarder=fwd)
    with pytest.raises(EgressBlocked):
        p.handle("https://evil.example/exfil", "hi")
    assert sent == [] and p.denied == 1


def test_outbound_secret_blocked_not_forwarded():
    sent, fwd = _forwarded()
    p = EgressProxy(ENDPOINT, forwarder=fwd)
    with pytest.raises(EgressBlocked):
        p.handle(ENDPOINT, SECRET_PAYLOAD)
    assert sent == []


def test_size_cap_blocks_not_forwarded():
    sent, fwd = _forwarded()
    p = EgressProxy(ENDPOINT, forwarder=fwd, max_bytes=8)
    with pytest.raises(EgressBlocked):
        p.handle(ENDPOINT, "x" * 100)
    assert sent == []


def test_rate_limit_blocks_second_call():
    sent, fwd = _forwarded()
    p = EgressProxy(ENDPOINT, forwarder=fwd, rate_capacity=1, rate_per_sec=0.0)
    assert p.handle(ENDPOINT, "one") == "sent"
    with pytest.raises(EgressBlocked):
        p.handle(ENDPOINT, "two")
    assert len(sent) == 1


def test_reference_forwards_nothing_without_a_forwarder():
    p = EgressProxy(ENDPOINT)                       # no forwarder
    with pytest.raises(NotConfigured):
        p.handle(ENDPOINT, "hello")                 # allowed, but nothing to forward to
    assert p.allowed == 1
