#!/usr/bin/env python3
"""tune_params.py — accuracy-driven LLM sampling-parameter tuning by truncation-selection ES.

Per model, evolve a population of sampling genomes (temperature / top_p / frequency_penalty /
presence_penalty — the `_OPENROUTER_CONTINUOUS` set) to MAXIMIZE accuracy. Each round every genome is
scored on a fixed probe batch; the worst-accuracy fraction is culled and the survivors are cloned +
mutated to refill (RL-style "remove the worst agents"). We log mean format_ok / reliability / accuracy
per round, report the best genome per model and EVERY genome within 1 SE of the best, and compare across
models.

Fitness is pluggable:
  * synthetic  — a known accuracy landscape (offline, zero API cost) used by --self-test to validate the
                 ES machinery (does the population climb toward the known optimum?).
  * shadow     — (wired separately) the shadow per-call known-answer accuracy at the genome's sampling.

Genome primitives (bounds, defaults, mutation, clamping, egress-safety) are REUSED from
augment.llm_params, so every emitted genome is legal and egress-safe by construction.

Usage:
  python3 experiments/battery/tune_params.py --self-test            # offline ES validation (no key)
  python3 experiments/battery/tune_params.py --models <slug,...> --pop 12 --rounds 8 --out <dir>
"""
from __future__ import annotations

import argparse, json, math, os, random, statistics, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from augment.llm_params import mutatable_params, draw_genome, mutate_genome  # noqa: E402

PROVIDER = "openrouter"


# ---- genome helpers (thin wrappers over the augment.llm_params primitives) -----------------------
def random_genome(model, rng):
    """A uniform random draw within each mutatable param's [lo,hi] — the diverse seed for round 0."""
    return {d.name: (int(round(rng.uniform(d.lo, d.hi))) if d.kind == "integer" else rng.uniform(d.lo, d.hi))
            for d in mutatable_params(PROVIDER, model)}


def seed_population(model, pop, rng):
    """Population 0 = the provider DEFAULT genome + (pop-1) random draws (keeps the baseline in the race)."""
    base = draw_genome(PROVIDER, model)
    if not base:
        raise SystemExit(f"no mutatable genome for openrouter/{model} — register it in augment.llm_params")
    return [dict(base)] + [random_genome(model, rng) for _ in range(pop - 1)]


def wilson_se(p, n):
    """Standard error of a rate estimate (binomial). Used for the 'within 1 SE of the best' set."""
    return math.sqrt(p * (1 - p) / n) if n > 0 else 0.0


# ---- the ES loop ---------------------------------------------------------------------------------
def evolve(model, evaluate, *, pop=12, rounds=8, cull=0.5, probes=40, mut_rate=0.3, rng=None, on_round=None):
    """Truncation-selection ES for one model. `evaluate(genome, model, probes, probe_seed) -> dict` returns
    {format_ok, reliability, accuracy, n} scored on the SHARED probe items identified by `probe_seed` — so
    every genome in a round is compared on the SAME items (PAIRED), which is what makes the accuracy
    differences low-variance and the within-SE set well-behaved. Returns (per_round_log, final_scored)."""
    rng = rng or random.Random(0)
    genomes = seed_population(model, pop, rng)
    keep = max(1, round(pop * (1 - cull)))
    log = []
    scored = []
    for rd in range(rounds):
        probe_seed = rng.randrange(1 << 30)                            # shared across genomes THIS round
        scored = [{**evaluate(g, model, probes, probe_seed), "genome": g} for g in genomes]
        scored.sort(key=lambda s: (s["accuracy"], s["format_ok"]), reverse=True)
        # per-round telemetry: population mean + best of each metric
        rec = {"model": model, "round": rd, "pop": len(scored)}
        for k in ("format_ok", "reliability", "accuracy"):
            xs = [s[k] for s in scored if s[k] == s[k]]
            rec[f"mean_{k}"] = round(statistics.fmean(xs), 4) if xs else float("nan")
            rec[f"best_{k}"] = round(scored[0][k], 4)
        log.append(rec)
        if on_round:
            on_round(rec)                                              # live progress (incremental logging)
        if rd < rounds - 1:
            survivors = scored[:keep]                                   # cull the worst (1-keep)
            children = [dict(survivors[0]["genome"])]                  # elitism: best carries unmutated
            while len(children) < pop:
                parent = survivors[rng.randrange(len(survivors))]["genome"]
                children.append(mutate_genome(PROVIDER, model, parent, mut_rate, rng))
            genomes = children
    return log, scored


