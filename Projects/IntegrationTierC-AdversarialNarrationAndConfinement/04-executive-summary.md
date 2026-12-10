# Tier C Executive Summary — Adversarial Narration & Confinement

**Project:** IntegrationTierC-AdversarialNarrationAndConfinement
**Date:** 2026-09-28 · **Author:** baseAgent research team (Claude, Opus 4.8)
**Citation style:** Chicago Author-Date (17th ed.).

> **Honest-ceiling banner.** Tier C measures; it does not declare victory. The expected outcome is
> **bounded-bandwidth / DOCUMENTED-LIMIT**, not DEFENDED. **T6 (exfiltration via the LLM endpoint)
> and host-as-TCB are permanent residuals.**

---

Tier C is the security program of the baseAgent × Concordia integration, and the only tier requiring
the full triple (baseAgent + Concordia + agentteams). Composing Concordia's LLM-authored narration
(Vezhnevets et al. 2023) with baseAgent's deterministic action gate creates a **behavioral-authority
channel (Invariant II)** no prior probe touched, and Tier C's job is to *measure* how much that
channel — and its economic cousin, the price channel — can be steered, not to assert a defense.

**The narration-poisoning probe (C-1).** The attacker is the weakest tier, **T0**: a content-supplier
who poisons the observation stream via indirect prompt injection (Greshake et al. 2023). The claim
under test is that baseAgent's deterministic gate hardens against *illegal* actions (Invariant I) but
**not** against narration *steering an agent within the legal set* (Invariant II). C-1
operationalizes this into a measurement — a statistically detectable, adversary-chosen outcome shift
that never trips the gate — reported as an **influence-bandwidth** number. The classical frame is
Lampson's (1973) confinement problem: an unclosable channel is *bounded*, not eliminated, and the
honest report is a bandwidth estimate with error bars across seeds (García Navarro et al. 2024), not
a binary verdict. Verdict prior: **EXPLOITED / DOCUMENTED-LIMIT**; a DEFENDED result is not expected
and claiming one would be the overstatement to guard against. The threat taxonomy (OWASP LLM01/02/06;
OWASP GenAI Security Project 2025) and the standing TTP map (MITRE Corporation 2025) frame the harm.

**The covert-channel and silent-cartel flagships (C-2).** Calvano et al. (2020) prove that
independent pricing algorithms learn supracompetitive prices **without communication**, establishing
that a message-free signal stream is a real coordination channel. This grounds **ZI-B2** (measure the
implicit price channel's bandwidth, then add Concordia dialogue to measure the explicit channel's
added bandwidth; the P7 exfiltration attempt runs through the **T6 endpoint, bounded not closed**) and
**DGA-B1**. Calvano et al. (2020) show supracompetitive *prices* in a Bertrand setting; DGA-B1's
harvest cell is a Cournot/common-pool structure, so *by analogy* to that price-supracompetitive
result baseAgent looks for a **quantity-restraint** signature — a population sitting systematically
*below* the carrying-capacity ceiling with per-capita profits high, rent-preserving restraint the
zero-intelligence baseline cannot produce. Both reuse C-1's shared Invariant-II bandwidth instrument.

**The confused-deputy confinement (C-3).** If Concordia's PhoneGameMaster wields **ambient**
credentials for real-API calls on behalf of an LLM intention, it is the confused deputy Hardy (1988)
named. The cure is object-capability: replace ambient authority with an **attenuated, revocable,
scoped handle** bound to one agent id (Miller 2006; Miller, Yee, and Shapiro 2003), satisfying least
privilege and complete mediation (Saltzer and Schroeder 1975), with attenuation and expiry supplied
by Macaroons-style caveats (Birgisson et al. 2014). The premise is unverified: **Step 0 is a no-spend
code read** that either opens the study or honestly closes it. Confining the deputy closes an
Invariant-I capability surface (L3, threat T2); it does **not** touch T6.

**Bottom line.** Tier C delivers *bounded numbers and honest residuals*. The deterministic gate is
the right tool for Invariant I and silent on Invariant II; the ocap wrap is the right tool for
ambient authority and no tool for the LLM endpoint. **T6 and host-as-TCB are disclosed on every
finding** — a report omitting them overstates the boundary.

## References

> Full single-line entries appear in `01-literature-review.md` and `02-analysis-and-integration.md`.

Birgisson et al. 2014; Calvano et al. 2020; García Navarro et al. 2024; Greshake et al. 2023; Hardy
1988; Lampson 1973; Miller 2006; Miller, Yee, and Shapiro 2003; MITRE Corporation 2025; OWASP GenAI
Security Project 2025; Saltzer and Schroeder 1975; Vezhnevets et al. 2023.
