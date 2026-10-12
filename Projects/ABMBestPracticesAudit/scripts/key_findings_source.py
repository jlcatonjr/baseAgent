"""Source of data/key-findings.json (python3 scripts/key_findings_source.py). The cross-target findings the report
leads with. Every number here is read from a probe output in data/probes/ or a findings row; edit here, not the JSON."""
import json, pathlib

K = []
def k(i, sev, title, targets, eids, status, finding, impact, rec, evidence, probe=None):
    K.append(dict(id=f"KF-{i:02d}", severity=sev, title=title, targets=targets, error_ids=eids, status=status,
                  finding=finding, impact=impact, recommendation=rec, evidence=evidence, probe=probe))

k(1, "high", "The framework's spatial capability grants more than its docstring says; the models inherit its unchecked move",
  ["architecture", "model-schelling", "model-sugarscape"], ["E-SPC-03", "E-AGT-01", "E-AGT-02"],
  "confirmed by probe; reproduced independently by the lead auditor",
  "In the core, `LocaleView.move_to` moves its agent to any cell: a far cell, an off-grid cell such as `(99, -3)` on a "
  "bounded 5×5 grid, even a string. `neighbours(radius=100)` on a view minted with radius 1 returns every agent on the "
  "grid; only `occupant()` checks reach. And `neighbours()` returns the other agents' objects, from which an agent can "
  "read their endowments, call their capabilities, move them and replace their endowment, through public attributes. "
  "The shipped models narrow most of this: Schelling wraps the view so that only integer counts leave it, and Sugarscape "
  "uses its own `SugarView`. Both still pass `move_to` through unchecked, so in the models the defect is the move.",
  "The docstring scopes the view to the agent's neighbourhood; the API grants the whole grid and other agents' "
  "authority. baseAgent states plain-agent POLA as discipline, not a runtime boundary, and the Python reference excludes "
  "the LLM tier, so this is an over-grant against the framework's own contract rather than a breach of a boundary. It "
  "matters because a new model built on `LocaleView` inherits it silently, and because the ports copy it (the Endo.js "
  "port has the same `move_to`; in the Rust port `Grid.occupant` returns only `{id, tag}`).",
  "Split the view into two minted capabilities, a perception view and a move-option view, each with its radius fixed at "
  "mint (Schelling needs a larger move radius than its observation radius, so one radius will not do); restrict "
  "`move_to` to the minted move options, and validate every cell in `Grid.place` and `Grid.move` (wrap on a torus, refuse "
  "off-grid); return read-only facets (`aid`, public kind) from `neighbours()`. Add the probes as regression tests.",
  [{"path": "baseagent/space.py", "lines": "95-112", "note": "neighbour_cells(radius) takes any radius; move_to has no reach check"},
   {"path": "baseagent/space.py", "lines": "36-48", "note": "place/move accept off-grid cells and do not wrap"},
   {"path": "models/schelling.py", "lines": "70-135", "note": "the wrapper returns counts only, but move_to passes through"},
   {"path": "models/sugarscape_agents.py", "lines": "151-152", "note": "SugarView.move_to is unchecked"}],
  "probes/architecture_space.py, probes/architecture_reach.py")

k(2, "high", "Schelling's LLM fallback is not the plain rule, and it pushes agents west",
  ["model-schelling"], ["E-RNG-04", "E-VER-05", "E-PAR-03"],
  "confirmed by probe; re-run by the lead auditor",
  "When the LLM fails, the agent falls back to a random choice among the first 8 empty cells in scan order, not among "
  "all empty cells as the plain rule does. With a backend that always fails, 99.3% of moves have a negative x step "
  "(45.8% under the plain rule), and final segregation differs from the plain run in 5 of 5 seeds (seed 1: 0.922 "
  "against 0.882). `llm_agents=0.5` also draws membership from the shared model stream.",
  "Any comparison of LLM-decided Schelling with the plain model is contaminated by a directional artefact in "
  "proportion to the fallback rate, and an all-fallback run looks like a plain baseline when it is not.",
  "Make the fallback the plain rule itself (all empty cells, the same draw), sample the options shown to the model at "
  "random rather than in scan order, expose the option cap as a parameter, and draw LLM membership from a dedicated "
  "substream.",
  [{"path": "models/schelling.py", "lines": "228-245", "note": "first-8 option cap and fallback over the shown options"},
   {"path": "models/schelling.py", "lines": "377-383", "note": "membership draw from the model stream"}],
  "probes/schelling_parity.py")

