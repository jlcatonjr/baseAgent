# baseAgent Licensing Review & Recommendation

**Date:** 2026-09-28 · **Author:** baseAgent (Claude, Opus 4.8)
**Status:** Recommendation for operator decision. Audited (@technical-validator: repo facts confirmed;
@adversarial: no HIGH, honesty fixes applied — the A-over-B pivot is now stated outright in §5;
@conflict-auditor: internally consistent). Plan/CSV: `tmp/by-week/2026-W40/baseagent-licensing-and-tier-plans.*`.
**Scope:** Which open-source license baseAgent should adopt, and why. **Not legal advice** — the full
license text and an institutional/counsel sign-off are required before formal adoption (§8).

---

## 1. The urgent finding: baseAgent is *not open source today*

baseAgent has **no `LICENSE` file at the repo root** (re-confirmed 2026-09-28; also flagged by the two
prior GDM-Concordia reports and the model-development report). Under the Berne Convention and U.S.
copyright law, absence of a license means **all rights reserved by default** — the code is *source-visible*
but **legally proprietary**. Nobody may reuse, modify, redistribute, or embed it without individual
permission. Concretely this blocks:

- **The integration program itself.** Every Concordia-touching recommendation in the tier plans hinges on
  compatible licensing (the model-development report's non-negotiable "resolve licensing before vendoring"
  constraint). Concordia is Apache-2.0; a baseAgent with no license cannot be combined with it or
  distributed.
- **The multi-substrate goal.** The C/Rust/C++/Julia/Endo.js ports are meant to be *embedded and ported* by
  others; that is impossible without a grant of rights.
- **The scholarly program.** Reproducibility and academic reuse of the reference implementations require a
  license others can rely on.

**Adopting *any* OSI-approved license is therefore strictly better than the status quo *for the
open-source goal*.** The question is only *which* (and, per §8, the choice is hard to reverse once
contributors accrue).

---

## 2. What "conforms most to open source" means — the fork

"Open source" has a precise benchmark (the OSI Open Source Definition) that **many** licenses satisfy
fully — MIT, BSD, Apache-2.0, MPL-2.0, LGPL, GPL, and AGPL are all OSI-approved. So "conforms *most*"
cannot mean "is OSI-approved"; it resolves along a well-known values axis:

- **Reading A — maximize freedom to use (permissive / OSI-pragmatic).** The license that lets the most
  people do the most things, including combining with proprietary code, best embodies "anyone may use,
  study, modify, and share." → MIT, BSD, **Apache-2.0**.
- **Reading B — maximize protection of freedom (copyleft / FSF-ethical).** The license that uses copyright
  to *guarantee* the four freedoms propagate to every downstream user — closing proprietary enclosure —
  most faithfully serves the open-source *ethos*. → GPL-3.0, and **AGPL-3.0** (which also closes the
  network/SaaS loophole via §13).

Both readings are legitimate. This report **recommends under Reading A for baseAgent's specific goals**
(§5), names the **Reading-B answer explicitly** (AGPL-3.0) with the exact conditions under which it should
win, and gives the operator a decision matrix rather than a bare verdict.

---

## 3. Candidate decision matrix

| License (SPDX) | Type | Explicit patent grant | Copyleft scope | Network (SaaS) clause | GPLv3-compatible | Embed/port friction | Concordia (Apache-2.0) fit |
|---|---|:--:|---|:--:|:--:|---|---|
| **MIT** | permissive | ✗ | none | ✗ | ✅ | none | ✅ combine freely |
| **BSD-3-Clause** | permissive | ✗ | none | ✗ | ✅ | none | ✅ |
| **Apache-2.0** | permissive | ✅ (+ defensive termination) | none | ✗ | ✅ (one-way) | none | ✅ **same license** |
| **MPL-2.0** | weak copyleft | ✅ | per-file | ✗ | ✅ | low (file-level) | ✅ (file boundary) |
| **LGPL-3.0** | weak copyleft | ✅ | library, dynamic-link carve-out | ✗ | ✅ | medium (relink duty) | combinable |
| **GPL-3.0** | strong copyleft | ✅ | whole derivative work | ✗ | ✅ (is GPLv3) | high (whole work → GPL) | one-way: Apache→GPLv3 |
| **AGPL-3.0** | network copyleft | ✅ | whole work + §13 network use | ✅ | ✅ (is AGPLv3) | high + service duty | one-way: Apache→AGPLv3 |

