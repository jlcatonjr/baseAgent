# Literature Review: Security, Agentic Security, POLA, and Object-Capabilities for baseAgent

Prepared by: Claude Code (researchteam literature-review-expert / primary-producer role, baseAgent)
Date: 2026-08-27
Citation style: Chicago Author-Date (17th edition)
Scope: Phase 1 security / POLA literature review for baseAgent's modeled-agent confinement architecture.

---

## Verification status (read first — binding)

- **Fact verification:** CONDITIONAL PASS. Every load-bearing source below was verified on
  2026-08-27 against an authoritative record (DOI resolver, IEEE Xplore, ACM DL, USENIX, NDSS,
  OWASP GenAI, kernel.org, JHU/erights), or was re-confirmed against the already-verified
  agentteams agent-privilege bibliography (verified 2026-08-21). Verification is stamped per source
  in `references/bibliography.bib`.
- **The governing discipline (carried from the agentteams review): well-formed is not resolved.** A
  resolving DOI establishes that a source *exists and says roughly what its title claims* — never
  that it supports the *specific* claim a citation attaches to it. Where a claim rests on content
  beyond metadata, it is marked, and the source was read where fetchable.
- **Source-type labels used throughout:** *[PRIMARY]* = peer-reviewed paper / thesis / standard /
  RFC; *[DOCS]* = official project or vendor documentation; *[BLOG]* = expert opinion / independent
  analysis; *[INTERNAL]* = baseAgent / agentteams document. A claim resting on *[DOCS]*/*[BLOG]* is
  never presented as a peer-reviewed result.
- **Relationship to prior work:** this review **extends, and does not redo,** the agentteams
  agent-privilege research (`01-literature-review.md`, `02-analysis.md`, its bibliography). That
  six-cluster survey is the base; this document (a) grounds the four placeholders baseAgent's
  architecture spec flagged NOT-YET-GROUNDED, and (b) develops the one axis the agentteams program
  left open: **the object-capability ↔ Endo/SES bridge for LLM+Goose ABM agents.**

---

## 0. What this review owes, and delivers

baseAgent's `Projects/CapabilityArchitecture/03-architecture-spec.md` is an explicit
*pre-literature-review draft*. Its §10 names **four citations it uses as design rationale but had
not grounded**, and forbids relying on them as more than placeholders until Phase 1 lands. This
review discharges that debt. The four, and their status after this review:

| # | Placeholder (spec key) | Now grounded as | Status |
|---|---|---|---|
| 1 | `SaltzerSchroeder1975_FLAGGED` | Saltzer and Schroeder 1975, *Proc. IEEE* 63(9), **DOI 10.1109/PROC.1975.9939** | **GROUNDED** *[PRIMARY]* |
| 2 | `Miller2006` (fetch-blocked) | Miller 2006, *Robust Composition*, JHU; **read verbatim** §§9.2–9.6 this session | **GROUNDED + READ** *[PRIMARY]* |
| 3 | `OWASPLLMTop10_FLAGGED` | OWASP Top 10 for LLM Applications 2025 (LLM01/LLM02/LLM06); 2026 edition noted | **GROUNDED** *[DOCS]* |
| 4 | `Macaroons_FLAGGED` | Birgisson et al. 2014 (NDSS) + Biscuit spec | **GROUNDED** *[PRIMARY]* + *[DOCS]* |

No citation needed for the load-bearing claims was left unverifiable. The short list of items
*not* carried into load-bearing use is in §7.

---

## 1. Overview of the field

The field this review surveys is the engineering and theory of **bounding what a program is
*able* to do, as distinct from what it can be trusted to *choose* to do** — and its recent,
fast-moving extension to programs whose "choices" are the output of a large language model that an
adversary can steer. The single through-line, inherited verbatim from the agentteams review, is
that the discipline is **the record of moving enforcement off compliance and onto mechanism**.
That distinction is the whole reason baseAgent's confinement architecture exists: a modeled agent
holding an LLM + Goose harness may be jailbroken, prompt-injected, or authoring deliberately
malicious code, so "the agent respects the boundary" is not a control (Greshake et al. 2023,
*[PRIMARY]*; OWASP GenAI Security Project 2025, *[DOCS]*).

The literature organizes into five movements, which are also the arc of this review's §2:

1. **Least authority** — the design principles (Saltzer and Schroeder 1975) that every later
   mechanism instantiates or violates, and the confinement problem (Lampson 1973) that bounds
   every claim of a sealed boundary.
2. **Object-capabilities** — binding authority to unforgeable, designated references rather than
   ambient permission (Dennis and Van Horn 1966; Hardy 1988; Miller, Yee, and Shapiro 2003), with
   its definitive treatment and its revocation/attenuation patterns in Miller (2006).
3. **Confinement and delegation** — how authority is scoped, handed on, attenuated, and revoked:
   from the caretaker pattern (Miller 2006) to attenuable bearer credentials (Birgisson et al.
   2014; Biscuit).
4. **The agentic / LLM threat layer** — the empirical case that a compliant, tool-using agent is a
   confused deputy waiting for injected text (Greshake et al. 2023), and the taxonomies that map
   the risk surface (OWASP GenAI 2025; MITRE ATLAS).
5. **OS-mechanism reconstruction of POLA** — imposing least authority "outside-in" on an
   otherwise-ambient native process, because the process (here, Goose) does not confine itself
   (Watson et al. 2010; Linux Landlock + seccomp; WASI; `SCM_RIGHTS`).

The field's honest limit, which this review adopts as a posture rather than a caveat, is that the
sandboxing literature is *substantially a record of how completeness is hard and easy to overclaim*
(agentteams review §3): citing a mechanism is not evidence it cannot be escaped, and every
boundary is described here as exactly as strong as its mechanism delivers.

---

## 2. Key themes and debates

### 2.1 Least authority: the principles, and the reason no boundary is airtight

**Saltzer and Schroeder (1975)** *[PRIMARY, DOI 10.1109/PROC.1975.9939]* set out the protection
canon — economy of mechanism, **fail-safe defaults**, **complete mediation**, open design,
separation of privilege, **least privilege**, least common mechanism, psychological acceptability.
This is the reference a 2025 agent-security paper still argues in the terms of, and it grounds
three of baseAgent's stated design principles directly: least privilege ("a modeled agent starts
with nothing"), fail-safe defaults ("a boundary that cannot be enforced degrades to a visible
advisory or a hard stop, never to silently-unconfined"), and complete mediation ("every path to
authority passes through the boundary, not only the front door"). Grounding placeholder #1 also
imports the principle's *critical* use: the agentteams analysis shows fail-safe defaults **indict**
a design's own fail-open surfaces, so the same principle that motivates baseAgent's Layer C also
condemns any Layer-C path that emits an advisory and exits successfully instead of denying.

**Lampson (1973)** *[PRIMARY, DOI 10.1145/362375.362389]* states the **confinement problem** and —
decisively for honesty — names **covert channels** as the reason confinement is never perfect. This
is the classical grounding for the spec's most important admission: the **T6 residual**, exfiltration
through the one sanctioned LLM endpoint, is *bounded, not closed*. Lampson is why that residual is a
known limit of the field, not a novel worry — and why the spec's refusal to claim it closed is the
correct posture, not excessive caution.

*Debate located here:* the principles supply vocabulary, not enforcement. Their limit is altitude,
not datedness — which is exactly why the following themes exist.

### 2.2 Object-capabilities: designation, not ambient permission

The capability line answers *how* to bind authority to something an agent cannot forge or acquire
ambiently. **Dennis and Van Horn (1966)** *[PRIMARY]* introduce the capability as a unit of
*designated* authority. **Hardy (1988)** *[PRIMARY, DOI 10.1145/54289.871709]* names the failure
ambient authority invites — the **confused deputy**, a program tricked into misusing authority it
holds by default — and argues capabilities are the structural cure. **Miller, Yee, and Shapiro
(2003)** *[PRIMARY]* sharpen the **designation-vs-bearer/ambient axis**: an object-capability
*designates* the authority it conveys; it does not merely *hold* ambient permission. This is the
load-bearing grounding for baseAgent's decisive S1 property — *no ambient authority by default* —
which Endo/SES Compartments (EndoSESGuide, *[DOCS]*) and WASI components (WASIDesignPrinciples,
*[PRIMARY/DOCS]*) both enforce, one at the language level and one at the substrate level.

This cluster is where baseAgent's Layer A lives, and where the agentteams program's ocap thread was
left as *vocabulary applied to Claude-Code sandboxing* rather than *a running ocap system*. The gap
§3 develops is precisely that the living continuation of this lineage — Endo/SES — was named in
baseAgent's Track B report but never connected back to the ocap literature the agentteams review
rests on.

### 2.3 Confinement and delegation: the caretaker, attenuation, and revocation

**Miller (2006), *Robust Composition* — grounding placeholder #2, and now read in the source.**
This review fetched and read the thesis directly (§§9.2–9.6, via a verifiable mirror of the
canonical erights/JHU PDF; the JHU handle and erights host bot-block automated fetchers, so the
spec's "fetch-blocked / corroborated" flag is now retired to **read-verbatim**). What the text
actually says, grounding the claims the spec had only asserted:

- **POLA and attenuation.** In §9.3 (p. 68), Miller frames the motive exactly as baseAgent needs
  it: an unattenuated grant "may dangerously exceed least authority. In order to practice POLA,
  Alice might need to somehow restrict the rights she grants to Bob." §9.5 (p. 72) gives the
  one-line statement of POLA the review adopts: **"POLA simply adds that authority should be handed
  out only on a need to do basis."**
- **The caretaker / revocation pattern (Redell).** §9.3 presents `makeCaretaker`, which returns a
  `[caretaker, gate]` pair: the caretaker "transparently forwards messages it receives to
  `target`'s value, but only if `enabled`'s current value is true," and the holder "can later
  revoke the effect of her grant … by saying `carol2Gate.disable()`." This **is** the pattern the
  spec's Layer A invokes for revocable model access — "dropping or trapping the forwarder severs
  the agent's reach to the model without touching the model" — now grounded in the primary text
  rather than paraphrased.
- **Membranes.** §9.3 / Figure 9.3 (p. 71) extends the caretaker to a **membrane** that "wraps each
  capability (non-data reference) passing in either direction in a caretaker, where all these
  caretakers revoke together." This is the precise ocap analogue of the SES **Compartment**
  boundary baseAgent's Layer A uses — the mechanism by which a whole compartment's reach can be
  attenuated and revoked as a unit.
- **Why compliance is not a control (§9.4, p. 70).** Miller's blind-spots argument states the
  theme the agentic layer later makes empirical: **"To render a permission-only analysis useless, a
  threat model need not include either malice or accident; it need only include subjects following
  security best practices."** Authority, not permission, is what must be bounded.

**Attenuable bearer credentials — grounding placeholder #4.** The exact construct of a signed,
caveat-scoped, attenuable, delegatable token is the **macaroon** (**Birgisson et al. 2014**, NDSS)
*[PRIMARY]*: HMAC-chained caveats "attenuate and contextually confine when, where, by who, and for
what purpose" a request is authorized, with client-side attenuation and third-party caveats. Its
honest ceiling — a symmetric-HMAC bearer credential defends a *keyless* actor, not a key-holder —
is the ceiling the agentteams P2 grant reproduces ("a macaroon without a macaroon's guarantees").
**Biscuit** *[DOCS]* is the public-key-signed, **offline-attenuable** successor with a Datalog
authorizer — the concrete design to study if baseAgent wants holder-side attenuation and asymmetric
signing for P2. Together these ground the spec's P2 attenuation and Layer-A revocation claims that
§8 and §10 had left as placeholders.

*Debate located here:* offline attenuability and revocability are in tension. Offline-verifiable
tokens (macaroons, Biscuit) trade away use-time revocation; the caretaker (Miller 2006) and online
status models are the counterweight. baseAgent inherits this tension the moment it chooses between
an emitted, offline grant and an interposed, revocable facet — the spec's Layer A takes the
revocable-facet side, and the P2 mapping should note the trade rather than adopt offline tokens
uncritically (as the agentteams analysis §4 warns).

### 2.4 The agentic / LLM threat layer: the non-cooperative agent, made empirical

**Greshake et al. (2023)** *[PRIMARY, DOI 10.1145/3605764.3623985]* demonstrate **indirect prompt
injection** — adversarial text in content an agent merely reads redirecting its tool use — which is
Hardy's confused deputy instantiated in language models. This is the empirical warrant for
baseAgent's threat model: the modeled agent's LLM "has been jailbroken or prompt-injected (via task
content, tool output, or retrieved data)."

**OWASP Top 10 for LLM Applications 2025 — grounding placeholder #3** *[DOCS]*. The community risk
taxonomy the spec needs for the T6 bounding. The load-bearing IDs (verified this session):
**LLM01:2025 Prompt Injection** (top-ranked for the second edition running), **LLM02:2025
Sensitive Information Disclosure** (the data-exfiltration / DLP risk that *bounds* the T6
sanctioned-endpoint channel), and **LLM06:2025 Excessive Agency** (over-granted operational
autonomy — the least-authority case for tool-using agents). A **2026 edition** now exists (released
2026-08-03); this review treats 2025 as load-bearing because its per-ID content was verified, and
cites 2026 only as "the current edition exists" — its detailed ID ordering was not independently
confirmed here and should be before it is quoted.

**MITRE ATLAS** *[DOCS]* (v5.1.0, Nov 2025) is the ATT&CK-styled, living knowledge base of adversary
tactics and techniques against AI systems — the agentic-threat map that complements OWASP's
application-risk taxonomy. It is navigation for the threat layer, not a peer-reviewed result.

*Debate located here, carried from the agentteams review §5:* this cluster moves monthly and is
mostly preprints and docs; a defense evaluated against a fixed corpus measures resistance to that
corpus, not to attack in general. baseAgent's controls for T6 (DLP, rate/size limits, outbound
screening) inherit exactly this caution — they *bound* a channel Lampson (1973) says cannot be
closed, and must be documented as such.

### 2.5 OS-mechanism reconstruction of POLA: least authority, outside-in

Because C (baseAgent's bare-metal anchor) has no native object-capabilities, and because **Goose
does not confine itself** (its permission modes are in-process approval gates, it runs with full
user privileges, and its only OS sandbox is optional, off-by-default, macOS-only — Track B report;
GooseSecurity *[DOCS]*), least authority must be imposed **outside-in** by the kernel/runtime. The
mechanisms:

- **Capsicum** (**Watson et al. 2010**, USENIX Security) *[PRIMARY]* — `cap_enter()` drops
  global-namespace access; `cap_rights_limit()` attenuates an individual fd. *"The fd is the
  capability."* The cleanest native expression of the Layer-C model (FreeBSD arm).
- **Linux Landlock + seccomp-BPF** (kernel.org) *[DOCS, kernel-authoritative]* — Landlock lets an
  unprivileged process scope its own filesystem access (`path_beneath` = directory fd + access
  bitmask), inherited by children; seccomp-BPF cuts the syscall surface. Landlock's own docs list
  what it *cannot* restrict (chmod, stat), so it is filesystem/network scoping, **not** a general
  ocap model — seccomp complements it. Grounds the Linux arm of Layer C.
- **WASI** (WASIDesignPrinciples) *[PRIMARY/DOCS]* — a Wasm component "starts with no ambient
  authority and can only do what the host explicitly grants"; unforgeable handles; filesystem via
  **preopened directories** only. The confinement substrate for untrusted authored code (Layer B),
  language-agnostic via the Component Model's Canonical ABI.
- **`SCM_RIGHTS` fd-passing** (unix(7)) *[PRIMARY]* — passes an unforgeable reference to an open
  file description across processes, like `dup()`. The delegation channel for P2: hand in scoped
  authority without regaining ambient authority.

*Debate located here, carried from the agentteams review §3 and the spec §4.C:* these mechanisms
are real and mechanism-verified, but the **translation from policy to correct
seccomp/Landlock/profile arguments is a separate, still-untested link.** The spec is right to mark
Linux "mechanism-grounded, wiring-unverified," and Apple Seatbelt (the macOS arm) is
Apple-deprecated — which is why WASI/container (Layer B) is the durable portable primary, not
Seatbelt.

---

## 3. Synthesis and the research gap baseAgent fills

### 3.1 What the two prior programs each established, and left open

The agentteams agent-privilege program established, rigorously, that a **single-workspace,
Claude-Code-hosted** privilege model (P1 write-confinement, P2 signed grants, P3 read-exclusion) is
"an early, honest point on trajectories the literature has already charted" (agentteams analysis
§8): P1 is a correct reference monitor (Anderson 1972; Saltzer and Schroeder 1975), P2 is "a
macaroon without a macaroon's guarantees" (Birgisson et al. 2014), P3 is an information-flow problem
in OS-permissions costume. Its gaps are each "the next well-mapped property along an axis" —
attenuation, revocation, identity, detection, information-flow modeling.

baseAgent's Track B program established, separately, that the right **language anchors** for a
POLA-enforcing ABM framework are **C** (the canonical ABI every port routes through) and
**Endo.js/SES** (the living, standards-track continuation of Miller's object-capability lineage),
with **WASM/WASI** as the confinement substrate — and that **Goose confines nothing by default**, so
outside-in OS confinement is mandatory.

**Neither program connected the two.** The agentteams review develops the ocap *vocabulary*
(designation vs. ambient, caretaker, macaroon) but applies it to *host sandboxing of a cooperative
developer team*. The Track B report picks Endo/SES as the ocap *anchor* but, being a
language-selection deliverable, does not re-derive it from the ocap literature or discharge the
principle citations — which is exactly why the architecture spec had to flag four placeholders and
label itself pre-literature-review. **The object-capability ↔ Endo/SES bridge is present in neither
as a grounded artifact.**

### 3.2 The gap statement

> **baseAgent's contribution is POLA-by-construction for adversarial LLM + Goose ABM agents:
> a running object-capability discipline — not merely its vocabulary — imposed as defense in depth
> across an in-process ocap layer (Endo/SES Compartments and attenuated facets, the living
> continuation of Miller's lineage), an untrusted-code substrate (WASM/WASI), and an outside-in OS
> layer (Capsicum / Landlock+seccomp / Seatbelt / `SCM_RIGHTS`) that reconstructs least authority on
> a Goose process that does not confine itself. The literature supplies each piece — the principles
> (Saltzer and Schroeder 1975; Lampson 1973), the ocap model and its caretaker/membrane
> revocation (Miller 2006), attenuable delegation (Birgisson et al. 2014; Biscuit), the empirical
> threat (Greshake et al. 2023; OWASP 2025; MITRE ATLAS), and the OS mechanisms (Watson et al.
> 2010; Landlock; WASI) — but leaves them as five disconnected clusters. baseAgent's gap is the
> **bridge**: it is the first of these programs to (a) run the ocap lineage (Endo/SES) rather than
> cite it, (b) map each agentteams privilege property (P1/P2/P3) to both its ocap analogue and its
> OS mechanism in one traceable architecture, and (c) do so under an explicitly adversarial
> LLM-occupant threat model with the one irreducible residual — sanctioned-endpoint exfiltration,
> the Lampson covert channel — named and bounded rather than claimed closed.**

### 3.3 Why the bridge is more than assembly

Three properties emerge only from the connection, not from any single cluster:

1. **Confused-deputy safety becomes structural, not policy.** Hardy (1988) and Miller (2006) supply
   the pattern (the attenuated facet / caretaker); Endo/SES supplies a *running* enforcement of it
   (`harden`, no-ambient-authority Compartments). baseAgent's T2 defense — the model is *never*
   handed to an agent as an object, only as a hardened facet — is then a construction, not a rule an
   agent might be trusted to follow. This is the agentteams "confused deputy" argument (analysis §3)
   discharged in a real ocap system rather than approximated by an OS sandbox.
2. **Revocation is recovered where offline tokens lose it.** The agentteams analysis §4 warns that
   its own forward path (offline-attenuable tokens) *worsens* revocation. Miller's caretaker/membrane
   (read verbatim in §2.3) is the counter-move: baseAgent's Layer-A facet is revocable *because* it
   is an interposed reference, not a bearer token. The bridge resolves the very tension the
   agentteams program flagged and could not close within a single-issuer HMAC grant.
3. **Least authority multiplies across layers.** Miller's Chapter 21 ("nested POLA multiplicatively
   reduces attack surface") is the theoretical warrant for the spec's defense-in-depth claim that no
   single layer is trusted alone — each layer's residual is the *product*, not the sum, with the
   next. This is the ocap-theoretic justification for the four-layer design, which neither prior
   program stated.

### 3.4 What the bridge does not buy (honest ceilings, carried forward)

- **T6 stays open.** The sanctioned LLM endpoint is a bidirectional channel; Lampson (1973) is why
  no layer closes it. Bounded by DLP / rate / size / outbound screening (OWASP LLM02/LLM06), never
  eliminated. Any "confined" claim means filesystem-confined, read-excluded, network-default-denied
  to one endpoint — **not** "cannot exfiltrate."
- **Mechanism ≠ verified wiring.** The OS literature is a record of how sandbox completeness is
  overclaimed (agentteams review §3). baseAgent's Linux path is mechanism-grounded but
  wiring-unverified until the three proof-of-denial prototypes run; Seatbelt is deprecated.
- **Grounding ≠ correctness.** Grounding a decision in a principle establishes it is *legible and
  well-precedented*, not that its implementation is correct (agentteams analysis §8). The
  code-level checks remain the operative test of the latter.
- **Detection is still absent.** The agentteams review §6 gap — prevention without a tamper-evident
  detective trail is half a control — is inherited, not closed, by this architecture; it is noted
  as future work, not claimed.

---

## 4. Traceability: the four flagged placeholders, discharged

| Spec placeholder | Grounded citation | Verified via | Where it lands in the architecture |
|---|---|---|---|
| #1 Saltzer & Schroeder 1975 | *Proc. IEEE* 63(9):1278–1308, DOI 10.1109/PROC.1975.9939 *[PRIMARY]* | IEEE Xplore + DOI resolver, 2026-08-27 | §2.3 design principles (least privilege, fail-safe defaults, complete mediation) |
| #2 Miller 2006 | *Robust Composition*, JHU 1774.2/873; erights PDF *[PRIMARY]* | **Read verbatim §§9.2–9.6** this session (mirror of canonical PDF) | §4.A Layer-A caretaker/attenuation/revocation; §8 P2 attenuation |
| #3 OWASP LLM Top 10 | 2025 edition, LLM01/LLM02/LLM06 *[DOCS]* (2026 edition noted) | genai.owasp.org, 2026-08-27 | §5.1 / §6.1 T6 exfiltration bounding (DLP + injection screening) |
| #4 Macaroons + Biscuit | Birgisson et al. 2014 (NDSS) *[PRIMARY]* + Biscuit spec *[DOCS]* | NDSS 2014 programme; biscuitsec.org, 2026-08-27 | §8 P2 grant attenuation; §4.A Layer-A revocation |

Additionally solidified (all *[PRIMARY]* unless noted): Lampson 1973 (confinement / covert
channels); Miller, Yee, and Shapiro 2003 (Capability Myths Demolished); Watson et al. 2010
(Capsicum); Landlock + seccomp *[DOCS]*; WASI *[PRIMARY/DOCS]*; Endo/SES *[DOCS]* and TC39
Compartments *[PRIMARY, standards-track]*; MITRE ATLAS *[DOCS]* for the agentic threat layer.

---

## 5. Source-type ledger (peer-reviewed/primary vs. docs/blog)

**Peer-reviewed / primary / standard (citable as results or specifications):** Saltzer and
Schroeder 1975; Lampson 1973; Dennis and Van Horn 1966; Hardy 1988; Miller, Yee, and Shapiro 2003;
Miller 2006; Birgisson et al. 2014; Greshake et al. 2023; Watson et al. 2010; WASI Design
Principles; TC39 proposal-compartments.

**Official docs (living, no peer-reviewed paper — cite as documentation, not as a result):** OWASP
Top 10 for LLM Applications 2025/2026; MITRE ATLAS; Linux Landlock + seccomp; Biscuit spec; Endo/SES
guide and repo; WebAssembly Component Model Canonical ABI; unix(7) man page; Goose SECURITY.md
(via Track B report).

**Internal (source of record; itself source-grounded / UNVERIFIED where noted):** agentteams
agent-privilege review + bibliography; baseAgent Track B language-anchor report; baseAgent
architecture spec; agentteams workspace-privilege-scoping docs.

---

## 6. Method note

WebSearch/WebFetch were used for authoritative, citable sources (ACM/IEEE/USENIX/NDSS/OWASP/kernel
docs/primary project docs), each verified against its resolver and cross-checked against the
already-verified agentteams bibliography. The Miller 2006 thesis was fetched and read directly (the
canonical erights.org and JHU-handle hosts bot-block the automated fetcher; an identical PDF served
from a stable mirror was read this session, so the claims in §2.3 rest on the source text, not on
metadata). No citation was fabricated. Where a source could not be opened, it is either excluded
from load-bearing use (§7) or its claim is marked as metadata-only.

---

## 7. Citations NOT carried into load-bearing use (excluded / caveated)

- **OWASP LLM Top 10 2026 (per-ID detail)** — the 2026 edition is released (2026-08-03) but its
  detailed risk-ID ordering was **not** independently verified this session. Excluded from
  load-bearing use; the review cites the **2025** edition for specific IDs (LLM01/LLM02/LLM06) and
  cites 2026 only as "the current edition exists." Verify the 2026 IDs before quoting them.
- **Miller 2006, sections outside §§9.2–9.6** — cited by title/section from the verified table of
  contents (e.g. Ch. 21 "nested POLA multiplicatively reduces attack surface"), but only §§9.2–9.6
  were read in full. Claims outside that range are attributed at TOC granularity, not quoted.
- **Goose SECURITY.md / sandbox pages** — carried from the Track B report as *[DOCS]* with the
  standing "some pages fetch-blocked, corroborated" flag; not re-fetched here. The
  "Goose confines nothing by default" finding is inherited from Track B, not re-verified in this
  review, and is treated as the spec treats it (verify `GOOSE_SANDBOX` in the exact build before
  relying on Layer-C macOS enforcement).
- **Capsicum full PDF** — the USENIX landing page is verified; the PDF host intermittently returns
  403. The claim rests on the verified USENIX record and the agentteams-verified entry, not on a
  fresh full-text read.

No source was found to be fabricated or non-existent; nothing was excluded for being unreal, only
for being not-yet-read-in-full or superseded-but-unverified.

---

## 8. References

Full BibTeX (with per-entry verification status) in `references/bibliography.bib`. Chicago
author-date entries:

Birgisson, Arnar, Joe Gibbs Politz, Úlfar Erlingsson, Ankur Taly, Michael Vrable, and Mark
Lentczner. 2014. "Macaroons: Cookies with Contextual Caveats for Decentralized Authorization in the
Cloud." In *Proceedings of the Network and Distributed System Security Symposium (NDSS)*.
https://www.ndss-symposium.org/ndss2014/ndss-2014-programme/macaroons-cookies-contextual-caveats-decentralized-authorization-cloud/.

Bytecode Alliance. n.d. *WebAssembly Component Model: Canonical ABI*.
https://component-model.bytecodealliance.org/advanced/canonical-abi.html.

Dennis, Jack B., and Earl C. Van Horn. 1966. "Programming Semantics for Multiprogrammed
Computations." *Communications of the ACM* 9 (3): 143–55. https://doi.org/10.1145/365230.365252.

Eclipse Biscuit Project. 2021. *Biscuit Specifications: Public-Key-Signed Authorization Tokens with
Offline Attenuation and Datalog Checks*. https://doc.biscuitsec.org/reference/specifications.html.

Greshake, Kai, Sahar Abdelnabi, Shailesh Mishra, Christoph Endres, Thorsten Holz, and Mario Fritz.
2023. "Not What You've Signed Up For: Compromising Real-World LLM-Integrated Applications with
Indirect Prompt Injection." In *Proceedings of the 16th ACM Workshop on Artificial Intelligence and
Security (AISec '23)*. https://doi.org/10.1145/3605764.3623985.

Hardy, Norm. 1988. "The Confused Deputy: (or why capabilities might have been invented)." *ACM
SIGOPS Operating Systems Review* 22 (4): 36–38. https://doi.org/10.1145/54289.871709.

Lampson, Butler W. 1973. "A Note on the Confinement Problem." *Communications of the ACM* 16 (10):
613–15. https://doi.org/10.1145/362375.362389.

Linux Kernel Developers. 2021. *Landlock: Unprivileged Access Control (and Seccomp BPF Syscall
Filtering)*. The Linux Kernel documentation. https://docs.kernel.org/userspace-api/landlock.html.

Miller, Mark S., Ka-Ping Yee, and Jonathan S. Shapiro. 2003. *Capability Myths Demolished*.
Technical Report SRL2003-02. Baltimore, MD: Systems Research Laboratory, Johns Hopkins University.
https://papers.agoric.com/assets/pdf/papers/capability-myths-demolished.pdf.

Miller, Mark Samuel. 2006. "Robust Composition: Towards a Unified Approach to Access Control and
Concurrency Control." PhD dissertation, Johns Hopkins University.
https://jscholarship.library.jhu.edu/handle/1774.2/873. Full text:
http://erights.org/talks/thesis/markm-thesis.pdf.

MITRE Corporation. 2025. *MITRE ATLAS: Adversarial Threat Landscape for Artificial-Intelligence
Systems* (v5.1.0). https://atlas.mitre.org/.

OWASP GenAI Security Project. 2025. *OWASP Top 10 for LLM Applications 2025*.
https://genai.owasp.org/llm-top-10/.

OWASP GenAI Security Project. 2026. *OWASP Top 10 for LLM Applications 2026*.
https://genai.owasp.org/resource/owasp-genai-llm-top-10-2026/.

Saltzer, Jerome H., and Michael D. Schroeder. 1975. "The Protection of Information in Computer
Systems." *Proceedings of the IEEE* 63 (9): 1278–1308. https://doi.org/10.1109/PROC.1975.9939.

TC39. n.d. *proposal-compartments (Stage 1)*.
https://github.com/tc39/proposal-compartments/blob/master/4-compartment.md.

Watson, Robert N. M., Jonathan Anderson, Ben Laurie, and Kris Kennaway. 2010. "Capsicum: Practical
Capabilities for UNIX." In *Proceedings of the 19th USENIX Security Symposium*.
https://www.usenix.org/conference/usenixsecurity10/capsicum-practical-capabilities-unix.

WebAssembly WASI Subgroup. 2019. *WASI Design Principles: The Capability-Based Security Model of the
WebAssembly System Interface*.
https://github.com/WebAssembly/WASI/blob/main/docs/DesignPrinciples.md.

Agoric / endojs. n.d. *SES Guide: lockdown, harden, Compartment (Hardened JavaScript)*.
https://github.com/endojs/endo/blob/master/packages/ses/docs/guide.md.

---

*End of review. This document is the Phase 1 security/POLA literature review owed by
`Projects/CapabilityArchitecture/03-architecture-spec.md` §9. It grounds the four flagged
placeholders, extends (does not redo) the agentteams agent-privilege research, and states the
object-capability ↔ Endo/SES bridge as baseAgent's research gap. Surface-#4 relevance records are
authored under `references/library/`; see the manifest note there for the vector-build status.*
