# D2 (method note) and D1 revision 23: doubled citation and claim audit

To be appended to `02-adversarial-conflict-audit.md` under a new heading. It follows the procedure that baseAgent's
`docs/citation-claim-audit-protocol.md` sets out for that ledger. Audited files are `03-method-note.src.md`
(revisions 1 to 3), `01-research-plan.src.md` (revisions 23 and 24, diffed against revision 22 on agenticStats
`main` `7db49364`), `analysis-plan.md`, `terminology/terms.json` and `references.bib`.

## Layer 1 (mechanical)

`scripts/check_citation_integrity.sh` (baseAgent) with `--bib references.bib` reports DEFECT 0 and one
NEEDS-REVIEW[STRUCT]. The STRUCT item is expected: the `.src.md` form has no reference list until
`tools/render_citations.py` renders one. Re-run the detector on the rendered `.md` in agenticStats.

`references.bib` here holds the 14 cited entries copied verbatim from agenticStats' `references/bibliography.bib`.
The one key new since revision 22 is `cameron2015`, which the registry already marks VERIFIED. Regenerate the file
with `tools/project_bib.py`.

## Round 1 (baseline, 29 November 2026)

Dimension A, `@reference-manager`: PASS, nothing blocking. All 14 keys resolve and all are cited. Every entry has a
title, an author, a year and a DOI or URL. The `cameron2015` metadata was confirmed from knowledge only, not checked
live.

Dimension B, `@technical-validator`: PASS with notes, nothing blocking.

