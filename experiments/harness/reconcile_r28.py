#!/usr/bin/env python3
"""Reconcile the receipts flagged `cost_unreported_r28` against OpenRouter's generation records.

Condition c2 of `@security`'s review of the R28 modality extension (2026-10-06T00:01:01Z), and Experiment 1 spec
Parts B-D, B3 item 4: before any result is reported, every receipt settled without the provider's cost, for a model
with a price component left out under R28 (gemini-2.5-flash-lite in the roster, gpt-4.1-mini in reserve), is
reconciled against OpenRouter's generation records by its generation id, and any charge above its reservation is
reported.

What it does:
1. Reads (never changes) every call record of one model's production directory: the market journals and call logs,
   including earlier cohorts' (`cohort<k>/`), by the rule of `llm_runner._record_files`; a torn final record is
   ignored, as `journal.scan_journal` does (`scan_records`).
2. Collects each `recv` record flagged `cost_unreported_r28` with its request's reservation (`req`, same `rid`, same
   file), its settled cost and source, and the `generation_id` in its metadata. The flag is set only on receipts
   without an error, so every flagged receipt should carry an id; one without a usable id is `unreconciled`.
3. If nothing is flagged, it writes its report and stops: the key is never read.
4. Otherwise it reads only the simulation key (`_live_spend.read_env_key`) and GETs `/api/v1/generation?id=` for each
   id (free; retried while the stats lag), keeping only the charge and a few identity fields.
5. Writes a JSON report and a Markdown summary to new files (never overwriting). Each receipt is `ok` (OpenRouter's
   charge at most its reservation), `excess` (above it) or `unreconciled` (no usable id, or no stats).

Exit status: 0 when every flagged receipt is `ok` (or none is flagged); 1 when any is `excess` or `unreconciled`
(fail closed: results are not reported until Jim resolves each one); 2 on a refusal before any lookup.

The key goes to `manifest_preflight.curl_get` only (a curl config on stdin, never argv); every error text is scrubbed.
Jim runs this, as the holder of the key, at the end of each model's runs, and signs the report.

Usage:
    python experiments/harness/reconcile_r28.py RUN_DIR --out REPORT.json [--env-file .env]
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import pathlib
import sys
import time
import urllib.parse
from typing import Callable, Optional

REPO = pathlib.Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from experiments.harness import manifest_preflight as MP                                 # noqa: E402

FLAG = "cost_unreported_r28"
CHARGE_FIELDS = ("total_cost", "usage")          # OpenRouter's charge for the generation, first present wins
ID_FIELDS = ("provider_name", "model", "native_tokens_prompt", "native_tokens_completion")
EPS = 1e-12


class JournalCorrupt(Exception):
    pass


def _parse(raw):
    try:
        obj = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    return obj if isinstance(obj, dict) else None


def scan_records(path) -> list:
    """The complete records of one call record, by the rule of `journal.scan_journal` (a test holds the two equal):
    a malformed final record is torn and ignored; a malformed record followed by another is corruption. Read here,
    not imported, because the production layer refuses to import without a bound simulation."""
    with open(path, "rb") as f:
        data = f.read()
    segs = data.split(b"\n")
    last = segs.pop()
    recs = []
    for i, raw in enumerate(segs):
        obj = _parse(raw)
        if obj is None:
            if i == len(segs) - 1 and not last:
                return recs
            raise JournalCorrupt(f"{os.path.basename(path)}: a malformed record followed by further records")
        recs.append(obj)
    if last:
        obj = _parse(last)
        if obj is not None:
            recs.append(obj)
    return recs


def record_files(run_dir) -> list:
    """The directory's call records, by the rule of `llm_runner._record_files` (a test holds the two equal)."""
    d = str(run_dir)
    return sorted(p for p in glob.glob(os.path.join(d, "*")) + glob.glob(os.path.join(d, "cohort*", "*"))
                  if (".journal.jsonl" in p or ".calllog.jsonl" in p) and ".torn-" not in p)


def flagged_receipts(run_dir) -> list:
    """[{file, rid, reserve, cost, cost_source, generation_id}] for every receipt flagged `cost_unreported_r28`."""
    out = []
    for path in record_files(run_dir):
        recs = scan_records(path)
        reserve = {r.get("rid"): r.get("reserve") for r in recs if r.get("j") == "req"}
        for r in recs:
            if r.get("j") != "recv" or r.get(FLAG) is not True:
                continue
            meta = r.get("meta") if isinstance(r.get("meta"), dict) else {}
            out.append(dict(file=os.path.relpath(path, run_dir), rid=r.get("rid"), reserve=reserve.get(r.get("rid")),
                            cost=r.get("cost"), cost_source=r.get("cost_source"),
                            generation_id=meta.get("generation_id")))
    return out


