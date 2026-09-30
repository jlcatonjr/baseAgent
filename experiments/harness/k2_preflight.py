#!/usr/bin/env python3
"""K2 live preflight (K2 plan step 5; conformance table §3, items P1, P3, P4) — per-model paid calls under a formula cap.

LIFECYCLE: one-shot. It produced `experiments/harness/evidence/k2_preflight_2026-09-30.*` (DATE and the evidence
names are fixed, and evidence files are opened exclusively, so a second `--live` run aborts rather than
overwriting). It is kept for provenance, next to its evidence; copy it with a new DATE for a future preflight.
Item P2 (qwen3-14b thinking-off) was answered "no" on 2026-09-30, and the model was removed from the manifest (K6
R19), so this script no longer carries a P2 branch.

NOT run on import, and NOT run live by default: `--dry-run` (the default) prints the plan, every call's worst-case
reservation and the cap, using an offline transport that refuses to run; it reads no key. Spending needs `--live`,
and `--live` may be used only after the `@security` review (K2 step 6), K1's drift check (step 7) and the K6-D5 cap.

What `--live` does
------------------
1. Checks the uniformity manifest (`experiments/harness/llm_uniformity.json`) with `check_manifest`; any failure
   aborts before a key is read.
2. Reads ONLY `OPENROUTER_API_KEY` from the repo-root `.env` with a small in-process parser. The key is passed to
   each backend as `key=`; it is never put in `os.environ`, printed, or written.
3. Per chat model (every `core` entry of the manifest): each "worker" builds the backend from its manifest entry,
   calls `bind_run(RUN_SEED)` and `assert_session`, then makes 3 IDENTICAL calls (Kevin's golden prompt
   `IDENTICAL_PROMPT`; the missing-report count on cache hits, input to K6-D2) and 1 DIFFERENT call
   (`DIFFERENT_PROMPT`), each under `call_identity(model, 0, n)`. Jev: 1 call with Kevin's instruction sentence
   (K6-D6). Jev is not in the manifest (the schema cannot express its declared condition), so its worker records
   its digests instead of `assert_session`.
4. Writes the evidence: `experiments/harness/evidence/k2_preflight_2026-09-30.json.gz` (parsed meta only: no
   headers, argv, environment, tracebacks, hostnames, home paths, prompt or reply text) and a small uncompressed
   strings table `k2_preflight_2026-09-30.strings.md`. Existing evidence is never overwritten (checked before any
   call). Run `agentteams.scan` over both before committing them.

Spend control (enforced in code BEFORE every transport call; retries included)
-----------------------------------------------------------------------------
  * worst case of one call = (UTF-8 bytes of the serialized request + PROMPT_OVERHEAD_TOKENS) × the prompt price
    + max_tokens × max(completion, internal_reasoning price) + the per-request fee, from `endpoint_tariff` of the
    frozen snapshot (bytes >= tokens, so the estimate is an upper bound). Jev sends no max_tokens: completion 0.
  * cap = min(2 × the sum of the planned calls' worst cases, CEILING_USD) (K6-D5, J2).
  * every attempt (a retry too) reserves its worst case first; a reservation that would pass the cap is refused
    and the run stops, with the transport untouched. A settled call counts at its reported `usage.cost`, else at
    its reservation. The guarded transport refuses any attempt that has no reservation armed.
  * per-model ceiling: 4 chat calls (1 for Jev); at most 1 retry per call, and never after an HTTP 4xx other
    than 429 (a 4xx is the answer, e.g. to P1).
"""
from __future__ import annotations

import argparse
import datetime
import gzip
import hashlib
import json
import math
import pathlib
import re
import socket
import sys
from typing import Callable, Optional

REPO = pathlib.Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from augment.backends import openrouter as OR          # noqa: E402
from augment.backends import uniformity as U           # noqa: E402

