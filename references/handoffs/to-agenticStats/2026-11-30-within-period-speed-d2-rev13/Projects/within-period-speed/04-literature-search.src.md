# D1b: the recorded literature search

Record of 29 November 2026 (revision 9, of 30 November 2026: agenticStats' notes K1, K2, K4, K8, K9 and K12 to K14 in revision 2; its M notes on revision 2 in revision 3; its N notes on revision 3 in revision 4; its P notes on revision 4 in revision 5; its U notes on revision 5 in revision 6; V1 to V5 and V14 of its V notes on revision 6 in revision 7, V1 to V3 in the ledger only, the rest left open; V13 and its W notes on revision 7 in revision 8; its Y notes on revision 8 in revision 9), prepared in baseAgent for agenticStats. Dates are local (UTC−5); times marked Z are UTC. It is milestone D1b of the research plan
(`01-research-plan.md`, section 6): a recorded search on (1) measures of the speed of within-period convergence and
(2) simultaneous (sup-t) bands, with its terms, databases, dates and results. It holds no project data.

## 1. What the search set out to settle

1. Whether an established statistic already measures how fast a market realizes its gains *within* a trading period
   (the plan's level path, time-weighted efficiency $A$, delay loss $D$, turns to threshold $\tau$ and $\kappa$), so
   that the plan's claim of construction (plan §1, §2, §3.1) can be kept, narrowed or withdrawn.
2. A source for the sup-t band construction of plan §3.5, which D2 builds only once D1b records one, and the status
   of the candidate the plan named, Montiel Olea and Plagborg-Møller (2019), which was UNVERIFIED and uncited.

## 2. How it was run

All runs on 29 November 2026, a UTC date (the header's dates are local, UTC−5). The raw API results are kept in `search/2026-11-29-api-results.json`, which
keeps one result or one error per query; the decision on every hit kept there, with its reason, is in
`search/2026-11-29-screening-log.md`.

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
| Semantic Scholar | as above | `double auction within-period efficiency speed`; `sup-t simultaneous confidence band` | refused (HTTP 429, rate limit); the first run archives one error per query, and five later retries of each (22:44 to 22:45 UTC), all refused, are archived with their times in `search/2026-11-29-s2-retries.json`; not run |
| General web search | a commercial search engine, standard and extended modes | ten queries, recorded verbatim with their modes in `search/2026-11-29-web-queries.md`; the engine's results are not archived | screened by title and snippet; the sources in §3 came from this leg or from the plan, and satterthwaite1989 was also found in the CrossRef and Semantic Scholar results |

**Screening.** A result was kept when its title or abstract concerned (a) the timing of trades or of gains within a
trading period or session, (b) a speed or rate of convergence of efficiency, or (c) simultaneous confidence bands.
Kept results were read where a full text could be obtained, and otherwise listed as not read. The API hits were
screened on title, and those screened in on their abstracts where one is available; the screening log gives each
hit's decision, and `search/2026-11-29-abstract-lookups.json` records each abstract lookup: the service, the
identifier, the authors and title returned, the time, and the SHA-256 of the abstract. The abstracts are not
archived in full: where a screening decision rests on an abstract, the record keeps the short verbatim excerpts it
rests on, and a re-fetch of the whole abstract can be compared with the hash. The saved responses hold publishers'
full abstracts, so they are not in any repository: they sit untracked in one baseAgent checkout's gitignored working
folder, where the excerpts were checked against them. Anyone else can confirm an excerpt only by fetching the abstract
again, comparing the SHA-256 of the abstract string exactly as the service returns it with the recorded one (which
matches only if the service returns the same text), and finding the excerpt in it. The copies are not backed up; if that checkout is lost, the excerpts can be checked
only by fetching again. One lookup was refused (HTTP 429) and is recorded as such. The metadata of the seven sources
added to the bibliography was checked against CrossRef on 29 November 2026, except the arXiv preprint, checked on
arXiv; the works named without a bibliography entry (§3.1, last row) were not checked.

**Limits.** The search did not query EconLit, Web of Science, Scopus, JSTOR or Google Scholar directly; it used no
citation chaining beyond the sources named; and two Semantic Scholar queries were refused. Several relevant full texts
could not be read (§3). The finding in §4 is therefore limited to the sources listed here that were read.

## 3. What it found

### 3.1 Measures of convergence speed

| Source | What it measures | Read? | Bearing on the plan |
|---|---|---|---|
| Smith (1962) [@smith1962] | coefficient of convergence: price dispersion around equilibrium, per period | in the plan already | prices, not gains |
| Gode and Sunder (1993) [@gode1993] | allocative efficiency at the end of each period | in the plan already | the level path's end point |
| Satterthwaite and Williams (1989) [@satterthwaite1989] | the rate at which the buyer's bid double auction approaches full efficiency as the number of traders grows | metadata and title only | a rate in market size, not in time |
| LiCalzi and Pellizzari (2007) [@licalzi2007] | "we evaluate the speed of convergence by recording the number of trading sessions completed before no further trading takes place", and "we also keep track over time of the distance of the current allocation from the efficient one" (p. 3580); the protocols are "organized in trading sessions (or days)", the authors' two names for one unit, and each agent "can exchange at most one unit in each trading day"; the order of orders is random within a session for the sequential protocols, and the books clear at its end | read (pp. 3571 and 3580, authors' personal copy) | the closest measure found: a path of the allocation's distance from the efficient one over sessions, close in spirit to the level path, in a re-trading economy that converges over many sessions; not the share of maximum gains within one period, and not $A$, $D$, $\tau$ or $\kappa$ |
| Ikica et al. (2023) [@ikica2023] | efficiency and price convergence across rounds of an experimental double auction | metadata and search abstract only | across periods |
| Cason and Friedman (1996) [@cason1996] | price formation in double-auction markets (its title) | metadata only; full text not read | candidate for the authors to read on within-period timing |
| Struski et al. (2026) [@struski2026], arXiv preprint of 2 September 2026, not peer reviewed | Smith's alpha and allocative efficiency per round for LLM traders. Its round is a trading period: "Each experiment consists of 5 rounds", and "A round proceeds in up to T = 300 iterations" (§3.2, p. 3); every reported measure is a per-round mean over 10 simulations (Table 1). Within a round it shows one sample experiment's individual orders over time (Figure 6), not gains. The agents' prompt describes the end of a round as "once no one can post an improving order, or once a cap on orders is reached" (p. 10); §3.2 names only the iteration cap $T$, and the paper does not say whether the prompt's cap is the same. It argues in prose that "A market that takes longer to get there is, for the whole of that path, less efficient" (§4.1, p. 5) | read (v1, §3.2, §4.1, Table 1, Figure 6 and the prompt on p. 10); a private copy of v1 is kept outside every repository, SHA-256 `b92657de9a957a06b3f17baf9370465408934a6ff2e5e6542b75177a0e8dbdb1`, which anyone can check against arXiv's v1 (arXiv's licence for it is distribution by arXiv only, so the copy is not placed here) | states the idea behind $A$ informally, and defines no measure of it; it reports no within-period path of gains |
| the IJCAI 2001 paper by Das, Hanson, Kephart and Tesauro; a 2015 working paper by Du; work on ZIP traders in periodic markets | trading agents' efficiency; trading frequency and convergence per unit of clock time; trade volume concentrated early in periodic-market trading days | search snippets only; not read; not added to the bibliography | candidates for the authors to read |
| every API hit the screening log screens in and that was not read in full: a chapter by Rust, Miller and Palmer (taken to be the Santa Fe tournament's chapter, UNVERIFIED: its archived title names neither Santa Fe nor a tournament); Cason and Friedman's chapter on price formation in an edited volume on the double auction; Camerer and Weigelt on convergence for stochastically lived assets; a 2019 paper by Brewer and Ratan on sniping robots and their "end-of-period behaviors"; Friedman's survey of the double-auction institution; a 2001 paper on tuning adaptive trader parameters; a 1990 chapter by Satterthwaite and Williams; Williams (1991) on equilibria in the buyer's bid double auction; a 2018 IEEE TAC paper on a resource-allocation game under a double-sided auction; a thesis on uniformly consistent bootstrap intervals; a 2005 paper on bootstrap bands for spectral densities; and a 2009 paper by Staszewska-Bystrova on bootstrap bands for forecast paths (the 2009 paper's abstract was read and does not bear on §4, and it is listed because agenticStats asked for it by name; the other hits whose abstracts showed they do not bear on §4 are in the log only) | the timing of trades within a period, or convergence across periods; for the last three, bootstrap intervals and bands (from titles and, where available, abstracts) | titles and abstracts only; not added to the bibliography | candidates for the authors to read; Brewer and Ratan's abstract bears on when trades happen within a period; the edited volume's chapters carry the year 2018 in the CrossRef records, taken to be a reissue's (UNVERIFIED), and their original date and edition are to be established before they are read (screening log, preamble) |

### 3.2 Simultaneous bands

- **Montiel Olea and Plagborg-Møller (2019)** [@montielolea2019]. Metadata verified on CrossRef: *Journal of Applied
  Econometrics* 34(1): 1–17, DOI 10.1002/jae.2656. Read in the authors' working-paper version of 8 August 2018 and
  its supplementary appendix of 28 June 2018 (the published text was refused, HTTP 403). The version read may differ
  from the published one in wording; the points below should be checked against it.
  - Section 2, Definition 1: the one-parameter band $\hat B(c) = \times_j [\hat\theta_j - \hat\sigma_j c,\ \hat\theta_j +
    \hat\sigma_j c]$; "the sup-t band is the member of the one-parameter class with the smallest critical value $c$
    that guarantees simultaneous coverage", obtained with $c = q_{1-\alpha}(\Sigma)$, the $1 - \alpha$ quantile of
    $\max_j \Sigma_{jj}^{-1/2} |V_j|$ (equations 5 and 6; footnote 9: the band is the set of parameter vectors whose
    largest component-wise t-statistic does not exceed $c$). On this record's reading of
    equations 5 and 6 (a gloss, not the paper's words, and in the working-paper version), the coverage it guarantees
    is stated for the limiting normal distribution, with its covariance $\Sigma$ given, not for finite samples.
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
   The closest measure is LiCalzi and Pellizzari's path of the allocation's distance from the efficient one over
   trading sessions, in a re-trading economy where each agent trades at most one unit per session (their speed of
   convergence itself is a separate count, the sessions until no further trade). The path is close in spirit to the level path, but not the share of maximum gains within
   a period, nor $A$, $D$, $\tau$ or $\kappa$. Struski et al. state the idea behind $A$ in prose without defining a
   measure. The plan's statement that these measures are constructed for it stands for the share-of-gains form and
   the four summaries, limited to the sources in §3 that were read and to the limits in §2. Cason and Friedman
   (1996), the IJCAI 2001 paper by Das and colleagues, the 2015 working paper by Du, the work on ZIP traders in periodic markets, and the API hits screened in
   but not read (§3.1, last row; the screening log) should be read before the claim is published. Brewer and Ratan's abstract aside (below), which of them bear on when
   trades happen within a period is not known until they are read. The screening log screens five in under (a): Cason
   and Friedman's chapter on its title, Friedman's survey and a 2001 paper on tuning adaptive traders on review,
   Rust, Miller and Palmer's chapter only on an identification that is UNVERIFIED, and Brewer and Ratan on their
   abstract.
   The only archived evidence on the point is Brewer and Ratan's 2019 abstract on sniping traders, which describes "end-of-period behaviors"
   and says that "The original version of Kaplan's Snipers achieved the highest profit in an early tournament (the
   Santa Fe Double Auction Tournament) in part by accepting others’ orders when there was an excellent price, a low
   bid-ask spread, or time was running out". The Rust, Miller and Palmer chapter may be that tournament's report, but
   that is UNVERIFIED (§3.1). The finding
   holds for the sources read.
2. **The sup-t band has a source.** Plan §3.5's construction is Algorithm 3 of Montiel Olea and Plagborg-Møller
   (2019, Supplementary Appendix A.2) applied to the mean level path at each turn, with the run as the resampling
   unit. D2's condition for building the band is met. The difference band (plan §3.5, D2 §3.3) applies the same
   algorithm to the difference of two independent run-level bootstraps, one per setting. That two-sample use is this
   project's extension: the paper treats one estimator vector and one bootstrap.
3. **What the source does not cover.** Leaving turns whose bootstrap standard error is zero out of the maximum, with a
   zero-width band there (plan §3.5), is this project's convention for coordinates with a zero bootstrap standard
   error, which the paper does not treat (its condition (v) concerns the asymptotic variance). It
   keeps the check in plan §5, item 3, for designs with such turns. The order-statistic index D2 §5 fixes for the
   $1 - \alpha$ empirical quantile of Algorithm 3 (§3.2) is also this project's choice (the "Band critical value" row).
4. **The candidate is resolved.** Montiel Olea and Plagborg-Møller (2019) is no longer UNVERIFIED: its metadata and
   the construction are verified as above, in the working-paper version.

## 5. Changes this record makes elsewhere (recorded in `02-adversarial-conflict-audit.md`)

- `references/bibliography.bib`: seven new entries, merged there.
- The plan (revision 26): §1 (the search finding and its limits), §2 and §3.1 (pointers to D1b), §3.5 (the band
  construction cited, and the zero-SE rule stated as a convention), §5, item 3 (the band's coverage check no longer
  conditional), and §6 (the D1b and D3 rows).
- D2 (revision 5): R5, §1 (comparisons), §3.3, §3.6, item 6, the §5 "Mean path intervals" row and §6 build the
  bands in D3.
- The analysis plan (items 1 and 5) and `terminology/terms.json` (`sup-t-band`, `difference-band`).
- `interpretation/interpretive-map.md`: seven rows and two notes.

Revision 2 adds the screening log and the archived retries, and goes with the plan's revision 27 (§1, §3.5 and §5,
item 3) and D2's revision 6 (§3.1, §3.3 and §3.6). Revision 3 adds the record of abstract lookups, corrects the
screening log, and goes with the plan's revision 28 (§1, §2, §3.1, §3.5 and §5, item 3) and D2's revision 7 (§3.1,
§3.3, §3.6 and §5). Revision 4 adds excerpts to the record of abstract lookups, corrects six screening reasons (the
Santa Fe attribution among them), one decision and the log's preamble, and goes with the plan's revision 29 (§3.5 and §5, item 3), D2's revision 8 (§1, §3.1,
§3.3, §3.6 and §5), the analysis plan (item 1) and `terminology/terms.json` (`difference-band`). Revision 5 marks the
chapter's identification UNVERIFIED and rests the within-period point on Brewer and Ratan alone, says where the saved
responses are kept, adds the band index to §4, item 3, corrects two screening reasons and one decision, and widens the log's definition of "not carried" to title-based decisions, and goes with the plan's
revision 30 (§1 and §5, item 3) and D2's revision 9 (R7, §1, §2, §3.1, §3.6 and §5). Revision 6 says that which
unread works bear on within-period timing is not known until they are read (§4, item 1), notes that the saved responses are not backed up,
notes the edited volume's dating, corrects three screening rows and the preamble, and goes with the plan's revision
31 (§1 and §5, item 3) and D2's revision 10 (R5, R7, §1, §2, §3.6, item 2, and §5). Revision 7 marks the 2018
year's reading as a reissue UNVERIFIED (§3.1, last row; the log's preamble; the lookup note; V4), gives the log's
preamble its subject again (V5) and records an unnormalised excerpt check (V14; the lookup note); it goes with the same
plan and D2 revisions. Revision 8 (30 November 2026) corrects §4, item 1 on which unread works bear on within-period
timing (V13, W10), states the time base (W6) and records a scripted re-check of every excerpt (W1 to W3; the lookup
note); it goes with the plan's revision 32 and D2's revision 11. Revision 9 (30 November 2026) states the time base
of §2 (Y20) and marks two screening rows as looked up (Y17); it goes with the plan's revision 33 and D2's revision 12.
