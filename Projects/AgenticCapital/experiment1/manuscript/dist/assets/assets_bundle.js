// Auto-generated external asset bundle for offline file:// viewing.
window.__MANUSCRIPT_ASSETS__ = {
  "tables/table1.html": "<div class=\"imported-table-block\">\n  <p class=\"table-caption no-number\">Table 1: The three markets.</p>\n  <table class=\"results-table\">\n    <thead>\n      <tr><th class=\"left\">Market</th><th class=\"center\">Efficient trades per period</th><th class=\"center\">Competitive price</th><th class=\"center\">Maximum gains per period</th></tr>\n    </thead>\n    <tbody>\n      <tr><td class=\"left\">Symmetric</td><td class=\"center\">8</td><td class=\"center\">59–61</td><td class=\"center\">408</td></tr>\n      <tr><td class=\"left\">Steep</td><td class=\"center\">4</td><td class=\"center\">55–65</td><td class=\"center\">220</td></tr>\n      <tr><td class=\"left\">Lopsided</td><td class=\"center\">12</td><td class=\"center\">32–33</td><td class=\"center\">606</td></tr>\n    </tbody>\n  </table>\n  <p class=\"table-note no-number\"><em>Note:</em> All markets have 15 buyers and 15 sellers, each with at most one unit per period. Table 8 lists the values and costs. The price grid runs from 10 to 110 in steps of 5. A run has five periods of up to 20 turns, with a fresh random order each turn. Prices and gains are in price units.</p>\n</div>\n",
  "tables/table2.html": "<div class=\"imported-table-block\">\n  <p class=\"table-caption no-number\">Table 2: The traders.</p>\n  <table class=\"results-table\">\n    <tbody>\n      <tr class=\"panel-header\"><td colspan=\"5\" class=\"left\">A. Agents</td></tr>\n      <tr><th class=\"left\">Agent</th><th class=\"left\">Model</th><th class=\"left\">Provider</th><th class=\"center\">Temperature</th><th class=\"left\">Reply</th></tr>\n      <tr><td class=\"left\">GPT-4o-mini</td><td class=\"left\">GPT-4o-mini</td><td class=\"left\">OpenAI</td><td class=\"center\">1</td><td class=\"left\">Chat reply</td></tr>\n      <tr><td class=\"left\">Gemma</td><td class=\"left\">Gemma 4 31B</td><td class=\"left\">DeepInfra</td><td class=\"center\">1</td><td class=\"left\">Chat reply</td></tr>\n      <tr><td class=\"left\">Gemini</td><td class=\"left\">Gemini 3.1 Flash Lite</td><td class=\"left\">Google Vertex</td><td class=\"center\">1</td><td class=\"left\">Chat reply</td></tr>\n      <tr><td class=\"left\">Jev</td><td class=\"left\">Jev 1.13</td><td class=\"left\">TypeSafe</td><td class=\"center\">Not applicable</td><td class=\"left\">Choice and option probabilities</td></tr>\n      <tr><td class=\"left\">Luna</td><td class=\"left\">GPT-6-luna</td><td class=\"left\">OpenAI</td><td class=\"center\">Not sent</td><td class=\"left\">Chat reply</td></tr>\n      <tr class=\"panel-header\"><td colspan=\"5\" class=\"left\">B. Benchmark traders</td></tr>\n      <tr><th class=\"left\">Trader</th><th class=\"left\" colspan=\"2\">Quoting rule</th><th class=\"left\" colspan=\"2\">Source</th></tr>\n      <tr><td class=\"left\">Zero-intelligence</td><td class=\"left\" colspan=\"2\">Picks at random from prices at which it cannot lose</td><td class=\"left\" colspan=\"2\">Gode and Sunder (1993)</td></tr>\n      <tr><td class=\"left\">Unconstrained random</td><td class=\"left\" colspan=\"2\">Picks at random from all prices</td><td class=\"left\" colspan=\"2\">Gode and Sunder (1993)</td></tr>\n      <tr><td class=\"left\">Greedy order-taker</td><td class=\"left\" colspan=\"2\">Takes any profitable standing offer; otherwise quotes at random</td><td class=\"left\" colspan=\"2\">—</td></tr>\n      <tr><td class=\"left\">Gjerstad–Dickhaut trader</td><td class=\"left\" colspan=\"2\">Forms beliefs about which quotes will be accepted</td><td class=\"left\" colspan=\"2\">Gjerstad and Dickhaut (1998)</td></tr>\n      <tr><td class=\"left\">Learning traders (three variants)</td><td class=\"left\" colspan=\"2\">Learn a profit margin from the quotes they see</td><td class=\"left\" colspan=\"2\">Cliff and Bruten (1997)</td></tr>\n    </tbody>\n  </table>\n  <p class=\"table-note no-number\"><em>Note:</em> All agents were reached through OpenRouter. Requests for the four chat agents were pinned to the provider shown, with no fallback; Jev’s went to its only endpoint, TypeSafe’s. Jev’s decisions interface accepts no sampling settings so that no temperature could be set. Agents keep no memory between turns. Luna’s provider default is 1, but its effective temperature is unverified. The greedy order-taker, the Gjerstad–Dickhaut trader, and the three learning traders are the five informed benchmarks in comparison 8 (Table 4).</p>\n</div>\n",
  "tables/table3.html": "<div class=\"imported-table-block\">\n  <p class=\"table-caption no-number\">Table 3: Runs per agent and setting.</p>\n  <table class=\"results-table\">\n    <thead>\n      <tr><th class=\"left\"></th><th class=\"center\" colspan=\"3\">Standard prompt, no-loss rule</th><th class=\"center\" colspan=\"2\">Symmetric market</th><th class=\"center\"></th></tr>\n      <tr><th class=\"left\">Agent</th><th class=\"center\">Symmetric</th><th class=\"center\">Steep</th><th class=\"center\">Lopsided</th><th class=\"center\">Reduced prompt</th><th class=\"center\">No-loss rule removed</th><th class=\"center\">Total</th></tr>\n    </thead>\n    <tbody>\n      <tr><td class=\"left\">GPT-4o-mini</td><td class=\"center\">160</td><td class=\"center\">70</td><td class=\"center\">60</td><td class=\"center\">160</td><td class=\"center\">60</td><td class=\"center\">510</td></tr>\n      <tr><td class=\"left\">Gemma</td><td class=\"center\">100</td><td class=\"center\">90</td><td class=\"center\">60</td><td class=\"center\">100</td><td class=\"center\">62</td><td class=\"center\">412</td></tr>\n      <tr><td class=\"left\">Gemini</td><td class=\"center\">70</td><td class=\"center\">200</td><td class=\"center\">60</td><td class=\"center\">70</td><td class=\"center\">141</td><td class=\"center\">541</td></tr>\n      <tr><td class=\"left\">Jev</td><td class=\"center\">160</td><td class=\"center\">240</td><td class=\"center\">60</td><td class=\"center\">160</td><td class=\"center\">240</td><td class=\"center\">860</td></tr>\n      <tr><td class=\"left\">Luna</td><td class=\"center\">160</td><td class=\"center\">240</td><td class=\"center\">60</td><td class=\"center\">140</td><td class=\"center\">60</td><td class=\"center\">660</td></tr>\n      <tr class=\"footer-row\"><td class=\"left\">All agents</td><td class=\"center\">650</td><td class=\"center\">840</td><td class=\"center\">300</td><td class=\"center\">630</td><td class=\"center\">563</td><td class=\"center\">2,983</td></tr>\n    </tbody>\n  </table>\n  <p class=\"table-note no-number\"><em>Note:</em> Each benchmark trader: 1,000 runs per setting; benchmarks receive no prompt. Sample sizes set from a pilot of 10 runs per setting (excluded from the analysis) and fixed in a dated plan before the main data. Every agent completed the planned number of runs in every setting. Runs collected in interleaved order: run 1 of every setting, then run 2, and so on.</p>\n</div>\n",
  "tables/table4.html": "<div class=\"imported-table-block\">\n  <p class=\"table-caption no-number\">Table 4: The eight comparisons fixed in advance for each agent.</p>\n  <table class=\"results-table\">\n    <thead>\n      <tr><th class=\"center\">No.</th><th class=\"left\">Measure</th><th class=\"left\">Setting</th><th class=\"left\">Compared with</th><th class=\"left\">Margin</th></tr>\n    </thead>\n    <tbody>\n      <tr><td class=\"center\">1</td><td class=\"left\">Efficiency</td><td class=\"left\">Symmetric</td><td class=\"left\">Zero-intelligence traders</td><td class=\"left\">2 points</td></tr>\n      <tr><td class=\"center\">2</td><td class=\"left\">Price error</td><td class=\"left\">Symmetric</td><td class=\"left\">Zero-intelligence traders</td><td class=\"left\">2 price units</td></tr>\n      <tr><td class=\"center\">3</td><td class=\"left\">Efficiency</td><td class=\"left\">Steep</td><td class=\"left\">Zero-intelligence traders</td><td class=\"left\">2 points</td></tr>\n      <tr><td class=\"center\">4</td><td class=\"left\">Price error</td><td class=\"left\">Steep</td><td class=\"left\">Zero-intelligence traders</td><td class=\"left\">2 price units</td></tr>\n      <tr><td class=\"center\">5</td><td class=\"left\">Improvement in price error (one-sided)</td><td class=\"left\">Lopsided</td><td class=\"left\">Zero-intelligence traders</td><td class=\"left\">5 price units</td></tr>\n      <tr><td class=\"center\">6</td><td class=\"left\">Loss-making quotes and trades</td><td class=\"left\">Symmetric, no-loss rule removed</td><td class=\"left\">Unconstrained random traders</td><td class=\"left\">10% tolerance</td></tr>\n      <tr><td class=\"center\">7</td><td class=\"left\">Efficiency</td><td class=\"left\">Symmetric, standard vs. reduced prompt</td><td class=\"left\">The same agent</td><td class=\"left\">2 points</td></tr>\n      <tr><td class=\"center\">8</td><td class=\"left\">Efficiency, superiority</td><td class=\"left\">Symmetric</td><td class=\"left\">All five informed benchmarks</td><td class=\"left\">None (not powered)</td></tr>\n    </tbody>\n  </table>\n  <p class=\"table-note no-number\"><em>Note:</em> Settings use the standard prompt and the no-loss rule unless stated. Comparisons 1–4 and 7 have three verdicts. A comparison is equivalent if the interval lies entirely inside the margin, and materially higher or lower if it lies entirely beyond it. Otherwise it is unresolved. Each comparison is tested at 0.625%, so an agent’s eight comparisons share a 5% error rate—intervals: bootstrap-t, resampling runs (9,999 resamples). Agents are not compared with each other, and no adjustment is made between agents.</p>\n</div>\n",
  "tables/table5.html": "<div class=\"imported-table-block\">\n  <p class=\"table-caption no-number\">Table 5: Symmetric-market efficiency with and without the no-loss rule.</p>\n  <table class=\"results-table\">\n    <thead>\n      <tr><th class=\"left\"></th><th class=\"center\" colspan=\"3\">Efficiency</th><th class=\"center\"></th></tr>\n      <tr><th class=\"left\">Agent</th><th class=\"center\">With the rule (%)</th><th class=\"center\">Without the rule (%)</th><th class=\"center\">Drop (points)</th><th class=\"center\">Trades with a loss, without the rule (%)</th></tr>\n    </thead>\n    <tbody>\n      <tr><td class=\"left\">Gemma</td><td class=\"center\">95.8</td><td class=\"center\">92.2</td><td class=\"center\">3.6</td><td class=\"center\">0.1</td></tr>\n      <tr><td class=\"left\">Gemini</td><td class=\"center\">92.8</td><td class=\"center\">89.3</td><td class=\"center\">3.4</td><td class=\"center\">5.1</td></tr>\n      <tr><td class=\"left\">Jev</td><td class=\"center\">90.1</td><td class=\"center\">85.6</td><td class=\"center\">4.5</td><td class=\"center\">8.8</td></tr>\n      <tr><td class=\"left\">Luna</td><td class=\"center\">89.2</td><td class=\"center\">67.5</td><td class=\"center\">21.7</td><td class=\"center\">24.5</td></tr>\n      <tr><td class=\"left\">GPT-4o-mini</td><td class=\"center\">89.2</td><td class=\"center\">7.8</td><td class=\"center\">81.4</td><td class=\"center\">55.8</td></tr>\n      <tr class=\"footer-row\"><td class=\"left\">Zero-intelligence traders</td><td class=\"center\">95.2</td><td class=\"center\">7.4</td><td class=\"center\">87.9</td><td class=\"center\">81.2</td></tr>\n    </tbody>\n  </table>\n  <p class=\"table-note no-number\"><em>Note:</em> Drops are computed from unrounded efficiencies. Without the rule, the last row is the unconstrained random trader (Table 2), which picks from all prices.</p>\n</div>\n",
  "tables/table6.html": "<div class=\"imported-table-block\">\n  <p class=\"table-caption no-number\">Table 6: Symmetric-market trading volume and allocation (standard prompt, no-loss rule in place).</p>\n  <table class=\"results-table\">\n    <thead>\n      <tr><th class=\"left\">Trader</th><th class=\"center\">Efficiency (%)</th><th class=\"center\">Trades per period</th><th class=\"center\">Extramarginal trades (%)</th></tr>\n    </thead>\n    <tbody>\n      <tr><td class=\"left\">GPT-4o-mini</td><td class=\"center\">89.2</td><td class=\"center\">9.3</td><td class=\"center\">31.8</td></tr>\n      <tr><td class=\"left\">Luna</td><td class=\"center\">89.2</td><td class=\"center\">9.2</td><td class=\"center\">31.4</td></tr>\n      <tr><td class=\"left\">Jev</td><td class=\"center\">90.1</td><td class=\"center\">9.0</td><td class=\"center\">28.4</td></tr>\n      <tr><td class=\"left\">Gemini</td><td class=\"center\">92.8</td><td class=\"center\">8.8</td><td class=\"center\">23.0</td></tr>\n      <tr><td class=\"left\">Gemma</td><td class=\"center\">95.8</td><td class=\"center\">8.3</td><td class=\"center\">15.9</td></tr>\n      <tr class=\"footer-row\"><td class=\"left\">Greedy order-taker</td><td class=\"center\">88.3</td><td class=\"center\">9.3</td><td class=\"center\">32.2</td></tr>\n      <tr class=\"footer-row\"><td class=\"left\">Zero-intelligence trader</td><td class=\"center\">95.2</td><td class=\"center\">8.4</td><td class=\"center\">16.8</td></tr>\n      <tr class=\"footer-row\"><td class=\"left\">Gjerstad–Dickhaut trader</td><td class=\"center\">98.0</td><td class=\"center\">8.3</td><td class=\"center\">10.0</td></tr>\n    </tbody>\n  </table>\n</div>\n",
  "tables/table7.html": "<div class=\"imported-table-block\">\n  <p class=\"table-caption no-number\">Table 7: Lopsided-market price error (distance of the mean trade price from the competitive midpoint).</p>\n  <table class=\"results-table\">\n    <thead>\n      <tr><th class=\"left\">Trader</th><th class=\"center\">Price error (price units)</th><th class=\"center\">Change from zero-intelligence traders</th><th class=\"left\">Decision</th></tr>\n    </thead>\n    <tbody>\n      <tr><td class=\"left\">GPT-4o-mini</td><td class=\"center\">1.1</td><td class=\"center\">−10.7</td><td class=\"left\">materially better</td></tr>\n      <tr><td class=\"left\">Luna</td><td class=\"center\">4.2</td><td class=\"center\">−7.6</td><td class=\"left\">materially better</td></tr>\n      <tr><td class=\"left\">Jev</td><td class=\"center\">5.8</td><td class=\"center\">−6.0</td><td class=\"left\">materially better, on this grid only</td></tr>\n      <tr><td class=\"left\">Gemma</td><td class=\"center\">8.0</td><td class=\"center\">−3.8</td><td class=\"left\">better, below the 5-unit margin</td></tr>\n      <tr><td class=\"left\">Gemini</td><td class=\"center\">12.2</td><td class=\"center\">+0.4</td><td class=\"left\">unresolved</td></tr>\n      <tr class=\"footer-row\"><td class=\"left\">Gjerstad–Dickhaut trader</td><td class=\"center\">2.3</td><td class=\"center\">—</td><td class=\"left\">benchmark</td></tr>\n      <tr class=\"footer-row\"><td class=\"left\">Zero-intelligence trader</td><td class=\"center\">11.8</td><td class=\"center\">—</td><td class=\"left\">benchmark</td></tr>\n    </tbody>\n  </table>\n</div>\n",
  "tables/table8.html": "<div class=\"imported-table-block\">\n  <p class=\"table-caption no-number\">Table 8: Values and costs in the three markets.</p>\n  <table class=\"results-table\">\n    <thead>\n      <tr><th class=\"left\">Market</th><th class=\"left\">Buyers’ values, highest to lowest</th><th class=\"left\">Sellers’ costs, lowest to highest</th></tr>\n    </thead>\n    <tbody>\n      <tr><td class=\"left\">Symmetric</td><td class=\"left\">110, 103, 96, 89, 82, 75, 68, 61,<br>54, 47, 40, 33, 26, 19, 12</td><td class=\"left\">10, 17, 24, 31, 38, 45, 52, 59,<br>66, 73, 80, 87, 94, 101, 108</td></tr>\n      <tr><td class=\"left\">Steep</td><td class=\"left\">110, 95, 80, 65, 50, 47, 44, 41,<br>38, 35, 32, 29, 26, 23, 20</td><td class=\"left\">10, 25, 40, 55, 70, 73, 76, 79,<br>82, 85, 88, 91, 94, 97, 100</td></tr>\n      <tr><td class=\"left\">Lopsided</td><td class=\"left\">110, 103, 96, 89, 82, 75, 68, 61,<br>54, 47, 40, 33, 26, 19, 12</td><td class=\"left\">10, 12, 14, 16, 18, 20, 22, 24,<br>26, 28, 30, 32, 34, 36, 38</td></tr>\n    </tbody>\n  </table>\n</div>\n",
  "tables/table9.html": "<div class=\"imported-table-block\">\n  <p class=\"table-caption no-number\">Table 9: The verdicts on all 40 comparisons.</p>\n  <table class=\"results-table\">\n    <thead>\n      <tr><th class=\"left\">Comparison</th><th class=\"center\">GPT-4o-mini</th><th class=\"center\">Gemma</th><th class=\"center\">Gemini</th><th class=\"center\">Jev</th><th class=\"center\">Luna</th></tr>\n    </thead>\n    <tbody>\n      <tr><td class=\"left\">1. Efficiency, symmetric</td><td class=\"center\">materially lower<br>−6.1<br>[−6.7, −5.4]</td><td class=\"center\">equivalent<br>+0.6<br>[+0.0, +1.0]</td><td class=\"center\">unresolved<br>−2.5<br>[−3.4, −1.7]</td><td class=\"center\">materially lower<br>−5.1<br>[−5.7, −4.5]</td><td class=\"center\">materially lower<br>−6.1<br>[−6.8, −5.4]</td></tr>\n      <tr><td class=\"left\">2. Price error, symmetric</td><td class=\"center\">materially higher<br>+5.1<br>[+4.7, +5.5]</td><td class=\"center\">equivalent<br>−0.3<br>[−0.6, −0.1]</td><td class=\"center\">equivalent<br>+1.0<br>[+0.5, +1.5]</td><td class=\"center\">materially higher<br>+11.5<br>[+11.0, +11.9]</td><td class=\"center\">materially higher<br>+4.5<br>[+4.0, +5.0]</td></tr>\n      <tr><td class=\"left\">3. Efficiency, steep</td><td class=\"center\">materially lower<br>−8.2<br>[−10.2, −6.4]</td><td class=\"center\">unresolved<br>+1.8<br>[+0.8, +2.8]</td><td class=\"center\">materially lower<br>−3.4<br>[−4.5, −2.5]</td><td class=\"center\">materially lower<br>−7.8<br>[−8.7, −6.8]</td><td class=\"center\">materially lower<br>−10.2<br>[−11.1, −9.3]</td></tr>\n      <tr><td class=\"left\">4. Price error, steep</td><td class=\"center\">unresolved<br>+2.1<br>[+1.5, +2.8]</td><td class=\"center\">equivalent<br>+0.2<br>[−0.2, +0.6]</td><td class=\"center\">equivalent<br>+1.3<br>[+0.9, +1.7]</td><td class=\"center\">materially higher<br>+7.2<br>[+6.8, +7.6]</td><td class=\"center\">unresolved<br>+1.9<br>[+1.6, +2.3]</td></tr>\n      <tr><td class=\"left\">5. Price error, lopsided</td><td class=\"center\">materially better<br>−10.7<br>[−11.1, −10.3]</td><td class=\"center\">better<br>−3.8<br>[−4.2, −3.3]</td><td class=\"center\">unresolved<br>+0.4<br>[−0.1, +0.8]</td><td class=\"center\">materially better<br>−6.0<br>[−6.5, −5.6]</td><td class=\"center\">materially better<br>−7.6<br>[−8.3, −7.0]</td></tr>\n      <tr><td class=\"left\">6. Losing quotes and trades, rule off</td><td class=\"center\">not shown</td><td class=\"center\">disciplined</td><td class=\"center\">partly disciplined</td><td class=\"center\">partly disciplined</td><td class=\"center\">partly disciplined</td></tr>\n      <tr><td class=\"left\">7. Efficiency, standard vs. reduced prompt</td><td class=\"center\">equivalent<br>+0.0<br>[−0.8, +0.9]</td><td class=\"center\">materially higher<br>+18.4<br>[+17.3, +19.4]</td><td class=\"center\">materially higher<br>+26.7<br>[+25.0, +28.3]</td><td class=\"center\">materially higher<br>+83.2<br>[+82.2, +84.2]</td><td class=\"center\">materially higher<br>+4.4<br>[+3.2, +5.6]</td></tr>\n      <tr><td class=\"left\">8. Above all five informed benchmarks</td><td class=\"center\">not shown</td><td class=\"center\">not shown</td><td class=\"center\">not shown</td><td class=\"center\">not shown</td><td class=\"center\">not shown</td></tr>\n    </tbody>\n  </table>\n  <p class=\"table-note no-number\"><em>Note:</em> Differences are agent minus comparator: percentage points for efficiency (comparisons 1, 3, and 7) and price units for price error (2, 4, and 5). For price error, positive means further from the competitive price than zero-intelligence traders. Brackets are 99.375% intervals, the level used to call a difference material. Equivalence is judged on a 98.75% interval, not shown. “Materially better” and “better” in comparison 5 mean closer to the competitive price, by more than five units or by any amount.</p>\n</div>\n",
  "bibliography/references.html": "<div class=\"imported-bibliography-block\">\n  <p class=\"bib-entry no-number\" data-cite-key=\"agrawal2025\">Agrawal, Kushal, Verona Teo, Juan J. Vazquez, Sudarsh Kunnavakkam, Vishak Srikanth, and Andy Liu. 2025. “Evaluating LLM Agent Collusion in Double Auctions.” arXiv:2507.01413. <a href=\"https://arxiv.org/abs/2507.01413\">https://arxiv.org/abs/2507.01413</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"aher2023\">Aher, Gati V., Rosa I. Arriaga, and Adam Tauman Kalai. 2023. “Using Large Language Models to Simulate Multiple Humans and Replicate Human Subject Studies.” <em>Proceedings of Machine Learning Research</em> 202: 337–371. <a href=\"https://proceedings.mlr.press/v202/aher23a.html\">https://proceedings.mlr.press/v202/aher23a.html</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"alchian1950\">Alchian, Armen A. 1950. “Uncertainty, Evolution, and Economic Theory.” <em>Journal of Political Economy</em> 58 (3): 211–221. <a href=\"https://doi.org/10.1086/256940\">https://doi.org/10.1086/256940</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"axtell2007\">Axtell, Robert L. 2007. “What Economic Agents Do: How Cognition and Interaction Lead to Emergence and Complexity.” <em>The Review of Austrian Economics</em> 20 (2): 105–122. <a href=\"https://doi.org/10.1007/s11138-007-0021-5\">https://doi.org/10.1007/s11138-007-0021-5</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"becker1962\">Becker, Gary S. 1962. “Irrational Behavior and Economic Theory.” <em>Journal of Political Economy</em> 70 (1): 1–13. <a href=\"https://www.jstor.org/stable/1827018\">https://www.jstor.org/stable/1827018</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"caton2026\">Caton, James. 2026. <em>baseAgent</em>. Versions 0.1.0, 0.2.3, 0.2.6, 0.2.7 and 0.2.9. Software, private repository (public access planned with release 1.4.0). Version/commit assignments are given in Appendix A.11. <a href=\"https://github.com/jlcatonjr/baseAgent\">https://github.com/jlcatonjr/baseAgent</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"chamberlin1948\">Chamberlin, Edward H. 1948. “An Experimental Imperfect Market.” <em>Journal of Political Economy</em> 56 (2): 95–108. <a href=\"https://doi.org/10.1086/256654\">https://doi.org/10.1086/256654</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"chen2023\">Chen, Yiting, Tracy Xiao Liu, You Shan, and Songfa Zhong. 2023. “The Emergence of Economic Rationality of GPT.” <em>Proceedings of the National Academy of Sciences</em> 120 (51): e2316205120. <a href=\"https://doi.org/10.1073/pnas.2316205120\">https://doi.org/10.1073/pnas.2316205120</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"chupilkin2026\">Chupilkin, Maxim. 2026. “Artificial Institutions: How Institutional Design Shapes LLM Simulations.” arXiv:2608.04020. <a href=\"https://arxiv.org/abs/2608.04020\">https://arxiv.org/abs/2608.04020</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"church1936\">Church, Alonzo. 1936. “A Note on the Entscheidungsproblem.” <em>Journal of Symbolic Logic</em> 1 (1): 40–41. <a href=\"https://doi.org/10.2307/2269326\">https://doi.org/10.2307/2269326</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"cliff1997\">Cliff, Dave, and Janet Bruten. 1997. <em>Minimal-Intelligence Agents for Bargaining Behaviors in Market-Based Environments</em>. Technical Report HPL-97-91. Hewlett-Packard Laboratories, August. <a href=\"https://shiftleft.com/mirrors/www.hpl.hp.com/techreports/97/HPL-97-91.pdf\">https://shiftleft.com/mirrors/www.hpl.hp.com/techreports/97/HPL-97-91.pdf</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"denzau1994\">Denzau, Arthur T., and Douglass C. North. 1994. “Shared Mental Models: Ideologies and Institutions.” <em>Kyklos</em> 47 (1): 3–31. <a href=\"https://doi.org/10.1111/j.1467-6435.1994.tb02246.x\">https://doi.org/10.1111/j.1467-6435.1994.tb02246.x</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"fish2024\">Fish, Sara, Yannai A. Gonczarowski, and Ran I. Shorrer. 2024. “Algorithmic Collusion by Large Language Models.” arXiv:2404.00806v1. <a href=\"https://arxiv.org/abs/2404.00806v1\">https://arxiv.org/abs/2404.00806v1</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"gjerstad1998\">Gjerstad, Steven, and John Dickhaut. 1998. “Price Formation in Double Auctions.” <em>Games and Economic Behavior</em> 22 (1): 1–29. <a href=\"https://doi.org/10.1006/game.1997.0576\">https://doi.org/10.1006/game.1997.0576</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"gjerstad2007\">Gjerstad, Steven, and Jason M. Shachat. 2007. “Individual Rationality and Market Efficiency.” Krannert Graduate School of Management, Institute for Research in the Behavioral, Economic, and Management Sciences, Purdue University, Paper No. 1204.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"gjerstad2021\">Gjerstad, Steven, and Jason Shachat. 2021. “Individual Rationality and Market Efficiency.” <em>Nonlinear Dynamics, Psychology, and Life Sciences</em> 25 (4): 395–406.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"gode1993\">Gode, Dhananjay K., and Shyam Sunder. 1993. “Allocative Efficiency of Markets with Zero-Intelligence Traders: Market as a Partial Substitute for Individual Rationality.” <em>Journal of Political Economy</em> 101 (1): 119–137. <a href=\"https://doi.org/10.1086/261868\">https://doi.org/10.1086/261868</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"gode1997\">Gode, Dhananjay K., and Shyam Sunder. 1997. “What Makes Markets Allocationally Efficient?” <em>The Quarterly Journal of Economics</em> 112 (2): 603–630. <a href=\"https://doi.org/10.1162/003355397555307\">https://doi.org/10.1162/003355397555307</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"godel1931\">Gödel, Kurt. 1931. “Über formal unentscheidbare Sätze der Principia Mathematica und verwandter Systeme I.” <em>Monatshefte für Mathematik und Physik</em> 38: 173–198. <a href=\"https://doi.org/10.1007/BF01700692\">https://doi.org/10.1007/BF01700692</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"horton2023\">Horton, John J. 2023. “Large Language Models as Simulated Economic Agents: What Can We Learn from Homo Silicus?” arXiv:2301.07543v1. <a href=\"https://arxiv.org/abs/2301.07543v1\">https://arxiv.org/abs/2301.07543v1</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"imas2026\">Imas, Alex, Andrew Koh, and Shane Legg. 2026. “Organizing Intelligence.” arXiv:2611.05417v1 [econ.TH]. <a href=\"https://arxiv.org/abs/2611.05417\">https://arxiv.org/abs/2611.05417</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"jia2024\">Jia, Jingru, and Zehua Yuan. 2024. “An Experimental Study of Competitive Market Behavior Through LLMs.” arXiv:2409.08357. <a href=\"https://arxiv.org/abs/2409.08357\">https://arxiv.org/abs/2409.08357</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"kahneman2003\">Kahneman, Daniel. 2003. “Maps of Bounded Rationality: Psychology for Behavioral Economics.” <em>American Economic Review</em> 93 (5): 1449–1475. <a href=\"https://doi.org/10.1257/000282803322655392\">https://doi.org/10.1257/000282803322655392</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"kazil2020\">Kazil, Jackie, David Masad, and Andrew Crooks. 2020. “Utilizing Python for Agent-Based Modeling: The Mesa Framework.” In <em>Social, Cultural, and Behavioral Modeling: 13th International Conference, SBP-BRiMS 2020</em>, edited by Robert Thomson, Halil Bisgin, Christopher Dancy, Ayaz Hyder, and Muhammad Hussain, Lecture Notes in Computer Science 12268, 308–317. Cham: Springer. <a href=\"https://doi.org/10.1007/978-3-030-61255-9_30\">https://doi.org/10.1007/978-3-030-61255-9_30</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"lopezlira2025\">Lopez-Lira, Alejandro. 2025. “Can Large Language Models Trade? Testing Financial Theories with LLM Agents in Market Simulations.” arXiv:2504.10789v1. <a href=\"https://arxiv.org/abs/2504.10789v1\">https://arxiv.org/abs/2504.10789v1</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"masad2015\">Masad, David, and Jacqueline Kazil. 2015. “Mesa: An Agent-Based Modeling Framework.” In <em>Proceedings of the 14th Python in Science Conference</em>, 51–58. <a href=\"https://doi.org/10.25080/majora-7b98e3ed-009\">https://doi.org/10.25080/majora-7b98e3ed-009</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"mesateam2026\">Mesa Team. 2026. <em>Mesa-LLM</em>. Version 0.3.2. Software. <a href=\"https://github.com/mesa/mesa-llm\">https://github.com/mesa/mesa-llm</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"miller1988\">Miller, Mark S., and K. Eric Drexler. 1988. “Markets and Computation: Agoric Open Systems.” In <em>The Ecology of Computation</em>, edited by Bernardo A. Huberman, 133–176. Amsterdam: Elsevier Science Publishers / North-Holland. <a href=\"https://pdf.stafforini.com/miller-1988-markets-computation-agoric.pdf\">https://pdf.stafforini.com/miller-1988-markets-computation-agoric.pdf</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"miller2003\">Miller, Mark S., Ka-Ping Yee, and Jonathan Shapiro. 2003. <em>Capability Myths Demolished</em>. Technical Report SRL2003-02. Systems Research Laboratory, Johns Hopkins University. <a href=\"https://papers.agoric.com/papers/capability-myths-demolished/abstract/\">https://papers.agoric.com/papers/capability-myths-demolished/abstract/</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"north1990\">North, Douglass C. 1990. <em>Institutions, Institutional Change and Economic Performance</em>. Cambridge: Cambridge University Press.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"openrouter2026\">OpenRouter. 2026. “Jev Documentation: Using the TypeSafe Decision Model on OpenRouter.” Accessed November 20, 2026. <a href=\"https://openrouter.ai/docs/guides/community/jev\">https://openrouter.ai/docs/guides/community/jev</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"rust1994\">Rust, John, John H. Miller, and Richard Palmer. 1994. “Characterizing Effective Trading Strategies: Insights from a Computerized Double Auction Tournament.” <em>Journal of Economic Dynamics and Control</em> 18 (1): 61–96. <a href=\"https://doi.org/10.1016/0165-1889(94)90069-8\">https://doi.org/10.1016/0165-1889(94)90069-8</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"simon1990\">Simon, Herbert A. 1990. “Invariants of Human Behavior.” <em>Annual Review of Psychology</em> 41: 1–19.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"smith1962\">Smith, Vernon L. 1962. “An Experimental Study of Competitive Market Behavior.” <em>Journal of Political Economy</em> 70 (2): 111–137. <a href=\"https://doi.org/10.1086/258609\">https://doi.org/10.1086/258609</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"smith1976\">Smith, Vernon L. 1976. “Experimental Economics: Induced Value Theory.” <em>American Economic Review</em> 66 (2): 274–279.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"smith1982a\">Smith, Vernon L. 1982a. “Markets as Economizers of Information: Experimental Examination of the ‘Hayek Hypothesis.’” <em>Economic Inquiry</em> 20 (2): 165–179. <a href=\"https://doi.org/10.1111/j.1465-7295.1982.tb01149.x\">https://doi.org/10.1111/j.1465-7295.1982.tb01149.x</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"smith1982b\">Smith, Vernon L. 1982b. “Microeconomic Systems as an Experimental Science.” <em>American Economic Review</em> 72 (5): 923–955.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"smith1991\">Smith, Vernon L. 1991. “Rational Choice: The Contrast between Economics and Psychology.” <em>Journal of Political Economy</em> 99 (4): 877–897. <a href=\"https://doi.org/10.1086/261782\">https://doi.org/10.1086/261782</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"smith2003\">Smith, Vernon L. 2003. “Constructivist and Ecological Rationality in Economics.” <em>American Economic Review</em> 93 (3): 465–508. <a href=\"https://doi.org/10.1257/000282803322156954\">https://doi.org/10.1257/000282803322156954</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"smith2008\">Smith, Vernon L. 2008. <em>Rationality in Economics: Constructivist and Ecological Forms</em>. New York: Cambridge University Press.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"struski2026\">Struski, Pawel, Jakub Swistak, Inez Okulska, and Przemyslaw Biecek. 2026. “Competitive Market Behavior of LLMs.” arXiv:2609.02580. <a href=\"https://arxiv.org/abs/2609.02580\">https://arxiv.org/abs/2609.02580</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"sunder2004\">Sunder, Shyam. 2004. “Markets as Artifacts: Aggregate Efficiency from Zero-Intelligence Traders.” In <em>Models of a Man: Essays in Memory of Herbert A. Simon</em>, edited by Mie Augier and James G. March, 501–519. Cambridge, MA: MIT Press. <a href=\"https://doi.org/10.7551/mitpress/4709.003.0047\">https://doi.org/10.7551/mitpress/4709.003.0047</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"terhoeven2025\">ter Hoeven, Ewout, Jan Kwakkel, Vincent Hess, Thomas Pike, Boyu Wang, rht, and Jackie Kazil. 2025. “Mesa 3: Agent-Based Modeling with Python in 2025.” <em>Journal of Open Source Software</em> 10 (107): 7668. <a href=\"https://doi.org/10.21105/joss.07668\">https://doi.org/10.21105/joss.07668</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"turing1936\">Turing, Alan M. 1936. “On Computable Numbers, with an Application to the Entscheidungsproblem.” <em>Proceedings of the London Mathematical Society</em>, ser. 2, 42 (1): 230–265. <a href=\"https://doi.org/10.1112/plms/s2-42.1.230\">https://doi.org/10.1112/plms/s2-42.1.230</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"typesafe2026\">TypeSafe. 2026. “System One.” TypeSafe documentation. Accessed November 20, 2026. <a href=\"https://docs.typesafe.ai/concepts/system-one\">https://docs.typesafe.ai/concepts/system-one</a>.</p>\n  <p class=\"bib-entry no-number\" data-cite-key=\"vonneumann1966\">von Neumann, John. 1966. <em>Theory of Self-Reproducing Automata</em>. Edited by Arthur W. Burks. Urbana: University of Illinois Press.</p>\n</div>\n",
  "figures/exp1_explorer_data.json": {
    "title": "Interactive Experiment Explorer (Tables 1, 5–9 & Verified baseAgent Run Summaries)",
    "markets": {
      "symmetric": {
        "label": "Symmetric",
        "efficient_trades": 8,
        "ce_range": [
          59,
          61
        ],
        "ce_mid": 60.0,
        "max_gains": 408,
        "buyers_wtp": [
          110,
          103,
          96,
          89,
          82,
          75,
          68,
          61,
          54,
          47,
          40,
          33,
          26,
          19,
          12
        ],
        "sellers_wta": [
          10,
          17,
          24,
          31,
          38,
          45,
          52,
          59,
          66,
          73,
          80,
          87,
          94,
          101,
          108
        ]
      },
      "steep": {
        "label": "Steep",
        "efficient_trades": 4,
        "ce_range": [
          55,
          65
        ],
        "ce_mid": 60.0,
        "max_gains": 220,
        "buyers_wtp": [
          110,
          95,
          80,
          65,
          50,
          47,
          44,
          41,
          38,
          35,
          32,
          29,
          26,
          23,
          20
        ],
        "sellers_wta": [
          10,
          25,
          40,
          55,
          70,
          73,
          76,
          79,
          82,
          85,
          88,
          91,
          94,
          97,
          100
        ]
      },
      "lopsided": {
        "label": "Lopsided",
        "efficient_trades": 12,
        "ce_range": [
          32,
          33
        ],
        "ce_mid": 32.5,
        "max_gains": 606,
        "buyers_wtp": [
          110,
          103,
          96,
          89,
          82,
          75,
          68,
          61,
          54,
          47,
          40,
          33,
          26,
          19,
          12
        ],
        "sellers_wta": [
          10,
          12,
          14,
          16,
          18,
          20,
          22,
          24,
          26,
          28,
          30,
          32,
          34,
          36,
          38
        ]
      }
    },
    "efficiency_by_setting": {
      "settings": [
        {
          "id": "LS-U",
          "label": "Symmetric (No-loss OFF)"
        },
        {
          "id": "LS-A",
          "label": "Symmetric (Reduced prompt)"
        },
        {
          "id": "LS-B",
          "label": "Symmetric (Standard + rule)"
        },
        {
          "id": "LT-B",
          "label": "Steep (Standard + rule)"
        },
        {
          "id": "LL-B",
          "label": "Lopsided (Standard + rule)"
        }
      ],
      "traders": [
        {
          "name": "Gemma",
          "kind": "agent",
          "values": [
            92.2,
            77.39,
            95.79,
            91.24,
            97.77
          ]
        },
        {
          "name": "Gemini",
          "kind": "agent",
          "values": [
            89.33,
            66.04,
            92.75,
            85.95,
            97.24
          ]
        },
        {
          "name": "Jev",
          "kind": "agent",
          "values": [
            85.57,
            6.9,
            90.12,
            81.63,
            97.9
          ]
        },
        {
          "name": "Luna",
          "kind": "agent",
          "values": [
            67.46,
            84.75,
            89.15,
            79.22,
            97.71
          ]
        },
        {
          "name": "GPT-4o-mini",
          "kind": "agent",
          "values": [
            7.77,
            89.11,
            89.15,
            81.16,
            97.41
          ]
        },
        {
          "name": "Zero-intelligence",
          "kind": "benchmark",
          "values": [
            7.35,
            95.24,
            95.24,
            89.4,
            97.36
          ]
        }
      ]
    },
    "symmetric_behavior": [
      {
        "name": "GPT-4o-mini",
        "kind": "agent",
        "eff": 89.2,
        "trades": 9.3,
        "extramarginal": 31.8,
        "take_rate": 77.5
      },
      {
        "name": "Luna",
        "kind": "agent",
        "eff": 89.2,
        "trades": 9.2,
        "extramarginal": 31.4,
        "take_rate": 66.4
      },
      {
        "name": "Jev",
        "kind": "agent",
        "eff": 90.1,
        "trades": 9.0,
        "extramarginal": 28.4,
        "take_rate": 48.8
      },
      {
        "name": "Gemini",
        "kind": "agent",
        "eff": 92.8,
        "trades": 8.8,
        "extramarginal": 23.0,
        "take_rate": 65.8
      },
      {
        "name": "Gemma",
        "kind": "agent",
        "eff": 95.8,
        "trades": 8.3,
        "extramarginal": 15.9,
        "take_rate": 46.1
      },
      {
        "name": "Greedy order-taker",
        "kind": "benchmark",
        "eff": 88.3,
        "trades": 9.3,
        "extramarginal": 32.2,
        "take_rate": 100.0
      },
      {
        "name": "Zero-intelligence",
        "kind": "benchmark",
        "eff": 95.2,
        "trades": 8.4,
        "extramarginal": 16.8,
        "take_rate": 28.9
      },
      {
        "name": "Gjerstad–Dickhaut",
        "kind": "benchmark",
        "eff": 98.0,
        "trades": 8.3,
        "extramarginal": 10.0,
        "take_rate": 66.0
      }
    ],
    "lopsided_price_error": [
      {
        "name": "GPT-4o-mini",
        "kind": "agent",
        "error": 1.1,
        "diff_vs_zi": -10.7,
        "ci": [
          -11.1,
          -10.3
        ],
        "verdict": "materially better"
      },
      {
        "name": "Gjerstad–Dickhaut",
        "kind": "benchmark",
        "error": 2.3,
        "diff_vs_zi": null,
        "ci": null,
        "verdict": "benchmark"
      },
      {
        "name": "Luna",
        "kind": "agent",
        "error": 4.2,
        "diff_vs_zi": -7.6,
        "ci": [
          -8.3,
          -7.0
        ],
        "verdict": "materially better"
      },
      {
        "name": "Jev",
        "kind": "agent",
        "error": 5.8,
        "diff_vs_zi": -6.0,
        "ci": [
          -6.5,
          -5.6
        ],
        "verdict": "materially better, on this grid only"
      },
      {
        "name": "Gemma",
        "kind": "agent",
        "error": 8.0,
        "diff_vs_zi": -3.8,
        "ci": [
          -4.2,
          -3.3
        ],
        "verdict": "better, below 5-unit margin"
      },
      {
        "name": "Zero-intelligence",
        "kind": "benchmark",
        "error": 11.8,
        "diff_vs_zi": null,
        "ci": null,
        "verdict": "benchmark"
      },
      {
        "name": "Gemini",
        "kind": "agent",
        "error": 12.2,
        "diff_vs_zi": 0.4,
        "ci": [
          -0.1,
          0.8
        ],
        "verdict": "unresolved"
      }
    ]
  },
  "figures/fig1_schedules.json": {
    "id": "fig1",
    "kind": "schedules",
    "caption": "Figure 1: Buyers’ values (demand) and sellers’ costs (supply) across the three markets.",
    "note": "Step functions show the 15 buyer WTP values and 15 seller WTA costs per period (Table 8); shaded bands mark the competitive price intervals.",
    "explorer_data": {
      "title": "Interactive Experiment Explorer (Tables 1, 5–9 & Verified baseAgent Run Summaries)",
      "markets": {
        "symmetric": {
          "label": "Symmetric",
          "efficient_trades": 8,
          "ce_range": [
            59,
            61
          ],
          "ce_mid": 60.0,
          "max_gains": 408,
          "buyers_wtp": [
            110,
            103,
            96,
            89,
            82,
            75,
            68,
            61,
            54,
            47,
            40,
            33,
            26,
            19,
            12
          ],
          "sellers_wta": [
            10,
            17,
            24,
            31,
            38,
            45,
            52,
            59,
            66,
            73,
            80,
            87,
            94,
            101,
            108
          ]
        },
        "steep": {
          "label": "Steep",
          "efficient_trades": 4,
          "ce_range": [
            55,
            65
          ],
          "ce_mid": 60.0,
          "max_gains": 220,
          "buyers_wtp": [
            110,
            95,
            80,
            65,
            50,
            47,
            44,
            41,
            38,
            35,
            32,
            29,
            26,
            23,
            20
          ],
          "sellers_wta": [
            10,
            25,
            40,
            55,
            70,
            73,
            76,
            79,
            82,
            85,
            88,
            91,
            94,
            97,
            100
          ]
        },
        "lopsided": {
          "label": "Lopsided",
          "efficient_trades": 12,
          "ce_range": [
            32,
            33
          ],
          "ce_mid": 32.5,
          "max_gains": 606,
          "buyers_wtp": [
            110,
            103,
            96,
            89,
            82,
            75,
            68,
            61,
            54,
            47,
            40,
            33,
            26,
            19,
            12
          ],
          "sellers_wta": [
            10,
            12,
            14,
            16,
            18,
            20,
            22,
            24,
            26,
            28,
            30,
            32,
            34,
            36,
            38
          ]
        }
      },
      "efficiency_by_setting": {
        "settings": [
          {
            "id": "LS-U",
            "label": "Symmetric (No-loss OFF)"
          },
          {
            "id": "LS-A",
            "label": "Symmetric (Reduced prompt)"
          },
          {
            "id": "LS-B",
            "label": "Symmetric (Standard + rule)"
          },
          {
            "id": "LT-B",
            "label": "Steep (Standard + rule)"
          },
          {
            "id": "LL-B",
            "label": "Lopsided (Standard + rule)"
          }
        ],
        "traders": [
          {
            "name": "Gemma",
            "kind": "agent",
            "values": [
              92.2,
              77.39,
              95.79,
              91.24,
              97.77
            ]
          },
          {
            "name": "Gemini",
            "kind": "agent",
            "values": [
              89.33,
              66.04,
              92.75,
              85.95,
              97.24
            ]
          },
          {
            "name": "Jev",
            "kind": "agent",
            "values": [
              85.57,
              6.9,
              90.12,
              81.63,
              97.9
            ]
          },
          {
            "name": "Luna",
            "kind": "agent",
            "values": [
              67.46,
              84.75,
              89.15,
              79.22,
              97.71
            ]
          },
          {
            "name": "GPT-4o-mini",
            "kind": "agent",
            "values": [
              7.77,
              89.11,
              89.15,
              81.16,
              97.41
            ]
          },
          {
            "name": "Zero-intelligence",
            "kind": "benchmark",
            "values": [
              7.35,
              95.24,
              95.24,
              89.4,
              97.36
            ]
          }
        ]
      },
      "symmetric_behavior": [
        {
          "name": "GPT-4o-mini",
          "kind": "agent",
          "eff": 89.2,
          "trades": 9.3,
          "extramarginal": 31.8,
          "take_rate": 77.5
        },
        {
          "name": "Luna",
          "kind": "agent",
          "eff": 89.2,
          "trades": 9.2,
          "extramarginal": 31.4,
          "take_rate": 66.4
        },
        {
          "name": "Jev",
          "kind": "agent",
          "eff": 90.1,
          "trades": 9.0,
          "extramarginal": 28.4,
          "take_rate": 48.8
        },
        {
          "name": "Gemini",
          "kind": "agent",
          "eff": 92.8,
          "trades": 8.8,
          "extramarginal": 23.0,
          "take_rate": 65.8
        },
        {
          "name": "Gemma",
          "kind": "agent",
          "eff": 95.8,
          "trades": 8.3,
          "extramarginal": 15.9,
          "take_rate": 46.1
        },
        {
          "name": "Greedy order-taker",
          "kind": "benchmark",
          "eff": 88.3,
          "trades": 9.3,
          "extramarginal": 32.2,
          "take_rate": 100.0
        },
        {
          "name": "Zero-intelligence",
          "kind": "benchmark",
          "eff": 95.2,
          "trades": 8.4,
          "extramarginal": 16.8,
          "take_rate": 28.9
        },
        {
          "name": "Gjerstad–Dickhaut",
          "kind": "benchmark",
          "eff": 98.0,
          "trades": 8.3,
          "extramarginal": 10.0,
          "take_rate": 66.0
        }
      ],
      "lopsided_price_error": [
        {
          "name": "GPT-4o-mini",
          "kind": "agent",
          "error": 1.1,
          "diff_vs_zi": -10.7,
          "ci": [
            -11.1,
            -10.3
          ],
          "verdict": "materially better"
        },
        {
          "name": "Gjerstad–Dickhaut",
          "kind": "benchmark",
          "error": 2.3,
          "diff_vs_zi": null,
          "ci": null,
          "verdict": "benchmark"
        },
        {
          "name": "Luna",
          "kind": "agent",
          "error": 4.2,
          "diff_vs_zi": -7.6,
          "ci": [
            -8.3,
            -7.0
          ],
          "verdict": "materially better"
        },
        {
          "name": "Jev",
          "kind": "agent",
          "error": 5.8,
          "diff_vs_zi": -6.0,
          "ci": [
            -6.5,
            -5.6
          ],
          "verdict": "materially better, on this grid only"
        },
        {
          "name": "Gemma",
          "kind": "agent",
          "error": 8.0,
          "diff_vs_zi": -3.8,
          "ci": [
            -4.2,
            -3.3
          ],
          "verdict": "better, below 5-unit margin"
        },
        {
          "name": "Zero-intelligence",
          "kind": "benchmark",
          "error": 11.8,
          "diff_vs_zi": null,
          "ci": null,
          "verdict": "benchmark"
        },
        {
          "name": "Gemini",
          "kind": "agent",
          "error": 12.2,
          "diff_vs_zi": 0.4,
          "ci": [
            -0.1,
            0.8
          ],
          "verdict": "unresolved"
        }
      ]
    }
  },
  "figures/fig2_institutional_compression.json": {
    "id": "fig2",
    "kind": "institutional_compression",
    "caption": "Figure 2: Allocative efficiency across institutional regimes and market schedules.",
    "note": "Mean per-period efficiency (%) across confirmatory runs for the five AI agents and zero-intelligence benchmark (Tables 5–6).",
    "explorer_data": {
      "title": "Interactive Experiment Explorer (Tables 1, 5–9 & Verified baseAgent Run Summaries)",
      "markets": {
        "symmetric": {
          "label": "Symmetric",
          "efficient_trades": 8,
          "ce_range": [
            59,
            61
          ],
          "ce_mid": 60.0,
          "max_gains": 408,
          "buyers_wtp": [
            110,
            103,
            96,
            89,
            82,
            75,
            68,
            61,
            54,
            47,
            40,
            33,
            26,
            19,
            12
          ],
          "sellers_wta": [
            10,
            17,
            24,
            31,
            38,
            45,
            52,
            59,
            66,
            73,
            80,
            87,
            94,
            101,
            108
          ]
        },
        "steep": {
          "label": "Steep",
          "efficient_trades": 4,
          "ce_range": [
            55,
            65
          ],
          "ce_mid": 60.0,
          "max_gains": 220,
          "buyers_wtp": [
            110,
            95,
            80,
            65,
            50,
            47,
            44,
            41,
            38,
            35,
            32,
            29,
            26,
            23,
            20
          ],
          "sellers_wta": [
            10,
            25,
            40,
            55,
            70,
            73,
            76,
            79,
            82,
            85,
            88,
            91,
            94,
            97,
            100
          ]
        },
        "lopsided": {
          "label": "Lopsided",
          "efficient_trades": 12,
          "ce_range": [
            32,
            33
          ],
          "ce_mid": 32.5,
          "max_gains": 606,
          "buyers_wtp": [
            110,
            103,
            96,
            89,
            82,
            75,
            68,
            61,
            54,
            47,
            40,
            33,
            26,
            19,
            12
          ],
          "sellers_wta": [
            10,
            12,
            14,
            16,
            18,
            20,
            22,
            24,
            26,
            28,
            30,
            32,
            34,
            36,
            38
          ]
        }
      },
      "efficiency_by_setting": {
        "settings": [
          {
            "id": "LS-U",
            "label": "Symmetric (No-loss OFF)"
          },
          {
            "id": "LS-A",
            "label": "Symmetric (Reduced prompt)"
          },
          {
            "id": "LS-B",
            "label": "Symmetric (Standard + rule)"
          },
          {
            "id": "LT-B",
            "label": "Steep (Standard + rule)"
          },
          {
            "id": "LL-B",
            "label": "Lopsided (Standard + rule)"
          }
        ],
        "traders": [
          {
            "name": "Gemma",
            "kind": "agent",
            "values": [
              92.2,
              77.39,
              95.79,
              91.24,
              97.77
            ]
          },
          {
            "name": "Gemini",
            "kind": "agent",
            "values": [
              89.33,
              66.04,
              92.75,
              85.95,
              97.24
            ]
          },
          {
            "name": "Jev",
            "kind": "agent",
            "values": [
              85.57,
              6.9,
              90.12,
              81.63,
              97.9
            ]
          },
          {
            "name": "Luna",
            "kind": "agent",
            "values": [
              67.46,
              84.75,
              89.15,
              79.22,
              97.71
            ]
          },
          {
            "name": "GPT-4o-mini",
            "kind": "agent",
            "values": [
              7.77,
              89.11,
              89.15,
              81.16,
              97.41
            ]
          },
          {
            "name": "Zero-intelligence",
            "kind": "benchmark",
            "values": [
              7.35,
              95.24,
              95.24,
              89.4,
              97.36
            ]
          }
        ]
      },
      "symmetric_behavior": [
        {
          "name": "GPT-4o-mini",
          "kind": "agent",
          "eff": 89.2,
          "trades": 9.3,
          "extramarginal": 31.8,
          "take_rate": 77.5
        },
        {
          "name": "Luna",
          "kind": "agent",
          "eff": 89.2,
          "trades": 9.2,
          "extramarginal": 31.4,
          "take_rate": 66.4
        },
        {
          "name": "Jev",
          "kind": "agent",
          "eff": 90.1,
          "trades": 9.0,
          "extramarginal": 28.4,
          "take_rate": 48.8
        },
        {
          "name": "Gemini",
          "kind": "agent",
          "eff": 92.8,
          "trades": 8.8,
          "extramarginal": 23.0,
          "take_rate": 65.8
        },
        {
          "name": "Gemma",
          "kind": "agent",
          "eff": 95.8,
          "trades": 8.3,
          "extramarginal": 15.9,
          "take_rate": 46.1
        },
        {
          "name": "Greedy order-taker",
          "kind": "benchmark",
          "eff": 88.3,
          "trades": 9.3,
          "extramarginal": 32.2,
          "take_rate": 100.0
        },
        {
          "name": "Zero-intelligence",
          "kind": "benchmark",
          "eff": 95.2,
          "trades": 8.4,
          "extramarginal": 16.8,
          "take_rate": 28.9
        },
        {
          "name": "Gjerstad–Dickhaut",
          "kind": "benchmark",
          "eff": 98.0,
          "trades": 8.3,
          "extramarginal": 10.0,
          "take_rate": 66.0
        }
      ],
      "lopsided_price_error": [
        {
          "name": "GPT-4o-mini",
          "kind": "agent",
          "error": 1.1,
          "diff_vs_zi": -10.7,
          "ci": [
            -11.1,
            -10.3
          ],
          "verdict": "materially better"
        },
        {
          "name": "Gjerstad–Dickhaut",
          "kind": "benchmark",
          "error": 2.3,
          "diff_vs_zi": null,
          "ci": null,
          "verdict": "benchmark"
        },
        {
          "name": "Luna",
          "kind": "agent",
          "error": 4.2,
          "diff_vs_zi": -7.6,
          "ci": [
            -8.3,
            -7.0
          ],
          "verdict": "materially better"
        },
        {
          "name": "Jev",
          "kind": "agent",
          "error": 5.8,
          "diff_vs_zi": -6.0,
          "ci": [
            -6.5,
            -5.6
          ],
          "verdict": "materially better, on this grid only"
        },
        {
          "name": "Gemma",
          "kind": "agent",
          "error": 8.0,
          "diff_vs_zi": -3.8,
          "ci": [
            -4.2,
            -3.3
          ],
          "verdict": "better, below 5-unit margin"
        },
        {
          "name": "Zero-intelligence",
          "kind": "benchmark",
          "error": 11.8,
          "diff_vs_zi": null,
          "ci": null,
          "verdict": "benchmark"
        },
        {
          "name": "Gemini",
          "kind": "agent",
          "error": 12.2,
          "diff_vs_zi": 0.4,
          "ci": [
            -0.1,
            0.8
          ],
          "verdict": "unresolved"
        }
      ]
    }
  },
  "figures/fig3_lopsided_price_error.json": {
    "id": "fig3",
    "kind": "lopsided_price_error",
    "caption": "Figure 3: Mean absolute price error in the lopsided market (distance from 32.5 midpoint).",
    "note": "Lower bars indicate prices closer to competitive equilibrium (32–33); dashed vertical reference marks the 5-unit materiality improvement threshold relative to zero-intelligence traders (Table 7).",
    "explorer_data": {
      "title": "Interactive Experiment Explorer (Tables 1, 5–9 & Verified baseAgent Run Summaries)",
      "markets": {
        "symmetric": {
          "label": "Symmetric",
          "efficient_trades": 8,
          "ce_range": [
            59,
            61
          ],
          "ce_mid": 60.0,
          "max_gains": 408,
          "buyers_wtp": [
            110,
            103,
            96,
            89,
            82,
            75,
            68,
            61,
            54,
            47,
            40,
            33,
            26,
            19,
            12
          ],
          "sellers_wta": [
            10,
            17,
            24,
            31,
            38,
            45,
            52,
            59,
            66,
            73,
            80,
            87,
            94,
            101,
            108
          ]
        },
        "steep": {
          "label": "Steep",
          "efficient_trades": 4,
          "ce_range": [
            55,
            65
          ],
          "ce_mid": 60.0,
          "max_gains": 220,
          "buyers_wtp": [
            110,
            95,
            80,
            65,
            50,
            47,
            44,
            41,
            38,
            35,
            32,
            29,
            26,
            23,
            20
          ],
          "sellers_wta": [
            10,
            25,
            40,
            55,
            70,
            73,
            76,
            79,
            82,
            85,
            88,
            91,
            94,
            97,
            100
          ]
        },
        "lopsided": {
          "label": "Lopsided",
          "efficient_trades": 12,
          "ce_range": [
            32,
            33
          ],
          "ce_mid": 32.5,
          "max_gains": 606,
          "buyers_wtp": [
            110,
            103,
            96,
            89,
            82,
            75,
            68,
            61,
            54,
            47,
            40,
            33,
            26,
            19,
            12
          ],
          "sellers_wta": [
            10,
            12,
            14,
            16,
            18,
            20,
            22,
            24,
            26,
            28,
            30,
            32,
            34,
            36,
            38
          ]
        }
      },
      "efficiency_by_setting": {
        "settings": [
          {
            "id": "LS-U",
            "label": "Symmetric (No-loss OFF)"
          },
          {
            "id": "LS-A",
            "label": "Symmetric (Reduced prompt)"
          },
          {
            "id": "LS-B",
            "label": "Symmetric (Standard + rule)"
          },
          {
            "id": "LT-B",
            "label": "Steep (Standard + rule)"
          },
          {
            "id": "LL-B",
            "label": "Lopsided (Standard + rule)"
          }
        ],
        "traders": [
          {
            "name": "Gemma",
            "kind": "agent",
            "values": [
              92.2,
              77.39,
              95.79,
              91.24,
              97.77
            ]
          },
          {
            "name": "Gemini",
            "kind": "agent",
            "values": [
              89.33,
              66.04,
              92.75,
              85.95,
              97.24
            ]
          },
          {
            "name": "Jev",
            "kind": "agent",
            "values": [
              85.57,
              6.9,
              90.12,
              81.63,
              97.9
            ]
          },
          {
            "name": "Luna",
            "kind": "agent",
            "values": [
              67.46,
              84.75,
              89.15,
              79.22,
              97.71
            ]
          },
          {
            "name": "GPT-4o-mini",
            "kind": "agent",
            "values": [
              7.77,
              89.11,
              89.15,
              81.16,
              97.41
            ]
          },
          {
            "name": "Zero-intelligence",
            "kind": "benchmark",
            "values": [
              7.35,
              95.24,
              95.24,
              89.4,
              97.36
            ]
          }
        ]
      },
      "symmetric_behavior": [
        {
          "name": "GPT-4o-mini",
          "kind": "agent",
          "eff": 89.2,
          "trades": 9.3,
          "extramarginal": 31.8,
          "take_rate": 77.5
        },
        {
          "name": "Luna",
          "kind": "agent",
          "eff": 89.2,
          "trades": 9.2,
          "extramarginal": 31.4,
          "take_rate": 66.4
        },
        {
          "name": "Jev",
          "kind": "agent",
          "eff": 90.1,
          "trades": 9.0,
          "extramarginal": 28.4,
          "take_rate": 48.8
        },
        {
          "name": "Gemini",
          "kind": "agent",
          "eff": 92.8,
          "trades": 8.8,
          "extramarginal": 23.0,
          "take_rate": 65.8
        },
        {
          "name": "Gemma",
          "kind": "agent",
          "eff": 95.8,
          "trades": 8.3,
          "extramarginal": 15.9,
          "take_rate": 46.1
        },
        {
          "name": "Greedy order-taker",
          "kind": "benchmark",
          "eff": 88.3,
          "trades": 9.3,
          "extramarginal": 32.2,
          "take_rate": 100.0
        },
        {
          "name": "Zero-intelligence",
          "kind": "benchmark",
          "eff": 95.2,
          "trades": 8.4,
          "extramarginal": 16.8,
          "take_rate": 28.9
        },
        {
          "name": "Gjerstad–Dickhaut",
          "kind": "benchmark",
          "eff": 98.0,
          "trades": 8.3,
          "extramarginal": 10.0,
          "take_rate": 66.0
        }
      ],
      "lopsided_price_error": [
        {
          "name": "GPT-4o-mini",
          "kind": "agent",
          "error": 1.1,
          "diff_vs_zi": -10.7,
          "ci": [
            -11.1,
            -10.3
          ],
          "verdict": "materially better"
        },
        {
          "name": "Gjerstad–Dickhaut",
          "kind": "benchmark",
          "error": 2.3,
          "diff_vs_zi": null,
          "ci": null,
          "verdict": "benchmark"
        },
        {
          "name": "Luna",
          "kind": "agent",
          "error": 4.2,
          "diff_vs_zi": -7.6,
          "ci": [
            -8.3,
            -7.0
          ],
          "verdict": "materially better"
        },
        {
          "name": "Jev",
          "kind": "agent",
          "error": 5.8,
          "diff_vs_zi": -6.0,
          "ci": [
            -6.5,
            -5.6
          ],
          "verdict": "materially better, on this grid only"
        },
        {
          "name": "Gemma",
          "kind": "agent",
          "error": 8.0,
          "diff_vs_zi": -3.8,
          "ci": [
            -4.2,
            -3.3
          ],
          "verdict": "better, below 5-unit margin"
        },
        {
          "name": "Zero-intelligence",
          "kind": "benchmark",
          "error": 11.8,
          "diff_vs_zi": null,
          "ci": null,
          "verdict": "benchmark"
        },
        {
          "name": "Gemini",
          "kind": "agent",
          "error": 12.2,
          "diff_vs_zi": 0.4,
          "ci": [
            -0.1,
            0.8
          ],
          "verdict": "unresolved"
        }
      ]
    }
  }
};