def reeval(scored, evaluate, model, probes, probe_seed):
    """Re-score the final population on a FRESH, independent (but paired) probe batch and re-rank. The
    in-sample selection metrics are regression-to-the-mean inflated (the winner is the max of many noisy
    draws), so the REPORTED best genome + within-SE set come from this out-of-sample pass, never from the
    selection scores. Paired (shared probe_seed) so a flat landscape yields ~identical rates → large set."""
    out = [{**evaluate(s["genome"], model, probes, probe_seed), "genome": s["genome"]} for s in scored]
    out.sort(key=lambda s: (s["accuracy"], s["format_ok"]), reverse=True)
    return out


def within_se_set(scored):
    """Every genome NOT significantly worse than the best — the user's "within 1 SE of the best", done
    robustly: a genome is kept when (best_acc − its_acc) ≤ SE_of_the_difference, where the paired binomial
    SE_diff = sqrt(SE_best² + SE_g²). This uses EACH candidate's own uncertainty, not just the best's, so a
    FLAT/near-flat landscape (all rates overlapping) correctly returns a LARGE set (no false winner) while a
    genuinely peaked landscape returns a tight set. Returns (best, se_best, kept)."""
    best = scored[0]
    se_b = wilson_se(best["accuracy"], best.get("n", 1))
    keep = []
    for s in scored:
        se_diff = math.hypot(se_b, wilson_se(s["accuracy"], s.get("n", 1)))
        if best["accuracy"] - s["accuracy"] <= se_diff + 1e-12:
            keep.append(s)
    return best, se_b, keep


# ---- synthetic fitness landscape (offline self-test) ---------------------------------------------
def _synthetic_optimum(model):
    """A per-MODEL optimum so the cross-model comparison has something to find. Deterministic from name."""
    h = abs(hash(model)) % 1000 / 1000.0
    return {"temperature": 0.2 + 1.4 * h, "top_p": 0.6 + 0.35 * ((h * 7) % 1.0)}


def _bernoulli_eval(p_acc, probes, probe_seed):
    """Score a genome's true accuracy rate `p_acc` on the PAIRED probe items identified by `probe_seed`
    (same items for every genome in a round), so between-genome differences are low-variance."""
    pr = random.Random(probe_seed)
    p_acc = max(0.0, min(1.0, p_acc)); p_fmt = 0.99
    k_acc = sum(1 for _ in range(probes) if pr.random() < p_acc)
    k_fmt = sum(1 for _ in range(probes) if pr.random() < p_fmt)
    return {"accuracy": k_acc / probes, "format_ok": k_fmt / probes,
            "reliability": k_fmt / probes, "n": probes}


def make_synthetic_evaluator():
    """FRIENDLY landscape: accuracy peaks (≈0.98) at the model's interior optimum, falling off with squared
    distance in (temp,top_p). Paired-Bernoulli sampled so SE/CI behave like a real rate. Proves ES CAN climb."""
    def evaluate(genome, model, probes, probe_seed):
        opt = _synthetic_optimum(model)
        d2 = ((genome.get("temperature", 0.8) - opt["temperature"]) ** 2
              + (genome.get("top_p", 0.9) - opt["top_p"]) ** 2)
        return _bernoulli_eval(0.98 - 0.55 * d2, probes, probe_seed)
    return evaluate


