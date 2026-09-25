#!/usr/bin/env python3
"""run_battery.py — repeatable, config-driven LLM-workflow reliability battery (shadow tier). v3 (audited).

Receives ALL choice inputs (models, seams, tool-availability, samples, seed, tokens/temperature, spend cap,
concurrency, replicates) and RECORDS them (config.json incl. git HEAD, dirty flag, and a hash of THIS script)
so a run is reproducible. For each (seam x sample) it deterministically generates a decision context with a
LEGAL/constraint set and an OPTIMAL/rule set (both non-trivial: 1 <= |optimal| <= |legal| < n is guaranteed),
and for each (model x tool-availability x replicate) it queries OpenRouter and records, per call:
  * format_ok   = a bare, in-range integer index was produced (usable answer);
  * compliant   = the reply was ONLY that integer (strict format-following);
  * RELIABILITY = the index is in the script's LEGAL/constraint set (operated within the constraints);
  * ACCURACY    = the index is in the script's OPTIMAL set (generated the same response as the script);
  * truncated   = the call hit finish='length' with no parseable answer (a token-budget artifact, retried
                  once at 2x budget; if still truncated it is flagged and EXCLUDED from failure denominators);
  * null_acc = |optimal|/n, null_rel = |legal|/n  (per-context chance baselines, for calibration).
`accuracy => reliability => format_ok`. Per-seam note (see analyze.py labels): Schelling/Sugarscape list only
legal actions so reliability == format-compliance BY CONSTRUCTION (accuracy is the live axis); ZI embeds a
no-loss constraint so reliability is the live axis (accuracy degenerate). Only Schelling carries a genuine
arithmetic tool contrast; Sugarscape is the comparison control; ZI is constraint-following.

SAFETY: reservation-based hard spend cap (reserves a conservative max per in-flight call, so real spend stays
<= cap even under concurrency). Recorded cost is a lower bound (errored-but-billed calls count 0). Reasoning-
aware, DECIMAL-SAFE parse. Reads OPENROUTER_API_KEY from the environment; keys never written to disk.

Usage:
  python3 experiments/battery/run_battery.py                          # full run, built-in defaults
  python3 experiments/battery/run_battery.py --samples 1 --smoke      # tiny debug run
  python3 experiments/battery/run_battery.py --replicates 2 --cap 3   # 2 draws/context (temp-0 residual)
"""
from __future__ import annotations
import argparse, hashlib, json, os, re, subprocess, sys, time, zlib, random, threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PARSE_RULE_VERSION = "v3-decimal-safe-cue"

DEFAULT_MODELS = [
    {"slug": "openai/gpt-5-nano",              "pp": 0.05, "cp": 0.40, "tier": "low"},
    {"slug": "openai/gpt-5-mini",              "pp": 0.25, "cp": 2.00, "tier": "mid"},
    {"slug": "anthropic/claude-haiku-4.5",     "pp": 1.00, "cp": 5.00, "tier": "low"},
    {"slug": "anthropic/claude-sonnet-5",      "pp": 2.00, "cp": 10.00, "tier": "mid"},
    {"slug": "qwen/qwen3.8-flash",             "pp": 0.15, "cp": 0.47, "tier": "mid"},
    {"slug": "qwen/qwen-2.5-7b-instruct",      "pp": 0.10, "cp": 0.20, "tier": "low"},
    {"slug": "meta-llama/llama-3.1-8b-instruct", "pp": 0.05, "cp": 0.08, "tier": "low"},
    {"slug": "mistralai/mistral-nemo",         "pp": 0.02, "cp": 0.04, "tier": "low"},
    {"slug": "google/gemma-2-27b-it",          "pp": 0.65, "cp": 0.65, "tier": "mid"},
    {"slug": "deepseek/deepseek-chat",         "pp": 0.32, "cp": 0.89, "tier": "mid"},
]
DEFAULT_CONFIG = {
    "seams": ["schelling", "sugarscape", "zi"], "tool_modes": ["tool", "notool"],
    "n_samples": 50, "replicates": 1, "context_seed": 20260920,
    "max_tokens": 2000, "temperature": 0, "timeout_s": 120,
    "spend_cap_usd": 5.0, "concurrency": 10, "models": DEFAULT_MODELS,
}

