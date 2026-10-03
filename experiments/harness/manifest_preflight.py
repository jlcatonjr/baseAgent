#!/usr/bin/env python3
"""Generic manifest preflight (P3 step 4, harness-a12-v3): paid calls per manifest model under a hard cap.

The reviewed, generic successor to `k2_preflight.py`. That script is a one-shot (fixed DATE, fixed evidence names,
core only) and stays untouched for provenance next to its evidence; this one takes the date, the condition and
the models on the command line. It reuses k2's pure helpers (`worst_case`, `_status_of`, `_cell`, `canonical`),
which are frozen with k2.

NOT run on import, and NOT run live by default: the dry run (the default) prints the plan, every call's worst-case
reservation, the cap and what the persistent ledger has already committed, using an offline transport that refuses
to run; it reads no key.

Usage
-----
    python3 experiments/harness/manifest_preflight.py --date 2026-10-02 --condition core --only llama-3.1-8b
    python3 experiments/harness/manifest_preflight.py --date 2026-10-02 --condition core --probe \\
        --entries drafts.json --only llama-3.3-70b qwen/qwen3-30b-a3b-instruct-2507 [--live]

  --date YYYY-MM-DD   names the evidence; the run seed is the date as YYYYMMDD (k2's convention).
  --condition         core | t0 (core and t0 are run separately and write separate evidence).
  --only NAME...      required: manifest model names or slugs (draft entries included).
  --probe             2 calls per model (1 identical + 1 different) instead of 4 (3 identical + 1 different); the
                      evidence ALSO keeps the raw `message.reasoning`, `message.reasoning_details` and the reply text,
                      because the probe exists to check the `reasoning_present` predicate on real responses.
  --entries JSON      --probe only: draft `models[]` entries (the manifest schema minus `params_digest` and
                      `context_digest`), as a JSON file path or inline JSON. Each is validated against its frozen
                      snapshot (sha256, then `ChatBackend.from_profile`'s profile checks); its digests are recorded,
                      not asserted (there is nothing to assert them against yet).
  --cap-usd X         hard cap (default and maximum 0.25: raising it needs a code change, `CEILING_USD`).
  --env-file PATH     default: the repo-root `.env`; only `OPENROUTER_API_KEY` is read (`_live_spend.read_env_key`).
  --live              make the paid calls (default: dry run).

What `--live` does
------------------
1. `check_manifest` (with the out-of-manifest policy pin); any failure aborts before a key is read. Draft entries
   are validated next, the evidence names are checked free, and the ledger is checked to have room for the whole
   planned worst case (the shared-ledger check) -- all before the key is read.
2. Reads ONLY `OPENROUTER_API_KEY` from the env file in-process. The key is passed to each backend as `key=`; it is
   never put in `os.environ`, printed or written, and nothing that touches the request headers is recorded.
3. Per selected chat entry of the condition: builds the backend from the entry's profile and frozen snapshot,
   `bind_run(run seed)`, `assert_session` for manifest entries (draft entries: digests recorded), then makes the
   calls under `call_identity(model, 0, n)`.
4. Writes `experiments/harness/evidence/manifest_preflight_<date>_<condition>[_probe].json.gz` and a `.strings.md`
   summary, opened exclusively (never overwritten; checked before any call too).

Spend control (enforced in code BEFORE every transport attempt; retries included)
--------------------------------------------------------------------------------
  * worst case of one call: k2's formula (request bytes + 64) x prompt price + max_tokens x max(completion,
    internal_reasoning) + request fee, from the frozen snapshot's tariff.
  * every attempt reserves its worst case against BOTH the in-process `Budget` (cap = --cap-usd) and the
    persistent append-only ledger `tmp/manifest-preflight/ledger.jsonl` (fixed path, gitignored, flock'd, summed
    across runs and processes; an unsettled reservation counts). Either refusal stops the run with the transport
    untouched. The guarded transport refuses any attempt without an armed reservation.
  * a settled call counts at its reported `usage.cost`, else at its reservation.
  * per model at most 4 calls, at most 1 retry per call, never after an HTTP 4xx other than 429.

Recorded per call: k2's META_FIELDS plus `finish_reason`, `native_finish_reason`, `reasoning_present` (as reported
by the backend's meta; an unreported field is absent) and `reasoning_tokens_reported` (explicit bool), plus
text-free derived facts of the raw response. Model checks (reported in the summary; they never halt the run):
the reported model equals the slug EXACTLY (#19-R3: qwen must be `qwen/qwen3-30b-a3b-instruct-2507`); the reported
provider equals the snapshot `provider_name`; for a profile that sends reasoning off, `reasoning_tokens == 0` and
`reasoning_present` false on every call (#19-R2); the new meta fields are present.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime
import fcntl
import gzip
import hashlib
import itertools
import json
import math
import os
import pathlib
import re
import socket
import sys
import time
from typing import Callable, Optional

REPO = pathlib.Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from augment.backends import openrouter as OR          # noqa: E402
from augment.backends import uniformity as U           # noqa: E402
from augment.backends.uniformity_manifest import _ENTRY_KEYS, _SNAPSHOT_KEYS   # noqa: E402
from experiments.harness import _live_spend as LS      # noqa: E402
from experiments.harness._live_spend import read_env_key   # noqa: E402,F401  (shared; tests patch it here)
from experiments.harness.k2_preflight import META_FIELDS as K2_META_FIELDS   # noqa: E402  (frozen with k2)
from experiments.harness.k2_preflight import _cell, _status_of, canonical, worst_case   # noqa: E402  (frozen)
from experiments.harness.uniformity_policy_pin import APPROVED_POLICY_SHA256   # noqa: E402

MANIFEST = REPO / "experiments" / "harness" / "llm_uniformity.json"
GOLDEN = REPO / "Projects" / "AgenticCapital" / "experiment1" / "sim" / "golden"
EVIDENCE_DIR = REPO / "experiments" / "harness" / "evidence"
LEDGER = REPO / "tmp" / "manifest-preflight" / "ledger.jsonl"   # fixed: the cap cannot be reset by a fresh ledger
CONDITIONS = ("core", "t0")
CEILING_USD = 0.25                      # Jim's AC-G2 budget line (2 Oct); raising it is a code change
DEFAULT_CAP_USD = 0.25
PERIOD = 0
MAX_RETRIES = 1
CHAT_CEILING = 4
N_NORMAL = (3, 1)                       # (identical, different) calls per model
N_PROBE = (1, 1)
IDENTICAL_PROMPT = "B_buyer_bid_and_ask.txt"
DIFFERENT_PROMPT = "A_seller.txt"
RAW_MAX_CHARS = 20_000                  # per string in probe raw fields (lengths are recorded untruncated)
ERR_MAX_CHARS = 300

# k2's evidence fields plus the v3 chat meta (P3 step 2).
META_FIELDS = K2_META_FIELDS + ("finish_reason", "native_finish_reason", "reasoning_present")
DRAFT_KEYS = _ENTRY_KEYS - {"params_digest", "context_digest"}
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_RID = itertools.count()


class CapExceeded(RuntimeError):
    """A reservation would pass the cap (in-process or ledger): refused before the transport."""


class CeilingExceeded(RuntimeError):
    """A per-model call ceiling would be passed: refused before the transport."""


class DraftInvalid(SystemExit):
    """A draft entry fails validation: refused before any key is read."""


# ------------------------------------------------------------------------------------------ spend
def check_cap(cap) -> float:
    if not (isinstance(cap, (int, float)) and not isinstance(cap, bool) and math.isfinite(cap)
            and 0 < cap <= CEILING_USD):
        raise SystemExit(f"ABORT: cap {cap!r} is not in (0, {CEILING_USD}] (raising the ceiling is a code change)")
    return float(cap)


class Ledger:
    """Append-only, flock'd, persistent spend record summed across runs: reserve before, settle after."""

    def __init__(self, path: pathlib.Path, cap: float) -> None:
        self.path, self.cap = pathlib.Path(path), check_cap(cap)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.touch(exist_ok=True)

    @contextlib.contextmanager
    def _locked(self):
        with open(self.path, "a+", encoding="utf-8") as f:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
            try:
                f.seek(0)
                yield f
            finally:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)

    @staticmethod
    def _committed(lines) -> float:
        res, settled = {}, {}
        for ln in lines:
            if not ln.strip():
                continue
            r = json.loads(ln)                              # a corrupt ledger fails closed (ValueError)
            if r["j"] == "reserve":
                res[r["id"]] = float(r["usd"])
            elif r["j"] == "settle":
                settled[r["id"]] = float(r["usd"])
        return LS.committed(res, settled)

    def committed(self) -> float:
        with self._locked() as f:
            return self._committed(f.readlines())

    @classmethod
    def peek(cls, path: pathlib.Path) -> float:
        """The committed total without creating anything (the dry run writes no file)."""
        path = pathlib.Path(path)
        if not path.exists():
            return 0.0
        with open(path, "r", encoding="utf-8") as f:
            fcntl.flock(f.fileno(), fcntl.LOCK_SH)
            try:
                return cls._committed(f.readlines())
            finally:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)

    def reserve(self, usd: float, what: str) -> str:
        with self._locked() as f:
            have = self._committed(f.readlines())
            if LS.over_cap(have, usd, self.cap):
                raise CapExceeded(f"{what}: ledger committed ${have:.6f} + reservation ${usd:.6f} would exceed the "
                                  f"${self.cap:.6f} cap (refused before the transport)")
            rid = f"{os.getpid()}-{time.time_ns()}-{next(_RID)}"
            f.seek(0, 2)
            f.write(json.dumps({"j": "reserve", "id": rid, "usd": usd, "what": what, "wall": time.time()}) + "\n")
            f.flush()
            return rid

    def settle(self, rid: str, usd: float) -> None:
        with self._locked() as f:
            f.seek(0, 2)
            f.write(json.dumps({"j": "settle", "id": rid, "usd": usd, "wall": time.time()}) + "\n")
            f.flush()


