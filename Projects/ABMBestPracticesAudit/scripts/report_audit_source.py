"""Source of data/report-audit.json: the audit of the report and the revisions it led to. Edit here, not the JSON."""
import json, pathlib
I = []
def a(by, finding, revision):
    I.append(dict(id=f"RA-{len(I) + 1:02d}", by=by, finding=finding, revision=revision))

a("build_report.py (fail-closed validation)",
  "Two verdicts (Schelling and Sugarscape `E-PAR-02`) had no evidence attached.",
  "Both derive from the `E-PAR-01` row beside them; that evidence is now attached by reference and the rows say so.")
a("@technical-validator",
  "38 rows checked (every high-severity fail or partial plus 14 medium rows): all cited lines and probe numbers match. "
  "Four rows cited the wrong probe file for some figures.",
  "Sugarscape `E-SCH-01`, `E-RNG-04`, `E-DOC-02` and Experiment 1 `E-SCH-05` now also cite the probe the figures come from.")
a("@technical-validator",
  "ZI `E-DOC-02` quoted a seed-0 efficiency (0.9516, mean price 102.06) found in no probe output.",
  "Reproduced by re-running `run_simulation(0, 25)`; the evidence now records the command and result.")
a("@technical-validator",
  "Three rows lean on sources not on disk: Gode and Sunder's design (ZI `E-DOC-03`), Smith's oral auction (CDA `E-AGT-01`), "
  "Stanley et al.'s scaling band (Axtell `E-VAL-03`).",
  "Each row now says which statement is ungrounded and that its verdict rests on what is checkable; the limits section "
  "says the same of the ZI comparison.")
a("@technical-validator",
  "The claim that no pinned code changed since `281a8de` could not be checked by a read-only agent.",
  "Checked with `git diff --stat 281a8de..HEAD` over the pinned directories: 9 files, all evidence records under "
  "`experiments/harness/evidence/`; recorded on Experiment 1 `E-SWE-03`.")
a("@quality-auditor",
  "Wrong counts: 40 probe scripts (there are 37 plus two helpers); 47 of 68 checks for Experiment 1 (6 rows are n/a).",
  "Counts corrected; the builder now counts probe scripts and fails if any cited probe script or output is missing.")
a("@quality-auditor",
  "The ZI section and KF-07 called the quiescence stop dead and the cap identical across arms, contradicting the "
  "Experiment 1 findings row (unusable LLM replies can end a period early).",
  "Rewritten: the stopping rule varies by cell and arm (see RA-15).")
a("@quality-auditor",
  "Summary overclaimed (\"the plain models keep their books\"), promised four problem areas and listed five, opened with "
  "an empty intensifier, and left KF-06 to KF-12 unmentioned; KF-07 duplicated the ZI section; the architecture "
  "paragraph misattributed its fails; one \"not X but Y\" tic; two Schelling recommendations disagreed.",
  "Summary restructured into five numbered areas plus a pointer to the rest; KF-07 trimmed to a verdict and a pointer; "
  "fails attributed correctly; wording fixed.")
a("@ux-designer",
  "P1: verdict and severity definitions came after the matrix; the tiles and a \"Share of 68\" bar read as a score; the "
  "theme button's accessible name contradicted its visible label.",
  "A \"How to read the verdicts\" section now follows the summary, linked from the legend; a note says counts are not a "
  "score, a not-tested tile was added and the bar column renamed; the button's label is its name.")
a("@ux-designer",
  "P2/P3: matrix links all named \"Fail\"; hover-only observations; sticky column hiding focus; table semantics; dimmed "
  "cells still focusable; no empty state; no skip links; the e2e harness lacked axe-core, keyboard and reflow checks; "
  "run-in Limits heading; two near-identical dashes.",
  "All applied: named links, tbody per category with captions, scroll padding, filtered cells leave the tab order, a "
  "status count and empty state, skip links, axe-core (WCAG 2.2 AA), keyboard and 320/375/400px checks in "
  "`tests/report_e2e.mjs`. The two open questions (one tab stop with arrow keys; headings inside summary) were left as "
  "they are, for simplicity.")
a("@adversarial",
  "KF-04's alternative estimator (unweighted OLS on log sd, groups of n ≥ 3) is biased toward a negative slope where "
  "groups thin with size; the original authors' claim was treated unfairly.",
  "New probe `axtell_scaling_robust.py`: weighted, n ≥ 30 and log-binned fits give a shallow slope whose sign depends on "
  "the estimator (+0.04 to −0.10), so the project's negative result is broadly supported. KF-04 was rewritten around that result; the Axtell rows were revised. It went back to "
  "high on a different basis after `@abm-methodology-expert` assessed the new E-OUT-09: two scaling claims (the vendored "
  "\"consistently decreases\" and the Zipf wording) rest on estimators that cannot support them.")
