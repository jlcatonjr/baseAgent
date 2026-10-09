"""Capped diagnostic probe of one manifest model via OpenRouter (MODEL env var; EXTRA_PROFILE env JSON merged into the profile), production-identical request body (ChatBackend.from_profile
on the harness-a12-v5 manifest profile and frozen snapshot), ONE attempt per call (no retries), recording per call:
start time, latency, HTTP status, API error code/message (scrubbed), served provider. Key read in-process from the
repo-root .env (never exported, never printed). Hard caps: total calls and a USD worst-case cap.

usage: python -I probe_gemma.py <repo_root> <out.jsonl> <phase_label> <endpoint> <n_calls> <concurrency> [prompt...]
"""
import concurrent.futures as cf, json, os, pathlib, sys, threading, time

REPO, OUT, LABEL, ENDPOINT = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3], sys.argv[4]
N, CONC = int(sys.argv[5]), int(sys.argv[6])
DELAY = float(sys.argv[7]) if len(sys.argv) > 7 else 0.0   # seconds slept after each call (pacing)
sys.path.insert(0, str(REPO))
from augment.backends import openrouter as OR  # noqa: E402

MAX_CALLS_TOTAL = 700          # across all phases (ledger file in the out dir)
WORST_USD_PER_CALL = 0.0006    # ~1,500 prompt tokens x $0.293/M + 8 x $2.253/M (cloudflare), with margin
CAP_USD = 0.10
assert CONC <= 4 and N <= 200

def read_key():
    for line in (REPO / ".env").read_text().splitlines():
        k, _, v = line.partition("=")
        if k.strip() in ("OPENROUTER_API_KEY", "openrouter_API_KEY"):
            return v.strip().strip('"').strip("'")
    raise SystemExit("no key")

KEY = read_key()
count_file = OUT.parent / "calls_total_phase2.txt"
total = int(count_file.read_text()) if count_file.exists() else 0
if total + N > MAX_CALLS_TOTAL or (total + N) * WORST_USD_PER_CALL > CAP_USD:
    raise SystemExit(f"cap: {total} done + {N} > limits")
count_file.write_text(str(total + N))

man = json.loads((REPO / "experiments/harness/llm_uniformity.json").read_text())
MODEL = os.environ["MODEL"]
entry = next(m for m in man["models"] if m["model"] == MODEL and m["condition"] == "core")
profile = dict(entry["profile"]); profile["provider"] = ENDPOINT
profile.update(json.loads(os.environ.get("EXTRA_PROFILE", "{}")))
snap = json.loads((REPO / "augment/backends/snapshots" / entry["snapshot"]["file"]).read_text())
prompts = sorted((REPO / "Projects/AgenticCapital/experiment1/sim/golden").glob("*.txt"))
prompts = [p.read_text() for p in prompts]

lock = threading.Lock()
local = threading.local()

def transport(url, body, headers, key, timeout):
    t0 = time.time()
    try:
        status, out = OR.curl_transport(url, body, headers, key, timeout)
    except Exception as exc:
        local.rec = {"status": None, "transport_error": OR.scrub(str(exc), KEY)[:200], "lat_ms": round(1000*(time.time()-t0))}
        raise
    rec = {"status": status, "lat_ms": round(1000*(time.time()-t0))}
    try:
        d = json.loads(out)
        e = d.get("error")
        if e is not None:
            rec["err_code"] = e.get("code") if isinstance(e, dict) else None
            rec["err_msg"] = OR.scrub(str(e.get("message") if isinstance(e, dict) else e), KEY)[:240]
            meta = e.get("metadata") if isinstance(e, dict) else None
            if isinstance(meta, dict):
                rec["err_provider"] = meta.get("provider_name")
                raw = meta.get("raw")
                if raw is not None:
                    rec["err_raw"] = OR.scrub(str(raw), KEY)[:240]
        else:
            rec["provider"] = d.get("provider")
    except Exception:
        rec["nonjson"] = True
    local.rec = rec
    return status, out

be = OR.ChatBackend.from_profile(profile, key=KEY, transport=transport, endpoint_snapshot=snap)
run_seed = int(time.strftime("%Y%m%d")) * 100 + abs(hash(LABEL)) % 100
be.bind_run(run_seed)

def one(i):
    local.rec = {}
    t = time.time()
    ok, exc_s = True, None
    try:
        with be.call_identity(f"probe-{LABEL}", 0, i):
            be.answer(prompts[i % len(prompts)])
    except Exception as exc:
        ok, exc_s = False, type(exc).__name__
    rec = {"label": LABEL, "endpoint": ENDPOINT, "conc": CONC, "i": i, "t": round(t, 3),
           "utc": time.strftime("%H:%M:%S", time.gmtime(t)), "ok": ok, "exc": exc_s, **local.rec}
    rec["delay_s"] = DELAY
    with lock, OUT.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    if DELAY:
        time.sleep(DELAY)
    return rec

with cf.ThreadPoolExecutor(max_workers=CONC) as ex:
    recs = list(ex.map(one, range(N)))
fails = [r for r in recs if not r["ok"]]
print(f"{LABEL} {ENDPOINT} conc={CONC}: {len(fails)}/{N} failed; statuses={sorted({str(r.get('status')) for r in fails})}")