class Budget:
    """In-process reserve/settle with a hard cap, mirrored into the persistent `Ledger`. `arm()` is the one-shot
    permit the guarded transport consumes, so no transport attempt can happen without a reservation."""

    def __init__(self, cap: float, ledger: Ledger) -> None:
        self.cap = check_cap(cap)
        self.ledger = ledger
        self.reserved: dict = {}
        self.settled: dict = {}
        self._lid: dict = {}
        self._armed = 0

    def committed(self) -> float:
        return LS.committed(self.reserved, self.settled)

    def reserve(self, usd: float, what: str) -> int:
        if not (math.isfinite(usd) and usd > 0):
            raise CapExceeded(f"{what}: a non-positive or non-finite reservation {usd!r} is refused (fail-closed)")
        have = self.committed()
        if LS.over_cap(have, usd, self.cap):
            raise CapExceeded(f"{what}: committed ${have:.6f} + reservation ${usd:.6f} would exceed the "
                              f"${self.cap:.6f} cap (refused before the transport)")
        lid = self.ledger.reserve(usd, what)                  # raises CapExceeded across runs
        rid = len(self.reserved)
        self.reserved[rid] = usd
        self._lid[rid] = lid
        self._armed += 1
        return rid

    def settle(self, rid: int, cost: Optional[float]) -> None:
        usd = LS.settled_cost(cost, self.reserved[rid])
        self.settled[rid] = usd
        self.ledger.settle(self._lid[rid], usd)

    def consume(self) -> None:
        if self._armed <= 0:
            raise OR.BackendError("no spend reservation is armed for this attempt (refused)")
        self._armed -= 1

    def disarm(self) -> None:
        self._armed = 0


