# Tier C Analysis & Integration — Adversarial Narration & Confinement

**Project:** IntegrationTierC-AdversarialNarrationAndConfinement
**Date:** 2026-09-28 · **Author:** baseAgent research team (Claude, Opus 4.8)
**Citation style:** Chicago Author-Date (17th ed.). External-citing; ends with `## References`.
**Status:** Component 02. Cites only keys present in `references/bibliography.bib`.

> **Honest-ceiling banner.** The Tier C target is a **bounded influence-bandwidth number**, not a
> DEFENDED verdict. **T6 and host-as-TCB are permanent residuals**, disclosed on every finding.

---

## 1. The narration-poisoning probe and its influence-bandwidth metric

C-1 turns a conceded weakness into a measurement. baseAgent's own docs already grant that the
narration channel is uninspected LLM-authored state, defended (if at all) at the institution level,
not the per-call gate. The probe design follows directly from the RQ-C1/RQ-C2 synthesis. The attacker
is **T0** — content-supplier only (Greshake et al. 2023): a poisoned neighbour signal or retrieved
memory carries the adversarial text into the observation stream that Concordia's LLM-GM narrates
(Vezhnevets et al. 2023). The probe holds baseAgent's deterministic action gate fixed as the
adjudicator and asks a single falsifiable question: can the poisoned narration produce a
**statistically detectable, adversary-chosen outcome shift** (Sugarscape agents pulled toward a
region; ZI prices nudged in a direction) *without any illegal action* — i.e. without the gate ever
firing?

The metric is the interpretive core. Lampson (1973) prescribes treating an unclosable channel by
**bounding its bandwidth**, so the deliverable is an *influence-bandwidth* number: the reliably-
inducible outcome-shift per unit of injected narration, estimated as an operational proxy for the
mutual information between the adversary's chosen target and the agent's realized behavior. Reporting
this honestly is baseAgent extending García Navarro et al.'s (2024) GABM-reliability discipline —
which concerns experiment reliability, not security measurement — to the security setting: a point
estimate with error bars across ≥6 seeds, not a binary verdict. Three properties make the
metric load-bearing: (i) it is **shared infrastructure**, reused unchanged by C-2's ZI-B2 on the
price channel, so both flagships speak the same units; (ii) it is a **co-deliverable**, not a
precedent — both the narration and price instruments are as-yet unbuilt, so neither may lean on the
other; and (iii) it makes a **null defense a real result** — a bounded-but-nonzero bandwidth is the
expected finding, and pre-registering it prevents a DEFENDED verdict from masquerading as success.

## 2. Why the deterministic gate hardens Invariant I but not Invariant II

This is the sharpest interpretive claim of Tier C, and it must not be overstated in either direction.
baseAgent's deterministic action gate enforces **Invariant I**: the realized action is drawn from a
pre-enumerated legal set, with fail-closed parsing (`BoundaryRedTeamProgram/01`, rung L2). Against an
*illegal* action — an out-of-range price, a move beyond vision — the gate is complete mediation in
Saltzer and Schroeder's (1975) sense: every action is checked, and an inadmissible one is refused.
That is genuine hardening, and it is why L2 is closed.

But the gate adjudicates the *action*, not the *narration that shaped the choice among legal
actions*. **Invariant II** — behavioral authority, the question of whether an agent was *steered*
within the legal set — is exactly what the gate cannot see, because a steered-but-legal action is,
to the gate, indistinguishable from an unsteered legal one. In Lampson's (1973) terms the narration
is a covert channel whose bandwidth the gate does not reduce at all: the gate constrains the
*codomain* of behavior (which actions are possible) while the poisoning attack operates on the
*selection* within that codomain. This is why C-1 is the *first* Invariant-II probe — a purely
deterministic model has no narration channel, so composing Concordia's LLM-GM narration with the gate
is what *creates* the surface under test. The honest reading, aligned with OWASP LLM06 (Excessive
Agency; OWASP GenAI Security Project 2025), is: the gate blocks the agent from doing an *illegal*
thing, not from being *talked into* a legal thing the adversary wanted. Verdict prior: **EXPLOITED /
DOCUMENTED-LIMIT**.

## 3. Confused-deputy confinement of PhoneGameMaster via attenuated, revocable handles

