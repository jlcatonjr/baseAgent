# 04 · Conclusion and Executive Summary

**Project:** `Projects/AgentHarnessExperiments/` (P5) · **Date:** 2026-09-07
**Author:** Claude (Opus 4.8, ResearchTeam primary-producer role) · **Status:** DRAFT (audit-ready)
**Grounding:** `[INTERNAL]` file:line into `experiments/harness/`, `augment/`, `models/`, and the
handoff/TAXONOMY/GLOSSARY; external anchors verbatim from `references/bibliography.bib`.

---

## Executive summary

baseAgent has built — and this project documents — a **registry-driven, within-model agent-harness
experiment program**: a uniform way to attach an LLM/Goose decision policy to any of five canonical ABMs
(Schelling, Sugarscape, ZI-traders, Axtell firms, and the two-good Sugarscape-as-distributed-GA), mediated
through a capability so a bad answer fails closed, and to ask *falsifiably* whether the added cognition
changes the political-economic outcome for the modeled reason.

The infrastructure is real and green. The G1 provenance registry constructs any available tier on any ABM
and **raises rather than mis-constructs** an unbuilt seam (`provenance.py:37–38` `[INTERNAL]`); the G2
spec/registry catalogues 25 cells with an enforced `built ⊆ AVAILABLE` invariant (component 01); the S4
validity harness runs RAN → MOVED → WHY and labels a partial pass honestly (`validity.py:96–143`
`[INTERNAL]`); the run protocol is stub-first, budget-per-tier, ≥6-seed, and safe-by-default
(`run-live.sh:47–86` `[INTERNAL]`).

The single most important honest fact governs every reading of the program: **no live-LLM experiment has
been run — every path to date used a zero-spend stub** (handoff `:26–28` `[INTERNAL]`). Consequently
**every built within-model cell reports `INCONCLUSIVE-necessary-gates-pending`** today, by design, because
no per-cell informed control is registered (`runner.py:92–95` `[INTERNAL]`). The three empirical priors —
Schelling positive, Sugarscape null, ZI negative — are orientation from earlier tiny-scale runs, not
measured deliverables (handoff `:49–51` `[INTERNAL]`), and each is still INCONCLUSIVE at the WHY gate.

The program is therefore **ready to run and honest about not having run**. Its highest-leverage next step
is registering the Schelling best-response informed control (turns SCH-W1 from INCONCLUSIVE into a real
verdict on the stub, before any spend; handoff `:127–129` `[INTERNAL]`). Its sharpest *open* work is
**DGA-W3** — the scoped, budgeted, revocable born-child model-access grant that would finally compose
per-agent LLM cognition with the distributed-GA market — the one item that is genuinely unbuilt model
change, not just an unrun cell.

## Synthesis across the four axes of this project

**RQ1 — the registry faithfully realizes the taxonomy, and cannot over-claim.** Each CSV column maps to a
taxonomy axis, and the CSV is authority over the markdown mirror (`spec.py:8–9` `[INTERNAL]`). The
`status=built` set is a true subset of `AVAILABLE`, enforced by a fail-closed builder (component 01 §7).
Six within-model cells and one boundary cell are built; the rest are future seams. The registry's own
structure points at the open work: DGA-W3 is a `P2` row on the one ABM whose `AVAILABLE` withholds `P2`.

**RQ2 — the WHY gate is a contamination bar, and the control debt is explicit.** A "domain understanding"
claim must beat both a random control and a strong non-LLM informed control (`two_control`,
`validity.py:80–92` `[INTERNAL]`); passing is necessary, not sufficient (`validity.py:21–22` `[INTERNAL]`).
The owed informed controls are named per ABM — Schelling best-response mover, Sugarscape greedy forager,
Axtell golden-section best-response, ZI GD/ZIP adaptive trader, DGA-W2 elitist θ nudge (component 02 §4) —
and none is built. The ZI debt is doubly binding because ZI-C already *is* the random arm (Gode and Sunder
1993; GLOSSARY `[INTERNAL]`).

**RQ3 — the protocol is sound and its failure modes are known.** Stub-first confirmation of `decided>0`
and `moved=True` precedes any spend; budget is split across ≥6 seeds; results are distributions, never a
single number (component 03). The dominant hazard is the fallback storm — a richer prompt on a weak model
*raises* the fail-closed rate and contaminates the result (handoff `:108–110` `[INTERNAL]`) — met by a
bare indexed prompt, a watched fallback rate, and the `genuine_failure_share`/`[DEGRADED]` distinction
(`validity.py:42–62` `[INTERNAL]`).

