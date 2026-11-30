# D1b: the screening log of the archived API results (29 November 2026; completed in D1b revision 2, corrected in revisions 3 to 7)

Every hit kept in `2026-11-29-api-results.json`, with its decision and the reason, under §2's keep rule: (a) the timing
of trades or gains within a trading period or session, (b) a speed or rate of convergence of efficiency, (c)
simultaneous confidence bands. Hits were first screened on title. Three hits excluded on title (CrossRef query 1,
hits 3 and 13; CrossRef query 3, hit 8) were looked up as well; no lookup returned an abstract for them, so their
decisions rest on the title. Chapters of the edited volume on the double auction (DOIs `10.4324/9780429492532-*`)
carry the year 2018 in the CrossRef records, taken to be a reissue's (UNVERIFIED: one Semantic Scholar record gives
1993 for Camerer and Weigelt). Their original date and edition are not confirmed here, and they are to be
established before any of the chapters is read (`docs/historical-context-protocol.md`).
Those screened in had their abstracts looked up on
29 November 2026 (CrossRef, the arXiv API and the Semantic Scholar batch API); several publishers withhold the
abstract, and those hits are marked "no abstract available". Each lookup, with the authors and titles the
services returned and the SHA-256 of any abstract (the abstracts are not archived in full; the record keeps verbatim excerpts where a
decision rests on an abstract), is recorded in
`2026-11-29-abstract-lookups.json`; attributions of authors below come from those records. "Not carried" means the abstract (or, where no abstract was available, the title, as the row says) shows the work does
not bear on §4; it is not a judgement of the work. Nothing here was read in full unless §3 says so.

## arXiv, query 1: `all:"double auction" AND all:efficiency AND all:speed`

| # | Hit | Decision | Reason |
|---|---|---|---|
| 1 | Peer-to-Peer Energy Trading meets IOTA: Toward a Scalable, Low-Cost, and Efficient Trading System (2210.06427v1) | excluded on title | peer-to-peer energy trading system; efficiency is system cost, not gains realized in a market period |

## arXiv, query 2: `all:"double auction" AND all:"within period"`

No hits.

## arXiv, query 3: `all:"double auction" AND all:convergence AND all:time`

| # | Hit | Decision | Reason |
|---|---|---|---|
| 1 | Efficient allocations in double auction markets (2001.02071v2) | screened in (b); abstract read; not carried | convergence of allocations across repeated double auctions to Pareto allocations; convergence across auctions, not within a period |
| 2 | Real-Time Peer-to-Peer Energy Trading for Multi-Microgrids: Improved Double Auction Mechanism and Prediction-Free Online Trading Approach (2510.02985v1) | excluded on title | energy-market mechanism design |
| 3 | Ergodicity and diffusivity of Markovian order book models: a general framework (1505.04936v1) | excluded on title | ergodicity of order-book models; not efficiency |
| 4 | Large Language Models as Strategic Bidding Agents in P2P Energy Trading Markets (2609.05462v1) | excluded on title | LLM bidders in energy markets; no convergence-speed measure in the title |

## arXiv, query 4: `all:"time-weighted efficiency"`

No hits.

## arXiv, query 5: `all:"sup-t" AND all:band`

| # | Hit | Decision | Reason |
|---|---|---|---|
| 1 | Confidence Regions for Multiple Outcomes, Effect Modifiers, and Other Multiple Comparisons (2510.07076v1) | screened in (c); abstract read; not carried | a paper whose abstract contains "In epidemiology" and which illustrates confidence bands in three case studies and recommends sup-t bands; adds nothing to the construction sourced in §3.2 |
| 2 | Fixed-smoothing Uniform Inference for Quantile Regression (2609.05883v2) | screened in (c); abstract read; not carried | uniform bands for quantile-regression processes under serial dependence; a different setting from independent runs |

## arXiv, query 6: `all:"simultaneous confidence band" AND all:bootstrap AND all:"mean function"`

| # | Hit | Decision | Reason |
|---|---|---|---|
| 1 | Statistical Inference for High Dimensional Panel Functional Time Series (2003.05968v1) | screened in (c); abstract read; not carried | simultaneous bands for mean functions of dependent high-dimensional functional time series (Gaussian and multiplier bootstrap); an alternative construction for dependent data, not needed for independent runs |