Notes verified against primary sources: Apache-2.0 carries an **express patent-license grant plus a
defensive-termination clause** (patent licenses end if the licensee sues over patents), and is
**one-directionally GPLv3-compatible** — Apache-2.0 code may be included in a GPLv3 work, not the reverse;
the FSF made GPLv3 compatible with Apache's patent clauses precisely because it considers them *good*
(Apache-2.0 is *not* GPLv2-compatible). AGPL-3.0 is GPLv3 **plus §13**, requiring that users interacting
with the software *over a network* be offered its source; it was OSI-approved on 2008-03-03.

---

## 4. baseAgent-specific selection criteria

1. **It is an embeddable, multi-substrate *framework/library*.** Its entire value proposition is being
   ported into and embedded by other programs across C/Rust/C++/Julia/Endo.js. For libraries meant to be
   embedded broadly, **permissive licensing is the ecosystem norm** and maximizes reach; whole-work
   copyleft (GPL) would force every embedding program to become GPL, defeating the porting goal.
2. **It must interoperate with — and per the tier plans, vendor — Concordia (Apache-2.0).** Matching
   Apache-2.0 makes combination and vendoring *trivial and symmetric*; any GPL-family choice makes the
   combined work GPL/AGPL (one-way), which is workable for a research artifact but not for a broadly
   embeddable one.
3. **It embodies novel security/capability mechanisms** (POLA ocap, caveat/attenuation, confinement).
   Novel mechanisms carry **patent-exposure risk**; an **explicit patent grant + defensive termination**
   (Apache-2.0, MPL-2.0, the GPL family) is materially safer than MIT/BSD, which grant no patent rights.
   This is the strongest reason to prefer Apache-2.0 *over* MIT.
4. **It is a scholarly artifact** — citation, reproducibility, and low-friction academic reuse favor a
   widely-understood permissive license.
5. **The one genuine pull toward copyleft: the "secure-production medium."** baseAgent explicitly
   contemplates *serving* confined LLM-augmented agents (the boundary/red-team program). If the project's
   value is that **deployed confined-agent services stay open and auditable**, AGPL-3.0's §13 network
   clause aligns with that transparency ethic better than any permissive license. This is the condition
   under which Reading B should win (§5).

---

## 5. Recommendation

### Primary: **Apache License 2.0** (`SPDX: Apache-2.0`)

**Stating the pivot outright (so this is a fit judgment, not a redefinition):** we recommend Apache-2.0
*not* because it is "more open source" in the abstract — by the ethos/Reading-B measure, copyleft
(AGPL/GPL) has the stronger claim — but because baseAgent's embeddability and Concordia-interop goals make
Reading A's *practical, interoperable* openness the better fit for this specific project. With that said,
for baseAgent's actual goals Apache-2.0 is the license that best conforms to open source **as a practical,
interoperable commons**:

- **Fully OSI-approved and FSF-recognized as free.** It satisfies the Open Source Definition without
  qualification.
- **Explicit patent grant + defensive termination** — protects the *ecosystem's* openness against patent
  enclosure, a real freedom-protection that MIT/BSD lack, and the right posture for a novel
  security-mechanism codebase.
- **Symmetric compatibility with Concordia** (also Apache-2.0) — makes the tier plans' vendoring lawful
  and simple, and remains **one-way GPLv3-compatible** so copyleft downstreams are not foreclosed.
- **Zero embedding friction** across all substrate ports — the multi-language porting goal is preserved.
- **Resolves the all-rights-reserved blocker** immediately and is the modern default for open,
  collaboratively-built infrastructure (Kubernetes, TensorFlow, Apache projects, and Concordia itself).

Against MIT/BSD, Apache-2.0 wins on the patent grant and the explicit NOTICE/attribution machinery
(useful for a citable scholarly artifact) at a small cost in verbosity. That trade favors Apache-2.0 here.

### The Reading-B answer, stated plainly: **AGPL-3.0**

If the operator's intent behind "conforms most to open source" is **maximal protection of software freedom
against proprietary/SaaS enclosure** — the strongest ethical reading — the answer is **AGPL-3.0**. It is
the most copyleft OSI license and the only one whose §13 keeps *network-served* baseAgent deployments open,
which resonates with the project's own transparency/auditability values in the secure-production medium.
**Switch to AGPL-3.0 if, and only if,** the project prioritizes guaranteeing downstream/served openness
over broad embeddability and permissive interop — accepting that it will deter some adopters, make the
C/Rust/etc. ports GPL-encumbered for embedders, and turn Concordia interop into a one-way AGPLv3 combined
work. (GPL-3.0 is the same choice without the network clause, for a non-served library.)

### Minimalist fallback: **MIT**

