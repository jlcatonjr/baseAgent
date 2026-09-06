# AxtellFirmModel — project status

**Purpose.** Build John Schuler's Axtell firm-formation model (`github.com/jsschuler/firmsAgents`,
Julia + Lean 4) on the baseAgent foundations in **ENDO.js, C, and Rust** (baseline + gated agentic
extension), and produce the **positioning literature review** for a forthcoming article about that
harness implementation, integrating Schuler's Lean development into the research. Three sub-plans in
`tmp/by-week/2026-W36/` (`axtell-firm-research`, `axtell-firm-model`, `axtell-lean-integration`),
coordinated by `axtell-master-plan.md`, audited by `@adversarial` + `@conflict-auditor` and revised.

**Operator decisions (2026-09-05):** scope = baseline **+** agentic extension; home =
`Projects/SpecificABMModelResearchProjects/AxtellFirmModel/`.

## Deliverables (this project)

| Path | What | State |
|---|---|---|
| `00-topic-scoping-and-research-plan.md` | research questions, scope, workstreams, authority plan | ✅ |
| `01-literature-review.md` | positioning review (4 strata + Formal Foundations + gap argument) | ✅ |
| `02-article-outline.md` | article thesis + section skeleton + where results/Lean land | ✅ |
| `references/bibliography.bib` | 25 verified entries (24 literature + 1 Schuler formal-artifact), fail-closed | ✅ |
| `agent-docs/lean-informalization-axtell.md` | `[Lean:name]`-bound informalization of Schuler's proofs | ✅ |
| `agent-docs/lean-port-semantic-contract-map.md` | Lean→port map + continuous-vs-finite gap | ✅ |
| `agent-docs/design-schuler-to-baseagent.md` | Schuler semantics → baseAgent contracts + `firm` cap security note | ✅ |
| `agent-docs/results/axtell-emergent-findings.md` | size dist, free-riding, growth-scaling (honest negative) | ✅ |
| `agent-docs/results/cross-port-equivalence.md` | 4-port equivalence + recovery invariant | ✅ |
| `agent-docs/schuler-source/` | verbatim Schuler snapshot (45 files, pinned commit) | ✅ |

## Model artifacts (repo-level)

| Path | Language | In-session validation |
|---|---|---|
| `models/axtell_firms.py` + `tests/test_axtell_firms.py` | Python (oracle) | ✅ pytest 13/13 |
| `ports/endojs/models/axtell_firms.mjs` | Endo.js (hardened closure) | ✅ node; asserts pass |
| `ports/c/axtell_firms.c` | C (opaque handle) | ✅ clang -Wall clean; asserts pass |
| `ports/rust/src/bin/axtell_firms.rs` | Rust (owned fields) | ✅ rustc 1.98; asserts pass |
| `wit/baseagent-abm.wit` (+ `firm` interface, `firm-agent` world) | interface spine | ✅ design; POLA-reviewed |
| `viz/samples/{python,endojs,c,rust}-axtell.trace.json` | trace samples | ✅ written (series-only) |
| `viz/index.html` | **integrated into the live D3 app**: Axtell (Endo.js live) engine + Python/C/Rust trace-replay | ✅ syntax OK; check_render 17/17; engines headless-validated |

## Emergent result (all four ports, seed 0, n=1000, 40 periods)

1000 singletons → ~340–430 firms; heavy right-skewed size distribution (largest 19–57 over a long
tail of singletons); mean effort ~0.30; free-rider share ~0.46–0.52. Exact-pathwise recovery (flags
ON ≡ baseline) holds. The bare baseline does **not** reproduce the Stanley size–variance growth
scaling — reported as an honest negative result and a research question for the article.

## Key honesty flags (carried into all deliverables)

- **Axtell (1999) has no verified journal publication** — cited as an SFI/Brookings CSED working
  paper. The user's "published as an article" framing could not be verified (Rule 5).
- **Lean proofs constrain the continuous baseline only**; the stochastic ports are not machine-
  checked. Nonlinear fixed-group Nash existence is **conditional on an assumed Brouwer principle**.
- **Agentic-extension economics are unspecified upstream** (inert operators). "Including the
  extension" = flag scaffolding + recovery invariant, not invented economics.
- **One verified reference (Schwarzkopf–Axtell–Farmer 2010, SSRN 10.2139/ssrn.1597504)** was
  omitted from `bibliography.bib` because the `agentteams.scan` credential hook fail-closed
  (false-positive high-entropy detection) on its author string. It can be re-added under a signed
  waiver if the article needs it.

## Audit gates (session close)

- ✅ `@technical-validator` (L4/R5/M9): all CONFIRMED — `[Lean:name]` tags resolve to on-disk decls
  (incl. `FeasibleCubeFixedPointPrinciple`); all citations resolve; Axtell (1999) treated as a working
  paper; `production`/`utility`/`optimal_effort` agree across Julia/Python/Endo.js/C/Rust. No BLOCKER.
- ✅ `@conflict-auditor` (R7/M9/L7): consistent across all five areas; three labeling fixes applied
  (bib count 24→25 [24 lit + 1 artifact]; two-run-config reconciliation; largest-firm scope note).

## Open / follow-up (not blocking this session)

- `@reference-manager`: run the 2-fold citation-claim audit before any Pandoc compile (R6, Rule 6
  fail-closed) — `bash scripts/claude_researchteam_bridge.sh citation-audit <project>` + semantic protocol.
- Omitted Schwarzkopf–Axtell–Farmer (2010) entry re-addable under a signed waiver if the article needs it.
- Quadratic comparative-statics exact inequalities in the Lean note flagged for validator transcription.
- Agentic-extension ON-path economics remain unspecified upstream (deferred milestone).
