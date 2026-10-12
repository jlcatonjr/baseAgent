"""Source of data/error-catalogue.json (run: python3 scripts/catalogue_source.py). Edit here, not the JSON."""
import json, pathlib

L, P = "literature", "project"
A, M, X = "architecture", "model", "experiment"

CATS = [
    ("DOC", "Specification and documentation", "Is the model fully and truthfully described, so that it can be re-implemented and its assumptions read?"),
    ("SCH", "Scheduling and time", "Does the order and timing of agent activation do what the model's description says, without hidden order effects?"),
    ("RNG", "Randomness and reproducibility", "Can a run be reproduced exactly, and are stochastic comparisons drawn correctly?"),
    ("NUM", "Numerics", "Do floating-point, integer and rounding behaviour change results in ways nobody intended?"),
    ("SPC", "Space and topology", "Do boundaries, neighbourhoods and movement match the description and stay consistent?"),
    ("AGT", "Agent state, identity and interaction", "Do agents see only what they should, keep correct books, and keep stable identities?"),
    ("OUT", "Data collection and output analysis", "Is the right thing measured at the right time, with enough runs and honest uncertainty?"),
    ("PAR", "Parameters and sensitivity", "Are parameters exposed, justified, recorded per run, and explored?"),
    ("VER", "Verification", "Does the code implement the conceptual model? (building the model right)"),
    ("VAL", "Validation and claims", "Does the model represent its target well enough for its purpose, and are claims scoped to the evidence? (building the right model)"),
    ("SWE", "Software engineering and porting", "Is the code structured so that errors are hard to make and easy to find, across languages?"),
    ("LLM", "LLM-augmented agents", "Errors specific to agents whose decisions come from a language model (project-derived; the literature is young)."),
]

E = []
def e(i, cat, title, desc, detect, kind, applies, sev, sources, cls=L):
    E.append(dict(id=f"E-{cat}-{i:02d}", category=cat, title=title, description=desc, detection=detect,
                  test_kind=kind, applies_to=applies, severity_default=sev, sources=sources, source_class=cls))

# --- DOC
e(1,"DOC","No structured model description","The model has no ODD (or equivalent) description, so purpose, entities, process overview, scheduling, initialization and submodels cannot be read without the code.","Look for an ODD/ODD+D or equivalent document per model.","documentary",[M,X],"medium",["Grimm2006ODD","Grimm2010ODD","Grimm2020ODD","Muller2013ODDD"])
e(2,"DOC","Documentation-code drift","Comments, docstrings or reports describe behaviour the code does not implement (a stopping rule, a seeding scheme, a matching rule).","Compare each behavioural claim in docstrings and docs with the code and with a run.","static+dynamic",[A,M,X],"medium",["Galan2009Errors","Grimm2014TRACE"])
e(3,"DOC","Undocumented departures from the source model","A reimplementation changes the original model (units per trader, update order, termination) without recording each change.","List every difference from the cited source; check each is recorded.","documentary",[M,X],"high",["WilenskyRand2007Match","EdmondsHales2003"])
e(4,"DOC","Purpose and target patterns not stated","The model does not state what question it answers or which patterns it must reproduce, so validation has no target.","Look for a purpose statement and named target patterns.","documentary",[M,X],"medium",["Grimm2005POM","RailsbackGrimm2019"])
e(5,"DOC","Accessory assumptions not separated from core assumptions","Assumptions made only to get the code to run (tie-breaks, caps, defaults) are not distinguished from the theory, so artefacts are read as results.","Inventory implementation choices not in the conceptual model; check each is labelled and tested.","static",[A,M],"medium",["Galan2009Errors"])
e(6,"DOC","No record of model development and testing","There is no TRACE-style record of what was tested, how, and with what result.","Look for a test/verification record tied to the model.","documentary",[M,X],"low",["Grimm2014TRACE"])

