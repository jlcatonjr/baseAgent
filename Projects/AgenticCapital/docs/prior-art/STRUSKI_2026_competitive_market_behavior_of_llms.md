# Prior-art review: Struski, Swistak, Okulska, Biecek, "Competitive Market Behavior of LLMs"

**Reviewed 2026-09-17 for the Agentic Capital group (Kevin Vallier, James Caton, John Schuler).**
Read and written by Claude Fable 5.1 at Kevin's direction; pushed at his instruction. Register is
technical on purpose so that agent teams on either side can parse it.

- Paper: arXiv:2609.02580v1 [cs.MA], submitted 2 Sep 2026. https://arxiv.org/abs/2609.02580
- Authors: Pawel Struski, Jakub Swistak, Inez Okulska, Przemyslaw Biecek (University of Warsaw;
  Warsaw University of Technology; Centre for Credible AI; GRAPE). Notebook names in their repo
  indicate an AAAI-27 submission.
- Code: https://github.com/jswistak/competitive-market-simulation (MIT; reviewed at commit
  `af6f7925`, last push 2026-08-23).
- The PDF is NOT committed here. It is distributed under arXiv's non-exclusive license, which does
  not give third parties redistribution rights, and this repo stores no third-party PDFs. Fetch it
  from the link. SHA-256 of the copy reviewed: `b92657de9a957a06b3f17baf9370465408934a6ff2e5e6542b75177a0e8dbdb1`.
- Status under `STATUS.md` bibliography discipline: `@reference-manager`-pending. The secondary
  citations named in section 9 were NOT opened by this review and must be verified before any
  compiled deliverable.

## 0. Bottom line

1. They ran the fixed-roster, LLM-trader double auction (Smith 1962 design) and benchmarked it
   against humans. No model population converges; the larger models trade far too little.
2. They did not run, and do not discuss, entry, exit, rent, replication, or selection. They did
   not report a zero-intelligence comparison, although their repo ships ZI traders.
3. Read against ZI instead of against humans, their data say something sharper than their
   abstract: LLM traders price about as well as ZI-C or better, and trade much less. The large
   models realize roughly half to three quarters of the surplus that random constrained traders
   realize in the same institution.
4. Their agents see the full market history and their own history every tick. In our
   pre-registration's vocabulary that is a strategic tier, not the pre-strategic tier. Their
   result is therefore evidence for our H1 (divergence arrives with strategic position) and
   leaves our H0 (conformity at pre-strategic tiers) untested.
5. We are not scooped on the program's core (the entry and exit cells, the formal layer, the
   ZI-versus-LLM decomposition). The fixed-roster LLM cell is now prior art and should be framed
   as replication and calibration. The live risk is speed: their framework could add a ZI
   comparison or a follow-up quickly.

## 1. Their design

| Item | Value |
|---|---|
| Institution | Continuous double auction with a persistent book and an improvement rule: a quote is admitted only if it improves the standing bid or ask; a crossing quote executes at once at the standing (earlier) price; both parties leave the round; quotes owned by departing parties are cleared, third-party quotes persist |
| Population | 11 buyers, 11 sellers, fixed for the whole experiment; one unit per agent per round |
| Schedule | Reservation prices 0.75 to 3.25 in steps of 0.25, mirror-image supply and demand; p* = 2.00, q* = 6, maximum surplus 7.5 |
| Clock | 5 rounds; up to 300 ticks per round; one uniformly random not-yet-traded agent acts per tick |
| Information | Own reservation price, standing bid and ask, the full market history of posted, rejected and accepted quotes for the whole experiment, and the agent's own action history. Agents are not told p* |
| Objective | "Maximize profit." No guidance on the tradeoff between trading probability and margin. A pass (null price) is allowed |
| Enforcement | Prompt says never trade at a loss; the mechanism does not enforce it (violations are logged only) |
| Replication | 10 independent runs per condition, mechanism randomness unseeded |
| Output format | Structured output (price or null, plus a free-text reasoning field placed after the answer) |
| Tools | Available in the framework, disabled in every reported run |

### Models (the question Kevin asked)

Reported in the paper:

