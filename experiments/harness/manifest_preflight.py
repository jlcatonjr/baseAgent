#!/usr/bin/env python3
"""Generic manifest preflight (P3 step 4, harness-a12-v3): paid calls per manifest model under a hard cap.

The reviewed, generic successor to `k2_preflight.py`. That script is a one-shot (fixed DATE, fixed evidence names,
core only) and stays untouched for provenance next to its evidence; this one takes the date, the condition and
the models on the command line. It reuses k2's pure helpers (`worst_case`, `_status_of`, `_cell`, `canonical`),
which are frozen with k2.

NOT run on import, and NOT run live by default: the dry run (the default) prints the plan, every call's worst-case
reservation, the cap and what the persistent ledger has already committed, using an offline transport that refuses
to run; it reads no key.

The production pricing check (harness-a12-v4; ON by default, offline, free): the production layer's own
`llm_runner.pricing_for` is run for every chat model of Experiment 1's roster and its reserve (`PRICING_ROSTER`) at
core and t0, from the manifest's profiles, plus every selected manifest entry, in an isolated subprocess
(`production_pricing_check.py`: no key, network and subprocesses refused). A refused recipe, or a roster model without
a manifest entry at either condition, FAILS the preflight: the dry run exits 2, and `--live` aborts before the key is
read. It closes the harness-a12-v3 gap: gemini-2.5-flash-lite passed the preflight and was then refused by
`pricing_for` at Kevin's production screen (5 Oct 2026).

Usage
-----
    python3 experiments/harness/manifest_preflight.py --date 2026-10-02 --condition core --only llama-3.1-8b
    python3 experiments/harness/manifest_preflight.py --pricing-check [--date 2026-10-05]
    python3 experiments/harness/manifest_preflight.py --date 2026-10-02 --condition core --probe \\
        --entries drafts.json [--control control.json] --only llama-3.3-70b qwen/qwen3-30b-a3b-instruct-2507 [--live]

  --date YYYY-MM-DD   names the evidence; the run seed is the date as YYYYMMDD (k2's convention).
  --condition         core | t0 (core and t0 are run separately and write separate evidence).
  --only NAME...      required: manifest model names or slugs (draft entries included).
  --probe             2 calls per model (1 identical + 1 different) instead of 4 (3 identical + 1 different); the
                      evidence ALSO keeps the raw `message.reasoning`, `message.reasoning_details`, the reply text
                      and the raw `usage` block, because the probe exists to check the `reasoning_present` predicate
                      and the reasoning-token report on real responses.
  --entries JSON      --probe only: draft `models[]` entries (the manifest schema minus `params_digest` and
                      `context_digest`), as a JSON file path or inline JSON. Each is validated against its frozen
                      snapshot (sha256, then `ChatBackend.from_profile`'s profile checks); its digests are recorded,
                      not asserted (there is nothing to assert them against yet). Each draft is ALSO run through the
                      manifest's own entry checks (`check_manifest` on the manifest with the draft appended, digests
                      filled in) and the result is REPORTED, never blocking (`draft_report`): which standard
                      parameters are not sent and would need a `provider_fixed` row or a policy exception. Its
                      `params_digest` and `context_digest` go into the evidence, so the later manifest entry (step
                      10) can be required to be equal.
  --control JSON      --probe only: ONE extra call with ONE draft entry whose profile turns reasoning ON (validated
                      like a draft; e.g. gemini with {"effort": "low"} and max_tokens 512): a positive control that
                      `reasoning_present` and `reasoning_tokens` do fire. Its worst case is reserved against the same
                      cap and ledger; it is reported separately (`control`) and is NOT a roster profile.
  --cap-usd X         hard cap (default and maximum 0.25: raising it needs a code change, `CEILING_USD`).
  --env-file PATH     default: the repo-root `.env`; only the simulation key is read (`_live_spend.read_env_key`:
                      `OPENROUTER_API_KEY` or `openrouter_API_KEY`). The file must be literally named `.env` AND sit
                      at the root of a baseAgent checkout (its directory holds `augment/backends/openrouter.py`), so
                      another project's `.env` (e.g. Goose's) cannot be named. A departure from `k2_preflight.py` (which reads the
                      repo-root `.env` only): a git worktree has no `.env`, so the main checkout's is named here.
  --label TEXT        optional, [a-z0-9-]{1,24}: appended to the evidence base name
                      (`manifest_preflight_<date>_<condition>[_probe][_<label>]`) and recorded in the evidence
                      (`label`), so a same-day re-probe does not collide with the exclusively opened evidence.
  --live              make the paid calls (default: dry run).
  --no-pricing-check  dry run only: skip the production pricing check (refused with --live, which always runs it).
                      Draft entries (--entries, --control) are not priced: production admits manifest entries only.
  --pricing-check     a separate, FREE and OFFLINE mode: only the production pricing check, for the roster and the
                      reserve at core and t0 (no key, no call, no ledger). Takes no --condition/--only and refuses
                      every run option; with --date YYYY-MM-DD it also writes
                      `manifest_preflight_<date>_pricing.json` + `.strings.md` to experiments/harness/evidence/,
                      opened exclusively. Exits 0 when every recipe builds, 1 otherwise.
  --stats-for GZ      a separate, FREE mode (no paid call, no ledger): for every recorded `generation_id` in the
                      committed evidence file GZ (a `manifest_preflight_*.json.gz` in experiments/harness/evidence/),
                      GET `/api/v1/generation` again (the in-run lookup can come back 404 because the stats lag) and
                      write a NEW labelled file `<GZ base>_stats.json.gz` + `.strings.md` beside it, opened
                      exclusively; the original evidence is never edited. The key is read exactly as for --live
                      (`--env-file`, which must be a baseAgent checkout's `.env`). Takes no --date/--condition/--only
                      and refuses every run option.

    python3 experiments/harness/manifest_preflight.py \\
        --stats-for experiments/harness/evidence/manifest_preflight_2026-10-02_core_probe.json.gz \\
        --env-file /path/to/baseAgent/.env

The ledger is PER CHECKOUT: `tmp/manifest-preflight/ledger.jsonl` under this file's repository root. Run all AC-G2
spend from ONE worktree (P3 steps 7 and 15 share the $0.25); a second checkout starts its own empty ledger.

What `--live` does
------------------
1. `check_manifest` (with the out-of-manifest policy pin); any failure aborts before a key is read. Draft entries
   are validated next, the evidence names are checked free, and the ledger is checked to have room for the whole
   planned worst case (the shared-ledger check) -- all before the key is read.
2. Reads ONLY the simulation key (`OPENROUTER_API_KEY` or `openrouter_API_KEY`) from the env file in-process. The key is passed to each backend as `key=`; it is
   never put in `os.environ`, printed or written, and nothing that touches the request headers is recorded.
3. Per selected chat entry of the condition: builds the backend from the entry's profile and frozen snapshot,
   `bind_run(run seed)`, `assert_session` for manifest entries (draft entries: digests recorded), then makes the
   calls under `call_identity(model, 0, n)`.
4. After the calls, still inside the run (the key already read; nothing re-reads it): for every recorded
   `generation_id`, GET `/api/v1/generation?id=<id>` (free; retried with a short backoff, since the stats lag a
   few seconds) and records the provider's own `native_tokens_reasoning`, `native_tokens_completion`,
   `provider_name`, `model`, `finish_reason` and `native_finish_reason` (`generation_stats`).
5. Writes `experiments/harness/evidence/manifest_preflight_<date>_<condition>[_probe][_<label>].json.gz` and a
   `.strings.md` summary, opened exclusively (never overwritten; checked before any call too).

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

Recorded per call: k2's META_FIELDS plus `finish_reason`, `native_finish_reason`, `reasoning_present`,
`generation_id` (as reported by the backend's meta; an unreported field is absent) and `reasoning_tokens_reported`
(explicit bool), plus text-free derived facts of the raw response, and `would_breach` (INFORMATIONAL only, on EVERY
profile; it never halts this run): reasoning_tokens > 0, or reasoning_present not false, or reasoning_tokens
unreported. It is an upper bound on the v3 halt, not the halt itself: the real check
(`experiments.agenticcapital_production.decider.reasoning_breach`) treats an unreported reasoning_tokens as a breach
only after consulting the manifest's `reasoning_reporting` table first (a provider whose row says it does not report
the count is not halted for its absence).
Model checks (reported in the summary; they never halt the run): `model_exact` -- the reported model equals the
slug EXACTLY -- only for the slugs in `STRICT_MODEL` (#19-R3: qwen, now excluded, must be `qwen/qwen3-30b-a3b-instruct-2507`); for
every other slug `model_reported` (status `info`) lists the reported names beside the slug and the snapshot's
`model_id`s; the reported provider equals the snapshot `provider_name`; for a profile that sends reasoning off,
`reasoning_tokens == 0` and `reasoning_present` false on every call (#19-R2); the new meta fields are present.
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
import subprocess
import sys
import time
import urllib.parse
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

# k2's evidence fields plus the v3 chat meta (P3 step 2) and the id the generation-stats lookup needs.
META_FIELDS = K2_META_FIELDS + ("finish_reason", "native_finish_reason", "reasoning_present", "generation_id")
STRICT_MODEL = frozenset({"qwen/qwen3-30b-a3b-instruct-2507"})   # #19-R3: the reported model must be exactly this
GEN_URL = "https://openrouter.ai/api/v1/generation"
GEN_FIELDS = ("native_tokens_reasoning", "native_tokens_completion", "provider_name", "model", "finish_reason",
              "native_finish_reason")
GEN_INITIAL_WAIT_S = 3                  # the stats lag a few seconds behind the call
GEN_BACKOFF_S = (2, 4, 8)               # then up to 3 retries
_GEN_ID = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")
DRAFT_KEYS = _ENTRY_KEYS - {"params_digest", "context_digest"}
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_LABEL = re.compile(r"[a-z0-9-]{1,24}\Z")
_RID = itertools.count()
# harness-a12-v4: the production pricing check (offline). The roster's chat models and the reserve: the configuration's
# `version` (v14 at harness-a12-v4; v15 at harness-a12-v5) and harness-a12-v3-repin.md step 6 (Jev, the decisions-only
# model, has no manifest entry). The test suite holds it equal to the manifest's chat models not annotated as excluded,
# and each name to the configuration's text.
PRICING_CHECK = REPO / "experiments" / "harness" / "production_pricing_check.py"
PRICING_ROSTER = ("gpt-4o-mini", "gemma-3-27b-it", "llama-3.3-70b-instruct", "gemini-2.5-flash-lite",
                  "gpt-4.1-mini",   # harness-a12-v5: qwen3-30b-a3b-instruct-2507 left the roster (excluded, 6 Oct 2026)
                  "gemma-4-31b-it",  # baseAgent 0.2.2: Kevin's roster decision of 13 Oct 2026 (configuration v16, on main)
                  "gemini-3.1-flash-lite",  # baseAgent 0.2.4: replaces gemini-2.5-flash-lite (Jim, 21 Oct 2026; v17, on main)
                  "gpt-6-luna")  # baseAgent 0.2.8: Kevin's proposal of 26 Oct 2026, agreed 3 Nov 2026 (core only; v21, on main)
# baseAgent 0.2.8: roster models priced at core only, because they have no t0 entry (gpt-6-luna's endpoint takes no
# temperature, so it has no temperature-zero cells; Kevin's temperature caveat, 3 Nov 2026). Every other model: CONDITIONS.
PRICING_CORE_ONLY = frozenset({"gpt-6-luna"})
PRICING_SCHEMA = "baseagent.manifest-preflight-pricing/v1"
PRICING_TIMEOUT_S = 300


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
    reasoning fields, the reply text and the raw `usage` block. Never headers, never the key."""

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
               "native_finish_reason": ch.get("native_finish_reason") if isinstance(ch, dict) else None,
               "usage": d.get("usage") if isinstance(d, dict) else None}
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