k(3, "high", "Sugarscape's bilateral trade overshoots and reverses until a hard-coded cap, lowering the population",
  ["model-sugarscape"], ["E-SCH-05", "E-PAR-03", "E-OUT-06", "E-DOC-02"],
  "confirmed by probe; re-run by the lead auditor; documented rule implemented as a counterfactual",
  "The docstring says a pair trades \"until the MRS cross\"; the loop stops only when the two reservations are exactly "
  "equal. With whole-unit sugar trades the pair overshoots, reverses (median 47 reversals) and stops at a 50-unit cap, "
  "which binds for 97% of trading pairs in the exchange-optimizer arm (4,068 pairs, 3 seeds × 30 ticks). Implementing "
  "the documented rule (stop when the reservations cross) gives a median of 2 units per pair, the cap never binds, and the "
  "exchange arm ends with populations of 170, 174 and 169 against the shipped 140, 144 and 137 (seeds 0–2, 60 ticks), "
  "the same at caps of 50 and 10,000. In the GA arm, final populations move by at most 4%, though prices shift more. "
  "The reported period price averages every unit traded, reversals included.",
  "The exchange arm's population and prices are artefacts of an accessory loop rule and an undocumented constant "
  "(Galán et al. 2009). The GA arm's population is close to robust, but its prices are not.",
  "Stop the exchange when the reservations cross, as documented; make any safety cap a named parameter that never binds "
  "in practice; compute the price from net exchange; re-run the two-good results, the GA arm's prices included.",
  [{"path": "models/sugarscape_agents.py", "lines": "919-1007", "note": "docstring vs loop; cap at :927"}],
  "probes/sugarscape_market_whipsaw.py, probes/sugarscape_crossing_stop.py")

k(4, "high", "Two of the Axtell project's scaling claims rest on unsuitable estimators; its main negative result holds but is stated without one",
  ["model-axtell-firms"], ["E-OUT-09", "E-OUT-10", "E-DOC-02", "E-VAL-03"],
  "confirmed by probe; revised after the adversarial review; the scientific reading is for the model's authors",
  "The project reports that the Python oracle does not reproduce the decline of growth-rate dispersion with firm size; "
  "its table of sizes 1 to 10 is reproduced exactly. The first draft of this audit set against it an unweighted log–log "
  "fit over groups with as few as 3 observations (8 of 8 seeds negative, median −0.20). That fit is biased: the log of a "
  "sample sd is biased low in small groups, and groups thin as size grows. Bias-robust fits on the same runs give a "
  "shallow slope whose sign depends on the estimator: per-seed medians of +0.03 weighted by n, +0.01 over groups with "
  "n ≥ 30 and −0.04 over log-size bins (8 seeds); pooled across seeds, +0.04, −0.10 and −0.05. All are shallower than "
  "the −0.15 to −0.2 the docs cite, so the project's negative result (no scaling of that strength) is broadly "
  "supported, though the sign itself is not established. What does not "
  "hold: the vendored `BASELINE_VALIDATION.md` concludes that dispersion \"consistently decreases\" (20 of 20 seeds) "
  "from the biased fit, and baseAgent's docs call the size distribution Zipfian on a \"constant ratio\" fingerprint "
  "whose cited ratios (0.38, 0.47, 0.63, 0.68) are not constant, and which would indicate a geometric tail if they were. "
  "The rank-size exponent is an OLS fit on log–log data with an SE that treats points as independent, and the doc's "
  "conclusion rests on observations pooled across firm-periods rather than seeds.",
  "Claims headed for an article rest on estimators that cannot support them, and the vendored validation document, read "
  "at face value, contradicts the project's own result.",
  "State the estimator, range, burn-in and seed spread wherever a scaling result is quoted; use weighted or binned fits "
  "with seed-level intervals for growth dispersion; fit the size tail by maximum likelihood and compare it with lognormal "
  "and exponential alternatives (Clauset et al. 2009); drop the \"constant ratio\" wording; ask the model's authors to "
  "reconcile `BASELINE_VALIDATION.md`. Whether the article may say \"power law\" is their call.",
  [{"path": "Projects/SpecificABMModelResearchProjects/AxtellFirmModel/STATUS.md", "lines": "44-45"},
   {"path": "Projects/SpecificABMModelResearchProjects/AxtellFirmModel/agent-docs/schuler-source/docs/BASELINE_VALIDATION.md", "lines": "87-96,127-135"},
   {"path": "Projects/SpecificABMModelResearchProjects/AxtellFirmModel/agent-docs/results/axtell-emergent-findings.md", "lines": "30-36"}],
  "probes/axtell_stopping.py, probes/axtell_scaling_robust.py")