| Paper label | Model id | Settings |
|---|---|---|
| GPT Large | `gpt-5.4-2026-03-05` | temperature 1.0, completion cap 1,024 tokens, 3 retries, no reasoning-effort setting passed (provider default) |
| GPT Small | `gpt-5.4-mini-2026-03-17` | same |
| Gemini Large | `gemini-3.1-pro-preview` | same, plus `thinking_level="low"` and thoughts returned (the only model whose reasoning traces they could analyze) |

Configured in `configs/configs_final/` but not reported: `claude-sonnet-4-6`,
`claude-haiku-4-5-20251001`, `gemini-3-flash-preview`, and Smith designs 2 and 4a for all three
providers. A DeepSeek provider exists. All access is through each provider's native API via
LangChain; nothing runs through OpenRouter. None of their models overlaps our panel
(qwen3-30b-a3b, gpt-oss-20b, GPT-5.6 Luna).

## 2. Their results (their Table 1, per-round means over 10 runs; my five-round averages)

| Population | Trades per round (q* = 6) | Smith's alpha, % | Allocative efficiency |
|---|---|---|---|
| Smith 1962 humans | 5, 5, 5, 7, 6 | 11.8 falling to 3.5 | not reported |
| GPT Small | 5.5 rising to 6.2 (avg 5.78) | 27.6 falling to 11.7 (avg 16.7) | 0.79 rising to 0.91 (avg 0.87) |
| Gemini Large | 5.4, 4.6, 3.9, 3.3, 4.1 (avg 4.26) | 20.6 to 28.1, no trend (avg 24.0) | 0.83, 0.70, 0.66, 0.58, 0.72 (avg 0.70) |
| GPT Large | 2.2 to 3.8 (avg 3.02) | 15.6 to 22.1 (avg 19.0) | 0.36 to 0.67 (avg 0.53) |

Behavioral findings:

- **Penny-jumping.** Almost every quote improvement is the minimum 0.01. GPT Large waits for the
  spread to reach roughly zero before crossing; the clock often runs out first. Gemini Large
  crosses spreads near 0.50. GPT Small is in between.
- **Opening-offer anchoring.** The side that moves second anchors on the first quote. In GPT
  Large the second-moving side almost always opens exactly at its own reservation price, giving
  up all rent. In GPT Small the pattern partly reverses.
- **Role asymmetry under mirror-image schedules** (GPT Small): sellers post about three times as
  many quotes, nearly all 0.01 improvements; buyers post less and jump farther, and fill more.
- **Lexical analysis of Gemini reasoning traces:** crossing is associated with urgency and
  execution vocabulary, incrementing with strategy and optimization vocabulary. They label this
  suggestive only, correctly.
- **Smallest model converges most.** They decline to claim a scale effect.
- **Collusion caution.** Supracompetitive prices and penny undercutting are being read elsewhere
  as LLM collusion. They argue that inference presumes non-colluding LLM traders would reach the
  competitive equilibrium, which their data do not support.

## 3. What their repo contains that the paper does not report

- Gode-Sunder ZI-C and ZI-U traders (`src/market_simulation/agents/zi.py`), selectable per agent
  through `strategies:` lists, so mixed LLM and ZI populations are already expressible. A legacy
  `mixed_llm_zi_double_auction.yaml` exists but predates the current prompt schema.
- `notebooks/zi_validation.ipynb` with stored output from a ZI-C run dated 2026-04-20, on an
  older schedule (0.80 to 3.20, step 0.24) and an older run convention: mean efficiency 0.861,
  alpha 29.2%, 6.62 trades per round, mean price 1.993, flat across rounds, extramarginal trades
  in 94% of rounds.
- Six further auction mechanisms (first price, Vickrey, all-pay, English, Dutch, open outcry).
- An ablation (`configs/configs_non_reason/`): reasoning field off, plus one added sentence saying
  that trading exactly at the reservation price is acceptable. Not reported.
- Personas, summary-history mode, and tool-augmented agents, all off in the paper.

### Independent recompute of the ZI-C baseline under their exact design

`zi_c_recompute_struski_design.py` in this folder is written from the mechanism description, with
none of their code imported. 5,000 rounds, paper schedule, 300-tick cap:

| Quantity | ZI-C, my recompute | ZI-C, their stored notebook (older run) |
|---|---|---|
| Allocative efficiency | 0.930 (sd 0.061) | 0.861 |
| Trades per round | 6.57 (6: 46%, 7: 50%, 8: 4%) | 6.62 (6: 44%, 7: 50%, 8: 6%) |
| Mean price | 2.001 | 1.993 |
| Smith's alpha | 22.1% | 29.2% |

Quantity and price agree. Efficiency and alpha do not, and switching my run to their older
schedule does not close the gap (0.928), so the difference is in the mechanism or accounting of
their April run, not the schedule. **Unresolved; treat ZI-C efficiency in this institution as 0.86
to 0.93.** Running their current `zi_c_double_auction` config would settle it. I did not execute
their code.

Tick-cap sensitivity for ZI-C (my recompute): efficiency 0.77 at 50 ticks, 0.92 at 100, 0.93 at
150 and flat afterwards. The 300-tick cap never binds for ZI-C. It binds for GPT Large. The cap
is therefore a scarcity parameter that bites the patient strategy only.

## 4. Their result read against ZI instead of against humans

| Population | Trades | Alpha, % | Efficiency | Versus ZI-C |
|---|---|---|---|---|
| ZI-C | 6.6 | 22 to 29, flat | 0.86 to 0.93, flat | reference |
| GPT Small | 5.8 | 16.7, falling | 0.87, rising to 0.91 | prices better and improving; efficiency about equal |
| Gemini Large | 4.3 | 24.0 | 0.70 | prices about equal; efficiency well below |
| GPT Large | 3.0 | 19.0 | 0.53 | prices slightly better; efficiency far below |

Two things follow that the paper does not say.

1. ZI-C over-trades (extramarginal units clear, about 6.6 trades against q* = 6) and LLMs
   under-trade. The LLM failure is a quantity failure, not a price failure. Conditional on
   trading, LLM prices are at least as close to p* as random constrained quotes.
2. The institution alone delivers 0.86 to 0.93. Replacing random quotes with strategic LLM quotes
   lowers realized surplus for two of three populations. In Gode and Sunder's terms, cognition is
   subtracting from what the rules supply. That is the comparison our 2x2 is built around, and it
   is absent from their paper.

## 5. Methodology compared

| Dimension | Struski et al. | Agentic Capital (as ratified 2026-09-14, plus harness state) |
|---|---|---|
| Question | Do LLM traders reproduce human convergence in a CDA? "Market-institution alignment" | How much market rationality is supplied by the rules and how much by the agents; then what endogenous entry, exit and replication do to price formation (the TSE test) |
| Benchmark | Smith's 1962 human subjects and the CE prediction | ZI baseline, an informed control (ZIP, committed blind), and theorem-derived bounds. No human benchmark |
| Design | One institution, one schedule, three model populations, fixed roster | 2x2: agent type (ZI or LLM) by entry regime (fixed or endogenous), one switch at a time, off-state as the control arm of every on-state test |
| Theory | None beyond the CE prediction | Machine-checked layer (Lean, waves 1 to 5): carrying-capacity ceiling that binds any behavior including LLM (`carrying_capacity_CDA`), extinction bound, Alchian sandwich, attribution of profits to the clearing agent. Sole open theorem A2b |
| Scarcity | Tick cap only (300). Not trading costs nothing | Rent c, capacity Q, bankroll w0, spawn threshold sigma (moderate-scarcity constitution). Not trading costs rent |
| Population | Exogenous, 22 agents | Endogenous in the on-state; lineage carried in the agent record |
| Cognition tier | Full market and own history from tick one (memory, observation, repetition all on) | Decision-altitude ladder P0 to P7, capacities enabled one at a time |
| Agent action | Free-form price, or pass | Selection over tool-computed legal options ("math via tools"); admissibility enforced as an endowment rather than requested in a prompt |
| Scaffold control | None | Placebo harness: harness-on with the native rule is byte-identical to harness-off, so a later LLM swap isolates reasoning |
| Reliability | Not measured | Rule-following reliability screened before interpretation (Jim's reframe: only a reliable agent's deviation is a choice) |
| Failed calls | A failed or unparseable call returns "no announcement", which the market treats exactly like a deliberate pass; the tick is consumed. No failure, truncation, or pass rates are reported | S4 gates (RAN, MOVED, WHY); a failed call is never scored as a decision; budgets mandatory; truncation logged as failure |
| Pre-registration | None stated | H0, H1, H2 and a three-part collusion standard fixed before any live spend; amendment only before the affected cell's first run |
| Sampling | Temperature 1, 10 runs, unseeded mechanism, LLM seeds not passed | Seeds as power; frozen conditions; one manipulated variable per contrast |
| Substrate | LangGraph loop, agents are dicts in shared state | Object-capability harness: authority and information are endowments, unreachable by construction |
| Released | Code, configs, prompts; data in a supplement | Lean sources as artifact of record, harness, manifests |

