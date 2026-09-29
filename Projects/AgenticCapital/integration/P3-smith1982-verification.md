# P3 step 1 — Verification of Smith (1982), the Hayek hypothesis

- **Date:** 2026-09-29 · **By:** `@reference-manager` (method and leads) and the orchestrator (network fetches)
- **Outcome:** bibliographic record VERIFIED; the treatment definition UNVERIFIED (paper is closed-access).

| Item | Finding | Source | Tier | Status |
|---|---|---|---|---|
| Bibliographic record | Smith, Vernon L. 1982. "Markets as Economizers of Information: Experimental Examination of the 'Hayek Hypothesis'." *Economic Inquiry* 20 (2): 165–179 (April). DOI 10.1111/j.1465-7295.1982.tb01149.x | CrossRef API `works/10.1111/j.1465-7295.1982.tb01149.x` | metadata registry | VERIFIED |
| Access | Closed access; the publisher elides the abstract (Semantic Scholar notice); no open copy found (OpenAlex) | Semantic Scholar, OpenAlex APIs | — | — |
| What the hypothesis states | "Vernon Smith attached the name the 'Hayek hypothesis' to the idea that none of the perfect markets assumptions was necessary for the efficient functioning of a market (Smith, 1982)"; double oral auctions reached efficient exchange with ~20 traders who set prices under incomplete and imperfect information | Al-Ubaydli and List, "Field Experiments in Markets" (working paper, PDF p. text lines 527–531) | secondary (3) | VERIFIED as a secondary description |
| What "complete information" showed subjects (named per-trader values and costs, aggregate curves, or other) | not established | — | — | **UNVERIFIED** |
| Units per trader, periods, whether the paper is a new design or a synthesis of earlier sessions | not established | — | — | **UNVERIFIED** |

## Consequences for P3

1. `ScheduleView` takes an explicit content parameter, `content ∈ {"aggregate", "named"}`, with **no default**:
   granting the complete-information treatment without choosing one is an error. `"aggregate"` (sorted demand
   and supply steps, no identities) is implemented as a narrowing of `"named"` (each trader's own value or cost
   list, tagged by trader), so either can be granted later without new code.
2. Units per trader and number of periods are schedule parameters, not fixed at one unit.
3. The Hayek cells' registry status (`CDA-E1H-A`, `CDA-E1H-N`) stays `build` until someone with journal access reads the paper's own
   description of the complete-information treatment and records it here with a page citation.
4. The verified bibliographic entry is added to `Projects/AgenticCapital/references/bibliography.bib` in the
   batch with P4's citations (via `@reference-manager`).