# --- SCH
e(1,"SCH","Fixed activation order","Agents are always activated in the same order, so early movers gain a systematic advantage that looks like a result.","Read the scheduler; run with shuffled vs fixed order and compare outcomes.","static+dynamic",[A,M],"high",["HubermanGlance1993","CaronLormier2008Updating"])
e(2,"SCH","Sequential update presented as synchronous","A 'simultaneous' update writes state in place, so later agents see earlier agents' same-tick changes.","Check that synchronous schedulers stage then commit, and that model step() writes only staged state.","static+dynamic",[A,M],"high",["HubermanGlance1993","CaronLormier2008Updating"])
e(3,"SCH","Population mutated during iteration","Births or deaths during a tick change the list being iterated: dead agents still act ('zombies') or newborns act in their birth tick inconsistently.","Remove an agent mid-tick and check it is not stepped again; check newborn activation rule is defined.","dynamic",[A,M],"high",["Galan2009Errors"])
e(4,"SCH","Order-dependent conflict resolution undocumented","When two agents claim the same cell, partner or unit, the winner is decided by activation order without the rule being stated.","Find contested resources; check the tie rule is explicit.","static",[M],"medium",["Galan2009Errors"])
e(5,"SCH","Arbitrary stopping rule","A run or period ends at a cap or heuristic that is not justified and changes the outcome.","Vary the cap; check the outcome is insensitive or the cap is a stated parameter.","dynamic",[M,X],"medium",["Lee2015Output"])
e(6,"SCH","Time-step and event semantics unclear","What one tick means (one action per agent, one random agent, one period) is not stated, so rates cannot be compared with the source.","Check the time base is defined and matches the source model.","documentary",[M,X],"medium",["Grimm2020ODD"])
e(7,"SCH","Deferred effects lost at boundaries","An effect recorded in one tick is applied only on the agent's next activation, and is lost if the period or run ends first.","Search for state applied lazily on next step; end a period right after the triggering event.","dynamic",[A,M],"high",["Galan2009Errors"])

# --- RNG
e(1,"RNG","Seed not recorded or not controllable","A run cannot be repeated because the seed is not set, not recorded, or comes from the clock.","Run twice with the same seed; compare outputs bit for bit; check the seed is in the output.","dynamic",[A,M,X],"high",["EdmondsHales2003","Galan2009Errors"])
e(2,"RNG","Process-dependent nondeterminism","Results depend on hash randomization, iteration over unordered containers, or object addresses (id()), so the same seed gives different runs in different processes.","Run the same seed under different PYTHONHASHSEED values; grep for id()-keyed or set-ordered iteration that feeds decisions.","dynamic",[A,M,X],"high",["Galan2009Errors"])
e(3,"RNG","Shared stream couples unrelated draws","One RNG stream serves the scheduler and the agents, so adding an agent or a draw shifts every later draw; treatments cannot share random numbers.","Check per-agent / per-purpose substreams exist and are used.","static",[A,M],"medium",["LEcuyer2017Parallel"])
e(4,"RNG","Treatment switch consumes random draws","Turning a feature on or off changes the number of draws from a shared stream, so the treatment effect is confounded with a different random path.","Toggle the feature with zero effect size; check the baseline output is byte-identical.","dynamic",[M,X],"high",["LEcuyer2017Parallel"],L)
e(5,"RNG","Weak or ill-suited generator; correlated streams","A low-quality generator, or substreams seeded in a way that may correlate them, biases results; generators differ across language ports.","Name the generator and how substreams are derived; check ports' claims of identity.","static",[A],"low",["LEcuyer2017Parallel","MatsumotoNishimura1998"])
e(6,"RNG","Cross-language identity claimed without matched generators","Ports are said to reproduce each other although they use different generators or float semantics.","Check what each port's parity test actually compares.","static",[A],"medium",["Axtell1996Docking","WilenskyRand2007Match"])

# --- NUM
e(1,"NUM","Exact comparison of floating-point values","Equality or threshold tests on floats flip on rounding noise ('the ghost in the model').","Grep float == / thresholds on accumulated values.","static",[A,M],"medium",["Polhill2005Ghost"])
e(2,"NUM","Order-dependent accumulation","Sums of many floats depend on summation order, which depends on activation order.","Check aggregates over shuffled agents for order sensitivity.","static",[M],"low",["Polhill2005Ghost"])
e(3,"NUM","Integer truncation or rounding artefacts","Integer division, truncation or a rounding convention changes behaviour (e.g. prices, shares, energy).","Inspect integer arithmetic in agent rules.","static",[M],"medium",["Polhill2005Ghost"])
e(4,"NUM","Lossy output before analysis","Values are rounded or truncated when written, and the analysis reads the rounded values.","Find rounding in writers; check analysis inputs.","static",[A,X],"low",["Polhill2005Ghost"])
e(5,"NUM","Silent NaN or division by zero","An empty denominator yields NaN or 0 silently and flows into aggregates.","Search ratio metrics for zero-denominator handling.","static",[A,M,X],"medium",["Galan2009Errors"])

