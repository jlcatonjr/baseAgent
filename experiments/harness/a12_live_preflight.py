#!/usr/bin/env python3
"""A12 live preflight (P2 step 8) — a few PAID calls through the canonical backends, hard-capped at $0.40.

LIFECYCLE: one-shot. It produced `experiments/harness/evidence/a12_preflight_2026-09-29.json`, and it is kept for
provenance next to that evidence. The K2 preflight (`k2_preflight.py`) is its successor for the uniformity roster.

NOT run by default. Without `--live` it prints the plan and the worst-case reservation and exits WITHOUT reading
any key. Run it only after the `@security` key-handling review (P2 step 8a) has cleared it.

What `--live` does
------------------
1. Reads the OpenRouter key by parsing the repo-root `.env` INSIDE this process (`OPENROUTER_API_KEY=` or
   `openrouter_API_KEY=`). The key is passed to the backends as an argument; it is never exported to the
   environment, printed, logged, or written to the ledger/receipts.
2. Chat: 3 calls to `meta-llama/llama-3.1-8b-instruct` pinned to `deepinfra/fp8` (fallbacks off, parameters
   required, temperature 0.0, max_tokens 8) through `CapabilityManager` (the canonical mediated path). Each
   receipt must name the pinned provider as the served one and record the response `model`.
3. Negative: 1 call pinned to `together`, which the frozen snapshot shows does NOT serve the model. With
   fallbacks off it must return an error (no provider serves it); a success is a FAILURE of the check.
4. Jev: 3 calls to `typesafe/jev-1.13` via `/api/alpha/decisions` (input-billed); the distribution and draw are
   recorded.
5. Prints a receipt summary with the actual spend from `usage.cost`.

Spend control (enforced in code BEFORE each call; cumulative across processes and runs of this script)
---------------------------------------------------------------------------------------------------------
One FIXED ledger file (`tmp/a12-preflight/ledger.jsonl` under the repository root, gitignored; there is no option
to point elsewhere, so the cap cannot be reset by choosing a fresh ledger) holds a `reserve` record before every
call and a `settle` record after it. The committed spend is the sum of settled costs plus every unsettled reservation
(a crash mid-call keeps its reservation). A call is refused if committed + its reservation would exceed the cap.
  * chat reservation = (request bytes + 64) x the prompt price + max_tokens x the completion price, where each price
    is the MAX of the frozen endpoint snapshot's price and Kevin Vallier's shipped price list
    (`Projects/AgenticCapital/experiment1/results/pricing/openrouter_models_20260929.json`) when it lists the model;
  * Jev reservation = the serialized request's bytes (>= its tokens) x Jev's input price — from Kevin's price list
    if it lists `typesafe/jev-1.13`, else from the frozen snapshot (Kevin's 2026-09-29 list carries only
    `typesafe/jev-router`, so the snapshot price is what applies today).
A missing or zero price fails CLOSED (the run aborts before any call) rather than reserving $0.
Settlement uses the receipt's `usage.cost`; if absent (including the negative call's error response), the
reservation stands.
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import importlib.util
import json
import pathlib
import sys
import time

REPO = pathlib.Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from augment.backends import openrouter as OR          # noqa: E402
from augment.manager import CapabilityManager          # noqa: E402

CAP_USD = 0.40
LLAMA = "meta-llama/llama-3.1-8b-instruct"
PIN = "deepinfra/fp8"
NEGATIVE_PIN = "together"                    # absent from the frozen llama snapshot (fetched 2026-09-29)
JEV = "typesafe/jev-1.13"
CHAT_PROFILE = {"provider": PIN, "slug": LLAMA, "temperature": 0.0, "max_tokens": 8}
JEV_PROFILE = {"provider": "typesafe", "slug": JEV, "temperature": None, "max_tokens": None,
               "jev_instruction": "Choose the option that maximizes your earnings this period."}
N_CHAT, N_JEV = 3, 3
KEVIN_PRICES = REPO / "Projects/AgenticCapital/experiment1/results/pricing/openrouter_models_20260929.json"
KEVIN_PROMPTS = REPO / "Projects/AgenticCapital/experiment1/sim/prompts.py"
DEFAULT_LEDGER = REPO / "tmp" / "a12-preflight" / "ledger.jsonl"


# ------------------------------------------------------------------------------------------ key
def read_env_key(env_path: pathlib.Path) -> str:
    """The OpenRouter key from `.env`, parsed in-process. Never exported, printed or logged."""
    if not env_path.is_file():
        raise SystemExit(f"ABORT: {env_path.name} not found at the repository root")
    for line in env_path.read_text().splitlines():
        s = line.strip()
        if s.startswith("export "):
            s = s[len("export "):].lstrip()
        name, sep, value = s.partition("=")
        if sep and name.strip() in ("OPENROUTER_API_KEY", "openrouter_API_KEY"):
            v = value.strip().strip('"').strip("'")
            if v:
                return v
    raise SystemExit("ABORT: no OPENROUTER_API_KEY in .env (the value is never printed)")


# ------------------------------------------------------------------------------------------ prices
def _kevin_prices(slug: str):
    try:
        d = json.loads(KEVIN_PRICES.read_text())
    except (OSError, ValueError):
        return None
    for m in d.get("data", []):
        if m.get("id") == slug:
            p = m.get("pricing") or {}
            pp, cp = float(p.get("prompt", -1)), float(p.get("completion", -1))
            if pp >= 0 and cp >= 0:
                return pp * 1e6, cp * 1e6
    return None


class PriceMissing(SystemExit):
    """A required price is missing or zero: refuse to run rather than reserve $0."""


def prices(slug: str, pin: str, *, need_completion: bool = True) -> dict:
    """USD per million tokens; the MAX of the frozen snapshot and Kevin's price list. Fails closed on a missing or
    zero prompt price, and on a missing or zero completion price when the call is completion-billed (chat)."""
    try:
        snap = OR.endpoint_prices(OR.load_snapshot(slug), pin)
    except (OR.ProfileMismatch, ValueError, TypeError) as exc:
        raise PriceMissing(f"ABORT: no usable snapshot price for {slug} @ {pin}: {exc}") from None
    kev = _kevin_prices(slug)
    pp = max(snap[0], kev[0]) if kev else snap[0]
    cp = max(snap[1], kev[1]) if kev else snap[1]
    if not pp > 0 or (need_completion and not cp > 0):
        raise PriceMissing(f"ABORT: missing or zero price for {slug} @ {pin} (prompt {pp}, completion {cp}); "
                           "refusing to reserve $0")
    return {"prompt_usd_per_mtok": pp, "completion_usd_per_mtok": cp,
            "source": "max(snapshot, Kevin's price list)" if kev else "frozen snapshot (not in Kevin's list)"}


# ------------------------------------------------------------------------------------------ ledger
class Ledger:
    """Cumulative spend across processes: reserve before, settle after; unsettled reservations count."""

    def __init__(self, path: pathlib.Path, cap: float) -> None:
        self.path, self.cap = path, cap
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch(exist_ok=True)

    @contextlib.contextmanager
    def _locked(self):
        with open(self.path, "a+") as f:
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
            r = json.loads(ln)
            if r["j"] == "reserve":
                res[r["id"]] = r["usd"]
            elif r["j"] == "settle":
                settled[r["id"]] = r["usd"]
        return sum(settled.get(i, u) for i, u in res.items())

    def committed(self) -> float:
        with self._locked() as f:
            return self._committed(f.readlines())

    def reserve(self, usd: float, what: str) -> str:
        with self._locked() as f:
            have = self._committed(f.readlines())
            if have + usd > self.cap + 1e-12:
                raise SystemExit(f"REFUSED before calling ({what}): committed ${have:.6f} + reservation ${usd:.6f} "
                                 f"would exceed the ${self.cap:.2f} cap")
            rid = f"{time.time_ns()}"
            f.write(json.dumps({"j": "reserve", "id": rid, "usd": usd, "what": what, "wall": time.time()}) + "\n")
            f.flush()
            return rid

    def reserve_of(self, rid: str) -> float:
        """The reservation recorded for `rid` (0.0 if none)."""
        with self._locked() as f:
            for ln in f.readlines():
                if ln.strip():
                    r = json.loads(ln)
                    if r["j"] == "reserve" and r["id"] == rid:
                        return r["usd"]
        return 0.0

    def settle(self, rid: str, usd: float) -> None:
        with self._locked() as f:
            f.seek(0, 2)
            f.write(json.dumps({"j": "settle", "id": rid, "usd": usd, "wall": time.time()}) + "\n")
            f.flush()


# ------------------------------------------------------------------------------------------ prompts
def kevin_prompts(n: int, tier: str) -> list[str]:
    """Realistic prompts from Kevin Vallier's renderer (read-only import of prompts.py)."""
    spec = importlib.util.spec_from_file_location("kevin_prompts", KEVIN_PROMPTS)
    PR = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(PR)
    out = []
    cases = [("buyer", 103, {"bid": (40, False), "ask": (75, False)}),
             ("seller", 31, {"bid": (60, False), "ask": None}),
             ("buyer", 82, {"bid": None, "ask": None})]
    for role, v, book in cases[:n]:
        menu = [x for x in range(10, 111, 5) if (x <= v if role == "buyer" else x >= v)]
        text, _ = PR.render(tier, role, v, menu, book if tier == "B" else None)
        out.append(text)
    return out


