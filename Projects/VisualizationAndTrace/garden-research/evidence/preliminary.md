# Preliminary observations from the walkthroughs (orchestrator), for @ux-designer to confirm, refute or extend

Evidence: journeys-a.json and journeys-b.json (each step records url, title, h1, crumbs, tab, status, alert,
dataLine, focus and the next-step candidates in the first screen, errors, and the screenshot file in walk/).
Inventory: inventory.json, plus shots/.

## Confirmed by a walk
- D1 (P27-28, steps 2–3). Opening a folder from disk after a link shows the other experiment's runs under the linked
  experiment's name. The Data line reads "schelling-sweep · code identity c51fa…" and the crumbs read "schelling-sweep ›
  family #0: single setting › run r1". The URL still names schelling-sweep with run=r1, and a reload silently
  returns to schelling-sweep r01.
- D2 (P17-25). Unknown values are silently replaced, with no notice:
  - an unknown experiment or folder id shows the list;
  - run=r99 shows r01;
  - config=zzz shows family #0;
  - reporter=nope shows the first reporter.
- D3 (P17-25 step 7). A single `?f=` reads "No families chosen yet".
- D4 (P24). With a registered folder that is missing, the hub says "1 registered folder. Browse them in Results", and
  Results says "gone: 0 experiments". Neither says the folder is missing.
- D5 (P3, P5, P8b, P22). The address keeps the One family choices, but not:
  - the replay's series, tick or speed;
  - Run accounting's Count as, Show or exclusion choices (Show resets to "all" on reload);
  - the Phase choice on One family or Compare.

  The guide (§6) says the pages keep their choices.
- D6 (P4+P26 step 7). "replay its trace" opens a lone-trace page:
  - no crumbs or tabs;
  - "Data: trace.json · no release · code unknown (a lone trace has no run record)";
  - the status says "Opened trace.json";
  - the run's identity is lost.
- D7 (P8+P30). The download is named "runs.csv", with no experiment in the name.
- D8 (P9b). On arrival at another experiment, the comparison tray still reads "Added #0: single setting." from the
  previous experiment.
- D9 (P11-13 step 7). The site nav's "Trace replay" sits under "Open a file". Its "try the example" opens the seeds of
  a batch family, with crumbs and tabs, not a single trace file.
- D10. Name mismatches:
  - the tab is "Replay seeds", but the h1 is "Trace replay";
  - Results' h1 stays "Results" with an experiment open (the experiment is an h2);
  - the family's h2 is "Family" and the panel heading is "Data".
- D11. Code words and internal numbering are visible:
  - "Folder schelling-sweep / .";
  - "Design rows: 4 settings × 4 seeds";
  - "family #0" here, but "1." on Compare families;
  - "#0: single setting".
- D12. The crumbs "schelling-sweep › schelling-sweep" don't tell the folder from the experiment.
- D13 (P20). Keyboard cost:
  - 9 header stops before content on every page;
  - 19 tabs to the first chooser on One family;
  - 15 chart tab stops on One family, and 160+ controls on a censored One run (chart marks).
- D14. Tabs are offered where there is nothing behind them: Replay seeds on `llm-accounting`, where no run saved a
  trace (P22 step 6). G5 says depth should be visible before it is entered.
- D15. On One family, about 7 metadata rows and the intro sit before the first chart, which starts around 670 px. The
  censored explanation shows for a family with 0 censored runs.
- D16. Individual runs on charts (the thin lines and the dots of One value per run) don't lead to their run.
- D17 (P24). With no results server, Compare families says "No families chosen yet" even when the saved choice holds
  families. Not checked: whether the saved choice is shown.
- D18 (P16). A withheld experiment lists "Model – Design – Runs 0 Commit unknown Tags none" under its explanation.

## Working as intended (for the record)
- Back and forward on Results; reload keeps the One family choices.
- The hub's server line covers 0 folders and server down correctly; Results and Versions say what to run.
- Hash mismatch and no-manifest errors are named in plain words.
- A wrong-schema or non-JSON file gets a clear error.
- Tooltips open on focus and close on Esc.
- No horizontal scroll at 390 or 320 px.
- Cross-experiment comparison works, and its crumbs say "2 families from 2 experiments".

## Not walked (limits)
- Drag-and-drop.
- The 44,000-run caps. The e2e suite covers them (`import-perf`).
- A verified release, because no signed release exists.
- A screen reader. Only the roles were inspected.
- 200% zoom.