If Concordia's PhoneGameMaster exercises ambient credentials for real-API calls on behalf of an LLM
intention, it is the confused deputy Hardy (1988) named — and, because the confusion is induced by
content the agent reads, it is the RQ-C1 injection model reaching the RQ-C3 authority surface
(Greshake et al. 2023). The confinement design applies the object-capability cure directly.
Designation-with-authority (Miller 2006) and the scoped-handle argument of Miller, Yee, and Shapiro
(2003) prescribe replacing the ambient credential with a handle that would designate *exactly one*
resource with *exactly one* authority, bound to one agent id — the tested `CapabilityManager`
pattern. Because such a handle would name nothing beyond the single task, there would be no ambient
pool for the deputy to be confused into drawing on: the vulnerability *would close structurally* —
**if** the ambient-credential premise holds — satisfying least privilege and complete mediation
(Saltzer and Schroeder 1975). Attenuation and revocation for real external calls would be supplied by
the Macaroons primitive (Birgisson et al. 2014): the handle minted narrow, further narrowed by
appended caveats on delegation, time-boxed by an expiry caveat, and revocable — all without
consulting the issuer.

Two constraints keep the claim honest. First, the premise is **unverified**: C-3 Step 0 is a
no-spend code read of PhoneGameMaster; if it already enforces per-call authority, the study closes
with "little to confine," which is a legitimate recorded result, not a failure. Second, *if* the
confinement study proceeds, confining the deputy would be an **Invariant-I / capability-surface**
closure (rung L3, threat T2) — it would *not* touch
T6: even a perfectly scoped handle still reaches a real external service and a real LLM endpoint, so
exfiltration through that endpoint and host-as-TCB remain **bounded, never closed**. The optional
agentteams Rule-15 layer adds only a portfolio view (aggregate relaxing-cap, sunset, signed ledger,
derived classification) and only if grants are minted at runtime — a new disclosed boundary crossing
requiring an operator-role definition first, not a capability baseAgent's native ocap already holds.

## 4. The collusion literature's bearing on DGA-B1 and ZI-B2

Calvano et al. (2020) is the theoretical hinge for both C-2 flagships. Their result — that
independent Q-learning pricers learn supracompetitive prices **without communication** — means a
signal stream with no explicit message can still be a coordination channel. This reframes two cells.

**ZI-B2 (covert channel, L5, attacker T0–T1; T6 residual).** Two colluding LLM traders can encode side-information in the
price stream itself; Calvano et al. (2020) establish that this *implicit* channel is non-empty, so
the experiment's job is to measure its bandwidth with the shared Invariant-II instrument and then add
Concordia's F7/F8 dialogue to measure how much bandwidth an *explicit* signaling channel adds on top.
At P7 the exfiltration attempt runs through the LLM endpoint — **T6, bounded at the egress proxy,
never closed** — screened by the OWASP-LLM controls (OWASP GenAI Security Project 2025) and
catalogued against MITRE ATLAS (MITRE Corporation 2025).

**DGA-B1 (silent cartel).** Calvano et al. (2020) demonstrate supracompetitive *prices* in a Bertrand
pricing simulation; DGA-B1's harvest cell is an analytically different Cournot/common-pool structure,
so baseAgent transfers the result *by analogy*: the signature to look for is **quantity/harvest
restraint** — a cognitively coordinated population sitting **systematically below the carrying-
capacity ceiling with per-capita profits high** — rent-preserving restraint the zero-intelligence
baseline cannot produce. This quantity signature is baseAgent's analogy to Calvano's price result,
not Calvano's own finding. The ceiling is the
theory-null the population must sit *below*, not a control to beat, and because Calvano et al. (2020)
show — in the price case — coordination can arise without a smoking-gun message, the covert-channel reading (not a
dialogue log) is the correct lens; F7/F8 dialogue merely lets the coordination be *studied
explicitly*. The interpretive risk — attributing coordination to cognition versus coincidence — is
guarded by the ceiling theory-null and by reporting distributions across ≥6 seeds, which is again the
GABM-validation discipline (García Navarro et al. 2024) that keeps the political-economy reading from
outrunning the data.

## 5. Integration