## CrossRef, query 1: `"double auction" efficiency speed within period`

| # | Hit | Decision | Reason |
|---|---|---|---|
| 1 | Double auction with interdependent values: Incentives and efficiency (10.3982/te2275) | excluded on title | equilibrium efficiency of a mechanism with interdependent values; no time path |
| 2 | Lower Bounds for Efficiency of Surplus Extraction in Double Auctions (10.4324/9780429492532-9) | excluded on title | static bounds on surplus extraction |
| 3 | Bubbles, Crashes and Efficiency with Double Auction Mechanisms (10.2139/ssrn.2163435) | excluded on title; looked up, no abstract available | by its title, bubbles, crashes and efficiency under double-auction mechanisms; no speed of convergence in the title |
| 4 | Double-Sided Auction (10.1017/9781108691079.008) | excluded on title | textbook chapter on network auctions |
| 5 | The Double Auction Market Institution: A Survey (10.4324/9780429492532-2) | screened in (a) on review; no abstract available; not read | Friedman's survey of the double-auction institution; it may discuss when trades happen within a period; candidate to read |
| 6 | Efficiency and the English Auction (10.1016/b978-0-12-374507-1.00005-4) | excluded on title | English auction |
| 7 | Distributed Energy Sharing within Community: A Game-Theoretic Double Auction Approach (10.1109/pesgm41954.2020.9282153) | excluded on title | energy-sharing mechanism |
| 8 | Efficiency and the English auction (10.1016/b978-012426297-3.50035-7) | excluded on title | English auction |
| 9 | An Empirical Analysis of Price Formation in Double Auction Markets (10.4324/9780429492532-11) | screened in (a); no abstract available; not read | Cason and Friedman's chapter on price formation in the volume CrossRef names "The Double Auction Market Institutions, Theories, and Evidence" (2018 DOI); a different work from cason1996; candidate to read with it |
| 10 | The Bayesian Theory of the k-Double Auction (10.4324/9780429492532-6) | excluded on title | Bayesian k-double auction theory |
| 11 | Automating the Continuous Double Auction in Practice: Automated Trade Execution Systems in Financial Markets (10.4324/9780429492532-3) | excluded on title | automated trade execution in practice |
| 12 | Behavior of Trading Automata in a Computerized Double Auction Market (10.4324/9780429492532-8) | screened in (a) only on the identification below, which is UNVERIFIED; no abstract available; not read | a chapter by Rust, Miller and Palmer, on trading automata in a computerized double auction (its title); taken to be the Santa Fe tournament's chapter, UNVERIFIED (the title names neither); the 2019 sniping paper below (Semantic Scholar, hit 12) says in its abstract that "The original version of Kaplan's Snipers achieved the highest profit in an early tournament (the Santa Fe Double Auction Tournament) in part by accepting others’ orders when there was an excellent price, a low bid-ask spread, or time was running out"; candidate to read |
| 13 | The Effect of Boundary Conditions on Efficiency and Pricing in Double-Auction Markets with Zero-Intelligence Agents (10.2139/ssrn.2027516) | excluded on title; looked up, no abstract available | efficiency level of zero-intelligence agents under boundary conditions; no speed in the title |
| 14 | Opening Call Auction Designs and the Spillover Effect to a Continuous Double-Auction Market (10.2139/ssrn.5125632) | excluded on title | opening call-auction design |
| 15 | Designing a Uniform-Price Double Auction: An Experimental Evaluation (10.4324/9780429492532-13) | excluded on title | uniform-price double-auction design |
| 16 | Opening call auction design and cross-session spillover effects in continuous double-auction markets (10.2139/ssrn.6748904) | excluded on title | opening call-auction design |
| 17 | Impact of second-order uncertainty on the efficiency of the 0.5-double auction (10.1016/j.mathsocsci.2012.08.001) | excluded on title | efficiency of the 0.5-double auction under uncertainty; static |
| 18 | Opening Call Auction Designs and the Spillover Effect to a Continuous Double-Auction Market (10.2139/ssrn.5233613) | excluded on title | opening call-auction design |
| 19 | The Alternating Double Auction Market Game (10.1007/978-3-642-58953-9_2) | excluded on title | a market game |
| 20 | Bargaining and inequity aversion: On the efficiency of the double auction (10.1016/j.econlet.2011.09.027) | excluded on title | bargaining and inequity aversion; static efficiency |

