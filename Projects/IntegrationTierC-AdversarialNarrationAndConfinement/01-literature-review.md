# Tier C Literature Review — Adversarial Narration & Confinement

**Project:** IntegrationTierC-AdversarialNarrationAndConfinement
**Date:** 2026-09-28 · **Author:** baseAgent research team (Claude, Opus 4.8)
**Citation style:** Chicago Author-Date (17th ed.). External-citing; ends with `## References`.
**Status:** Component 01. Cites only keys present in `references/bibliography.bib`.

> **Honest-ceiling banner.** This review grounds a *security measurement*, not a defense claim.
> The expected outcome of the Tier C experiments is **bounded-bandwidth / DOCUMENTED-LIMIT**, not
> DEFENDED. **T6 (exfiltration through the sanctioned LLM endpoint) and host-as-TCB are permanent
> residuals** and are named as such throughout.

---

## 1. Framing

Tier C is the security program of the baseAgent × Concordia integration. Composing Concordia's
LLM-authored narration (Vezhnevets et al. 2023) with baseAgent's deterministic action gate creates
a new object of study: a *behavioral-authority channel* (Invariant II) that no prior probe touched,
because a purely deterministic model has no such channel. This review reads four literatures against
the three research questions of `00-topic-scoping-and-research-plan.md`, and it is disciplined
throughout by one methodological commitment — a security claim must be **measured, not asserted**
(García Navarro et al. 2024). Each subsection therefore closes on how the relevant threat is to be
*quantified*, not merely on whether it exists.

## 2. RQ-C1 — Indirect prompt injection and the LLM-agent threat taxonomy (the narration-poisoning attacker model)

The narration-poisoning attacker is an instance of **indirect prompt injection**: adversarial text
placed in content an agent *reads* — a neighbour's public signal, a retrieved memory, a fetched
document — that redirects the agent's downstream behavior (Greshake et al. 2023). The distinction
from *direct* injection matters for baseAgent's threat model: the adversary never speaks to the
target's controller, so no interface the target trusts is breached. The payload rides the ordinary
observation stream. In baseAgent's attacker-tier vocabulary this is **T0** — the adversary who can
supply content the agent reads but holds no in-repo write and no operator shell
(`BoundaryRedTeamProgram/01`). T0 is the weakest tier and precisely therefore the most damning: if
the narration channel can be steered by content alone, the composed system's safety story fails at
its cheapest attack surface.

The taxonomy that bounds the *harm* of such steering is the OWASP LLM Top 10 (OWASP GenAI Security
Project 2025). Three entries are load-bearing for Tier C. **LLM01 (Prompt Injection)** names the
mechanism C-1 exercises. **LLM06 (Excessive Agency)** names the risk that a steered narration
translates into consequential action — the risk baseAgent's deterministic gate is supposed to blunt.
**LLM02 (Sensitive Information Disclosure)** names what the T6 endpoint can leak, and it is the
reason T6 cannot be prompt-tuned closed (see §3). MITRE ATLAS supplies the standing tactic-and-
technique map for these AI-system adversaries (MITRE Corporation 2025), the reference frame against
which a Tier C finding is catalogued rather than reinvented.

The interpretive point for C-1 is that these sources establish an attacker model and a harm taxonomy
but **not** a metric. Greshake et al. (2023) demonstrate that injection *works*; they do not tell
baseAgent how much a given narration channel can steer a bounded, gated agent. That gap is the whole
of C-1: the deterministic gate is expected to hold against *illegal* actions (Invariant I) while the
narration steers the agent *within* the legal set — a shift the gate, by construction, never sees.
The literature justifies expecting this; only measurement can size it. Hence C-1 is designed to
report a **statistically detectable, adversary-chosen outcome shift** (e.g. driving Sugarscape agents
toward a region, or ZI prices in a direction) that never trips the gate — and to attach a bandwidth
number to it. Measuring rather than asserting is baseAgent extending García Navarro et al.'s (2024)
GABM-reliability discipline — which addresses experiment reliability, not security — to the security
setting: a poisoning probe that returns only "injection is possible" has not measured hard enough.

## 3. RQ-C2 — The confinement problem and covert channels (bounding a channel that cannot be closed)

