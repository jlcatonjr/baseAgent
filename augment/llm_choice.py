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
  3. On ANY failure — refusal, timeout, empty, non-integer, out-of-range, or an exception — the result
     degrades to a caller-supplied **deterministic default**. The agent can therefore only influence
     WHICH legal option/value is chosen; it can never pick an illegal one, change a model parameter, or
     crash the caller.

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


@dataclass(frozen=True)
class Choice:
    """The outcome of a choice request.

    `value` is the chosen option (`request_choice`) or integer (`request_value`). `index` is the option
    index for `request_choice` (else None). `decided_by` is `"llm"` when the model's answer was valid,
    else `"default"`. `reason` is a short tag for telemetry / the H4 "did the LLM actually run" detector.
    """

    value: object
    index: Optional[int]
    decided_by: str      # "llm" | "default"
    reason: str          # accept: "ok" (strict in-range) | "clamped" (clamp-rescued — weak, see below).
                         # fallback: "out-of-range" | "unparseable-or-refused" | "exception", or, when the
                         # cap returns a real `Ask` error, the mediated kind: "rate-limited" (free) /
                         # "backend-unavailable" (BILLED) / "refused". "clamped" still counts decided_by
                         # "llm" (an answer ran) but flags that ANY integer in the first 256 chars was
                         # clamped into range — NOT evidence of a well-formed intended answer.


def parse_index(answer: str, n: int) -> Optional[int]:
    """Total, length-bounded parse of a discrete choice: FIRST integer in a strict index `[0, n)` or None.

    No prose interpretation, no unbounded scan, no ReDoS. Any hostile/empty/garbage answer → None.
    """
    if not answer or n <= 0:
        return None
    m = _INT_RE.search(answer[:_ANSWER_CAP])
    if m is None:
        return None
    idx = int(m.group())
    return idx if 0 <= idx < n else None


def parse_int_in_range(answer: str, lo: int, hi: int) -> Optional[int]:
    """Total, length-bounded parse of a scalar choice: FIRST integer within `[lo, hi]`, else None."""
    if not answer or lo > hi:
        return None
    m = _INT_RE.search(answer[:_ANSWER_CAP])
    if m is None:
        return None
    v = int(m.group())
    return v if lo <= v <= hi else None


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
    describe: Callable[[T], str],
    *,
    default: Callable[[], T],
    recorder: Optional[Callable[["Choice", str], None]] = None,
) -> Choice:
    """Ask the LLM to pick ONE of `options` by index; fail-closed to `default()` on any failure.

    `default` is a zero-arg callable returning a legal option (e.g. the model's deterministic rule). The
    returned `Choice.value` is always a member of `options` (either the LLM's valid pick or the default).
    `recorder` (optional) is an observability side-channel — see `_record` (it cannot affect the result).
    """
    if not options:
        raise ValueError("request_choice needs a non-empty option set")
    try:
        result = model_cap.ask(encode_choices(options, describe))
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


def request_value(
    model_cap: object,
    lo: int,
    hi: int,
    *,
    default: Callable[[], int],
    context: str = "",
    clamp: bool = False,
    recorder: Optional[Callable[["Choice", str], None]] = None,
) -> Choice:
    """Ask the LLM to pick an INTEGER in `[lo, hi]` (e.g. a price); fail-closed to `default()`.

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