If the operator wants the simplest possible permissive grant and is willing to forgo an explicit patent
license, MIT is the lightest OSI-approved option. Acceptable, but strictly weaker than Apache-2.0 on
patent protection for this codebase.

**Bottom line:** adopt **Apache-2.0** unless the project deliberately chooses copyleft protection over
embeddability, in which case adopt **AGPL-3.0**. Either ends the far worse status quo of no license at all.

---

## 6. Consequences for the integration program (the planning link)

The licensing choice is itself the model-development report's non-negotiable constraint
"resolve licensing before vendoring," so it directly reshapes the tier plans:

- **Apache-2.0 upgrades every Concordia-touching item from "arm's-length interop only" to "vendorable."**
  (Design-porting needs no license — ideas are not copyrightable — so Tier A can port the
  logic-of-appropriateness *design* even pre-license; what Apache-2.0 specifically unlocks is reusing
  Concordia's **prefab persona content** directly.) Tier B (associative memory, entity–component
  vocabulary) and Tier C (the narration channel) may then **vendor Concordia code**, not merely call it
  across a boundary. This is a concrete payoff of doing licensing first.
- **Inbound dependency audit becomes a prerequisite.** Whatever baseAgent adopts, its *dependencies* must
  be inbound-compatible. Survey the actual/planned deps — `biscuit-auth`, `ses`, `wasmtime`, the Goose
  harness, any embedder/vector library — before finalizing; a single GPL/AGPL runtime dependency that is
  *linked* (not merely called out-of-process) would force copyleft regardless of this recommendation.
- **AGPL contra-indication for the plain tier.** If AGPL-3.0 were chosen, the *plain, embeddable* fast
  path — the efficiency thesis — is where the copyleft friction bites hardest; this is a further reason
  the permissive recommendation fits the architecture.

---

## 7. Adoption checklist (once the operator selects)

1. Add `LICENSE` at repo root with the verbatim chosen license text.
2. Add `NOTICE` (Apache-2.0) with copyright line(s) for the contributors (e.g. jlcatonjr and co-authors).
3. Add SPDX headers (`SPDX-License-Identifier: Apache-2.0`) to source files, or a repo-wide statement.
4. Record the license in `brief.json` and add a README badge/section (note: `README.md` and `brief.json`
   are project-owned/generated — coordinate with `researchteam personalize`).
5. Decide the **inbound-contribution** policy: DCO sign-off (lightweight, Apache/Linux norm) vs a CLA.
6. Confirm **every copyright holder consents** — all contributors to date (including any co-authored
   commits) must agree to the chosen license; this is why licensing early, while the contributor set is
   small, is easiest.
7. Run the dependency-license survey (§6) and pin results in `docs/supply-chain-pins*`.

---

## 8. Caveats

- **Not legal advice.** This is an engineering recommendation; the authoritative license texts and the
  FSF/OSI compatibility matrices must be read in full, and institutional/counsel sign-off obtained, before
  adoption.
- **Irreversibility.** Relicensing later requires the consent of all copyright holders — choosing now,
  with few contributors, is far cheaper than choosing later.
- **Dependency reality overrides preference.** A linked GPL/AGPL dependency forces copyleft; the §6 survey
  gates the final choice.
- **License ≠ governance.** baseAgent's Constitutional Core and signed-authority machinery govern *how the
  project is built*; the license governs *rights in the artifact*. They are orthogonal — adopting a
  license changes neither the POLA thesis nor the confinement stack.

---

## Sources

- [Apache License v2.0 and GPL Compatibility — Apache Software Foundation](https://www.apache.org/licenses/GPL-compatibility.html)
- [License Compatibility and Relicensing — GNU/FSF](https://www.gnu.org/licenses/license-compatibility.en.html)
- [Various Licenses and Comments about Them — GNU/FSF](https://www.gnu.org/licenses/license-list.html)
- [A Quick Guide to GPLv3 — GNU/FSF](https://www.gnu.org/licenses/quick-guide-gplv3)
- [GNU Affero General Public License v3.0 — GNU/FSF](https://www.gnu.org/licenses/agpl-3.0.en.html)
- [GNU Affero General Public License version 3 — Open Source Initiative](https://opensource.org/license/agpl-3-0)
- [The Open Source Definition — Open Source Initiative](https://opensource.org/osd)
- [SPDX License List](https://spdx.org/licenses/)
- baseAgent repo: absent root `LICENSE` (verified 2026-09-28); `docs/baseagent-concordia-agentteams-model-development.report.md` (§5 non-negotiable constraints); `docs/gdm-concordia-agentteams-baseagent-comparison.report.md` (Apache-2.0 vendoring caveat).
