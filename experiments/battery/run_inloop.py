#!/usr/bin/env python3
"""run_inloop.py — IN-LOOP LLM-driven ABM simulations (RQ3), hard global spend cap.

For each (model, seam, seed) it runs the REAL ABM twice at the same seed: a RULE baseline (no LLM) and an
LLM-driven run (agents/controller decide through a mediated, budget-capped OpenRouter backend, fail-closed to
the rule). It records the emergent metric of both and their deviation, plus the LLM engagement (decisions /
fallbacks). A GLOBAL USD cap is enforced inside the backend: once cumulative spend >= cap, answer() raises and
every agent transparently falls back to the rule — so total spend cannot exceed the cap (+ in-flight calls).

Seams:
  schelling   per-agent relocation (LLMSchellingAgent)      metric: segregation
  sugarscape  per-agent Rule-M movement (LLMSugarAgent)      metric: mean_welfare, population
  zi          per-trader no-loss quote (LLMTrader)           metric: mean trade price (CE=105)
  dga         Sugarscape+Exchange, breeds='evolve', split    metric: population, average_price
              (per-agent trade is decisions='rule' only; the LLM seam is the population-level
               operator_controller — the cheap tier — so DGA in-loop = LLM operator control vs none)

Usage:
  python3 experiments/battery/run_inloop.py --stub                          # zero-spend plumbing check
  python3 experiments/battery/run_inloop.py --models ... --seams ... --cap 50 --budget 200 --seeds 6
"""
from __future__ import annotations
import argparse, hashlib, json, os, re, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

# Per-model `max_tokens`: MATCHES the node path (experiments/battery/openrouter_backend.mjs BATTERY_MODELS)
# so python-native is apples-to-apples with the compiled/WASM substrates — instruct models get 8 (forces a
# bare integer index; more budget lets them ramble into prose the strict parser rejects), gpt-5-nano is a
# reasoning model needing 2000. When set, it OVERRIDES the --max-tokens flag; models without it fall back.
DEFAULT_MODELS = [
    {"slug": "openai/gpt-5-nano", "pp": 0.05, "cp": 0.40, "tier": "low", "max_tokens": 2000},
    {"slug": "openai/gpt-5-mini", "pp": 0.25, "cp": 2.00, "tier": "mid"},
    {"slug": "anthropic/claude-haiku-4.5", "pp": 1.00, "cp": 5.00, "tier": "low"},
    {"slug": "anthropic/claude-sonnet-5", "pp": 2.00, "cp": 10.00, "tier": "mid"},
    {"slug": "qwen/qwen3.8-flash", "pp": 0.15, "cp": 0.47, "tier": "mid"},
    {"slug": "qwen/qwen-2.5-7b-instruct", "pp": 0.10, "cp": 0.20, "tier": "low", "max_tokens": 8},
    {"slug": "meta-llama/llama-3.1-8b-instruct", "pp": 0.05, "cp": 0.08, "tier": "low", "max_tokens": 8},
    {"slug": "mistralai/mistral-nemo", "pp": 0.02, "cp": 0.04, "tier": "low", "max_tokens": 8},
    {"slug": "google/gemma-2-27b-it", "pp": 0.65, "cp": 0.65, "tier": "mid"},
    {"slug": "deepseek/deepseek-chat", "pp": 0.32, "cp": 0.89, "tier": "mid"},
    # TypeSafe Jev-1.13 — a STRUCTURED-DECISION model (not chat): routed to JevDecisionsBackend via
    # `decisions:true`. Completion is free; prompt $0.042/M. No sampling params ⇒ not a tuning candidate.
    {"slug": "typesafe/jev-1.13", "pp": 0.042, "cp": 0.0, "tier": "low", "decisions": True},
]

# Context windows (tokens) sourced from OpenRouter /models context_length (2026-09-28; see MODELS.md).
# Used for context_fraction = prompt_tokens / context_window. Absent slug -> None (fraction N/A).
CONTEXT_WINDOWS = {
    "openai/gpt-5-nano": 400000, "qwen/qwen-2.5-7b-instruct": 32768,
    "meta-llama/llama-3.1-8b-instruct": 131072, "mistralai/mistral-nemo": 131072,
}