## CrossRef, query 2: `time-weighted efficiency market experiment`

| # | Hit | Decision | Reason |
|---|---|---|---|
| 1 | Money- and Time-weighted Returns (10.1093/oso/9780192847096.003.0017) | excluded on title | informational or financial market efficiency, labour markets or investment returns ("time-weighted" in the sense of returns); not allocative gains in a trading period |
| 2 | The British Pound on Brexit Night: A Natural Experiment of Market Efficiency and Real-Time Predictability (10.2139/ssrn.2940173) | excluded on title | informational or financial market efficiency, labour markets or investment returns ("time-weighted" in the sense of returns); not allocative gains in a trading period |
| 3 | Sophisticated Investors and Market Efficiency: Evidence from a Natural Experiment (10.3386/w24552) | excluded on title | informational or financial market efficiency, labour markets or investment returns ("time-weighted" in the sense of returns); not allocative gains in a trading period |
| 4 | Market Efficiency and the Bean Jar Experiment (10.1002/9781119196679.ch68) | excluded on title | informational or financial market efficiency, labour markets or investment returns ("time-weighted" in the sense of returns); not allocative gains in a trading period |
| 5 | Improving Labour Market Efficiency in Ghana: The Job Centre Experiment (10.1257/rct.7381) | excluded on title | informational or financial market efficiency, labour markets or investment returns ("time-weighted" in the sense of returns); not allocative gains in a trading period |
| 6 | Improving Labour Market Efficiency in Ghana: The Job Centre Experiment (10.1257/rct.7381-1.0) | excluded on title | informational or financial market efficiency, labour markets or investment returns ("time-weighted" in the sense of returns); not allocative gains in a trading period |
| 7 | The boats that did not sail: Asset Price Volatility and Market Efficiency in a Natural Experiment (10.3386/w18831) | excluded on title | informational or financial market efficiency, labour markets or investment returns ("time-weighted" in the sense of returns); not allocative gains in a trading period |
| 8 | How Price Limit Affects the Market Efficiency in a Short-sale Constrained Market? Evidence from a Quasi-Natural Experiment (10.2139/ssrn.4135269) | excluded on title | informational or financial market efficiency, labour markets or investment returns ("time-weighted" in the sense of returns); not allocative gains in a trading period |
| 9 | Job Preference Signaling and Matching Efficiency: Experiment in a Large Online Job Market (10.1257/rct.9327-2.0) | excluded on title | informational or financial market efficiency, labour markets or investment returns ("time-weighted" in the sense of returns); not allocative gains in a trading period |
| 10 | Job Preference Signaling and Matching Efficiency: Experiment in a Large Online Job Market (10.1257/rct.9327-1.1) | excluded on title | informational or financial market efficiency, labour markets or investment returns ("time-weighted" in the sense of returns); not allocative gains in a trading period |
| 11 | Job Preference Signaling and Matching Efficiency: Experiment in a Large Online Job Market (10.1257/rct.9327-1.0) | excluded on title | informational or financial market efficiency, labour markets or investment returns ("time-weighted" in the sense of returns); not allocative gains in a trading period |
| 12 | Job Preference Signaling and Matching Efficiency: Experiment in a Large Online Job Market (10.1257/rct.9327-2.1) | excluded on title | informational or financial market efficiency, labour markets or investment returns ("time-weighted" in the sense of returns); not allocative gains in a trading period |
| 13 | The Boats That Did Not Sail: Asset Price Volatility and Market Efficiency in a Natural Experiment (10.2139/ssrn.1343659) | excluded on title | informational or financial market efficiency, labour markets or investment returns ("time-weighted" in the sense of returns); not allocative gains in a trading period |
| 14 | Job Preference Signaling and Matching Efficiency: Experiment in a Large Online Job Market (10.1257/rct.9327) | excluded on title | informational or financial market efficiency, labour markets or investment returns ("time-weighted" in the sense of returns); not allocative gains in a trading period |
| 15 | Job Preference Signaling and Matching Efficiency: Experiment in a Large Online Job Market (10.1257/rct.9327-1.2) | excluded on title | informational or financial market efficiency, labour markets or investment returns ("time-weighted" in the sense of returns); not allocative gains in a trading period |
| 16 | Job Preference Signaling and Matching Efficiency: Experiment in a Large Online Job Market (10.1257/rct.9327-1.3) | excluded on title | informational or financial market efficiency, labour markets or investment returns ("time-weighted" in the sense of returns); not allocative gains in a trading period |
| 17 | Summary Disclosure and the Efficiency of the OTC Market: Evidence from the Recent Pink Sheets Experiment (10.2139/ssrn.1443595) | excluded on title | informational or financial market efficiency, labour markets or investment returns ("time-weighted" in the sense of returns); not allocative gains in a trading period |
| 18 | Market Efficiency in Real-Time (10.2139/ssrn.270958) | excluded on title | informational or financial market efficiency, labour markets or investment returns ("time-weighted" in the sense of returns); not allocative gains in a trading period |
| 19 | Realtime estimation of the degree of market efficiency using variable weighted Sample Entropy (10.1109/sice.2008.4654880) | excluded on title | informational or financial market efficiency, labour markets or investment returns ("time-weighted" in the sense of returns); not allocative gains in a trading period |
| 20 | THE EVOLUTION OF STOCK MARKET EFFICIENCY OVER TIME: A SURVEY OF THE EMPIRICAL LITERATURE (10.1111/j.1467-6419.2009.00611.x) | excluded on title | informational or financial market efficiency, labour markets or investment returns ("time-weighted" in the sense of returns); not allocative gains in a trading period |

