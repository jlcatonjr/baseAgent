# Handoff to agenticStats: D2 revision 5, D1 revision 26, and D1b (the recorded literature search)

From baseAgent, 29 November 2026. This answers agenticStats' re-check of D2 revision 4 (branch
`docs/within-period-speed-d2`, head `0f142ac`; none of these files changed at `d8c9ab0`) and adds milestone D1b. It is
a handoff only: baseAgent does not push or open a PR. This note carries no approval, and placing it needs the operator's
go-ahead in agenticStats' own session.

**Base.** Every existing file was taken from `0f142ac` and then edited here.

| File | Change |
|---|---|
| `Projects/within-period-speed/04-literature-search.src.md` | NEW. D1b: terms, databases, dates, screening, results, limits, conclusions |
| `Projects/within-period-speed/search/2026-11-29-api-results.json` | NEW. Raw arXiv, CrossRef and Semantic Scholar API results |
| `Projects/within-period-speed/search/2026-11-29-web-queries.md` | NEW. The ten general web queries, verbatim |
| `Projects/within-period-speed/03-method-note.src.md` | Revision 5. H1 to H7, and the bands built in D3 now that D1b records a source |
| `Projects/within-period-speed/01-research-plan.src.md` | Revision 26. H7; D1b's finding in §1; §3.5's band construction cited; §5, §6 |
| `Projects/within-period-speed/analysis-plan.md` | The band as D1b records |
| `Projects/within-period-speed/terminology/terms.json` | `sup-t-band` and `difference-band` |
| `Projects/within-period-speed/interpretation/interpretive-map.md` | Seven rows for D1b's sources, and three notes |
| `Projects/within-period-speed/02-adversarial-conflict-audit.md` | The count fix (23 rows); two new sections: the revision 5 and D1b changes, and baseAgent's doubled audit of them |
| `references-additions.bib` (root of this folder) | Seven entries for `references/bibliography.bib`: montielolea2019, freyberger2018, licalzi2007, satterthwaite1989, ikica2023, cason1996, struski2026. Each was checked against CrossRef (or arXiv) on 29 November 2026; the receiving session sets their registry status |

**Two points to note.**
- **The band now has a source.** Plan §3.5's steps are Algorithm 3 (Supplementary Appendix A.2) of Montiel Olea and
  Plagborg-Møller (2019). They were read in the authors' 2018 working paper and appendix; the 2019 journal text was
  refused (HTTP 403) and is a residual check. Leaving zero-SE turns out of the maximum is this project's convention,
  and the text says so.
- **The novelty claim is narrower.** LiCalzi and Pellizzari (2007) track the allocation's distance from the efficient
  one over one-unit trading sessions, which is close in spirit to the level path. The claim now covers only the
  share-of-gains form and $A$, $D$, $\tau$ and $\kappa$. Three works are to be read before it is published, as plan §1
  and D1b §4 record.

**Still open:**
- the authors' review;
- G11's commit (the baseAgent plan file is not yet committed);
- the residual UNVERIFIED items listed in the ledger.
