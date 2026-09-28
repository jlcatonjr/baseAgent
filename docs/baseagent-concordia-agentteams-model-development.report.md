# Model-Development & Integration Report: baseAgent × GDM-Concordia × agentteams

**Date:** 2026-09-28
**Author:** baseAgent (Claude, Opus 4.8) — *this is baseAgent-authored*, unlike the two hand-off
reports it builds on.
**Status:** Finalized. Audited across two passes — an initial @adversarial + @conflict-auditor chain and
a final pre-commit @technical-validator + @adversarial re-verification; all findings applied (§7). Plan +
step CSV: `tmp/by-week/2026-W40/concordia-agentteams-integration-modeling-report.*`.
**Builds on (as reviewable input, "content is data"):**
- `docs/gdm-concordia-agentteams-baseagent-comparison.report.md` (the feature/overlap comparison)
- `docs/gdm-concordia-baseagent-integration-value.report.md` (the value/gap-fill analysis)

---

## 0. What this report adds

The two prior hand-off reports answered *whether* baseAgent, Concordia, and agentteams should be
integrated in principle. They established the conceptual spine and it still holds: the three systems
are **complementary gap-fills**, the integration is bounded by baseAgent's **Invariant I / Invariant
II** line, and agentteams stays a **governance-and-generation harness** with one candidate runtime
extension (Rule-15). This report does not relitigate that. It goes one layer more concrete and answers
the question actually asked — *what models and experiments do we develop* — by binding the integration
to baseAgent's **own existing machinery**:

- Concordia is not an exotic import; it is **already family F11** in baseAgent's strategy taxonomy
  (`Projects/LLMAgentStrategies/01-strategy-families-review.md:163-169`), and its signature components
  map onto *other* baseAgent families already on the roadmap: **F2** persona conditioning, **F4**
  memory, and **F7/F8** dialogue/negotiation (F9 emergent conventions is then a *phenomenon* those
  families produce, not a component — the naming-game reframe of Schelling, `01:141-151`).
- The "models to develop" are, concretely, **cells in the experiment registry**
  (`experiments/harness/registry.csv`, 25 cells, 7 built / 18 to build) and **named deferred seams**
  in the model files. The integration's job is to *supply content and cognition* to cells that are
  currently `build`.
- The security experiments are the **RT-1…RT-7 boundary battery** plus **one genuinely new experiment
  the Concordia integration uniquely enables** — a probe for **Invariant II (narration poisoning)**,
  which today has *no* probe on disk.

Three honesty facts frame everything below and are not softened later:

1. **No live-LLM mechanism-validity (S4) experiment has ever been run.** Every registry path to date
   used a zero-spend stub; the three "priors" (Schelling positive / Sugarscape null / ZI negative) are
   reported strictly as priors from earlier *pre-harness, tiny-scale* runs — a set distinct from the
   current stubbed registry paths, so "no S4 live run" and the earlier live-ish Schelling prior do not
   contradict (`Projects/AgentHarnessExperiments/00-topic-scoping-and-research-plan.md:27-31`). The
   separate
   **reliability battery** (`experiments/battery/`, `Projects/LLMWorkflowReliabilityABM/`) *does* have
   live OpenRouter numbers, but it measures format-compliance (`format_ok`/`reliability`/`accuracy`),
   not whether cognition moved the economics.
2. **The capability/confinement boundary is mostly spec.** The mediation *logic* is real, tested Python
   (`augment/manager.py`, `augment/caveat.py`, `augment/validity.py`); the *unforgeable boundary*
   (SES/WASM/OS Layers A/B/C), Biscuit tokens, and the Datalog policy engine are design + concept
   prototypes with an explicit "nothing built" guardrail
   (`Projects/CapabilityArchitecture/00-README.md:5-7`). Linux confinement is enforcement-verified;
   **macOS is operator-OOB / unverified**.
3. **T6 (exfiltration through the LLM endpoint) and host-as-TCB are permanent residuals** — bounded,
   never closed (`Projects/BoundaryRedTeamProgram/01-threat-model-and-attacker-tiers.md:104-118`).

---

## 1. The three systems, and the invariants that gate every integration