k(5, "medium", "Mixed populations do not share random numbers with their plain baseline",
  ["architecture", "model-zi-traders", "model-cda", "model-axtell-firms", "model-schelling", "model-sugarscape"],
  ["E-RNG-04", "E-RNG-03"],
  "confirmed by probe in every model",
  "The parity firewall the docs describe holds: with a tier off, runs are byte-identical, in every model. But a "
  "fractional `llm_agents` draws each agent's membership from the model's shared stream, which also drives activation "
  "order, so even a share that selects no LLM agent changes the run: `llm_agents=1e-12` in ZI matches the plain run in "
  "0 of 10 seeds, as in the CDA (0 of 5 per cell) and Axtell (0.0001 changes the run). The minimal harness, which draws "
  "from its own substream, stays byte-identical in every model. Separately, `llm_agents=0.5` crashes Sugarscape on its "
  "first step with an `AttributeError`; its mixed-population test never steps the model.",
  "A mixed-population treatment cannot be compared with its plain baseline as a paired run (common random numbers), and "
  "the zero-effect sanity test fails, so a small effect is harder to see. The random path differs; the comparison is "
  "noisier, not biased. (The Schelling and Sugarscape rows under E-RNG-04 are high for other reasons: Schelling's "
  "directional fallback, KF-02, and Sugarscape's crash; this finding's own effect is medium.)",
  "Draw membership from `rng_substream((\"llm\", aid))`, as the harness does; give the scheduler its own substream; add a "
  "zero-effect toggle test to each model. Fix the Sugarscape crash and step the model in its mixed-population test.",
  [{"path": "models/zi_traders.py", "lines": "372-378"}, {"path": "models/axtell_firms.py", "lines": "478"},
   {"path": "models/sugarscape.py", "lines": "837"}, {"path": "baseagent/model.py", "lines": "85-87"}],
  "probes/zi_rng.py, probes/cda_determinism.py, probes/axtell_parity.py, probes/sugarscape_parity.py")

k(6, "medium", "The ZI market's period rules are not what its documentation says",
  ["model-zi-traders", "experiment1"], ["E-SCH-05", "E-SCH-07", "E-AGT-03", "E-DOC-03", "E-DOC-02"],
  "confirmed by probe; latent at the defaults",
  "`run_period` is documented to run \"until the market goes quiet\", but its quiescence test needs an empty book, "
  "which active extramarginal traders never leave: all 500 periods (20 seeds × 25) ran to the 200-tick cap, and 97.8% "
  "of submissions were ignored. A trader filled while standing in the book is settled only on its own next activation, "
  "and the next period resets surplus first, so a trade in a period's last tick loses the passive side's surplus: "
  "unsettled filled traders were 235 / 38 / 7 / 3 / 2 / 0 for caps of 5 / 10 / 20 / 50 / 100 / 200, and recorded "
  "efficiency fell below true efficiency (0.856 against 0.867 at a cap of 5). Departures from Gode and Sunder's design "
  "(one unit per trader, a single symmetric schedule, the tick and cap) are recorded nowhere.",
  "At the default cap there is no effect: no unsettled trader, and efficiency is flat at about 0.961 for caps of 20 "
  "and more. Anyone driving the market with a shorter period, as Experiment 1 does, inherits the defect unless they "
  "settle at period end. `models/zi_traders.py` is hash-pinned for Experiment 1, so a fix needs a harness re-pin.",
  "Settle both sides in `Market._execute`; make the stopping rule what it says (or document the cap as the rule); "
  "record the departures from Gode and Sunder in an ODD-style note. Schedule the change with the next harness re-pin "
  "(Jim and Kevin's decision).",
  [{"path": "models/zi_traders.py", "lines": "196-200", "note": "passive fill settled on next step"},
   {"path": "models/zi_traders.py", "lines": "422-443", "note": "run_period and the quiescence test"},
   {"path": "tests/test_harness_pin_guard.py", "lines": "10-24", "note": "the file is pinned"}],
  "probes/zi_period_termination.py, probes/zi_settlement.py")

