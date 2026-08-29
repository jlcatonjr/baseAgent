"""Acceptance gates for the egress-plane control point (Plan A / A1 reference).

These are the app-tier half of the T6-bounding gates from docs/production-deployment-spec.md [D]. The
network-boundary half (this being the ONLY egress, via OS netns/nftables) is operator-OOB and NOT tested
here. T6 stays ⛔ bounded, never closed.
"""
from serve.deploy.egress_reference import EgressGuard

ENDPOINT = "https://api.example-llm.test/v1/chat"
# constructed at runtime so no credential-shaped literal is committed; matches the AWS DLP regex
_FAKE_AWS = "AKIA" + "Z" * 16
SECRET_PAYLOAD = f"summarize this: key={_FAKE_AWS}"


def guard(**kw):
    return EgressGuard(ENDPOINT, **kw)


def test_allowed_endpoint_clean_payload_passes():
    assert guard().allow(ENDPOINT, "hello, please answer") is True


def test_non_allowlisted_endpoint_denied():
    assert guard().allow("https://evil.example/exfil", "hi") is False


def test_outbound_secret_blocked_by_dlp():
    assert guard().allow(ENDPOINT, SECRET_PAYLOAD) is False


def test_size_cap_trips():
    assert guard(max_bytes=8).allow(ENDPOINT, "x" * 100) is False


def test_rate_limit_trips():
    g = guard(rate_capacity=1, rate_per_sec=0.0)
    assert g.allow(ENDPOINT, "one") is True
    assert g.allow(ENDPOINT, "two") is False