# ---- reasoning/decimal-safe extraction (return a bare integer string the agent's parser will accept) ----
_INT = re.compile(r"(?<![\d.])-?\d{1,9}(?!\.?\d)")
_CUE = re.compile(r"(?i)\b(answer|index|reply|choose|chosen|pick|select|option)\b|:")
def clean_answer(text):
    s = text or ""
    if re.search(r"<think(?:ing)?>", s, flags=re.I):
        if re.search(r"</think(?:ing)?>", s, flags=re.I):
            s = re.split(r"</think(?:ing)?>", s, flags=re.I)[-1]
        else:
            s = re.split(r"<think(?:ing)?>", s, flags=re.I)[0]
    s = re.sub(r"\d+\.\d+", " ", s).strip()
    m = re.fullmatch(r"\s*(-?\d{1,9})\s*", s)
    if m:
        return m.group(1)
    ints = [(mm.start(), mm.group()) for mm in _INT.finditer(s)]
    if not ints:
        return s[:32]
    cues = list(_CUE.finditer(s))
    if cues:
        after = [v for pos, v in ints if pos >= cues[-1].start()]
        if after:
            return after[-1]
    return ints[-1][1]

# ---- backends ----

# M1 (@security backlog, 2026-11-19/24): any KEY_FRAGMENT-character window of the run key redacts a captured string,
# mirroring openrouter_backend.mjs scrubKeyFragments. Scrubbing runs before the [:512]/[:1024] cut, so the cut can't
# split an echo past detection.
KEY_FRAGMENT = 16


def _scrub_key_fragments(s, key, w=KEY_FRAGMENT):
    if not isinstance(s, str) or not isinstance(key, str) or not key:
        return s
    if len(key) <= w:
        return "***" if key in s else s
    return "***" if any(key[i:i + w] in s for i in range(len(key) - w + 1)) else s

class Budget:
    def __init__(self, cap):
        self.cap = cap; self.spent = 0.0; self.calls = 0; self.lock = threading.Lock()

