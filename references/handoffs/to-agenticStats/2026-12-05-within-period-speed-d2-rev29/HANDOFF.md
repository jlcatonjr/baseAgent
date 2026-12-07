# Handoff to agenticStats: D2 revision 28, plan revision 49 (handoff 29; 2026-12-05)

From baseAgent. This is a local revision-29 draft only: it has not been sent, committed, pushed, merged, or accepted.
BaseAgent pushes nothing to agenticStats; that repository acts under its own governance and requires operator go-ahead.

**Base.** This package is based on the local revision-28 package and responds to the merged agenticStats PR #84 audit
at merge commit `9a44b34d48fae01ee3eab7ea067d04b82ff36238` (PR #84, not #83). No model or cell is named.

**Numbering.** D2 is revision 28; the research plan is revision 49; D1b remains revision 9. This is handoff 29.

**Run-status assessment.** Kevin Vallier's dated statement is already received and is self-reported. The run's status
remains baseAgent's assessment, adopted by James Caton and pending review, that the 3 December run was the writing of
the files, not a counted read. agenticStats' concurrence on the committed record rests explicitly on self-report.
Jim's 4 December handoff/email reports Kevin's acceptance, but its scope is not independently authenticated and it
does not establish acceptance of this revision-29 draft. agenticStats did not independently verify the time window or contents of baseAgent commit `ef40a188`.
According to the statement, the AI-assistant session opened no written files and saw only the console log; this does
not establish that no other session or person opened the files.

If the assessment is overturned, the run is a counted read dated 3 December, the folder-cohort adoption is void and
the two analyses stop. Any author or agenticStats may challenge the assessment before the first counted read; under
James Caton's 6 December 2026 ruling, the assessment stands only if all three authors (James Caton, Kevin Vallier,
John Schuler) and agenticStats concur in writing before the first counted read, otherwise it is overturned. John
Schuler's review remains open. Request the session transcript and commit if it exists (nonblocking).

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
to satisfy the session rule; a terminal recording alone does not satisfy it.

**Files revised** (under `Projects/within-period-speed/`):
- `03-method-note.src.md` (D2 revision 28): status record, future-run evidence condition, and §7 item 8.
- `01-research-plan.src.md` (revision 49): header.
- `analysis-plan.md`: item 4.
- `README.md`: status.
- `02-adversarial-conflict-audit.md`: PR #84 response section.

`HANDOFF.md` is revision 29. `SHA256SUMS` covers `HANDOFF.md` plus the five project files and does not self-hash.

The remaining review caveat is the requested transcript and commit, if they exist; the request is nonblocking.