MANIFEST = REPO / "experiments" / "harness" / "llm_uniformity.json"
GOLDEN = REPO / "Projects" / "AgenticCapital" / "experiment1" / "sim" / "golden"
EVIDENCE_DIR = REPO / "experiments" / "harness" / "evidence"
DATE = "2026-09-30"
EVIDENCE_NAME = f"k2_preflight_{DATE}"
CONDITION = "core"
RUN_SEED = 20260930                     # fixed and recorded (K2 §8: "the run seed fixed for the preflight")
PERIOD = 0
CEILING_USD = 0.30                      # K6-D5 hard ceiling
PROMPT_OVERHEAD_TOKENS = 64
MAX_RETRIES = 1
N_IDENTICAL, N_DIFFERENT = 3, 1
CHAT_CEILING, JEV_CEILING = 4, 1
IDENTICAL_PROMPT = "B_buyer_bid_and_ask.txt"
DIFFERENT_PROMPT = "A_seller.txt"
JEV_PROMPT = "B_buyer_bid_and_ask.txt"
JEV = {"model": "jev-1.13", "slug": "typesafe/jev-1.13", "endpoint": "typesafe",
       "snapshot": "typesafe__jev-1.13.endpoints.json"}
JEV_PROFILE = {"provider": "typesafe", "slug": "typesafe/jev-1.13", "temperature": None, "max_tokens": None,
               "jev_instruction": "Choose the option that maximizes your own earnings this period, given the rules "
                                  "above."}       # Kevin's wording (K6-D6, J4)

# The Reply.meta fields the evidence may hold (parsed meta only; K2 §4 security conditions).
META_FIELDS = ("provider", "provider_requested", "model", "system_fingerprint", "prompt_tokens",
               "completion_tokens", "reasoning_tokens", "cost", "usage_invalid", "reply_invalid", "request_bytes",
               "params_digest", "context_digest", "seed", "call_identity", "draw", "distribution", "confidence")
_HTTP_STATUS = re.compile(r"HTTP (\d{3})")


class CapExceeded(RuntimeError):
    """A reservation would pass the cap: refused before the transport."""


class CeilingExceeded(RuntimeError):
    """A per-model call ceiling would be passed: refused before the transport."""


# ------------------------------------------------------------------------------------------ key
def read_env_key(env_path: pathlib.Path) -> str:
    """ONLY `OPENROUTER_API_KEY` from `.env`, parsed in-process; every other line is discarded unread-into-state.
    Never exported, printed or logged."""
    if not env_path.is_file():
        raise SystemExit("ABORT: .env not found at the repository root")
    for line in env_path.read_text().splitlines():
        s = line.strip()
        if s.startswith("export "):
            s = s[len("export "):].lstrip()
        name, sep, value = s.partition("=")
        if sep and name.strip() == "OPENROUTER_API_KEY":
            v = value.strip().strip('"').strip("'")
            if v:
                return v
    raise SystemExit("ABORT: no OPENROUTER_API_KEY in .env (the value is never printed)")


# ------------------------------------------------------------------------------------------ spend
class Budget:
    """In-process reserve/settle ledger with a hard cap. `arm()` is the one-shot permit the guarded transport
    consumes, so no transport attempt can happen without a reservation."""

    def __init__(self, cap: float) -> None:
        if not (isinstance(cap, (int, float)) and math.isfinite(cap) and 0 < cap <= CEILING_USD):
            raise SystemExit(f"ABORT: cap {cap!r} is not in (0, {CEILING_USD}]")
        self.cap = float(cap)
        self.reserved: dict = {}
        self.settled: dict = {}
        self._armed = 0

    def committed(self) -> float:
        return sum(self.settled.get(i, u) for i, u in self.reserved.items())

    def reserve(self, usd: float, what: str) -> int:
        if not (math.isfinite(usd) and usd > 0):
            raise CapExceeded(f"{what}: a non-positive or non-finite reservation {usd!r} is refused (fail-closed)")
        have = self.committed()
        if have + usd > self.cap + 1e-12:
            raise CapExceeded(f"{what}: committed ${have:.6f} + reservation ${usd:.6f} would exceed the "
                              f"${self.cap:.6f} cap (refused before the transport)")
        rid = len(self.reserved)
        self.reserved[rid] = usd
        self._armed += 1
        return rid

    def settle(self, rid: int, cost: Optional[float]) -> None:
        ok = isinstance(cost, (int, float)) and not isinstance(cost, bool) and math.isfinite(cost) and cost >= 0
        self.settled[rid] = float(cost) if ok else self.reserved[rid]

    def consume(self) -> None:
        if self._armed <= 0:
            raise OR.BackendError("no spend reservation is armed for this attempt (refused)")
        self._armed -= 1

    def disarm(self) -> None:
        self._armed = 0


