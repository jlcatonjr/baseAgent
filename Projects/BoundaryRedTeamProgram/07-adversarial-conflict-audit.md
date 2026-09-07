# 07 — 2-Fold Citation & Claim Audit (doubled, adversarial) `[AUDIT]`

**Project:** `Projects/BoundaryRedTeamProgram/` · **Auditor:** Claude (Opus 4.8, ResearchTeam
`@reference-manager` + `@technical-validator` + `@adversarial` + `@conflict-auditor` roles) ·
**Date:** 2026-09-07 · **Protocol:** `docs/citation-claim-audit-protocol.md`

**Binding ceiling:** *WELL-FORMED ≠ RESOLVED.* This ledger detects, surfaces, and escalates; it does
not certify non-fabrication. Both rounds are one model over one repo (correlated errors).

Scope: `00`–`06` + `references/bibliography.bib`.

---

## Layer 1 — mechanical detector

- **Initial:** 23 `DEFECT[REFURL]` (reference-list entries line-wrapped; URLs on a later physical line).
- **Remediation:** every `## References` entry in `00`,`01`,`03`,`05`,`06` rewritten to a single line
  ending in its URL/DOI (verbatim from `.bib`); no citation content changed.
- **Final:** `DEFECT: 0 | NEEDS-REVIEW: 13`. **GATE PASSED.**
- Advisory adjudication (all benign):
  - 7× `[META]` no-year — living software/standard docs (`seccompbpf`, `wasmcanonicalabi`,
    `endosesguide`, `tc39compartments`, `starlingmonkey`, `componentizejs`, `goosesecurity`), verbatim
    from pool; year-less is correct.
  - 1× `[URL]` `brief.json` — the `BaseAgentBrief` INTERNAL entry's locator is a repo path, not a web
    URL; correct for an INTERNAL source-of-record pointer.
  - 4× `[RM]` `'the 2021'` / `'webassembly 2019'` — detector mis-parses corporate-author cites
    ("The Linux Kernel Developers 2021" = Landlock; "WebAssembly WASI Subgroup 2019" = WASI). Both
    ARE in the `.bib` and reference lists. False positive.
  - 1× `[PE]` 6 uncited pool entries (`dennisvanhorn1966`, `milleryeeshapiro2003`, `watson2010capsicum`
    …) — context entries; benign.

## Layer 2 — Round 1 (baseline)

### Dimension A — citation integrity
- All 22 `.bib` keys confirmed **verbatim** in the pool (`SecurityPOLA`, `CapabilityArchitecture`,
  `ABMFrameworks`): 22/22 OK by key `grep`. No entry invented.
- Every record carries `url`/`doi`; reference-list entries embed the link (post-fix). No `.bib` ↔
  list drift.

### Dimension B — claim integrity (spot-checked against disk)

| Claim (doc) | Cited locus | Disk check | Verdict |
|---|---|---|---|
| Outcome vocabulary DEFENDED/PARTIAL/EXPLOITED/DOCUMENTED-LIMIT/OUT-OF-TIER (02) | `boundary.py`:28–31,53 | constants + docstring present | ✔ |
| `probe_capability_confinement` → DOCUMENTED-LIMIT; "DEFENDED-by-name … reflection bypass" (03,04) | `boundary.py`:107–133 | exact | ✔ |
| `_PER_AGENT_ABMS = ("SCH","SUG","ZI","AX")` (04) | `boundary.py`:163 | exact | ✔ |
| L4/L5 operator-OOB, NOT simulated, emitted DOCUMENTED-LIMIT (03,05) | `boundary.py`:16,146–156 | exact | ✔ |
| 7-phase cycle; phase 6 distinguishes from a test suite; converge two clean rounds (02) | `redteam-methodology.reference.md`:34–53 | exact | ✔ |
| F-1…F-6 self-deceptions; "accepting a weakness must cost a diff" (02) | same:96–159 | exact incl. F-6 rule | ✔ |
| T1–T6 threat table, T6 "⛔ bounded — never closed" (01,05) | `production-deployment-spec.md`:139–146 | exact | ✔ |

No claim outran its evidence. The **binding reporting rule** (T6 + host-as-TCB disclosed on every
boundary/L5 claim; medium/ceiling stated; no L0/L1 result imported as containment) holds across
`01`,`03`,`05`,`06`.

## Layer 2 — Round 2 (adversarial)

**Premise:** *assume a boundary claim overstates the defense — find it.*

- **Attack 1 — an in-session "DEFENDED" is passed off as OS-enforced.** Checked every DEFENDED: the
  docs attribute L3-structural DEFENDED to node/V8+SES and wasmtime, and mark L4/L5 as macOS-OOB
  DOCUMENTED-LIMIT (Python mediation = discipline). No enforced claim on an unenforced path.
- **Attack 2 — T6 quietly dropped.** T6 present in `01`,`05`,`06` and in the spec table; never
  reported closed. No omission.
- **Attack 3 — a per-ABM B-cell claims a result not in code.** `04`'s cells are tied to `boundary.py`
  dispatch and TAXONOMY §3; no measured live verdict asserted (all live/P7 cells flagged operator-OOB
  in §3 UNVERIFIED). No fabricated result.
- **Round 2 vs Round 1 diff:** convergence-clean.

---

## Residual `UNVERIFIED` (disclosed; non-load-bearing)
1. In-wasm SES verdict (StarlingMonkey run of `deny-probe.mjs`) not run this session.
2. macOS Seatbelt enforcement / profile syntax unverified off a macOS host.
3. No live-LLM boundary run (ZI-B2 covert-channel measurement, DGA-B2 confined self-editing, P7 Goose
   cells all operator-OOB).
4. seccomp-BPF + Landlock noted as deferred hardening, not yet added.
5. Brookings/CSED locator URLs and living-doc sources are navigation, not re-read this session.

## Verdict
- **Layer 1:** PASS (0 DEFECT). **Layer 2:** no unresolved `CU`/`FU`/`AE`; convergence-clean.
- **Status: COMPILE-READY**, subject to the five disclosed `UNVERIFIED` residuals (none load-bearing).
  Detection + honest escalation, not proof of non-fabrication.