# --- SPC
e(1,"SPC","Boundary condition undocumented or inconsistent","Torus vs bounded edges change dynamics; the choice is not stated or differs from the source.","Check the boundary setting per model against its source.","static",[A,M],"medium",["Galan2009Errors","Grimm2020ODD"])
e(2,"SPC","Neighbourhood definition mismatch","Moore vs von Neumann, radius, or self-inclusion differ from the source model.","Compare neighbourhood code with the source description.","static",[A,M],"medium",["WilenskyRand2007Match"])
e(3,"SPC","Unvalidated movement","An agent can move to an arbitrary, out-of-range or occupied cell, or 'teleport' past its vision.","Call the move API with a far or off-grid cell and see if it is refused.","dynamic",[A,M],"high",["Galan2009Errors"])
e(4,"SPC","Stale spatial index","The occupancy map and agents' positions disagree after moves, deaths or id reuse.","Check index updates on every move/remove; test after deaths.","dynamic",[A,M],"medium",["Galan2009Errors"])

# --- AGT
e(1,"AGT","Information-set violation (omniscient agents)","Agents read state their real-world counterparts could not observe (others' private values, the whole grid, the model).","List everything an agent can reach; compare with the stated information set.","static+dynamic",[A,M,X],"high",["Galan2009Errors","Tesfatsion2006"])
e(2,"AGT","Reference leakage between agents","A view hands out other agents' objects, through which their private state or capabilities are reachable.","Follow every object a capability returns; check what is reachable from it.","dynamic",[A,M],"high",["Galan2009Errors"],L)
e(3,"AGT","Conservation and accounting errors","Resources or money are created or destroyed by the bookkeeping, or a settlement is skipped.","Assert conservation per tick; reconcile per-agent books with the transaction log.","dynamic",[M,X],"high",["Galan2009Errors","Sargent2013VV"])
e(4,"AGT","Identity reuse or misattribution","Outcomes are keyed by a reusable identifier (memory address, list index) and attributed to the wrong agent after deaths.","Find keys used for outcomes; check they are unique and never recycled.","static",[A,M],"medium",["Galan2009Errors"])
e(5,"AGT","Unintended aliasing of shared mutable state","Agents share a mutable object (a default list, a shared dict) by accident.","Grep mutable defaults and shared containers.","static",[A,M],"medium",["Galan2009Errors"])
e(6,"AGT","Heterogeneity mis-specified","Agents are made identical (or differently heterogeneous) from the source model, changing aggregate results.","Compare initial distributions with the source.","static",[M],"medium",["WilenskyRand2007Match"])

