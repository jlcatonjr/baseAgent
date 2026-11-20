"""A failed call's cause is kept, redacted (20 Nov 2026; the PI's plan B report): `augment.backends.openrouter.
scrub_cause`, used by the reasoning-pilot runner (with its key) and by the production decider and call log (without)."""
from augment.backends import openrouter as OR
from baseagent.production import decider as DC

KEY = "sk-or-v1-" + "a1b2c3d4" * 8


def test_the_cause_is_one_line_capped_and_redacted_without_a_key():
    exc = RuntimeError(f"HTTP 502: API error 502:\n upstream timed out (Authorization: Bearer {KEY}; key={KEY})")
    cause = DC.failure_cause(exc)
    assert cause.startswith("HTTP 502: API error 502: upstream timed out")
    assert KEY not in cause and "a1b2c3d4a1b2c3d4" not in cause and "\n" not in cause
    assert len(DC.failure_cause(RuntimeError("x " * 1000))) <= OR.CAUSE_CHARS
    assert DC.failure_cause(RuntimeError()) == "(no message)"


def test_a_curl_timeout_keeps_its_exit_code():
    assert DC.failure_cause(RuntimeError("curl exit 28: Operation timed out after 60001 ms")) == \
        "curl exit 28: Operation timed out after 60001 ms"


def test_a_key_other_than_the_one_given_is_still_removed():
    other = "sk-or-v1-" + "f" * 64
    cause = OR.scrub_cause(RuntimeError(f"bad key {other}"), key="sk-or-v1-" + "0" * 64)
    assert other not in cause and "f" * 32 not in cause


def test_a_key_body_without_its_prefix_is_removed_and_so_are_long_identifiers():
    body = "a1b2c3d4" * 8                                     # 64 characters: a key's body, or a sha256: both go
    assert body not in OR.scrub_cause(RuntimeError(f"id {body}"))


def test_control_and_bidi_characters_never_reach_the_cause():
    cause = OR.scrub_cause(RuntimeError("HTTP 500: \x1b[2J\x1b]0;owned\x07 ok ‮gnp.exe⁦ \x9b31m"))
    assert not any(c in cause for c in ("\x1b", "\x07", "‮", "⁦", "\x9b"))
    assert cause.startswith("HTTP 500:")


def test_the_decider_and_the_call_log_record_the_same_receipt_shape():
    import pathlib                                           # calllog imports only with a simulation bound: read it
    root = pathlib.Path(DC.__file__).parent
    want = "err = {'kind': 'exception', 'detail': type(exc).__name__, 'cause': "
    assert want + "failure_cause(exc), 'rid': rid}" in (root / "decider.py").read_text()
    assert want + "DC.failure_cause(exc), 'rid': rid}" in (root / "calllog.py").read_text()