k(7, "medium", "Experiment 1 is well designed and avoids the market's settlement defect; its stopping rule varies by cell, and it integrates with baseAgent partially",
  ["experiment1"], ["E-SCH-05", "E-DOC-02", "E-VER-03", "E-SWE-03", "E-PAR-01", "E-VAL-01", "E-LLM-06"],
  "confirmed by probe (420 recorded control runs reproduced exactly; control arms only, under the exposure rule)",
  "Experiment 1 passes the experiment-level checks and fails none. Its driver settles every open fill at period end, so "
  "KF-06's lost-surplus defect does not reach its results. Its stopping rule is not one rule: in the probe's 2,100 "
  "periods, 1,107 stopped at the 20-turn cap, 843 at capacity (the Q=5 cells) and 150 on quiescence (ZI-U, uncapped); "
  "and the comparators' order depends on the cap (ZIP beats ZI-C at 5 turns, 0.894 against 0.871; ZI-C wins at 10, 20 "
  "and 40). Unusable LLM replies can also trigger the quiescence stop early. How the cap interacts with the LLM "
  "treatment is untested. The details, and the integration gap, are under \"The ZI experiment and baseAgent\".",
  "The settlement defect does not reach the results. Whether the turn cap moves the LLM-versus-comparator contrast is "
  "open, and fixes to baseAgent's market do not reach the experiment.",
  "Document the driver's departures from `run_period` (the integration review of the same date counts seven), and say "
  "that one of them fixes the harness's settlement defect; report stops by kind and arm; add a turn-cap sensitivity check (a decision for Jim, John and Kevin, since the "
  "analysis is frozen); re-run `cda_parity_check` against v15; pin numpy and scipy; plan the move onto baseAgent's trace "
  "and check machinery after the study.",
  [{"path": "Projects/AgenticCapital/experiment1/sim/ac_sim.py", "lines": "681-726"},
   {"path": "experiments/harness/cda_parity_check.py", "lines": "57-59"}],
  "probes/exp1_settlement.py, probes/exp1_rng_llm.py")

k(8, "medium", "The CDA package: tie order changes realized gains, and one efficiency denominator is wrong",
  ["model-cda"], ["E-SCH-04", "E-OUT-06", "E-AGT-01", "E-DOC-02"],
  "confirmed by probe",
  "In the call market, tied quotes are broken by population order. Re-clearing the same books under population, "
  "reversed and random order gave ZI-C efficiency 0.407 / 0.394 / 0.400 (ZI-U with Q=5: 0.050 / −0.018 / 0.016), "
  "although the docstring says aggregates are unaffected. Efficiency at Q=5 divides by the uncapped maximum (0.663, "
  "against 0.752 on the Q-feasible maximum); Kevin's `eff_cap` was not ported. Under `kevin_cda` the prompt's "
  "\"ceiling\" is `v_max`, the top buyer's value. `STATUS.md` still lists the attribution fence as open although the "
  "code now pays the clearing owners.",
  "Realized surplus and the capped-capacity efficiency are not what the documentation says; whether `v_max` may be "
  "shown is a design question.",
  "Break ties with a dedicated random substream, port `eff_cap`, ask Kevin whether `v_max` is public in his design, "
  "and update `STATUS.md`.",
  [{"path": "models/cda/institutions.py", "lines": "14-70"}, {"path": "models/cda/model.py", "lines": "133"},
   {"path": "models/cda/information.py", "lines": "363"}],
  "probes/cda_accounting.py, probes/cda_information.py")

k(9, "medium", "The core's run loop and population management invite data errors",
  ["architecture"], ["E-OUT-05", "E-SCH-03", "E-SPC-01", "E-PAR-04", "E-NUM-05"],
  "confirmed by probe; the first reproduced independently",
  "`Model.run` records a tick-0 baseline on every call, so `run(5); run(5)` gives 12 observations for 10 ticks (the "
  "Endo.js port does the same). The core has no removal primitive, and an agent removed mid-tick was still stepped in "
  "14 of 20 seeds. `Grid.move` does not wrap on a torus, so two agents can share a cell. Traces record the seed but not "
  "the parameters, and write bare NaN although the schema says null; the schema also rejects the `metadata` block "
  "`models/cda` adds.",
  "Each is easy to trip in a new model, and none raises an error.",
  "Record the baseline once per model; add `Model.remove` with a defined rule for the current tick; wrap moves; add a "
  "`params` block to the trace schema and emit it; write null for NaN.",
  [{"path": "baseagent/model.py", "lines": "85-94"}, {"path": "baseagent/scheduler.py", "lines": "27-33"},
   {"path": "baseagent/space.py", "lines": "42-48"}, {"path": "baseagent/trace.py", "lines": "128-140"}],
  "probes/architecture_schedule.py, probes/architecture_trace.py")

