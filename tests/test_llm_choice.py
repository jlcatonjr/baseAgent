"""Acceptance gates for the model-agnostic LLM choice protocol (augment/llm_choice.py).

Proves the standardized "request a choice from an LLM/harness" contract every ABM model relies on:
(1) a valid answer picks a legal option/value; (2) EVERYTHING else — empty, prose, out-of-range,
oversized, or an exception in the capability — degrades to the caller's deterministic default; (3) the
parsers are strict, total, and length-bounded (no ReDoS, no overflow). No real model is called.
"""
import pytest

from augment.llm_choice import (
    Choice, encode_choices, parse_index, parse_int_in_range, request_choice, request_value,
)


class FakeCap:
    """Duck-typed ModelAccess: `.ask(prompt).unwrap_or(default)` returns a scripted string (or raises)."""

    def __init__(self, answer=None, raise_exc=False):
        self._answer, self._raise = answer, raise_exc

    def ask(self, prompt):
        if self._raise:
            raise RuntimeError("boom")
        answer = self._answer
        class _R:
            def unwrap_or(self, default):
                return answer if answer is not None else default
        return _R()


OPTS = [("A", 5, 0), ("B", 9, 2), ("C", 0, 1)]
DESC = lambda o: f"sugar={o[1]} distance={o[2]}"
DEFAULT = lambda: OPTS[0]


# -- parse_index: strict, total, bounded -----------------------------------------------------------

@pytest.mark.parametrize("answer,n,expected", [
    ("1", 3, 1), ("0", 3, 0), ("2", 3, 2),
    ("", 3, None), ("   ", 3, None),
    ("move north", 3, None), ("index two", 3, None),
    ("3", 3, None), ("99", 3, None), ("-1", 3, None),
    # v1-strict (parser unification, 8b90611): only a whole-token integer, or a first whitespace token that is
    # one, is accepted; no first-integer-anywhere scan. These were lenient expectations from before that change.
    ("2.5", 3, None),          # "2.5" is not a whole integer token
    ("1; DROP TABLE", 3, None),  # first token "1;" is not a whole integer token: hostile tail rejected
    ("1 then more", 3, 1),       # a first whitespace token that IS an integer is still accepted
    ("x" * 100000 + "1", 3, None),   # bounded scan: the trailing int is past the cap -> None
    ("9999999999999", 3, None),      # >9 digits capped to a huge in-value -> out of range -> None
    ("1", 0, None),                  # empty option set
])
def test_parse_index(answer, n, expected):
    assert parse_index(answer, n) == expected


@pytest.mark.parametrize("answer,lo,hi,expected", [
    ("7", 5, 10, 7), ("5", 5, 10, 5), ("10", 5, 10, 10),
    ("4", 5, 10, None), ("11", 5, 10, None), ("", 5, 10, None),
    ("price is 8 dollars", 5, 10, None),  # v1-strict: no prose interpretation (8b90611)
    ("8 dollars", 5, 10, 8), ("nope", 5, 10, None),
])
def test_parse_int_in_range(answer, lo, hi, expected):
    assert parse_int_in_range(answer, lo, hi) == expected


# -- request_choice: valid -> llm; everything else -> default --------------------------------------

def test_choice_valid_index_is_llm():
    c = request_choice(FakeCap("1"), OPTS, DESC, default=DEFAULT)
    assert c == Choice(("B", 9, 2), 1, "llm", "ok")


@pytest.mark.parametrize("answer", ["", "north", "99", "-1", None])
def test_choice_invalid_falls_back(answer):
    c = request_choice(FakeCap(answer), OPTS, DESC, default=DEFAULT)
    assert c.decided_by == "default" and c.value == OPTS[0]


def test_choice_capability_exception_falls_back():
    c = request_choice(FakeCap(raise_exc=True), OPTS, DESC, default=DEFAULT)
    assert c.decided_by == "default" and c.reason == "exception" and c.value == OPTS[0]


def test_choice_result_always_a_member():
    for ans in ("0", "1", "2", "garbage", "5", ""):
        c = request_choice(FakeCap(ans), OPTS, DESC, default=DEFAULT)
        assert c.value in OPTS


def test_choice_empty_options_raises():
    with pytest.raises(ValueError):
        request_choice(FakeCap("0"), [], DESC, default=DEFAULT)


# -- request_value: bounded scalar (ZI-trader price) -----------------------------------------------

def test_value_in_range_is_llm():
    assert request_value(FakeCap("7"), 5, 10, default=lambda: 5) == Choice(7, None, "llm", "ok")


def test_value_out_of_range_falls_back():
    c = request_value(FakeCap("999"), 5, 10, default=lambda: 5)
    assert c.decided_by == "default" and c.reason == "out-of-range" and c.value == 5


def test_value_clamp_option():
    assert request_value(FakeCap("999"), 5, 10, default=lambda: 5, clamp=True).value == 10
    assert request_value(FakeCap("-3"), 5, 10, default=lambda: 5, clamp=True).value == 5


def test_value_exception_falls_back():
    c = request_value(FakeCap(raise_exc=True), 5, 10, default=lambda: 5)
    assert c.decided_by == "default" and c.reason == "exception"


def test_value_bad_range_raises():
    with pytest.raises(ValueError):
        request_value(FakeCap("7"), 10, 5, default=lambda: 5)


# -- encode_choices: data-only, indexed ------------------------------------------------------------

def test_encode_is_indexed_and_data_only():
    text = encode_choices(OPTS, DESC)
    assert "0: sugar=5 distance=0" in text and "1: sugar=9 distance=2" in text
    # only the described features appear — never a model parameter name the agent must not weigh.
    for banned in ("vision", "metabolism", "growback", "budget", "capacity"):
        assert banned not in text