# --- OUT
e(1,"OUT","Measurement at the wrong point in the schedule","Metrics are recorded before or after the update the analysis assumes, or mid-update.","Check where collectors run relative to step().","static",[A,M],"medium",["Lee2015Output"])
e(2,"OUT","Transient (warm-up) not handled","Statistics include the initial transient when the claim is about long-run behaviour.","Check warm-up handling for steady-state claims.","static",[M,X],"medium",["Lee2015Output"])
e(3,"OUT","Single run or too few replications","Conclusions come from one seed or a number of runs not chosen for precision.","Count replications; look for a stated rule for how many.","documentary",[M,X],"high",["Lee2015Output","EdmondsHales2003"])
e(4,"OUT","Uncertainty not reported","Means are reported without dispersion or intervals across runs.","Look for variance/CI reporting.","documentary",[M,X],"medium",["Lee2015Output"])
e(5,"OUT","Duplicate or missing observations","The time series double-counts or skips ticks (e.g. a baseline recorded twice).","Run, then check series length equals ticks + 1 across repeated calls.","dynamic",[A,M],"medium",["Lee2015Output"])
e(6,"OUT","Moving or wrong denominator","A ratio metric (efficiency, share) uses a denominator that changes with the treatment or is computed on the wrong population.","Check every ratio's denominator definition.","static",[M,X],"high",["Lee2015Output"])
e(7,"OUT","Statistical significance driven by run count, or forking paths","With cheap runs, any difference becomes 'significant'; effect sizes and pre-registered tests are missing, or many analyses are tried and the best reported.","Check whether tests, effect sizes and the analysis path are fixed in advance, and whether multiple comparisons are corrected.","documentary",[X],"medium",["Lee2015Output"])
e(9,"OUT","Scaling law fitted by OLS on log-log or sparse groups","A power law, Zipf law or size-scaling exponent is read off an ordinary least-squares fit to log-log data, or to groups too sparse for their statistic (log of a sample sd is biased low in small groups), so the exponent or its sign is an artefact of the estimator.","Check how each scaling or distribution claim is estimated; refit with a method suited to it (maximum likelihood for tails; weighted or binned fits for group statistics).","static+dynamic",[M,X],"high",["Clauset2009PowerLaw"])
e(10,"OUT","Pseudo-replication","Observations that are not independent (agent-ticks, firm-periods or trades within one run) are pooled and treated as independent replicates, so precision is overstated.","Check the unit of replication behind every interval or test; it should be the run (seed) unless dependence is modelled.","static",[M,X],"high",["Hurlbert1984Pseudo","Lee2015Output"])
e(11,"OUT","Multimodal or path-dependent outcomes summarised by a mean","Runs end in qualitatively different states (lock-in, collapse, alternative equilibria), and a mean over runs describes none of them.","Inspect the across-run distribution of each reported outcome before summarising it.","dynamic",[M,X],"medium",["Lee2015Output"])
e(8,"OUT","Censored or failed runs silently dropped","Runs that crash, time out or are truncated are left out without being counted, biasing the sample.","Reconcile planned vs completed runs; check the exclusion rule.","static",[X],"high",["Lee2015Output"])

# --- PAR
e(1,"PAR","No sensitivity analysis","Results are reported at one parameter setting with no exploration of how they change.","Look for SA (OAT at minimum; global methods preferred).","documentary",[M,X],"high",["tenBroeke2016SA","Thiele2014Cookbook"])
e(2,"PAR","One-factor-at-a-time only","Only OAT sweeps are run, so interactions are missed.","Check SA design.","documentary",[M,X],"low",["tenBroeke2016SA"])
e(3,"PAR","Magic numbers in agent rules","Behaviour-relevant constants are hard-coded instead of named parameters.","Grep numeric literals in rules; check they are parameters with defaults.","static",[M],"medium",["Galan2009Errors","Thiele2014Cookbook"])
e(4,"PAR","Parameters not recorded per run","The output does not carry the full parameter set and code version that produced it.","Check run outputs / manifests for parameters, seed and commit.","static",[A,M,X],"high",["Grimm2014TRACE","EdmondsHales2003"])
e(5,"PAR","Parameter values unjustified","Values are neither calibrated, taken from the source, nor argued.","Check each parameter has a stated basis.","documentary",[M,X],"medium",["Thiele2014Cookbook","RailsbackGrimm2019"])

# --- VER
e(1,"VER","No unit tests of agent rules","Individual behaviours are not tested against hand-computed cases.","Look for rule-level tests.","static",[A,M],"high",["Sargent2013VV","RailsbackGrimm2019"])
e(2,"VER","No invariant checks","Invariants (conservation, no-loss, occupancy, bounds) are not asserted in tests or at runtime.","Look for invariant assertions.","static",[A,M,X],"high",["Sargent2013VV"])
e(3,"VER","No docking or independent replication","The model is not compared with an independent implementation or the original.","Look for docking tests and the equivalence standard they use.","static",[M,X],"medium",["Axtell1996Docking","WilenskyRand2007Match","EdmondsHales2003"])
e(4,"VER","Smoke tests only","Tests check that code runs, not that it produces known results.","Read the tests' assertions.","static",[A,M],"medium",["Sargent2013VV"])
e(5,"VER","Silent fallback hides failure","An error path substitutes default behaviour without being counted, so a broken component looks like a working one.","Find fallbacks; check each is counted and reported.","static+dynamic",[A,M,X],"high",["Sargent2013VV"],L)

