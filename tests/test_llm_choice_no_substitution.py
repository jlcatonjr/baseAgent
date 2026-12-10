"""T2-6: the decision protocol's no-substitution mode reproduces AgenticCapital Experiment 1's reply classification.

Experiment 1's `classify_reply` is taken from its source (sim/ac_sim.py) and run against augment.llm_choice, without
importing the experiment module (whose import composes a code identity from a nested checkout)."""
import ast
import pathlib

import pytest

import augment.llm_choice as LC

ROOT = pathlib.Path(__file__).resolve().parents[1]
AC_SIM = ROOT / "Projects/AgenticCapital/experiment1/sim/ac_sim.py"


def _experiment_classify():
    tree = ast.parse(AC_SIM.read_text())
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "classify_reply")
    ns = {"LC": LC}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), str(AC_SIM), "exec"), ns)
    return ns["classify_reply"]


FIXTURES = ["", "   ", "\n", "0", "3", " 3 ", "3\n", "-1", "4", "99", "007", "3 apples", "apples 3", "3.5", "three",
            "## Step 1:\n2", "<think>maybe 1</think>2", "<thinking>x</thinking> 1", "```\n2\n```", "```json\n2\n```",
            "Answer: 2", "2.", "+2", "١", "9" * 5000, "-" + "9" * 5000, "\x00", "2\x00", "1\n2", "[2]", "２"]
N = 4


class _Ok:
    is_ok = True

    def __init__(self, s):
        self.s = s

    def unwrap_or(self, _):
        return self.s


class _Cap:
    def __init__(self, s):
        self.s = s

    def ask(self, _):
        return _Ok(self.s)


@pytest.mark.parametrize("reply", FIXTURES, ids=range(len(FIXTURES)))
def test_classification_equals_experiment_1(reply):
    assert LC.classify_reply(reply, N) == _experiment_classify()(reply, N)


@pytest.mark.parametrize("reply", FIXTURES, ids=range(len(FIXTURES)))
def test_no_quote_mode_equals_experiment_1(reply):
    idx, why = _experiment_classify()(reply, N)
    ch = LC.request_choice(_Cap(reply), list("abcd"), prompt="p", on_unusable=LC.NO_QUOTE)
    if idx is None:
        assert (ch.value, ch.index, ch.decided_by, ch.reason) == (None, None, "none", why)
    else:
        assert (ch.value, ch.index, ch.decided_by, ch.reason) == ("abcd"[idx], idx, "llm", "ok")


def test_default_mode_is_unchanged_and_still_needs_a_default():
    ch = LC.request_choice(_Cap("junk"), list("abcd"), prompt="p", default=lambda: "d")
    assert (ch.value, ch.decided_by, ch.reason) == ("d", "default", "unparseable-or-refused")
    with pytest.raises(ValueError):
        LC.request_choice(_Cap("1"), list("abcd"), prompt="p")
    with pytest.raises(ValueError):
        LC.request_choice(_Cap("1"), list("abcd"), prompt="p", default=lambda: "a", on_unusable="other")


def test_no_quote_mode_reports_mediated_errors_and_exceptions():
    class _Err:
        is_ok = False
        error = type("E", (), {"kind": "rate-limited"})()

        def unwrap_or(self, d):
            return d

    class _ErrCap:
        def ask(self, _):
            return _Err()

    class _Boom:
        def ask(self, _):
            raise RuntimeError("x")

    assert LC.request_choice(_ErrCap(), list("ab"), prompt="p", on_unusable=LC.NO_QUOTE).reason == "rate-limited"
    ch = LC.request_choice(_Boom(), list("ab"), prompt="p", on_unusable=LC.NO_QUOTE)
    assert (ch.value, ch.decided_by, ch.reason) == (None, "none", "exception")


def test_no_quote_never_calls_default_and_still_records():
    seen = []

    def default():
        raise AssertionError("the no-substitution mode must not call default")

    ch = LC.request_choice(_Cap("junk"), list("ab"), prompt="p", default=default, on_unusable=LC.NO_QUOTE,
                           recorder=lambda c, raw: seen.append((c.decided_by, c.reason, raw)))
    assert ch.value is None and seen == [("none", "unparseable", "junk")]


@pytest.mark.parametrize("answer", [None, 5, b"1", ["1"]])
def test_classify_reply_is_total(answer):
    assert LC.classify_reply(answer, 4) == (None, "unparseable")
