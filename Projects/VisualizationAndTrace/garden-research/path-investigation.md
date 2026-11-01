# Analytics apps: every path walked, what we found, and what to revise (draft v2, 31 October 2026)

**For:** Jim. **Request:** enumerate every feature a user may interact with and every path a user may explore; walk
each with Playwright; evaluate whether it works, what is missing, what is ambiguous, how users know what to do next,
and how they orient themselves; report; then recommend every revision the investigation justifies. Every step and
audit was done with the UX expert (`@ux-designer`, read-only), in light of report 07's principles G1–G8 and your 31
October decisions (07 §9).

**Method, in five steps:**
1. **Inventory.** An automated pass captured 102 page states on the review server. For each it recorded every visible
   control, the orientation cues (title, h1, breadcrumb, current tab, Data line), the status, any errors, and
   screenshots.
2. **Enumeration** (`path-inventory.md`): 28 features and 23 paths, drafted from the code and the inventory.
   `@ux-designer` reviewed it for completeness and added 16 features and 18 paths (F29–F44, P24–P41), with the
   questions to ask on each.
3. **Walks.** Playwright walked 39 of the 41 paths, step by step (35 fully, 4 in part):
   - At 1,280, 390 and 320 px.
   - In the dark theme.
   - By keyboard alone.
   - On three extra servers: no folders registered, a missing folder, and no results server.
   - With bad inputs: a tampered table, a folder with no manifest, a wrong schema, and a file that isn't JSON.

   Each step recorded where the user is, what is offered next, focus, errors and a screenshot.
4. **Evaluation.** `@ux-designer` read the logs, 30 screenshots and the code, and returned UX-214 to UX-233. It
   confirmed, re-graded or refuted each of my preliminary observations. I then verified its open points in the code.
5. **This report and its recommendations,** audited by `@ux-designer` and `@conflict-auditor` (see "Audit record").

**Exposure.** Synthetic fixtures only. No Experiment 1 data was opened. The walk scripts and the evidence (logs and
about 250 screenshots) are in the session scratchpad, not the repository.

## Summary

- **Does it work? Mostly, and the honesty features hold.** Every page opened on valid data loads without console
  or network errors. With no results server, the hub's check for it logs one expected 404 (UX-237). Back,
  Forward and reload work on Results. Hash mismatches, missing manifests, wrong schemas and server-down states each
  give a plain message. No page scrolls sideways at 390 or 320 px, and the dark theme is legible.
- **Four defects can mislead, and should be fixed first (P1):**
  - **UX-214.** On One run, opening a folder from your disk after following a link shows the new data under the old
    experiment's name. Its "its family" and "replay its trace" links then open the *other* experiment's files, and a
    reload silently swaps the data back. The cause is one line (`analytics/run/run.js:27`).
  - **UX-215.** "replay its trace" opens the trace with no record of the run. A censored run's status disappears, and
    the heading is a file path.
  - **UX-216.** Where no run saved a trace, the replay page still shows Play, Step, a slider and Speed, all of which
    do nothing.
  - **UX-221.** A withheld experiment shows "Runs 0", which reads as a measured zero.
- **The rest falls into four patterns:**
  1. **Silent substitution.** An unknown experiment, run, family or reporter in the address is replaced without a
     word (UX-217, UX-218).
  2. **State that doesn't survive a reload.** Replay, Run accounting and Phase choices are lost. The guide doesn't
     promise these, but report 07 §7 asks the address to carry the context (UX-220).
  3. **Words and numbers that read two ways.** Families are numbered from 0 in one place and 1 in another. Code words
     such as "rows" and "/ ." appear, and so do raw field names. The h1 doesn't match the tab, and the breadcrumb
     can't tell a folder from an experiment of the same name (UX-228).
  4. **Weak next-step cues at the ends of paths.** A run on a chart doesn't lead to its run. Replay is offered where
     there is nothing to replay. A missing folder reads as empty (UX-219, UX-227, UX-232).
- **Recommendations (§5).**
  - 16 revisions in today's app (R1–R15b), ordered: correctness and honesty first, then clarity and orientation.
  - 2 additions to the test harness (R16–R17).
  - 6 deferred to the garden redesign (07 §6), where they belong.
  - Every recommendation names the findings that justify it.