| id | class | finding | remediation | status |
|---|---|---|---|---|
| B1 | PE | The bin rule ignored turns where every trader at risk trades, where the hazard is 1 and the logit intercept infinite | Bins now merge turns with hazard 0 or 1 (§3.1) | RESOLVED (rev 2) |
| B2 | PE | Bins were not fixed across resamples | Bins are fixed on the full sample, and resamples with an empty bin are counted (§3.1, R7) | RESOLVED (rev 2) |
| B3 | AE | The 95% reading overreached | §2 now gives the attainable share and the qualified reading | RESOLVED (rev 2) |
| B4 | AE | "Two ways" for $E_p(T) < 1$ | Plan §2 now reads "without slow trading in two ways", with the other ways named and "a pair including an extramarginal trader"; terms.json aligned | RESOLVED (rev 23) |
| B5 | CU | Header pointer named §4 | The status note now points to §2 and §3.4 for questions 1 to 3, and to §3.5 (rev 3) | RESOLVED |
| B6 | AE | The turn-range claim held only with equal final gains | Condition added (§2) | RESOLVED (rev 2) |
| B7 | CU | D2's checks were not referenced from plan §5 or the analysis plan | Pointers added to both | RESOLVED |
| B8 | CU | The reason the route-specific hazard is not built was not stated | Reason stated in D2 §3.2, plan §3.4 and terms.json | RESOLVED |
| B9 | note | Plan §3.4 still listed alternatives that D2 settles | Pointers added to D2 §3.1 | RESOLVED |
| B10 | note | "in few periods" was ambiguous | Now "in a small share of periods" | RESOLVED |
| B11 | note | One citation covered both the interval type and the resampling | Split: davison1997 for percentile intervals, field2007 for run resampling | RESOLVED |
| B12 | note | Carry-forward N128: ramsay2005 was a loose fit for an unsmoothed mean path (recorded here at the conflict auditor's request, X4) | Plan §3, item 5 narrowed: the fixed-grid framing follows ramsay2005; the curve is the unsmoothed mean, and no other functional-data method is used. Round 1's Dimension B source list assessed the narrowed sentence as supported | RESOLVED (rev 23) |

## Round 2 (adversarial, independent, 29 November 2026)

`@adversarial`, working from the deliverable alone.

| id | class | finding | remediation | status |
|---|---|---|---|---|
| F1 | CU, blocking | The hazard's bootstrap was undefined when a resample produced a new empty turn, and hazard-1 turns were not handled | As B1 and B2. With intercepts only, the bin hazard is events over traders at risk, so it is defined on the probability scale (§3.1) | RESOLVED (rev 2) |
| F2 | CU, blocking | "Never" at 95% may be structural under the menus | Attainable share $E^{*} = M^{*}/M$ added (§2, R4, §5, §6). Where $E^{*} < q$, $\kappa_q$ is reported as structural. Check 3.6.1 extended | RESOLVED (rev 2) |
| F3 | CU, blocking | Feasible pairs, structural zeros and $L$ were missing from the build list | Added to D3 (§6) with check 3.6.5 | RESOLVED (rev 2) |
| F4 | RX | The §5 table said "merged forward", but the tail merges backward | Table and §7.3 now describe both directions | RESOLVED (rev 2) |
| F5 | RX | Section references were ambiguous between the plan and D2 | "plan §" and "§" conventions used throughout | RESOLVED (rev 2) |
| F6 | CU | Turn-range condition | As B6 | RESOLVED (rev 2) |
| F7 | note | Leaving out the stopping turn selects periods | Disclosed in §3.1 and the §5 table, with the affected turns reported | RESOLVED (rev 2) |
| F8 | note | Weighting, and $P$ for ast:0009's i.i.d. condition | Weights stated per statistic (§1). The bound applies only within runs of equal $P$ (§2, §5) | RESOLVED (rev 2) |
| F9 | note | The case for separate fits was overstated, and check 3.6.4 was trivial | Narrowed (§3.1). Check 3.6.4 now also fixes the bootstrap stream, with one stream per setting | RESOLVED (rev 2) |
| F10 | note | This draft's own choices were unmarked | Every choice is now *proposed*, with its owner named (status note). §2 retitled "Definitions proposed". §7 adds review of the draft's choices | RESOLVED (rev 2) |
| F11 | note | The confidence level of the intervals was not stated | Two-sided at $\beta/2$ per side, so 95% (§2) | RESOLVED (rev 2) |

`practice/estimation-reporting.md`: the requirement 8 pointer was removed, because requirement 8 concerns
preregistration ambiguity. Requirement 4 (multiplicity) and requirement 7 (software) were checked against the
practice file.

## Re-audit of revision 2, and consolidation (29 November 2026)

`@adversarial` re-checked revision 2 and found F1 to F3 resolved and nothing blocking. `@conflict-auditor` read every
file, without relying on this ledger, and confirmed that all 22 rows above are carried out. It found the two rounds
consistent in substance: Round 2's three blocking items were absent from Round 1 (only B1, B2 and B6 overlap them), and
each is resolved and re-checked. The items below were raised in that pass and are resolved in revision 3 of D2 and
revision 24 of the plan.

| id | class | finding | remediation | status |
|---|---|---|---|---|
| N1 | note | $E^{*}$ and $L$ were assumed equal across periods, but menus are fixed only within a period | $E^{*}$ is computed per period, structural "never" is flagged per period, and $L$ is the minimum over the setting's periods (§2, §5) | RESOLVED |
| N2 | RX | The plan changed after being labelled revision 23 | Plan raised to revision 24, and D2 now points to revision 24 | RESOLVED |
| N3 | CU | "different variances" should be "can have"; output for mixed $P$ was unstated | Reworded; R1, R2 and the bound are reported per value of $P$ (§2) | RESOLVED |
| N4, X3 | CU | The plan's D3 row and the analysis plan lagged D2 §6 and R4 | D3 row lists the menu computations, pointwise intervals and the difference band, and points to D2 §6; the analysis plan's $\kappa$ estimand adds $E^{*}$ | RESOLVED |
| N5 | note | Intervals from resamples with an empty bin are conditional | Check 3.6.2 adds such bins to the coverage designs | RESOLVED |
| N6 | CU | The not-built reason covered only the active route | The reason for the passive route is stated (§3.2), and the question is left open (§7, item 5) | RESOLVED |
| N7, F1 residue | note | The GEE check fails for a bin with hazard 0 or 1; the liang1986 locator is not shown | The check is skipped and the skip reported; the identity is stated from the GEE's definition, and the page is marked UNVERIFIED (§3.1) | RESOLVED |
| X1 | CU | No re-audit of revision 2 was recorded | This section | RESOLVED |
| X2 | CU | B5's description was wrong | Corrected (row B5) | RESOLVED |
| X4 | CU | The ramsay2005 narrowing had no row | Row B12 | RESOLVED |
| X5, X6 | CU | baseAgent's speed report claimed a simultaneous band, and "the period's turns" was ambiguous | Fixed in baseAgent (`Projects/AgenticCapital/integration/speed-of-convergence-2026-11-28/REPORT.md`) | RESOLVED |
| X7 | RX | baseAgent cites D1 at `c0917f18` | Confirmed through the GitHub API: `c0917f18` is "Merge pull request #59: within-period-speed D1 revisions 6-22", and the last commit touching `Projects/within-period-speed/` is `218f1f5d`, before that merge, so revision 22 is unchanged at `7db49364` | RESOLVED |
| R1, R2 | CU | Confirmation pass: $L$ over periods, and $E^{*}$ per period, were stated only in D2 | Plan §4 "Defining $L$" and terms.json (`lower-gains-bound`, `attainable-share`) aligned | RESOLVED |
| R4 | note | Ledger: B12's wording and order, and a duplicated residual item | Reworded, moved after B11, duplicate removed | RESOLVED |

## Residual UNVERIFIED items (for human resolution)

- Every attribution was assessed from knowledge of the works. Nobody read the source pages for this audit.
- Two attributions in particular: that singer1993 recommends a separate intercept per period, and that liang1986
  states the identity between the independence-GEE and logit estimates. The identity itself holds, because the
  estimating equations coincide.
- `cameron2015` metadata: confirmed from knowledge only, and VERIFIED in agenticStats' registry.
- The D1b candidate for the sup-t construction (Montiel Olea and Plagborg-Møller 2019) stays UNVERIFIED and uncited.
- Carried from D1: allison1982's last page.
