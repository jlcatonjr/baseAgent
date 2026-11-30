# Adversarial conflict audit: note to Kevin and John, 28 November 2026

Target: `Projects/AgenticCapital/integration/note-to-kevin-and-john-2026-11-28-convergence-within-and-across-periods.md`.
Protocol: `docs/citation-claim-audit-protocol.md` (2-fold citation and claim audit).

The rounds ran as follows:

- **Layer 1:** the mechanical detector.
- **Round 1:** `@reference-manager` (Dimension A) and `@technical-validator` (Dimension B).
- **Round 2:** `@adversarial`, with `@reference-manager` and `@technical-validator` again. These worked from the
  letter and primary sources only and ran in parallel with Round 1, without its output.
- **Consolidation:** `@conflict-auditor`.
- **Verification:** the orchestrator recomputed every figure from the raw records (`runs.jsonl`,
  `controls_v16_runs.jsonl.gz`, `results/final/controls_final_v22.json`, `results/events_v16/`).

The pre-audit text is kept in the session scratchpad (`note-pre-audit.md`). Codes follow the protocol: PASS, CU, AE,
FU, PE.

| # | Located finding | Challenge | Code | Found by | Remediation | Status |
|---|---|---|---|---|---|---|
| 1 | Smith (1962); Gode and Sunder (1993) | Do the citations resolve? | PASS | L1, R1-A, R2-A | none | closed |
| 2 | Benchmark rows | Taken from the development control record (`controls_v16_runs`, seeds 100001+), not the final comparator block that the registered comparisons and Table 6 use | AE | orchestrator (symptom 88.4 vs 88.3 seen by R2-adv and R2-B) | Rows rebuilt from `controls_final_v22.json` (identical in v12–v22); source named; greedy 88.3 and GD 98.0 now match Table 6 | fixed |
| 3 | §5 quote | Misquoted | AE | R1-B, R2-B | Exact quote | fixed |
| 4 | "Two reasons": fixed values and no memory | Fixed values don't prevent convergence; Smith's traders had them and converged | FU (high) | R2-adv | Lack of memory named as the reason; fixed values make periods repeats | fixed |
| 5 | "Alpha halves or better"; learners' efficiency rises | Alpha falls about 52% for GD; efficiency falls for some learners | FU | R1-B, orchestrator | Alpha falls by a third to five-sixths; efficiency direction given by learner | fixed |
| 6 | Speed: ZI takes "three to five turns", "the learners" | n, source and statistic unstated; only GD tabulated | FU | R1-B, R2-adv | Recomputed: median turn to 90% of final gains is 2 (greedy, GD, tuned) and 4–5 (ZI); stated n = 3 runs × 5 periods, development record, illustrative | fixed |
| 7 | "39 settings" | Undefined | FU (low) | R2-B | Defined as 25 + 9 + 5 cells | fixed |
| 8 | "None differs beyond chance" | No significant difference is not no change | FU | R2-adv | Largest gap (1.0 point) and alpha values given | fixed |
| 9 | Pooled correlation | Covers 24 of 25 cells; inferred indirectly | FU | R1-B, R2-adv | Both stated; within-setting computation stated | fixed |
| 10 | "Holds nothing from earlier turns"; "by construction" | Book, own-quote flags and trade count reflect earlier turns; provider drift not excluded | FU | R2-adv, R2-B | Full prompt contents; "no memory of its own earlier decisions"; provider caveat | fixed |
| 11 | "Traders left are nearer the margin" | Not shown for agents | FU | R2-adv | Restricted to ZI with citations; agents: M5 positive in 22 of 24 settings, mechanism not shown | fixed |
| 12 | "Draft doesn't tell readers why" | Draft states no memory (§3.2, Table 2 note) | FU | R2-adv | Softened: states it, but not its consequence | fixed |
| 13 | "Nothing needs a rerun" | P2 needs a control rerun | FU | R2-adv | No registered result needs a rerun; P2 needs a zero-model-call control rerun | fixed |
| 14 | C8 "before those traders have learned"; "verdicts unaffected" | The greedy order-taker doesn't learn; direction and two comparators missing | FU | R1-B, R2-adv | Four of five learn; ZIP and posted-price rows added; direction by benchmark | fixed |
| 15 | GPT-4o-mini and Luna symmetric rows identical | Suspected copy error | PASS | R2-B | Recomputed 89.28 → 89.12 and 89.29 → 89.11: genuine | rejected |
| 16 | Journals "on Kevin's disk" | Unsourced | CU | R1-B | Cited `results/t51/README.md` | fixed |
| 17 | Within-period convergence (Gode and Sunder 1993) | Depends on supply and demand shape | CU | R1-A, R2-A | Co-cited Cliff and Bruten 1997 (`CliffBruten1997HPL9791`) | fixed |
| 18 | Gjerstad–Dickhaut, learning traders, ZI first use | Uncited | CU (low) | R2-A | `GjerstadDickhaut1998`, `CliffBruten1997HPL9791`, Gode–Sunder at first use | fixed |
| 19 | Greedy order-taker | No source | PASS | R2-A | Stated as our own design | closed |
| 20 | Table P1 | Its splits are registered measures (M1, M4) | FU (low) | R2-adv | Called registered descriptive data | fixed |
| 21 | No reference list | Defect for a letter? | PASS | R1-A | Acceptable internally; add a footer if forwarded outside the team | closed |
| 22 | New sentence in revision: "alpha falls by roughly half or more ... every market" | Lopsided ZIP variants fall by about a third | FU | orchestrator self-check | Reworded with range and smallest case | fixed |

**Residual items for Jim.**

1. Row 13: whether Table P2's benchmark rows should come from a rerun of the final block (as written) or from the
   development record. This is a design choice.
2. The audit report's own control tables (§4.1, §4.3) use the development record. The letter says so; §9's
   paper-facing figures were updated to the final block.
3. Speed figures rest on 15 periods per setting and are illustrative.

No CU, FU or AE remains open in the letter.

**Ceiling.** A clean audit means the letter is well formed and its figures match the records. It does not prove the
absence of error (protocol, "honest ceiling").