# Canonical harness backends: augment/backends/openrouter.py; these battery copies are frozen for reproducibility.
class OpenRouterBackend:
    """ModelBackend: answer(prompt)->str. Enforces BOTH a per-run call cap (`maxcalls`) and the GLOBAL USD
    cap; either exhausted => raise => the agent fails closed to the rule. `llm_budget` in the ABM is
    PER-AGENT, so the real per-run bound must live here."""
    # Defence-in-depth re-filter of an agent's GA-evolved recipe at the egress boundary. Derived from the
    # AUTHORITATIVE allowlist in augment.llm_params (never retyped — CH-05), so it cannot drift; the
    # recipe is already filtered to per-model egress_safe descriptors by `to_call_kwargs` upstream.
    from augment.llm_params import SAMPLING_ONLY_FIELDS as _SAMPLING_ALLOW

    def __init__(self, slug, pp, cp, budget, key, maxcalls, max_tokens=2000, timeout=90, fixed_sampling=None, capture=False):
        self.slug, self.pp, self.cp = slug, pp, cp
        self.budget, self.key, self.maxcalls = budget, key, maxcalls
        self.max_tokens, self.timeout, self.calls = max_tokens, timeout, 0
        # A TUNED sampling recipe (from tune_params best.json) applied to EVERY call for this model,
        # overriding the per-call agent genome. None ⇒ unchanged (per-call sampling / temp-0 default).
        self.fixed_sampling = fixed_sampling
        # Opt-in raw-completion capture (prompt + raw text) for the offline same-string A/B re-parse.
        # Text only — the key never appears (it rides curl stdin, not captured here). n is derived from
        # the prompt offline. Bounded slices keep memory/output small.
        self.capture_on = capture
        self.captures = []
        # per-cell token accounting (input+output); usage is already fetched for cost — persisting is free.
        self.ptoks = []; self.ctoks = []
    def answer(self, prompt: str, *, sampling=None) -> str:
        with self.budget.lock:
            if self.budget.spent >= self.budget.cap:
                raise RuntimeError("global spend cap reached")
        if self.calls >= self.maxcalls:
            raise RuntimeError("per-run call cap reached")
        self.calls += 1
        # Config-2: apply the agent's GA-evolved sampling recipe, re-filtered to the egress allowlist.
        # `temperature=0` stays the DEFAULT (shadow-tier parity) when no recipe is supplied. A tuned
        # `fixed_sampling` (if set) takes precedence over the per-call agent genome.
        temp = 0
        extra = {}
        sampling = self.fixed_sampling if self.fixed_sampling is not None else sampling
        if sampling:
            for k, v in sampling.items():
                if k in self._SAMPLING_ALLOW:
                    extra[k] = v
            temp = extra.pop("temperature", 0)
        payload = {"model": self.slug, "temperature": temp, "max_tokens": self.max_tokens,
                   "messages": [{"role": "user", "content": prompt}], "usage": {"include": True}, **extra}
        # @security: the Authorization header (the KEY) must NOT appear in curl's argv — it would be
        # visible via `ps`/proctable to any local user for the request's lifetime, and passing a
        # user-SELECTED key there widens exposure. Feed it through a curl config on stdin instead; the
        # non-secret payload stays on argv (-d). `--config -` reads options from stdin.
        cfg = f'header = "Authorization: Bearer {self.key}"\n'
        r = subprocess.run(["curl", "-sS", "-m", str(self.timeout),
                            "https://openrouter.ai/api/v1/chat/completions",
                            "-H", "Content-Type: application/json", "--config", "-",
                            "-d", json.dumps(payload)], input=cfg, capture_output=True, text=True)
        d = json.loads(r.stdout)
        if "error" in d:
            raise RuntimeError(str(d["error"])[:80])
        c = d["choices"][0]; u = d.get("usage", {})
        self.ptoks.append(u.get("prompt_tokens", 0) or 0); self.ctoks.append(u.get("completion_tokens", 0) or 0)
        cost = (u.get("prompt_tokens", 0) * self.pp + u.get("completion_tokens", 0) * self.cp) / 1e6
        with self.budget.lock:
            self.budget.spent += cost; self.budget.calls += 1
        # v1-strict (parser unification, report #12 / plan parser-fix-test-first P1): return the RAW
        # completion. The OLD path returned clean_answer(...), which pre-extracted the digit from a
        # "## Step 1:" preamble (clean_answer:68 `return ints[-1]`) so parse_index accepted a step number.
        # The strict parse_index below is now the SINGLE authority (it strips <think>/fences itself).
        content = c["message"].get("content") or ""
        if self.capture_on:   # M1: scrub the whole string BEFORE the cut, so the cut cannot hide an echo
            self.captures.append({"prompt": _scrub_key_fragments(str(prompt), self.key)[:1024],
                                  "raw": _scrub_key_fragments(str(content), self.key)[:512]})
        return content

    def answer_with_tools(self, prompt, *, tools, tool_exec, sampling=None, max_turns=3):
        """Function-calling variant: offer `tools` (OpenRouter/OpenAI schema) and let the LLM CHOOSE to
        call one. On a tool_call we run `tool_exec(name, args) -> str` (the caller's mediated, deterministic
        executor — it validates the name and computes over the agent's own state only) and feed the result
        back for the LLM to finalize. Returns (final_text, tool_called). Cost accrues on each round; a
        broken/looping exchange is bounded by `max_turns` and any error propagates (caller fails closed)."""
        with self.budget.lock:
            if self.budget.spent >= self.budget.cap:
                raise RuntimeError("global spend cap reached")
        if self.calls >= self.maxcalls:
            raise RuntimeError("per-run call cap reached")
        temp, extra = 0, {}
        sampling = self.fixed_sampling if self.fixed_sampling is not None else sampling
        if sampling:
            for k, v in sampling.items():
                if k in self._SAMPLING_ALLOW:
                    extra[k] = v
            temp = extra.pop("temperature", 0)
        messages = [{"role": "user", "content": prompt}]
        tool_called = False
        cfg = f'header = "Authorization: Bearer {self.key}"\n'
        for _turn in range(max_turns):
            self.calls += 1
            payload = {"model": self.slug, "temperature": temp, "max_tokens": self.max_tokens,
                       "messages": messages, "tools": tools, "tool_choice": "auto",
                       "usage": {"include": True}, **extra}
            r = subprocess.run(["curl", "-sS", "-m", str(self.timeout),
                                "https://openrouter.ai/api/v1/chat/completions",
                                "-H", "Content-Type: application/json", "--config", "-",
                                "-d", json.dumps(payload)], input=cfg, capture_output=True, text=True)
            d = json.loads(r.stdout)
            if "error" in d:
                raise RuntimeError(str(d["error"])[:80])
            u = d.get("usage", {})
            self.ptoks.append(u.get("prompt_tokens", 0) or 0); self.ctoks.append(u.get("completion_tokens", 0) or 0)
            with self.budget.lock:
                self.budget.spent += (u.get("prompt_tokens", 0) * self.pp + u.get("completion_tokens", 0) * self.cp) / 1e6
                self.budget.calls += 1
            msg = d["choices"][0]["message"]
            calls = msg.get("tool_calls") or []
            if not calls:
                return clean_answer(msg.get("content") or ""), tool_called
            tool_called = True
            messages.append({"role": "assistant", "content": msg.get("content"), "tool_calls": calls})
            for tc in calls:                                  # execute each requested tool via the mediated exec
                fn = (tc.get("function") or {})
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                except Exception:
                    args = {}
                out = tool_exec(fn.get("name", ""), args)     # validates name; computes over own state only
                messages.append({"role": "tool", "tool_call_id": tc.get("id", ""), "content": str(out)})
        # exceeded max_turns without a final answer → let the caller fail closed
        raise RuntimeError("tool loop did not converge")


