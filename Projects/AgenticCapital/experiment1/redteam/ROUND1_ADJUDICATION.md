# Red-team round 1: adjudication

*2026-09-28. Two independent GPT-6 Pro reviews of spec Part A v1.2 (referred to below as review 1 and review 2),
received from Kevin. Both reached the same verdict: the scope and the five core cells are right, but the design
is not ready to run until failure handling, the decision rules, the prompts, and the two informed controls are
repaired. Every finding below was checked against the code or recomputed before it was accepted. No em dashes.*

## Verified directly

| Claim | Check | Result |
|---|---|---|
| ZIP: a filled standing counterparty keeps learning as if it could still trade (review 1, ZIP-1; review 2, Major 5) | Reran the reviewer's example with the pilot's own `respond` | Confirmed exactly: margin 0.4 becomes 0.3343075 when the flag says active, stays 0.4 when inactive |
| GD: the memory window drops the lead-up to the oldest remembered trade (both reviews, GD-1) | Ran the pilot's `window()` on two records per trade | Confirmed: keeps 9 of 10 records at five trades, 9 of 12 at six |
| GD: ignored quotes enter beliefs as rejections; each trade creates accepted records on both sides (both reviews, GD-2, GD-3) | Read the pilot's update branches | Confirmed |
| The prompts misdescribe order persistence (both reviews) | Read Jim's `Market`: a non-improving quote never stands; every trade clears both sides; a lower new quote does not cancel one's standing quote | Confirmed |
| The lopsided world's gains are all attainable on the grid (review 2, Major 6) | Constructed the matching: first ten sorted pairs, then value 40 with cost 32 at 35 and value 33 with cost 30 at 30 | Confirmed: 606 of 606; the spec's "at most 1 of 606" was a single-price bound, not a bound on the auction |
| Competitive price intervals are [59, 61], [55, 65], [32, 33] (both reviews) | Recomputed from the schedules | Confirmed; 60, 60, 32.5 are midpoints |
| Symmetric ZI-U efficiency rounds to 0.074, not 0.073 (review 2) | 30/408 = 0.07353 | Confirmed: a double-rounding error in the table |
| Pilot price means silently drop zero-trade runs (review 2, Blocking 2) | Read `nanmean` use in the pilots | Confirmed |
| Conservation was checked on reconstructed profits, not on the traders' own ledgers (both reviews) | Read the pilot checks | Confirmed |

## Dispositions

| # | Finding (source) | Disposition | What changed |
|---|---|---|---|
| 1 | Model-failure policy is undefined; the fallback to a random quote contaminates the market beyond what the 90% attribution rule can catch (both, blocking) | Accepted | A model-caused failure uses up that decision opportunity and submits nothing; no random substitution, no silent retry. Infrastructure failures resume the same run from its recorded prefix; every attempt is kept. The 90% attribution gate is withdrawn: with no substitution it is 100% by construction |
| 2 | Gates can hide negative results; a model that loses to the random traders has produced the "subtract" answer (both, blocking) | Accepted | Three categories kept apart: invalid execution (voids the market record), unsuccessful model operation (an outcome, reported), and failure to beat a benchmark (a finding). Screen exclusions reported; conclusions limited to the screened models |
| 3 | The hypotheses lack complete, interval-based decision rules (both, blocking) | Accepted | Each hypothesis now has a run-level estimand and a four-way classification (equivalent, materially higher, materially lower, unresolved); equivalence by the 90% interval inside the margin; zero-trade runs kept (efficiency and volume zero); H-PD, H-SD, H1 defined inferentially; H-SC exploratory; Holm across a declared confirmatory family; a variance-based sample-size rule fixed before any confirmatory effect is inspected |
| 4 | The equivalence margin of 0.05 is coarse near 95% efficiency (review 2) | Accepted as a problem; the choice goes to Kevin | The margin exceeds the gap between the random traders and GD in the symmetric world, so GD-level trading could count as conformity. Options set out for Kevin |
| 5 | ZIP and GD pilot code has defects and must be named precisely (both) | Accepted | New single simulation (`sim/ac_sim.py`): ZIP availability uses recorded fills; GD window fixed; GD beliefs use only messages that stood (taken ones accepted; displaced, cleared, expired ones rejected; acceptances and ignored quotes excluded); GD takes a sure profitable crossing before its random cold start. Renamed "ZIP, 1997 appendix-style updates adapted to the common grid and public feed" and "GD-derived discrete belief trader under the common clock". Seven unit tests. All controls rerun on a fresh seed block; ZIP retuned with the corrected code |
| 6 | ZIP learns from its unsnapped price (both) | Accepted as a declared choice | Latent-price learning is primary; learning from the posted grid price is run as a sensitivity arm |
| 7 | Do not assume GD is always the strongest control (review 1) | Accepted | The "why" gate uses, for each cell and measure, the best informed control in that cell |
| 8 | Outcome conformity is not policy conformity, and beating benchmarks is not "understanding" (both) | Accepted | The claim is now about outcomes; "understanding" is replaced by "outperforms the preregistered benchmarks"; policy measures are reported separately |
| 9 | Tier B is the book plus computed consequences, not the book alone (both) | Accepted | Renamed and described as such |
| 10 | Add a stateless take-profit control (both) | Accepted | Added and run: take a strictly profitable crossing, otherwise a random menu price |
| 11 | Report the institution interaction (LLM-C minus LLM-U) minus (ZI-C minus ZI-U) (both) | Accepted | Added as a registered contrast; no new cell |
| 12 | The prompts misstate persistence, omit the objective and the stopping rule, and lack unconstrained and capped templates (both) | Accepted | Templates rewritten: accurate order rules; "maximize your earnings"; conditional earnings are not expected earnings; at most 20 turns, no countdown, another turn not guaranteed; ownership of the standing quote shown in Tier B; unconstrained templates describe losses without telling the model to avoid them; capped templates state the cap |
| 13 | Report midpoint error and distance to the competitive interval; label capped-cell prices as uncapped references; check a finer grid before any strong price-discovery claim (both) | Accepted | Done in the measures and hypotheses |
| 14 | Horizon and memory differ across arms (both) | Accepted | Stopping reason, outstanding spread and remaining feasible gains recorded; first period and later periods reported separately; A3 corrected (the adaptive controls carry state) |
| 15 | Quote inadmissibility is not a loss; split discipline three ways; exact menu-conditional nulls (both) | Accepted | Raw inadmissible quotes, loss exposure (an inadmissible quote that stood), realized losses and their size; D1 against the exact menu distribution; by role and value group |
| 16 | The formal mapping overclaims (both) | Accepted | Certificates built from the actual bid and ask; ledgers reconciled; an applicability table separates universal checks from constrained-only certificates; institution checks added (execution at the standing price, strict improvement, book cleared, grid, roles); formal Q = 15 for uncapped cells; the draw-scheme claim narrowed to certifying realized rounds |
| 17 | Records must be an immutable event history (both) | Accepted | Quote ids, statuses and reasons, the two quote ids of every trade, ownership, full rendered prompts, model settings, all failed attempts, scheduler order rather than completion order; replay compares the full trace |
| 18 | Minor: +10 shift is not neutral for ZIP; temperature 1 is not thirty personalities; menu order; sparse-trade definitions; wealth is accounting only; budget units (both) | Accepted | Stated in the spec; a small reversed-menu diagnostic added |

Nothing was rejected.