# --- VAL
e(1,"VAL","No comparison with empirical data or stylized facts","The model is never confronted with the patterns of its target.","Look for validation against data or named stylized facts.","documentary",[M,X],"medium",["Windrum2007Validation","Grimm2005POM"])
e(2,"VAL","Circular validation","The model is validated on the data used to calibrate it.","Check calibration and validation data are distinct.","documentary",[X],"medium",["Windrum2007Validation"])
e(3,"VAL","Over-generalized claims","Claims exceed the parameter range, population or institution studied; equifinality ignored.","Compare claims with the tested range.","documentary",[M,X],"medium",["Grimm2005POM","Windrum2007Validation"])
e(4,"VAL","Replication standard unstated","'Reproduces X' is claimed without saying whether identity, distributional equivalence or relational alignment is meant.","Check each replication claim names its standard.","documentary",[M,X],"medium",["Axtell1996Docking","WilenskyRand2007Match"])

# --- SWE
e(1,"SWE","Model logic entangled with I/O or visualization","Rules and display or file output are mixed, so headless runs differ or cannot run.","Check models run headless with identical results.","static",[A,M],"low",["RailsbackGrimm2019"])
e(2,"SWE","Framework semantics ignored when porting","A port silently changes scheduling, RNG, numeric or container semantics of the source framework.","Check each port's documented semantic differences.","static",[A],"medium",["WilenskyRand2007Match","Datseris2022AgentsJL"])
e(3,"SWE","Environment not pinned","Language, library or toolchain versions that affect results are not recorded.","Check lock files / manifests.","static",[A,X],"medium",["EdmondsHales2003"])
e(4,"SWE","Mutable module-level state","Globals or class-level mutable state leak between runs in one process.","Run two models in one process; compare with fresh-process runs.","dynamic",[A,M],"medium",["Galan2009Errors"])
e(5,"SWE","Monkey-patching or path hacks alter what is run","sys.path insertion or patched modules make the code that runs differ from the code reviewed.","Grep sys.path manipulation and runtime patching.","static",[A,M,X],"low",["RailsbackGrimm2019"],L)

# --- LLM (project-derived)
PD = ["project: Projects/AgenticCapital/experiment1 (red-team rounds 1-7)", "project: .claude/skills/failure-data-exploration/references/failure-taxonomy.md"]
e(1,"LLM","Uncontrolled model nondeterminism","Temperature, seed, model snapshot or served provider are not fixed and recorded per call.","Check per-call records for model id, snapshot, provider, sampling parameters.","static",[A,X],"high",PD,P)
e(2,"LLM","Prompt leaks the information set","The prompt carries information the agent should not have (others' values, the equilibrium).","Render prompts; diff against the agent's information set.","static+dynamic",[A,M,X],"high",PD,P)
e(3,"LLM","Fallback decisions counted as LLM decisions","When the model fails, a default (e.g. the ZI price) is used and the trade is still attributed to the LLM.","Check decided_by labels and fallback-rate reporting.","static",[A,M,X],"high",PD,P)
e(4,"LLM","Model or provider confounded with time","Models are run in different time windows, so outages and drift look like model effects.","Check run scheduling (interleaving / blocking) and stratified analysis.","documentary",[X],"medium",PD,P)
e(5,"LLM","Training-data contamination of a classic design","The model may know the published experiment and its equilibrium, so behaviour reflects recall, not reasoning.","Check for disguised framing and a contamination probe.","documentary",[X],"medium",PD,P)
e(6,"LLM","Budget or rate-limit truncation biases the sample","Runs that hit cost caps or rate limits end early and are treated like completed runs.","Reconcile completion status with budget events.","static",[X],"high",PD,P)
e(7,"LLM","Unusable replies not separated from infrastructure failure","Parse failures, refusals and transport errors are pooled, so the cause of missing decisions is unknown.","Check failure labels distinguish the kinds.","static",[A,X],"medium",PD,P)

CAT_ORDER = [c for c, _, _ in CATS]
E.sort(key=lambda x: (CAT_ORDER.index(x["category"]), x["id"]))
doc = dict(schema="abm-error-catalogue/v1", version="1.1", date="2026-10-12", changes="1.1: added E-OUT-09, E-OUT-10 and E-OUT-11 and widened E-OUT-07 after the adversarial review of the audit report",
           description="Common errors in agent-based modelling that violate best practice, with how to detect each. Literature-grounded entries cite the project bibliography (references/bibliography.bib); LLM entries are project-derived.",
           categories=[dict(id=c, name=n, question=q) for c, n, q in CATS], errors=E)
out = pathlib.Path(__file__).resolve().parents[1] / "data" / "error-catalogue.json"
out.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
print(len(E), "errors ->", out)