def _reserve_chat(body_bytes: int, pr: dict, max_tokens: int) -> float:
    return ((body_bytes + 64) * pr["prompt_usd_per_mtok"] + max_tokens * pr["completion_usd_per_mtok"]) / 1e6


def _chat_body(prompt: str, pin: str) -> bytes:
    body = dict(OR.ChatBackend.from_profile(dict(CHAT_PROFILE, provider=PIN), key="unused",
                                            transport=lambda *a: (0, b"")).effective_settings()["request"])
    body["provider"] = {"order": [pin], "allow_fallbacks": False, "require_parameters": True}
    body["messages"] = [{"role": "user", "content": prompt}]
    return json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="A12 live preflight (hard cap $0.40). Dry run unless --live.")
    ap.add_argument("--live", action="store_true", help="make the paid calls (requires @security clearance, step 8a)")
    ap.add_argument("--out", default=None, help="receipt summary JSON (default: next to the ledger)")
    a = ap.parse_args(argv)

    chat_pr, jev_pr = prices(LLAMA, PIN), prices(JEV, "typesafe", need_completion=False)   # Jev: input-billed
    chat_prompts, jev_prompts = kevin_prompts(N_CHAT, "B"), kevin_prompts(N_JEV, "A")
    worst = sum(_reserve_chat(len(_chat_body(p, PIN)), chat_pr, CHAT_PROFILE["max_tokens"]) for p in chat_prompts)
    worst += _reserve_chat(len(_chat_body(chat_prompts[0], NEGATIVE_PIN)), chat_pr, CHAT_PROFILE["max_tokens"])
    jev_be_dry = OR.JevBackend.from_profile(JEV_PROFILE, key="unused", transport=lambda *a: (0, b""))
    worst += sum(len(json.dumps(jev_be_dry.build_request(p), ensure_ascii=False, separators=(",", ":")).encode())
                 * jev_pr["prompt_usd_per_mtok"] / 1e6 for p in jev_prompts)
    ledger = Ledger(DEFAULT_LEDGER, CAP_USD)
    print(f"plan: {N_CHAT} chat ({LLAMA} pinned {PIN}), 1 negative (pinned {NEGATIVE_PIN}), {N_JEV} Jev ({JEV})")
    print(f"prices: chat {chat_pr}; jev {jev_pr}")
    print(f"worst-case reservation this run: ${worst:.6f}; ledger committed so far: ${ledger.committed():.6f}; "
          f"cap ${CAP_USD:.2f}")
    if not a.live:
        print("dry run: no key read, no call made (pass --live after @security clearance)")
        return 0

    key = read_env_key(REPO / ".env")
    receipts, failures = [], []

    # chat, through the canonical mediated path
    chat_be = OR.ChatBackend.from_profile(CHAT_PROFILE, key=key)
    served_name = OR.pinned_endpoint(OR.snapshot_data(OR.load_snapshot(LLAMA)), PIN).get("provider_name")
    cap = CapabilityManager(chat_be).grant("a12-preflight")
    for i, p in enumerate(chat_prompts):
        rid = ledger.reserve(_reserve_chat(len(_chat_body(p, PIN)), chat_pr, CHAT_PROFILE["max_tokens"]), f"chat {i}")
        r = cap.ask(p)
        if not r.is_ok:
            ledger.settle(rid, ledger.reserve_of(rid))
            failures.append(f"chat {i}: {r.error!r}")
            continue
        m = r.meta or {}
        ledger.settle(rid, m["cost"] if "cost" in m else ledger.reserve_of(rid))
        ok = str(m.get("provider") or "").lower() == str(served_name).lower() and bool(m.get("model"))
        if not ok:
            failures.append(f"chat {i}: served provider {m.get('provider')!r} (pinned {PIN} = {served_name!r}), "
                            f"model {m.get('model')!r}")
        receipts.append({"kind": "chat", "reply": r.value, **m})

    # negative: pinned to a provider that does not serve the model; fallbacks off ⇒ must error
    body = _chat_body(chat_prompts[0], NEGATIVE_PIN)
    rid = ledger.reserve(_reserve_chat(len(body), chat_pr, CHAT_PROFILE["max_tokens"]), "negative")
    try:
        status, out = OR.curl_transport(OR.CHAT_URL, body, dict(OR.METADATA_HEADER), key, 60)
        d = json.loads(out.decode() or "{}")
    except (OR.BackendError, ValueError) as exc:
        status, d = None, {"error": {"message": OR.scrub(str(exc), key)}}
    u = d.get("usage") if isinstance(d.get("usage"), dict) else {}
    # settle at the reported cost; with none reported (the expected error response) the reservation stands
    ledger.settle(rid, negative_settlement(u, ledger.reserve_of(rid)))
    err = d.get("error")
    neg = {"kind": "negative", "pin": NEGATIVE_PIN, "http_status": status,
           "error": OR.scrub(json.dumps(err), key)[:300] if err else None,
           "served": OR.served_provider(d) if not err else None}
    receipts.append(neg)
    if not err:
        failures.append(f"negative: the call pinned to {NEGATIVE_PIN} SUCCEEDED (served {neg['served']!r}) — "
                        "fallbacks were not off")

    # Jev, through the canonical mediated path
    jev_be = OR.JevBackend.from_profile(JEV_PROFILE, key=key)
    jcap = CapabilityManager(jev_be).grant("a12-preflight-jev")
    for i, p in enumerate(jev_prompts):
        nbytes = len(json.dumps(jev_be.build_request(p), ensure_ascii=False, separators=(",", ":")).encode())
        rid = ledger.reserve(nbytes * jev_pr["prompt_usd_per_mtok"] / 1e6, f"jev {i}")
        r = jcap.ask(p)
        if not r.is_ok:
            ledger.settle(rid, ledger.reserve_of(rid))
            failures.append(f"jev {i}: {r.error!r}")
            continue
        m = r.meta or {}
        ledger.settle(rid, m["cost"] if "cost" in m else ledger.reserve_of(rid))
        if not isinstance(m.get("distribution"), (dict, list)) or m.get("draw") is None:
            failures.append(f"jev {i}: no distribution/draw recorded")
        receipts.append({"kind": "jev", "reply": r.value, **m})

    actual = sum(float(x.get("cost") or 0) for x in receipts if x["kind"] != "negative")
    summary = {"when": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "cap_usd": CAP_USD,
               "actual_spend_usd_from_usage_cost": actual, "ledger_committed_usd": ledger.committed(),
               "chat_profile": CHAT_PROFILE, "jev_profile": JEV_PROFILE,
               "chat_effective_settings": chat_be.effective_settings(), "receipts": receipts, "failures": failures}
    text = json.dumps(summary, indent=1, sort_keys=True)
    ensure_no_key(text, key)
    out_path = pathlib.Path(a.out) if a.out else DEFAULT_LEDGER.with_name(
        f"receipts-{summary['when'].replace(':', '')}.json")
    out_path.write_text(text + "\n")
    print("receipts:")
    for x in receipts:
        if x["kind"] == "negative":
            print(f"  negative pin={x['pin']} http={x['http_status']} error={x['error']}")
        else:
            print(f"  {x['kind']:4s} reply={x['reply']!r} provider={x.get('provider')!r} model={x.get('model')!r} "
                  f"tokens={x.get('prompt_tokens')}/{x.get('completion_tokens')} cost={x.get('cost')} "
                  + (f"draw={x.get('draw')} distribution={x.get('distribution')}" if x["kind"] == "jev" else ""))
    print(f"actual spend (usage.cost): ${actual:.8f}; ledger committed ${summary['ledger_committed_usd']:.8f} "
          f"of ${CAP_USD:.2f}; summary: {out_path}")
    if failures:
        print("PREFLIGHT: FAIL\n  " + "\n  ".join(failures))
        return 1
    print("PREFLIGHT: PASS")
    return 0


def negative_settlement(usage: dict, reserved: float) -> float:
    """The negative call settles at its reported `usage.cost`, else at its reservation (never at $0)."""
    c = usage.get("cost") if isinstance(usage, dict) else None
    return float(c) if isinstance(c, (int, float)) and not isinstance(c, bool) else reserved


def ensure_no_key(text: str, key: str) -> None:
    """Explicit (not `assert`, which -O strips): refuse to write anything that contains the key."""
    if key and key in text:
        raise SystemExit("ABORT: the receipt summary would contain the key; nothing written")


if __name__ == "__main__":
    raise SystemExit(main())
