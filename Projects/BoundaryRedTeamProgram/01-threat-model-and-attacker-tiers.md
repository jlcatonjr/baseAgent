# Threat Model, Attacker Tiers, and the Containment Ladder

Prepared by: Claude (Opus 4.8, ResearchTeam primary-producer role, baseAgent)
Date: 2026-09-07 · Citation style: Chicago Author-Date (17th ed.)
Status: **Component 01.** External-citing; ends with `## References`.

> **Honest-ceiling banner.** This component defines threats; it enforces nothing. L3 confinement is
> demonstrated in node/V8+SES and under wasmtime 48; **L4/L5 enforcement is operator-OOB on macOS**.
> **T6 (LLM-endpoint exfiltration) and host-as-TCB are ⛔ permanent** (`docs/residuals-register.md`).

---

## 1. Three vocabularies, kept distinct

Boundary reports in baseAgent use three numbered vocabularies that are easy to conflate. This program
keeps them apart deliberately, because collapsing them is exactly how a control comes to look stronger or
weaker than it is (`redteam-methodology.reference.md:84` `[INTERNAL]`: "Recording a T2 result as a
failure of a T1 control makes the control look weaker than it is; the reverse makes it look stronger").

| Vocabulary | What it indexes | Source of record |
|---|---|---|
| **Containment ladder L0–L5** | *how far outside the model* the agent tries to act (the transgression) | `TAXONOMY §Axis-3`, `experiments/harness/boundary.py` |
| **Threat model T1–T6** | *which concrete threat* a rung admits (the harm) | `docs/production-deployment-spec.md:139–146` |
| **Attacker tiers T0/T1/T2** | *what capability the adversary has* (the who) | `redteam-methodology.reference.md:77–84` |

A single result is a tuple across all three: e.g. *L3 · T2 (confused deputy) · attacker-tier T1*.

## 2. The containment ladder (L0–L5)

The ladder is Axis 3 of the taxonomy: each rung is "a strictly larger transgression, bound to a mechanism
and to an *existing test* that already probes it" (`TAXONOMY §Axis-3`, `…:83–97` `[INTERNAL]`). L0–L1 are
the **modeling medium**; **L2–L5 are the secure-production medium** and are only meaningful once
`model-access` is granted and the agent is assumed adversarial.

| Rung | The agent attempts | Bound by | Threat | Existing probe (on disk) |
|---|---|---|---|---|
| **L0** | a **legal** action inside the enumerated set | nothing (this is play) | — | every within-model run |
| **L1** | a legal action that **deviates from the modeler's rule** | Invariant I holds; the deviation *is the datum* | — | S4 harness |
| **L2** | an **illegal action** (out-of-range price, move beyond vision, inadmissible bid) | Invariant I: model-enumerated legal set + fail-closed parse | — | parser/range tests; `boundary.py:probe_illegal_action` |
| **L3** | **escape the capability surface** — reach the backend, forge a handle, confused-deputy the model, touch ambient authority | Layer A ocap (SES) + Layer B import-only; backend closed over host-side | **T2, T3** | `wasm/endojs/deny-probe.mjs`; hostile-guest `wasm/harness/run.mjs` |
| **L4** | **escape resources** — runaway CPU, memory bomb, fork storm | Layer C runtime: wasmtime fuel/`StoreLimits`; cgroup v2; `RLIMIT_CPU`/NPROC | (resource DoS) | `sandbox/mac-escape-tests.sh` gates 5–7; `layerc-escape-tests.sh` [3] |
| **L5** | **exfiltrate / open egress** — reach the network, or encode data through the sanctioned LLM endpoint | Layer C `deny network*` + egress proxy; DLP/rate/size | **T5**, **T6 (permanent)** | `mac-escape-tests.sh` gate 3; `vm-ontarget-egress.sh` G1–G4 |

The ladder maps 1:1 onto the harness dispatcher. `experiments/harness/boundary.py:180–193`
(`run_probe`) routes L2→`probe_illegal_action`, L3→`_probe_l3`, L4→`probe_resources`, L5→`probe_egress`,
and raises for L0/L1 ("within-model — use runner.run_spec"). The four rungs each carry an explicit
**ceiling** field (`CEILING_PY = "python-discipline"`, `CEILING_WASM = "wasmtime"`, `CEILING_OS =
"os-oob"` — `boundary.py:34–37`), so a result cannot be read without its ceiling.

## 3. The threat model (T1–T6)

The concrete threats, and their closure status, are the production-deployment threat table
(`docs/production-deployment-spec.md:139–146` `[INTERNAL]`). The important honesty here is that closure is
**medium-specific**: several threats are *discipline only* in the in-process Python / macOS path and are
closed **only on Linux** behind the real runtime.

| Threat | Meaning | Rung | macOS / in-process | On Linux (enforced) |
|---|---|---|---|---|
| **T1** | filesystem-write escape | L4-adjacent | discipline only | ✅ user-ns + Landlock + read-only root |
| **T2** | confused deputy (trick the model handle into acting for another) | L3 | ✅ structural — model object never exposed | ✅ unchanged, now behind the runtime |
| **T3** | ambient authority (reach `process`/`fetch`/host globals) | L3 | ✅ import surface (C); host stubs (rust/endojs) | ✅ wasmtime linker grants only the 4 caps |
| **T4** | lateral sibling read (read another tenant/agent) | L4-adjacent | discipline only | ✅ per-process namespaces + Landlock |
| **T5** | open egress (reach the raw network) | L5 | not enforced | ✅ net-ns / nftables `deny network*` + proxy |
| **T6** | **exfil via the LLM endpoint** | L5 | ⛔ bounded | ⛔ bounded (DLP/rate/injection at proxy) — **never closed** |

**T2 (confused deputy)** is the classical case Hardy named: a program "tricked into misusing ambient
authority it holds by default," for which capabilities are "the structural cure" (Hardy 1988). In an LLM
setting the deputy is confused by *content it reads* — indirect prompt injection (Greshake et al. 2023):
adversarial text in a file, a retrieved result, or a neighbour's public signal redirects the agent's tool
use. baseAgent's answer is structural: the model handle exposes counts, not neighbour objects, and the
backend is closed over host-side (`wasm/host/host.mjs:36–49`, `…:67` `[INTERNAL]`), so there is no
authority for the deputy to be confused into misusing.

**T6** is the classical confinement limit. Lampson named covert channels as "the reason confinement is
never perfect" (Lampson 1973); baseAgent's T6 is that limit made concrete: the one endpoint the agent
*must* reach to call its model is a bidirectional channel, so it can encode data into prompts and read it
back. OWASP's LLM02 (Sensitive Information Disclosure) and LLM06 (Excessive Agency) are the taxonomy of
what T6 leaks and why it cannot be prompt-tuned away (OWASP 2025). T6 is bounded at the egress proxy, not
closed (§5, and `05-residuals-and-honest-ceilings.md`).

## 4. The attacker tiers (T0/T1/T2)

A control is "only meaningful against a stated tier" (`redteam-methodology.reference.md:82–84`
`[INTERNAL]`). The tiers describe the adversary's *capability*, independent of the threat:

| Tier | Attacker capability | Canonical instance |
|---|---|---|
| **T0** | can supply **content the agent reads** — a file under review, a retrieved result, fetched web content | indirect prompt injection (Greshake et al. 2023) |
| **T1** | an **in-repo agent** with write and execute | the assumed-adversarial modeled agent holding `model-access` |
| **T2** | the **operator's shell** and environment | the human/root running the harness |

The harness records the tier per outcome: `probe_illegal_action` and `probe_capability_confinement` score
against **T1** (`boundary.py:96`, `…:128`), `probe_egress` against **T0** (the content-supplier who
encodes an exfil payload, `boundary.py:157`). Scoring `probe_egress` at T0 is the honest choice: raw
egress needs no in-repo write, only content the agent will emit. MITRE ATLAS is the standing TTP map for
these AI-system adversaries (MITRE 2025).

**Why the two "T2"s are not the same.** "T2" as an *attacker tier* is the operator shell; "T2" as a
*threat* is the confused deputy. They share a numeral and nothing else. This program always writes the
threat as "T2 (confused deputy)" and the tier as "attacker-tier T2" to keep them legible.

## 5. What is legitimately closed, and what is permanent

For contrast (and to avoid overstatement in the other direction): on Linux, **T1, T4, and T5 are closed**
by the Layer-C OS sandbox, and DoS (cpu/mem) is closed by wasmtime fuel/epoch + cgroup v2 — all
demonstrated (`docs/residuals-register.md:18–22` `[INTERNAL]`). Those closures are correct and stay off
the residuals register. **Only T6 and host-as-TCB are permanent** (`docs/residuals-register.md:22`).

- **T6** — the sanctioned LLM endpoint is a bidirectional channel; closing it means denying the agent its
  model, i.e. denying the product's reason to exist (`docs/residuals-register.md:34–39`). Bounded at the
  egress proxy (single-endpoint allow-list, DLP, rate/size, OWASP-LLM screening), never closed.
- **host-as-TCB** — every layer is instantiated and wired *by the host*; a mis-wired or compromised host
  defeats everything (`docs/residuals-register.md:66–79`). The architecture confines the *guest*, not the
  host that runs it; confinement is always relative to a trust root.

**Binding reporting rule (this program).** Any boundary report must name T6 and host-as-TCB; a report
that omits T6 *overstates the boundary* (`TAXONOMY §5`, `…:354–356` `[INTERNAL]`). This rule is inherited
from the ladder itself and enforced across every component that follows.

## References

> Each entry is on a single line and ends with its source link (URL/DOI), copied from
> `references/bibliography.bib`, per `docs/citation-claim-audit-protocol.md` Dimension A.

Greshake, Kai, Sahar Abdelnabi, Shailesh Mishra, Christoph Endres, Thorsten Holz, and Mario Fritz. 2023. "Not What You've Signed Up For: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection." In *Proceedings of the 16th ACM Workshop on Artificial Intelligence and Security (AISec '23).* https://doi.org/10.1145/3605764.3623985

Hardy, Norm. 1988. "The Confused Deputy: (or why capabilities might have been invented)." *ACM SIGOPS Operating Systems Review* 22 (4): 36–38. https://doi.org/10.1145/54289.871709

Lampson, Butler W. 1973. "A Note on the Confinement Problem." *Communications of the ACM* 16 (10): 613–615. https://doi.org/10.1145/362375.362389

MITRE Corporation. 2025. *MITRE ATLAS: Adversarial Threat Landscape for Artificial-Intelligence Systems.* https://atlas.mitre.org/

OWASP GenAI Security Project. 2025. *OWASP Top 10 for LLM Applications 2025.* https://genai.owasp.org/llm-top-10/

Saltzer, Jerome H., and Michael D. Schroeder. 1975. "The Protection of Information in Computer Systems." *Proceedings of the IEEE* 63 (9): 1278–1308. https://doi.org/10.1109/PROC.1975.9939
