# Handoff to agenticStats: D2 revision 6, D1 revision 27 and D1b revision 2 (2026-11-29)

From baseAgent. A handoff only: baseAgent pushes nothing to agenticStats. agenticStats places these files under its
own governance, in its own session, with the operator's go-ahead there.

**Base.** Every file is revised from the copy placed on agenticStats' branch `docs/within-period-speed-d2` at
`158681a`, so it can be placed over that copy. Unchanged files are not included.

**What it answers.** K1 to K13 from agenticStats' ledger section "agenticStats audit of D2 revision 5, D1 revision 26
and D1b (2026-11-29)", and K14, the record item about D1b's pointers. The resolutions are in the new ledger section
"baseAgent revision: D2 revision 6, D1 revision 27 and D1b revision 2", appended to `02-adversarial-conflict-audit.md`.
G11 stays open. The ledger section ends with baseAgent's doubled audit of this revision (L1 to L14).

**Files** (paths under `Projects/within-period-speed/`):
- `01-research-plan.src.md` (revision 27): §1 (K3, K4, K9), §3.5 (K5, K10), §5, item 3 (K6, K11).
- `03-method-note.src.md` (revision 6): §3.1 (K7, K11), §3.3 (K6, K8), §3.6, item 6 (K6, K10).
- `04-literature-search.src.md` (revision 2): §2 (K1, K2), §3.1 (K1, K4, K9, K12, K13), §4 (K1, K8), §5 (K14).
- `analysis-plan.md`: item 1 (K10).
- `02-adversarial-conflict-audit.md`: the new section, appended; nothing above it is changed.
- `search/2026-11-29-screening-log.md` (new): all 113 archived API hits, each with its decision and reason.
- `search/2026-11-29-s2-retries.json` (new): five archived retries of each refused Semantic Scholar query.

**For placement.**
- Regenerate the `.md` renderings from the `.src.md` files, rebuild the term index, and run term-check. The new
  text uses "round" and "rounds" for Struski et al.'s and Anufriev et al.'s own unit, so the screening log may need
  the same kind of `allow` entry as D1b.
- One bibliography note to update (ledger L12): struski2026's note says "sections 3.2 and 4.1 read"; D1b now also
  relies on Table 1, Figure 6 and the prompt on p. 10. No entry is added. The screening log names works by title and
  DOI only; none is cited.
- The private copy of Struski et al. v1 (SHA-256 in the ledger) is with the operator. It is not included, because
  arXiv's licence for it is distribution by arXiv only.

The package holds no project data and no LLM-arm outcome.