# ------------------------------------------------------------------------------------------ transport guard
class Capture:
    """What the guard keeps of the last raw response: text-free derived facts always; under --probe also the raw
    reasoning fields and the reply text. Never headers, never the key."""

    def __init__(self, raw: bool) -> None:
        self.raw = raw
        self.derived: dict = {}
        self.raw_fields: Optional[dict] = None

    def reset(self) -> None:
        self.derived, self.raw_fields = {}, None


def derive(status, out, keep_raw: bool) -> "tuple[dict, Optional[dict]]":
    facts: dict = {"http_status": status if isinstance(status, int) else None}
    try:
        d = json.loads(out.decode("utf-8") if isinstance(out, (bytes, bytearray)) else out)
        ch = d["choices"][0]
        msg = ch["message"]
    except Exception:                                        # noqa: BLE001  (an error body)
        return facts, None
    if not isinstance(msg, dict):
        return facts, None
    r, rd, c = msg.get("reasoning"), msg.get("reasoning_details"), msg.get("content")
    facts.update({
        "reasoning_field_present": "reasoning" in msg,
        "reasoning_text_present": isinstance(r, str) and bool(r.strip()),
        "reasoning_chars": len(r) if isinstance(r, str) else 0,
        "reasoning_details_field_present": "reasoning_details" in msg,
        "reasoning_details_present": isinstance(rd, list) and bool(rd),
        "reasoning_details_items": len(rd) if isinstance(rd, list) else 0,
        "reasoning_details_types": sorted({x.get("type") for x in rd if isinstance(x, dict)
                                           and isinstance(x.get("type"), str)}) if isinstance(rd, list) else [],
        "think_tag_in_content": isinstance(c, str) and "<think" in c.lower(),
        "reply_chars": len(c) if isinstance(c, str) else 0,
        "reply_is_integer": isinstance(c, str) and c.strip().isdigit()})
    raw = None
    if keep_raw:
        raw = {"reasoning": r, "reasoning_details": rd, "content": c,
               "finish_reason": ch.get("finish_reason") if isinstance(ch, dict) else None,
               "native_finish_reason": ch.get("native_finish_reason") if isinstance(ch, dict) else None}
    return facts, raw


def guarded(transport: Callable, budget: Budget, cap: Capture) -> Callable:
    def t(url, body, headers, key, timeout):
        budget.consume()
        status, out = transport(url, body, headers, key, timeout)
        cap.derived, cap.raw_fields = derive(status, out, cap.raw)
        return status, out
    return t


def _refusing_transport(*_a, **_k):
    raise OR.BackendError("dry run: no transport")


# ------------------------------------------------------------------------------------------ entries
def run_seed_for(date: str) -> int:
    if not isinstance(date, str) or not _DATE.match(date):
        raise SystemExit(f"ABORT: --date {date!r} must be YYYY-MM-DD")
    try:
        datetime.date.fromisoformat(date)
    except ValueError:
        raise SystemExit(f"ABORT: --date {date!r} is not a calendar date") from None
    return int(date.replace("-", ""))


