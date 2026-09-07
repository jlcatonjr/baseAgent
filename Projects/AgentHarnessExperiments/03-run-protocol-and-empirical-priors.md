# 03 · Run Protocol and Empirical Priors

**Project:** `Projects/AgentHarnessExperiments/` (P5) · **Date:** 2026-09-07
**Author:** Claude (Opus 4.8, ResearchTeam primary-producer role) · **Status:** DRAFT (audit-ready)
**Grounding:** `experiments/harness/runner.py`, `experiments/live/{run-live.sh,README.md}` `[INTERNAL]`;
priors from the handoff/TAXONOMY `[INTERNAL]`; external anchors verbatim from `references/bibliography.bib`.

> **Read this first (binding).** No live-LLM experiment has been run in this program — every path to date
> used a zero-spend stub (`docs/agent-harness-experiment-handoff.md:26–28` `[INTERNAL]`). §2 documents the
> *protocol* for running one; §3 reports three *priors* from earlier tiny-scale runs, honestly framed as
> priors and never as new measurements. This component invents no metric value, seed, budget, or verdict.

---

## 1. The recommended shape

The handoff's recommended shape for a simple in-model experiment is: **P2 · strong-Invariant-I model ·
S4-gated · stub-first · cheap model** (handoff §3 `[INTERNAL]`). Four rules give it structure:

1. **Start at P2**, not higher — the simplest tier, with binding Invariant I on a discrete choice, safely
   in the modeling medium. Do *not* stack the GA; per-agent LLM × GA is the deferred DGA-W3 (handoff
   `:94–97`; component 04) `[INTERNAL]`.
2. **Pick the ABM by Invariant-I strength**, not by interest: Schelling first (discrete, strongest
   Invariant I, a known positive prior) → Sugarscape / Axtell next → ZI last (near-vacuous Invariant I; ZI-C
   already *is* the random control — a calibrator, not a first experiment) (handoff `:98–100` `[INTERNAL]`).
3. **Stub-first, then a cheap local model.** Confirm `decided>0` and `moved=True` on the stub before
   spending; then use Ollama or a small hosted model via the gated goose path — simple choices do not need a
   frontier model (handoff `:101–103` `[INTERNAL]`).
4. **Register an informed control** so the WHY gate resolves to a real verdict instead of INCONCLUSIVE — the
   make-or-break step (handoff `:104–105`; component 02) `[INTERNAL]`.

## 2. The stub-first protocol, as coded

### 2.1 The zero-spend stub and the smoke

The runner ships a `_Stub` backend that returns a legal answer with zero spend: it echoes the low bound of
a `"between N and M"` range, else `"0"` (`runner.py:135–142` `[INTERNAL]`). `--smoke` runs one built
within-model cell per ABM (`SCH-W1/SUG-W1/ZI-W1/AX-W1/DGA-W1`) at a tractable grid and 3–30 steps
(`runner.py:112–125` `[INTERNAL]`); `--id <ID>` runs a single cell and prints its verdict, `decided`,
`shift`, and `noise` (`runner.py:143–148` `[INTERNAL]`). The handoff's step 1 uses exactly this to
"reproduce the wiring at zero spend" and confirm `SCH-W1` shows `decided>0`, `moved=True`,
`INCONCLUSIVE-necessary-gates-pending` before anything is spent (handoff `:123–125` `[INTERNAL]`).

### 2.2 Seeds, budget, and the per-seed split

Every within-model spec defaults to **six seeds** `(1,2,3,4,5,6)`, `budget=200`, `steps=40`
(`spec.py:40–42` `[INTERNAL]`). The runner splits the run-level (per-cell) budget across seeds so total
spend stays ≤ `budget`: `_per_seed_budget = max(1, budget // len(seeds))` (`runner.py:29–32` `[INTERNAL]`).
This is "lifted from the live runner so the two share one honest cost story" (`runner.py:30–31`
`[INTERNAL]`). The reporting discipline is distributional: report the per-seed metric distribution and the
S4 verdict, never a single number (handoff `:145–146`; TAXONOMY §7 `[INTERNAL]`).

### 2.3 The live path is gated, per-tier, and safe-by-default

The only path that talks to a real model is `experiments/live/` — operator-OOB, spends money, makes
egress (`experiments/live/README.md:2–7` `[INTERNAL]`). `run-live.sh` is safe-by-default and enforces
(`run-live.sh:4–10`, `:47–86` `[INTERNAL]`):

- **`--confirm` required** — no accidental spend (`:47`).
- **`--budget N` required** — a mandatory run-level call cap **per tier**, split across seeds so spend does
  not scale with population (births reach thousands) (`:48`; README `:44–48`).
- **Egress not silently open.** `--egress proxy` is the default and **aborts if the netns is absent** (no
  silent egress-open fallback); on macOS `ip netns` does not exist, so `--egress proxy` always aborts — a
  proxy-confined run must happen on a Linux host/VM, or `--egress host` (egress OPEN) is a deliberate,
  warned opt-in (`:54–71`; README `:49–54`) `[INTERNAL]`.
- **S2 double-gated.** The policy tier is refused unless a verified `@security` decisions row is present
  (`:73–81`; README `:56–59`) `[INTERNAL]`.
- **A provider must be present** — an OpenRouter key or a local Ollama (`:84–86` `[INTERNAL]`).

`run_live.py --backend goose` independently refuses to spend without `--confirm` and an explicit
`--budget`, so the safe posture holds even if the wrapper is bypassed (README `:44–48` `[INTERNAL]`).

### 2.4 The fallback-storm guardrail