class Probe:
    """Derived, text-free facts about the last raw response (for P2/P3): never the text itself."""

    def __init__(self) -> None:
        self.last: dict = {}


def guarded(transport: Callable, budget: Budget, probe: Probe) -> Callable:
    def t(url, body, headers, key, timeout):
        budget.consume()
        status, out = transport(url, body, headers, key, timeout)
        probe.last = _derive(status, out)
        return status, out
    return t


def _derive(status, out) -> dict:
    facts: dict = {"http_status": status if isinstance(status, int) else None}
    try:
        d = json.loads(out.decode("utf-8") if isinstance(out, (bytes, bytearray)) else out)
        msg = d["choices"][0]["message"]
    except Exception:                                   # noqa: BLE001  (an error body or a decisions reply)
        return facts
    if isinstance(msg, dict):
        r = msg.get("reasoning")
        facts["reasoning_text_present"] = isinstance(r, str) and bool(r.strip())
        rd = msg.get("reasoning_details")
        facts["reasoning_details_present"] = isinstance(rd, list) and bool(rd)
        c = msg.get("content")
        facts["think_tag_in_content"] = isinstance(c, str) and "<think" in c.lower()
        facts["reply_chars"] = len(c) if isinstance(c, str) else 0
        facts["reply_is_integer"] = isinstance(c, str) and c.strip().isdigit()
    return facts