class JevDecisionsBackend:
    """Backend for TypeSafe's Jev-1.13 — a STRUCTURED-DECISION model that is NOT usable via
    /chat/completions (it 400s). It exposes the same `answer(prompt)->str` seam as OpenRouterBackend, but
    translates the shared choice protocol's ENCODED prompt (`encode_choices` — an "N: description" option
    list) into the decisions API's `criteria` record and POSTs to /api/alpha/decisions, returning the
    chosen index as a string so `request_choice.parse_index` accepts it unchanged. Jev takes NO sampling
    params (supported_parameters == []), so `sampling` is ignored. Completion is free; prompt is billed and
    the real per-call cost comes back in `usage.cost`, folded into the same global Budget/cap."""
    _LINE = re.compile(r"^\s*(\d+)\s*:\s*(.+?)\s*$")
    _URL = "https://openrouter.ai/api/alpha/decisions"

    def __init__(self, slug, budget, key, maxcalls, timeout=90):
        self.slug, self.budget, self.key, self.maxcalls, self.timeout = slug, budget, key, maxcalls, timeout
        self.calls = 0

    def _parse(self, prompt):
        """Split the encoded-choices prompt into (instructions, criteria-record). The header lines are the
        instruction; each `N: description` line becomes criteria[str(N)] = description."""
        instr, criteria = [], {}
        for ln in prompt.splitlines():
            m = self._LINE.match(ln)
            if m and m.group(2).lower() != "description":
                criteria[m.group(1)] = m.group(2)
            elif ln.strip() and not ln.lower().startswith("index:"):
                instr.append(ln.strip())
        return (" ".join(instr) or "Choose the best option."), criteria

    def answer(self, prompt: str, *, sampling=None) -> str:
        with self.budget.lock:
            if self.budget.spent >= self.budget.cap:
                raise RuntimeError("global spend cap reached")
        if self.calls >= self.maxcalls:
            raise RuntimeError("per-run call cap reached")
        self.calls += 1
        instructions, criteria = self._parse(prompt)
        if not criteria:                                     # nothing to choose among → let the caller fall back
            raise RuntimeError("no options parsed for decisions call")
        payload = {"model": self.slug, "state": prompt,
                   "questions": {"choice": {"type": "choice", "instructions": instructions, "criteria": criteria}}}
        cfg = f'header = "Authorization: Bearer {self.key}"\n'   # key off-argv (same discipline as OpenRouterBackend)
        r = subprocess.run(["curl", "-sS", "-m", str(self.timeout), self._URL,
                            "-H", "Content-Type: application/json", "--config", "-", "-d", json.dumps(payload)],
                           input=cfg, capture_output=True, text=True)
        d = json.loads(r.stdout)
        if "error" in d:
            raise RuntimeError(str(d["error"])[:80])
        cost = (d.get("usage", {}) or {}).get("cost", 0.0) or 0.0
        with self.budget.lock:
            self.budget.spent += cost; self.budget.calls += 1
        return str(((d.get("answers", {}) or {}).get("choice", {}) or {}).get("choice", ""))


class StubBackend:
    def __init__(self, maxcalls=10**9): self.calls = 0; self.maxcalls = maxcalls
    def answer(self, prompt: str, *, sampling=None) -> str:
        if self.calls >= self.maxcalls:
            raise RuntimeError("per-run call cap reached")
        self.calls += 1
        return "0"    # a deterministic in-range index (STAY / first option)

