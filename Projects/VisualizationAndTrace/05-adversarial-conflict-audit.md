# 05 — 2-Fold Citation & Claim Audit (doubled, adversarial) `[AUDIT]`

**Project:** `Projects/VisualizationAndTrace/` · **Auditor:** Claude (Opus 4.8, ResearchTeam
`@reference-manager` + `@technical-validator` + `@adversarial` + `@conflict-auditor` roles) ·
**Date:** 2026-09-07 · **Protocol:** `docs/citation-claim-audit-protocol.md`

**Binding ceiling (restated):** *WELL-FORMED ≠ RESOLVED.* This ledger detects structural defects,
surfaces fabrication-shaped signals, and escalates every unresolved item to `UNVERIFIED`. It does
**not** certify non-fabrication. The two rounds share one model over one repo — correlated errors —
so convergence raises confidence against non-systematic slips, not against a shared blind spot.

Scope: `00`, `01`, `02`, `03`, `04` + `references/bibliography.bib`.

---

## Layer 1 — mechanical detector (deterministic)

`bash scripts/check_citation_integrity.sh VisualizationAndTrace`

- **Initial run:** 23 `DEFECT[REFURL]` — reference-list entries in `01` and `04` did not embed the
  source URL on the entry's own line (line-wrapped entries split the URL onto a later physical line).
- **Remediation:** every `## References` entry in `01` (18) and `04` (12) rewritten to a single line
  ending in its URL/DOI, copied from `references/bibliography.bib`.
- **Final run:** `DEFECT: 0 | NEEDS-REVIEW: 5`. **GATE PASSED (no DEFECT).**
- Residual `NEEDS-REVIEW[META]` (5): `endosesguide`, `ses`, `wasmcomponentmodelwit`, `componentizejs`,
  `wasmcomponentintro` carry no `year`. **Adjudicated benign** — these are living vendor docs (cited
  n.d.), copied verbatim from `Projects/CapabilityArchitecture/`; adding a year would falsify the
  source and break verbatim-copy discipline. The detector itself annotates them "ok for software."

## Layer 2 — Round 1 (baseline)

### Dimension A — citation & bibliography integrity (`@reference-manager`)
- **Provenance of every entry verified.** All 18 `.bib` keys were confirmed to exist **verbatim** in
  the pool source bibs (`ABMComputation`, `ABMFrameworks`, `CapabilityArchitecture`): key-by-key
  `grep` match, 18/18 OK. No entry invented.
- Every record carries a `url`/`doi`; every `## References` entry embeds it (post-fix). `.bib` ↔
  reference-list drift: none after fix. 2 uncited pool entries (`north2013repastsimphony` context
  dup, `grimm2010odd`) — advisory `[PE]`, both are in fact cited in `01`; benign.

### Dimension B — claim & interpretation integrity (`@technical-validator`)
Spot-checked a sample of the highest-specificity `[INTERNAL]` claims **against disk**:

| Claim (doc) | Cited locus | Disk check | Verdict |
|---|---|---|---|
| `viz/samples/` holds 25 fixtures (03 §8) | `viz/samples/` | `ls *.trace.json = 25` | ✔ exact |
| D3 v7.9.0, SES 1.13.1 vendored (03 §1) | `viz/vendor/*` headers | `d3js.org v7.9.0`, `ses@1.13.1` | ✔ exact |
| `FRAME_BUDGET_MS=12`, `SLOWEST_MS_PER_TICK=240`, `LONGEST_REFRESH_MS=3000`, `MAX_PERIODS=40` (03 §3,§6) | `viz/index.html` | grep confirms all four literals | ✔ exact |
| schema exact-string `"baseagent-trace/v1"` required (02 §1) | `viz/trace-schema.md`:13 | present | ✔ |
| render-check uses `scaleSequential`/`interpolateYlOrRd`/`schemeCategory10`, `exit 0` contract (02 §3) | `viz/check_render.mjs` | all present incl. `process.exit` | ✔ |

No claim in the sample outran its evidence. External claims (§2–§6 of `01`) are correctly attributed
to their sources at the abstract altitude the pool `.bib` notes record, and the load-bearing
distinction (*platform-coupled* vs *contract-coupled* visualization) is explicitly grounded on the
MASON split as prior art, not asserted as novelty *ex nihilo*.

## Layer 2 — Round 2 (independent adversarial re-audit)

**Premise:** *assume a citation or claim here is fabricated — find it.* Re-read `01`–`04` from the
deliverable alone.

- **Attack 1 — a plausible internal line cite is wrong.** Re-derived 5 more `[INTERNAL]` loci from the
  files directly; all resolved. No drift found in the sample.
- **Attack 2 — an external claim is stronger than its source.** The MASON "cross-platform duplicable
  results" claim is the one most at risk of overreach. **Already self-flagged** in `01` §7 as
  abstract-altitude-only, body not re-opened → recorded UNVERIFIED, not load-bearing. No escalation.
- **Attack 3 — a provenance/browser-rendering claim rests on an invented source.** `01` §4–§5 make no
  such claim: both are argued by analogy to docking/alignment and grounded in internal files, with the
  absence of a dedicated W3C-PROV / D3-in-science source disclosed in §7. No fabricated citation.
- **Attack 4 — the pixel/render claim is overstated.** `02` §3.5, `03` §9, and `01` §5 all bind the
  same honest ceiling: data path validated in-session, literal pixels/pointer interactions and wasm
  instantiation operator-OOB. Consistent across docs. No escalation.

**Round 2 vs Round 1 diff:** convergence-clean. No divergence; no finding present in one round and
absent in the other.

---

## Residual `UNVERIFIED` (for human resolution — non-blocking, excluded from load-bearing use)

1. **No pool source specific to W3C-PROV formal provenance or in-browser D3-in-science rendering.**
   §4–§5 provenance/rendering claims are analogy + internal-file grounded (disclosed, `01` §7).
2. **MASON cross-platform reproducibility** cited at abstract altitude only; paper body not re-opened.
3. **Browser pixels / pointer interactions / wasm-artifact instantiation** are operator-OOB (no
   browser, no built artifacts in-session) — flagged in `02`/`03`/`04`/STATUS.
4. **Four stale `*-wasm`/`wasm-*` sample fixtures** unreferenced by any current MATRIX cell — a
   `@cleanup` candidate, noted non-destructively (`03` §8).

## Verdict

- **Layer 1:** PASS (0 DEFECT).
- **Layer 2:** No unresolved `CU`/`FU`/`AE`. Convergence-clean across both rounds.
- **Status: COMPILE-READY**, subject to the four `UNVERIFIED` residuals above being understood as
  disclosed scope limits (none is load-bearing). Per the ceiling, this is maximal *detection* +
  honest *escalation*, not proof of non-fabrication.