def worst_case(snapshot: dict, pin: str, body: dict, max_tokens: Optional[int]) -> float:
    """USD upper bound of one call from the frozen tariff (see the module docstring)."""
    t = OR.endpoint_tariff(snapshot, pin)
    nbytes = len(json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    completion = max(t["completion"], t.get("internal_reasoning", 0.0))
    usd = (nbytes + PROMPT_OVERHEAD_TOKENS) * t["prompt"] + (max_tokens or 0) * completion + t.get("request", 0.0)
    if not (math.isfinite(usd) and usd > 0):
        raise SystemExit(f"ABORT: worst case for {pin} is {usd!r}; refusing to reserve $0 (fail-closed)")
    return usd


def _refusing_transport(*_a, **_k):
    raise OR.BackendError("dry run: no transport")


# ------------------------------------------------------------------------------------------ plan
def _snapshot(fname: str) -> dict:
    return json.loads((OR.SNAPSHOT_DIR / fname).read_text())


def _prompt(name: str) -> str:
    return (GOLDEN / name).read_text()


def plan(manifest: dict, only: Optional[list] = None) -> list:
    """One worker spec per model: chat from the manifest's `core` entries, then Jev. Each carries its calls
    (prompt file, call number) — at most CHAT_CEILING / JEV_CEILING."""
    specs = []
    for e in manifest.get("models", []):
        if e.get("condition") != CONDITION or e.get("backend") != "chat":
            continue
        calls = [(IDENTICAL_PROMPT, "identical", n) for n in range(N_IDENTICAL)]
        calls += [(DIFFERENT_PROMPT, "different", N_IDENTICAL + n) for n in range(N_DIFFERENT)]
        specs.append({"kind": "chat", "model": e["model"], "entry": e, "calls": calls[:CHAT_CEILING]})
    specs.append({"kind": "jev", "model": JEV["model"], "entry": None, "calls": [(JEV_PROMPT, "jev", 0)][:JEV_CEILING]})
    if only:
        specs = [s for s in specs if s["model"] in only]
        missing = set(only) - {s["model"] for s in specs}
        if missing:
            raise SystemExit(f"ABORT: unknown model(s) {sorted(missing)}")
    return specs


def build(spec: dict, key: Optional[str], transport: Callable):
    if spec["kind"] == "chat":
        e = spec["entry"]
        snap = _snapshot(e["snapshot"]["file"])
        be = OR.ChatBackend.from_profile(e["profile"], key=key, transport=transport, endpoint_snapshot=snap)
        return be, snap, e["endpoint"], e["profile"], e["profile"].get("max_tokens")
    snap = _snapshot(JEV["snapshot"])
    be = OR.JevBackend.from_profile(JEV_PROFILE, key=key, transport=transport, endpoint_snapshot=snap)
    return be, snap, JEV["endpoint"], JEV_PROFILE, None


def planned_worst(specs: list) -> list:
    """[(model, call_number, prompt file, worst-case USD)] computed offline (refusing transport, no key)."""
    rows = []
    for spec in specs:
        be, snap, pin, _, mt = build(spec, None, _refusing_transport)
        be.bind_run(RUN_SEED)
        for fname, _, n in spec["calls"]:
            with be.call_identity(spec["model"], PERIOD, n):
                body = be.build_request(_prompt(fname))
            rows.append((spec["model"], n, fname, worst_case(snap, pin, body, mt)))
    return rows


def cap_for(rows: list) -> float:
    return min(2 * sum(r[3] for r in rows), CEILING_USD)


# ------------------------------------------------------------------------------------------ run
def _scrub(text: str, key: Optional[str]) -> str:
    text = OR.scrub(str(text), key)
    for s in {str(pathlib.Path.home()), str(REPO)}:
        text = text.replace(s, "~")
    host = socket.gethostname()
    if len(host) >= 3:                                   # whole-word only: a short host name must not mangle text
        text = re.sub(rf"(?<![\w.-]){re.escape(host)}(?![\w-])", "<host>", text)
    return text[:300]


def _status_of(err: str) -> Optional[int]:
    m = _HTTP_STATUS.search(err)
    return int(m.group(1)) if m else None


def run_worker(spec: dict, manifest: dict, key: Optional[str], transport: Callable, budget: Budget) -> dict:
    probe = Probe()
    be, snap, pin, profile, mt = build(spec, key, guarded(transport, budget, probe))
    be.bind_run(RUN_SEED)
    if spec["kind"] == "chat":
        U.assert_session(be, manifest, spec["model"], CONDITION)
        session = "assert_session: ok"
    else:
        session = "not in the manifest (Jev: declared condition not expressible); digests recorded"
    expected = U.expected_service(profile, snap)
    snap_name = OR.pinned_endpoint(OR.snapshot_data(snap), pin).get("provider_name")
    calls, prior_fp, n_made = [], None, 0
    for fname, kind, n in spec["calls"]:
        if n_made >= (CHAT_CEILING if spec["kind"] == "chat" else JEV_CEILING):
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
                rid = budget.reserve(wc, f"{spec['model']} call {n} attempt {attempt}")
                rec["attempts"] += 1
                rec["reserved_usd"] += wc
                probe.last = {}
                try:
                    r = be.answer(prompt)
                except OR.ProfileMismatch:
                    budget.disarm()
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
                verdict = U.check_receipt(r.meta, expected, require_report=spec["kind"] == "jev",
                                          prior_fingerprint=prior_fp)
                if verdict["system_fingerprint"] is not None:
                    prior_fp = verdict["system_fingerprint"]
                verdict.pop("system_fingerprint", None)
                rec.update({"ok": True, "meta": meta, "verdict": verdict,
                            "derived": {k: v for k, v in probe.last.items()}})
                break
        rec.setdefault("ok", False)
        rec["actual_cost_usd"] = rec.get("meta", {}).get("cost")
        calls.append(rec)
    return {"model": spec["model"], "kind": spec["kind"], "slug": profile["slug"], "endpoint_requested": pin,
            "snapshot_provider_name": snap_name, "session": session,
            "params_digest": be.params_digest, "context_digest": be.context_digest,
            "calls": calls, "summary": summarize(spec, calls, snap_name)}


def summarize(spec: dict, calls: list, snap_name: Optional[str]) -> dict:
    ok = [c for c in calls if c.get("ok")]
    metas = [c["meta"] for c in ok]
    ver = [c["verdict"] for c in ok]

    def uniq(k):
        return sorted({m[k] for m in metas if isinstance(m.get(k), str)})

    ident = [c for c in ok if c["kind"] == "identical"]
    models = uniq("model")
    s = {"calls_ok": len(ok), "calls_failed": len(calls) - len(ok),
         "reported_providers": uniq("provider"), "reported_models": models,
         "provider_verdicts": sorted({v["provider"] for v in ver}),
         "model_verdicts": sorted({v["model"] for v in ver}),
         "model_dated_suffix": sorted({m != spec_slug(spec) for m in models}) if models else [],
         "missing_provider": sum(v["provider"] == "missing" for v in ver),
         "missing_model": sum(v["model"] == "missing" for v in ver),
         "missing_provider_identical": sum(c["verdict"]["provider"] == "missing" for c in ident),
         "missing_model_identical": sum(c["verdict"]["model"] == "missing" for c in ident),
         "system_fingerprints": uniq("system_fingerprint"),
         "fingerprint_changes": sum(v["counts"]["fingerprint_change"] for v in ver),
         "reasoning_tokens": [m.get("reasoning_tokens") for m in metas],
         "usage_invalid": sum("usage_invalid" in m for m in metas),
         "reply_invalid": sum("reply_invalid" in m for m in metas),
         "actual_cost_usd": sum(m["cost"] for m in metas if isinstance(m.get("cost"), (int, float))),
         "reserved_usd": sum(c["reserved_usd"] for c in calls),
         "cost_reported_calls": sum(isinstance(m.get("cost"), (int, float)) for m in metas),
         "errors": [e["text"] for c in calls for e in c["errors"]]}
    s["answers"] = answers(spec, calls, s)
    return s


def spec_slug(spec: dict) -> str:
    return spec["entry"]["slug"] if spec["entry"] else JEV["slug"]


def _yn(cond: Optional[bool]) -> str:
    return "undetermined" if cond is None else ("yes" if cond else "no")


def answers(spec: dict, calls: list, s: dict) -> dict:
    """Explicit answers to the K2 conformance table's preflight items (§3) that apply to this model."""
    ok = [c for c in calls if c.get("ok")]
    four = [e for c in calls for e in c["errors"] if e["http_status"] and 400 <= e["http_status"] < 500]
    any_ok = bool(ok) if (ok or four) else None
    pv = s["provider_verdicts"]
    served_ok = False if "mismatch" in pv else (True if "match" in pv else None)   # missing reports: counted apart
    derived = [c.get("derived", {}) for c in ok]
    rt = [x for x in s["reasoning_tokens"] if x is not None]
    no_think_text = None if not derived else not any(
        d.get("reasoning_text_present") or d.get("reasoning_details_present") or d.get("think_tag_in_content")
        for d in derived)
    a: dict = {}
    e = spec["entry"] or {}
    if e.get("endpoint") == "deepinfra/fp8":
        a["P1"] = {"question": "top_k 0 and min_p 0 accepted on deepinfra/fp8 without a 400, served by DeepInfra?",
                   "accepted_without_400": _yn(any_ok and not four if any_ok is not None else None),
                   "served_by_snapshot_provider": _yn(served_ok)}
    if e.get("model") == "claude-haiku-4.5":
        a["P3"] = {"question": "Bedrock accepts top_p 1 alone (no temperature), no 400, no thinking output?",
                   "accepted_without_400": _yn(any_ok and not four if any_ok is not None else None),
                   "no_thinking_output": _yn(None if not derived else (no_think_text and all(x == 0 for x in rt))),
                   "temperature_default_1_on_bedrock": "not observable (no response field reports it); rests on "
                                                       "the AWS documented default"}
    if e.get("model") == "gpt-4o-mini":
        a["P4"] = {"question": "gpt-4o-mini accepts the full sent set (incl. seed, max_tokens); system_fingerprint?",
                   "accepted_without_400": _yn(any_ok and not four if any_ok is not None else None),
                   "system_fingerprint_reported": _yn(bool(s["system_fingerprints"]) if ok else None)}
    if spec["kind"] == "jev":
        a["jev"] = {"question": "Jev reports provider and model (Kevin's rule: required)?",
                    "reports_both": _yn((s["missing_provider"] == 0 and s["missing_model"] == 0) if ok else None)}
    return a


def run_live(manifest: dict, key: str, transport: Callable, *, evidence_dir: pathlib.Path,
             only: Optional[list] = None, cap: Optional[float] = None) -> dict:
    specs = plan(manifest, only)
    rows = planned_worst(specs)
    cap = cap_for(rows) if cap is None else cap
    budget = Budget(cap)
    out = {"schema": "baseagent.k2-preflight/v1", "date": DATE, "run_seed": RUN_SEED, "condition": CONDITION,
           "manifest_sha256": hashlib.sha256(canonical(manifest)).hexdigest(),
           "cap_usd": cap, "ceiling_usd": CEILING_USD, "planned_worst_case_usd": sum(r[3] for r in rows),
           "estimates_note": "reserved_usd values are ESTIMATES (worst case); actual_cost_usd is usage.cost",
           "models": [], "stopped": None}
    for spec in specs:
        try:
            out["models"].append(run_worker(spec, manifest, key, transport, budget))
        except (CapExceeded, CeilingExceeded) as exc:
            out["stopped"] = _scrub(str(exc), key)
            break
    out["committed_usd"] = budget.committed()
    out["actual_spend_usd"] = sum(m["summary"]["actual_cost_usd"] for m in out["models"])
    write_evidence(out, key, evidence_dir)
    return out


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _deep_scrub(x, key):
    if isinstance(x, str):
        return _scrub(x, key)
    if isinstance(x, list):
        return [_deep_scrub(v, key) for v in x]
    if isinstance(x, dict):
        return {_deep_scrub(k, key): _deep_scrub(v, key) for k, v in x.items()}
    return x


def evidence_paths(evidence_dir: pathlib.Path) -> "tuple[pathlib.Path, pathlib.Path]":
    return evidence_dir / f"{EVIDENCE_NAME}.json.gz", evidence_dir / f"{EVIDENCE_NAME}.strings.md"


def strings_table(out: dict) -> str:
    lines = [f"# K2 preflight strings table ({out['date']})", "",
             f"Run seed {out['run_seed']}; cap ${out['cap_usd']:.6f} (ceiling ${out['ceiling_usd']:.2f}); "
             f"actual spend (usage.cost) ${out['actual_spend_usd']:.8f}; committed ${out['committed_usd']:.8f}. "
             "Reserved amounts are estimates.", "",
             "| model | requested tag | snapshot provider_name | reported provider(s) | provider verdict | "
             "reported model(s) | model verdict | missing provider / model (identical calls) | "
             "system_fingerprint | reasoning tokens | usage/reply invalid | actual $ vs reserved $ |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for m in out["models"]:
        s = m["summary"]
        lines.append("| " + " | ".join(_cell(x) for x in (
            m["model"], m["endpoint_requested"], m["snapshot_provider_name"],
            ", ".join(s["reported_providers"]) or "-", ", ".join(s["provider_verdicts"]) or "-",
            ", ".join(s["reported_models"]) or "-", ", ".join(s["model_verdicts"]) or "-",
            f"{s['missing_provider']} / {s['missing_model']} ({s['missing_provider_identical']} / "
            f"{s['missing_model_identical']})",
            ", ".join(s["system_fingerprints"]) or "-", s["reasoning_tokens"],
            f"{s['usage_invalid']} / {s['reply_invalid']}",
            f"{s['actual_cost_usd']:.8f} vs {s['reserved_usd']:.8f}")) + " |")
    lines += ["", "## Preflight items", ""]
    for m in out["models"]:
        for item, a in m["summary"]["answers"].items():
            lines.append(f"- **{item}** {m['model']}: " + "; ".join(f"{k} = {v}" for k, v in a.items()
                                                                     if k != "question"))
        for e in m["summary"]["errors"]:
            lines.append(f"- error ({m['model']}): {_cell(e)}")
    if out["stopped"]:
        lines += ["", f"**Stopped:** {out['stopped']}"]
    return "\n".join(lines) + "\n"


def _cell(x) -> str:
    """A table cell: served strings are untrusted data, so pipes and line breaks are neutralized."""
    return str(x).replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def write_evidence(out: dict, key: Optional[str], evidence_dir: pathlib.Path) -> None:
    out = _deep_scrub(out, key)
    text = json.dumps(out, sort_keys=True, indent=1, ensure_ascii=False)
    md = strings_table(out)
    for t in (text, md):
        if key and key in t:
            raise SystemExit("ABORT: the evidence would contain the key; nothing written")
        if str(pathlib.Path.home()) in t:
            raise SystemExit("ABORT: the evidence would contain a home path; nothing written")
    gz, mdp = evidence_paths(evidence_dir)
    evidence_dir.mkdir(parents=True, exist_ok=True)
    with open(gz, "xb") as f:                               # never overwrite committed evidence
        f.write(gzip.compress(text.encode("utf-8"), mtime=0))
    with open(mdp, "x", encoding="utf-8") as f:
        f.write(md)


# ------------------------------------------------------------------------------------------ main
def main(argv=None, *, transport: Optional[Callable] = None) -> int:
    ap = argparse.ArgumentParser(description="K2 live preflight (formula cap, ceiling $0.30). Dry run by default.")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--dry-run", action="store_true", help="print the plan, worst cases and cap (default)")
    g.add_argument("--live", action="store_true", help="make the paid calls (after @security review, K2 step 6)")
    ap.add_argument("--only", nargs="+", default=None, help="restrict to these manifest model names (and/or jev-1.13)")
    a = ap.parse_args(argv)

    manifest = U.load_manifest(MANIFEST)
    verdict = U.check_manifest(manifest)
    specs = plan(manifest, a.only)
    rows = planned_worst(specs)
    cap = cap_for(rows)
    print(f"manifest: check_manifest ok={verdict['ok']} entries={verdict['entries']}")
    for f in verdict["failures"]:
        print(f"  FAIL {f}")
    print(f"plan: run seed {RUN_SEED}, condition {CONDITION!r}, {len(rows)} calls "
          f"({N_IDENTICAL} identical {IDENTICAL_PROMPT} + {N_DIFFERENT} different {DIFFERENT_PROMPT} per chat "
          f"model; Jev 1 x {JEV_PROMPT}); at most {MAX_RETRIES} retry per call")
    for model, n, fname, usd in rows:
        print(f"  {model:32s} call {n}  {fname:26s} worst case ${usd:.8f}")
    print(f"total worst case ${sum(r[3] for r in rows):.8f}; cap = min(2 x total, ${CEILING_USD:.2f}) = ${cap:.8f}")
    if not a.live:
        print("dry run: no key read, no call made (offline refusing transport); pass --live after @security review")
        return 0
    if not verdict["ok"]:
        print("ABORT: the uniformity manifest does not pass check_manifest; no key read, no call made")
        return 2
    for p in evidence_paths(EVIDENCE_DIR):
        if p.exists():
            print(f"ABORT: {p.name} exists; evidence is never overwritten (no key read, no call made)")
            return 2
    key = read_env_key(REPO / ".env")
    out = run_live(manifest, key, transport or OR.curl_transport, evidence_dir=EVIDENCE_DIR, only=a.only, cap=cap)
    del key
    print(f"actual spend (usage.cost) ${out['actual_spend_usd']:.8f}; committed ${out['committed_usd']:.8f} "
          f"of ${out['cap_usd']:.6f}; stopped: {out['stopped']}")
    print(f"evidence: {', '.join(p.name for p in evidence_paths(EVIDENCE_DIR))}")
    return 0 if out["stopped"] is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