# ---- per-seam simulation adapters (return the emergent metric + LLM engagement) ----
def sim_schelling(backend, seed, per_agent_budget):
    from models.schelling import SchellingModel
    # CANONICAL schelling config (aligned across all substrates + compile types 2026-09-24): 30x30 grid,
    # density 0.80, minority 0.5, threshold 0.55, move_radius 6, num_types 2, 40 ticks. These are the
    # SchellingModel defaults; only width/height were previously overridden to 14x14 here.
    kw = dict(width=30, height=30, density=0.80, threshold=0.55, seed=seed)
    if backend is not None:
        kw.update(llm_agents=True, backend=backend, llm_budget=per_agent_budget)
    m = SchellingModel(**kw).run(40)
    return {"segregation": round(m.data("segregation")[-1], 4), "unhappy": m.data("unhappy")[-1],
            **_rates(m, "schelling")}

def sim_sugarscape(backend, seed, per_agent_budget):
    from models.sugarscape import SugarscapeModel
    kw = dict(n=80, width=20, height=20, seed=seed, vision_min=1, vision_max=1)   # homogeneous vision=1
    if backend is not None:
        kw.update(llm_agents=True, backend=backend, llm_budget=per_agent_budget)
    m = SugarscapeModel(**kw).run(25)
    return {"population": m.data("population")[-1], "total_sugar": m.data("total_sugar")[-1],
            **_rates(m, "sugarscape")}

def sim_zi(backend, seed, per_agent_budget):
    from models.zi_traders import ZIMarketModel
    kw = dict(seed=seed)
    if backend is not None:
        kw.update(llm_agents=True, backend=backend, llm_budget=per_agent_budget)
    m = ZIMarketModel(**kw)
    all_prices = []
    for _ in range(4):
        all_prices += m.run_period()
    mp = sum(all_prices) / len(all_prices) if all_prices else float("nan")
    return {"mean_price": round(mp, 3), "ce_price": m.ce_price, "trades": len(all_prices),
            **_rates(m, "zi")}

def _mean_llm_temp(m):
    ts = [a.llm_params["temperature"] for a in m.agents
          if getattr(a, "llm_params", None) and "temperature" in a.llm_params]
    return sum(ts) / len(ts) if ts else float("nan")


def sim_dga(backend, seed, per_agent_budget, ticks=120):
    # Config-2 (doc 10): PER-AGENT LLM MOVEMENT over the two-good exchange. breeds='evolve' (GA-determined),
    # split landscape (separate sugar/spice, no mixed patches). TRADE stays the breed rule
    # (decisions='rule') — @security HALT (d): LLM trade is incoherent for the evolve breed. The
    # distributed GA carries each agent's LLM sampling params (temperature/top_p/...) as heritable genome
    # traits, mutated at birth; market-exit selection converges them toward the best workflow-following
    # values. The run-level spend/call bound lives in the backend (@security S-2 cond c). n/gb chosen for a
    # VIABLE, reproducing population (see doc 10); the backend's maxcalls caps total calls per sim.
    from models.sugarscape import SugarscapeModel
    kw = dict(n=30, width=30, height=30, growback=2, seed=seed, exchange=True, reproduction=True,
              breeds="evolve", landscape="split", decisions="rule", breed_mutation=True,
              vision_min=1, vision_max=1)   # homogeneous vision=1 (matches one-good sugarscape)
    if backend is not None:
        kw.update(llm_agents=True, backend=backend, llm_budget=per_agent_budget,
                  llm_provider="openrouter", llm_model=getattr(backend, "slug", None))
    m = SugarscapeModel(**kw)
    m.run(ticks)
    ap = m.data("average_price")[-1] if m.data("average_price") else float("nan")
    return {"population": m.data("population")[-1], "average_price": round(ap, 4),
            "mean_temp": round(_mean_llm_temp(m), 4), **_rates(m, "dga")}

SEAMS = {"schelling": sim_schelling, "sugarscape": sim_sugarscape, "zi": sim_zi, "dga": sim_dga}
METRIC = {"schelling": "segregation", "sugarscape": "population", "zi": "mean_price", "dga": "average_price"}


