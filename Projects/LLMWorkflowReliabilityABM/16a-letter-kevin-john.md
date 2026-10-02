Kevin and John,

The LLM reliability battery has finished, and I have written up what it shows in
[report #16, "The Two-Regime LLM Battery: What It Established, Axis by Axis"](https://github.com/jlcatonjr/baseAgent/blob/main/Projects/LLMWorkflowReliabilityABM/16-battery-significance-across-axes.md).
Here is the short version.

**What we ran.** Four agent-based models — Schelling segregation, a zero-intelligence double auction, a
resource-gathering model (DGA) and Sugarscape — each handing one agent decision to an LLM. Each decision was
asked two ways: a bare "pick an option number" prompt, and the informed prompt the Python reference models
actually use. Five models and eleven configurations, 25 seeds each: five native ports, each running its own simulation in its
own language, and six WebAssembly builds that turned out to drive one shared JavaScript simulation (below). In all, 11,000 runs and 4.4 million LLM decisions, for roughly $200. The measure is whether the LLM's
answer is one the simulation can act on. Whether the decision was a good one is not yet measured.

**The main result: how a decision is put to the model matters more than anything else we varied.** In the
simulations whose prompt describes each option neutrally, a modest open model (llama-3.1-8b) goes from usable
about half the time to almost always (0.54 to 1.00 on Sugarscape). In the double auction, where the model is
cast as a trader and asked to name a price, every chat model gets worse and llama falls to 0.28. For llama the
direction held on every one of the eleven builds, taken one at a time. We cannot yet say which feature of the role-play prompt is responsible — the framing, the
open-number answer, or a short output limit that cuts off chatty replies — and the report proposes the test.

Kevin, this bears directly on any design that puts LLM traders in a double auction: asking a model to act as a
seller and quote a price is the hardest form of the decision we tested, for every chat model. It is worth deciding
early whether LLM traders should choose among described offers rather than state prices freely.

**Models.** Two inexpensive open models (qwen-2.5-7b and mistral-nemo) were usable 96–100% of the time almost
everywhere. The reasoning model (gpt-5-nano) cost 20–130 times as much per decision and was never more usable than
qwen.

**Builds.** A correction first: the six WebAssembly builds do not contain the simulation. Each compiled module only
carries out moves that one shared JavaScript simulation hands it, so they are six copies of one implementation, not
six ports ([report #17](https://github.com/jlcatonjr/baseAgent/blob/main/Projects/LLMWorkflowReliabilityABM/17-wasm-substrates-host-side-models.md)).
The real cross-language evidence is the five native ports. On Sugarscape, where the ports demonstrably run the
same simulation, the five native ports and the JavaScript simulation agreed with each other. Whether running a model
natively or in WebAssembly makes a difference was never actually tested; report #17 sets out a plan to build
each language's models into WebAssembly properly. Elsewhere the comparison turned up real problems rather than
real effects. John, these matter for porting work:
- the DGA builds run four different simulations. A no-LLM check flagged this in September, traced to each
  port starting DGA with different default agent types, and we never fixed it before running the battery;
- the hosts offer the LLM decisions at very different rates;
- one host (julia-wasm) silently ignored a setting and sent the wrong prompt to 125 runs.

The julia-wasm bug is now fixed and those runs redone. The other two need port work, and the report sets out
the fixes (§5, §8).

We also reran every run that had failed or been measured under the wrong settings, about 1,800 in all; the
report lists them in Appendix A. No result moved by more than about 0.003. The broader lesson is that a multi-build
battery like this one is a strong test of whether ports are faithful, and that ports need an equivalence check
before differences between them are interpreted.

**What we cannot yet say: whether the decisions were good.** Everything above is about whether the answer was
usable. A model that always picks the first option would score perfectly on that measure. The battery's accuracy
field turned out not to measure decision quality: on Schelling it was a copy of the usability score, and elsewhere
it was empty. I have now built a proper accuracy measure into the battery's three host paths and the five native ports. It records
whether each valid answer was among the best choices, and compares that with what a random valid answer would
score. It is built and tested (report Appendix B), though what Schelling should be scored against is still open
(below). A small $0.01 pilot suggests it can separate models that look identical on usability: on Sugarscape,
in that one-seed pilot, mistral picked the best site well above chance and llama only slightly above. It still
needs a rerun of the battery to give real numbers, and that rerun should come after the port fixes.

Two questions before then:
- **Kevin:** ZI-C has no "best" price, so I score the auction against your TAKE strategy: when a profitable
  standing quote exists, does the trader take it? Is that the right benchmark, or would you rather score against
  something else, such as surplus captured?
- **Both:** the Schelling prompt asks the model for the most same-kind neighbours, while the rule stays when
  content and otherwise moves at random. Should the prompt state the rule, or should we score against what the
  prompt asks?

**Where to look.**
- [The report](https://github.com/jlcatonjr/baseAgent/blob/main/Projects/LLMWorkflowReliabilityABM/16-battery-significance-across-axes.md):
  the rerun record is in Appendix A.
- [The dashboard](https://github.com/jlcatonjr/baseAgent/blob/main/Projects/LLMWorkflowReliabilityABM/dashboard/battery-reliability-dashboard.html)
  has the full, corrected results. Download the file and open it in a browser; GitHub shows only the source.
  Its "accuracy" switch shows the new measure's views, which stay empty until the rerun.
- [The analysis script](https://github.com/jlcatonjr/baseAgent/blob/main/experiments/battery/battery_significance.py)
  reproduces every number in the report. The dashboard and the report are built from the same source mapping.

I would value your read, especially on the double-auction implications and on which of the fixes in §8 to do
first.

Best,
James