def fetch_charge(gen_id, key: Optional[str], get: Optional[Callable] = None, *, sleep: Callable = time.sleep,
                 backoff=MP.GEN_BACKOFF_S, timeout: float = 20) -> dict:
    """OpenRouter's charge for one generation: {'ok', 'attempts', 'http_status', 'charge', 'charge_field', 'fields'}
    or {'ok': False, ..., 'error'}. Retries as `manifest_preflight.generation_stats` does (404, 429, 5xx, transport
    error, unreadable body); 400/401/403 are not retried."""
    if not isinstance(gen_id, str) or not MP._GEN_ID.match(gen_id):
        return {"ok": False, "attempts": 0, "http_status": None, "error": "no usable generation_id"}
    get = get or MP.curl_get
    url = f"{MP.GEN_URL}?id={urllib.parse.quote(gen_id, safe='')}"
    res: dict = {"ok": False, "attempts": 0, "http_status": None}
    for i in range(1 + len(backoff)):
        if i:
            sleep(backoff[i - 1])
        res["attempts"] += 1
        try:
            status, body = get(url, key, timeout)
        except Exception as exc:                             # noqa: BLE001  (a transport error is retried)
            res.update(http_status=None, error=MP._scrub(f"{type(exc).__name__}: {exc}", key))
            continue
        res["http_status"] = status if isinstance(status, int) else None
        try:
            data = json.loads(body.decode("utf-8") if isinstance(body, (bytes, bytearray)) else body)["data"]
            if not isinstance(data, dict):
                raise ValueError
        except Exception:                                    # noqa: BLE001
            data = None
        if status == 200 and data is not None:
            field = next((f for f in CHARGE_FIELDS if _finite(data.get(f))), None)
            if field is None:
                res["error"] = "HTTP 200: no charge field (total_cost, usage)"
                return res
            res.pop("error", None)
            res.update(ok=True, charge=float(data[field]), charge_field=field,
                       fields={k: data[k] for k in ID_FIELDS if isinstance(data.get(k), (str, int, float))})
            return res
        res["error"] = f"HTTP {status}: " + ("no stats yet" if data is None else "not 200")
        if status in (400, 401, 403):
            break
    return res


def _finite(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def classify(item: dict, got: dict) -> str:
    """ok, excess or unreconciled; a missing, non-finite or boolean charge or reservation is unreconciled (fail
    closed)."""
    if not got.get("ok") or not _finite(got.get("charge")) or not _finite(item.get("reserve")):
        return "unreconciled"
    return "excess" if got["charge"] > item["reserve"] + EPS else "ok"


def reconcile(items: list, key: Optional[str], *, get: Optional[Callable] = None, sleep: Callable = time.sleep) -> dict:
    rows = []
    for it in items:
        got = fetch_charge(it["generation_id"], key, get, sleep=sleep)
        rows.append(dict(it, verdict=classify(it, got), lookup=got))
    counts = {v: sum(r["verdict"] == v for r in rows) for v in ("ok", "excess", "unreconciled")}
    excess = sum(r["lookup"]["charge"] - r["reserve"] for r in rows if r["verdict"] == "excess")
    return dict(flagged=len(rows), counts=counts, excess_usd=round(excess, 9), receipts=rows)


def markdown(report: dict) -> str:
    c = report["counts"]
    lines = [f"# R28 reconciliation: {report['run_dir']}", "",
             f"- Flagged receipts: {report['flagged']}; ok {c['ok']}, excess {c['excess']}, "
             f"unreconciled {c['unreconciled']}; total above reservations ${report['excess_usd']:.6f}.",
             f"- Fetched {report['fetched_at']}. Every `excess` or `unreconciled` receipt must be resolved, with "
             "its reason, before results are reported (B3 item 4).", "",
             "Signed off by Jim: ____________________  date: __________", ""]
    bad = [r for r in report["receipts"] if r["verdict"] != "ok"]
    if bad:
        lines += ["| File | rid | Reservation | OpenRouter charge | Verdict | Note |", "|---|---|---|---|---|---|"]
        for r in bad:
            lk = r["lookup"]
            lines.append(f"| {r['file']} | {r['rid']} | {r['reserve']} | {lk.get('charge', '')} | {r['verdict']} | "
                         f"{lk.get('error', '')} |")
    return "\n".join(lines) + "\n"


def main(argv=None, *, get: Optional[Callable] = None, sleep: Callable = time.sleep) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("run_dir")
    ap.add_argument("--out", required=True, help="the JSON report to write (must not exist); a .md sits beside it")
    ap.add_argument("--env-file", default=str(REPO / ".env"))
    a = ap.parse_args(argv)
    run_dir = pathlib.Path(a.run_dir)
    out = pathlib.Path(a.out)
    md = out.with_suffix(".md")
    if not run_dir.is_dir():
        print(f"ABORT: {MP._scrub(str(run_dir), None)} is not a directory (no key read)")
        return 2
    if out.suffix != ".json":
        print("ABORT: --out must name a .json file (no key read)")
        return 2
    if out.resolve().parent == run_dir.resolve() or run_dir.resolve() in out.resolve().parents:
        print("ABORT: --out must lie outside the run directory, which is read only (no key read)")
        return 2
    for p in (out, md):
        if p.exists():
            print(f"ABORT: {p.name} exists; a report is never overwritten (no key read)")
            return 2
    try:
        items = flagged_receipts(run_dir)
    except (JournalCorrupt, OSError) as exc:
        print(f"ABORT: a call record is unreadable or corrupt ({MP._scrub(exc, None)}); no key read")
        return 2
    print(f"reconcile-r28: {len(record_files(run_dir))} call record(s); {len(items)} flagged receipt(s)")
    if items:
        refusal = MP._check_env_file(a.env_file)
        if refusal:
            print(refusal)
            return 2
        key = MP.read_env_key(pathlib.Path(a.env_file))
        report = reconcile(items, key, get=get, sleep=sleep)
    else:
        key = None
        report = dict(flagged=0, counts=dict(ok=0, excess=0, unreconciled=0), excess_usd=0.0, receipts=[])
    report.update(run_dir=str(run_dir.resolve()), fetched_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    report = MP._deep_scrub(report, key, None)            # every journal-derived string: key, home, repo, host
    del key
    with open(out, "x") as f:                             # exclusive: never overwrites, even in a race
        f.write(json.dumps(report, indent=1, sort_keys=True) + "\n")
    with open(md, "x") as f:
        f.write(markdown(report))
    c = report["counts"]
    print(f"  ok {c['ok']}, excess {c['excess']}, unreconciled {c['unreconciled']}; report {out.name}, {md.name}")
    return 0 if c["excess"] == 0 and c["unreconciled"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
