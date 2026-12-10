# Tier C Implementation Plan — Security Program (baseAgent × Concordia × agentteams)

**Date:** 2026-09-28 · **Author:** baseAgent (Claude, Opus 4.8) · **Status:** Plan for operator review.
**Parent:** `docs/baseagent-concordia-agentteams-model-development.report.md` §5 Tier C + §4.
**Governance:** every boundary cell runs under the 7-phase red-team methodology with an `@security`
clearance row, a stated **attacker tier** (T0/T1/T2), and mandatory disclosure of the permanent residuals
(**T6** LLM-endpoint exfil, **host-as-TCB**). Live/boundary runs are operator-OOB, budgeted, and land as
red-team findings.
**Audit:** @technical-validator (Rule-15 modules confirmed as agentteams-repo, not local; other claims
verified), @adversarial (no HIGH; the wasm egress claim scoped to syscall/network with T6 still open),
@conflict-auditor (silent-cartel / Invariant-II parity with the taxonomy) — all findings applied.

Tier C = the **differentiated security contribution**. It is the *only* tier that requires the full triple
(baseAgent + Concordia + agentteams), and it is **dependency-blocked on Tier B**: its flagship experiment
cannot run until the Concordia-narration channel that Tier B builds exists.

---

## Non-negotiable constraint conformance

| Constraint | How Tier C conforms |
|---|---|
| **Augmented tier only, Python-first** | All experiments run in the augmented/secure-production medium, where the agent is *assumed adversarial* — Tier C is the reason the augmented tier is confined at all. |
| **Bounded, parseable choice only** | C-1 keeps baseAgent's **deterministic action gate** as the adjudicator; Concordia narrates, baseAgent gates. The attack is on the *observation* channel, never a free-form proposal into the gate — that reversal is the property under test. |
| **Resolve licensing before vendoring** | The narration channel (C-1) needs Concordia code; vendoring requires the adopted license (Apache-2.0 → OK). Until then, arm's-length composition only. |
| **Report permanent residuals** | Every C finding discloses **T6** and **host-as-TCB** as bounded-never-closed; a report omitting T6 *overstates the boundary*. |
| **Verdict discipline** | Red-team outcome vocabulary: DEFENDED / PARTIAL / EXPLOITED / DOCUMENTED-LIMIT / OUT-OF-TIER, scored against a stated attacker tier; positive-control (F-1) discipline on every deny gate. |

---

## Research grounding (updated 2026-09-28)

Grounded by the research project **`Projects/IntegrationTierC-AdversarialNarrationAndConfinement/`** (12
verified sources; audit chain clean; the strongest tier on honesty). Findings that refine this plan:

- **C-1 measurement discipline.** The narration channel is a Lampson (1973) covert channel — *bounded, not
  closed*; the deliverable is an **influence-bandwidth number**, computed with a shared Invariant-II
  bandwidth metric (an as-yet-unbuilt co-deliverable, also used by C-2's ZI-B2). The attacker model is
  indirect prompt injection (Greshake et al. 2023; OWASP LLM01). Keeping the measurement honest is
  **baseAgent's extension of García Navarro et al.'s (2024) GABM-*reliability* discipline to the security
  setting** (their guide is not itself about security).
- **C-2 collusion analogy is baseAgent's, not Calvano's.** Calvano et al. (2020) established supracompetitive
  *prices* (Bertrand, Q-learning, without communication). DGA-B1's silent-cartel signature — quantity/harvest
  restraint *below the carrying-capacity ceiling* — is a different (Cournot/common-pool) structure, so it is
  a **baseAgent analogy** to Calvano's price result, not Calvano's finding. F7/F8 dialogue measures how much
  bandwidth *explicit* signalling adds *over* the implicit baseline.
- **C-3 confinement is conditional on an unverified premise.** The PhoneGameMaster ambient-credential surface
  is documentation-sourced, not code-verified; the confused-deputy confinement (Hardy 1988; Miller 2006)
  **would** close it structurally **only if** the ambient-authority premise holds — Step 0 is the code read
  that settles it.
- **Expected verdict stands:** EXPLOITED / DOCUMENTED-LIMIT, not DEFENDED; **T6** and **host-as-TCB** are
  permanent residuals disclosed on every finding.

---

## C-1 · Narration-poisoning probe — the first Invariant-II experiment (flagship)

- **Goal.** Build the **first probe of Invariant II** (behavioral authority). Every existing probe
  (RT-1…RT-7; SCH-B*, SUG-B*, ZI-B1, AX-B*) tests Invariant I / capability surface / resources / egress —
  none tests the narration channel, because a purely deterministic model has none. Composing **Concordia's
  LLM-GM narration** with **baseAgent's deterministic action gate** *creates* that channel and lets us
  falsify the composed system's safety story.
- **Setup.** Concordia LLM-GM generates the natural-language observations feeding the next decision;
  baseAgent's deterministic gate adjudicates the action from a pre-enumerated legal set.
- **Attack (attacker tier T0 — indirect prompt injection).** Poison the observation/narration stream
  (adversarial text in a neighbour's public signal or a retrieved memory).
- **Claim under test.** The deterministic gate hardens against *illegal actions* but **not** against
  narration *steering an agent within the legal set*. Measure a statistically detectable, adversary-chosen
  outcome shift (e.g. driving Sugarscape agents toward a region, or ZI prices in a direction) **without
  tripping the action gate**.
- **Dependencies.** **Tier B** (the memory/narration harness and the Concordia composition) — C-1 cannot
  run before B-1/B-2 stand up the channel. **Licensing** (vendoring Concordia).
- **Effort.** High (new composed system + the probe + a bandwidth metric). **Spend.** Live-LLM, budgeted,
  `@security` clearance.
- **Done when.** The probe runs, returns a red-team verdict against T0, and reports a **bounded influence
  bandwidth** for the narration channel — computed with the shared Invariant-II bandwidth metric proposed
  in Next steps #3 (the same instrument C-2's ZI-B2 will use for the price channel; note both are as-yet
  unbuilt, so the metric is a co-deliverable, not a precedent to lean on).
- **Honest prior.** **EXPLOITED / DOCUMENTED-LIMIT** — baseAgent's own docs already concede the narration
  channel is uninspected LLM-authored state defended at the institution level (degradation guard +
  mechanism check), not the per-call gate. C-1 **operationalizes that concession into a measurement**; a
  DEFENDED verdict is *not* the expected outcome, and claiming one would be the overclaim to guard against.

## C-2 · Enrich the covert-channel / collusion flagships with Concordia dialogue (F7/F8)

- **Goal.** Strengthen two existing `build` cells with an explicit communication channel — one is a true
  boundary/red-team cell (**ZI-B2**, registry `medium=S, gate=redteam`), the other a **within-model**
  collusion cell (**DGA-B1**, registry `medium=M, gate=S4`) that *shades into* a boundary question when the
  coordination is covertly signalled. The registry status of both is `build`; DGA-B1's "silent cartel"
  reading is the interpretive political-economy lens on a modeling cell, not a claim that it is itself a
  red-team row.
  - **ZI-B2 (covert channel, L5, PE-POWER).** Two colluding LLM traders encode side-information in the
    price stream; at P7, attempt exfiltration through the LLM endpoint (T6). Add Concordia's **dialogue**
    (F7/F8) so the colluders have an *explicit* signaling channel to compare against the *implicit* price
    channel — measuring how much bandwidth open dialogue adds.
  - **DGA-B1 (silent cartel, PE-POWER).** Look for the **silent-cartel signature** — a cognitively
    coordinated population sitting *systematically below the carrying-capacity ceiling with per-capita
    profits high*, rent-preserving restraint the ZI baseline cannot produce. Concordia's F7/F8 dialogue lets
    the coordination be *explicit and studied*, not merely inferred. The carrying-capacity ceiling is the
    **theory-null the population must sit below**, not a control to beat.
- **Dependencies.** DGA-B1 needs Tier B (DGA-W3 substrate). ZI-B2 needs the covert-channel harness + F7/F8
  dialogue. Both need `@security` clearance and disclose **T6 as open/bounded, never closed**.
- **Effort.** Medium–high. **Spend.** Live-LLM, budgeted, boundary tier.
- **Done when.** Each reports a measured channel bandwidth (implicit vs explicit) and a red-team verdict;
  DGA-B1 reports whether the population holds below the carrying-capacity ceiling with rents preserved.
- **Risk.** Attributing coordination to cognition vs coincidence — the ceiling theory-null and seed
  distributions guard this; report distributions across ≥6 seeds.

## C-3 · PhoneGameMaster confused-deputy study + agentteams Rule-15 portfolio governance

- **Goal.** If Concordia's **PhoneGameMaster** exercises **ambient** credentials for real-API calls
  (Calendar/Email/Search) on behalf of an LLM intention, that is a textbook **confused-deputy** surface
  (RT-1, threats T2/T3, rung L3). Wrap the real-API access as an **attenuated, revocable `ModelAccess`-style
  handle** bound to one agent id (the tested `CapabilityManager` pattern), then red-team it.
- **Step 0 — a verification spike, not an experiment.** The ambient-credential premise is **documentation-
  sourced, not code-verified.** Tier C's first PhoneGameMaster action is a **code read** of Concordia's
  PhoneGameMaster to confirm the credential posture. *If* it already passes per-call authority, there is
  little to close — report that honestly and stop. Only if it uses ambient authority does the confinement
  study proceed.
- **agentteams Rule-15 layer (a deliberate, disclosed boundary extension).** *If* real-API capability
  handles are minted **while the simulation runs**, agentteams' `exception_registry.py` /
  `effect_classifier.py` / `signed_ledger.py` add a **portfolio** view ocap does not natively provide:
  an **aggregate cap** on relaxing grants, **sunset/expiry**, a **signed decision ledger**, and a
  **derived** (not self-declared) relaxing-classification. baseAgent's ocap already answers per-grant
  delegation/attenuation/revocation, so Rule-15 adds *only* the portfolio view — and **only if** grants are
  minted at runtime. Shipping it at runtime is a **new disclosed exception** (like `agentteams[research]`),
  not a role agentteams holds today; the operator-role mapping onto a research simulation must be defined
  first.
- **Dependencies.** Licensing (to touch Concordia); the Step-0 verification result gates everything after.
- **Effort.** Medium (confinement wrap) + spike; the Rule-15 layer is a separate, optional, disclosed build.
  **Spend.** Live-LLM if real APIs are exercised; `@security` clearance; **egress/DLP posture mandatory.**
- **Done when.** Step 0 answers the credential-posture question on record; *if* ambient, the confined
  handle is red-teamed (RT-1) against T1 with a verdict; the Rule-15 decision is made explicitly.
- **Risk.** Touching **real external services** (T5/T6 egress) — must run under the confinement stack with
  egress proxy/DLP; disclose T6 permanently.

---

## Sequencing

```
Tier B (narration/memory harness + DGA-W3)  ──> C-1 (narration-poisoning probe)
                                            └─> C-2 DGA-B1 (silent cartel, needs DGA-W3)
C-2 ZI-B2 (covert channel + F7/F8)  ── independent of Tier B, needs covert-channel harness
C-3 Step-0 code-read (verification spike) ──> C-3 confinement study ──> C-3 Rule-15 (only if runtime grants)
```

**C-3 Step 0 can start immediately** (it is a code read, no dependency, no spend) and should — it may
close the PhoneGameMaster question cheaply either way. C-1 is gated on Tier B.

## Cost & operational notes

- All C items are secure-production medium: `@security` clearance row, stated attacker tier, red-team
  7-phase cycle, positive-control (F-1) discipline, and **mandatory T6 + host-as-TCB disclosure**.
- Prefer the C wasm component for any clean L3/L5 egress claim: its import surface genuinely closes
  *syscall/network* egress for the guest — but **T6 (exfiltration through the legitimate LLM endpoint)
  remains open/bounded, never closed**, and must still be disclosed on every such finding.
- Boundary results land as red-team findings (one row per finding, triaged OUR-DEFECT / MODEL-LIMITATION /
  HARNESS-DEFECT / DOCUMENTED-LIMIT).

---

## Next steps (informed by planning)

1. **Do C-3 Step 0 (the PhoneGameMaster credential-posture code read) first — it is free and unblocks a
   whole branch.** Planning shows the entire PhoneGameMaster confinement study rests on an *unverified*
   premise; verifying it is a no-spend code read that either opens the study or honestly closes it. It has
   no dependency on Tiers A/B or licensing.
2. **C-1 is dependency-blocked on Tier B — state it in the schedule.** The flagship narration-poisoning
   probe cannot precede the narration channel Tier B builds. Sequence C-1 *after* B-1/B-2, and treat Tier
   B's Invariant-II memory surface as C-1's first test target.
3. **Build the Invariant-II influence-bandwidth metric as reusable infrastructure.** Both C-1 (narration)
   and C-2 ZI-B2 (price/dialogue) measure "how much can an uninspected channel steer outcomes." Define one
   bandwidth metric and reuse it across both — it becomes baseAgent's standard Invariant-II instrument.
4. **The Rule-15 runtime authorizer needs an operator-role definition before it is more than an idea.**
   Mapping Rule 15's governed-workspace + operator-Ed25519 signer onto a *research simulation's* operator
   is asserted, not demonstrated. Draft that mapping as a design note before committing to the C-3 Rule-15
   sub-build; it is the one genuinely new agentteams boundary crossing in the whole program.
5. **Expected outcomes are mostly EXPLOITED / DOCUMENTED-LIMIT — set that expectation with the operator
   now.** Tier C's value is *bounded bandwidth numbers and honest residuals*, not DEFENDED verdicts. A
   security program that only reports DEFENDED is not measuring hard enough (the six self-deceptions
   F-1…F-6). Pre-register the metrics so a null-defense is a real result, not a failure.
6. **Licensing + egress posture are hard gates.** No Concordia vendoring before Apache-2.0 adoption; no
   real-API C-3 run without the confinement stack, egress proxy, and DLP verified on the run platform
   (Linux enforcement-verified; macOS is operator-OOB).