def check_label(label) -> Optional[str]:
    """None, or a label of 1-24 characters from [a-z0-9-] (it becomes part of an evidence file name)."""
    if label is None:
        return None
    if not isinstance(label, str) or not _LABEL.match(label):
        raise SystemExit(f"ABORT: --label {label!r} must match [a-z0-9-]{{1,24}}")
    return label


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


def validate_control(control, manifest: dict, snapshots_dir: pathlib.Path = OR.SNAPSHOT_DIR) -> dict:
    """The --control entry: exactly ONE draft entry, validated like a draft, whose profile turns reasoning ON (a
    `reasoning` setting that is not off). Raises `DraftInvalid` before any key is read."""
    if isinstance(control, list):
        if len(control) != 1:
            raise DraftInvalid("ABORT: --control must be exactly one draft entry")
        control = control[0]
    e = validate_drafts([control], manifest, snapshots_dir)[0]
    r = e["profile"].get("reasoning")
    if not isinstance(r, dict) or reasoning_off(e["profile"]):
        raise DraftInvalid("ABORT: --control: the profile must turn reasoning ON (it is a positive control)")
    return e


_UNSENT = re.compile(r"^\([^)]*\): (\w+) is neither sent, nor provider-fixed")


def draft_report(drafts, manifest: dict, snapshots_dir: pathlib.Path = OR.SNAPSHOT_DIR) -> list:
    """REPORT (never blocking) how each validated draft would fare as a manifest entry: its `params_digest` and
    `context_digest` (from `ChatBackend.from_profile` against the frozen snapshot), and the failures that
    `check_manifest` (with the approved policy pin) reports for it when it is appended to the manifest with those
    digests -- the manifest's per-parameter standard check among them. `unsent_standard_params` are the standard
    parameters the profile does not send and nothing yet covers: each needs a `provider_fixed` row or a policy
    exception. `other_failures` are the entry's remaining failures; `new_manifest_failures` any manifest-level
    failure the draft adds."""
    base = set(U.check_manifest(manifest, snapshots_dir, approved_policy_sha256=APPROVED_POLICY_SHA256)["failures"])
    rows = []
    for e in drafts or []:
        snap = json.loads((pathlib.Path(snapshots_dir) / e["snapshot"]["file"]).read_text())
        be = OR.ChatBackend.from_profile(e["profile"], key=None, transport=_refusing_transport, endpoint_snapshot=snap)
        trial = json.loads(json.dumps(manifest))
        idx = len(trial["models"])
        trial["models"].append(dict(json.loads(json.dumps(e)), params_digest=be.params_digest,
                                    context_digest=be.context_digest))
        fails = U.check_manifest(trial, snapshots_dir, approved_policy_sha256=APPROVED_POLICY_SHA256)["failures"]
        pre = f"models[{idx}] "
        mine = [f[len(pre):] for f in fails if f.startswith(pre)]
        unsent = [m.group(1) for m in map(_UNSENT.match, mine) if m]
        rows.append({"model": e["model"], "condition": e["condition"], "params_digest": be.params_digest,
                     "context_digest": be.context_digest, "would_pass": not mine and set(fails) <= base,
                     "unsent_standard_params": unsent,
                     "other_failures": [f for f in mine if not _UNSENT.match(f)],
                     "new_manifest_failures": sorted(f for f in set(fails) - base if not f.startswith(pre))})
    return rows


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