k(10, "medium", "The LLM seam's accounting undercounts failures",
  ["architecture", "model-zi-traders"], ["E-VER-05", "E-LLM-03", "E-LLM-07", "E-LLM-01"],
  "confirmed by probe (stub backends only)",
  "A failing backend never uses up budget: with a budget of 3, all 10 calls reached it. With `clamp=True`, the reply "
  "\"Step 1: price 999\" was accepted as an LLM decision with value 1. Unparseable and out-of-range replies share one "
  "label, and the `Choice` result drops model and provider. `assert_llm_ran` does not fire at a fallback rate of "
  "0.9999.",
  "Spend can exceed the budget on a failing provider, and fallback rates can be understated. Experiment 1 has its own "
  "call record and labels, so this bears on the framework's other experiments.",
  "Charge budget per attempt; count a clamped reply as its own kind; separate the failure labels; carry model and "
  "provider on `Choice`; make the LLM-ran detector a threshold on the LLM share.",
  [{"path": "augment/manager.py"}, {"path": "augment/llm_choice.py"}, {"path": "models/zi_traders.py", "lines": "409-415"}],
  "probes/architecture_augment.py, probes/zi_llm.py")

k(11, "medium", "Statistics, sensitivity and verification practice lag the models",
  ["model-zi-traders", "model-axtell-firms", "model-schelling", "model-sugarscape", "architecture"],
  ["E-PAR-01", "E-OUT-03", "E-OUT-04", "E-VER-01", "E-VER-02", "E-VER-03"],
  "confirmed by reading the code, the tests and the workflows",
  "No model has a sensitivity analysis. `zi_traders.main()` reports one seed (0.952) where the 20-seed mean is 0.961; "
  "Axtell's findings report means without spread and no rule for the number of seeds. No CI workflow runs the Python "
  "tests (the workflows are the agentteams sync and the Lean gates); Kevin's parity smoke test runs only on opt-in. "
  "Schelling has no hand-computed test of its rules; Axtell's invariants are checked by no test although a doc says "
  "one exists.",
  "Defects like KF-02, KF-03 and KF-05 survive because nothing runs or asserts them; reported numbers carry no "
  "uncertainty.",
  "Run the suite in CI; add invariant and zero-effect-toggle tests; report seeds, spread and a replication rule with "
  "every number; add at least one-at-a-time sensitivity sweeps on each model's accessory constants.",
  [{"path": ".github/workflows", "note": "agentteams-sync.yml and lean-gates.yml only"}])

k(12, "low", "Documentation has drifted from the code in several places",
  ["architecture", "model-zi-traders", "model-sugarscape", "model-axtell-firms", "model-cda"], ["E-DOC-02"],
  "confirmed by reading",
  "`ports/README.md` and `viz/trace-schema.md` disagree with the port READMEs on build status; `zi_traders.py` says "
  "`rng_substream` hashes `(seed, aid)`, which it no longer does; the Sugarscape status document and DGA specification "
  "are stale; the Axtell docstring's tie-break rule does not match the code; a test count of 46 is quoted where the "
  "suite has about 2,400.",
  "Each misleads a re-implementer; together they show that docs are not checked against code.",
  "Fix each (listed in the target findings), and add the doc-vs-code checks the catalogue's E-DOC-02 describes to the "
  "review checklist of `@abm-methodology-expert`.",
  [{"path": "ports/README.md", "lines": "34-36"}, {"path": "models/zi_traders.py", "lines": "364-366"}])

SEV = {"high": 0, "medium": 1, "low": 2}
K.sort(key=lambda x: (SEV[x["severity"]], x["id"]))
out = pathlib.Path(__file__).resolve().parents[1] / "data" / "key-findings.json"
out.write_text(json.dumps(dict(schema="abm-audit-key-findings/v1", date="2026-10-12", findings=K), indent=1, ensure_ascii=False) + "\n")
print(len(K), "->", out)