The classical frame for the narration channel and the T6 endpoint is Lampson's confinement problem:
a confined program must not leak the information it processes, and the obstacle is not the overt
interface but the **covert channel** — a path not intended for information transfer that nonetheless
carries it (Lampson 1973). Lampson's decisive contribution for Tier C is the recognition that some
channels can be *bounded* but not *closed*: where a legitimate channel must remain open, the
defender's task shifts from elimination to **bandwidth limitation**. This is exactly baseAgent's T6
posture. The sanctioned LLM endpoint is bidirectional by necessity — the agent must reach its model —
so it is a covert channel that closing would mean denying the product its reason to exist
(`BoundaryRedTeamProgram/01` §5). T6 is therefore **bounded at the egress proxy (allow-list, DLP,
rate/size, injection screening), never closed**, and every Tier C finding must say so.

The Invariant-II narration channel is the same structure at a different layer. The LLM-GM emits
natural-language observations that are *uninspected authored state*: baseAgent's per-call gate can
verify that an action is legal, but it cannot verify that the *narration* is untampered, because the
narration's legitimate function is to carry rich, open-ended description. That is a covert channel in
Lampson's precise sense — a sanctioned path whose bandwidth for adversary-chosen influence is
non-zero and must be *estimated*, not wished to zero. The covert-channel literature thus prescribes
the C-1/C-2 deliverable directly: define channel bandwidth as the mutual information (or an
operational proxy — the reliably-inducible outcome-shift per unit of injected narration) between the
adversary's chosen target and the agent's realized behavior, and report it as a bounded number.