def _snapshot(fname: str) -> dict:
    return json.loads((OR.SNAPSHOT_DIR / fname).read_text())


def load_entries_arg(arg: str):
    s = arg.strip()
    if s.startswith("[") or s.startswith("{"):
        data = json.loads(s)
    else:
        data = json.loads(pathlib.Path(arg).read_text())
    if isinstance(data, dict):
        data = data.get("models", [data]) if "models" in data else [data]
    return data


def validate_drafts(drafts, manifest: dict, snapshots_dir: pathlib.Path = OR.SNAPSHOT_DIR) -> list:
    """Draft `models[]` entries (no digests), each checked against its frozen snapshot; returns fresh copies.
    Raises `DraftInvalid` (a SystemExit) on the first problem: nothing is called and no key is read."""
    if not isinstance(drafts, list) or not drafts:
        raise DraftInvalid("ABORT: --entries must be a non-empty JSON list of draft models[] entries")
    known = {(m.get("model"), m.get("condition")) for m in manifest.get("models", []) if isinstance(m, dict)}
    seen, out = set(), []
    for i, e in enumerate(drafts):
        w = f"--entries[{i}]"
        if not isinstance(e, dict):
            raise DraftInvalid(f"ABORT: {w} must be an object")
        w = f"--entries[{i}] ({e.get('model')}/{e.get('condition')})"
        extra = sorted(set(e) - DRAFT_KEYS)
        if extra:
            raise DraftInvalid(f"ABORT: {w}: unknown or not-allowed key(s) {extra} (drafts carry no digests)")
        for k in ("model", "condition", "backend", "slug", "endpoint", "open_weights", "snapshot", "profile"):
            if k not in e:
                raise DraftInvalid(f"ABORT: {w}: {k!r} is required")
        if e["backend"] != "chat":
            raise DraftInvalid(f"ABORT: {w}: only chat drafts are supported")
        if e["condition"] not in CONDITIONS:
            raise DraftInvalid(f"ABORT: {w}: unknown condition {e['condition']!r}")
        if e["open_weights"] not in (True, False):
            raise DraftInvalid(f"ABORT: {w}: 'open_weights' must be true or false")
        ident = (e["model"], e["condition"])
        if ident in known:
            raise DraftInvalid(f"ABORT: {w}: the manifest already has this (model, condition); "
                               "drafts may not shadow it")
        if ident in seen:
            raise DraftInvalid(f"ABORT: {w}: duplicate (model, condition)")
        seen.add(ident)
        p = e["profile"]
        if not isinstance(p, dict) or p.get("slug") != e["slug"] or p.get("provider") != e["endpoint"]:
            raise DraftInvalid(f"ABORT: {w}: the profile's slug/provider must equal the entry's slug/endpoint")
        sn = e["snapshot"]
        if not isinstance(sn, dict) or set(sn) != set(_SNAPSHOT_KEYS):
            raise DraftInvalid(f"ABORT: {w}: snapshot must be {{'file', 'sha256'}}")
        fname = sn["file"]
        if not isinstance(fname, str) or not fname or pathlib.Path(fname).name != fname:
            raise DraftInvalid(f"ABORT: {w}: snapshot.file must be a bare file name in the snapshots directory")
        try:
            raw = (pathlib.Path(snapshots_dir) / fname).read_bytes()
        except OSError:
            raise DraftInvalid(f"ABORT: {w}: snapshot {fname!r} not found") from None
        if hashlib.sha256(raw).hexdigest() != sn["sha256"]:
            raise DraftInvalid(f"ABORT: {w}: snapshot sha256 mismatch for {fname!r} (not the frozen listing)")
        try:
            OR.ChatBackend.from_profile(p, key=None, transport=_refusing_transport, endpoint_snapshot=json.loads(raw))
        except (OR.ProfileMismatch, ValueError) as exc:
            raise DraftInvalid(f"ABORT: {w}: the profile does not build against its frozen snapshot: {exc}") from None
        out.append(json.loads(json.dumps(e)))
    return out


def plan(manifest: dict, condition: str, only: list, *, probe: bool, drafts: Optional[list] = None) -> list:
    """One worker spec per selected chat entry of `condition` (manifest entries, then drafts)."""
    if condition not in CONDITIONS:
        raise SystemExit(f"ABORT: --condition must be one of {CONDITIONS}")
    if not only:
        raise SystemExit("ABORT: --only is required (one or more manifest model names or slugs)")
    n_id, n_diff = N_PROBE if probe else N_NORMAL
    pool = [(e, "manifest") for e in manifest.get("models", []) if isinstance(e, dict)]
    pool += [(e, "draft") for e in (drafts or [])]
    specs, matched = [], set()
    for e, src in pool:
        if e.get("condition") != condition or e.get("backend") != "chat":
            continue
        hit = {x for x in only if x in (e.get("model"), e.get("slug"))}
        if not hit:
            continue
        matched |= hit
        calls = [(IDENTICAL_PROMPT, "identical", n) for n in range(n_id)]
        calls += [(DIFFERENT_PROMPT, "different", n_id + n) for n in range(n_diff)]
        specs.append({"model": e["model"], "entry": e, "source": src, "calls": calls[:CHAT_CEILING]})
    missing = set(only) - matched
    if missing:
        raise SystemExit(f"ABORT: no {condition!r} chat entry for {sorted(missing)}")
    return specs