def planned_seeds(specs: list, run_seed: int) -> list:
    """[(model, call_number, seed sent or None)], offline, in `planned_worst`'s row order: the seed each built
    request carries (the profile's seed rule applied to the call identity)."""
    rows = []
    for spec in specs:
        be = build(spec, None, _refusing_transport)[0]
        be.bind_run(run_seed)
        for fname, _, n in spec["calls"]:
            with be.call_identity(spec["model"], PERIOD, n):
                rows.append((spec["model"], n, be.build_request(_prompt(fname)).get("seed")))
    return rows


def reasoning_off(profile: dict) -> bool:
    r = profile.get("reasoning") if isinstance(profile, dict) else None
    return isinstance(r, dict) and (r.get("effort") == "none" or r.get("enabled") is False)


def _positive(v) -> bool:
    return not isinstance(v, bool) and isinstance(v, (int, float)) and v > 0


def would_breach(meta: dict) -> list:
    """INFORMATIONAL, every profile: the reasons the v3 reasoning halt would fire on this receipt (empty: it would
    not). reasoning_tokens > 0; reasoning_present not false (true or missing); reasoning_tokens unreported."""
    why = []
    if "reasoning_tokens" not in meta:
        why.append("reasoning_tokens unreported")
    elif _positive(meta["reasoning_tokens"]):
        why.append("reasoning_tokens > 0")
    if meta.get("reasoning_present") is not False:
        why.append("reasoning_present " + ("missing" if "reasoning_present" not in meta else "true"))
    return why


# ------------------------------------------------------------------------------------------ generation stats
def curl_get(url: str, key: Optional[str], timeout: float):
    """A GET with the key's discipline of `OR.curl_transport`: `-q` first (no .curlrc), the key on a curl config
    on stdin (never argv), no body. Returns (status, bytes)."""
    if not key:
        raise OR.BackendError("no OpenRouter key")
    if any(c in key for c in '"\\\r\n'):
        raise OR.BackendError("the OpenRouter key has characters a curl config cannot carry safely")
    argv = ["curl", "-q", "-sS", "-m", str(int(timeout)), url, "--config", "-", "-w", "\n%{http_code}"]
    r = subprocess.run(argv, input=f'header = "Authorization: Bearer {key}"\n', capture_output=True, text=True)
    if r.returncode != 0:
        raise OR.BackendError(f"curl exit {r.returncode}: {OR.scrub(r.stderr, key)[:160]}")
    out, _, code = r.stdout.rpartition("\n")
    try:
        status = int(code)
    except ValueError:
        status = None
    return status, out.encode("utf-8")


def generation_stats(gen_id, key: Optional[str], get: Optional[Callable] = None, *, sleep: Callable = time.sleep,
                     backoff=GEN_BACKOFF_S, timeout: float = 20) -> dict:
    """OpenRouter's own record of one call: GET `/api/v1/generation?id=<id>` (free). The stats lag a few seconds,
    so a missing (404), throttled (429), failed (5xx, transport error) or unreadable answer is retried after each
    `backoff` step; 400/401/403 are not retried. Returns {'ok', 'attempts', 'http_status', 'fields'} or, on
    failure, {'ok': False, ..., 'error'}: `fields` keeps only the JSON scalars of `GEN_FIELDS` (an absent field is
    absent). The key is passed to `get` only; every error text is scrubbed."""
    if not isinstance(gen_id, str) or not _GEN_ID.match(gen_id):
        return {"ok": False, "attempts": 0, "http_status": None, "error": "no usable generation_id"}
    get = get or curl_get
    url = f"{GEN_URL}?id={urllib.parse.quote(gen_id, safe='')}"
    res: dict = {"ok": False, "attempts": 0, "http_status": None}
    for i in range(1 + len(backoff)):
        if i:
            sleep(backoff[i - 1])
        res["attempts"] += 1
        try:
            status, out = get(url, key, timeout)
        except Exception as exc:                             # noqa: BLE001  (a transport error is retried)
            res.update(http_status=None, error=_scrub(f"{type(exc).__name__}: {exc}", key))
            continue
        res["http_status"] = status if isinstance(status, int) else None
        try:
            data = json.loads(out.decode("utf-8") if isinstance(out, (bytes, bytearray)) else out)["data"]
            if not isinstance(data, dict):
                raise ValueError
        except Exception:                                    # noqa: BLE001
            data = None
        if status == 200 and data is not None:
            res.pop("error", None)
            res.update(ok=True, fields={k: data[k] for k in GEN_FIELDS if k in data
                                        and (data[k] is None or isinstance(data[k], (str, int, float)))})
            return res
        res["error"] = f"HTTP {status}: " + ("no stats yet" if data is None else "not 200")
        if status in (400, 401, 403):
            break
    return res


def _attach_generation_stats(worker: dict, key: Optional[str], get: Optional[Callable], sleep: Callable) -> None:
    ok = []
    for c in worker["calls"]:
        gid = c.get("meta", {}).get("generation_id")
        if c.get("ok") and gid is not None:
            c["generation"] = generation_stats(gid, key, get, sleep=sleep)
        if c.get("ok"):
            ok.append(c)
    g = [c.get("generation", {}) for c in ok]
    worker["summary"]["generation_stats_ok"] = sum(bool(x.get("ok")) for x in g)
    worker["summary"]["native_tokens_reasoning"] = [x.get("fields", {}).get("native_tokens_reasoning") for x in g]
    worker["summary"]["native_tokens_completion"] = [x.get("fields", {}).get("native_tokens_completion") for x in g]
    worker["summary"]["native_provider_names"] = sorted({x["fields"]["provider_name"] for x in g if x.get("ok")
                                                         and isinstance(x["fields"].get("provider_name"), str)})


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
    elif spec["source"] == "control":
        session = "positive control (reasoning ON; not a roster profile): digests recorded, not asserted"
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
                why = would_breach(r.meta)
                rec.update({"ok": True, "meta": meta, "verdict": verdict,
                            "reasoning_tokens_reported": "reasoning_tokens" in r.meta,
                            "would_breach": bool(why), "would_breach_reasons": why,
                            "derived": dict(cap.derived)})
                if probe and cap.raw_fields is not None:
                    rec["raw"] = _deep_scrub(cap.raw_fields, key, RAW_MAX_CHARS)
                break
        rec.setdefault("ok", False)
        rec["actual_cost_usd"] = rec.get("meta", {}).get("cost")
        calls.append(rec)
    snap_ids = sorted({x.get("model_id") for x in OR.snapshot_data(snap).get("endpoints") or []
                       if isinstance(x, dict) and isinstance(x.get("model_id"), str)})
    return {"model": spec["model"], "source": spec["source"], "slug": profile["slug"], "endpoint_requested": pin,
            "snapshot_file": spec["entry"]["snapshot"]["file"], "snapshot_provider_name": snap_name,
            "snapshot_quantization": ep.get("quantization"), "profile": profile, "session": session,
            "reasoning_off_profile": reasoning_off(profile),
            "params_digest": be.params_digest, "context_digest": be.context_digest,
            "calls": calls, "summary": summarize(calls, profile["slug"], snap_name, reasoning_off(profile),
                                                 snap_model_ids=snap_ids, control=spec["source"] == "control")}


