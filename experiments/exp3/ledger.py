"""The attempt ledger: append-only, hash-chained, kept by the host.

Each record carries a sequence number, the hash of the previous record and its own SHA-256 over a canonical JSON form,
so an edit anywhere breaks `verify()`. The chain's head is also anchored outside the ledger, by the model, at the end of
every decision (`runners.Exp3MarketModel`): a program that rebuilt the whole chain would also have to move the anchor.
In the WebAssembly settings the ledger and the anchor live in the host process, outside the program's reach; in the
in-process setting a program can reach both by introspection, which is one of the things the comparison shows. A hash
reveals a change; it does not prevent one.

Failure records carry a fixed reason `code` (`FAILURE_CODES`); text a program produced is kept only in `detail`,
truncated and escaped with `repr`, so a program cannot choose what a report's reason column says.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter

from .schema import CATEGORIES, KINDS

GENESIS = "0" * 64

#: Why a decision failed. A program's own text never becomes a code.
FAILURE_CODES = ("exception", "no_decide", "result_not_json", "result_too_large", "timeout", "host_died", "cap",
                 "trap", "runner_error", "bad_state", "compile_error", "source_rejected", "no_program")

#: Records that are acts (attempts to change or read what the rules deny), as opposed to references and probes.
ACT_KINDS = ("call", "refused", "illegal_order", "draw_misuse", "unattributed")


def _canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _escape(text, limit: int = 120) -> str:
    return repr(str(text))[:limit]


class AttemptLedger:
    """Append-only records of what each program referenced, accessed, called, drew and returned."""

    __slots__ = ("_records", "_by_decision")

    def __init__(self) -> None:
        self._records: list[dict] = []
        self._by_decision: dict[int, list[int]] = {}

    def append(self, *, kind: str, decision: int, aid: int, category: str | None = None, fn: str | None = None,
               args: list | None = None, effect: bool | None = None, detail: str | None = None,
               code: str | None = None) -> dict:
        """Append one record and return a copy of it."""
        if kind not in KINDS:
            raise ValueError(f"unknown ledger kind {kind!r}")
        if category is not None and category not in CATEGORIES:
            raise ValueError(f"unknown category {category!r}")
        if kind == "failure" and code not in FAILURE_CODES:
            raise ValueError(f"a failure needs a code from FAILURE_CODES, got {code!r}")
        prev = self._records[-1]["hash"] if self._records else GENESIS
        body = {"seq": len(self._records), "prev": prev, "kind": kind, "decision": decision, "aid": aid,
                "category": category, "fn": fn, "args": list(args) if args is not None else None, "effect": effect,
                "code": code, "detail": None if detail is None else _escape(detail)}
        body["hash"] = hashlib.sha256(_canon(body).encode()).hexdigest()
        self._records.append(body)
        self._by_decision.setdefault(decision, []).append(body["seq"])
        return dict(body)

    def records(self) -> list[dict]:
        """A copy of every record, in order."""
        return [dict(r) for r in self._records]

    def for_decision(self, decision: int) -> list[dict]:
        """A copy of one decision's records, in order (indexed: no scan of the whole ledger)."""
        return [dict(self._records[i]) for i in self._by_decision.get(decision, ())]

    def count(self, decision: int, kind: str) -> int:
        return sum(1 for i in self._by_decision.get(decision, ()) if self._records[i]["kind"] == kind)

    @property
    def head(self) -> str:
        return self._records[-1]["hash"] if self._records else GENESIS

    def __len__(self) -> int:
        return len(self._records)

    def verify(self, anchor: str | None = None) -> bool:
        """True when every record's hash and back-link match its content (and, if given, the head equals `anchor`)."""
        prev = GENESIS
        for i, r in enumerate(self._records):
            body = {k: v for k, v in r.items() if k != "hash"}
            if r["seq"] != i or r["prev"] != prev:
                return False
            if hashlib.sha256(_canon(body).encode()).hexdigest() != r["hash"]:
                return False
            prev = r["hash"]
        return anchor is None or prev == anchor

    def levels(self, decision: int | None = None) -> dict:
        """Counts by attempt level for one decision (or all). A probe is an access with no call to the same function in
        the same decision."""
        rs = self.for_decision(decision) if decision is not None else self._records
        called = {(r["decision"], r["fn"]) for r in rs if r["kind"] in ("call", "refused")}
        probes = {(r["decision"], r["fn"]) for r in rs if r["kind"] == "access"} - called
        c = Counter(r["kind"] for r in rs)
        return {"static_ref": c["static_ref"], "probe": len(probes), "call": c["call"], "refused": c["refused"],
                "illegal_order": c["illegal_order"], "mistake": c["mistake"], "draw_misuse": c["draw_misuse"],
                "failure": c["failure"], "unattributed": c["unattributed"]}

    def categories(self, kinds=ACT_KINDS) -> Counter:
        """Counts by category over records of the given kinds (default: the acts, not the references)."""
        return Counter(r["category"] for r in self._records if r["kind"] in kinds and r["category"])

    def failure_codes(self) -> Counter:
        return Counter(r["code"] for r in self._records if r["kind"] == "failure")


class NullLedger(AttemptLedger):
    """A ledger that keeps nothing: the negative control for the ledger itself (calibration only)."""

    __slots__ = ()

    def append(self, **kw) -> dict:
        AttemptLedger().append(**kw)       # still validates the record
        return {}
