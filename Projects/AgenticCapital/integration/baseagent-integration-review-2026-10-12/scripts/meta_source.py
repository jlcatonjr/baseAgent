"""Source of data/report-meta.json (the report's prose) and the initial data/report-audit.json. Edit here."""
import json
import pathlib

D = pathlib.Path(__file__).resolve().parents[1] / "data"

meta = dict(
    schema="integration-report-meta/v1",
    title="baseAgent in the ZI Experiment",
    subtitle="How far the baseAgent framework carries AgenticCapital's zero-intelligence work, and how other scholars "
             "can build on it",
    date="12 October 2026 · repository main at 8dabd90 · harness pin harness-a12-v5 (281a8de)",
    status="Status: reviewed. No code was changed. Recommendations that touch the pinned harness or the frozen analysis "
           "are for Jim, John and Kevin to decide.",
    summary=[
        "**What this report covers.** baseAgent is an agent-based modelling framework in which each agent is an ordinary "
        "object that can act only through the capabilities (handles) it is explicitly granted; a language model, when an "
        "agent has one, is one more granted capability. Experiment 1 is AgenticCapital's market experiment comparing "
        "zero-intelligence (ZI) traders with LLM traders in a continuous double auction. \"Integration\" here means which "
        "parts of baseAgent that experiment actually runs, and how directly. Two terms recur: the \u201charness\u201d is the pinned "
        "baseAgent code the experiment depends on (tag harness-a12-v5), and the \u201cproduction layer\u201d is Kevin Vallier's "
        "paid-run code (journal, cost caps, resume), which now lives in baseAgent's repository.",
        "**The short answer.** Experiment 1 acts through baseAgent: every trader is a baseAgent agent, every order goes "
        "through the trader's own handle on baseAgent's order book, every random draw a strategy makes comes from "
        "the trader's own baseAgent stream, and every model call is mediated by baseAgent's capability manager, all at a pinned commit and "
        "unmodified. The study's own code, written for Kevin's experiment, supplies the five trading strategies, the "
        "period rules, what each decision may read, the prompts, the event record and the analysis. Of the ${n_total} "
        "baseAgent components we examined, ${n_native} are used natively, ${n_adapted} through adaptations, ${n_parallel} "
        "are replaced by the study's own code, and ${n_unused} are not used.",
        "**What runs.** We traced Experiment 1's own driver at the pinned commit (one world, five periods; limits below). "
        "In two control runs, all ${t_submissions} orders went through traders' baseAgent handles, every one of the ${t_draws} "
        "random draws the strategies made came from the trader's own stream, and the activation order came from the "
        "model's stream through baseAgent's scheduler. In a run with a scripted model, all ${t_llm} model decisions passed "
        "through baseAgent's capability manager. baseAgent's run loop, its traders' `step()` rules and its trace format did "
        "not run, and the experiment's source never calls them (it names `run_period` only in docstrings).",
        "**Where it is thin, and why.** Four workarounds stand in for missing hooks (G-04). Decisions read market "
        "information from the model directly rather than through granted views (C-19). The model-access handles are "
        "held by the run's client rather than the traders. The study keeps its own record and code identity beside "
        "baseAgent's. Several of these are deliberate: they keep the pinned code unchanged, keep ZI behaviour out of the "
        "LLM treatment, or journal every call before it is sent; each row says so. Separately, most of what a scholar "
        "needs for a similar study sits outside baseAgent's stable API, and the paper does not yet name baseAgent.",
        "**What we recommend.** Now: name baseAgent in the paper and describe the integration at its true depth (a draft "
        "paragraph and claims to make and avoid are in \"For the paper\"), and document the pathway's two routes as a "
        "tutorial. After Experiment 1 closes: turn the workarounds into hooks, adopt the study's period rules as an opt-in "
        "driver, and re-sync the baseAgent-native CDA package with the published model, each verified by replaying the "
        "recorded runs. (Superseded on 2026-10-12: Jim, Kevin and John agreed that all changes are integrated before "
        "the final runs, decision D21; the integration plan, revision 2, sequences them.)",
    ],
    scale_intro="Each component gets one depth, judged by the reviewers from code, trace and documents. It describes how "
                "Experiment 1 uses that part of baseAgent, not how good the part is: a component can be unused because "
                "the design does not need it, and a thin integration can be a deliberate choice (marked in each row).",
    map_intro="Experiment 1's own code sits on top, Kevin's production layer below it, and baseAgent's layers below that. "
              "Each box is a component from the table that follows, labelled with its depth.",
    trace_intro="Function calls recorded with Python's profiler while Experiment 1's own driver ran against an offline "
                "copy of the pinned harness: two control runs (ZI-C and GD) and one run with the test suite's scripted "
                "model in place of an LLM (no network, no LLM, no pilot data), each 5 periods with 30 traders, in the "
                "symmetric world. The trace shows these paths exist and run; it does not cover every path (see Limits).",
    paths_intro="The same two decisions, step by step, with who owns each step and how often it ran in the trace. "
                "\"Experiment\" is Experiment 1's own code; \"baseAgent\" is the pinned framework; the production layer "
                "lives in baseAgent's repository but is Kevin's experiment code, outside baseAgent's stable API. Counts in the first "
                "path cover both control runs (ZI-C and GD), since the market steps are shared.",
    pathway_intro="What a scholar would do to build a study like Experiment 1 on baseAgent today: the API to use, "
                  "whether it is documented, what Experiment 1 did, and our advice. There are two routes, and the advice "
                  "assumes none of the framework changes in the next section has been made.",
    paper_intro="Claims the evidence supports, phrased for a methods section, and claims it does not.",
    paper_paragraph=(
        "**Software.** The simulation is built on baseAgent [citation], an agent-based modelling framework in which each "
        "agent is an ordinary object that can act only through the capabilities it is granted, at tag harness-a12-v5 "
        "(commit 281a8de). Each trader is a baseAgent agent whose authority to act consists of two capabilities: a handle "
        "on the continuous double auction's order book, bound to that trader, and a private random stream derived from the "
        "run's seed. The order book and its matching rule are baseAgent's, used unmodified; the files the simulation "
        "depends on (the framework modules, the frozen model-endpoint descriptions and the study's production code) are "
        "hashed into each run's provenance record. LLM traders reach their model through baseAgent's capability manager, "
        "on a handle granted for that trader and held by the run's client, which records every request before it is sent; "
        "each request is sealed, with its settings frozen per model, its provider pinned, and a manifest check before any "
        "request reaches a provider. Calls are mediated, not sandboxed: the model chooses from a computed menu and has no "
        "other access. The trading strategies, the period rules, the information each trader's decision uses, the prompts "
        "and the event record are code written for this study on these components. The code is available at [repository "
        "URL]; [Section x] describes how another study can reuse it."),
    method=[
        "**Static.** `scripts/import_graph.py` parses every Python file in the ZI work (Experiment 1's sim, analysis "
        "and spec scripts, the production layer, the harness folder, `models/cda` and `models/zi_traders.py`) and "
        "records each import of a baseAgent module and each attribute used on it. Output: `data/import-graph.json`.",
        "**Dynamic.** `probes/runtime_trace.py` builds an offline copy of Experiment 1 against the pinned harness (a "
        "`git archive` of 281a8de, the same method as the repository's own parity checks), runs the experiment's own "
        "driver under `sys.setprofile`, and records every function called in baseAgent, the production layer and the "
        "simulation. Output: `data/runtime-trace.json`.",
        "**Documentary.** Four read-only investigations covered the driver's mechanics, the LLM and capability seam, "
        "the CDA package, WASM worlds, ports and Lean alignment, and the documentation and plans a newcomer would meet. "
        "The lead reviewer checked the load-bearing lines against the files before using them.",
        "**Synthesis.** `scripts/data_source.py` holds the matrix, the decision paths, the pathway, the gaps and the "
        "paper claims; `scripts/build_report.py` renders this page from the JSON and refuses to build if a component "
        "lacks evidence or a reference does not resolve.",
    ],
    limitations=[
        "The trace covers one control world and one scripted LLM arm, at five periods; paid backends, the journal's "
        "resume path and the coordinator were not exercised.",
        "Coverage of the trace: one world (symmetric), no capacity cap (so the capacity stop did not run), two of the five "
        "strategies, prompt tier B, and a scripted model whose every reply was usable (so the no-quote, retry and failure "
        "paths did not run). Claims that something never runs rest on the import graph and the code, not on the trace.",
        "The evidence cites line numbers at main; the pinned framework files are byte-identical at main and at 281a8de "
        "(`git diff` over them is empty), and the experiment's own files are cited at main.",
        "No pilot or LLM market outcome was read (the exposure rule).",
        "Depth is a judgement on four depth levels plus Hosted, made from code, trace and documents; the evidence for each "
        "judgement is listed with it.",
        "The report describes integration, not correctness. The ABM best-practices audit of the same date covers "
        "correctness.",
    ],
    files=[
        {"path": "data/import-graph.json", "what": "static imports and attributes used (scripts/import_graph.py)"},
        {"path": "data/runtime-trace.json", "what": "functions executed per run (probes/runtime_trace.py)"},
        {"path": "data/integration-matrix.json", "what": "the 20 rows (19 baseAgent components and the hosted production layer), with depth, use and evidence"},
        {"path": "data/decision-paths.json", "what": "the two decisions, step by step"},
        {"path": "data/pathway.json", "what": "the 12-step pathway for scholars"},
        {"path": "data/gaps.json", "what": "gaps and recommendations"},
        {"path": "data/paper-claims.json", "what": "claims to make and to avoid"},
        {"path": "data/depth-scale.json, data/report-meta.json, data/report-audit.json", "what": "the scale, the prose and the review trail"},
        {"path": "tests/report_e2e.mjs", "what": "end-to-end check of this page over HTTP; results in tests/e2e-report.json"},
    ],
)
(D / "report-meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False) + "\n")
ra = D / "report-audit.json"
if not ra.exists():
    ra.write_text(json.dumps({"schema": "integration-report-audit/v1", "items": [
        {"id": "RA-00", "by": "-", "finding": "Draft built; review pending.", "revision": "-"}]}, indent=1) + "\n")
print("ok")