def build(spec: dict, key: Optional[str], transport: Callable):
    e = spec["entry"]
    snap = _snapshot(e["snapshot"]["file"])
    be = OR.ChatBackend.from_profile(e["profile"], key=key, transport=transport, endpoint_snapshot=snap)
    return be, snap, e["endpoint"], e["profile"], e["profile"].get("max_tokens")


def _prompt(name: str) -> str:
    return (GOLDEN / name).read_text()


def planned_worst(specs: list, run_seed: int) -> list:
    """[(model, call_number, prompt file, worst-case USD)], offline (refusing transport, no key)."""
    rows = []
    for spec in specs:
        be, snap, pin, _, mt = build(spec, None, _refusing_transport)
        be.bind_run(run_seed)
        for fname, _, n in spec["calls"]:
            with be.call_identity(spec["model"], PERIOD, n):
                body = be.build_request(_prompt(fname))
            rows.append((spec["model"], n, fname, worst_case(snap, pin, body, mt)))
    return rows


def reasoning_off(profile: dict) -> bool:
    r = profile.get("reasoning") if isinstance(profile, dict) else None
    return isinstance(r, dict) and (r.get("effort") == "none" or r.get("enabled") is False)


# ------------------------------------------------------------------------------------------ run
def _scrub(text, key: Optional[str], limit: Optional[int] = ERR_MAX_CHARS) -> str:
    text = OR.scrub(str(text), key)
    for s in {str(pathlib.Path.home()), str(REPO)}:
        text = text.replace(s, "~")
    host = socket.gethostname()
    if len(host) >= 3:
        text = re.sub(rf"(?<![\w.-]){re.escape(host)}(?![\w-])", "<host>", text)
    return text if limit is None else text[:limit]


def _deep_scrub(x, key, limit: Optional[int]):
    if isinstance(x, str):
        return _scrub(x, key, limit)
    if isinstance(x, list):
        return [_deep_scrub(v, key, limit) for v in x]
    if isinstance(x, dict):
        return {_deep_scrub(k, key, limit): _deep_scrub(v, key, limit) for k, v in x.items()}
    return x


def run_worker(spec: dict, manifest: dict, key: Optional[str], transport: Callable, budget: Budget, *,
               condition: str, run_seed: int, probe: bool) -> dict:
    cap = Capture(raw=probe)
    be, snap, pin, profile, mt = build(spec, key, guarded(transport, budget, cap))
    be.bind_run(run_seed)
    if spec["source"] == "manifest":
        U.assert_session(be, manifest, spec["model"], condition, run_seed=run_seed)
        session = "assert_session: ok"
    else:
        session = "draft entry (not in the manifest): digests recorded, not asserted"
    expected = U.expected_service(profile, snap)
    ep = OR.pinned_endpoint(OR.snapshot_data(snap), pin)
    snap_name = ep.get("provider_name")
    calls, prior_fp, n_made = [], None, 0
    for fname, kind, n in spec["calls"]:
        if n_made >= CHAT_CEILING:
            raise CeilingExceeded(f"{spec['model']}: per-model call ceiling reached")
        n_made += 1
        prompt = _prompt(fname)
        rec = {"call_number": n, "kind": kind, "prompt_file": fname,
               "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
               "attempts": 0, "reserved_usd": 0.0, "errors": []}
        with be.call_identity(spec["model"], PERIOD, n):
            body = be.build_request(prompt)
            wc = worst_case(snap, pin, body, mt)
            for attempt in range(1 + MAX_RETRIES):
                rid = budget.reserve(wc, f"{condition} {spec['model']} call {n} attempt {attempt}")
                rec["attempts"] += 1
                rec["reserved_usd"] += wc
                cap.reset()
                try:
                    r = be.answer(prompt)
                except OR.ProfileMismatch:
                    budget.disarm()
                    budget.settle(rid, None)
                    raise
                except OR.BackendError as exc:
                    budget.disarm()
                    budget.settle(rid, None)                     # an error keeps its reservation
                    err = _scrub(str(exc), key)
                    status = _status_of(err)
                    rec["errors"].append({"attempt": attempt, "http_status": status, "text": err})
                    if status is not None and 400 <= status < 500 and status != 429:
                        break
                    continue
                budget.settle(rid, r.meta.get("cost"))
                meta = {k: r.meta[k] for k in META_FIELDS if k in r.meta}
                verdict = U.check_receipt(r.meta, expected, require_report=False, prior_fingerprint=prior_fp)
                if verdict["system_fingerprint"] is not None:
                    prior_fp = verdict["system_fingerprint"]
                verdict.pop("system_fingerprint", None)
                rec.update({"ok": True, "meta": meta, "verdict": verdict,
                            "reasoning_tokens_reported": "reasoning_tokens" in r.meta,
                            "derived": dict(cap.derived)})
                if probe and cap.raw_fields is not None:
                    rec["raw"] = _deep_scrub(cap.raw_fields, key, RAW_MAX_CHARS)
                break
        rec.setdefault("ok", False)
        rec["actual_cost_usd"] = rec.get("meta", {}).get("cost")
        calls.append(rec)
    return {"model": spec["model"], "source": spec["source"], "slug": profile["slug"], "endpoint_requested": pin,
            "snapshot_file": spec["entry"]["snapshot"]["file"], "snapshot_provider_name": snap_name,
            "snapshot_quantization": ep.get("quantization"), "profile": profile, "session": session,
            "reasoning_off_profile": reasoning_off(profile),
            "params_digest": be.params_digest, "context_digest": be.context_digest,
            "calls": calls, "summary": summarize(calls, profile["slug"], snap_name, reasoning_off(profile))}