Where they are ahead of us: they have results and a paper; a human benchmark; a working,
tested CDA with LLM and ZI agents in one loop; full prompts published; three frontier-provider
models. We have none of our LLM market cells run yet.

### Threats to their validity worth raising if we cite them

1. **Silent failure path.** In `graph/nodes/announce.py` any exception in the LLM call (including
   a structured-output parse failure) is caught and returned as `announcement_made: False`.
   Combined with a 1,024-token completion cap and no reasoning-effort setting on the OpenAI
   models, a truncated reasoning model would register as an agent that chose not to act. The
   paper's headline for the larger models is low trade volume. Whether any of that volume
   shortfall is plumbing is unknown; their logs (`last_error`, `logs/llm_calls_*.jsonl`) could
   answer it, and the paper does not report the rate. This is the same defect class our group
   has hit three times (a truncated call scored as a decision). Raise it as a question, not an
   accusation.
2. **The clock is doing work.** See the tick-cap table in section 3. They acknowledge that a
   longer horizon might raise volume and argue that speed is itself an outcome. Fair, but then
   the cap is a treatment variable and deserves a sweep.
3. **Growing context.** Full history means prompts lengthen across up to 1,500 ticks. Behavior
   late in a run is confounded with context length.
4. **One schedule, n = 10, temperature 1.** Round-to-round oscillations in alpha for two
   populations are within what ten noisy runs would produce.
5. **Non-enforcement of the no-loss constraint** means "LLM" and "ZI-C" arms would not face the
   same admissible set unless the mechanism enforces it for both.

## 6. Where their result lands in our pre-registration

- **H0 (conformity at pre-strategic tiers): untested by them.** Their agents have memory and
  observation of others from the first tick.
- **H1 (divergence appears with strategic position): supported in direction.** With full
  history, LLM traders depart from the ZI baseline, and the departure is in the direction of
  strategic margin protection.
- **P0 and P1 in `SE_TEST_MAP`:** their data split the two. On the price metric (P0, alpha
  against ZI) LLMs conform or do better. On the welfare metric (P1, realized over feasible
  surplus) the large models fail badly. We should report both metrics separately and never
  collapse them into "converges" or "does not converge."
- **The three-part collusion standard survives contact and is shown to be necessary.**
  Penny-jumping satisfies criterion 1 (agents decline individually profitable trades) and looks
  like criterion 2 (a population-wide regularity). It fails criterion 3: wealth is below the ZI
  band, not above it. A two-criterion standard would have convicted an uncoordinated holdout as
  a cartel. Their paper is the false-positive case the third criterion exists to exclude, and
  their collusion caution is the citation for it.

## 7. Entry and exit: the hypothesis this paper hands us

Kevin's reading: entry and exit may be what pushes LLM markets to converge. Stated so that it
can fail:

**Incentive channel (within a lifetime).** In their market a trader who never trades earns zero
and loses nothing, so waiting for a better price is free until the clock ends. Under rent, every
round without a trade costs c and eventually the agent exits. The profit-versus-completion
tradeoff they document tilts toward completion. This needs only that the agent sees its bankroll.