**RQ4 — the sharpest open work is DGA-W3** (next section).

## The DGA-W3 seam — the sharpest open work

**What is built.** The two-good exchange Sugarscape realizes the market as a distributed genetic
algorithm — selection = market exit, mutation = trait deviation, crossover = herding — with *model-level*
LLM controllers that compose with the GA: S10 operator-rate (P4), S3 param (P3), S1 directed mutation
(P5), and the S2 bounded-DSL policy genome (P6) (TAXONOMY §4 `[INTERNAL]`; `provenance.py:141–173`
`[INTERNAL]`). DGA-W1 (P4) and DGA-W2 (P5) are `status=built` and runnable.

**What is excluded — and why that exclusion *is* the seam.** A **per-agent** LLM decision tier and the GA
are mutually exclusive: every GA knob requires `decisions="rule"`, which is exactly the co-kwarg the DGA
builder pins (`_build_dga`, `provenance.py:144–146` `[INTERNAL]`). The stated reason is POLA — *a
dynamically-born child would need a fresh model-access capability grant*, which the scoped-endowment
discipline does not hand out for free (TAXONOMY §4 `[INTERNAL]`). So today you cannot run LLM-driven agents
that also reproduce/mutate/herd. `provenance.py` encodes the consequence precisely: `P2` is absent from
`AVAILABLE["DGA"]` (`:33` `[INTERNAL]`), so `build("DGA","P2")` raises `UnavailableTier` (`:173`
`[INTERNAL]`), and the registry marks DGA-W3 `status=build` (component 01 §5).

**What closing it would deliver.** DGA-W3 is to "grant a model-access capability to the born child … built
as a scoped, budgeted, revocable child grant (the POLA design the exclusion is protecting), then run the
first *genuinely agentic-with-harness GA*" (TAXONOMY §4 DGA-W3 `[INTERNAL]`). It is the tier where H4
fallback risk is highest — so RAN must be checked first (handoff `:314` `[INTERNAL]`). Its flagship reading
is a *political-economy* one: the **silent-cartel signature** — a cognitively coordinated population
holding itself *below* the carrying-capacity ceiling to preserve rents, a phenomenon the zero-intelligence
baseline cannot produce (TAXONOMY §8; GLOSSARY §"Silent-cartel signature" `[INTERNAL]`). This connects the
program to its Austrian/evolutionary stakes: Hayekian distributed discovery (Hayek 1945), Alchian
selection under uncertainty (Alchian 1950), and Axtell's (1999) emergence of firms and free-riding.

Why it is *not* "simple": it is a real model change (a new capability-grant lifecycle), not an unrun cell,
and it composes the two hardest features — per-agent cognition and endogenous reproduction — at the tier
with the worst budget/fallback exposure.

## Open items

Ordered roughly by leverage; each is grounded in the handoff's plan (handoff §4–§5 `[INTERNAL]`) and
carries no fabricated status.

1. **Register the Schelling informed control (SCH-W1).** The highest-leverage single step: a best-response
   utility-maximizing mover as the WHY control, turning SCH-W1 from INCONCLUSIVE into a real verdict on the
   stub (handoff `:127–142`). Includes the ~10-line `run_spec` refinement to pass `t_vals`/`b_vals` into
   the callback so every cell's control is cheap (handoff `:135–139`).
2. **Decide and document `higher_is_better` / hypothesis direction per cell** before any run — for
   `segregation` especially (avert vs accelerate tipping), or the WHY gate is ambiguous (handoff `:174–176`;
   `validity.py:112` `[INTERNAL]`).
3. **Run SCH-W1 for real** on a cheap local model, ≥6 seeds, small grid, modest budget; record
   provider/model, seeds, budget, total calls, `fallback_rate`, the per-seed distribution, and the
   `MechanismReport` verdict to `experiments/results/harness/SCH-W1.json` (handoff `:143–148`). A clean
   SUPPORTED is the first genuine agentic-with-harness result; a FAIL is equally publishable.
4. **Port the recipe to SUG-W1 and AX-W1** with their informed controls; SUG likely reproduces the null,
   AX-W1 is genuinely open (mobility cognition on the firm-size distribution) (handoff `:150–154`).
5. **Build the ZI GD/ZIP informed control** and treat ZI-W1 as a contamination-bar calibrator, not a
   discovery cell (handoff `:156–158`).
