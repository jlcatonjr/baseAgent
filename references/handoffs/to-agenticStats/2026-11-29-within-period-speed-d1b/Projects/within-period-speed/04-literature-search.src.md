# D1b: the recorded literature search

Record of 29 November 2026, prepared in baseAgent for agenticStats. It is milestone D1b of the research plan
(`01-research-plan.md`, section 6): a recorded search on (1) measures of the speed of within-period convergence and
(2) simultaneous (sup-t) bands, with its terms, databases, dates and results. It holds no project data.

## 1. What the search set out to settle

1. Whether an established statistic already measures how fast a market realizes its gains *within* a trading period
   (the plan's level path, time-weighted efficiency $A$, delay loss $D$, turns to threshold $\tau$ and $\kappa$), so
   that the plan's claim of construction (plan §1, §2, §3.1) can be kept, narrowed or withdrawn.
2. A source for the sup-t band construction of plan §3.5, which D2 builds only once D1b records one, and the status
   of the candidate the plan named, Montiel Olea and Plagborg-Møller (2019), which was UNVERIFIED and uncited.

## 2. How it was run

All runs on 29 November 2026 (UTC). The raw API results are kept in `search/2026-11-29-api-results.json`.

| Database | Interface | Terms (exactly as sent) | Hits |
|---|---|---|---|
| arXiv | export API, `search_query`, 25 results | `all:"double auction" AND all:efficiency AND all:speed` | 1 |
| arXiv | as above | `all:"double auction" AND all:"within period"` | 0 |
| arXiv | as above | `all:"double auction" AND all:convergence AND all:time` | 4 |
| arXiv | as above | `all:"time-weighted efficiency"` | 0 |
| arXiv | as above | `all:"sup-t" AND all:band` | 2 |
| arXiv | as above | `all:"simultaneous confidence band" AND all:bootstrap AND all:"mean function"` | 1 |
| CrossRef | REST API, `query.bibliographic`, top 20 by relevance | `"double auction" efficiency speed within period`; `time-weighted efficiency market experiment`; `double auction "speed of convergence" efficiency`; `sup-t confidence band bootstrap` | top 20 of each screened (relevance-ranked; totals are not meaningful) |
| Semantic Scholar | Graph API, paper search, 25 results | `double auction convergence speed allocative efficiency` | 878 (top 25 screened) |
| Semantic Scholar | as above | `double auction within-period efficiency speed`; `sup-t simultaneous confidence band` | refused (HTTP 429, rate limit) after four tries; not run |
| General web search | a commercial search engine, standard and extended modes | ten queries on double-auction efficiency and speed, time-weighted efficiency, within-period timing of trades, area under an efficiency curve, ZIP and GD efficiency over time, time to convergence in agent-based double auctions, sup-t bands, and the two band candidates by name | screened by title and snippet |

**Screening.** A result was kept when its title or abstract concerned (a) the timing of trades or of gains within a
trading period or session, (b) a speed or rate of convergence of efficiency, or (c) simultaneous confidence bands.
Kept results were read where a full text could be obtained, and otherwise listed as not read. Metadata of every
source named below was checked against CrossRef on 29 November 2026, except the arXiv preprint, checked on arXiv.

**Limits.** The search did not query EconLit, Web of Science, Scopus, JSTOR or Google Scholar directly; it used no
citation chaining beyond the sources named; and two Semantic Scholar queries were refused. Several relevant full texts
could not be read (§3). The finding in §4 is therefore limited to the sources listed here.

## 3. What it found

### 3.1 Measures of convergence speed

| Source | What it measures | Read? | Bearing on the plan |
|---|---|---|---|
| Smith (1962) [@smith1962] | coefficient of convergence: price dispersion around equilibrium, per period | in the plan already | prices, not gains |
| Gode and Sunder (1993) [@gode1993] | allocative efficiency at the end of each period | in the plan already | the level path's end point |
| Satterthwaite and Williams (1989) [@satterthwaite1989] | the rate at which the buyer's bid double auction approaches full efficiency as the number of traders grows | metadata and title only | a rate in market size, not in time |
| LiCalzi and Pellizzari (2007) [@licalzi2007] | "we evaluate the speed of convergence by recording the number of trading sessions completed before no further trading takes place", and "the distance of the current allocation from the efficient one" over time (p. 3580) | read (p. 3580) | the closest measure found: it counts sessions until trading stops in a re-trading economy, across sessions, not gains within a period |
| Ikica et al. (2023) [@ikica2023] | efficiency and price convergence across rounds of an experimental double auction | metadata and search abstract only | across periods |
| Cason and Friedman (1996) [@cason1996] | tests of price-formation theories, including where inefficiency comes from | metadata only; full text not read | candidate for the authors to read on within-period timing |
| Struski et al. (2026) [@struski2026], arXiv preprint, not peer reviewed | Smith's alpha and per-round efficiency for LLM traders; it argues in prose that "a market that takes longer to get there is, for the whole of that path, less efficient" (§4.1) | read (v1, §3.2 and §4.1) | states the idea behind $A$ informally, and defines no measure of it |
| Das, Hanson, Kephart and Tesauro (2001), IJCAI; Du (2015), working paper; work on ZIP traders in periodic markets | trading agents' efficiency; trading frequency and convergence per unit of clock time; trade volume concentrated early in periodic-market trading days | search snippets only; not read; not added to the bibliography | candidates for the authors to read |

### 3.2 Simultaneous bands

- **Montiel Olea and Plagborg-Møller (2019)** [@montielolea2019]. Metadata verified on CrossRef: *Journal of Applied
  Econometrics* 34(1): 1–17, DOI 10.1002/jae.2656. Read in the authors' working-paper version of 8 August 2018 and
  its supplementary appendix of 28 June 2018 (the published text was refused, HTTP 403). The version read may differ
  from the published one in wording; the points below should be checked against it.
  - Section 2, Definition 1: the one-parameter band $\hat B(c) = \times_j [\hat\theta_j - \hat\sigma_j c,\ \hat\theta_j +
    \hat\sigma_j c]$; "the sup-t band is the member of the one-parameter class with the smallest critical value $c$
    that guarantees simultaneous coverage", obtained with $c = q_{1-\alpha}(\Sigma)$, the $1 - \alpha$ quantile of
    $\max_j \Sigma_{jj}^{-1/2} |V_j|$ (equations 5 and 6; footnote 9: the band is the set of parameter vectors whose
    largest component-wise t-statistic does not exceed $c$).
  - Supplementary Appendix A.2, Algorithm 3, the "critical-value-based bootstrap band": compute each coordinate's
    bootstrap standard deviation $\hat\sigma_j^{*}$; for each draw, $\hat m^{(\ell)} = \max_j |\hat\theta_j^{(\ell)} -
    \hat\theta_j| / \hat\sigma_j^{*}$; take $\hat q_{1-\alpha}$, the $1 - \alpha$ empirical quantile of the
    $\hat m^{(\ell)}$; the band is $\times_j [\hat\theta_j - \hat\sigma_j^{*}\hat q_{1-\alpha},\ \hat\theta_j +
    \hat\sigma_j^{*}\hat q_{1-\alpha}]$. Proposition 3 there states its asymptotic equivalence with the sup-t band when
    the bootstrap is valid and the bootstrap standard errors are consistent.
  - The paper's regularity condition (v) (Supplementary Appendix A.1.1) gives each $\hat\theta_j$ a non-zero
    asymptotic variance. It does not treat coordinates with zero variance.
- **Freyberger and Rai (2018)** [@freyberger2018]. Metadata verified on CrossRef: *Journal of Econometrics* 204(1):
  119–130. A characterization of uniform confidence bands, cited by Montiel Olea and Plagborg-Møller; not read. Not
  needed for the construction.

## 4. Conclusions

1. **Speed of gains within a period.** In the sources found and read, no statistic defines the running share of
   maximum gains within a period, its time average, the delay loss, or turns to a share of final or maximum gains.
   The closest measure, LiCalzi and Pellizzari's sessions to no further trade, counts sessions in a re-trading economy;
   Struski et al. state the idea behind $A$ in prose without defining a measure. The plan's statement that these
   measures are constructed for it stands, limited to the sources in §3 and to the limits in §2. Cason and Friedman
   (1996), Das et al. (2001) and the work on ZIP traders in periodic markets should be read before the claim is
   published.
2. **The sup-t band has a source.** Plan §3.5's construction is Algorithm 3 of Montiel Olea and Plagborg-Møller
   (2019, Supplementary Appendix A.2) applied to the mean level path at each turn, with the run as the resampling
   unit. D2's condition for building the band, and the difference band built the same way, is met.
3. **What the source does not cover.** Leaving turns whose bootstrap standard error is zero out of the maximum, with a
   zero-width band there (plan §3.5), is this project's convention for coordinates the paper's conditions exclude. It
   keeps the check in plan §5, item 3, for designs with such turns.
4. **The candidate is resolved.** Montiel Olea and Plagborg-Møller (2019) is no longer UNVERIFIED: its metadata and
   the construction are verified as above, in the working-paper version.

## 5. Changes this record makes elsewhere (see `HANDOFF.md`)

- `references/bibliography.bib`: seven new entries (`references-additions.bib`).
- The plan: §1's search sentence, §3.5's band construction cited to Montiel Olea and Plagborg-Møller (2019), and the
  D1b row of §6.
- D2: R5, §3.3 and §6 move the bands from "once D1b records a source" to built in D3.