## CrossRef, query 3: `double auction "speed of convergence" efficiency`

| # | Hit | Decision | Reason |
|---|---|---|---|
| 1 | Rate of Convergence to Full Efficiency in the Buyers' Bid Double Auction as the Market Becomes Large (10.1016/b978-0-12-370182-4.50041-6) | screened in (b); no abstract available; not read | by its title and authors, likely the same result as satterthwaite1989 in a 1990 book chapter |
| 2 | Double auction with interdependent values: Incentives and efficiency (10.3982/te2275) | excluded on title | duplicate of query 1, hit 1 |
| 3 | Resource Allocation Game Under Double-Sided Auction Mechanism: Efficiency and Convergence (10.1109/tac.2017.2737579) | screened in (b); no abstract available; not read | convergence in a resource-allocation game under a double-sided auction (IEEE TAC); listed, not assessed |
| 4 | Convergence in Experimental Double Auctions for Stochastically Lived Assets (10.4324/9780429492532-15) | screened in (b); no abstract available; not read | convergence in experimental double auctions for stochastically lived assets (Camerer and Weigelt); candidate to read |
| 5 | Lower Bounds for Efficiency of Surplus Extraction in Double Auctions (10.4324/9780429492532-9) | excluded on title | duplicate of query 1, hit 2 |
| 6 | The Rate of Convergence to Efficiency in the Buyer's Bid Double Auction as the Market Becomes Large (10.2307/2297496) | kept (§3.1) | satterthwaite1989: a rate in market size, not in time. It was found here as well as on the web leg |
| 7 | Bubbles, Crashes and Efficiency with Double Auction Mechanisms (10.2139/ssrn.2163435) | excluded on title | duplicate of query 1, hit 3 |
| 8 | Price Convergence under a Probabilistic Double Auction (10.1007/s10614-018-9866-x) | excluded on title; looked up, no abstract available | price convergence under a probabilistic double auction; prices, not gains (Smith's measure covers prices) |
| 9 | Double-Sided Auction (10.1017/9781108691079.008) | excluded on title | duplicate of query 1, hit 4 |
| 10 | Speed of Convergence to Market Efficiency in the ETFs Market (10.2139/ssrn.2031016) | screened in (b); abstract read; not carried | "speed of convergence to market efficiency" in the informational sense (short-horizon return predictability on exchanges, Chordia, Roll and Subrahmanyam and its extensions); not allocative gains |
| 11 | The Double Auction Market Institution: A Survey (10.4324/9780429492532-2) | duplicate | query 1, hit 5 (screened in there) |
| 12 | Speed of Convergence to Market Efficiency: The Role of ECNs (10.2139/ssrn.1757970) | screened in (b); abstract read; not carried | "speed of convergence to market efficiency" in the informational sense (short-horizon return predictability on exchanges, Chordia, Roll and Subrahmanyam and its extensions); not allocative gains |
| 13 | Evidence on the Speed of Convergence to Market Efficiency (10.2139/ssrn.282408) | screened in (b); abstract read; not carried | "speed of convergence to market efficiency" in the informational sense (short-horizon return predictability on exchanges, Chordia, Roll and Subrahmanyam and its extensions); not allocative gains |
| 14 | Efficiency and the English Auction (10.1016/b978-0-12-374507-1.00005-4) | excluded on title | English auction; duplicate of query 1, hit 6 |
| 15 | Efficiency and the English auction (10.1016/b978-012426297-3.50035-7) | excluded on title | English auction; duplicate of query 1, hit 8 |
| 16 | An Empirical Analysis of Price Formation in Double Auction Markets (10.4324/9780429492532-11) | duplicate | duplicate of query 1, hit 9 (screened in there) |
| 17 | The Bayesian Theory of the k-Double Auction (10.4324/9780429492532-6) | excluded on title | duplicate of query 1, hit 10 |
| 18 | Existence and Convergence of Equilibria in the Buyer's Bid Double Auction (10.2307/2297972) | screened in (b); no abstract available; not read | existence and convergence of equilibria in the buyer's bid double auction (Williams 1991); listed, not assessed |
| 19 | Automating the Continuous Double Auction in Practice: Automated Trade Execution Systems in Financial Markets (10.4324/9780429492532-3) | excluded on title | duplicate of query 1, hit 11 |
| 20 | Behavior of Trading Automata in a Computerized Double Auction Market (10.4324/9780429492532-8) | duplicate | duplicate of query 1, hit 12 (screened in there) |

## CrossRef, query 4: `sup-t confidence band bootstrap`

| # | Hit | Decision | Reason |
|---|---|---|---|
| 1 | Table 3: Unbiased conditional R 2 c values and their 95% confidence interval ( CI 95% ) by bootstrap (10,000 iterations) for predictor variables. (10.7717/peerj.18725/table-3) | excluded on title | a table in another paper |
| 2 | Bootstrap Confidence Limits for Bootstrap Overfitting-Corrected Model Performance (10.59350/2386a-rje24) | excluded on title | pointwise bootstrap limits for one performance measure |
| 3 | Bootstrap Confidence Limits for Bootstrap Overfitting-Corrected Model Performance (10.59350/3aysm-pst86) | excluded on title | pointwise bootstrap limits for one performance measure |
| 4 | Uniformly consistent bootstrap confidence intervals (10.5353/th_b4775299) | screened in (c); no abstract available; not read | uniformly consistent bootstrap intervals (a thesis); listed, not assessed |
| 5 | Bootstrap Confidence Intervals (10.21236/ada147572) | excluded on title | pointwise bootstrap intervals |
| 6 | Better Bootstrap Confidence Intervals (10.21236/ada150798) | excluded on title | pointwise bootstrap intervals |
| 7 | Table 23: Bootstrap confidence intervals for individual models. (10.7717/peerj-cs.4118/table-23) | excluded on title | a table in another paper |
| 8 | Supplemental Information 7: Time computation using bootstrap confidence intervals. (10.7717/peerj.9850/supp-7) | excluded on title | a supplement of another paper |
| 9 | Bayesian Nonparametric Bootstrap Confidence Intervals (10.21236/ada161786) | excluded on title | pointwise Bayesian bootstrap intervals |
| 10 | Better bootstrap confidence intervals (10.1007/978-1-4899-4541-9_14) | excluded on title | pointwise bootstrap intervals (textbook chapter) |
| 11 | Bootstrap Based Nonparametric Curve and Confidence Band Estimates for Spectral Densities (10.1109/camap.2005.1574189) | screened in (c); no abstract available; not read | bootstrap confidence bands for spectral-density curves; listed, not assessed |
| 12 | Bootstrap Confidence Bands for Forecast Paths (10.2139/ssrn.1507451) | screened in (c); abstract read; not carried | bootstrap bands for paths of forecasts from vector autoregressive models over a succession of periods (Staszewska-Bystrova); an analogous joint band for a path; candidate for the authors, not needed for the construction |
| 13 | Iterated-Bootstrap Confidence Intervals for the Mean. (10.21236/ada279802) | excluded on title | pointwise intervals for a mean |
| 14 | Applications of Bootstrap Confidence Intervals (10.4135/9781412983532.n3) | excluded on title | pointwise bootstrap intervals (textbook chapter) |
| 15 | Supplemental Information 1: Bootstrap-based 95% Confidence Intervals for Overall Performance. (10.7717/peerj-cs.3960/supp-1) | excluded on title | a supplement of another paper |
| 16 | Further topics in bootstrap confidence intervals (10.1007/978-1-4899-4541-9_22) | excluded on title | pointwise bootstrap intervals (textbook chapter) |
| 17 | Figure 6: Dimension-level reliability and error with bootstrap 95% confidence intervals. (10.7717/peerj-cs.4152/fig-6) | excluded on title | a figure in another paper |
| 18 | Confidence intervals based on bootstrap “tables” (10.1007/978-1-4899-4541-9_12) | excluded on title | pointwise bootstrap intervals (textbook chapter) |
| 19 | Confidence intervals based on bootstrap percentiles (10.1007/978-1-4899-4541-9_13) | excluded on title | pointwise percentile intervals (textbook chapter) |
| 20 | Referee Comment on Quantifying uncertainty on sediment loads using bootstrap confidence intervals (10.5194/hess-2016-264-rc2) | excluded on title | a referee comment |

## Semantic Scholar, query 1: `double auction within-period efficiency speed`

Refused (`HTTP Error 429:`). Five later retries are archived in `2026-11-29-s2-retries.json`; all were refused.

## Semantic Scholar, query 2: `double auction convergence speed allocative efficiency`

| # | Hit | Decision | Reason |
|---|---|---|---|
| 1 | Evolutionary Optimization of Parameter Sets for Adaptive Software-Agent Traders in Continuous Double Auction Markets () | screened in (a, b) on review; abstract not retrieved (Semantic Scholar refused, HTTP 429); not read | tuning adaptive trader parameters in continuous double auctions (2001); may belong to the work on ZIP traders that D1b already lists; candidate to read |
| 2 | A Genetic Algorithm-Based Double Auction Framework for Secure and Scalable Resource Allocation in Cloud-Integrated Intrusion Detection Systems (10.32604/cmc.2025.068566) | excluded on title | a resource-allocation or engineering mechanism; not gains in a trading period |
| 3 | Dynamic Double-sided Rolling-Horizon Auction Mechanisms for Additive Manufacturing Collaboration in Social Manufacturing* (10.1109/CASE58245.2025.11163772) | excluded on title | a resource-allocation or engineering mechanism; not gains in a trading period |
| 4 | Resource Allocation Game Under Double-Sided Auction Mechanism: Efficiency and Convergence (10.1109/TAC.2017.2737579) | duplicate | CrossRef query 3, hit 3 |
| 5 | Distributed Double Auction Mechanisms for Large-Scale Device-to-Device Resource Trading (10.1109/TNET.2022.3218552) | excluded on title | a resource-allocation or engineering mechanism; not gains in a trading period |
| 6 | Adaptive Agents in Spatial Double-Auction Markets: Modeling the Emergence of Industrial Symbiosis (10.65109/EXII2056) | excluded on title | spatial double-auction model of industrial symbiosis |
| 7 | Hybrid Framework for Parking Slot Allocation Using Double Auction and Cooperative Game Theory in Fog-Based Systems (10.1109/ISACC65211.2025.10969201) | excluded on title | a resource-allocation or engineering mechanism; not gains in a trading period |
| 8 | Optimizing EPR Allocation Using Double Auction in Quantum Networks (10.1109/ICCE-Taiwan66881.2025.11207824) | excluded on title | a resource-allocation or engineering mechanism; not gains in a trading period |
| 9 | Multiparticipant Double Auction for Resource Allocation and Pricing in Edge Computing (10.1109/JIOT.2023.3339655) | excluded on title | a resource-allocation or engineering mechanism; not gains in a trading period |
| 10 | A Novel High-Efficiency Variable Parameter Double Integration ZNN Model for Time-Varying Sylvester Equations (10.3390/math13050706) | excluded on title | unrelated (a neural solver for matrix equations) |
| 11 | Trading Restrictions, Price Dynamics and allocative Efficiency in Double Auction Markets: Analysis Based on Agent-Based Modeling and Simulations (10.1142/S021952590300089X) | screened in (b); abstract read; not carried | agent-based double auction (Chen and Tai 2003): learning ameliorates price deviation and allocative efficiency, and smarter agents give lower allocative efficiency; efficiency levels across experiments, not their timing within a period |
| 12 | Profitability, efficiency, and inequality in double auction markets with snipers (10.1016/J.JEBO.2019.06.017) | screened in (a); abstract read; not read in full | Brewer and Ratan (2019): as the share of snipers rises, their "parasitic and end-of-period behaviors" eventually cause "lower market efficiencies"; a within-period timing subject, with market-level measures in the abstract; candidate to read |
| 13 | A novel genetic algorithm-driven double auction approach for efficient cloud resource management (10.1007/s10586-026-06089-7) | excluded on title | a resource-allocation or engineering mechanism; not gains in a trading period |
| 14 | The Role of Information in a Continuous Double Auction: an Experiment and Learning Model (10.1016/j.jedc.2022.104387) | screened in (b); abstract read; not carried | Anufriev, Arifovic, Ledyard and Panchenko (2022): information and efficiency across rounds; not within a round |
| 15 | Iterative Double Auction for Local Energy Trading in Microgrids: The Monash Microgrid Case Study (10.1109/ISGTAsia49270.2021.9715556) | excluded on title | a resource-allocation or engineering mechanism; not gains in a trading period |
| 16 | A Distributed Double Auction for Shared Energy Storage: Differentiated Pricing and Welfare Maximization (10.1109/TEMPR.2025.3649660) | excluded on title | a resource-allocation or engineering mechanism; not gains in a trading period |
| 17 | Truthful Online Double Auction-Based Resource Allocation Mechanisms for Partial Computation Offloading in Collaborative Edge Computing (10.1109/TMC.2026.3674081) | excluded on title | a resource-allocation or engineering mechanism; not gains in a trading period |
| 18 | TRUST-SC: truthful multi-task double auction for quality-aware spatial crowdsourcing in strategic environment (10.1038/s41598-026-60761-x) | excluded on title | a resource-allocation or engineering mechanism; not gains in a trading period |
| 19 | Integrating buyer and supplier objectives in an iterative combinatorial auction for procurement (10.1080/01605682.2025.2599390) | excluded on title | combinatorial procurement auction |
| 20 | Double Auction-Based Manufacturing Cloud Service Allocation in an Industrial Park (10.1109/tase.2020.3029081) | excluded on title | a resource-allocation or engineering mechanism; not gains in a trading period |
| 21 | Auction Mechanism and Vehicle Routing Problem of Dynamic Logistics (10.1145/3695080.3695190) | excluded on title | a resource-allocation or engineering mechanism; not gains in a trading period |
| 22 | Novel Double Auction Mechanisms for Agricultural Supply Chain Trading (10.1109/ACCESS.2023.3272118) | excluded on title | a resource-allocation or engineering mechanism; not gains in a trading period |
| 23 | Double auction with interdependent values: Incentives and efficiency (10.3982/TE2275) | duplicate | CrossRef query 1, hit 1 |
| 24 | The Rate of Convergence to Efficiency in the Buyer's Bid Double Auction as the Market Becomes Large (10.2307/2297496) | duplicate | satterthwaite1989 (kept; CrossRef query 3, hit 6) |
| 25 | The Double Auction Market and Inequality () | excluded on title | inequality in the double auction; no speed in the title |

## Semantic Scholar, query 3: `sup-t simultaneous confidence band`

Refused (`HTTP Error 429:`). Five later retries are archived in `2026-11-29-s2-retries.json`; all were refused.
