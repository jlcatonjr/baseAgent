"""Source of data/report-meta.json and the initial data/report-audit.json. Edit here, not the JSON."""
import json, pathlib
D = pathlib.Path(__file__).resolve().parents[1] / "data"

meta = dict(
 schema="abm-audit-report-meta/v1",
 title="baseAgent ABM Best-Practices Audit",
 subtitle="The framework, five models and the ZI experiment, tested against 71 common errors in agent-based modelling",
 date="12 October 2026 · catalogue v1.1 · repository main at 8dabd90",
 status="Status: audit complete and reviewed; no code was changed. Findings are proposals: fixes to `models/zi_traders.py` "
        "need a harness re-pin, and changes to Experiment 1's frozen analysis need Jim, John and Kevin.",
 target_short={"architecture": "Framework", "model-schelling": "Schelling", "model-sugarscape": "Sugarscape",
               "model-axtell-firms": "Axtell firms", "model-zi-traders": "ZI traders", "model-cda": "CDA",
               "experiment1": "Experiment 1"},
 executive_summary=[
  "We tested baseAgent against a catalogue of 71 errors that commonly break agent-based models, drawn from the "
  "methodological literature (Galán et al. 2009 on errors and artefacts; the ODD protocol; docking and replication; "
  "scheduling, floating-point, output and sensitivity analysis) plus seven LLM-specific errors from this project's own "
  "experiments. Seven targets were audited: the framework itself, the five Python models (Schelling, Sugarscape, "
  "Axtell's firms, ZI traders and Kevin's CDA package) and AgenticCapital Experiment 1, the ZI-versus-LLM traders "
  "experiment. Every target has a verdict for every error, with code references, the output of one of 42 probe "
  "scripts that ran the code, or both.",
  "Experiment 1's design holds up: its run counts, frozen analysis, intervals, interleaving and call records pass, "
  "and it avoids the one accounting defect in the market it drives. Conservation invariants held in every probe "
  "(sugar, goods, firm membership and the order book), and every model is deterministic for a given seed across "
  "processes.",
  "The problems cluster in six places. (1) The framework's spatial capability hands out more authority than it "
  "claims: an agent can move anywhere, see the whole grid, and reach other agents' capabilities through public calls "
  "(KF-01). (2) Two models carry accessory assumptions that change their results: Schelling's LLM fallback pushes "
  "agents west, and Sugarscape's trade loop overshoots and reverses to a hard-coded cap, lowering the population against "
  "the documented rule (KF-02, KF-03). (3) Two of the Axtell project's scaling claims rest on estimators that cannot "
  "support them, though its main negative result holds (KF-04). "
  "(4) A fractional LLM share that selects no LLM agent still changes the model's run, so mixed populations cannot "
  "share random numbers with their plain baseline (KF-05). (5) Experiment 1's stopping rule varies by cell, and the "
  "turn cap reorders the comparators; its interaction with the LLM treatment is untested (KF-07). (6) No CI job runs "
  "the Python tests, and no model has a sensitivity analysis (KF-11).",
  "The remaining key findings are medium or low: the ZI market's period rules (KF-06), the CDA package "
  "(KF-08), the core's run loop (KF-09), the LLM seam's accounting (KF-10) and documentation drift (KF-12). The review "
  "of this report changed two findings materially; see \"Audit of this report\".",
 ],
 zi_experiment=[
  "Experiment 1 drives `models/zi_traders.py`'s market, unmodified, through its own period driver. That market has two "
  "defects (KF-06): its documented quiescence stop never fires, and a trader filled while standing is settled only on "
  "its next activation, so a trade in a period's last tick loses the passive side's surplus.",
  "**Do they reach the results?** The settlement defect does not. Experiment 1's driver books every open fill at period end: in 420 control runs "
  "the probe found no unsettled passive side and reproduced every recorded run exactly. Efficiency is computed from "
  "the trade log, so it would have been right either way. The stopping rule is inherited and varies by cell: in the "
  "probe's 2,100 control periods, 1,107 stopped at the 20-turn cap, 843 at capacity (the Q=5 cells) and 150 on "
  "quiescence (ZI-U, uncapped). In the LLM arm, unusable replies can trigger the quiescence stop early (at tick 8 in a "
  "scripted refuser run). The cap also reorders the comparators: ZIP beats ZI-C at 5 turns (0.894 against 0.871), and "
  "ZI-C wins at 10, 20 and 40 turns (0.918, 0.956, 0.964). Because the probes cover control arms only, whether the cap "
  "moves the LLM-versus-comparator contrast is untested.",
  "**Best practice.** The experiment passes 48 of the 64 checks that apply to it, partly meets 16 and fails none. Its partials are about documentation (the "
  "driver claims to reproduce `run_period` step for step, but it departs in three ways, one of them the fix above), "
  "the turn cap's sensitivity, numeric comparison with Gode and Sunder and with Smith (whose citations are still "
  "marked [verify]), unpinned numpy and scipy, and refusals for an exhausted balance being recorded as provider "
  "failures.",
  "**Integration with baseAgent is partial** (the integration review of the same date, in `Projects/AgenticCapital/integration/baseagent-integration-review-2026-10-12/`, gives the full account). The harness pin (`harness-a12-v5`, `281a8de`) matches main, with no "
  "change to the pinned code since. But the experiment uses baseAgent's `Model`, `Agent`, `Endowment` and "
  "`RandomActivation` only through `ZIMarketModel`, whose constructor it rebuilds and whose order book it writes "
  "directly. It does not use `models/cda`, the repository's port of Kevin's CDA, whose draw-level parity was last "
  "checked against v8, not v15. It runs its own trace, identity and checks instead of `baseagent/trace.py` and "
  "`baseagent/checks`, and it needs a nested clone of this repository. A fix to baseAgent's market would not reach the "
  "experiment, and the two stacks can drift. We recommend recording the driver's departures now and planning the "
  "move onto baseAgent's machinery after the study, under a harness re-pin.",
 ],
 architecture=[
  "The core is small and mostly sound in shape: the model owns the world, agents reach it through an endowment, "
  "randomness comes through per-agent substreams seeded from a stable string, and the scheduler is blind to "
  "capabilities. Of the 38 errors that apply at framework level, it passes 8, partly meets 23 and fails 7.",
  "Three of the seven fails are high-severity and sit in `baseagent/space.py` (KF-01); three medium fails are in the "
  "run loop, the scheduler and `Grid.move` (KF-09); one is documentation drift (KF-12). The partials are mostly "
  "about what the framework leaves to each model: there is no removal primitive, no parameter manifest in the trace, "
  "no invariant hook, no replication helper, and the scheduler shares the model stream (KF-05). The augmentation seam "
  "counts fallbacks, but undercounts failures and spend (KF-10). The language ports correctly disclaim cross-language "
  "bit identity, but two port documents disagree with the port READMEs on what was built (KF-12).",
 ],
 method=[
  "**Catalogue.** `data/error-catalogue.json` (v1.1) lists 71 errors in 12 categories, each with how to detect it, whether "
  "the test is static, dynamic or documentary, the targets it applies to, a default severity, and its sources. "
  "Sixty-four entries cite peer-reviewed or primary sources in `references/bibliography.bib`; every entry there was "
  "verified on 12 October 2026 against Crossref or the publisher's page. The seven LLM entries are derived from this "
  "project's own experiments and say so.",
  "**Protocol.** `AUDIT-PROTOCOL.md` fixes the rules: one verdict per error per target; evidence or nothing; probes "
  "for dynamic errors; no network, no LLM calls, no secrets; and Experiment 1's exposure rule (no pilot market "
  "outcomes were read). Five auditors (Claude subagents) covered the seven targets in parallel; the lead auditor "
  "formed hypotheses first, ran the first ZI probes, and independently reproduced the high-severity architecture, "
  "Schelling, Sugarscape and ZI probes before writing the key findings.",
  "**Verification.** `@technical-validator` checked every high-severity row and a set of medium rows against the cited "
  "lines and probe outputs; `@quality-auditor` and `@adversarial` reviewed the draft report. Their findings and the "
  "revisions they led to are listed under \"Audit of this report\".",
  "**Verdicts and severity** are defined under \"How to read the verdicts\", after the summary.",
 ],
 scale_intro="Each of the 7 targets gets one verdict for each of the 71 catalogue errors, with a severity for fails and "
             "partials. A verdict is a judgement against the catalogue, backed by code references or a probe; it is not "
             "a grade.",
 verdict_scale={
  "fail": "Checked: the error is present.",
  "partial": "Checked: the practice is followed in part, or followed with a stated gap, or there is a latent defect "
             "that the default settings avoid.",
  "pass": "Checked: the practice is followed. In a probe, this means no violation in the seeds and settings sampled, "
          "not a proof.",
  "not-tested": "The error applies to the target but could not be checked in this audit; the row says why.",
  "n/a": "The error cannot arise for this target (for example, no grid in a market model). Not applicable is not a "
         "pass.",
 },
 severity_scale={
  "high": "It can change a reported result or a security property.",
  "medium": "It can mislead a reader or a re-implementer, or it bites under plausible settings.",
  "low": "Hygiene: worth fixing, unlikely to change a result.",
 },
 limitations=[
  "Python reference only. The language ports were read for the claims they make, not run; their verdicts appear only "
  "where the Python finding applies to them by inspection.",
  "No LLM was called. LLM-tier findings use stub and scripted backends; they establish what the seam does with a reply, "
  "not how real models behave.",
  "The catalogue was extended during the review (v1.1: E-OUT-09 to E-OUT-11). Other known gaps not yet in it: "
  "finite-size (population-scale) dependence, and the audit's own probes as a target of E-SWE-05 (each monkeypatching "
  "probe carries a guard that it reproduces the unpatched model; the Experiment 1 and Sugarscape ones were checked).",
  "Comparisons with the source models (Schelling 1971, Epstein and Axtell 1996, Gode and Sunder 1993) were made only "
  "where the repository grounds the source's rules; elsewhere they are marked not tested. Statements in the ZI "
  "findings about Gode and Sunder's design were not checked against the paper in this session; the finding stands on "
  "the fact that no departure is recorded.",
  "Experiment 1 was probed with a local export of the pinned harness (`git archive` of `281a8de`), not a git checkout; "
  "14 of its 169 tests need a verified checkout and were not counted.",
  "Probes sample seeds and settings (typically 5 to 20 seeds); a pass means no violation in that sample, not a proof.",
  "Verdicts are an audit's judgement against a catalogue. The scientific questions raised (KF-04, the turn-cap "
  "sensitivity in KF-07, `v_max` in KF-08) belong to the models' and the experiment's owners.",
 ],
 files=[
  {"path": "data/error-catalogue.json", "what": "the 71-error catalogue, v1.1 (source: scripts/catalogue_source.py)"},
  {"path": "data/findings-<target>.json", "what": "one per target: 71 verdicts with evidence (7 files)"},
  {"path": "data/key-findings.json", "what": "the 12 key findings (source: scripts/key_findings_source.py)"},
  {"path": "data/probes/*.json", "what": "the output of each probe (42 files)"},
  {"path": "probes/*.py", "what": "the probe scripts; each runs from the repository root with python3"},
  {"path": "data/audit-summary.json", "what": "counts computed by the builder, with a hash of each input"},
  {"path": "data/report-meta.json, data/report-audit.json", "what": "this page's prose and the audit of the report"},
  {"path": "AUDIT-PROTOCOL.md", "what": "the rules every auditor followed"},
  {"path": "references/bibliography.bib", "what": "35 verified entries"},
  {"path": "tests/report_e2e.mjs", "what": "the end-to-end check of this page over HTTP (axe-core, keyboard, reflow); result in tests/e2e-report.json"},
 ],
)
(D / "report-meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False) + "\n")
audit_path = D / "report-audit.json"
if not audit_path.exists():
    audit_path.write_text(json.dumps(dict(schema="abm-audit-report-audit/v1", items=[
        dict(id="RA-00", by="—", finding="Draft built; review pending.", revision="—")]), indent=1) + "\n")
print("ok")