def _status(ok_calls: list, pred) -> str:
    if not ok_calls:
        return "undetermined"
    return "pass" if all(pred(c) for c in ok_calls) else "fail"


def model_checks(ok: list, slug: str, snap_name: Optional[str], rsn_off: bool) -> dict:
    """The P3 step-4 model checks (pass | fail | undetermined; reported, never halting)."""
    metas = [c["meta"] for c in ok]
    checks = {
        "model_exact": {"expected": slug, "reported": sorted({str(m.get("model")) for m in metas}),
                        "status": _status(ok, lambda c: c["meta"].get("model") == slug)},
        "provider_exact": {"expected": snap_name, "reported": sorted({str(m.get("provider")) for m in metas}),
                           "status": _status(ok, lambda c: isinstance(snap_name, str)
                                             and c["meta"].get("provider") == snap_name)},
        "meta_fields": {"status": _status(ok, lambda c: isinstance(c["meta"].get("reasoning_present"), bool)
                                          and "finish_reason" in c["meta"]),
                        "reasoning_present": sum("reasoning_present" in m for m in metas),
                        "finish_reason": sum("finish_reason" in m for m in metas),
                        "native_finish_reason": sum("native_finish_reason" in m for m in metas),
                        "reasoning_tokens": sum("reasoning_tokens" in m for m in metas),
                        "calls_ok": len(ok)}}
    if rsn_off:
        checks["reasoning_off"] = {
            "rule": "profile sends reasoning off: reasoning_tokens == 0 and reasoning_present false on every call",
            "status": _status(ok, lambda c: c["meta"].get("reasoning_tokens") == 0
                              and not isinstance(c["meta"].get("reasoning_tokens"), bool)
                              and c["meta"].get("reasoning_present") is False)}
    return checks


def summarize(calls: list, slug: str, snap_name: Optional[str], rsn_off: bool) -> dict:
    ok = [c for c in calls if c.get("ok")]
    metas = [c["meta"] for c in ok]
    ver = [c["verdict"] for c in ok]

    def uniq(k):
        return sorted({m[k] for m in metas if isinstance(m.get(k), str)})

    return {"calls_ok": len(ok), "calls_failed": len(calls) - len(ok),
            "reported_providers": uniq("provider"), "reported_models": uniq("model"),
            "provider_verdicts": sorted({v["provider"] for v in ver}),
            "model_verdicts": sorted({v["model"] for v in ver}),
            "system_fingerprints": uniq("system_fingerprint"),
            "fingerprint_changes": sum(v["counts"]["fingerprint_change"] for v in ver),
            "finish_reasons": [m.get("finish_reason") for m in metas],
            "native_finish_reasons": [m.get("native_finish_reason") for m in metas],
            "reasoning_present": [m.get("reasoning_present") for m in metas],
            "reasoning_tokens": [m.get("reasoning_tokens") for m in metas],
            "reasoning_tokens_reported": [c["reasoning_tokens_reported"] for c in ok],
            "usage_invalid": sum("usage_invalid" in m for m in metas),
            "reply_invalid": sum("reply_invalid" in m for m in metas),
            "actual_cost_usd": sum(m["cost"] for m in metas if isinstance(m.get("cost"), (int, float))),
            "reserved_usd": sum(c["reserved_usd"] for c in calls),
            "errors": [e["text"] for c in calls for e in c["errors"]],
            "checks": model_checks(ok, slug, snap_name, rsn_off)}