**Selection channel (across lifetimes, Alchian).** Agents that complete trades earn and spawn;
agents that hold out starve. Composition shifts without any agent changing its mind. This needs
heritable variation in the disposition to cross. A population of identical copies of one model
with one prompt supplies almost none, apart from role and valuation (extramarginal types die
first, which prunes the schedule itself). Their own data show where heritable variation lives:
across model families (Gemini crosses at 0.50, GPT Large at about zero). A mixed-lineage
population is therefore the natural on-state design, which `SE_TEST_MAP` V2 already calls for.

**Selection here is frequency dependent.** Trades execute at the standing quote, so the patient
side captures more surplus per trade and the crossing side trades more often. Patience pays when
crossers are common and is self-defeating when everyone is patient. Expect a mixed population
rather than fixation on crossers. Rent lowers the payoff to patience and should shift the mix
toward crossing.

**Prediction.** Holding institution, schedule, models, prompts and tick budget fixed, switching
on rent, exit and spawning raises realized efficiency of LLM populations toward the ZI band and
lowers the share of rounds ending with untraded intramarginal units. The effect should be larger
for populations that were more patient in the off-state.

**What would count against it.** (a) Efficiency under the evolutionary layer no higher than the
fixed-roster arm at a matched tick budget. (b) Agents respond to rent by demanding larger
margins to cover it, volume falls further, and the population collapses below the ZI-tracked
band with no wealth premium. (c) Any gain appears only in the incentive channel (it shows up in
generation one and does not grow), in which case the finding is about cost incidence, not
selection. Separating (c) requires a rent-without-replacement arm.

Note what is and is not being claimed. Smith's humans converge with a fixed roster, so entry and
exit are not necessary for convergence in general. The claim is that where agents do not learn
across rounds the way humans do, selection can substitute for learning. That is Alchian 1950,
and our wave-3 results bound the population inside which it has to operate.

## 8. Scoop assessment

- **Core untouched.** No entry, exit, rent, replication, lineage, or selection anywhere in the
  paper or the repo. No formal theory. No ZI comparison in the paper. No capability ladder, no
  placebo or reliability controls, no pre-registration.
- **Pre-empted:** the claim "LLM traders in a Smith double auction do not converge like humans."
  That claim was already in the literature before them (they cite an earlier replication and two
  experimental-finance studies). Our fixed-roster LLM cell should be written as replication plus
  decomposition, never as a first.
- **Exposure.** Their framework already mixes ZI and LLM agents and already has unreported
  Anthropic and Gemini-flash runs. "LLM versus zero intelligence in a CDA" is one notebook away
  for them. Their "market-institution alignment" framing targets the same readers ours does.
- **What protects priority:** a dated public record of the entry and exit design before anyone
  publishes one. Options for Monday: a public pre-registration (OSF or arXiv) of the 2x2 with the
  section 7 hypothesis and its failure conditions; and running the off-state ZI-versus-LLM cell
  soon, since it is cheap and is the cell most exposed.

## 9. Proposed actions (for the Monday meeting)

1. **Calibration cell.** Reproduce their exact 11 by 11 Smith design inside baseAgent with
   free-form quoting and one of their models or Luna, and check that penny-jumping and their
   efficiency numbers appear. A published external number to audit our plumbing against is worth
   having before any novel cell runs.
2. **Seam contrast.** Same market, "math via tools" selection seam against free-form quoting.
   If penny-jumping disappears when the agent selects from a computed legal menu, that is an
   institution-versus-agent result in its own right, and it tells us how much of their finding
   is the quoting interface.
3. **Add their two metrics split** (alpha against ZI; realized over feasible surplus) to the
   pre-registered estimands, plus a declared tick budget in the constitution.
4. **Report pass, failure and truncation rates per arm** in every market cell, as a standing rule.
5. **Decide on a public timestamp** for the on-state design.
6. **Citations to verify before use** (named in their references, not opened here): Jia and Yuan
   2024 (arXiv:2409.08357); del Rio-Chanona, Pangallo and Hommes 2025 (arXiv:2505.07457);
   Henning et al. 2025 (arXiv:2502.15800); Agrawal et al. 2025 (arXiv:2507.01413); Fish,
   Gonczarowski and Shorrer (arXiv:2404.00806); Shah et al. 2025 (arXiv:2507.09083); Wang, Xu
   and Zhang 2025 (SSRN 5417134); Gode and Sunder 1993; Smith 1962.