## 1. What was enumerated and walked

| | Count | Where |
|---|---|---|
| Features | 44 (F1–F44) | `path-inventory.md` |
| Paths | 41 (P1–P41) | `path-inventory.md` |
| Page states inventoried | 102 | scratchpad `inventory.json`, `shots/` |
| Paths walked step by step | 39: 35 fully; 4 in part (P15, P32, P36, P40) | `evidence/journeys-a.json`, `evidence/journeys-b.json`; screenshots in the session scratchpad |
| Paths not walked | 2 | P29 (the caps of 200 runs, 1,000 rows, 8 seeds, 200 lines, and the histogram above 400); P39 (drag and drop) |
| Checks not run | 3 | a verified release (none exists); a screen reader; 200% zoom |

**The partial walks:**
- **P15:** a successful disk open was walked on One run only, plus the error cases on One family.
- **P32:** dark theme only.
- **P36:** 320 px, without reduced motion.
- **P40:** reload checked on One family, Replay, Run accounting and Phase, not on every page.

**The caps (P29).** The e2e suite's `import-perf` checks only the 200-line limit and the histogram above 400 runs.
Nothing checks the other caps; R16 adds them.

Some walk steps failed because my selectors were wrong: an ambiguous link name, a hidden select, and a click made
before the families had drawn. Each was walked again (P4b, P8b, P9b, and P11-13), and those walks passed. Faults in
the walker are not counted as app findings (UX-233).

## 2. Findings, by the five questions

Severity: **P1** misleads or blocks; **P2** serious; **P3** minor. "Evidence" names the walk step and screenshot
(`<journey>-<step>.png`) or the file and line.

### 2.1 Does it work?

| Id | Sev | Finding | Evidence | Principle |
|---|---|---|---|---|
| UX-214 | P1 | After a link, a folder opened from disk on One run is labelled as the linked experiment. Its links open that experiment's files, and a reload swaps the data back. | P27-28 steps 2–3; `run/run.js:27` reads `?manifest=` whatever the source (`ensemble.js:26` and `accounting.js:49` check the source) | research honesty: the data must be named as what it is |
| UX-216 | P1 | With no traces in the setting, the replay controls are live but do nothing. | P22-06 | reference §4.1 (say what happened); G5 |
| UX-222 | P2 | Filtering experiments shows 1 row while the status still says "4 experiments". | P2 step 5; `results/results.js:14`, `:83` | WCAG 4.1.3 |
| UX-220 | P2 | The address drops the replay's series, tick and speed; Run accounting's Count as, Show and exclusion choices; and Phase. A reload resets them. The guide (§6) lists the choices it keeps (family, run, reporter, band, statistic, warm-up, reference); these aren't among them. | P5 note; P8b (Show resets to "all"); P22 note | 07 §7 (the address carries the context) |
| UX-207 | P3 | Changing Speed while a replay plays has no effect until Play is pressed again. | `replay/replay.js:323–331` (the interval reads Speed once) | — |

### 2.2 Are elements missing?

| Id | Sev | Finding | Evidence | Principle |
|---|---|---|---|---|
| UX-215 | P1 | The lone-trace replay reached from a run has no crumbs, no tabs, no run status and no run name. Its heading is a file path. | P4+P26-07; `run/run.js:77` passes only `?trace=` | G1; research honesty (a censored value read as an outcome) |
| UX-219 | P2 | A missing folder: the chooser says "(missing)", but the empty state says "No experiments in this folder yet" and the hub says "1 registered folder. Browse them" (a wrong plural, too). | P24 steps 5–7 | next step |
| UX-223 | P2 | Load errors (HTTP 404, hash mismatch, no manifest) are announced politely in `role="status"`, not as alerts. | P17-25-05; P27-28-04, -05; `lib/ui.js:66–69` (`status()` writes every kind to the same node) | WCAG 4.1.3; reference §4.3.1 |
| UX-224 | P2 | Data opened from an example link or from disk has an unlinked first crumb and no Summary tab, so the experiment as a whole can't be reached. This is documented behaviour (guide §6), so changing it is a design change, and the guide changes with it. | P19-390-05; P36-320-04; P8b | G1 |
| UX-232 | P3 | The run lines and dots on charts don't lead to their run. | P3-03; P7-02 | G5 |
| UX-235 | P2 | On One family, about 670 px of description and settings come before the first chart, so the answer the page exists to give is below the first screen. | P3-03 | G8; G3 |