def run_live(manifest: dict, key: str, transport: Callable, *, condition: str, date: str, only: list,
             evidence_dir: pathlib.Path, ledger_path: pathlib.Path, cap: float = DEFAULT_CAP_USD,
             probe: bool = False, drafts: Optional[list] = None) -> dict:
    if drafts and not probe:
        raise SystemExit("ABORT: draft entries are allowed under --probe only")
    run_seed = run_seed_for(date)
    specs = plan(manifest, condition, only, probe=probe, drafts=drafts)
    rows = planned_worst(specs, run_seed)
    budget = Budget(cap, Ledger(ledger_path, cap))
    for p in evidence_paths(evidence_dir, date, condition, probe):     # before any call
        if p.exists():
            raise FileExistsError(f"{p.name} exists; evidence is never overwritten")
    out = {"schema": "baseagent.manifest-preflight/v1", "date": date, "run_seed": run_seed, "condition": condition,
           "probe": probe, "manifest_sha256": hashlib.sha256(canonical(manifest)).hexdigest(),
           "drafts_sha256": hashlib.sha256(canonical(drafts)).hexdigest() if drafts else None,
           "cap_usd": budget.cap, "ceiling_usd": CEILING_USD, "planned_worst_case_usd": sum(r[3] for r in rows),
           "ledger_committed_before_usd": budget.ledger.committed(),
           "estimates_note": "reserved_usd values are ESTIMATES (worst case); actual_cost_usd is usage.cost",
           "models": [], "stopped": None}
    for spec in specs:
        try:
            out["models"].append(run_worker(spec, manifest, key, transport, budget, condition=condition,
                                            run_seed=run_seed, probe=probe))
        except (CapExceeded, CeilingExceeded) as exc:
            out["stopped"] = _scrub(str(exc), key)
            break
    out["committed_usd"] = budget.committed()
    out["ledger_committed_after_usd"] = budget.ledger.committed()
    out["actual_spend_usd"] = sum(m["summary"]["actual_cost_usd"] for m in out["models"])
    write_evidence(out, key, evidence_dir)
    return out


# ------------------------------------------------------------------------------------------ evidence
def evidence_paths(evidence_dir: pathlib.Path, date: str, condition: str, probe: bool):
    name = f"manifest_preflight_{date}_{condition}" + ("_probe" if probe else "")
    return evidence_dir / f"{name}.json.gz", evidence_dir / f"{name}.strings.md"


