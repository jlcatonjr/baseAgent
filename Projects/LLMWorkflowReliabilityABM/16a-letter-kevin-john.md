Kevin and John,

The LLM reliability battery has finished, and I have written up what it shows in report #16
(`Projects/LLMWorkflowReliabilityABM/16-battery-significance-across-axes.md`). Here is the short version.

**What we ran.** Four agent-based models — Schelling segregation, a zero-intelligence double auction, a
resource-gathering model (DGA) and Sugarscape — each handing one agent decision to an LLM. Each decision was
asked two ways: a bare "pick an option number" prompt, and the informed prompt the Python reference models
actually use. Five models, eleven builds of each simulation (six languages, native and WebAssembly), 25 seeds
each: 11,000 runs and 4.4 million LLM decisions, for roughly $200. The measure is whether the LLM's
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

**Builds.** Where the eleven builds demonstrably run the same simulation (Sugarscape), the language and runtime made
no detectable difference. Elsewhere the comparison turned up real problems rather than real effects. John,
these matter for porting work:
- the DGA builds run four different simulations;
- the hosts offer the LLM decisions at very different rates;
- one host (julia-wasm) silently ignored a setting and sent the wrong prompt to 125 runs.

The julia-wasm bug is now fixed and those runs redone. The other two need port work, and the report sets out
the fixes (§5, §8).

We also reran every run that had failed or been measured under the wrong settings, about 1,800 in all; the
report lists them in Appendix A. No result moved by more than about 0.003. The broader lesson is that a multi-build
battery like this one is a strong test of whether ports are faithful, and that ports need an equivalence check
before differences between them are interpreted.

**Where to look.** The dashboard (`dashboard/battery-reliability-dashboard.html`) has the full, corrected
results. The analysis is reproducible from `experiments/battery/battery_significance.py`, and the dashboard and
the report are now built from the same source mapping.

I would value your read, especially on the double-auction implications and on which of the fixes in §8 to do
first.

Best,
James
