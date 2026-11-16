"""augment/llm_choice.py — a durable, model-agnostic protocol for requesting a CHOICE from an LLM
(or LLM+harness) capability, usable by EVERY baseAgent ABM model (Sugarscape, Schelling, ZI-traders).

The contract (POLA + fail-closed), identical across models:

  1. The MODEL presents a LEGAL, FINITE decision the agent may make — either a discrete option set
     (`request_choice`, e.g. Sugarscape's move candidates, Schelling's empty cells) or a bounded
     integer range (`request_value`, e.g. a ZI-trader's price in `[floor, value]`). Legality is the
     model's to enforce; the agent only picks WITHIN what it was handed.
  2. The agent's LLM answers as PLAIN TEXT through the mediated `ModelAccess.ask()` seam; nothing else
     runs. The answer is parsed by a strict, length-bounded, integer-only parser — the entire added
     trust boundary.
  3. In the default mode, on ANY failure — refusal, timeout, empty, non-integer, out-of-range, or an
     exception — the result degrades to a caller-supplied **deterministic default** (the no-substitution
     mode below substitutes nothing instead). The agent can therefore only influence
     WHICH legal option/value is chosen; it can never pick an illegal one, change a model parameter, or
     crash the caller.

  No-substitution mode (since 0.2; plan item T2-6). `request_choice(..., on_unusable=NO_QUOTE)` does NOT
  substitute: an unusable answer returns a `Choice` whose `value` is None and `decided_by` is "none", with the
  reason `classify_reply` gives ("empty", "out_of_range" or "unparseable"; or the mediated error kind, or
  "exception"). Use it when the failure rate is part of what a study measures (AgenticCapital's Experiment 1
  records such an opportunity as a no-quote); substituting a rule-based default would mix the rule's behaviour
  into the LLM treatment. The default mode is unchanged. The mode is offered on `request_choice` and, since 1.2,
  on `request_value`.
  `tally_decisions` counts "llm" and "default" markers; `tally_outcomes` (since 1.2) also counts "none".
  Experiment 1's 0.1 driver (sim/ac_sim.py) keeps its own copy of `classify_reply`, because its files are its
  recorded code identity; its 0.2 driver (sim/ac_sim02.py, plan item T3-1) uses this `classify_reply`.

This module is intentionally dependency-light (only `re` + stdlib typing/dataclass) and imports nothing
from the rest of `augment`, so a model can use it without pulling the backend/harness machinery. The
`model_cap` argument is duck-typed: anything exposing `.ask(prompt) -> obj` where `obj.unwrap_or(str)`
returns a string (i.e. `augment.manager.ModelAccess`). T6 + host-as-TCB stay bounded, never closed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Optional, Sequence, TypeVar

T = TypeVar("T")

# Bounded: optional sign + at most 9 digits — no catastrophic backtracking, no overflow-sized ints.
_INT_RE = re.compile(r"-?\d{1,9}")
_ANSWER_CAP = 256  # scan at most this many chars of any answer, regardless of its size (anti-DoS)

# v1-strict UNIFIED index rule (parser unification — report #12 / plan parser-fix-test-first).
# Same CORE RULE as native_augmented_host.mjs::parseIndexStrict and wasm/demo/model-hosts.mjs (canonical
# fixtures: experiments/battery/tests/parse_index_ref.mjs, 24/24 JS==python). `_strict_int` returns the
# int WITHOUT the range check (parse_index/parse_int_in_range apply [lo,hi]); the JS parseIndexStrict
# folds the range check in. This REPLACES the old "first integer anywhere in 256 chars" scan, which
# harvested the digit from a "## Step 1:" preamble.
_STRICT_TOK = re.compile(r"^-?\d+$")
_STRICT_THINK = re.compile(r"<think(?:ing)?>.*?</think(?:ing)?>", re.I | re.S)
_STRICT_FENCE = re.compile(r"```[a-zA-Z]*\n?")
_STRICT_INPUT_CAP = 8192  # bound the strip/scan regardless of completion size (anti-DoS)


def _strict_int(answer: str) -> Optional[int]:
    """Single-authority strict extractor. Strip a <think>/fence block; accept only if the whole trimmed
    reply is a whole-token integer, or its first whitespace-delimited token is (``^-?\\d+$`` — NOT a
    prefix match). Rejects prose preambles (``## Step 1:``) and ambiguous tokens (``1.``, ``1e3``,
    ``[0]``). Returns the int (range-unchecked) or None."""
    if not answer:
        return None
    s = str(answer)[:_STRICT_INPUT_CAP]
    s = _STRICT_THINK.sub("", s, count=1)
    s = _STRICT_FENCE.sub("", s).replace("```", "")
    s = s.strip()
    if not s:
        return None
    if _STRICT_TOK.match(s):
        tok = s
    else:
        first = re.split(r"\s+", s)[0]
        if not _STRICT_TOK.match(first):
            return None
        tok = first
    return int(tok)


#: Public name for the strict whole-token extractor (since 1.2; `augment.script` uses it). Same function object.
strict_int = _strict_int


def strip_reply(answer: str) -> str:
    """The strict parser's cleaning step, public since 1.2: bounded to 8192 characters, the first think block and every
    code fence removed, whitespace trimmed (`augment.script` parses tuple replies after it)."""
    s = str(answer)[:_STRICT_INPUT_CAP]
    s = _STRICT_THINK.sub("", s, count=1)
    return _STRICT_FENCE.sub("", s).replace("```", "").strip()


@dataclass(frozen=True)
class Choice:
    """The outcome of a choice request.

    `value` is the chosen option (`request_choice`) or integer (`request_value`), or None when the
    no-substitution mode chose nothing. `index` is the option index for `request_choice` (else None).
    `decided_by` is `"llm"` when the model's answer was valid, `"default"` when the default was
    substituted, and `"none"` when the no-substitution mode chose nothing. `reason` is a short tag for
    telemetry / the H4 "did the LLM actually run" detector.
    """

    value: object
    index: Optional[int]
    decided_by: str      # "llm" | "default" | "none" (no-substitution mode: nothing was chosen)
    reason: str          # accept: "ok" (strict in-range) | "clamped" (clamp-rescued — weak, see below).
                         # fallback: "out-of-range" | "unparseable-or-refused" | "exception", or, when the
                         # cap returns a real `Ask` error, the mediated kind: "rate-limited" (free) /
                         # "backend-unavailable" (BILLED) / "refused". "clamped" still counts decided_by
                         # "llm" (an answer ran) but flags that ANY integer in the first 256 chars was
                         # clamped into range — NOT evidence of a well-formed intended answer.
                         # no-substitution ("none"): "empty" | "out_of_range" | "unparseable" (classify_reply;
                         # underscores, as in Experiment 1's record) | a mediated kind | "exception".


def parse_index(answer: str, n: int) -> Optional[int]:
    """Total, length-bounded parse of a discrete choice: the STRICT integer index in `[0, n)` or None.

    v1-strict (parser unification): the whole trimmed reply, or its first whitespace token, must be a
    whole integer (``_strict_int``). No prose interpretation, no first-int-anywhere scan, no ReDoS. Any
    hostile/empty/garbage/preamble answer → None.
    """
    if not answer or n <= 0:
        return None
    idx = _strict_int(answer)
    return idx if (idx is not None and 0 <= idx < n) else None


SUBSTITUTE = "default"   # on_unusable: substitute the caller's default (the original contract)
NO_QUOTE = "no_quote"    # on_unusable: substitute nothing; the outcome is recorded as no choice


def classify_reply(answer: object, n: int) -> tuple[Optional[int], Optional[str]]:
    """Total classification of a reply to an `n`-option choice: `(index, None)` when usable, else
    `(None, reason)` with reason "empty", "out_of_range" or "unparseable". Never raises (a non-string
    answer is "unparseable").

    The same outcomes as AgenticCapital Experiment 1's `classify_reply` (sim/ac_sim.py), which the
    no-substitution mode reproduces (tests/test_llm_choice_no_substitution.py checks this on fixtures). An
    all-digit token too long for int() (Python 3.11+ caps string-to-int conversion) is out of range."""
    try:
        idx = parse_index(answer, n)
    except ValueError:
        return None, "out_of_range"
    except Exception:  # noqa: BLE001 - total by design
        return None, "unparseable"
    if idx is not None:
        return idx, None
    if not isinstance(answer, str):
        return None, "unparseable"
    if not answer.strip():
        return None, "empty"
    try:
        v = _strict_int(answer)
    except ValueError:
        return None, "out_of_range"
    except Exception:  # noqa: BLE001
        return None, "unparseable"
    return None, ("out_of_range" if v is not None else "unparseable")


def parse_int_in_range(answer: str, lo: int, hi: int) -> Optional[int]:
    """Total, length-bounded parse of a scalar choice: the STRICT integer within `[lo, hi]`, else None.

    v1-strict (parser unification), matching ``parse_index``."""
    if not answer or lo > hi:
        return None
    v = _strict_int(answer)
    return v if (v is not None and lo <= v <= hi) else None


def encode_choices(options: Sequence[T], describe: Callable[[T], str]) -> str:
    """A DATA-ONLY prompt body: the legal option set as an indexed list `index: <describe(option)>`.

    `describe` must emit ONLY the features of an option the agent is allowed to weigh — never a model
    parameter (vision/metabolism/budget cap) or another agent's private state. The choice is by index,
    so the encoding leaks nothing beyond the already-scoped options.
    """
    lines = [
        "Choose ONE option. Reply with ONLY the integer index of your choice.",
        "index: description",
    ]
    for i, opt in enumerate(options):
        lines.append(f"{i}: {describe(opt)}")
    return "\n".join(lines)


def _mediated_reason(result: object) -> Optional[str]:
    """If `result` is a real `Ask`-like ERROR (falsey `.is_ok` with an `.error.kind`), return that kind
    ("rate-limited" | "backend-unavailable" | "refused"); else None.

    Duck-typed and fail-closed (SC2): a plain string-returning stub result exposes no `.is_ok`, so this
    yields None and the caller keeps its coarse legacy reason. A missing/None error also yields None. This
    NEVER turns a fallback into an `llm` accept — it only refines the *reason* string on a fallback.
    """
    if getattr(result, "is_ok", True):
        return None
    kind = getattr(getattr(result, "error", None), "kind", None)
    return kind if isinstance(kind, str) else None


def mediated_reason(result: object) -> Optional[str]:
    """Public name (since 1.2) of `_mediated_reason`: the `Ask` error kind of a failed call, else None."""
    return _mediated_reason(result)


def _record(recorder: Optional[Callable[["Choice", str], None]], choice: "Choice", raw: str) -> None:
    """Fire the optional observability recorder for its side effect only (SC1). A recorder must NEVER
    affect the decision, so any exception it raises is swallowed. `raw` is bounded to `_ANSWER_CAP`."""
    if recorder is None:
        return
    try:
        recorder(choice, (raw or "")[:_ANSWER_CAP])
    except Exception:  # noqa: BLE001 - a broken recorder must not break a decision (fail-closed)
        pass


def request_choice(
    model_cap: object,
    options: Sequence[T],
    describe: Optional[Callable[[T], str]] = None,
    *,
    default: Optional[Callable[[], T]] = None,
    prompt: Optional[str] = None,
    recorder: Optional[Callable[["Choice", str], None]] = None,
    on_unusable: str = SUBSTITUTE,
) -> Choice:
    """Ask the LLM to pick ONE of `options` by index; fail-closed to `default()` on any failure.

    `on_unusable=NO_QUOTE` (no-substitution mode) substitutes nothing instead: an unusable answer returns
    `Choice(None, None, "none", reason)` with `classify_reply`'s reason (or the mediated error kind, or
    "exception"), and `default` is not needed. The default mode requires `default`.

    `default` is a zero-arg callable returning a legal option (e.g. the model's deterministic rule). The
    returned `Choice.value` is a member of `options` (the LLM's valid pick or the default) in the default
    mode; under `on_unusable=NO_QUOTE` it is None when the answer is unusable.
    `prompt` (optional) OVERRIDES the encoded body with an exact string — used to emit a prompt that is
    byte-identical across substrates (the shared cross-language rich/minimal builder); when given,
    `describe` is unused. `recorder` (optional) is an observability side-channel — see `_record` (it
    cannot affect the result).
    """
    if not options:
        raise ValueError("request_choice needs a non-empty option set")
    if on_unusable not in (SUBSTITUTE, NO_QUOTE):
        raise ValueError(f"on_unusable must be {SUBSTITUTE!r} or {NO_QUOTE!r}")
    if on_unusable == SUBSTITUTE and default is None:
        raise ValueError("request_choice needs a `default` unless on_unusable=NO_QUOTE")
    if prompt is None and describe is None:
        raise ValueError("request_choice needs either `describe` or an explicit `prompt`")
    body = prompt if prompt is not None else encode_choices(options, describe)
    if on_unusable == NO_QUOTE:
        return _request_choice_no_quote(model_cap, options, body, recorder)
    try:
        result = model_cap.ask(body)
        answer = result.unwrap_or("")
        idx = parse_index(answer, len(options))
    except Exception:  # noqa: BLE001 - fail-closed by design; never propagate an agent's LLM error
        ch = Choice(default(), None, "default", "exception")
        _record(recorder, ch, "")
        return ch
    if idx is not None:
        ch = Choice(options[idx], idx, "llm", "ok")
        _record(recorder, ch, answer)
        return ch
    # Fallback: refine the reason to the mediated error kind (rate-limited / backend-unavailable /
    # refused) when the cap surfaced a real Ask error; else the legacy coarse reason.
    ch = Choice(default(), None, "default", _mediated_reason(result) or "unparseable-or-refused")
    _record(recorder, ch, answer)
    return ch


def _request_choice_no_quote(model_cap, options, body, recorder) -> Choice:
    """The no-substitution path of `request_choice`: nothing is chosen unless the answer is usable."""
    try:
        result = model_cap.ask(body)
    except Exception:  # noqa: BLE001 - fail-closed by design
        ch = Choice(None, None, "none", "exception")
        _record(recorder, ch, "")
        return ch
    mediated = _mediated_reason(result)
    if mediated is not None:                    # a real Ask error: no answer was produced
        ch = Choice(None, None, "none", mediated)
        _record(recorder, ch, "")
        return ch
    try:
        answer = result.unwrap_or("")
    except Exception:  # noqa: BLE001
        ch = Choice(None, None, "none", "exception")
        _record(recorder, ch, "")
        return ch
    idx, why = classify_reply(answer if isinstance(answer, str) else "", len(options))
    if idx is not None:
        ch = Choice(options[idx], idx, "llm", "ok")
    else:
        ch = Choice(None, None, "none", why)
    _record(recorder, ch, answer if isinstance(answer, str) else "")
    return ch


def request_value_with_tool(
    model_cap: object,
    lo: int,
    hi: int,
    *,
    default: Callable[[], int],
    tool_name: str = "",
    tool_description: str = "",
    tool_fn: Optional[Callable[[], object]] = None,
    tools: "Optional[list[dict]]" = None,
    context: str = "",
    clamp: bool = False,
    recorder: Optional[Callable[["Choice", str], None]] = None,
) -> "tuple[Choice, bool]":
    """Like `request_value`, but OFFERS the LLM one or more parameterless calculator tools it MAY elect to
    call (each a deterministic function over the AGENT'S OWN state). Returns `(Choice, tool_called)` where
    `tool_called` is True iff the LLM invoked ANY offered tool.

    Two calling forms:
      • single tool  — pass `tool_name` / `tool_description` / `tool_fn` (back-compatible);
      • several tools — pass `tools=[{"name","description","fn"}, ...]` (e.g. a WTA/WTP calculator AND an
        incremental-price-change calculator). The two forms may not be mixed.

    POLA / fail-closed: the executor validates the requested tool NAME against the OFFERED set (an
    ungranted or malformed call raises → the whole decision degrades to `default()`), and every tool takes
    NO LLM-supplied arguments, so the model's only power is *which of the offered tools to call, if any*,
    never *what to compute over*. Any backend/tool failure, or a backend without function-calling, degrades
    to `default()` exactly like `request_value`. Tools are exposed only if the cap supports `ask_tool`;
    otherwise this falls back to a plain `request_value`."""
    if lo > hi:
        raise ValueError(f"request_value_with_tool needs lo<=hi (got {lo}>{hi})")
    # Normalize both calling forms to one name→fn map, preserving offer order for the prompt.
    if tools is not None:
        if tool_fn is not None:
            raise ValueError("pass either a single tool (tool_name/tool_fn) or tools=[...], not both")
        offered = [(str(t["name"]), str(t.get("description", "")), t["fn"]) for t in tools]
    elif tool_fn is not None:
        offered = [(tool_name, tool_description, tool_fn)]
    else:
        raise ValueError("request_value_with_tool needs tool_fn or tools=[...]")
    if not offered:
        raise ValueError("request_value_with_tool needs at least one tool")
    fn_map = {name: fn for (name, _desc, fn) in offered}
    if len(fn_map) != len(offered):
        raise ValueError("offered tools must have distinct names")
    names = [name for (name, _desc, _fn) in offered]
    if not hasattr(model_cap, "ask_tool"):                     # backend/cap without tool support → plain path
        return request_value(model_cap, lo, hi, default=default, context=context, clamp=clamp,
                             recorder=recorder), False
    _tool_list = ", ".join(f"`{n}`" for n in names)
    _verb = "these calculators" if len(names) > 1 else "this calculator"
    prompt = ((f"{context}\nYou may call {_tool_list} to compute {_verb}, or answer directly. "
               f"Reply with ONLY a single integer between {lo} and {hi} (inclusive).")
              if context else
              f"You may call {_tool_list}. Reply with ONLY a single integer between {lo} and {hi} (inclusive).")
    spec = [{"type": "function", "function": {
        "name": name, "description": desc,
        "parameters": {"type": "object", "properties": {}, "required": []}}}
        for (name, desc, _fn) in offered]
    state = {"called": False}

    def _exec(name, _args):
        if name not in fn_map:                                # POLA gate: only offered tools, no injection
            raise ValueError(f"ungranted tool call: {name!r}")
        state["called"] = True
        return fn_map[name]()                                 # deterministic, over the agent's own state only

    try:
        result = model_cap.ask_tool(prompt, spec, _exec)
        answer = result.unwrap_or("")
        v = parse_int_in_range(answer, lo, hi)
        clamped = False
        if v is None and clamp:
            raw = _INT_RE.search((answer or "")[:_ANSWER_CAP])
            if raw is not None:
                v = min(hi, max(lo, int(raw.group()))); clamped = True
    except Exception:  # noqa: BLE001 - fail-closed by design (bad tool-call, backend error, no support)
        ch = Choice(default(), None, "default", "exception")
        _record(recorder, ch, "")
        return ch, state["called"]
    if v is not None:
        ch = Choice(v, None, "llm", "clamped" if clamped else "ok")
        _record(recorder, ch, answer)
        return ch, state["called"]
    ch = Choice(default(), None, "default", _mediated_reason(result) or "out-of-range")
    _record(recorder, ch, answer)
    return ch, state["called"]


def tally_outcomes(agents) -> tuple[int, int, int]:
    """`tally_decisions` plus the third outcome (since 1.2): `(llm, default, none)`, where "none" counts the
    no-substitution decisions (`on_unusable=NO_QUOTE`, script mode). Resets every marker, as `tally_decisions` does."""
    llm = fallback = none = 0
    for a in agents:
        dec = getattr(a, "decided_by", None)
        if dec == "llm":
            llm += 1
        elif dec == "default":
            fallback += 1
        elif dec == "none":
            none += 1
        if dec is not None:
            a.decided_by = None
    return llm, fallback, none


def tally_decisions(agents) -> tuple[int, int]:
    """Count and RESET the per-agent `decided_by` markers a model's LLM agents set each tick.

    Returns `(llm_count, fallback_count)` over agents that decided this tick (a marker of `"llm"` or
    `"default"`); agents that did not decide (no marker / `None`) are skipped. Resets each marker to
    `None` so the next tick recounts. A shared helper so every model tallies the H4 detector identically.
    """
    llm = fallback = 0
    for a in agents:
        dec = getattr(a, "decided_by", None)
        if dec == "llm":
            llm += 1
        elif dec == "default":
            fallback += 1
        if dec is not None:
            a.decided_by = None
    return llm, fallback


def tally_agreement(agents) -> int:
    """Count and RESET the per-agent `agreed` marker: True when THIS tick's LLM pick fell in the rule's
    optimal (argmax) set — the RNG-free "accuracy = agreement with the rule" signal. Only LLM decisions
    set it (fallbacks leave it None and are skipped, so the denominator for accuracy is the LLM count).
    A separate tally from `tally_decisions` so the H4 detector's (llm, fallback) contract is unchanged."""
    agree = 0
    for a in agents:
        ag = getattr(a, "agreed", None)
        if ag:
            agree += 1
        if ag is not None:
            a.agreed = None
    return agree


def _request_value_no_quote(model_cap, lo, hi, prompt, recorder) -> Choice:
    """The no-substitution path of `request_value`: nothing is chosen unless the answer is a strict in-range integer."""
    try:
        result = model_cap.ask(prompt)
    except Exception:  # noqa: BLE001 - fail-closed by design
        ch = Choice(None, None, "none", "exception")
        _record(recorder, ch, "")
        return ch
    mediated = _mediated_reason(result)
    if mediated is not None:
        ch = Choice(None, None, "none", mediated)
        _record(recorder, ch, "")
        return ch
    try:
        answer = result.unwrap_or("")
    except Exception:  # noqa: BLE001
        ch = Choice(None, None, "none", "exception")
        _record(recorder, ch, "")
        return ch
    if not isinstance(answer, str):
        ch = Choice(None, None, "none", "unparseable")
        _record(recorder, ch, "")
        return ch
    try:
        v = _strict_int(answer) if answer.strip() else None
    except ValueError:
        v, why = None, "out_of_range"
    else:
        why = ("empty" if not answer.strip() else
               "unparseable" if v is None else
               None if lo <= v <= hi else "out_of_range")
    ch = Choice(v, None, "llm", "ok") if why is None else Choice(None, None, "none", why)
    _record(recorder, ch, answer)
    return ch


def request_value(
    model_cap: object,
    lo: int,
    hi: int,
    *,
    default: Callable[[], int],
    context: str = "",
    clamp: bool = False,
    recorder: Optional[Callable[["Choice", str], None]] = None,
    on_unusable: str = SUBSTITUTE,
) -> Choice:
    """Ask the LLM to pick an INTEGER in `[lo, hi]` (e.g. a price); fail-closed to `default()`.

    `on_unusable=NO_QUOTE` (no-substitution mode, since 1.2; template fix 1.1 of the AgenticCapital conformity plan)
    substitutes nothing: an unusable answer returns `Choice(None, None, "none", reason)` with reason "empty",
    "out_of_range" or "unparseable" (or the mediated error kind, or "exception"), `default` is never called (so it
    draws nothing from the caller's stream), and `clamp` must be False. The default mode is unchanged.

    The model supplies the legal range (already constraint-bounded, e.g. a ZI-buyer's `[floor, value]`),
    so an in-range answer cannot violate the constraint. An out-of-range answer is rejected to `default()`
    by default (POLA — the agent cannot push past the boundary); pass `clamp=True` to clamp it into range
    instead (still a legal value). Any failure → `default()`.

    Reason honesty: a strict in-range answer is `"ok"`; a `clamp=True` rescue (ANY integer in the first
    256 chars, clamped into range) is `decided_by="llm"` but `reason="clamped"` — an audit flag that the
    accept may be an incidental integer, not a well-formed answer. `recorder` (optional) is an
    observability side-channel that cannot affect the result (see `_record`).
    """
    if lo > hi:
        raise ValueError(f"request_value needs lo<=hi (got {lo}>{hi})")
    prompt = (
        f"{context}\nReply with ONLY a single integer between {lo} and {hi} (inclusive)."
        if context else
        f"Reply with ONLY a single integer between {lo} and {hi} (inclusive)."
    )
    if on_unusable not in (SUBSTITUTE, NO_QUOTE):
        raise ValueError(f"on_unusable must be {SUBSTITUTE!r} or {NO_QUOTE!r}")
    if on_unusable == NO_QUOTE:
        if clamp:
            raise ValueError("clamp=True is not allowed with on_unusable=NO_QUOTE (a clamp would invent a value)")
        return _request_value_no_quote(model_cap, lo, hi, prompt, recorder)
    try:
        result = model_cap.ask(prompt)
        answer = result.unwrap_or("")
        v = parse_int_in_range(answer, lo, hi)
        clamped = False
        if v is None and clamp:
            raw = _INT_RE.search((answer or "")[:_ANSWER_CAP])
            if raw is not None:
                v = min(hi, max(lo, int(raw.group())))
                clamped = True
    except Exception:  # noqa: BLE001 - fail-closed by design
        ch = Choice(default(), None, "default", "exception")
        _record(recorder, ch, "")
        return ch
    if v is not None:
        ch = Choice(v, None, "llm", "clamped" if clamped else "ok")
        _record(recorder, ch, answer)
        return ch
    ch = Choice(default(), None, "default", _mediated_reason(result) or "out-of-range")
    _record(recorder, ch, answer)
    return ch