### 2.3 Is the meaning of components or data ambiguous?

| Id | Sev | Finding | Evidence | Principle |
|---|---|---|---|---|
| UX-217 | P2 | An unknown experiment, folder, run, family or reporter in the address is silently replaced. For example, `run=r99` shows r01, and `config=zzz` shows family #0. | P17-25 steps 1–4, 8; `run/run.js:35–36` | reference §4.1 |
| UX-218 | P2 | A link naming one family says "No families chosen yet". The tray says "One family chosen" in the same case. | P17-25-07; `families/families.js:34`, `:291` | — |
| UX-221 | P1 | A withheld experiment lists "Runs 0", "Model –" and "Design –" under a run-on sentence ("withheld: no release named: …"). "Runs 0" reads as a measured zero. | P16-03 | research honesty |
| UX-225 | P2 | On Compare families, the labels in "Each family's mean" and "Differences" are cut off at their *start* ("chelling-sweep: threshold=0.3, de…"). | P7-02 | — |
| UX-228 | P3 | Names that read two ways. | P2-07; P8-02; P9b-04; P10-02; P19-390-03 | S7 (domain words); G3 |
| UX-229 | P3 | One family explains censoring when the family has no censored run, and shows a warm-up box that the chosen statistic ignores. | P3-03 | G8 |
| UX-230 | P3 | Small mismatches. | P9b note; P8 note; P11-13-07 | — |
| UX-231 | P3 | On a cross-experiment comparison, two identical trajectories overlap, so one family can't be seen and nothing says so. | P9b-04 | WCAG 1.4.1 |
| UX-237 | P3 | With no results server, the hub, Results and Versions each log a 404 for `api/roots` in the console. The pages handle it and say what to run, but the check is noisy, and the harness counts console errors as failures. | P24 steps 9–11 | — |

The names behind UX-228:
- Results' h1 stays "Results" with an experiment open, and the Replay seeds tab opens a page headed "Trace replay".
- On One family, the family's panel is headed "Family" and the file panel "Data".
- Families are "#0" on most pages and "1." on Compare families.
- Code words show: "Folder schelling-sweep / .", "Design rows:" and "#0: single setting".
- Versions shows raw keys (`sampled_runs`, `rerun_mismatches`).
- The crumbs "schelling-sweep › schelling-sweep" don't tell the folder from the experiment.

The mismatches behind UX-230:
- the tray's "Added #0" message stays when another experiment opens;
- the download is named `runs.csv`, with no experiment in the name;
- the "Trace replay" page (under "Open a file") has an example that opens a batch family, not a single trace file.

### 2.4 How does the user know what to do next?

| Id | Sev | Finding | Evidence | Principle |
|---|---|---|---|---|
| UX-227 | P2 | Replay seeds is offered as a tab where no run has a trace. | P22-06 | G5 |
| UX-234 | P2 | The hub puts 27 links of equal weight in the first screen. "One run", "One family" and "Run accounting" each appear twice, with different targets. | P1-02; P24-01; inventory `hub` | G4; G1; G6 |
| UX-226 | P2 | Each chart mark is a tab stop: 15 on One family and more than 160 controls on a censored One run. A keyboard user must tab through them all to reach what follows. The skip link helps only with the header. | P20 notes; P31 note | WCAG 2.4.3; reference §5 |
| — | — | The empty states of the view pages (One run, One family, Run accounting) give three clear next steps: Results, your disk, or an example. Keep them. | P14-01 | — |

### 2.5 How do they orient themselves?

The breadcrumb, the "This experiment" tabs and the Data line work on Results and on every view of an experiment.
Focus moves to the experiment's heading on Results, where opening an experiment doesn't load a new page. Elsewhere,
each view is a new page, and focus starts at the top as browsers do; the skip link leads past the header. Run accounting's "On this page" is the best orientation aid in the app.

Orientation fails in four places:
- the lone trace (UX-215);
- data from an example link or from disk (UX-224);
- the h1 that doesn't name the experiment (UX-228);
- One family, where the answer is below the first screen (UX-235).