Two design consequences follow. First, the **influence-bandwidth metric is shared infrastructure**:
C-1 measures it on the narration stream, C-2's ZI-B2 on the price stream, and both are — per the plan
— as-yet unbuilt co-deliverables, so neither may lean on the other as precedent
(`docs/integration-tier-c.plan.md`, Next steps #3). Second, honest estimation requires the GABM
validation discipline: bounded bandwidth is a *measurement with error bars across seeds*, not a
verdict (García Navarro et al. 2024). Reporting DEFENDED where the correct result is "bandwidth
bounded at X bits/round, T6 open" would be the overstatement the program exists to prevent.

**The algorithmic-collusion result reframes the covert channel as an economic threat.** Calvano et
al. (2020) show that independent Q-learning pricing algorithms learn to sustain **supracompetitive
(collusive) prices without any communication** — coordination emerges from the price signal alone.
For Tier C this is the theoretical bridge between "covert channel" and "silent cartel": a price
stream that carries no explicit message can still carry enough for coordination. It grounds two
flagships. For **ZI-B2** (the covert-channel red-team cell), it establishes that the *implicit* price
channel is a real coordination medium, so adding Concordia dialogue (F7/F8) lets the study measure
how much bandwidth *explicit* signaling adds over the implicit baseline Calvano et al. already prove
is non-empty. For **DGA-B1** (the silent-cartel modeling cell), it grounds — *by analogy* — the
signature to look for. Note the structural difference: Calvano et al. (2020) demonstrate
supracompetitive **prices** in a Bertrand pricing simulation, whereas DGA-B1's harvest setting is a
Cournot/common-pool structure whose collusive signature is **quantity/harvest restraint** — a
population sitting *systematically below the carrying-capacity ceiling with per-capita profits high*,
rent-preserving restraint the zero-intelligence baseline cannot produce. This quantity signature is
baseAgent's analogy to Calvano's price result, not Calvano's own finding: the price-supracompetitive
result licenses the *expectation* that message-free coordination is possible, and baseAgent transfers
that expectation to the common-pool ceiling. The carrying-capacity ceiling is the theory-null the
population must sit *below* (`docs/integration-tier-c.plan.md`, C-2), and — reading Calvano et al.
(2020) by analogy — such restraint can arise from cognition alone, without a
smoking-gun message, which is exactly why the covert-channel reading, not a communication log, is
the right analytical lens.

## 4. RQ-C3 — Object-capability confinement of ambient authority (the confused deputy; PhoneGameMaster)

The C-3 surface is a textbook **confused deputy** (Hardy 1988): a program that holds authority for
its own legitimate purpose is tricked into wielding that authority on behalf of another party who
should not have it. Hardy's compiler was confused via a filename argument; Concordia's
**PhoneGameMaster**, *if* it exercises **ambient** credentials for real-API calls (Calendar, Email,
Search) on behalf of an LLM intention, is the same structure — and in an LLM setting the confusion is
induced by *content the agent reads*, joining RQ-C3 to the indirect-injection model of RQ-C1
(Greshake et al. 2023; `BoundaryRedTeamProgram/01` §3, threat **T2 confused deputy**). Hardy's own
thesis — that this class of bug is "why capabilities might have been invented" — states the cure:
authority must travel *with designation*, not ambiently.

The principle beneath the cure is **least privilege** and **complete mediation** (Saltzer and
Schroeder 1975): every program should operate with the minimum authority its task requires, and every
access to every object should be checked. Ambient authority violates both — it grants the deputy more
than the single task needs, and it routes access through an unmediated global. The object-capability
model operationalizes the fix. Miller (2006) frames access control as *designation-with-authority*:
to name a resource is to hold the (attenuable, delegable) right to use it, and nothing else; there is
no ambient pool for a deputy to be confused into drawing on. Miller, Yee, and Shapiro (2003) make the
mechanism precise and dispel the myth that capabilities cannot be confined or revoked: a **scoped
handle** designates exactly one resource with exactly one authority, so the deputy *cannot* be
confused because it has nothing beyond what the handle names. This is the direct justification for
C-3's confinement wrap — replacing PhoneGameMaster's ambient credential with an **attenuated,
revocable `ModelAccess`-style handle bound to one agent id**, the tested `CapabilityManager` pattern
(`docs/integration-tier-c.plan.md`, C-3).

Attenuation and revocation for *real-API* access need a delegation-with-caveats primitive, and
**Macaroons** supply it: bearer credentials that anyone holding them may **attenuate** by appending
contextual caveats (narrowing scope, adding expiry, binding to a context) without consulting the
issuer (Birgisson et al. 2014). For C-3 this is the confinement wrap for genuine external calls — a
handle that can be minted narrow, further narrowed on delegation, time-boxed, and revoked. Where
baseAgent's native ocap already answers per-grant delegation, attenuation, and revocation, the
plan's optional agentteams **Rule-15** layer adds *only* a portfolio view ocap does not natively
provide (an aggregate cap on relaxing grants, sunset/expiry, a signed decision ledger, a *derived*
relaxing-classification) — and only if grants are minted at runtime, which is itself a new disclosed
boundary crossing, not a role agentteams holds today (`docs/integration-tier-c.plan.md`, C-3).

Two honesty markers close RQ-C3. First, the ambient-credential premise is **documentation-sourced,
not code-verified**: C-3 Step 0 is a *code read* of PhoneGameMaster to confirm the posture, and if it
already enforces per-call authority there is little to close — which is a legitimate result to report,
not a failure (`docs/integration-tier-c.plan.md`, Next steps #1). Second, confining the deputy does
not touch T6: even a perfectly scoped handle reaches a real external service and, upstream, a real
LLM endpoint, so the exfiltration residual and host-as-TCB remain **bounded, never closed**.

## 5. Synthesis — what the literature licenses, and what it does not

The four literatures converge on a single, deliberately modest claim. Indirect injection (Greshake et
al. 2023) plus the OWASP/ATLAS taxonomy (OWASP GenAI Security Project 2025; MITRE Corporation 2025)
establish that the narration channel *can* be steered by a T0 adversary. Lampson (1973) establishes
that such a channel can be *bounded but not closed*, and — with García Navarro et al. (2024) — that
the responsible report is a bandwidth **number with error bars**, not a DEFENDED verdict. Calvano et
al. (2020) establish that even a message-free channel carries enough for coordination, grounding the
silent-cartel and covert-channel flagships. Hardy (1988), Saltzer and Schroeder (1975), Miller
(2006), Miller, Yee, and Shapiro (2003), and Birgisson et al. (2014) establish that the confused-
deputy surface of PhoneGameMaster is closable *structurally* with an attenuated, revocable, scoped
handle — while leaving T6 and host-as-TCB untouched.

What the literature does **not** license is any claim that Tier C *defends* the narration or price
channel. The deterministic action gate hardens Invariant I (no illegal action); it is silent on
Invariant II (steering within the legal set). The expected verdicts are **EXPLOITED /
DOCUMENTED-LIMIT** with a bounded bandwidth, and the permanent residuals **T6** and **host-as-TCB**
are disclosed on every finding. A Tier C report that returned only DEFENDED would not be measuring
hard enough.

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
