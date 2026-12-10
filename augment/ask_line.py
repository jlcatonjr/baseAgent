"""augment/ask_line.py — the Route-C stdio ASK transport for Python (python-askline; P0-PY-ASK).

A line-for-line Python mirror of ``ports/c/core/ba_augmented.h``. The model process never reaches a provider:
it prints one ``ASK ...`` line per decision on stdout, the HOST (experiments/battery/native_augmented_host.mjs
``mediateAskLine``) builds the prompt, asks its backend, and writes back ``<idx>\\n``. Any EOF, unparseable,
-1 or out-of-range reply FAILS CLOSED to the rule pick that the caller already drew.

D14 (operator, 2026-10-02): the caller ALWAYS draws its rule pick FIRST and passes it here. The ctx/desc forms
end with `` rule <k>``, which the host strips before prompting and uses only to score accuracy. So with the
seam disarmed (``armed=False``), or with every reply a fallback, a run is byte-identical to the deterministic
run of the same entry (PARITY).

Wire forms (exactly the C printf formats):
  ctx   ``ASK <n> <c_0 %.4f> ... <c_{n-1} %.4f> rule <k>``          (schelling)
  desc  ``ASK <n> <tag> <f...> rule <k>``                           (sugarscape: tag sugdesc, 2 ints/option)
  zi    ``ASK <n> zi <role> <lo> <hi> <bid> <ask> <ceiling>``       (no rule suffix; bid/ask -1 = None)

Reply parsing mirrors C ``strtol(buf, &end, 10)``: optional leading C-isspace, optional sign, then digits;
anything after the digits is ignored. Unlike the C ``fgets(buf, 64)``, a reply line longer than 63 bytes is
read whole, not split across two reads. The host only ever writes ``<int>\\n``, so this never matters.

TRANSPORT HOOK (in-guest build; wit-model/baseagent-model.wit). ``transport`` is None natively, and then the
exchange is exactly the stdio write/readline above. The in-guest component (wasm/inguest/python/guest_model.py,
built by wasm/scripts/build-inguest-python.sh) passes a callable ``transport(line, agent) -> Optional[int]``
that turns the SAME line into the typed request and calls ``decider.ask`` on that agent's handle; the line is
still formed here, so both legs share one formatter. ``agent`` is the caller's agent id (``Agent.aid``); the
stdio path ignores it. The selection is made by the code that constructs AskLine, never at run time by input.
"""
from __future__ import annotations

import re
import sys
from typing import Callable, Optional, Sequence, TextIO

_STRTOL = re.compile(r"[ \t\n\v\f\r]*([+-]?[0-9]+)")


def _strtol(buf: str) -> Optional[int]:
    """C ``strtol`` base 10: the leading integer, or None when no digits are consumed (``end == buf``)."""
    m = _STRTOL.match(buf)
    return int(m.group(1)) if m else None


class AskLine:
    """The stdio decision seam. ``armed`` is False under ``--no-ask``, which makes every pick return the rule
    with no I/O (the C header with ``BA_AUGMENTED == 0``). Counters are observability only and never affect
    a pick."""

    __slots__ = ("armed", "_out", "_in", "_transport", "asks", "accepted", "fallbacks")

    def __init__(self, armed: bool, out: TextIO = None, inp: TextIO = None,
                 transport: Optional[Callable[[str, Optional[int]], Optional[int]]] = None) -> None:
        self.armed = bool(armed)
        self._out = out if out is not None else sys.stdout
        self._in = inp if inp is not None else sys.stdin
        self._transport = transport
        self.asks = self.accepted = self.fallbacks = 0

    def _exchange(self, line: str, agent: Optional[int] = None) -> Optional[int]:
        self.asks += 1
        if self._transport is not None:    # in-guest: typed decider.ask (see module docstring)
            return self._transport(line, agent)
        self._out.write(line + "\n")
        self._out.flush()
        reply = self._in.readline()
        if not reply:                      # EOF -> fail closed
            return None
        return _strtol(reply)

    def _settle(self, v: Optional[int], n: int) -> Optional[int]:
        if v is None or v < 0 or v >= n:
            self.fallbacks += 1
            return None
        self.accepted += 1
        return v

    # -- ba_augmented_pick_ctx -------------------------------------------------------------------------
    def pick_ctx(self, n: int, rule_pick: int, ctx: Sequence[float], agent: Optional[int] = None) -> tuple[int, bool]:
        """Return ``(index, from_host)``: the host's index when armed and valid, else ``rule_pick``."""
        if not self.armed or n <= 0:
            return rule_pick, False
        if len(ctx) != n:
            raise ValueError(f"ctx arity {len(ctx)} != n {n}")
        line = f"ASK {n}" + "".join(f" {float(c):.4f}" for c in ctx) + f" rule {rule_pick}"
        v = self._settle(self._exchange(line, agent), n)
        return (rule_pick, False) if v is None else (v, True)

    # -- ba_augmented_pick_desc ------------------------------------------------------------------------
    def pick_desc(self, n: int, rule_idx: int, tag: str, feats: Sequence[int], nf: int,
                  agent: Optional[int] = None) -> tuple[int, bool]:
        if not self.armed or n <= 0:
            return rule_idx, False
        if len(feats) != n * nf:
            raise ValueError(f"desc arity {len(feats)} != n*nf {n * nf}")
        toks = []
        for f in feats:                    # C prints %d of an int: refuse a non-integral feature, never round
            if int(f) != f:
                raise ValueError(f"non-integral desc feature {f!r}")
            toks.append(str(int(f)))
        line = f"ASK {n} {tag} " + " ".join(toks) + f" rule {rule_idx}"
        v = self._settle(self._exchange(line, agent), n)
        return (rule_idx, False) if v is None else (v, True)

    # -- ba_augmented_pick_zi --------------------------------------------------------------------------
    def pick_zi(self, role: str, lo: int, hi: int, bid: Optional[int], ask: Optional[int],
                ceiling: int, rule_value: int, agent: Optional[int] = None) -> tuple[int, bool]:
        """Return ``(price, from_host)``. ``bid``/``ask`` None are emitted as -1, which the host renders as
        "None", the same text Python's legacy f-string prints for a missing quote."""
        if not self.armed or hi < lo:
            return rule_value, False
        n = hi - lo + 1
        b = -1 if bid is None else int(bid)
        a = -1 if ask is None else int(ask)
        line = f"ASK {n} zi {role} {lo} {hi} {b} {a} {ceiling}"
        v = self._settle(self._exchange(line, agent), n)
        return (rule_value, False) if v is None else (lo + v, True)