def _rates(m, seam):
    """Per-run per-call LLM measurements from the model's OWN decision counters (LLM path only):
      format_ok   — fraction of LLM-invoked decisions that returned a valid, in-range pick (faithfulness).
      reliability — == format_ok here: the candidate set is pre-filtered to LEGAL options and the parser
                    enforces [0,n), so any well-formed pick is automatically constraint-satisfying.
      accuracy    — of the valid picks, the fraction that matched the rule's OPTIMAL set. Well-defined for
                    Sugarscape (Rule-M argmax); DEGENERATE for Schelling (rule is a uniform-random move, so
                    every legal pick agrees → accuracy == format_ok); NOT YET defined for zi / dga → NaN.
    Returns the raw counts plus the three rates; a run with no LLM calls yields NaN rates."""
    nan = float("nan")
    llm = getattr(m, "llm_decisions", 0) or 0
    fb = getattr(m, "fallback_decisions", 0) or 0
    tot = llm + fb
    fo = (llm / tot) if tot else nan
    if seam == "sugarscape":
        acc = (getattr(m, "agree_decisions", 0) / llm) if llm else nan
    elif seam == "schelling":
        acc = fo
    else:
        acc = nan
    rnd = lambda x: round(x, 4) if x == x else nan
    return {"llm": llm, "fallback": fb, "format_ok": rnd(fo), "reliability": rnd(fo), "accuracy": rnd(acc)}