At 390 px the context bar's six tabs wrap to three rows and take about a third of the first screen (UX-236,
P3: P19-390-03).

## 3. Each path family

| Family | Orientation | Next step |
|---|---|---|
| Hub | Clear about the results server's state | 27 links of equal weight in the first screen; three link names appear twice with different targets (UX-234) |
| Results | Crumbs, focus on the heading, and Back and Forward work | The filter count is silent (UX-222); the h1 doesn't name the experiment |
| One family | Honest captions | The answer starts below the first screen; settings are mixed into a details panel (G8) |
| One run | The censored notice is clear; "its family" works | Run marks lead nowhere (UX-232); disk-after-link mislabels (UX-214) |
| Run accounting | "On this page" works well | Choices are lost on reload (UX-220) |
| Replay | The seeds-of-a-family view is good | A lone trace has no context (UX-215); dead controls with no traces (UX-216) |
| Compare families | "descriptive, not a test" is well placed; crumbs across experiments work | Clipped labels (UX-225); identical lines hide each other (UX-231) |
| Versions | Lineage and broken-link notices are clear | Raw field names (UX-228) |
| Open-a-file pages | Empty states give three ways in; bad files get clear errors | The Trace replay example opens a family (UX-230) |
| Errors and server states | The hub's server line is good | Errors are polite, not alerts (UX-223); a missing folder reads as empty (UX-219); unknown values are replaced silently (UX-217) |
| Narrow, keyboard, dark | Reflow at 390 and 320 px; dark is legible | The context bar is tall at 390 px; chart marks flood the tab order (UX-226) |

## 4. What works, and should be kept

- The honesty layer:
  - the "descriptive, not a test" labels;
  - censored runs shown apart;
  - "fewer runs from here";
  - the interval methods named;
  - the hash checks, reported in plain words.

  The Analysis file's "outside this interval" flag is deliberately limited to directional intervals
  (`compare.js:209–214`). The release example's estimate outside its generic two-sided interval is therefore shown
  without the flag, as designed.
- The empty states and their three routes in.
- The hub's three server states.
- Back and Forward on Results, and the address carrying the One family and Compare families choices (except Phase,
  UX-220).
- Comparison across experiments, with its crumbs ("2 families from 2 experiments").
- Tooltips on keyboard focus that close on Esc.
- Reflow at 320 px, and the dark theme.

## 5. Recommendations

Each recommendation names the findings that justify it. **A** and **B** can be built in today's app now. **C** adds
checks to the test harness so that each fix stays fixed. **D** is deferred to the garden redesign (07 §6), because
fixing it in today's structure would be redone there.

### A. Correctness and honesty (do first)

| # | Revision | Justified by | Size |
|---|---|---|---|
| R1 | One run takes the experiment's address from the data's source, as One family and Run accounting do (`state.url = source instanceof UrlSource ? label : null`). After a disk open, clear `?manifest=` from the address, so a reload can't swap the data back. | UX-214 | small |
| R2 | "replay its trace" opens the replay with the run's context (`?manifest=&config=&run=`). The replay page then shows the crumbs, the tabs, the run's status badge and a heading "Run r09, seed 1", never a file path. | UX-215 | medium |
| R3 | When no run of a family saved a trace, the replay page hides Play, Step, the slider, Speed and Series. It says so, and links to Run accounting. The "Replay seeds" tab and links read "Replay seeds (no traces)" for that family, so the lack is visible before it is entered (G5). | UX-216, UX-227 | small |
| R4 | An unknown experiment, folder, run, family or reporter in the address gets a visible notice that says what was asked for and what is shown instead. For example: "No run r99 in schelling-sweep; showing r01." | UX-217 | small |
| R5 | Load errors go to a `role="alert"` node; the status line keeps the polite messages. | UX-223 | small |
| R6 | A missing folder says so: "Folder gone is missing at PATH. Restore it there, or forget it with `python -m baseagent.analytics.results roots remove gone`." This appears on the hub, Results and Versions, in place of "0 experiments" and "No experiments in this folder yet". The hub's plural is fixed: "1 registered folder", "Browse it". | UX-219 | small |
| R7 | A withheld experiment shows one sentence naming the release it needs, with "Runs: withheld". The rows that only runs could fill are left out. | UX-221 (P1) | small |