The binding guardrail: richer prompts on a weak model *raise* the fail-closed rate — "Schelling went
0.24→0.52 once" (handoff `:108–110` `[INTERNAL]`). A high `fallback_rate` means the "LLM" run is mostly the
deterministic rule — a contaminated result — so the prompt must stay a bare indexed option list and the
fallback rate must be watched (handoff `:108–110` `[INTERNAL]`; `encode_choices` emits exactly that indexed
list, `augment/llm_choice.py:81–94` `[INTERNAL]`). The validity module distinguishes benign from genuine
failure: `fallback_share` lumps free budget-exhaustion rate-limits with real failures, while
`genuine_failure_share` counts only calls that *reached the provider* and failed — the honest input to a
`[DEGRADED]` flag (`validity.py:42–62` `[INTERNAL]`). The live runner annotates a tier `[DEGRADED]` when a
majority of decisions fell back (README `:60–66` `[INTERNAL]`).

### 2.5 The RAN-first order matters most where budget is scarce

Because the per-seed budget can be far smaller than the population, an augmented tier can fall back on most
ticks and still be "configured." The H4 asserters wired at construction (`provenance.py:60–64`,
`_h4:71–79` `[INTERNAL]`) and `assert_tier_ran` (`validity.py:31–39` `[INTERNAL]`) exist precisely to keep
a mostly-fallback run from being read as a working augmented run. The handoff flags DGA-W3 as the tier
"where H4 fallback risk is highest" (handoff `:314`; TAXONOMY §4 DGA-W3 `[INTERNAL]`).

## 3. The three empirical priors (reported as priors)

The handoff lists three "headline empirical priors (from earlier tiny-scale runs)" and is explicit that
they "tell you where signal is likely" — orientation, not measured deliverables (handoff `:49–51`
`[INTERNAL]`; TAXONOMY §2 worked readings `[INTERNAL]`). They are reproduced here with that framing intact.
**These are priors, not results of any run performed for this project; no numeric metric, seed, or verdict
is attached beyond what the source documents themselves state qualitatively.**

### 3.1 Schelling — *positive* (prior)

SCH × P2 × L0/L1 × PE-SEG → **MOVED, controls pending**. The prior is that the live-LLM index-picker
changed segregation dynamics beyond noise; the WHY gate (the informed control) is still owed (handoff
`:50`; TAXONOMY §2 "Schelling, positive" `[INTERNAL]`). *Reading:* a within-model modeling result, not a
boundary one — and, crucially, still INCONCLUSIVE until the best-response-mover informed control is
registered (component 02). Schelling is the strongest-Invariant-I case (a small discrete legal set), which
is why the protocol runs it first (Schelling 1971 grounds the segregation phenomenon).

### 3.2 Sugarscape — *null* (prior)

SUG × P2 × L0 × PE-INEQ → **did not MOVE**. The prior is that the thin index-picker did not shift the
wealth outcome beyond seed noise (handoff `:50`; TAXONOMY §2 "Sugarscape, null" `[INTERNAL]`). *Reading:*
cognition at this altitude does not beat market structure here — consistent with the Gode–Sunder (1993)
theme that market structure can substitute for individual rationality — and a reason to *raise altitude*
(P3–P5), not to prompt-tune (TAXONOMY §2 `[INTERNAL]`). A null is an honest, publishable result.

### 3.3 ZI — *negative* (prior)

ZI × P2 × L1 × PE-EFF → **MOVED wrong-way / failed WHY**. Because ZI-C is *already* the random control, the
LLM has almost nothing to beat and the informed control (a GD/ZIP adaptive trader) is still owed (handoff
`:50–51`; TAXONOMY §2 "ZI, negative"; GLOSSARY `[INTERNAL]`). *Reading:* the near-vacuous Invariant I at a
continuous price range makes ZI the weakest within-model cell; its value is as a **contamination-bar
calibrator**, not a discovery claim (TAXONOMY §2 `[INTERNAL]`). This is why the protocol runs ZI last.

### 3.4 What the priors are for

Together the priors order the program: run where Invariant I is strongest and a positive prior exists
(Schelling), treat the null (Sugarscape) as a reason to raise altitude, and treat the negative (ZI) as a
calibration cell. The standing status of *all three* is **INCONCLUSIVE** at the WHY gate until their
informed controls are registered — the priors say where signal is *likely*, not where it is *established*
(component 02 §6; component 04).

## 4. Findings (RQ3)

1. The stub-first → cheap-model protocol is coded and safe-by-default: zero-spend stub and smoke
   (`runner.py:112–148` `[INTERNAL]`), then a gated live path requiring `--confirm` + per-tier `--budget`
   with no silent egress-open (`run-live.sh:47–86` `[INTERNAL]`).
2. Budget is split across ≥6 seeds and results are reported as distributions plus an S4 verdict, never a
   single number (`runner.py:29–32`; handoff `:145–146` `[INTERNAL]`).
3. The dominant failure mode is the **fallback storm** — a richer prompt on a weak model raises the
   fail-closed rate and contaminates the result; the guardrail is a bare indexed prompt, a watched
   `fallback_rate`, and the `genuine_failure_share`/`[DEGRADED]` distinction (handoff `:108–110`;
   `validity.py:42–62` `[INTERNAL]`).
4. The three priors (Schelling positive, Sugarscape null, ZI negative) are orientation from earlier
   tiny-scale runs; each remains **INCONCLUSIVE** at the WHY gate, and no new run is performed here.

---

## References

Gode, Dhananjay K., and Shyam Sunder. 1993. "Allocative Efficiency of Markets with Zero-Intelligence Traders: Market as a Partial Substitute for Individual Rationality." *Journal of Political Economy* 101 (1): 119–137. https://doi.org/10.1086/261868.

Schelling, Thomas C. 1971. "Dynamic Models of Segregation." *The Journal of Mathematical Sociology* 1 (2): 143–186. https://doi.org/10.1080/0022250X.1971.9989794.