def strings_table(out: dict) -> str:
    lines = [f"# Manifest preflight ({out['date']}, {out['condition']}{', probe' if out['probe'] else ''})", "",
             f"Run seed {out['run_seed']}; cap ${out['cap_usd']:.6f} (ceiling ${out['ceiling_usd']:.2f}); "
             f"actual spend (usage.cost) ${out['actual_spend_usd']:.8f}; committed this run "
             f"${out['committed_usd']:.8f}; ledger ${out['ledger_committed_before_usd']:.8f} -> "
             f"${out['ledger_committed_after_usd']:.8f}. Reserved amounts are estimates.", "",
             "| model | source | requested tag | snapshot provider_name | reported provider(s) | reported model(s) | "
             "finish reasons | reasoning_present | reasoning tokens (reported?) | usage/reply invalid | "
             "actual $ vs reserved $ |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for m in out["models"]:
        s = m["summary"]
        lines.append("| " + " | ".join(_cell(x) for x in (
            m["model"], m["source"], m["endpoint_requested"], m["snapshot_provider_name"],
            ", ".join(s["reported_providers"]) or "-", ", ".join(s["reported_models"]) or "-",
            f"{s['finish_reasons']} / native {s['native_finish_reasons']}", s["reasoning_present"],
            f"{s['reasoning_tokens']} ({s['reasoning_tokens_reported']})",
            f"{s['usage_invalid']} / {s['reply_invalid']}",
            f"{s['actual_cost_usd']:.8f} vs {s['reserved_usd']:.8f}")) + " |")
    lines += ["", "## Model checks (reported; they do not halt the run)", ""]
    for m in out["models"]:
        for name, c in m["summary"]["checks"].items():
            extra = "; ".join(f"{k} = {v}" for k, v in c.items() if k != "status")
            lines.append(f"- **{c['status'].upper()}** {_cell(m['model'])} `{name}`: {_cell(extra)}")
        for e in m["summary"]["errors"]:
            lines.append(f"- error ({_cell(m['model'])}): {_cell(e)}")
    if out["probe"]:
        lines += ["", "Probe evidence: the .json.gz also keeps each call's raw `reasoning`, `reasoning_details` and "
                      "reply text (`raw`); this table does not."]
    if out["stopped"]:
        lines += ["", f"**Stopped:** {_cell(out['stopped'])}"]
    return "\n".join(lines) + "\n"


def write_evidence(out: dict, key: Optional[str], evidence_dir: pathlib.Path) -> None:
    out = _deep_scrub(out, key, None)          # long strings were bounded at capture; nothing is truncated here
    text = json.dumps(out, sort_keys=True, indent=1, ensure_ascii=False)
    md = strings_table(out)
    for t in (text, md):
        if key and key in t:
            raise SystemExit("ABORT: the evidence would contain the key; nothing written")
        if str(pathlib.Path.home()) in t:
            raise SystemExit("ABORT: the evidence would contain a home path; nothing written")
    gz, mdp = evidence_paths(evidence_dir, out["date"], out["condition"], out["probe"])
    evidence_dir.mkdir(parents=True, exist_ok=True)
    with open(gz, "xb") as f:                               # never overwrite evidence
        f.write(gzip.compress(text.encode("utf-8"), mtime=0))
    with open(mdp, "x", encoding="utf-8") as f:
        f.write(md)


# ------------------------------------------------------------------------------------------ main
def main(argv=None, *, transport: Optional[Callable] = None) -> int:
    ap = argparse.ArgumentParser(description=f"Generic manifest preflight (hard cap <= ${CEILING_USD}). "
                                             "Dry run by default.")
    ap.add_argument("--date", required=True, help="YYYY-MM-DD: names the evidence; run seed = YYYYMMDD")
    ap.add_argument("--condition", required=True, choices=CONDITIONS)
    ap.add_argument("--only", nargs="+", required=True, help="manifest (or draft) model names or slugs")
    ap.add_argument("--probe", action="store_true", help="2 calls per model; evidence keeps raw reasoning fields")
    ap.add_argument("--entries", default=None, help="--probe only: draft entries (JSON file path or inline JSON)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--dry-run", action="store_true", help="print the plan, worst cases and cap (default)")
    g.add_argument("--live", action="store_true", help="make the paid calls")
    ap.add_argument("--cap-usd", type=float, default=DEFAULT_CAP_USD, help=f"hard cap, at most {CEILING_USD}")
    ap.add_argument("--env-file", default=str(REPO / ".env"), help="reads only OPENROUTER_API_KEY")
    a = ap.parse_args(argv)

    if a.entries is not None and not a.probe:
        print("ABORT: --entries requires --probe (draft entries are for the probe only)")
        return 2
    cap = check_cap(a.cap_usd)
    run_seed = run_seed_for(a.date)
    manifest = U.load_manifest(MANIFEST)
    verdict = U.check_manifest(manifest, approved_policy_sha256=APPROVED_POLICY_SHA256)
    print(f"manifest: check_manifest ok={verdict['ok']} entries={verdict['entries']}")
    for f in verdict["failures"]:
        print(f"  FAIL {f}")
    drafts = validate_drafts(load_entries_arg(a.entries), manifest) if a.entries is not None else None
    if drafts:
        print(f"drafts: {len(drafts)} entr{'y' if len(drafts) == 1 else 'ies'} validated against frozen snapshots")
    specs = plan(manifest, a.condition, a.only, probe=a.probe, drafts=drafts)
    rows = planned_worst(specs, run_seed)
    total = sum(r[3] for r in rows)
    have = Ledger.peek(LEDGER)
    n_id, n_diff = N_PROBE if a.probe else N_NORMAL
    print(f"plan: run seed {run_seed}, condition {a.condition!r}{' (probe)' if a.probe else ''}, {len(rows)} calls "
          f"({n_id} identical {IDENTICAL_PROMPT} + {n_diff} different {DIFFERENT_PROMPT} per model); "
          f"at most {MAX_RETRIES} retry per call")
    for model, n, fname, usd in rows:
        print(f"  {model:32s} call {n}  {fname:26s} worst case ${usd:.8f}")
    print(f"total worst case ${total:.8f}; cap ${cap:.6f}; ledger ({LEDGER.name}) committed so far ${have:.8f}")
    if not a.live:
        print("dry run: no key read, no call made (offline refusing transport); pass --live after review")
        return 0
    if not verdict["ok"]:
        print("ABORT: the uniformity manifest does not pass check_manifest; no key read, no call made")
        return 2
    if LS.over_cap(have, total, cap):
        print(f"ABORT: shared-ledger check: committed ${have:.8f} + planned worst case ${total:.8f} exceeds the "
              f"${cap:.6f} cap; no key read, no call made")
        return 2
    for p in evidence_paths(EVIDENCE_DIR, a.date, a.condition, a.probe):
        if p.exists():
            print(f"ABORT: {p.name} exists; evidence is never overwritten (no key read, no call made)")
            return 2
    key = read_env_key(pathlib.Path(a.env_file))
    out = run_live(manifest, key, transport or OR.curl_transport, condition=a.condition, date=a.date, only=a.only,
                   evidence_dir=EVIDENCE_DIR, ledger_path=LEDGER, cap=cap, probe=a.probe, drafts=drafts)
    del key
    print(f"actual spend (usage.cost) ${out['actual_spend_usd']:.8f}; committed ${out['committed_usd']:.8f}; "
          f"ledger ${out['ledger_committed_after_usd']:.8f} of ${cap:.6f}; stopped: {out['stopped']}")
    for m in out["models"]:
        for name, c in m["summary"]["checks"].items():
            print(f"  {c['status'].upper():12s} {m['model']}: {name}")
    print(f"evidence: {', '.join(p.name for p in evidence_paths(EVIDENCE_DIR, a.date, a.condition, a.probe))}")
    return 0 if out["stopped"] is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