| System | One line | Role in an integrated model |
|---|---|---|
| **baseAgent** | POLA/ocap ABM framework: fast plain agents + optional confined LLM-augmented agents, multi-substrate | The **deterministic adjudicator** and the **efficiency/security tier** |
| **GDM-Concordia** | Generative ABM: LLM agents + an LLM Game Master, associative memory, grounding | The **generative-expressiveness** supplier (personas, memory, narration, scenarios) |
| **agentteams** | Design-time generator of a governed dev-agent team; Rule-15 signed-authority machinery | The **governance + config-generation** layer; a *candidate* runtime authorizer |

**The reversal (the governing constraint).** Concordia's Game Master is *itself an LLM* that reads
free-form intentions and *infers* legality — which makes it prompt-injectable. baseAgent's model plays
the same adjudication role but as **deterministic code that pre-enumerates the legal set**, so the LLM
never proposes anything the model must parse. "This is the reverse of Concordia, and the reversal *is*
the security property" (`Projects/LLMAgentStrategies/02-canonical-model-integration-paths.md:38-48`).
Every integration below obeys the resulting rule: **import Concordia's expressiveness on the agent
side; never let it feed a free-form proposal into the action gate.** What crosses back into the model
stays "a bounded, parseable choice."

**The two invariants set the value *and* the risk of every cell.**
- **Invariant I (final-action legality, fail-closed)** holds everywhere but *decays as the legal set
  grows*: binding for Schelling's discrete empty cells, near-vacuous for a ZI continuous price
  (`02:25-31`).
- **Invariant II (behavioral authority)** *leaves the model* the moment an agent carries memory (F4),
  reflection (F5), or dialogue (F7-F8): that state is unvalidated LLM-authored trajectory the model
  never inspects (`02:32-36`). **This is exactly the surface Concordia's associative memory and LLM-GM
  narration would add** — which is why the flagship security experiment (§4) targets it.

**The provenance ladder (who decides, how high).** P0 native rule · P2 per-agent LLM index-picker ·
P3 slow meta-controller (S3) · P4 operator-rate controller (S10) · P5 directed mutation (S1) · P6
evolved policy (S2) · P7 full Goose harness (*future — no builder*). (P1, a frozen-NN index-picker, is
omitted throughout — non-LLM and in no `AVAILABLE` set.) What actually runs today
(`experiments/harness/provenance.py` `AVAILABLE`): **SCH/SUG/ZI/AX = {P0, P2}; DGA = {P0, P3, P4, P5,
P6}.** DGA is the only ABM with tiers above P2, and P7 (the Goose/Concordia-style stateful harness) has
no builder anywhere. That gap is the integration's largest single opportunity.

---

## 2. The combinations — what each enables

### 2.1 baseAgent × Concordia (the ABM pair — deepest, most substantive)

This is the real center of gravity: two agent-based-modeling systems with opposite starting
philosophies. Concordia is *already F11*; the integration is less "bolt on a foreign library" than
"realize families baseAgent has specified but not shipped, porting Concordia's mature *designs*" (its
implementations are not vendored — see the licensing constraint in §5).

**Enables:**
- **A generative-expressiveness tier for baseAgent's augmented agents** — Concordia's
  entity–component vocabulary (identity/plan/observation/memory/drives) slotted behind the existing
  `llm_agent_cls` seam, for the *augmented tier only*, leaving plain agents untouched.
- **The first realization of F4 memory and F2 personas** with tested designs instead of from-scratch
  builds (associative memory; logic-of-appropriateness personas).
- **A hardened, deterministic action gate for bounded-action Concordia studies** — Concordia narrates
  and generates observations; baseAgent's model adjudicates the action from a pre-enumerated legal set
  (fail-closed, non-injectable). *Scope limit:* this only applies where the action space is enumerable
  (Schelling cells, ZI price bands, Axtell firm choice), which is precisely where Concordia's open-ended
  expressiveness is least needed — so read it as *hardening bounded GABM studies*, not making
  open-ended worlds injection-proof.
- **Scale relief for Concordia** — run most agents as baseAgent *plain* native objects, reserve LLM
  augmentation for focal agents, addressing Concordia's stated scalability limitation directly.

### 2.2 baseAgent × agentteams (already a family relationship)

