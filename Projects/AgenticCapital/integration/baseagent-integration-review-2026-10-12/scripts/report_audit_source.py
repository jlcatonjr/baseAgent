"""Source of data/report-audit.json: the review of this report and the revisions it led to. Edit here."""
import json, pathlib
I = []
def a(by, finding, revision):
    I.append(dict(id=f"RA-{len(I) + 1:02d}", by=by, finding=finding, revision=revision))

a("tests/report_e2e.mjs (axe-core)", "The map was marked as an image while containing links (nested-interactive), and the decision-path cards overflowed at 320px.",
  "The map is a labelled group with a named link per box; grids use `min(…, 100%)` minimums. The run now passes with 0 failures.")
a("@technical-validator", "All evidence pointers and runtime counts verified. Four corrections: 3 of the 1,554 draws are GD cold-start fallbacks, not ZI-C quotes; item 7 was deferred for different reasons than stated; \"41 framework files\" overstated; the driver is 116 lines.",
  "Draw counts restated (1,551 ZI-C, 3 GD fallbacks); C-06 now gives K4's three reasons; the 41 files are broken down (14 framework modules, manifest and pin, 15 snapshots, the 10-file production layer); \"about 115 lines\".")
a("@adversarial", "\"Only authority\" overreached: decisions are computed by the driver, which reads the market object (book, ownership of the standing quote, history, fill map).",
  "C-01 is scoped to the authority to act; a new row C-19 (what a decision may read) is Parallel; the paper claim and paragraph now say decisions are computed by the study's driver from declared market information.")
a("@adversarial", "The depth rule was applied inconsistently (C-07 rated by its worst path, C-01 and C-05 by their best).",
  "One rule, stated with the scale: each row is rated by its least-native path; the market is split into matching (C-07, Native) and the period lifecycle (C-20, Adapted).")
a("@adversarial + @quality-auditor", "The production layer was counted as Native baseAgent although it is Kevin's experiment code hosted in the repository; C-14 has an equivalent and is not \"Not used\".",
  "A separate Hosted category, credited to Kevin and excluded from the counts; C-14 is Parallel. Counts are now computed at build time (19 components: 5, 5, 6, 3; plus 1 hosted).")
a("@adversarial", "Deliberate design choices (no substitution, client custody of model handles, the constructor rebuild, the own record) read as shortfalls.",
  "Each such row carries a \"Deliberate design\" note with its reason; G-05 and G-09 are reframed.")
a("@adversarial", "The trace (one world, no cap, two strategies, tier B, all replies usable) cannot support \"every\" or \"never ran\" claims; line numbers cite main while the trace ran 281a8de.",
  "The limits list the trace's coverage; absence claims cite the code (the experiment names `run_period` only in docstrings); the pinned files are byte-identical at main and 281a8de, which the limits state.")
a("@adversarial", "Recommendations could pressure the frozen study.",
  "Every gap now says when: \"Now\" (no pinned change) or \"After Experiment 1 closes\", with the verifier that replaying every recorded run gives identical stream hashes; G-06 keeps the experiment's identity and adds an exporter beside it.")
a("@adversarial", "The pathway sent scholars to `models/cda` and also told them to copy a driver written for `ZIMarketModel`.",
  "Two routes: Route A replicates Experiment 1 at the pin; Route B starts new designs from `models/cda`, labelled as v8 semantics outside the stable API.")
a("@adversarial + @quality-auditor", "The draft paper paragraph overstated (41 framework files; \"exactly two capabilities\" next to handles not in the endowment; internal terms; no confinement statement; placeholders).",
  "Rewritten: authority to act, decisions by the study's driver, handles held by the run's client, a manifest check before any request reaches a provider, \"mediated, not sandboxed\", and visible placeholders for the citation, URL and section.")
a("@quality-auditor", "baseAgent, Experiment 1, \"integration\", \"harness\" and \"production layer\" were used before being defined; K9, item 7 and the seam map were unexplained.",
  "The summary now opens with the definitions; K9, K12 and item 7 are glossed where they appear.")
a("@quality-auditor", "Smaller points: \"seven ways\" uncounted; a setup step shown per quote; slogans; a sentence fragment; repetitions of the custody finding.",
  "The seven departures are numbered; the grant is noted as once per trader; wording fixed.")
a("@ux-designer", "P1: focus ring invisible on Native boxes; the trace columns said \"LLM\" for a scripted model; depth read as measured.",
  "A text-coloured focus ring; columns renamed \"Scripted-model run\"; tiles read \"components judged …\" and the scale says depth is the reviewers' judgement.")
a("@ux-designer", "P2/P3: weak Adapted and Parallel outlines; the map unreadable at 320px; a description without counts; hand-typed counts; no legend; no row count or row highlight; left-aligned numeric headers; a theme button without JavaScript.",
  "Outlines strengthened; the map keeps 720px and scrolls sideways on phones; the description and all prose counts come from the data; a legend, a row count and a highlighted target row; right-aligned headers; the button appears only with JavaScript.")

a("@conflict-auditor (close-out)", "Seven conflicts: item 7 named the wrong departures; the deferral was attributed to Jim alone; G-09's fix edits a pinned file yet was marked Now; G-04's owner omitted Kevin; the same-day ABM audit counted three driver departures and called the integration shallow; the plan's steps were stale.",
  "C-06 names item 7's three rules (settlement, capacity stop, transition check); the deferral is proposed by Jim and approved by Kevin; G-09 splits into a README note now and the pinned docstring after the study; G-04 is Jim with Kevin; the ABM audit's KF-07 and ZI section now say \"partial\" and point here; the plan is updated.")

out = pathlib.Path(__file__).resolve().parents[1] / "data" / "report-audit.json"
out.write_text(json.dumps({"schema": "integration-report-audit/v1", "date": "2026-10-12", "items": I}, indent=1, ensure_ascii=False) + "\n")
print(len(I), "items")