### B. Clarity and orientation (do next)

| # | Revision | Justified by | Size |
|---|---|---|---|
| R8 | The address keeps the replay's series, tick and speed; Run accounting's Count as, Show and exclusion choices; and Phase on One family and Compare families. | UX-220 | small |
| R9 | Families are named by their settings alone ("threshold=0.3, density=0.8"; "the only setting" for a one-setting experiment) on every page, with no "#0" or "1.". This matches the garden's family tiles (07 S3), so it isn't redone later. | UX-228 | small |
| R10 | The h1 names what is open: the experiment on Results, and "Replay seeds: <family>" on the replay page reached by that tab. The folder crumb reads "folder <name>". One family's panel headings say what they hold ("This family", "Open other data"). | UX-228 | small |
| R11 | Plain words for code words: "Folder <name>" with no "/ ."; "Design: 4 settings × 4 seeds"; Versions' field names ("runs sampled", "reruns that differ", "settings that differ: threshold"). | UX-228 | small |
| R12 | The experiment-filter status counts what is shown: "Showing 1 of 4 experiments (filter: density)." | UX-222 | small |
| R13 | A link naming one family shows that family, with "choose at least one more", as the tray already does. | UX-218 | small |
| R14 | Compare families: drop the experiment name from labels when every family shares it, and cut long labels at the end, with the full label in the tooltip. When two families' lines coincide, the caption says so. | UX-225, UX-231 | small |
| R15 | Small fixes: | UX-230, UX-229, UX-207 | small |

| R15b | The hub's check for the results server avoids a console error when the server is absent, for example by probing a static file the results server alone serves. Otherwise the e2e harness allows that one 404 in the no-server mode only. | UX-237 | small |

The small fixes in R15:
- clear the tray's last message when another experiment opens;
- name downloads `<experiment>-runs.csv`;
- make the Trace replay page's example a single trace file;
- show the censoring note and the warm-up box only when they apply;
- let Speed take effect while a replay plays.

### C. Test harness (with A and B)

| # | Revision | Justified by |
|---|---|---|
| R16 | Add e2e checks, each with a mutation that proves it catches the defect:<br>• disk-after-link names the disk data (R1);<br>• the run's replay keeps its context (R2);<br>• no dead replay controls (R3);<br>• a notice for each unknown address value (R4);<br>• errors in an alert (R5);<br>• a missing folder named (R6);<br>• a withheld experiment without "Runs 0" (R7);<br>• every listed choice survives a reload (R8);<br>• the filter count (R12);<br>• a single family by link (R13);<br>• the 8-seed, 1,000-row and 200-run caps (P29). | UX-214, 215, 216, 217, 218, 219, 220, 221, 222, 223, 233 |
| R17 | Add the walk scripts' path set to the suite as a slower "paths" mode, or keep them in `analytics/tests/paths/`. The 41 paths then become a regression check, not a one-off. | UX-233 |

### D. Deferred to the garden redesign (07 §6)