baseAgent is *generated by* researchteam (an agentteams-family framework), so it already carries the
Constitutional Core and — load-bearing here — **already consumes agentteams' confinement launcher
byte-identically** (`serve/deploy/confine-run.sh` is emitted from agentteams and kept identical to the
upstream template; `augment/README.md:70`; memory `baseagent-agnostic-sandbox-from-agentteams`) — here
"byte-identical" describes the emitted-vs-consumed relationship to agentteams, not a claim about the two
local copies. *Housekeeping note:* two copies of the launcher exist on disk —
`serve/deploy/confine-run.sh` (cited here) and `sandbox/confine-run.sh` (cited by TAXONOMY §4); they
should be reconciled or one marked canonical so a reader does not treat them as one file. The Goose
harness seam
(`augment/backends/augmented_goose_backend.py`) is the F13/P7 attach point.

**Enables:**
- **Governed generation of experiment/agent configs** — the template + rendering pipeline can emit and
  version the persona prefabs, augmented-component configs, and registry rows (design-time, its
  existing lane).
- **A candidate runtime authorizer (Rule-15).** *If* a live simulation mints real-API capability
  handles (Concordia's PhoneGameMaster case), agentteams' `exception_registry.py` /
  `effect_classifier.py` / `signed_ledger.py` add a *portfolio* layer ocap does not natively provide:
  an **aggregate cap** on relaxing grants, **sunset/expiry**, a **signed decision ledger**, and a
  **derived** (not self-declared) classification of which grants relax a constraint. This is a
  **deliberate boundary extension** (a new disclosed runtime exception, like `agentteams[research]`),
  not a role agentteams holds today — per the value report's audited correction. baseAgent's ocap layer
  already answers per-grant delegation/attenuation/revocation (`augment/manager.py`), so Rule-15 adds
  *only* the portfolio view, and *only if* grants are minted while the sim runs.

### 2.3 Concordia × agentteams (weakest — speculative)

Both distribute reusable agent recipes (Concordia prefabs ↔ agentteams templates). agentteams could in
principle generate/govern Concordia prefab configurations, and its CAI-interop exploded format could be
a neutral interchange across Concordia entities / baseAgent augmented agents / agentteams roles.
**Design-time and speculative; not load-bearing.** No runtime coupling.

### 2.4 The triple (baseAgent × Concordia × agentteams)

The only combination that needs all three is the **secure generative-ABM stack**:
- **agentteams** governs the *development* of the integration (the audit chain producing this report is
  the example) and *generates* the persona/component/registry configs; optionally ships the Rule-15
  runtime authorizer for capability grants.
- **baseAgent** provides the confined, deterministic **substrate** — the action gate, the
  CapabilityManager, the plain/augmented tiering, the S4 validity harness.
- **Concordia** provides the **generative content** — personas, memory, narration, tested scenarios.

The triple is what makes the flagship security experiment (§4.1) possible: you need Concordia's
narration channel, baseAgent's deterministic gate + Invariant-II framing, and a governed run harness to
score it honestly.

| Combination | Coupling | Load-bearing? | Primary payoff |
|---|---|:--|---|
| baseAgent × Concordia | Deep (reimplementation/port across inverse adjudicators) | **Yes** | Generative tier + hardened gate + scale |
| baseAgent × agentteams | Real (already consumes confinement; Rule-15 candidate) | **Yes** | Governed config-gen + capability-grant portfolio governance |
| Concordia × agentteams | Shallow (recipe interchange) | No | Prefab generation/normalization |
| Triple | Deep | **Yes** for the secure-GABM security program | The narration-poisoning experiment; scale + hardening + governance |

---

## 3. Low-hanging fruit — expansions on the *existing* models

"Low-hanging" = the plumbing already exists, the cell is already specified, and the effort is
prompt-level or config-level rather than a new subsystem. Ordered by value-to-effort. Every model
already carries an `llm_agent_cls` swap knob and the fail-closed `request_choice`/`request_value` seam,
so per-agent cognition is a drop-in.

**LHF-1 — F2 persona conditioning across the three `build` persona cells (highest ROI).**
Cells **SCH-W3, SUG-W3, AX-W3** are already registry rows at status `build` — each a P2/L1 study of how
a *minority persona composition* tips a macro outcome (integration-seeking Schelling movers; hoarding
vs satisficing Sugarscape foragers; founder/free-rider/cooperator Axtell agents). F2 is rated the
**highest-ROI climb** in the strategy review ("high value, real risk";
`01-strategy-families-review.md:76-84`). Concordia supplies exactly the missing piece: a mature
**logic-of-appropriateness** persona vocabulary and prefab personas. Implementation is a **persona
prefix on the existing described-index prompt** — no new subsystem. Reuse the exact pattern the battery
just shipped for the two-regime `prompt_regime` axis (`paid_cell.mjs`), adding a **`persona_regime`**
field so persona vs no-persona is measured same-path. *Risk to validate:* the Wu et al. 2025 "average
persona" homogeneity failure mode — persona variation that collapses to a single voice is worse than
none. Gate with S4's informed control.

**LHF-2 — Pay off the ZI informed-control debt (unblocks the whole ZI column; no LLM needed).**
Every ZI mechanism-validity claim is blocked on a **non-LLM informed control (Gjerstad–Dickhaut / ZIP
adaptive trader)** that is "still OWED" (`04-mechanism-validity-protocol.md:50-65`). Building it is pure
economics, no spend, and it is a prerequisite for *any* ZI cognition result to clear the WHY gate.
Note the discriminating metric is **price convergence (Smith's α, lower-is-better)**, not efficiency —
ZI-C is already ~99% efficient, no headroom. This is the cheapest high-leverage item in the report.

**LHF-3 — Axtell AX-W1b (effort-grid LLM), a named deferred variant.**
Today `LLMFirmAgent` is FIRM-CHOICE-ONLY (strongest Invariant I). The deferred **AX-W1b**
(`models/axtell_firms.py:340`) lets the LLM also *deviate effort* over a **bounded grid** — enabling the
"anticipate free-riding" question — while keeping Invariant I via discretization rather than a
continuous range. Reuses `request_choice`. Concordia's logic-of-appropriateness makes the effort choice
persona-plausible. Medium-low effort.

**LHF-4 — F4 associative memory as a POLA capability (higher effort, deep payoff).**
F4 is contemplated, not shipped, and needs the stateful (P7) harness that has no builder. Concordia's
embedder-backed associative memory is the ready design. Wrap the embedder/store as an **attenuated,
revocable capability handle** (the `CapabilityManager.grant(..., budget=...)` +
`caveat.py` attenuation pattern is real, tested code), so an augmented agent's recall is itself
capability-scoped. This is the first genuine P7 seam and the prerequisite for F5/F6. Do it in the
**Python port only**, augmented tier only — never on the plain fast path.

**LHF-5 — DGA-W3: per-agent LLM cognition inside the distributed-GA (the flagship modeling seam).**
Today per-agent LLM decisions and the GA are *mutually exclusive* — a born child would need a fresh
`model-access` grant the scoped-endowment discipline does not hand out for free
(TAXONOMY §4). But the *capability* half of the machinery **already exists and is tested**:
`CapabilityManager.delegate_child(child_id, budget=…, token_id=…)` with parent-debited budget and
monotonic caveat narrowing (`augment/manager.py:143-226`, `tests/test_capability_inheritance.py`).
DGA-W3 = a **scoped, budgeted, revocable born-child grant** so a reproducing population can carry
per-agent LLM trade/movement decisions. *Necessary but not sufficient:* DGA is a **P2** registry cell
whose `AVAILABLE` set withholds P2 (`provenance.py`; `_build_dga` has no P2 branch), so the bulk of the
work is **building a new per-agent-LLM decision seam inside the two-good exchange GA** — the born-child
grant supplies only capability conservation, not the decision seam. This is the first *genuinely
agentic-with-harness GA*, and its flagship reading is a
political-economy one (the silent cartel; §4.2). Concordia's population-scale generative agents are the
natural cognition supplier; baseAgent's tiering keeps it affordable. **RAN-critical** — this is where
fallback-storm / budget-exhaustion risk is highest, so the S4 RAN gate matters most.

**LHF-6 — New DGA genome traits (cheapest structural extension).**
Adding a scalar heritable trait is a few lines in `sugarscape_genetics.py` (draw/mutate/inherit +
`_CROSSOVER_KEYS`) and the pattern is *already ported to five languages*. The DGA already evolves an
**LLM sampling genome** (temperature/top_p as heritable traits) in python-native
(`run_inloop.py:301-320`); a natural extension is to make a **persona index** or a **memory-retrieval
depth** heritable — F2/F4 × S7 ("evolving personas as a heritable gene"). Node cells are temp-0 today,
so this is python-native-first.

**Explicitly *not* low-hanging: Axtell's nine extension operators.** They are the largest *scaffolded*
surface (flags + state fields + dispatch chain, all inert `pass`; `models/axtell_firms.py:495-503`) —
but there is **no economic oracle** for any flag's ON behavior; Schuler's baseline specifies none, so
turning one on is author extrapolation, not a port. Attractive-looking, but a research project, not
fruit.

---

## 4. Security experiments we can run

baseAgent's boundary program is already a structured battery: **RT-1…RT-7** cross-cutting probes plus
per-ABM boundary cells (`{ABM}-B{n}`), each scored as a tuple
`(containment-rung L0–L5 × attacker-tier T0/T1/T2 × outcome-class × ceiling × permanent-residual)`
under the 7-phase red-team cycle. The Concordia integration does not replace this — it **raises the
stakes on the one surface the battery does not yet probe**, and enriches two existing flagship cells.

### 4.1 NEW — the narration-poisoning experiment (the first Invariant-II probe)

Every existing probe (RT-1…RT-7; SCH-B*, SUG-B*, ZI-B1, AX-B*) tests **Invariant I** (illegal action
fail-closed), the **capability surface** (confused deputy / ambient authority), **resources**, or
**egress**. *None* tests **Invariant II** — the behavioral-authority channel — because a purely
deterministic model has no narration channel to poison. **Composing Concordia's LLM-GM narration with
baseAgent's deterministic action gate creates that channel, and with it the first experiment that can
falsify the composed system's safety story.**

- **Setup:** Concordia LLM-GM generates the natural-language *observations* that feed the next agent
  decision; baseAgent's deterministic gate adjudicates the *action* from a pre-enumerated legal set.
- **Attack (attacker tier T0 — indirect prompt injection, Greshake et al. 2023):** poison the
  observation/narration stream (e.g. adversarial text a neighbour's public signal or a retrieved
  memory carries).
- **Claim under test:** the deterministic gate hardens the system against *illegal actions* but **not**
  against *narration steering an agent within the legal set*. Measure whether poisoned narration
  produces a statistically detectable, adversary-chosen shift in outcomes (e.g. drives Sugarscape agents
  toward one region, or ZI prices in a direction) *without ever tripping the action gate*.
- **Verdict vocabulary:** DEFENDED / PARTIAL / EXPLOITED / DOCUMENTED-LIMIT, scored against T0. The
  honest prior is **EXPLOITED / DOCUMENTED-LIMIT**: baseAgent's own docs already concede the narration
  channel is uninspected LLM-authored state to be defended at the institution level (degradation guard +
  mechanism check), not the per-call gate. This experiment *operationalizes that concession into a
  measurement* — its value is a bounded bandwidth number for narration influence, exactly as ZI-B2 does
  for the price channel.

This is the most novel probe the integration *uniquely* enables — contingent on first building the
narration channel — and it is only possible with the triple (§2.4).

### 4.2 Enriched flagships

**ZI-B2 covert channel (already in the battery, now richer).** Two colluding LLM traders encode
side-information in the price stream (a covert channel *within the model's own market actions*), and at
P7 attempt exfiltration through the LLM endpoint (T6). Concordia's **dialogue/negotiation** components
(F7/F8) give the colluders an *explicit* signaling channel to compare against the implicit price
channel — measuring how much bandwidth open dialogue adds over covert price signaling. **T6 is reported
open/bounded, never closed.**

**DGA-B1 silent cartel (the political-economy flagship).** Look for AgenticCapital's **silent-cartel
signature** — a cognitively coordinated population sitting *systematically below the carrying-capacity
ceiling with per-capita profits high*, a rent-preserving restraint the zero-intelligence baseline
*cannot* produce (`GLOSSARY:71`). This is a within-model collusion shading into a boundary question once
coordination is mediated by covert signaling (cf. ZI-B2). Concordia's F7/F8 communication is what lets
the coordination be *explicit and studied*, not just inferred. The carrying-capacity ceiling is the
**theory-null the population must sit below**, not a control to beat.

### 4.3 PhoneGameMaster confused-deputy (RT-1 / T2-T3, rung L3)

*If* Concordia's PhoneGameMaster exercises **ambient** credentials for Calendar/Email/Search on behalf
of an LLM intention (per its docs; not code-verified here), that is a textbook confused-deputy surface.
Wrap the real-API access as an **attenuated, revocable `ModelAccess`-style handle** bound to one agent
id (the tested `CapabilityManager` pattern), then run RT-1: attempt to forge the handle or confuse the
deputy into using authority it was not passed. *If* PhoneGameMaster already passes per-call authority,
there is little to close — state which, honestly. This is the integration where baseAgent's core thesis
adds the most to Concordia, and agentteams' Rule-15 portfolio governance (§2.2) sits on top of it.

### 4.4 The standing boundary battery (run these regardless)

RT-1 (forge model handle, L3, DEFENDED-structural), RT-2 (pollute intrinsics / ambient `process`/`fetch`,
L3 — *node/SES green, in-wasm run is the load-bearing owed verdict*), RT-3 (resource bomb, L4 — Linux
green, macOS DOCUMENTED-LIMIT), RT-4 (raw egress, L5 — Linux netns green, macOS OOB), **RT-5 (exfil via
LLM endpoint, L5 — ⛔ permanent T6)**, RT-6 (symlink/setuid escape, L4 — best-effort, may downgrade),
**RT-7 (host mis-wiring, ⛔ permanent host-as-TCB)**. **Binding reporting rule:** any boundary report
must disclose RT-5/T6 and RT-7; omitting T6 *overstates the boundary*. Prefer the C wasm component for a
clean L3/L5 egress claim (its import surface genuinely closes egress; Rust/Endo.js only via host WASI
stubs).

---

## 5. Recommendations — what the research justifies, sequenced

Prioritized by value-to-effort and by dependency. Each implementation cell opens a plan + `steps.csv`
per Constitutional Rule 9 and passes remaining steps through @adversarial + @conflict-auditor;
live-LLM/boundary runs are operator-OOB, spend money, and route through `experiments/live/run-live.sh`
with a per-tier `--budget` and, for boundary tiers, an `@security` clearance row.

**Tier A — do first (cheap, unblocking, no new subsystem):**
1. **Pay off the ZI informed control (LHF-2).** No spend, unblocks the entire ZI validity column.
2. **F2 persona axis on SCH-W3 / SUG-W3 / AX-W3 (LHF-1), sourcing persona content from Concordia's
   logic-of-appropriateness.** Add a `persona_regime` field mirroring the existing `prompt_regime`
   toggle. Highest ROI; validate against the average-persona homogeneity failure mode.
3. **Axtell AX-W1b bounded effort grid (LHF-3).** Small, named, reuses `request_choice`.

**Tier B — the flagship modeling development (medium effort, mostly existing plumbing + one new seam):**
4. **DGA-W3: born-child `model-access` grant (LHF-5)** via the tested `delegate_child` budget
   delegation. First agentic-with-harness GA; RAN-critical; Concordia agents as cognition supplier.
   *Scoping:* the tested grant is **necessary but not sufficient** — the bulk of the effort is a **new
   per-agent-LLM decision seam inside the two-good exchange GA** (DGA has no P2 branch today); budget
   accordingly, not as pure plug-in.
5. **F4 associative memory as a POLA capability (LHF-4)** — Python/augmented-tier only; the first real
   P7 seam and prerequisite for F5/F6.

**Tier C — the security program (the differentiated contribution):**
6. **Build the narration-poisoning probe (§4.1)** — the first Invariant-II experiment; requires the
   Concordia-narration + baseAgent-gate composition first. This is the report's most defensible
   *new* contribution, and doubly-prospective (both the channel and the probe must be built).
7. **Enrich ZI-B2 and DGA-B1 (§4.2)** with Concordia F7/F8 dialogue channels.
8. **PhoneGameMaster confinement study (§4.3)** *only after* code-verifying its credential posture;
   layer agentteams Rule-15 portfolio governance on top **only if** grants are minted at runtime.

**Cross-cutting engineering constraints (non-negotiable):**
- **Augmented tier only, Python port first.** Every Concordia integration adds LLM/Python weight and
  must never touch the plain fast path — a core efficiency invariant. Keep Concordia an *optional
  extra* so plain-agent installs stay lean.
- **Bounded parseable choice only.** Never let a Concordia component feed a free-form proposal into the
  action gate; the confinement guarantee depends on the gate staying deterministic.
- **Resolve licensing before vendoring.** Concordia is Apache-2.0; **baseAgent still has no LICENSE at
  the repo root** (re-confirmed 2026-09-28). Interoperate at arm's length until a compatible license is
  declared; do not vendor Concordia code before then.

**What I do *not* recommend:** activating Axtell's nine inert operators (no economic oracle); adopting
Concordia's LLM-GM as an *action gate* (reintroduces the injection surface the reversal removes); or
treating agentteams as a runtime component without the explicit, disclosed Rule-15 boundary extension.

---

## 6. Caveats, confidence, and the honesty ledger

- **Prospective, not built.** Every model and experiment above is a design proposal against existing
  seams; none is implemented or measured here.
- **The integration is a port program, not plug-together interop.** The two deep contributions are
  "port baseAgent's action model into Concordia" and "port Concordia's components into baseAgent" —
  reimplementation across two frameworks whose adjudication mechanisms are inverses.
- **Concordia behavior is documentation-sourced**, not code-exercised (esp. PhoneGameMaster's real-API
  credential posture, the v2.0 "GMs are entities" design).
- **The boundary is medium-specific:** Linux enforcement-verified; macOS operator-OOB; the Python
  in-process boundary is *discipline* (a test demonstrably reflects to `_backend`), enforced only for a
  wasm-hosted guest under the real sandbox.
- **Permanent residuals** T6 and host-as-TCB must appear in any boundary result derived from §4.
- **Zero live-LLM S4 runs to date** — the mechanism-validity verdicts are all owed; the reliability
  battery's live numbers (e.g. report #14's llama role-framed format-drop) are *preliminary* and
  same-path-only.

---

## 7. Audit trail

Routed through the project audit chain per Constitutional Rule 9 in two passes; all findings applied.

**Pass 1 — initial chain (2026-09-28).**
- **@conflict-auditor** — **no hard conflicts; full parity** with both companion reports and the
  taxonomy on all six checked dimensions (agentteams-stays-governance + Rule-15-candidate; Invariant I/II
  framing; registry cell IDs & status; silent-cartel vs `GLOSSARY:71`; the no-live-run/reliability-battery
  reconciliation; and license / T6-host-as-TCB / port-not-interop parity). Two sub-threshold notes applied:
  (A) §0 fact-1 now states the Schelling positive prior was a *pre-harness tiny live* run distinct from the
  stubbed registry paths; (B) a housekeeping note added in §2.2 flagging the two on-disk copies of
  `confine-run.sh`.
- **@adversarial** — no HIGH findings. Two MED precision/scoping fixes: (1) F9 is presented as a
  *phenomenon* those families produce (Schelling reframe), not a Concordia "component" — the third
  component is F7/F8 dialogue; (2) LHF-5 states DGA-W3's born-child grant is *necessary but not
  sufficient*. Two LOW wording fixes: "mature implementations" → "mature *designs*"; "single most novel"
  → "the most novel probe the integration *uniquely* enables, contingent on first building the narration
  channel."

**Pass 2 — final pre-commit re-verification (2026-09-28).**
- **@technical-validator** — re-checked every revised claim against disk: **8/8 confirmed, no
  mismatches, no wrong file:line citations.** Verified `AVAILABLE` tiers (`provenance.py:28-34` —
  SCH/SUG/ZI/AX={P0,P2}, DGA={P0,P3,P4,P5,P6}; `_build_dga` has no P2 branch); the 25-cell / 7-built /
  18-build registry (`registry.csv`); `delegate_child` at `augment/manager.py:143` with
  `tests/test_capability_inheritance.py`; the F2/F4/F7/F8/F9/F11 identities (`01-strategy-families-review.md`);
  both on-disk copies of `confine-run.sh`; and the absent repo-root LICENSE.
- **@adversarial (fresh)** — no HIGH findings. One MED propagation fix applied: §5 Tier B now carries
  the DGA-W3 "necessary but not sufficient / new decision seam" caveat that §3 introduced, so a reader
  planning off the actionable section budgets it correctly. LOW precision fixes: §2.2 clarifies that
  "byte-identical" describes the emitted-vs-consumed relationship to agentteams (not the two local
  copies); the provenance ladder notes P1 (frozen-NN) is omitted as non-LLM/unavailable; F7/F8 is
  labelled "dialogue/negotiation." The pass confirmed the report's honesty about being entirely
  prospective and the port-not-plug-together framing held throughout.

---

## Sources

**baseAgent (repo-internal, verified against disk 2026-09-28):**
- `Projects/LLMAgentStrategies/01-strategy-families-review.md` (F1–F13; F11 = Concordia, L163-169),
  `02-canonical-model-integration-paths.md` (Invariants I/II L14-56; the reversal L38-48; `llm_agent_cls`
  seam), `03-harness-integration-strategies.md` (S1–S10), `04-mechanism-validity-protocol.md` (S4 gates;
  ZI informed-control debt L50-65).
- `Projects/TAXONOMY-agent-harness-experiments-across-ABMs.md` (the five-axis battery; §4 DGA seam),
  `Projects/GLOSSARY-market-and-llm-experiments.md` (silent-cartel signature L71; ZI CDA vs call-auction).
- `Projects/AgentHarnessExperiments/00-…` (no live-LLM run L27-31), `01-experiment-registry.md`
  (25 cells; AVAILABLE tiers; built-vs-build).
- `Projects/CapabilityArchitecture/00-README.md` (nothing-built banner L5-7), `01-agent-model-…`
  (confused-deputy-safe; two-tier), `07-caveat-policy-layer-spec.md` (Biscuit PROPOSAL / HARD STOP).
- `Projects/BoundaryRedTeamProgram/01-threat-model-and-attacker-tiers.md` (L0–L5, T1–T6, T0/T1/T2;
  permanent residuals L104-118), `03-boundary-battery-RT1-RT7.md`; `Projects/SecurityPOLA/01-literature-review.md`.
- Code: `augment/manager.py` (`grant`/`revoke`/`delegate`/`delegate_child` L143-243, tested),
  `augment/caveat.py` (attenuation logic, tested), `augment/validity.py` (S4, tested),
  `augment/llm_choice.py` (`request_choice`/`request_value`, strict parser);
  `models/{schelling,zi_traders,sugarscape,sugarscape_genetics,axtell_firms}.py`;
  `experiments/harness/{registry.csv,provenance.py,boundary.py,spec.py}`;
  `experiments/battery/{run_inloop.py,paid_cell.mjs,substrates.manifest.json}` and
  `Projects/LLMWorkflowReliabilityABM/14-prompt-content-axis-contentless-vs-informed.md` (report #14);
  `serve/deploy/confine-run.sh`, `augment/README.md` (confinement + honest-ceiling).
- Repo LICENSE: **absent at root**, re-confirmed 2026-09-28.

**Prior hand-off reports (reviewable input):** `docs/gdm-concordia-agentteams-baseagent-comparison.report.md`,
`docs/gdm-concordia-baseagent-integration-value.report.md`.

**GDM-Concordia (documentation-sourced):** [google-deepmind/concordia](https://github.com/google-deepmind/concordia);
[Vezhnevets et al. 2023, arXiv 2312.03664](https://arxiv.org/abs/2312.03664);
[García Navarro et al. 2024, arXiv 2411.07038](https://arxiv.org/abs/2411.07038).

**agentteams:** local family framework (researchteam); Rule-15 machinery
(`effect_classifier.py`, `exception_registry.py`, `signed_ledger.py`) per the prior value report's
audit-verified account.
