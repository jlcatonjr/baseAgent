# Handoff to agenticStats: D2 revision 29, plan revision 50 (handoff 30; 2026-12-06)

From baseAgent. This package is handoff 30, prepared in baseAgent for agenticStats; authors' review and acceptance of
revision 30 remain pending. BaseAgent pushes nothing to agenticStats; that repository acts under its own governance
and requires operator go-ahead.

**Base.** This package builds on handoff 29 (merged on baseAgent `dev/main` at `5ab31eb5`, PR #624; source `fad4ad13`)
and responds to the merged `agenticStats` PR #86 audit at merge commit `f8994c4c5dcebe1cd8372afe31d4a62fa7e396b2`
(head `e03de4a4e8b292639f06274883057c817a8589d9`, base `9a44b34d48fae01ee3eab7ea067d04b82ff36238`). No model or cell is
named.

**Numbering.** D2 is revision 29; the research plan is revision 50; D1b remains revision 9. This is handoff 30.

**Run-status assessment.** Kevin Vallier's dated statement is already received and is self-reported. The run's status
remains baseAgent's assessment, adopted by James Caton and pending review, that the 3 December run was the writing of
the files, not a counted read. `agenticStats`' concurrence on the committed record rests explicitly on self-report.
Kevin Vallier's 4 December acceptance was relayed by James Caton in `agenticStats`' session (not independently
authenticated) and does not establish acceptance of revision 30. On 6 December 2026 Kevin Vallier sent a dated written
reply (self-reported; sent via his Claude with his stated review and approval) confirming in his own words that he
accepts the 3 December run assessment, has not read any language-model run journal, turn-path file, or report derived
from one, and attaching a redacted copy (`.md` and `.jsonl`) of the 3 December 00:27 to 4 December 09:09 CET session
transcript (other email addresses, file paths, and one unrelated line masked; later unrelated part and raw copy of the
3 December email draft holding encoded files left out, with Kevin stating the model never saw or opened it; not yet
committed to baseAgent). `agenticStats` did not independently verify the time window or contents of baseAgent commit
`ef40a188`. According to the statement, the AI-assistant session opened no written files and saw only the console log;
this does not establish that no other session or person opened the files.

If the assessment is overturned, the run is a counted read dated 3 December, the folder-cohort adoption is void and
the two analyses stop. Any author or agenticStats may challenge the assessment before the first counted read; under
James Caton's 6 December 2026 ruling, the assessment stands only if all three authors (James Caton, Kevin Vallier,
John Schuler) and agenticStats concur in writing before the first counted read, otherwise it is overturned. Kevin
Vallier's 6 December 2026 counter-proposal (three authors decide together in writing; assessment stands if they cannot
agree) is noted for the record; James Caton's fail-closed 6 December ruling governs. John Schuler's review remains open.
Request the session transcript and commit if it exists (nonblocking).

The 4 December start was chosen with the 3 December run known, and it exempts that run; that is a choice, not a
finding. Three facts weigh against the assessment: the run was typed in an AI-assistant desktop app shell that the
package's guard did not detect; the wrapper asked for the hash lines to be pasted into that session; and the assistant
chose the wrapper inputs from the released `results/t51/README.md`, which is outcome knowledge.

**Writer-output and future-evidence rules.** D2 §5.3 and §7 item 8 give the permitted output: per model, the driver
identity; `checks passed` with the output path; `CHECK_ONLY: stopping before reading the journals`; the writer's
`{"written": <path>, "runs": <n>, "kind": <kind>}` line; the written file's SHA-256; and the package reminder to
keep the file out of every repository. A wrapper may add only step headers and repeat hashes already printed by the
package. From 4 December a writer run qualifies only outside an AI-assistant session or with its whole transcript
committed. For every future run, commit a terminal recording or the whole session transcript with the run record;
otherwise treat it as failed. If the run occurred in an AI-assistant session, the whole transcript must be committed
to satisfy the session rule; a terminal recording alone does not satisfy it. Where only a terminal recording is
submitted, "outside any AI-assistant session" still rests on self-report because the package guard did not detect an
AI desktop shell.

**Files revised** (under `Projects/within-period-speed/`):
- `03-method-note.src.md` (D2 revision 29): header, AA3/AA4/AA5/AA6/AA7/AA8/AA9 updates, Kevin's 6 December written reply, and §7 item 8.
- `01-research-plan.src.md` (revision 50): header.
- `analysis-plan.md`: item 4 (AA4, AA6, AA7, AA8, AA9, Kevin's 6 December written reply).
- `README.md`: status (AA2, AA6, AA8, Kevin's 6 December written reply).
- `02-adversarial-conflict-audit.md`: synced `agenticStats` PR #86 ledger prefix (`AA1`) and appended PR #86 response section.

`HANDOFF.md` is revision 30. `SHA256SUMS` covers `HANDOFF.md` plus the five project files and does not self-hash.

The remaining review caveat is John Schuler's open review/confirmation and committing Kevin's 6 December written reply and redacted transcript to baseAgent (nonblocking for this handoff's AA1–AA9 fixes).