def _status(ok_calls: list, pred) -> str:
    if not ok_calls:
        return "undetermined"
    return "pass" if all(pred(c) for c in ok_calls) else "fail"


def model_checks(ok: list, slug: str, snap_name: Optional[str], rsn_off: bool, *, snap_model_ids=(),
                 control: bool = False) -> dict:
    """The P3 step-4 model checks (pass | fail | undetermined | info; reported, never halting). The model name is
    checked EXACTLY only for `STRICT_MODEL` (#19-R3); for any other slug it is reported (`info`)."""
    metas = [c["meta"] for c in ok]
    reported = sorted({str(m.get("model")) for m in metas})
    if slug in STRICT_MODEL:
        checks = {"model_exact": {"expected": slug, "reported": reported,
                                  "status": _status(ok, lambda c: c["meta"].get("model") == slug)}}
    else:
        checks = {"model_reported": {"status": "info", "slug": slug, "snapshot_model_ids": list(snap_model_ids),
                                     "reported": reported,
                                     "equals_slug": [m.get("model") == slug for m in metas],
                                     "slug_or_dated_slug": [U.model_matches(m.get("model"), slug) for m in metas]}}
    checks.update({
        "provider_exact": {"expected": snap_name, "reported": sorted({str(m.get("provider")) for m in metas}),
                           "status": _status(ok, lambda c: isinstance(snap_name, str)
                                             and c["meta"].get("provider") == snap_name)},
        "meta_fields": {"status": _status(ok, lambda c: isinstance(c["meta"].get("reasoning_present"), bool)
                                          and "finish_reason" in c["meta"]),
                        "reasoning_present": sum("reasoning_present" in m for m in metas),
                        "finish_reason": sum("finish_reason" in m for m in metas),
                        "native_finish_reason": sum("native_finish_reason" in m for m in metas),
                        "reasoning_tokens": sum("reasoning_tokens" in m for m in metas),
                        "calls_ok": len(ok)}})
    if control:
        checks["positive_control"] = {
            "rule": "reasoning ON: reasoning_present true AND reasoning_tokens > 0 on every call (the predicates fire)",
            "reasoning_present_fired": sum(m.get("reasoning_present") is True for m in metas),
            "reasoning_tokens_fired": sum(_positive(m.get("reasoning_tokens")) for m in metas),
            "status": _status(ok, lambda c: c["meta"].get("reasoning_present") is True
                              and _positive(c["meta"].get("reasoning_tokens")))}
    if rsn_off:
        checks["reasoning_off"] = {
            "rule": "profile sends reasoning off: reasoning_tokens == 0 and reasoning_present false on every call",
            "status": _status(ok, lambda c: c["meta"].get("reasoning_tokens") == 0
                              and not isinstance(c["meta"].get("reasoning_tokens"), bool)
                              and c["meta"].get("reasoning_present") is False)}
    return checks


def summarize(calls: list, slug: str, snap_name: Optional[str], rsn_off: bool, *, snap_model_ids=(),
              control: bool = False) -> dict:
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
            "would_breach": {"calls": sum(c["would_breach"] for c in ok), "of": len(ok),
                             "reasons": sorted({w for c in ok for w in c["would_breach_reasons"]})},
            "usage_invalid": sum("usage_invalid" in m for m in metas),
            "reply_invalid": sum("reply_invalid" in m for m in metas),
            "actual_cost_usd": sum(m["cost"] for m in metas if isinstance(m.get("cost"), (int, float))),
            "reserved_usd": sum(c["reserved_usd"] for c in calls),
            "errors": [e["text"] for c in calls for e in c["errors"]],
            "checks": model_checks(ok, slug, snap_name, rsn_off, snap_model_ids=snap_model_ids, control=control)}


def control_spec(control: dict) -> dict:
    """The --control worker: ONE call (the identical prompt), separate from the roster's specs."""
    return {"model": control["model"], "entry": control, "source": "control",
            "calls": [(IDENTICAL_PROMPT, "control", 0)]}


def run_live(manifest: dict, key: str, transport: Callable, *, condition: str, date: str, only: list,
             evidence_dir: pathlib.Path, ledger_path: pathlib.Path, cap: float = DEFAULT_CAP_USD,
             probe: bool = False, drafts: Optional[list] = None, control: Optional[dict] = None,
             stats_get: Optional[Callable] = None, sleep: Callable = time.sleep,
             label: Optional[str] = None) -> dict:
    label = check_label(label)
    if (drafts or control) and not probe:
        raise SystemExit("ABORT: draft and control entries are allowed under --probe only")
    run_seed = run_seed_for(date)
    specs = plan(manifest, condition, only, probe=probe, drafts=drafts)
    cspec = control_spec(control) if control else None
    rows = planned_worst(specs + ([cspec] if cspec else []), run_seed)
    budget = Budget(cap, Ledger(ledger_path, cap))
    for p in evidence_paths(evidence_dir, date, condition, probe, label):     # before any call
        if p.exists():
            raise FileExistsError(f"{p.name} exists; evidence is never overwritten")
    out = {"schema": "baseagent.manifest-preflight/v1", "date": date, "run_seed": run_seed, "condition": condition,
           "probe": probe, "label": label, "manifest_sha256": hashlib.sha256(canonical(manifest)).hexdigest(),
           "drafts_sha256": hashlib.sha256(canonical(drafts)).hexdigest() if drafts else None,
           "cap_usd": budget.cap, "ceiling_usd": CEILING_USD, "planned_worst_case_usd": sum(r[3] for r in rows),
           "ledger_committed_before_usd": budget.ledger.committed(),
           "estimates_note": "reserved_usd values are ESTIMATES (worst case); actual_cost_usd is usage.cost",
           "drafts_report": draft_report(drafts, manifest) if drafts else [],
           "control_report": draft_report([control], manifest) if control else [],
           "models": [], "control": None, "stopped": None}
    for spec in specs + ([cspec] if cspec else []):
        try:
            w = run_worker(spec, manifest, key, transport, budget, condition=condition, run_seed=run_seed,
                           probe=probe)
        except (CapExceeded, CeilingExceeded) as exc:
            out["stopped"] = _scrub(str(exc), key)
            break
        if spec is cspec:
            out["control"] = w
        else:
            out["models"].append(w)
    workers = out["models"] + ([out["control"]] if out["control"] else [])
    if any(c.get("ok") and c["meta"].get("generation_id") for w in workers for c in w["calls"]):
        sleep(GEN_INITIAL_WAIT_S)
    for w in workers:                                       # free lookups; the key read once, above
        _attach_generation_stats(w, key, stats_get, sleep)
    out["committed_usd"] = budget.committed()
    out["ledger_committed_after_usd"] = budget.ledger.committed()
    out["actual_spend_usd"] = sum(m["summary"]["actual_cost_usd"] for m in workers)
    write_evidence(out, key, evidence_dir)
    return out