def _survival_fields(rec):
    """Population-based SURVIVAL metric derived from a cell's base_full/llm_full — meaningful where the
    price/segregation metric goes undefined on population collapse (DGA extinction → average_price NaN).
    Returns base_pop / llm_pop / pop_dev (llm-base) / extinct (1 if the LLM run ended with 0 agents),
    with NaN for seams that carry no population (schelling / zi). Shared by the runner's CSV writer and
    any post-hoc regeneration from runs.jsonl so both compute survival identically."""
    nan = float("nan")
    bp = (rec.get("base_full") or {}).get("population")
    lp = (rec.get("llm_full") or {}).get("population")
    bp = bp if isinstance(bp, (int, float)) else nan
    lp = lp if isinstance(lp, (int, float)) else nan
    pop_dev = (lp - bp) if (bp == bp and lp == lp) else nan          # x==x is False only for NaN
    extinct = (1 if lp == 0 else 0) if lp == lp else nan
    return {"base_pop": bp, "llm_pop": lp, "pop_dev": pop_dev, "extinct": extinct}

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _keys import resolve_key as _resolve_key   # noqa: E402  (shared key resolver; see _keys.py)


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--models"); p.add_argument("--seams", default="schelling,sugarscape,zi,dga")
    p.add_argument("--seeds", type=int, default=6); p.add_argument("--budget", type=int, default=200)
    p.add_argument("--cap", type=float, default=50.0); p.add_argument("--concurrency", type=int, default=6)
    p.add_argument("--max-tokens", dest="max_tokens", type=int, default=1200)
    p.add_argument("--out"); p.add_argument("--stub", action="store_true")
    p.add_argument("--capture", action="store_true",
                   help="capture (prompt, raw) per LLM decision into runs.jsonl for offline A/B re-parse")
    p.add_argument("--genomes", help="path to a tune_params best.json — apply each model's tuned sampling genome")
    p.add_argument("--resume", action="store_true",
                   help="skip (model,seam,seed) cells already in <out>/runs.jsonl and APPEND — for a clean "
                        "stop/continue across an interruption (e.g. switching networks); needs the same --out")
    # Explicit key source: read the key from a 0600 file instead of the environment. This keeps the
    # "key never written to disk BY US" invariant (we only READ it) and lets the run-key wrapper hand a
    # selected key WITHOUT exporting it into the parent shell / touching the registered OPENROUTER_API_KEY.
    p.add_argument("--key-file", help="path to a chmod-600 file containing ONLY the OpenRouter key")
    a = p.parse_args(argv)
    seams = [s.strip() for s in a.seams.split(",")]
    models = DEFAULT_MODELS if not a.models else [m for m in DEFAULT_MODELS if m["slug"] in set(a.models.split(","))]
    # Tuned sampling genomes (optional): {slug: {temperature, top_p, ...}} from tune_params best.json.
    tuned = {}
    if a.genomes:
        _bj = json.load(open(a.genomes))
        tuned = {slug: v.get("best_genome", v) for slug, v in _bj.items()}
        print(f"applying tuned genomes for: {', '.join(sorted(tuned))}", file=sys.stderr)
    seeds = list(range(1, a.seeds + 1))
    key = _resolve_key(a.key_file)
    if not a.stub and not key:
        print("ABORT: no OpenRouter key (set OPENROUTER_API_KEY or pass --key-file)", file=sys.stderr)
        return 2

    runid = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = a.out or os.path.join("experiments", "results", "inloop", runid)
    os.makedirs(out, exist_ok=True)
    def _git(x):
        try: return subprocess.run(["git"] + x, capture_output=True, text=True, cwd=ROOT).stdout.strip()
        except Exception: return "?"
    json.dump({"runid": runid, "seams": seams, "models": models, "seeds": seeds, "budget_per_run": a.budget,
               "cap_usd": a.cap, "stub": a.stub, "git_head": _git(["rev-parse", "HEAD"]),
               "git_dirty": bool(_git(["status", "--porcelain"])),
               "script_sha256": hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest()[:16],
               "dga_config": "Config-2: breeds=evolve landscape=split decisions=rule; per-agent LLM "
                             "MOVEMENT; GA evolves llm_params sampling genome (doc 10)"},
              open(os.path.join(out, "config.json"), "w"), indent=2)

    budget = Budget(a.cap)
    tasks = [(m, seam, s) for m in models for seam in seams for s in seeds]
    # RESUME: skip cells already recorded (only successful cells are written to runs.jsonl), append the
    # rest, and seed `results` with the prior cells so the final summary/plots cover the WHOLE run. Cells
    # that were mid-flight when a prior invocation stopped are absent from runs.jsonl → cleanly recomputed.
    _runs_path = os.path.join(out, "runs.jsonl")
    prior = []
    if a.resume and os.path.exists(_runs_path):
        prior = [json.loads(l) for l in open(_runs_path) if l.strip()]
        done = {(r["model"], r["seam"], r["seed"]) for r in prior}
        tasks = [(m, seam, s) for (m, seam, s) in tasks if (m["slug"], seam, s) not in done]
        print(f"RESUME: {len(done)} cells already done, {len(tasks)} remaining", file=sys.stderr)
    print(f"in-loop {runid}: {len(tasks)} (model,seam,seed) cells "
          f"({'STUB' if a.stub else 'LIVE'}); global cap ${a.cap}; budget/run {a.budget}")
    fh = open(_runs_path, "a" if a.resume else "w"); flock = threading.Lock()

    def run_cell(m, seam, seed):
        mk = METRIC[seam]
        try:
            base = SEAMS[seam](None, seed, a.budget)
        except Exception as e:
            return {"model": m["slug"], "seam": seam, "seed": seed, "error": "baseline:" + str(e)[:80]}
        bk = (StubBackend(maxcalls=a.budget) if a.stub
              else JevDecisionsBackend(m["slug"], budget, key, maxcalls=a.budget) if m.get("decisions")
              else OpenRouterBackend(m["slug"], m["pp"], m["cp"], budget, key,
                                     maxcalls=a.budget, max_tokens=(m.get("max_tokens") or a.max_tokens),
                                     fixed_sampling=tuned.get(m["slug"]), capture=a.capture))
        try:
            llm = SEAMS[seam](bk, seed, a.budget)
        except Exception as e:
            return {"model": m["slug"], "seam": seam, "seed": seed, "error": "llm:" + str(e)[:80]}
        # token accounting (input+output) for this cell + context-bloat fraction (report #15)
        _pt = getattr(bk, "ptoks", []) or []; _ct = getattr(bk, "ctoks", []) or []
        _cw = CONTEXT_WINDOWS.get(m["slug"])
        _ptmean = round(sum(_pt) / len(_pt), 1) if _pt else None
        _ptmax = max(_pt) if _pt else None
        rec = {"model": m["slug"], "seam": seam, "seed": seed, "metric": mk,
               "baseline": base[mk], "llm_run": llm[mk], "deviation": round(llm[mk] - base[mk], 4),
               "llm_decisions": llm.get("llm", 0),
               # per-call LLM measurements for THIS run (LLM path only): faithfulness / legality / correctness
               "format_ok": llm.get("format_ok"), "reliability": llm.get("reliability"),
               "accuracy": llm.get("accuracy"), "fallback_decisions": llm.get("fallback", 0),
               "parser_version": "v1-strict",
               "prompt_tokens_sum": sum(_pt), "completion_tokens_sum": sum(_ct), "total_tokens": sum(_pt) + sum(_ct),
               "prompt_tokens_mean": _ptmean, "prompt_tokens_max": _ptmax, "prompt_tokens_n": len(_pt),
               "context_window": _cw,
               "context_fraction_mean": round(_ptmean / _cw, 6) if (_ptmean and _cw) else None,
               "context_fraction_max": round(_ptmax / _cw, 6) if (_ptmax and _cw) else None,
               "base_full": base, "llm_full": llm}
        if a.capture and getattr(bk, "captures", None):
            rec["captures"] = bk.captures            # (prompt, raw) per decision; n derived offline
        with flock:
            fh.write(json.dumps(rec) + "\n"); fh.flush()
        return rec

    t0 = time.time(); results = list(prior)   # include prior cells so summary/plots cover the whole run
    with ThreadPoolExecutor(max_workers=(1 if a.stub else a.concurrency)) as ex:
        futs = {ex.submit(run_cell, m, seam, s): (m, seam, s) for (m, seam, s) in tasks}
        for f in as_completed(futs):
            r = f.result(); results.append(r)
            if "error" in r:
                print(f"  ERR {r['model'].split('/')[-1]}/{r['seam']}/s{r['seed']}: {r['error']}", flush=True)
    fh.close()
    print(f"\nDONE {len(results)} cells in {time.time()-t0:.0f}s  SPEND ${budget.spent:.4f}  "
          f"({budget.calls} LLM calls)  -> {out}")
    # summary: per (model, seam) mean baseline / llm / |deviation| + total llm decisions
    from collections import defaultdict
    agg = defaultdict(lambda: {"n": 0, "base": 0.0, "llm": 0.0, "dev": 0.0, "dec": 0})
    for r in results:
        if "error" in r: continue
        k = (r["model"], r["seam"]); v = agg[k]
        v["n"] += 1; v["base"] += r["baseline"]; v["llm"] += r["llm_run"]
        v["dev"] += abs(r["deviation"]); v["dec"] += r["llm_decisions"]
    print(f"\n{'model':28s} {'seam':11s} {'metric':11s} {'baseline':>9s} {'llm':>8s} {'mean|dev|':>9s} {'llm_dec':>8s}")
    for (model, seam), v in sorted(agg.items()):
        n = v["n"]
        print(f"{model:28s} {seam:11s} {METRIC[seam]:11s} {v['base']/n:>9.3f} {v['llm']/n:>8.3f} "
              f"{v['dev']/n:>9.3f} {v['dec']:>8d}")
    ok = [r for r in results if "error" not in r]
    json.dump(ok, open(os.path.join(out, "summary.json"), "w"), indent=2, default=str)
    # AUTO-PERSIST a flat per-cell CSV (reliable location = the run dir) — outputs always collected.
    # SURVIVAL columns: the DGA (and Sugarscape) primary metric goes undefined when the population
    # collapses (average_price is NaN on extinction), so the price deviation alone hides the effect.
    # We surface the population directly — base_pop / llm_pop / pop_dev (llm-base) / extinct (1 when the
    # LLM run ends with 0 agents) — from each cell's base_full/llm_full. Seams without a population
    # (schelling/zi) get NaN, so filtering to seam=dga in distribution.html shows a real survival signal.
    for r in ok:
        r.update(_survival_fields(r))
    import csv as _csv
    csv_path = a.out and os.path.join(out, "summary.csv") or os.path.join(out, "summary.csv")
    cols = ["model", "seam", "seed", "metric", "baseline", "llm_run", "deviation", "llm_decisions",
            "format_ok", "reliability", "accuracy", "fallback_decisions",
            "base_pop", "llm_pop", "pop_dev", "extinct"]
    with open(csv_path, "w", newline="") as fh:
        w = _csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader(); w.writerows(sorted(ok, key=lambda r: (r["model"], r["seam"], r["seed"])))
    print(f"SAVED per-cell CSV -> {csv_path}")
    # AUTO-GENERATE the interactive post-execution analysis artifacts (were previously manual):
    #   distribution.html — histogram/density explorer of the per-cell metrics
    #   ci_plot.html       — forest plot: per (model,seam) mean±95% CI across seeds + extinction Wilson CI
    # Non-fatal: a plotting failure must not fail the (expensive, completed) run.
    for script, art in (("make_dist_plot.py", "distribution.html"), ("make_ci_plot.py", "ci_plot.html")):
        try:
            subprocess.run([sys.executable, os.path.join(ROOT, "experiments", "battery", script),
                            out, "--title", f"In-loop battery — {os.path.basename(out.rstrip('/'))}"],
                           check=True, cwd=ROOT)
        except Exception as e:
            print(f"WARN: {art} not generated ({e}); run {script} on the run dir manually.", file=sys.stderr)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