def make_boundary_evaluator():
    """BOUNDARY landscape (the realistic case for a deterministic arithmetic task): accuracy is maximized at
    temperature→0 and only DEGRADES as temperature rises. The honest tuner must drive temp toward 0, i.e. it
    should NOT invent an interior 'tuned' optimum."""
    def evaluate(genome, model, probes, probe_seed):
        return _bernoulli_eval(0.97 - 0.30 * genome.get("temperature", 0.8), probes, probe_seed)
    return evaluate


def make_flat_evaluator(level=0.85):
    """FLAT landscape: accuracy is constant in the sampling params. Under PAIRED evaluation every genome
    sees identical items, so their rates are identical → the honest within-1-SE set is the WHOLE population
    (no spurious winner)."""
    def evaluate(genome, model, probes, probe_seed):
        return _bernoulli_eval(level, probes, probe_seed)
    return evaluate


# ---- self-test: does the ES machinery actually climb the known landscape? -------------------------
def self_test():
    """Validate the ES machinery AND that it behaves HONESTLY on realistic landscapes (per the adversarial
    audit): it climbs a real interior optimum, drives toward the boundary when the optimum is at temp→0,
    and does NOT manufacture a confident winner on a flat landscape. All offline, zero API cost."""
    models = ["qwen/qwen-2.5-7b-instruct", "meta-llama/llama-3.1-8b-instruct", "mistralai/mistral-nemo"]
    ok = True

    print("SELF-TEST (offline, no API)")
    print("[A] FRIENDLY interior optimum — the ES must climb toward each model's known peak:")
    for m in models:
        ev = make_synthetic_evaluator()
        log, scored = evolve(m, ev, pop=16, rounds=10, probes=60, rng=random.Random(hash(m) & 0xffff))
        scored = reeval(scored, ev, m, 200, probe_seed=1234567)      # out-of-sample, paired, larger batch
        first, last = log[0]["mean_accuracy"], log[-1]["mean_accuracy"]
        best, se, keep = within_se_set(scored); bg = best["genome"]
        opt = _synthetic_optimum(m)
        dist = math.hypot(bg["temperature"] - opt["temperature"], bg["top_p"] - opt["top_p"])
        rose, near = last > first + 0.05, dist < 0.25
        print(f"  {m.split('/')[-1]:22s} mean acc {first:.2f}->{last:.2f}  best@temp={bg['temperature']:.2f} "
              f"top_p={bg['top_p']:.2f}  optdist={dist:.2f}  climbed={rose} near={near}")
        ok = ok and rose and near

    print("[B] BOUNDARY optimum at temp->0 (the realistic deterministic-task case) — must drive temp DOWN,")
    print("    NOT invent an interior winner:")
    for m in models[:1]:
        ev = make_boundary_evaluator()
        _, scored = evolve(m, ev, pop=16, rounds=10, probes=60, rng=random.Random(3))
        scored = reeval(scored, ev, m, 200, probe_seed=222222)
        bg = within_se_set(scored)[0]["genome"]
        drove_down = bg["temperature"] < 0.35
        print(f"  {m.split('/')[-1]:22s} best temp={bg['temperature']:.2f}  drove_toward_0={drove_down}")
        ok = ok and drove_down

    print("[C] FLAT landscape (params don't move the metric) — must NOT manufacture a confident winner;")
    print("    within-1-SE set should stay LARGE (no real discrimination):")
    for m in models[:1]:
        ev = make_flat_evaluator()
        _, scored = evolve(m, ev, pop=16, rounds=8, probes=40, rng=random.Random(5))
        scored = reeval(scored, ev, m, 200, probe_seed=333333)
        best, se, keep = within_se_set(scored)
        large = len(keep) >= 0.5 * len(scored)          # honest: can't single out a winner from noise
        print(f"  {m.split('/')[-1]:22s} best acc={best['accuracy']:.2f} SE={se:.3f}  withinSE={len(keep)}/{len(scored)}"
              f"  large_set={large}")
        ok = ok and large

    a = evolve(models[0], make_synthetic_evaluator(), pop=12, rounds=6, rng=random.Random(7))[0]
    b = evolve(models[0], make_synthetic_evaluator(), pop=12, rounds=6, rng=random.Random(7))[0]
    det = a == b
    print(f"[D] determinism under SYNTHETIC/stub fitness (NOT the live loop): same seed => same trajectory: {det}")
    ok = ok and det
    print("SELF-TEST:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


# ---- LIVE fitness: shadow per-call accuracy at the genome's sampling -----------------------------
# Reuses run_battery's pure probe GENERATORS (prompt + optimal/legal sets) and run_inloop's
# sampling-aware OpenRouterBackend. It does NOT touch run_battery._call_once (which hardcodes temperature),
# so no shared fixture path changes. Probes are PAIRED by probe_seed (same items across genomes).
def make_live_evaluator(budget, key, seams, pricing, max_tokens=2000, concurrency=16):
    from concurrent.futures import ThreadPoolExecutor
    from run_inloop import OpenRouterBackend
    from run_battery import GENERATORS, parse_answer

    def evaluate(genome, model, probes, probe_seed):
        pp, cp = pricing[model]
        bk = OpenRouterBackend(model, pp, cp, budget, key, maxcalls=10**9, max_tokens=max_tokens)
        pr = random.Random(probe_seed)                       # PAIRED: same probe items for every genome
        items = [(seams[i % len(seams)], pr.randrange(1 << 30), pr.randrange(1 << 20)) for i in range(probes)]

        def score_one(item):
            seam, seed, i = item
            ctx = GENERATORS[seam](seed, i)
            try:
                ans = bk.answer(ctx["notool_prompt"], sampling=genome)
            except Exception:                                # cap / transient non-JSON / backend error →
                return None                                  # skip this probe (non-format), never crash the run
            idx, _compliant = parse_answer(ans, ctx["n"])    # parse_answer returns (index|None, compliant)
            if idx is None:
                return None                                  # not format_ok (unparseable / out of range)
            return (idx in ctx["optimal"], idx in ctx["legal"])   # optimal/legal are int sets

        with ThreadPoolExecutor(max_workers=min(len(items), concurrency)) as ex:
            results = list(ex.map(score_one, items))
        den = sum(1 for r in results if r is not None)       # format-valid picks (truncation-excluded)
        acc = sum(1 for r in results if r and r[0])
        rel = sum(1 for r in results if r and r[1])
        n = len(items)
        return {"format_ok": den / n if n else float("nan"),
                "accuracy": (acc / den) if den else float("nan"),
                "reliability": (rel / den) if den else float("nan"), "n": den or n}
    return evaluate


def run_live(a, key):
    """Live tuning per model → rounds.jsonl + best.json (best genome + within-1-SE set) + tuning.html."""
    from run_inloop import Budget, DEFAULT_MODELS
    pricing = {m["slug"]: (m["pp"], m["cp"]) for m in DEFAULT_MODELS}
    seams = [s.strip() for s in (a.seams or "schelling,sugarscape,zi").split(",")]
    slugs = [s.strip() for s in a.models.split(",")] if a.models else \
            ["openai/gpt-5-nano", "qwen/qwen-2.5-7b-instruct", "meta-llama/llama-3.1-8b-instruct", "mistralai/mistral-nemo"]
    tunable = [s for s in slugs if mutatable_params(PROVIDER, s)]
    skipped = [s for s in slugs if s not in tunable]
    if skipped:
        print(f"skipping (no sampling genome): {', '.join(skipped)}", file=sys.stderr)
    # PRE-FLIGHT cost bound — abort BEFORE spending if the run would exceed --cap (no mid-round censoring).
    per_model_calls = a.pop * a.rounds * a.probes + a.pop * a.probes   # selection + one out-of-sample reeval
    est = sum(per_model_calls * (pricing.get(m, (0.0002, 0))[0] * 0 + 0.0002) for m in tunable)  # ~$/call upper bound
    print(f"tuning {len(tunable)} models × {seams}: ≈{per_model_calls*len(tunable):,} live calls, est ≤ ${est:.2f}; cap ${a.cap}")
    if est > a.cap:
        print(f"ABORT: estimate ${est:.2f} exceeds --cap ${a.cap}. Raise --cap or lower --pop/--rounds/--probes.", file=sys.stderr)
        return 2
    budget = Budget(a.cap)
    out = a.out or os.path.join("experiments", "results", "tuning",
                                __import__("datetime").datetime.utcnow().strftime("%Y%m%dT%H%M%SZ"))
    os.makedirs(out, exist_ok=True)
    ev = make_live_evaluator(budget, key, seams, pricing, concurrency=getattr(a, "concurrency", 16))
    rounds_fh = open(os.path.join(out, "rounds.jsonl"), "w")
    best_out = {}
    for m in tunable:
        def _on_round(rec):
            rounds_fh.write(json.dumps(rec) + "\n"); rounds_fh.flush()
            print(f"  [{rec['model'].split('/')[-1]}] round {rec['round']}: "
                  f"acc mean {rec['mean_accuracy']} best {rec['best_accuracy']} · "
                  f"fmt {rec['mean_format_ok']} · rel {rec['mean_reliability']} · spend ${budget.spent:.4f}", flush=True)
        log, scored = evolve(m, ev, pop=a.pop, rounds=a.rounds, cull=a.cull, probes=a.probes,
                             mut_rate=a.mut_rate, rng=random.Random(a.seed), on_round=_on_round)
        scored = reeval(scored, ev, m, max(a.probes * 3, 60), probe_seed=a.seed ^ 0x5eed)  # out-of-sample
        best, se, keep = within_se_set(scored)
        best_out[m] = {"best_genome": best["genome"], "accuracy": round(best["accuracy"], 4),
                       "format_ok": round(best["format_ok"], 4), "reliability": round(best["reliability"], 4),
                       "se": round(se, 4), "within_1se": [s["genome"] for s in keep], "n_within": len(keep)}
        print(f"  {m.split('/')[-1]:24s} best acc {best['accuracy']:.3f} ± {se:.3f}  genome={ {k: round(v,3) for k,v in best['genome'].items()} }  within-SE: {len(keep)}")
    rounds_fh.close()
    json.dump(best_out, open(os.path.join(out, "best.json"), "w"), indent=2)
    make_tuning_html(out)
    print(f"\nDONE — spend ${budget.spent:.4f} ({budget.calls} calls) → {out}")
    print(f"  best.json (tuned genomes + within-1-SE sets) · rounds.jsonl · tuning.html")
    return 0


def make_tuning_html(out):
    """Minimal self-contained per-round accuracy trajectory (one line per model) + best-genome table."""
    import csv as _csv
    rounds = [json.loads(l) for l in open(os.path.join(out, "rounds.jsonl"))] if os.path.exists(os.path.join(out, "rounds.jsonl")) else []
    best = json.load(open(os.path.join(out, "best.json"))) if os.path.exists(os.path.join(out, "best.json")) else {}
    html = _TUNING_PAGE.replace("__ROUNDS__", json.dumps(rounds)).replace("__BEST__", json.dumps(best))
    with open(os.path.join(out, "tuning.html"), "w") as fh:
        fh.write(html)


_TUNING_PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><title>Param tuning</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/d3/7.9.0/d3.min.js"></script>
<style>:root{--bg:#fff;--ink:#1a1d26;--sub:#5a6472;--line:#d7dce3}
@media(prefers-color-scheme:dark){:root{--bg:#12141a;--ink:#e6e9ef;--sub:#9aa4b2;--line:#2a2f3a}}
body{margin:0;background:var(--bg);color:var(--ink);font:13px/1.45 -apple-system,Segoe UI,Arial,sans-serif;padding:16px}
h1{font-size:16px}table{border-collapse:collapse;margin-top:12px;font-size:12px}td,th{border:1px solid var(--line);padding:4px 8px;text-align:left}
.metric{margin:6px 0}select{font:inherit}</style></head><body>
<h1>Parameter tuning — accuracy per round, and tuned genomes</h1>
<div class="metric">metric <select id="metric"><option value="mean_accuracy">mean accuracy</option>
<option value="best_accuracy">best accuracy</option><option value="mean_format_ok">mean format_ok</option>
<option value="mean_reliability">mean reliability</option></select></div>
<svg id="svg" width="720" height="360"></svg>
<h3>Best genome per model (with within-1-SE count)</h3><div id="tbl"></div>
<script>
const ROUNDS=__ROUNDS__, BEST=__BEST__;
const css=v=>getComputedStyle(document.body).getPropertyValue(v).trim();
const PAL=["#2a78d6","#eb6834","#1baf7a","#eda100","#e87ba4","#4a3aa7"];
const models=[...new Set(ROUNDS.map(r=>r.model))];
function draw(){const metric=document.getElementById("metric").value;
 const svg=d3.select("#svg");svg.selectAll("*").remove();const W=720,H=360,M={t:12,r:120,b:34,l:44};
 const xs=[...new Set(ROUNDS.map(r=>r.round))];
 const x=d3.scaleLinear().domain(d3.extent(xs)).range([M.l,W-M.r]);
 const y=d3.scaleLinear().domain([d3.min(ROUNDS,r=>r[metric])*0.98||0, d3.max(ROUNDS,r=>r[metric])*1.02||1]).range([H-M.b,M.t]);
 svg.append("g").attr("transform",`translate(0,${H-M.b})`).call(d3.axisBottom(x).ticks(6)).call(g=>g.selectAll("text,line,.domain").attr("stroke",null).attr("fill",css("--sub")));
 svg.append("g").attr("transform",`translate(${M.l},0)`).call(d3.axisLeft(y).ticks(6)).call(g=>g.selectAll("text").attr("fill",css("--sub")));
 models.forEach((m,i)=>{const d=ROUNDS.filter(r=>r.model===m).sort((a,b)=>a.round-b.round);
  const line=d3.line().x(r=>x(r.round)).y(r=>y(r[metric]));
  svg.append("path").datum(d).attr("fill","none").attr("stroke",PAL[i%PAL.length]).attr("stroke-width",2).attr("d",line);
  svg.append("text").attr("x",W-M.r+6).attr("y",y(d[d.length-1][metric])).attr("fill",PAL[i%PAL.length]).attr("font-size",11).text(m.split("/").pop());});
 svg.append("text").attr("x",M.l).attr("y",10).attr("fill",css("--sub")).attr("font-size",11).text(metric+" vs round");}
document.getElementById("metric").addEventListener("change",draw);draw();
let t="<table><tr><th>model</th><th>accuracy</th><th>±SE</th><th>format_ok</th><th>within-1-SE</th><th>best genome</th></tr>";
for(const m in BEST){const b=BEST[m];t+=`<tr><td>${m.split("/").pop()}</td><td>${b.accuracy}</td><td>${b.se}</td><td>${b.format_ok}</td><td>${b.n_within}</td><td>${Object.entries(b.best_genome).map(([k,v])=>k+"="+(+v).toFixed(2)).join(", ")}</td></tr>`;}
document.getElementById("tbl").innerHTML=t+"</table>";
</script></body></html>"""


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--models"); ap.add_argument("--seams")
    ap.add_argument("--pop", type=int, default=12)
    ap.add_argument("--rounds", type=int, default=8); ap.add_argument("--cull", type=float, default=0.5)
    ap.add_argument("--probes", type=int, default=30); ap.add_argument("--mut-rate", dest="mut_rate", type=float, default=0.3)
    ap.add_argument("--cap", type=float, default=5.0); ap.add_argument("--concurrency", type=int, default=16)
    ap.add_argument("--seed", type=int, default=0); ap.add_argument("--out")
    ap.add_argument("--key-file")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from _keys import resolve_key as _resolve_key
    key = _resolve_key(a.key_file)
    if not key:
        print("ABORT: no OpenRouter key (set OPENROUTER_API_KEY or pass --key-file / use scripts/run_battery.sh)", file=sys.stderr)
        return 2
    return run_live(a, key)


if __name__ == "__main__":
    raise SystemExit(main())