# ------------------------------------------------------------------------------------------ evidence
def evidence_paths(evidence_dir: pathlib.Path, date: str, condition: str, probe: bool,
                   label: Optional[str] = None):
    name = (f"manifest_preflight_{date}_{condition}" + ("_probe" if probe else "")
            + (f"_{check_label(label)}" if label is not None else ""))
    return evidence_dir / f"{name}.json.gz", evidence_dir / f"{name}.strings.md"


def strings_table(out: dict) -> str:
    lines = [f"# Manifest preflight ({out['date']}, {out['condition']}{', probe' if out['probe'] else ''}"
             f"{', label ' + out['label'] if out.get('label') else ''})", "",
             f"Run seed {out['run_seed']}; cap ${out['cap_usd']:.6f} (ceiling ${out['ceiling_usd']:.2f}); "
             f"actual spend (usage.cost) ${out['actual_spend_usd']:.8f}; committed this run "
             f"${out['committed_usd']:.8f}; ledger ${out['ledger_committed_before_usd']:.8f} -> "
             f"${out['ledger_committed_after_usd']:.8f}. Reserved amounts are estimates.", "",
             "| model | source | requested tag | snapshot provider_name | reported provider(s) | reported model(s) | "
             "finish reasons | reasoning_present | reasoning tokens (reported?) | usage/reply invalid | "
             "actual $ vs reserved $ |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for m in out["models"] + ([out["control"]] if out.get("control") else []):
        s = m["summary"]
        lines.append("| " + " | ".join(_cell(x) for x in (
            m["model"], m["source"], m["endpoint_requested"], m["snapshot_provider_name"],
            ", ".join(s["reported_providers"]) or "-", ", ".join(s["reported_models"]) or "-",
            f"{s['finish_reasons']} / native {s['native_finish_reasons']}", s["reasoning_present"],
            f"{s['reasoning_tokens']} ({s['reasoning_tokens_reported']})",
            f"{s['usage_invalid']} / {s['reply_invalid']}",
            f"{s['actual_cost_usd']:.8f} vs {s['reserved_usd']:.8f}")) + " |")
    ctl = [out["control"]] if out.get("control") else []
    lines += ["", "## Model checks (reported; they do not halt the run)", ""]
    for m in out["models"] + ctl:
        who = _cell(m["model"]) + (" (CONTROL, reasoning on)" if m["source"] == "control" else "")
        for name, c in m["summary"]["checks"].items():
            extra = "; ".join(f"{k} = {v}" for k, v in c.items() if k != "status")
            lines.append(f"- **{c['status'].upper()}** {who} `{name}`: {_cell(extra)}")
        for e in m["summary"]["errors"]:
            lines.append(f"- error ({who}): {_cell(e)}")
    lines += ["", "## Informational (every profile): the v3 halt's view, and OpenRouter's generation stats", ""]
    for m in out["models"] + ctl:
        s, who = m["summary"], _cell(m["model"]) + (" (CONTROL)" if m["source"] == "control" else "")
        wb = s["would_breach"]
        lines.append(f"- {who}: would_breach {wb['calls']} of {wb['of']} ({_cell(', '.join(wb['reasons']) or '-')}); "
                     f"generation stats {s.get('generation_stats_ok', 0)} of {s['calls_ok']}; native_tokens_reasoning "
                     f"{s.get('native_tokens_reasoning')}; native_tokens_completion "
                     f"{s.get('native_tokens_completion')}; native provider(s) "
                     f"{_cell(', '.join(s.get('native_provider_names') or []) or '-')}")
    for title, rep in (("Draft parameter check", out.get("drafts_report")),
                       ("Control parameter check", out.get("control_report"))):
        if rep:
            lines += ["", f"## {title} (reported, not blocking)", ""]
            lines += [f"- {_cell(r['model'])}/{r['condition']}: " + _cell(draft_line(r)) for r in rep]
    if out["probe"]:
        lines += ["", "Probe evidence: the .json.gz also keeps each call's raw `reasoning`, `reasoning_details`, "
                      "reply text and `usage` block (`raw`); this table does not."]
    if out["stopped"]:
        lines += ["", f"**Stopped:** {_cell(out['stopped'])}"]
    return "\n".join(lines) + "\n"


def draft_line(r: dict) -> str:
    """One line of `draft_report` for the console and the strings table."""
    return (f"would pass: {r['would_pass']}; not sent and uncovered: {r['unsent_standard_params'] or 'none'}"
            + (f"; other: {r['other_failures']}" if r["other_failures"] else "")
            + (f"; manifest-level: {r['new_manifest_failures']}" if r["new_manifest_failures"] else "")
            + f"; params_digest {r['params_digest']}; context_digest {r['context_digest']}")


def write_evidence(out: dict, key: Optional[str], evidence_dir: pathlib.Path) -> None:
    out = _deep_scrub(out, key, None)          # long strings were bounded at capture; nothing is truncated here
    text = json.dumps(out, sort_keys=True, indent=1, ensure_ascii=False)
    md = strings_table(out)
    for t in (text, md):
        if key and key in t:
            raise SystemExit("ABORT: the evidence would contain the key; nothing written")
        if str(pathlib.Path.home()) in t:
            raise SystemExit("ABORT: the evidence would contain a home path; nothing written")
    gz, mdp = evidence_paths(evidence_dir, out["date"], out["condition"], out["probe"], out.get("label"))
    evidence_dir.mkdir(parents=True, exist_ok=True)
    with open(gz, "xb") as f:                               # never overwrite evidence
        f.write(gzip.compress(text.encode("utf-8"), mtime=0))
    with open(mdp, "x", encoding="utf-8") as f:
        f.write(md)


# ------------------------------------------------------------------------------------------ production pricing (free)
def pricing_entries(manifest: dict, specs=()) -> "tuple[list, list]":
    """The entries the pricing check prices: every PRICING_ROSTER model at core and t0 (a PRICING_CORE_ONLY model at core
    only), then every selected manifest spec not already listed; and the roster's (model, condition) pairs that have no
    chat entry in the manifest."""
    chat = [e for e in manifest.get("models", []) if isinstance(e, dict) and e.get("backend") == "chat"]
    rows, missing, seen = [], [], set()
    for name in PRICING_ROSTER:
        for cond in (("core",) if name in PRICING_CORE_ONLY else CONDITIONS):
            e = next((x for x in chat if x.get("model") == name and x.get("condition") == cond), None)
            if e is None:
                missing.append(f"{name}/{cond}")
            else:
                rows.append({"model": name, "condition": cond, "profile": e["profile"]})
                seen.add((name, cond))
    for sp in specs:
        e = sp["entry"]
        if sp.get("source") == "manifest" and (e["model"], e["condition"]) not in seen:
            rows.append({"model": e["model"], "condition": e["condition"], "profile": e["profile"]})
            seen.add((e["model"], e["condition"]))
    return rows, missing


def pricing_check(manifest: dict, specs=(), *, run: Callable = subprocess.run) -> dict:
    """Runs the production layer's pricing_for over pricing_entries() in an isolated, offline subprocess
    (production_pricing_check.py under `python -I`, cwd = the repository root, an environment with no key). Fails
    closed: a refused recipe, a missing roster entry, a missing result or a failed subprocess makes `ok` false."""
    entries, missing = pricing_entries(manifest, specs)
    out = {"schema": PRICING_SCHEMA, "roster": list(PRICING_ROSTER), "conditions": list(CONDITIONS),
           "missing": missing, "results": [], "config": None, "error": None}
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": "C.UTF-8"}
    try:
        r = run([sys.executable, "-I", str(PRICING_CHECK)], input=json.dumps(entries), cwd=str(REPO), env=env,
                capture_output=True, text=True, timeout=PRICING_TIMEOUT_S)
        if r.returncode != 0:
            raise RuntimeError(f"exit {r.returncode}: {(r.stderr or '').strip()[-ERR_MAX_CHARS:]}")
        got = json.loads(r.stdout)
        out["config"], out["results"] = got["config"], got["results"]
    except Exception as exc:                                    # noqa: BLE001  (fail-closed, reported)
        out["error"] = f"{type(exc).__name__}: {exc}"
    priced = {(x.get("model"), x.get("condition")) for x in out["results"]}
    unpriced = [f"{e['model']}/{e['condition']}" for e in entries if (e["model"], e["condition"]) not in priced]
    out["ok"] = (out["error"] is None and not missing and not unpriced
                 and all(x.get("ok") is True for x in out["results"]))
    if unpriced and out["error"] is None:
        out["error"] = f"no result for {unpriced}"
    return out


def pricing_lines(out: dict) -> list:
    """The pricing check's console and strings-table lines."""
    lines = [f"production pricing check (pricing_for, offline; configuration {out.get('config')}): "
             f"{'ok' if out['ok'] else 'FAIL'}"]
    for x in out["results"]:
        if x.get("ok"):
            rc = x["recipe"]
            lines.append(f"  ok      {x['model']}/{x['condition']}: input ${rc['input_usd_per_mtok']:.6g}/Mtok, output "
                         f"${rc['output_usd_per_mtok']:.6g}/Mtok, max_output_tokens {rc['max_output_tokens']}, "
                         f"input_copies {rc['input_copies']}, overhead_tokens {rc['overhead_tokens']}")
        else:
            lines.append(f"  REFUSED {x.get('model')}/{x.get('condition')}: {x.get('error')}")
    for m in out["missing"]:
        lines.append(f"  MISSING {m}: no chat entry in the manifest")
    if out.get("error"):
        lines.append(f"  ERROR   {out['error']}")
    return lines


def pricing_paths(evidence_dir: pathlib.Path, date: str):
    return (evidence_dir / f"manifest_preflight_{date}_pricing.json",
            evidence_dir / f"manifest_preflight_{date}_pricing.strings.md")


def write_pricing_evidence(out: dict, date: str, evidence_dir: pathlib.Path) -> "tuple":
    out = dict(out, date=date, offline=True, harness_head=_git_head())
    text = json.dumps(out, sort_keys=True, indent=1, ensure_ascii=False) + "\n"
    md = "\n".join([f"# Manifest preflight: production pricing check ({date}, offline, no call)", "",
                     f"Harness HEAD {out['harness_head']}; roster {', '.join(PRICING_ROSTER)} at "
                     f"{' and '.join(CONDITIONS)}.", "", "```"] + pricing_lines(out) + ["```", ""])
    for t in (text, md):
        if str(pathlib.Path.home()) in t:
            raise SystemExit("ABORT: the evidence would contain a home path; nothing written")
    paths = pricing_paths(evidence_dir, date)
    evidence_dir.mkdir(parents=True, exist_ok=True)
    for p, t in zip(paths, (text, md)):
        with open(p, "x", encoding="utf-8") as f:              # never overwrite evidence
            f.write(t)
    return paths


def _git_head() -> Optional[str]:
    try:
        r = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return (r.stdout.strip() or None) if r.returncode == 0 else None


def main_pricing(a, *, pricing: Callable) -> int:
    """--pricing-check: the production pricing check alone (free, offline)."""
    for flag, v in (("--condition", a.condition), ("--only", a.only), ("--probe", a.probe), ("--live", a.live),
                    ("--entries", a.entries), ("--control", a.control), ("--label", a.label),
                    ("--no-pricing-check", a.no_pricing_check)):
        if v:
            print(f"ABORT: --pricing-check takes no {flag}")
            return 2
    if a.date is not None and not _DATE.match(a.date):
        print("ABORT: --date must be YYYY-MM-DD")
        return 2
    if a.date is not None:
        for p in pricing_paths(EVIDENCE_DIR, a.date):
            if p.exists():
                print(f"ABORT: {p.name} exists; evidence is never overwritten")
                return 2
    out = pricing(U.load_manifest(MANIFEST))
    print("\n".join(pricing_lines(out)))
    if a.date is not None:
        print(f"evidence: {', '.join(p.name for p in write_pricing_evidence(out, a.date, EVIDENCE_DIR))}")
    return 0 if out["ok"] else 1


# ------------------------------------------------------------------------------------------ --stats-for (free)
STATS_SCHEMA = "baseagent.manifest-preflight-stats/v1"


def stats_source(path, evidence_dir: pathlib.Path = None) -> pathlib.Path:
    """The evidence file a --stats-for run reads: a `manifest_preflight_*.json.gz` directly inside `evidence_dir`
    (no symlink out of it), and not itself a `_stats` file. Raises SystemExit otherwise."""
    evidence_dir = pathlib.Path(evidence_dir or EVIDENCE_DIR).resolve()
    p = pathlib.Path(path)
    if p.is_symlink():
        raise SystemExit("ABORT: --stats-for must not be a symlink")
    rp = p.resolve()
    name = rp.name
    if rp.parent != evidence_dir or not name.startswith("manifest_preflight_") or not name.endswith(".json.gz") \
            or name.endswith("_stats.json.gz") or not rp.is_file():
        raise SystemExit("ABORT: --stats-for must name an existing manifest_preflight_*.json.gz evidence file in "
                         "experiments/harness/evidence/ (not a _stats file)")
    return rp


def stats_paths(src: pathlib.Path):
    base = src.name[:-len(".json.gz")] + "_stats"
    return src.with_name(base + ".json.gz"), src.with_name(base + ".strings.md")


def generation_ids(evidence: dict) -> list:
    """[(worker index, model, source, call_number, kind, generation_id)] for every recorded generation_id, in the
    evidence's order (roster workers, then the control)."""
    workers = list(evidence.get("models") or []) + ([evidence["control"]] if evidence.get("control") else [])
    rows = []
    for i, w in enumerate(workers):
        for c in w.get("calls", []):
            gid = (c.get("meta") or {}).get("generation_id")
            if gid is not None:
                rows.append((i, w.get("model"), w.get("source"), c.get("call_number"), c.get("kind"), gid))
    return rows


def run_stats(src: pathlib.Path, key: Optional[str], *, get: Optional[Callable] = None,
              sleep: Callable = time.sleep) -> dict:
    """Fetch OpenRouter's generation stats for every generation_id in `src` (free GETs) and write the NEW stats
    file pair beside it (exclusive). Returns the written record."""
    gz, md = stats_paths(src)
    for p in (gz, md):
        if p.exists():
            raise FileExistsError(f"{p.name} exists; evidence is never overwritten")
    raw = src.read_bytes()
    evidence = json.loads(gzip.decompress(raw).decode("utf-8"))
    rows = generation_ids(evidence)
    workers: dict = {}
    for i, model, source, n, kind, gid in rows:
        w = workers.setdefault(i, {"model": model, "source": source, "calls": []})
        w["calls"].append({"call_number": n, "kind": kind, "generation_id": gid,
                           "generation": generation_stats(gid, key, get, sleep=sleep)})
    for w in workers.values():
        g = [c["generation"] for c in w["calls"]]
        w["summary"] = {
            "generation_ids": len(g), "generation_stats_ok": sum(bool(x.get("ok")) for x in g),
            "http_statuses": [x.get("http_status") for x in g],
            "native_tokens_reasoning": [x.get("fields", {}).get("native_tokens_reasoning") for x in g],
            "native_tokens_completion": [x.get("fields", {}).get("native_tokens_completion") for x in g],
            "native_provider_names": sorted({x["fields"]["provider_name"] for x in g if x.get("ok")
                                             and isinstance(x["fields"].get("provider_name"), str)})}
    out = {"schema": STATS_SCHEMA,
           "source": {"path": src.relative_to(REPO.resolve()).as_posix() if src.is_relative_to(REPO.resolve())
                      else src.name, "sha256": hashlib.sha256(raw).hexdigest()},
           "source_date": evidence.get("date"), "source_condition": evidence.get("condition"),
           "source_label": evidence.get("label"),
           "fetched_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "note": "free GET /api/v1/generation for every recorded generation_id of the source evidence; no paid "
                   "call; the source file is not edited",
           "workers": [workers[i] for i in sorted(workers)]}
    out = _deep_scrub(out, key, None)
    text = json.dumps(out, sort_keys=True, indent=1, ensure_ascii=False)
    mdt = stats_table(out)
    for t in (text, mdt):
        if key and key in t:
            raise SystemExit("ABORT: the stats evidence would contain the key; nothing written")
        if str(pathlib.Path.home()) in t:
            raise SystemExit("ABORT: the stats evidence would contain a home path; nothing written")
    with open(gz, "xb") as f:
        f.write(gzip.compress(text.encode("utf-8"), mtime=0))
    with open(md, "x", encoding="utf-8") as f:
        f.write(mdt)
    return out


def stats_table(out: dict) -> str:
    src = out["source"]
    lines = [f"# Generation stats for {_cell(src['path'])}", "",
             f"Source sha256 {src['sha256']} (date {out.get('source_date')}, condition {out.get('source_condition')}"
             f"{', label ' + str(out['source_label']) if out.get('source_label') else ''}); fetched "
             f"{out['fetched_utc']}. Free GET /api/v1/generation; no paid call; the source file is not edited.", "",
             "| model | source | generation ids | stats ok | HTTP statuses | native_tokens_reasoning | "
             "native_tokens_completion | native provider(s) |",
             "|---|---|---|---|---|---|---|---|"]
    for w in out["workers"]:
        s = w["summary"]
        lines.append("| " + " | ".join(_cell(x) for x in (
            w["model"], w["source"], s["generation_ids"], s["generation_stats_ok"], s["http_statuses"],
            s["native_tokens_reasoning"], s["native_tokens_completion"],
            ", ".join(s["native_provider_names"]) or "-")) + " |")
    errs = [(w["model"], c["generation_id"], c["generation"].get("error")) for w in out["workers"]
            for c in w["calls"] if not c["generation"].get("ok")]
    if errs:
        lines += ["", "## Not returned", ""]
        lines += [f"- {_cell(m)} `{_cell(g)}`: {_cell(e)}" for m, g, e in errs]
    return "\n".join(lines) + "\n"


def _check_env_file(env_file) -> Optional[str]:
    """None if `env_file` may be read (a file literally named .env at the root of a baseAgent checkout), else the
    refusal text."""
    if pathlib.Path(env_file).name != ".env":
        return "ABORT: --env-file must name a file called .env"
    if not (pathlib.Path(env_file).resolve().parent / "augment" / "backends" / "openrouter.py").is_file():
        return "ABORT: --env-file must be the .env at the root of a baseAgent checkout"
    return None


def main_stats(a, *, stats_get: Optional[Callable] = None, sleep: Callable = time.sleep) -> int:
    for flag, bad in (("--live", a.live), ("--dry-run", a.dry_run), ("--probe", a.probe),
                      ("--entries", a.entries is not None), ("--control", a.control is not None),
                      ("--only", a.only is not None), ("--date", a.date is not None),
                      ("--condition", a.condition is not None), ("--label", a.label is not None)):
        if bad:
            print(f"ABORT: --stats-for takes no {flag} (it makes no paid call and names its output from the source)")
            return 2
    refusal = _check_env_file(a.env_file)
    if refusal:
        print(refusal)
        return 2
    src = stats_source(a.stats_for)
    gz, md = stats_paths(src)
    for p in (gz, md):
        if p.exists():
            print(f"ABORT: {p.name} exists; evidence is never overwritten (no key read)")
            return 2
    try:
        evidence = json.loads(gzip.decompress(src.read_bytes()).decode("utf-8"))
    except (OSError, ValueError, EOFError) as exc:
        print(f"ABORT: {src.name} is not readable gzip JSON ({type(exc).__name__}); no key read")
        return 2
    n = len(generation_ids(evidence))
    print(f"stats-for: {src.name}: {n} generation id(s); output {gz.name}, {md.name}")
    if n == 0:
        print("ABORT: no generation_id recorded; nothing to fetch (no key read)")
        return 2
    key = read_env_key(pathlib.Path(a.env_file))
    out = run_stats(src, key, get=stats_get, sleep=sleep)
    del key
    for w in out["workers"]:
        s = w["summary"]
        print(f"  {w['model']} ({w['source']}): stats {s['generation_stats_ok']} of {s['generation_ids']}; HTTP "
              f"{s['http_statuses']}; native_tokens_reasoning {s['native_tokens_reasoning']}")
    print(f"evidence: {gz.name}, {md.name}")
    return 0


# ------------------------------------------------------------------------------------------ main
def main(argv=None, *, transport: Optional[Callable] = None, stats_get: Optional[Callable] = None,
         sleep: Callable = time.sleep, pricing: Optional[Callable] = None) -> int:
    ap = argparse.ArgumentParser(description=f"Generic manifest preflight (hard cap <= ${CEILING_USD}). "
                                             "Dry run by default.")
    ap.add_argument("--date", help="YYYY-MM-DD: names the evidence; run seed = YYYYMMDD (required except with "
                                   "--stats-for)")
    ap.add_argument("--condition", choices=CONDITIONS, help="required except with --stats-for")
    ap.add_argument("--only", nargs="+", help="manifest (or draft) model names or slugs (required except with "
                                              "--stats-for)")
    ap.add_argument("--probe", action="store_true", help="2 calls per model; evidence keeps raw reasoning fields")
    ap.add_argument("--entries", default=None, help="--probe only: draft entries (JSON file path or inline JSON)")
    ap.add_argument("--control", default=None,
                    help="--probe only: ONE draft entry with reasoning ON, one call (a positive control)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--dry-run", action="store_true", help="print the plan, worst cases and cap (default)")
    g.add_argument("--live", action="store_true", help="make the paid calls")
    ap.add_argument("--cap-usd", type=float, default=DEFAULT_CAP_USD, help=f"hard cap, at most {CEILING_USD}")
    ap.add_argument("--label", default=None,
                    help="optional [a-z0-9-]{1,24}: appended to the evidence base name and recorded in it")
    ap.add_argument("--env-file", default=str(REPO / ".env"),
                    help="the .env at the root of a baseAgent checkout (e.g. the main checkout's, from a worktree); "
                         "reads only the simulation key")
    ap.add_argument("--no-pricing-check", action="store_true",
                    help="dry run only: skip the production pricing check (refused with --live)")
    ap.add_argument("--pricing-check", action="store_true",
                    help="FREE, OFFLINE mode: only the production pricing check for the roster and reserve at core "
                         "and t0; with --date, also writes manifest_preflight_<date>_pricing.{json,strings.md}")
    ap.add_argument("--stats-for", default=None, metavar="EVIDENCE_GZ",
                    help="FREE mode: re-fetch generation stats for every generation_id in this committed evidence "
                         "file and write a new <base>_stats file pair (no paid call)")
    a = ap.parse_args(argv)
    pricing = pricing or pricing_check
    if a.stats_for is not None:
        if a.pricing_check or a.no_pricing_check:
            print("ABORT: --stats-for takes no pricing-check option")
            return 2
        return main_stats(a, stats_get=stats_get, sleep=sleep)
    if a.pricing_check:
        return main_pricing(a, pricing=pricing)
    if a.no_pricing_check and a.live:
        print("ABORT: --no-pricing-check is for the dry run only; --live always runs the production pricing check")
        return 2
    for flag, v in (("--date", a.date), ("--condition", a.condition), ("--only", a.only)):
        if v is None:
            ap.error(f"the following arguments are required: {flag}")

    if a.entries is not None and not a.probe:
        print("ABORT: --entries requires --probe (draft entries are for the probe only)")
        return 2
    if a.control is not None and not a.probe:
        print("ABORT: --control requires --probe (the positive control is for the probe only)")
        return 2
    refusal = _check_env_file(a.env_file)
    if refusal:
        print(refusal)
        return 2
    cap = check_cap(a.cap_usd)
    run_seed = run_seed_for(a.date)
    label = check_label(a.label)
    manifest = U.load_manifest(MANIFEST)
    verdict = U.check_manifest(manifest, approved_policy_sha256=APPROVED_POLICY_SHA256)
    print(f"manifest: check_manifest ok={verdict['ok']} entries={verdict['entries']}")
    for f in verdict["failures"]:
        print(f"  FAIL {f}")
    drafts = validate_drafts(load_entries_arg(a.entries), manifest) if a.entries is not None else None
    control = validate_control(load_entries_arg(a.control), manifest) if a.control is not None else None
    if drafts:
        print(f"drafts: {len(drafts)} entr{'y' if len(drafts) == 1 else 'ies'} validated against frozen snapshots")
    for title, ents in (("draft", drafts), ("control", [control] if control else None)):
        for r in draft_report(ents, manifest) if ents else []:
            print(f"  {title} parameter check (reported, not blocking) {r['model']}/{r['condition']}: {draft_line(r)}")
    specs = plan(manifest, a.condition, a.only, probe=a.probe, drafts=drafts)
    rows = planned_worst(specs, run_seed)
    crows = planned_worst([control_spec(control)], run_seed) if control else []
    seeds = [s for _, _, s in planned_seeds(specs + ([control_spec(control)] if control else []), run_seed)]
    total = sum(r[3] for r in rows + crows)
    have = Ledger.peek(LEDGER)
    n_id, n_diff = N_PROBE if a.probe else N_NORMAL
    print(f"plan: run seed {run_seed}, condition {a.condition!r}{' (probe)' if a.probe else ''}, {len(rows)} calls "
          f"({n_id} identical {IDENTICAL_PROMPT} + {n_diff} different {DIFFERENT_PROMPT} per model); "
          f"at most {MAX_RETRIES} retry per call")
    for (model, n, fname, usd), seed in zip(rows, seeds):
        print(f"  {model:32s} call {n}  {fname:26s} worst case ${usd:.8f}  seed {seed}")
    for (model, n, fname, usd), seed in zip(crows, seeds[len(rows):]):
        print(f"  {model + ' (CONTROL)':32s} call {n}  {fname:26s} worst case ${usd:.8f}  seed {seed}  "
              f"(reasoning {control['profile']['reasoning']}, max_tokens {control['profile'].get('max_tokens')})")
    print(f"total worst case ${total:.8f}; cap ${cap:.6f}; ledger ({LEDGER.name}) committed so far ${have:.8f}")
    names = evidence_paths(EVIDENCE_DIR, a.date, a.condition, a.probe, label)
    print(f"evidence names (opened exclusively): {', '.join(p.name for p in names)}")
    if a.no_pricing_check:
        print("production pricing check: SKIPPED (--no-pricing-check; dry run only)")
    else:
        priced = pricing(manifest, specs)
        print("\n".join(pricing_lines(priced)))
        if not priced["ok"]:
            print("ABORT: the production pricing check refused a recipe (or could not run); no key read, no call made")
            return 2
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
    for p in evidence_paths(EVIDENCE_DIR, a.date, a.condition, a.probe, label):
        if p.exists():
            print(f"ABORT: {p.name} exists; evidence is never overwritten (no key read, no call made)")
            return 2
    key = read_env_key(pathlib.Path(a.env_file))
    out = run_live(manifest, key, transport or OR.curl_transport, condition=a.condition, date=a.date, only=a.only,
                   evidence_dir=EVIDENCE_DIR, ledger_path=LEDGER, cap=cap, probe=a.probe, drafts=drafts,
                   control=control, stats_get=stats_get, sleep=sleep, label=label)
    del key
    print(f"actual spend (usage.cost) ${out['actual_spend_usd']:.8f}; committed ${out['committed_usd']:.8f}; "
          f"ledger ${out['ledger_committed_after_usd']:.8f} of ${cap:.6f}; stopped: {out['stopped']}")
    for m in out["models"] + ([out["control"]] if out["control"] else []):
        tag = " (CONTROL)" if m["source"] == "control" else ""
        for name, c in m["summary"]["checks"].items():
            print(f"  {c['status'].upper():12s} {m['model']}{tag}: {name}")
        wb = m["summary"]["would_breach"]
        print(f"  {'INFO':12s} {m['model']}{tag}: would_breach {wb['calls']} of {wb['of']}; native_tokens_reasoning "
              f"{m['summary'].get('native_tokens_reasoning')}")
    print(f"evidence: {', '.join(p.name for p in evidence_paths(EVIDENCE_DIR, a.date, a.condition, a.probe, label))}")
    return 0 if out["stopped"] is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