| # | Revision | Justified by | Where in 07 |
|---|---|---|---|
| R18 | Make each chart one tab stop, moved through with the arrow keys. The marks of a run become links to that run. | UX-226, UX-232 | extends S2's keyboard model from map tiles to charts; G5 |
| R19 | Data opened by an example link or from disk keeps a way to its experiment's overview, through the miniature map when the server serves it. The guide's §6 changes with it. | UX-224 | S2, G1 |
| R20 | On One family, put the answer first: the chart in the first screen, with the description and settings as one sentence (G8) above it. | UX-235, UX-229 | S5 |
| R21 | The hub as a gate, with one primary action, not 27 equal links, and no duplicate link names. | UX-234 | S6; G1, G6 |
| R22 | At 390 px, the experiment's tabs become one segmented control, or a "This experiment" menu, not three rows of pills. | UX-236 | S1 (lenses) |
| R23 | Beyond R3: the garden shows whether a trace exists on the family tile and the run itself, so the replay lens appears only where it can work. | UX-227 | S1 (the Plant's replay lens, "when the run saved one"), G5 |

**A deferral with a risk.** UX-226 (more than 160 tab stops on a run) waits for R18 in the redesign. That is
acceptable only because the new design replaces today's pages before delivery (07 §9, decision 4). If the redesign
slips past delivery, R18 moves into group B.

**Suggested order:**
1. R1 and R2, the data shown under the wrong name and the lost run status.
2. R3 to R7.
3. R8 to R15b, with R16 alongside each.
4. R17.
5. D waits for the garden prototype (07 P3), where each item is part of the design.

### Deliberately not changed
- The honesty layer: labels, censoring, interval methods and hash checks (§4).
- The "outside this interval" flag's limit to directional intervals (`compare.js:209–214`).
- Full page loads that start focus at the top. That is normal browser behaviour, and the skip link handles it.
- The empty states' three routes in.

### Decisions (Jim, 31 October 2026)
1. **R17:** the walk scripts become a slower "paths" mode of the suite, in `analytics/tests/paths/`.
2. **R18 is fixed now, not deferred.** Each chart becomes one tab stop, moved through with the arrow keys, in
   today's pages, and the pattern carries into the redesign. R18 joins group B, and UX-226's deferral risk no longer
   applies.
3. **The market's dark-theme colour check (candidate 206) runs with the fixes,** fixed if needed (WCAG 1.4.1).
4. **Next: build R1–R16 in order** (R1–R2, R3–R7, R8–R15b, R18), each with its e2e check and mutation (R16). Then the
   suite and a UX audit.

### Build status (31 October 2026)

Built on `feat/analytics-v1`, plan `tmp/by-week/2026-W44/path-fixes-r1-r18.plan.md`. Each fix has an e2e check in
`analytics/tests/pages/paths_fixes.mjs` (or `market.mjs`), and a mutation in `analytics/tests/mutations.d/paths_fixes.mjs`
that restores the defect and must be caught.

| # | State |
|---|---|
| R1–R7 | Done |
| R8 | Done. The address also keeps phase, Run accounting's four choices, and the replay's series, time point and speed. |
| R9 | Done. Families are named by their settings, or "the only setting". Two that would read the same get "(setting N)". |
| R10 | Done. The experiment is the h1 on Results; "Replay seeds: <family>" or "Replay of run rNN"; "folder <name>" in the crumbs; "This family". |
| R11 | Done. "Folder <name>" with no "/ ."; "4 settings × 4 seeds" with no "rows:"; Versions' field names in words, with the field's own name kept and values verbatim. |
| R12, R13 | Done. A link naming one family also shows its experiment in the Data line. |
| R14 | Done. A label gives up its experiment name before its settings (since round 2: a leading timestamp first, then whole words from the middle), then its end, never its start. Lines that coincide are said to. |
| R15 | Done. The tray's message clears; downloads carry the experiment's name; the Trace replay example is one trace file; the censoring key shows only when a run is drawn hollow; Speed takes effect while playing. |
| R15b | **Not changed, by decision.** A browser logs every 404 response to the console, whatever the page does with it, so the hub's check for the results server can't avoid it. The page handles it. The e2e suite always runs with a results server, so it needs no allowance. |
| R16 | Done with each fix. The caps (8 seeds, 1,000 rows, 200 runs) are checked since round 2 (`tests/pages/r2_l6.mjs`, a 1,040-run copy built at test time). |
| R17 | Done in round 2: `analytics/tests/paths/paths.mjs`, 25 journeys, self-starting, outside the default e2e run. |
| R18 | Done. Each chart is one tab stop; the arrow keys, Home and End move among its marks. The marks of a run lead to it: since round 2 (UX-232), as real links since round 3 (UX-256), with the run ids in the table linked too (UX-265). |
| Market colours (candidate 206) | Done. Asks are squares and bids circles, so the side never rests on colour alone. The dark palette keeps the hues the captions name. |

### Round 2 (31 October 2026)

A UX audit of round 1 (`tmp/by-week/2026-W44/round2/ux-audit-r1-r18.md`) found UX-238 to UX-252. They were
remediated under a metaplan of eight lanes owning disjoint files, four of them built in parallel worktrees
(`round2/METAPLAN.plan.md`, audited by `@adversarial` and `@conflict-auditor` before work began).

A second UX audit found no P1. Its 5 P2s and 6 P3s (UX-253 to UX-263) were fixed in W3. UX-256 was finished in round 3
(below).

### Round 3: the items left open (31 October 2026)

Plans: `tmp/by-week/2026-W44/round3/` (a metaplan and P1–P4, audited by `@adversarial` and `@conflict-auditor` before
work began).

| Plan | Item | Outcome |
|---|---|---|
| P1 | UX-256 | **Done.** On One family (data opened by link), each run's dot is a real SVG link to its run page. A new tab, a middle click and copying the link work natively, and Enter opens it. |
| P2 | What a dot opens | **Jim decided, 31 October: the run page,** matching the run crumb. |
| P3 | Lane worktrees | **Removed.** Jim's go-ahead; `@security` conditional pass, conditions verified and logged. Only caches were deleted. |
| P1 follow-ups | UX-264 to UX-267, from the UX expert's check of P1 | **Done.** A focus ring on the dot itself; the run ids in the value-per-run table link to the runs; one address builder; tests for the arrow keys and the description. |
| Budgets | The ratchet | **Lowered** 82 numbers to the measured counts, then **raised** the One family pages by one link per run (UX-265), with the reason in `budgets.json`'s note. |
| P4 | The daily-summary conflict | **Resolved.** `origin/main` (PR #276) was merged into the branch. The daily summary and the security log were joined by appending; nothing was overwritten. |

R23 and R15b stay as decided.

## 6. Limits

- **Some paths and checks were not walked:**
  - P29 (the caps) was not walked; since round 2 the e2e suite checks the 8-seed, 1,000-row and 200-run caps (`r2_l6.mjs`).
  - Drag and drop was not walked.
  - No verified release exists to walk.
  - There was no screen reader and no 200% zoom.
- **Evidence and judgement.** The walks show what happens; whether it confuses a person is the UX expert's judgement
  and mine. Report 07's research rounds (Jim, then Kevin and John, then public users) test that with people.
- **Scale.** Fixtures are small: at most 16 runs and 4 families. Layouts at 40 or more families are 07's P3 question.
- **Evidence.** The walk logs, the scripts and the preliminary observations are copied to `evidence/`. The roughly
  250 screenshots stay in the session scratchpad; the scripts regenerate them against the review server.

## Audit record

**v1 → v2, 31 October 2026.** Two audits ran on v1.

**`@ux-designer` (14 findings).** 12 were accepted:
- the walked-path counts;
- §4's claim about Phase;
- the 404 reported (UX-237, R15b);
- UX-221 raised to P1;
- UX-216's principle;
- IDs for the hub (UX-234), One family's layout (UX-235) and the 390 px context bar (UX-236);
- "Family"/"Data" added to UX-228;
- one choice each for R3 and R9;
- R23 narrowed to what the garden adds;
- R6's copy finished, with the real command;
- R16's exact IDs and added checks;
- the deferral risk;
- open questions and "deliberately not changed".

Two were rejected:
- **Item 2 (focus on views).** Each view is a new page, and focus at the top is the browser's normal behaviour. §2.5
  was corrected to say that, rather than adding a finding.
- **Item 5 (D17).** The evaluation found that Compare families reads the saved choice from browser storage, and the
  walk's browser started empty, so "No families chosen yet" was correct.

**`@conflict-auditor` (10 findings).** All 10 were accepted:
- the counts;
- the guide's actual promise (§6) cited in UX-220;
- UX-224 marked as a design change;
- R16's IDs;
- the ID mapping;
- the caps' real coverage;
- UX-223's line;
- part D's strategy mappings;
- report 07's S5 sentence corrected;
- the task list's R1/R2 renamed W1/W2.

**Earlier IDs.** UX-201 to UX-213 were `@ux-designer`'s candidates from the completeness review. They are confirmed
or re-graded in §2:
- 201 → 214;
- 202 → 215;
- 203 → 217;
- 204 → 223;
- 205 → 220;
- 207 confirmed as UX-207;
- 208 and 210 → 228;
- 211 → UX-236;
- 212 → 218;
- 213 → 233.

Two candidates were not confirmed:
- **206** (market colours may be colour-only in dark): not checked beyond the dark screenshot, so it remains open for
  the dark-theme audit.
- **209** ("ran the 3 requested steps" beside "Periods 3 of 3"): the reason text comes from the run's record, not the
  app.