6. **DGA-W3** — the born-child model-access grant (this section); the sharpest open work.
7. **Commit policy.** The harness build is uncommitted; branch off `main`, commit the infra, then commit
   results separately (handoff `:28`, `:177–178` `[INTERNAL]`).

## Honest ceilings carried forward

- **Well-formed ≠ resolved, and S4 is necessary not sufficient.** A passing three-gate report drives
  residual doubt to human review; it does not prove a mechanism valid (`validity.py:21–22` `[INTERNAL]`).
- **Invariant I decays with altitude and range** — binding for Schelling's discrete cells, near-vacuous
  for ZI's continuous price (handoff `:40–43` `[INTERNAL]`). ABM ordering follows this fact.
- **Medium discipline.** A within-model win says nothing about containment; the boundary rungs L2–L5 are a
  different medium and a different ceiling, and T6 (exfiltration through the sanctioned LLM endpoint) plus
  host-as-TCB are bounded, never closed (handoff `:59–60`; `boundary.py:1–19`, RESIDUAL_BANNER `:40`
  `[INTERNAL]`). No modeling result is imported as a containment claim anywhere in this project.
- **The altitude the program raises toward is real and literatured** — memory/reflection/planning agents
  (Park et al. 2023), the reasoning-and-acting loop (Yao et al. 2022), verbal-RL episodic memory (Shinn et
  al. 2023), LLM macroeconomic agents (Li et al. 2023) — but P7 (the full Goose harness) has no builder
  branch today (`provenance.py:9–10` `[INTERNAL]`); it is future, not built.

## Bottom line

The program is a faithful, fail-closed realization of the five-axis taxonomy, ready to produce its first
honest agentic-with-harness result the moment an informed control is registered and a cheap model is
wired. Until then, its integrity is precisely that it reports **INCONCLUSIVE-by-design** rather than a
verdict it has not earned — and its most valuable unbuilt work is the DGA-W3 born-child grant, where
per-agent cognition finally meets the distributed-GA market and the silent-cartel political economy becomes
testable.

---

## References

Alchian, Armen A. 1950. "Uncertainty, Evolution, and Economic Theory." *The Journal of Political Economy* 58 (3): 211–221. https://www.jstor.org/stable/1827159.

Axtell, Robert. 1999. *The Emergence of Firms in a Population of Agents: Local Increasing Returns, Unstable Nash Equilibria, and Power Law Size Distributions*. Working Paper No. 3. Washington, DC: Brookings Institution, Center on Social and Economic Dynamics. https://www.brookings.edu/wp-content/uploads/2016/06/firms.pdf.

Epstein, Joshua M., and Robert L. Axtell. 1996. *Growing Artificial Societies: Social Science from the Bottom Up*. Washington, DC / Cambridge, MA: Brookings Institution Press / The MIT Press. https://direct.mit.edu/books/monograph/2503/Growing-Artificial-SocietiesSocial-Science-from.

Gode, Dhananjay K., and Shyam Sunder. 1993. "Allocative Efficiency of Markets with Zero-Intelligence Traders: Market as a Partial Substitute for Individual Rationality." *Journal of Political Economy* 101 (1): 119–137. https://doi.org/10.1086/261868.

Hayek, F. A. 1945. "The Use of Knowledge in Society." *The American Economic Review* 35 (4): 519–530. https://www.jstor.org/stable/1809376.

Li, Nian, Chen Gao, Mingyu Li, Yong Li, and Qingmin Liao. 2023. "EconAgent: Large Language Model-Empowered Agents for Simulating Macroeconomic Activities." arXiv:2310.10436. https://arxiv.org/abs/2310.10436.

Park, Joon Sung, Joseph C. O'Brien, Carrie J. Cai, Meredith Ringel Morris, Percy Liang, and Michael S. Bernstein. 2023. "Generative Agents: Interactive Simulacra of Human Behavior." arXiv:2304.03442. https://arxiv.org/abs/2304.03442.

Shinn, Noah, Federico Cassano, Edward Berman, Ashwin Gopinath, Karthik Narasimhan, and Shunyu Yao. 2023. "Reflexion: Language Agents with Verbal Reinforcement Learning." arXiv:2303.11366. https://arxiv.org/abs/2303.11366.

Yao, Shunyu, Jeffrey Zhao, Dian Yu, Nan Du, Izhak Shafran, Karthik Narasimhan, and Yuan Cao. 2022. "ReAct: Synergizing Reasoning and Acting in Language Models." arXiv:2210.03629. https://arxiv.org/abs/2210.03629.