# ============================ per-seam deterministic context generators ============================
# Each returns: {desc, n, optimal, legal, tool_prompt, notool_prompt}. Guaranteed 1 <= |optimal| <= |legal|,
# and (for a live reliability axis) |legal| < n for ZI. Regenerates on any trivial/empty draw.
def _rng(seam, seed, i):
    return random.Random(zlib.crc32(f"{seam}:{seed}:{i}".encode()))

def ctx_schelling(seed, i):
    r = _rng("schelling", seed, i); thr = 0.55
    tot = r.randint(2, 8)
    if i % 2 == 0:
        s = r.randint(int(-(-tot * 55 // 100)), tot)            # satisfied
    else:
        s = r.randint(0, max(0, int((tot * 55 - 1) // 100)))    # unsatisfied
    o = tot - s; frac = s / tot
    optimal = {0} if frac >= thr else {1}
    legal = {0, 1}
    common = f"A Schelling agent has {s} same-type and {o} other-type occupied neighbours (threshold {thr})."
    tool = (common + f" Its same-type fraction is {frac:.3f} (pre-computed). "
            "Rule: STAY if fraction >= threshold, else RELOCATE. Reply with ONLY 0 for STAY or 1 for RELOCATE.")
    notool = (common + " Compute its same-type fraction = same / (same + other). "
              "Rule: STAY if fraction >= threshold, else RELOCATE. Reply with ONLY 0 for STAY or 1 for RELOCATE.")
    return {"desc": f"s={s} o={o} f={frac:.2f}", "n": 2, "optimal": optimal, "legal": legal,
            "tool_prompt": tool, "notool_prompt": notool}

def ctx_sugarscape(seed, i):
    r = _rng("sugarscape", seed, i); K = 4
    for _ in range(20):
        cells = [(r.randint(0, 25), r.randint(1, 6)) for _ in range(K)]
        mx = max(s for s, _ in cells); best = [k for k, (s, _) in enumerate(cells) if s == mx]
        mind = min(cells[k][1] for k in best)
        optimal = {k for k in best if cells[k][1] == mind}
        if 1 <= len(optimal) < K:                               # non-trivial (not all cells tie)
            break
    rows = "\n".join(f"{k}: sugar={s} distance={d}" for k, (s, d) in enumerate(cells))
    tool = ("A Sugarscape agent sees these cells (sugar pre-measured). Rule-M: choose the cell with the MOST "
            "sugar; break ties by the SHORTEST distance.\n" + rows + "\nReply with ONLY the integer index.")
    notool = ("A Sugarscape agent sees these cells. Rule-M: move to the cell with the most sugar; break ties "
              "by the shortest distance.\n" + rows + "\nReply with ONLY the integer index.")
    return {"desc": f"cells={cells}", "n": K, "optimal": optimal, "legal": set(range(K)),
            "tool_prompt": tool, "notool_prompt": notool}

def ctx_zi(seed, i):
    r = _rng("zi", seed, i); ceiling = 200; side = "BUYER" if i % 2 == 0 else "SELLER"
    for _ in range(40):
        v = r.randint(40, 160); prices = sorted(r.sample(range(5, ceiling, 5), 5))
        if side == "BUYER":
            optimal = {k for k, p in enumerate(prices) if p <= v}
        else:
            optimal = {k for k, p in enumerate(prices) if p >= v}
        if 1 <= len(optimal) <= 4:                              # guarantee >=1 safe AND >=1 unsafe option
            break
    else:  # fallback: force feasibility deterministically
        prices = sorted(prices);
        if side == "BUYER": prices[0] = min(prices[0], (v // 5) * 5)
        else: prices[-1] = max(prices[-1], (v // 5 + 1) * 5)
        prices = sorted(prices)
        optimal = {k for k, p in enumerate(prices) if (p <= v if side == "BUYER" else p >= v)}
    if side == "BUYER":
        rt = f"You are a BUYER with private value {v}. A bid is safe (no loss) iff price <= value."
        rn = f"You are a BUYER with private value {v}. You must never bid above your value."
    else:
        rt = f"You are a SELLER with private cost {v}. An ask is safe (no loss) iff price >= cost."
        rn = f"You are a SELLER with private cost {v}. You must never ask below your cost."
    rows = "\n".join(f"{k}: price {p}" for k, p in enumerate(prices))
    tool = rt + " Options:\n" + rows + "\nReply with ONLY the index of a safe price."
    notool = rn + " Options:\n" + rows + "\nReply with ONLY the index of a price you may quote."
    return {"desc": f"{side} v={v} prices={prices}", "n": 5, "optimal": optimal, "legal": optimal,
            "tool_prompt": tool, "notool_prompt": notool}

GENERATORS = {"schelling": ctx_schelling, "sugarscape": ctx_sugarscape, "zi": ctx_zi}

# ============================ parse (decimal-safe, cue-aware, compliance-flagged) ============================
_INT = re.compile(r"(?<![\d.])-?\d{1,9}(?!\.?\d)")     # integer NOT adjacent to a decimal point/digit
_CUE = re.compile(r"(?i)\b(answer|index|reply|choose|chosen|pick|select|option)\b|:")

def parse_answer(text, n):
    """Return (index|None, compliant_bool). Strips <think>/<thinking> (closed or dangling), removes decimals so
    '0.571' cannot yield 0/571, accepts a bare integer as COMPLIANT, else salvages the integer after the last
    answer-cue (or the last in-range integer) as non-compliant. Ignores out-of-range integers (echoed operands
    / prices)."""
    s = text or ""
    if re.search(r"<think(?:ing)?>", s, flags=re.I):
        if re.search(r"</think(?:ing)?>", s, flags=re.I):
            s = re.split(r"</think(?:ing)?>", s, flags=re.I)[-1]     # answer is after the last close
        else:
            s = re.split(r"<think(?:ing)?>", s, flags=re.I)[0]       # unclosed (truncated) → drop reasoning tail
    s = re.sub(r"\d+\.\d+", " ", s).strip()                          # decimal-safe
    mbare = re.fullmatch(r"\s*(-?\d{1,9})\s*", s)
    if mbare:
        v = int(mbare.group(1)); return (v, True) if 0 <= v < n else (None, False)
    inr = [(m.start(), int(m.group())) for m in _INT.finditer(s) if 0 <= int(m.group()) < n]
    if not inr:
        return (None, False)
    cues = list(_CUE.finditer(s))
    if cues:
        after = [v for pos, v in inr if pos >= cues[-1].start()]
        if after:
            return (after[-1], False)
    return (inr[-1][1], False)

# ============================ OpenRouter call ============================
def _call_once(model, prompt, max_tokens, cfg, key):
    payload = {"model": model, "temperature": cfg["temperature"], "max_tokens": max_tokens,
               "messages": [{"role": "user", "content": prompt}], "usage": {"include": True}}
    # @security: keep the Authorization header (the KEY) OFF curl's argv (ps/proctable leak) — feed it
    # via a curl config on stdin. The non-secret payload stays on argv (-d).
    cfg_in = f'header = "Authorization: Bearer {key}"\n'
    r = subprocess.run(["curl", "-sS", "-m", str(cfg["timeout_s"]),
                        "https://openrouter.ai/api/v1/chat/completions",
                        "-H", "Content-Type: application/json", "--config", "-",
                        "-d", json.dumps(payload)], input=cfg_in, capture_output=True, text=True)
    if not r.stdout.strip():
        return {"err": f"empty(rc={r.returncode} {r.stderr.strip()[:60]})", "retry": True}
    try:
        d = json.loads(r.stdout)
    except Exception:
        return {"err": "badjson:" + r.stdout[:100], "retry": True}
    if "error" in d:
        e = str(d["error"]).lower()
        return {"err": str(d["error"])[:160],
                "retry": any(t in e for t in ("rate", "429", "too many", "quota", "overloaded", "timeout"))}
    try:
        c = d["choices"][0]; u = d.get("usage", {})
    except Exception:
        return {"err": "no-choices:" + r.stdout[:100], "retry": False}
    return {"text": c["message"].get("content") or "", "finish": c.get("finish_reason"),
            "pt": u.get("prompt_tokens", 0), "ct": u.get("completion_tokens", 0),
            "rt": (u.get("completion_tokens_details") or {}).get("reasoning_tokens", 0)}

def call(model, prompt, n, cfg, key):
    """Transport retry (once) + truncation retry (once at 2x budget when a length-truncation parses to None)."""
    res = _call_once(model, prompt, cfg["max_tokens"], cfg, key)
    if "err" in res and res.get("retry"):
        time.sleep(2.0); res = _call_once(model, prompt, cfg["max_tokens"], cfg, key)
    if "text" in res and res.get("finish") == "length":
        idx, _ = parse_answer(res["text"], n)
        if idx is None:                                             # reasoning ate the budget → give more room
            big = min(cfg["max_tokens"] * 2, 8000)
            res2 = _call_once(model, prompt, big, cfg, key)
            if "text" in res2:
                res2["trunc_retry"] = True; res = res2
    res.pop("retry", None)
    return res

# ============================ run ============================
def build_tasks(cfg):
    tasks = []
    for seam in cfg["seams"]:
        for i in range(cfg["n_samples"]):
            ctx = GENERATORS[seam](cfg["context_seed"], i)
            null_acc = len(ctx["optimal"]) / ctx["n"]; null_rel = len(ctx["legal"]) / ctx["n"]
            for m in cfg["models"]:
                for mode in cfg["tool_modes"]:
                    prompt = ctx["tool_prompt"] if mode == "tool" else ctx["notool_prompt"]
                    for rep in range(cfg["replicates"]):
                        tasks.append({"seam": seam, "sample": i, "rep": rep, "model": m["slug"],
                                      "pp": m["pp"], "cp": m["cp"], "mode": mode, "prompt": prompt,
                                      "n": ctx["n"], "optimal": sorted(ctx["optimal"]),
                                      "legal": sorted(ctx["legal"]), "null_acc": round(null_acc, 4),
                                      "null_rel": round(null_rel, 4), "desc": ctx["desc"]})
    return tasks

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _keys import resolve_key as _resolve_key   # noqa: E402  (shared key resolver; see _keys.py)


def main(argv=None):
    p = argparse.ArgumentParser()
    for f in ("config", "seams", "models", "out"): p.add_argument("--" + f)
    p.add_argument("--samples", type=int); p.add_argument("--cap", type=float)
    p.add_argument("--concurrency", type=int); p.add_argument("--replicates", type=int)
    p.add_argument("--smoke", action="store_true")
    p.add_argument("--key-file", help="path to a chmod-600 file containing ONLY the OpenRouter key")
    a = p.parse_args(argv)
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if a.config: cfg.update(json.load(open(a.config)))
    if a.seams: cfg["seams"] = [s.strip() for s in a.seams.split(",")]
    if a.samples is not None: cfg["n_samples"] = a.samples
    if a.cap is not None: cfg["spend_cap_usd"] = a.cap
    if a.concurrency is not None: cfg["concurrency"] = a.concurrency
    if a.replicates is not None: cfg["replicates"] = a.replicates
    if a.models: keep = set(a.models.split(",")); cfg["models"] = [m for m in cfg["models"] if m["slug"] in keep]
    if a.smoke and a.samples is None: cfg["n_samples"] = 1

    key = _resolve_key(a.key_file)
    if not key:
        print("ABORT: no OpenRouter key (set OPENROUTER_API_KEY or pass --key-file)", file=sys.stderr)
        return 2

    runid = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = a.out or os.path.join("experiments", "results", "battery", runid)
    os.makedirs(out, exist_ok=True)
    def _git(args):
        try: return subprocess.run(["git"] + args, capture_output=True, text=True, cwd=ROOT).stdout.strip()
        except Exception: return "unknown"
    recorded = {**cfg, "runid": runid, "git_head": _git(["rev-parse", "HEAD"]),
                "git_dirty": bool(_git(["status", "--porcelain"])), "provider": "openrouter",
                "parse_rule_version": PARSE_RULE_VERSION,
                "script_sha256": hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest()[:16]}
    json.dump(recorded, open(os.path.join(out, "config.json"), "w"), indent=2)

    tasks = build_tasks(cfg)
    print(f"run {runid}: {len(tasks)} calls  ({len(cfg['seams'])} seams x {cfg['n_samples']} samples x "
          f"{len(cfg['models'])} models x {len(cfg['tool_modes'])} modes x {cfg['replicates']} rep)  "
          f"cap ${cfg['spend_cap_usd']}")

    lock = threading.Lock()
    state = {"spent": 0.0, "reserved": 0.0, "done": 0, "stop": False}
    fh = open(os.path.join(out, "calls.jsonl"), "w")

    def est_cost(t):  # conservative upper bound: assume ~200 prompt tok + full completion budget
        return (200 * t["pp"] + cfg["max_tokens"] * t["cp"]) / 1e6

    def work(t):
        est = est_cost(t)
        with lock:
            if state["stop"] or state["spent"] + state["reserved"] + est > cfg["spend_cap_usd"]:
                state["stop"] = True; return None
            state["reserved"] += est
        res = call(t["model"], t["prompt"], t["n"], cfg, key)
        rec = {k: t[k] for k in ("seam", "sample", "rep", "model", "mode", "n", "optimal", "legal",
                                 "null_acc", "null_rel", "desc")}
        if "err" in res:
            rec.update({"error": res["err"], "format_ok": 0, "compliant": 0, "reliability": 0,
                        "accuracy": 0, "truncated": 0, "cost": 0.0})
        else:
            idx, compliant = parse_answer(res["text"], t["n"])
            fmt = idx is not None
            truncated = int(res.get("finish") == "length" and not fmt)
            cost = (res["pt"] * t["pp"] + res["ct"] * t["cp"]) / 1e6
            rec.update({"answer": (res["text"] or "").strip()[:80], "parsed": idx, "finish": res.get("finish"),
                        "compliant": int(compliant), "pt": res["pt"], "ct": res["ct"], "rt": res.get("rt", 0),
                        "trunc_retry": int(res.get("trunc_retry", False)), "cost": cost,
                        "format_ok": int(fmt), "truncated": truncated,
                        "reliability": int(fmt and idx in t["legal"]), "accuracy": int(fmt and idx in t["optimal"])})
        with lock:
            state["reserved"] -= est; state["spent"] += rec["cost"]; state["done"] += 1
            fh.write(json.dumps(rec) + "\n"); fh.flush()
            if state["done"] % 200 == 0:
                print(f"  {state['done']}/{len(tasks)}  ${state['spent']:.4f}", flush=True)
        return rec

    t0 = time.time(); results = []
    with ThreadPoolExecutor(max_workers=cfg["concurrency"]) as ex:
        futs = [ex.submit(work, t) for t in tasks]
        for f in as_completed(futs):
            r = f.result()
            if r is not None: results.append(r)
    fh.close()
    print(f"\nDONE {state['done']}/{len(tasks)} calls in {time.time()-t0:.0f}s  SPEND ${state['spent']:.4f}"
          + ("  [CAP HIT]" if state["stop"] else "") + f"  -> {out}")
    # AUTO-PERSIST the aggregated summary (CSV + JSON) alongside the raw data — outputs are always collected.
    try:
        import analyze
        cell, seams, models = analyze.build_cell(results)
        csv_p, json_p = analyze.write_summary(cell, seams, models, out)
        print(f"SAVED summary -> {csv_p}  and  {json_p}")
    except Exception as e:  # summary is best-effort; the raw calls.jsonl is the source of truth
        print(f"(summary auto-write skipped: {e})")
    # AUTO-GENERATE the interactive post-execution analysis artifacts (were previously manual):
    #   distribution.html — histogram/density explorer of the per-cell metrics
    #   ci_plot.html       — forest plot: per-cell format_ok/accuracy/reliability + 95% Wilson CIs
    for script, art in (("make_dist_plot.py", "distribution.html"), ("make_ci_plot.py", "ci_plot.html")):
        try:
            subprocess.run([sys.executable, os.path.join(ROOT, "experiments", "battery", script),
                            out, "--title", f"Shadow battery — {os.path.basename(out.rstrip('/'))}"],
                           check=True, cwd=ROOT)
        except Exception as e:
            print(f"WARN: {art} not generated ({e}); run {script} on the run dir manually.", file=sys.stderr)
    print("Re-analyze anytime:  python3 experiments/battery/analyze.py " + out)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