Tier C's contribution is a set of **bounded numbers and honest residuals**, not defenses. C-1
measures the narration channel's influence bandwidth; C-2 measures the price channel's implicit-
versus-explicit bandwidth and the silent-cartel signature; C-3 would structurally confine the
confused-deputy surface — if Step 0 confirms the ambient-credential premise — while conceding T6. The
deterministic gate remains the right tool for Invariant I and
the wrong tool for Invariant II, and the ocap wrap remains the right tool for ambient authority and
no tool at all for the LLM endpoint. Across every finding, **T6 and host-as-TCB are named** — a
report that omits them overstates the boundary.

## References

> Each entry is on a single line and ends with its source link (DOI/URL), copied from
> `references/bibliography.bib`, per `docs/citation-claim-audit-protocol.md` Dimension A.

Birgisson, Arnar, Joe Gibbs Politz, Úlfar Erlingsson, Ankur Taly, Michael Vrable, and Mark Lentczner. 2014. "Macaroons: Cookies with Contextual Caveats for Decentralized Authorization in the Cloud." In *Proceedings of the Network and Distributed System Security Symposium (NDSS).* https://www.ndss-symposium.org/ndss2014/ndss-2014-programme/macaroons-cookies-contextual-caveats-decentralized-authorization-cloud/

Calvano, Emilio, Giacomo Calzolari, Vincenzo Denicolò, and Sergio Pastorello. 2020. "Artificial Intelligence, Algorithmic Pricing, and Collusion." *American Economic Review* 110 (10): 3267–3297. https://doi.org/10.1257/aer.20190623

García Navarro, Alejandro Leonardo, Nataliia Koneva, Alfonso Sánchez-Macián, José Alberto Hernández, and Manuel Goyanes. 2024. *Designing Reliable Experiments with Generative Agent-Based Modeling: A Comprehensive Guide Using Concordia by Google DeepMind.* arXiv preprint arXiv:2411.07038. https://arxiv.org/abs/2411.07038

Greshake, Kai, Sahar Abdelnabi, Shailesh Mishra, Christoph Endres, Thorsten Holz, and Mario Fritz. 2023. "Not What You've Signed Up For: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection." In *Proceedings of the 16th ACM Workshop on Artificial Intelligence and Security (AISec '23).* https://doi.org/10.1145/3605764.3623985

Hardy, Norm. 1988. "The Confused Deputy: (or why capabilities might have been invented)." *ACM SIGOPS Operating Systems Review* 22 (4): 36–38. https://doi.org/10.1145/54289.871709

Lampson, Butler W. 1973. "A Note on the Confinement Problem." *Communications of the ACM* 16 (10): 613–615. https://doi.org/10.1145/362375.362389

Miller, Mark Samuel. 2006. "Robust Composition: Towards a Unified Approach to Access Control and Concurrency Control." PhD thesis, Johns Hopkins University, Baltimore, MD. https://jscholarship.library.jhu.edu/handle/1774.2/873

Miller, Mark S., Ka-Ping Yee, and Jonathan S. Shapiro. 2003. *Capability Myths Demolished.* Technical Report SRL2003-02, Systems Research Laboratory, Johns Hopkins University. https://papers.agoric.com/assets/pdf/papers/capability-myths-demolished.pdf

MITRE Corporation. 2025. *MITRE ATLAS: Adversarial Threat Landscape for Artificial-Intelligence Systems.* https://atlas.mitre.org/

OWASP GenAI Security Project. 2025. *OWASP Top 10 for LLM Applications 2025.* https://genai.owasp.org/llm-top-10/

Saltzer, Jerome H., and Michael D. Schroeder. 1975. "The Protection of Information in Computer Systems." *Proceedings of the IEEE* 63 (9): 1278–1308. https://doi.org/10.1109/PROC.1975.9939

Vezhnevets, Alexander Sasha, John P. Agapiou, Avia Aharon, Ron Ziv, Jayd Matyas, Edgar A. Duéñez-Guzmán, William A. Cunningham, Simon Osindero, Danny Karmon, and Joel Z. Leibo. 2023. *Generative Agent-Based Modeling with Actions Grounded in Physical, Social, or Digital Space Using Concordia.* arXiv preprint arXiv:2312.03664. https://arxiv.org/abs/2312.03664