a("@adversarial",
  "KF-04 called a draft article's claim \"a published research claim\" and could read as a challenge to Axtell (1999).",
  "Now \"the Axtell project's growth-scaling result\", about the project's replication.")
a("@adversarial",
  "KF-03's 10,000-cap arm does not test the documented stop rule, and \"any GA result\" was unsupported.",
  "New probe `sugarscape_crossing_stop.py` implements the documented rule: exchange-arm population 170/174/169 against the "
  "shipped 140/144/137, cap-independent; GA-arm population within 4%. KF-03 restated on that basis; the GA claim narrowed "
  "to prices.")
a("@adversarial",
  "KF-05 said the parity firewall \"leaks\" and the treatment is \"confounded\"; the documented promise (off-path "
  "byte-identical) holds, and a different random path adds noise, not bias.",
  "Retitled \"Mixed populations do not share random numbers with their plain baseline\"; the firewall's promise is "
  "stated as kept; the Sugarscape crash listed as its own bug.")
a("@adversarial",
  "KF-01 tested the raw `LocaleView`; Schelling wraps it (counts only) and Sugarscape uses `SugarView`; the proposed "
  "fixed-radius fix would break Schelling's larger move radius; the LLM tier is outside the Python reference's threat model.",
  "Confirmed by reading `models/schelling.py:70-135` and `models/sugarscape_agents.py:151`. KF-01 now scopes the models' "
  "exposure to the unchecked `move_to`, calls the core defect an over-grant against its own docstring, and recommends two "
  "minted capabilities (perception and move options).")
a("@adversarial",
  "\"Do they reach the results? No\" holds for the settlement defect only: stops are by cap in 1,107 of 2,100 periods, "
  "by capacity in 843 and by quiescence in 150, and the cap reorders the comparators (ZIP over ZI-C at 5 turns).",
  "The ZI section and KF-07 now say exactly that, and that the cap's interaction with the LLM treatment is untested.")
a("@adversarial",
  "`architecture_schedule.py` removes an agent through a model back-reference the framework forbids; \"14 of 20 seeds\" "
  "is shuffle position, not a defect rate.",
  "The architecture `E-SCH-03` row now states the finding as snapshot semantics with no removal primitive.")
a("@adversarial",
  "Catalogue gaps: scaling laws fitted by log–log OLS, pseudo-replication, multimodal outcomes summarised by means, "
  "forking paths, finite-size dependence.",
  "Catalogue v1.1 adds E-OUT-09 [Clauset2009PowerLaw], E-OUT-10 [Hurlbert1984Pseudo] and E-OUT-11, and widens E-OUT-07 "
  "to forking paths; both new sources verified on Crossref. `@abm-methodology-expert` assessed the three new errors on "
  "all seven targets. Finite-size dependence is listed under limits.")
a("@adversarial",
  "Shares quoted with different populations (97% of trading pairs over 30 ticks; 98% of all pairs over 60 ticks).",
  "Each share in the key findings now names its population and window.")

a("citation-audit gate (scripts/claude_researchteam_bridge.sh)",
  "DEFECT: the reused entry `cliff-bruten-1997-zip` has no source link, and the HP Labs report URL no longer resolves.",
  "The entry was cited once, as an unchecked reading in a ZI findings row; that citation and the entry were removed, and the row's verdict rests on its own evidence.")

a("@conflict-auditor (close-out)",
  "Nine conflicts: KF-04 quoted a per-seed median as a pooled result; the Axtell findings file's summaries kept the "
  "first-draft reading; counts in the plan's steps file; AGT missing from the CLAUDE.md catalogue split; contract headers "
  "understated what is copied verbatim; the protocol's schema example said catalogue 1.0; KF-05's severity was unexplained "
  "beside high E-RNG-04 rows.",
  "All nine resolved: KF-04 now gives per-seed medians and pooled values separately and says the sign is not established; "
  "both Axtell summaries rewritten; counts, split, headers and example corrected; KF-05 explains its rating.")

a("@conflict-auditor (close-out of the integration review)", "KF-07 and the ZI section called Experiment 1's integration with baseAgent shallow and counted three driver departures, against the fuller account in the integration review of the same date (seven departures; five components native, five adapted).",
  "KF-07 and the ZI section now say the integration is partial, point to the integration review, and defer to its count of departures.")

out = pathlib.Path(__file__).resolve().parents[1] / "data" / "report-audit.json"
out.write_text(json.dumps(dict(schema="abm-audit-report-audit/v1", date="2026-10-12", items=I), indent=1, ensure_ascii=False) + "\n")
print(len(I), "items")
