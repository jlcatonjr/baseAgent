# Audit of REPORT.md, revision 1 → revision 2

1 December 2026.

**The audit.** An independent, read-only `@technical-validator` checked every factual claim in revision 1 against the
files on disk, and flagged justifications or recommended texts that claim more than their evidence. It was given the
report and the draft's text, not the reasoning behind them. It could not run git.

**After the audit.** The orchestrating session re-checked with git the claims the audit marked uncheckable, then
revised the report.

**Overall result.** Confirmed:

- every line number cited in the code, except one range (see 7 below);
- every figure in `reversed_menu.csv` and `descriptive_summaries.csv`;
- the per-model run counts and the `served_by` values;
- the quotations from the draft, the manuscript, the verification record and the admission record.

## Findings and what each changed

| # | Finding | Audit verdict | Re-check | Change in revision 2 |
|---|---|---|---|---|
| 1 | Item 8 said the 30 Nov copy has "no §3.6". It has "3.6 Analysis". | Wrong | Accepted | Corrected. The conclusion (Tables 8–9 can't be placed) is unchanged. |
| 2 | Item 5 dated Kevin's 240-of-240 probe to 26 October; the admission record dates its capped probe to 2 November. | Wrong | Both probes exist. The proposal (`b7007584`) reports a 26 October check (1,024-token limit: effort `none` 0/240 reasoning; `minimal` 240/240). The admission record cites a separate capped probe of 2 November. | Both probes now cited, each with its own date and result. |
| 3 | Item 9c cited "A.10, A.11" for the versions. Only A.11 gives them. | Wrong | Accepted | Now cites A.11 only, with the version for each model. |
| 4 | v1.2.0 / script mode: `main`'s CHANGELOG has no [1.2.0] section. | Overstated | Tag `v1.2.0` exists (20 Nov; annotated). Its tree has `augment/script/` (11 files) and its CHANGELOG has `[1.2.0] - 2026-11-20`. It isn't an ancestor of `main`, which explains the working-tree reading. | Kept "version 1.2.0 adds". Added the tag evidence and why `main` disagrees. Dropped an unverified "signed". |
| 5 | "3,923 files under `<model>/`" ignores Gemini's `cohort2/` (121 files). | Overstated | Accepted | Now says the count covers top-level files (Gemini cohort 3) and that cohort 2 was not counted. |
| 6 | "Jim's letter asked for the sentence to be fixed." The letter agreed to Kevin's proposal. | Overstated | Accepted | Now quotes the letter: "fix … as you say." |
| 7 | `pinned_endpoint` runs to line 172, not 169. | Minor | Accepted | Corrected. |
| 8 | Item 2 text: consequences "changed little for any agent." Gemma was flagged on consequences (0.86, p = 0.016). | Claims too much | Accepted | Text now says consequences changed much less, and that only Gemma was flagged on them. |
| 9 | Item 2 text: Luna moved "less." True of the drop, not the level (Luna 0.42 vs Gemma 0.54, Gemini 0.53). | Claims too much | Accepted | A limit was added. The recommended text says Jev's and Luna's choices changed "by less." |
| 10 | Item 3 note: "every run was served by the provider shown." For Gemini, "Google" can't tell Vertex `global` from other Vertex endpoints. "Has no temperature" says more than "can't be set." | Claims too much | Accepted | Sentence dropped from the paper note, and the limit explained in the evidence. Temperature wording now "no temperature could be set." |
| 11 | Item 9c footnote "0.2.3–0.2.9" implies unused versions and omits 0.1.0 (benchmarks). | Claims too much | Accepted | Footnote now says "early versions of baseAgent (Appendix A.11)." |
| 12 | Item 9a said Option 2 would "blur the very distinction the paper draws." The paper calls the distinction thin, and "needs the harness" leans toward Option 2. Kevin's glossary already argues for Option 1. | Doesn't follow | Accepted | Justification rewritten. It now cites Kevin's glossary, acknowledges the "thin" framing, and explains why Option 1 still fits. It suggests "needs the harness to impose it." |
| 13 | Item 5 missed two other statements of why Luna was added (§3.4; §5 "added it anyway…"). | Gap | Accepted | All three statements quoted. Two fit the records; the third conflicts with them and with §3.4. |
| 14 | Item 9b omitted Kevin's cut of "In Experiment 1." | Gap | Accepted | Added, and accepted. |
| 15 | Item 3 also rests on Kevin's newer draft (the 30 Nov copy still says TypeSafe), but §0 named only items 1, 2 and 8. | Inconsistency | Accepted | §0 and the closing list now name items 1, 2, 3 and 8. |

## Further change made during revision

**Item 8, "most extended tables are in B and D."** The orchestrating session found this inaccurate while revising: a
count of tables in the 18 November manuscript finds them in Appendices A, B and D. Reworded to say so.

## Still open after revision 2

These are unchanged, and are listed at the end of REPORT.md:

- Kevin's newer draft, not read;
- HPL-97-91 §5, not read (read on 1 December; see `FOLLOWUPS.md` §1);
- the providers' terms for reply text, not checked;
- Jim's original footnote paragraph, not found;
- the Mesa-LLM claim, not checked.

## Consistency check of the letter against revision 2

A read-only `@conflict-auditor` compared the letter with this report. It found five conflicts, all fixed:

1. **The Luna quotation.** The letter quoted "the format check" for both records. The proposal says "this format
   check." The letter now quotes the proposal exactly and says the admission record repeats it.
2. **"Your §3.4 says the same."** That said more than the report, which says §3.4 *fits* the records. The letter now
   quotes §3.4 and says it fits.
3. **The §3.2 point.** The letter's point that §3.2 shouldn't name Jev alone wasn't in the report. It was added to
   report item 3.
4. **"The same in every benchmark block."** The report named only v15, v16 and v19. A re-check of
   `descriptive_summaries.csv` found GD at 2.33 and ZI-C at 11.79 in all five blocks (v15, v16, v19, v20, v22). Both
   documents now say so.
5. **Luna's p.** The letter rounded it to 0.08. It now gives 0.078, as the report does.

## The Mesa claim, checked against the source (added after revision 2)

Jim asked for the introduction's claim about Mesa and Mesa-LLM to be checked against the frameworks themselves. The
review is `MESA-REVIEW.md`. It read Mesa-LLM `v0.3.2` (latest release) and `main` (4 Nov 2026), and Mesa `main`. No
code from either project was run.

**Changes to REPORT.md.** Item 9's "added flag" now gives the review's verdict:

- **Two sentences accurate:** Mesa-LLM builds on Mesa, and a Mesa agent holds the simulation.
- **"Path of escape":** overstated.
- **"If malicious code is injected":** inaccurate.
- **The real difference:** default, unattenuated tool authority and prompt injection that spreads.

**Changes to the letter.** The promise to check later was replaced with the findings, the recommended replacement
text, a version footnote and two references.

**Self-check while writing the review.**

- **Line ranges.** Every cited line range was re-checked against the clones. Three were corrected:
  - `_process_tool_call`, now 272–365;
  - `teleport_to_location`, now 157–192;
  - `capability.py`, now 81–100.
- **One wrong sentence.** "An endowment only adds or swaps capabilities it was built with" was wrong, because
  `augmented` grants new capabilities. Corrected.
- **A claim left out.** "Most ABM frameworks" was not checked, so the replacement text speaks only of Mesa.

## The letter, updated for the Mesa findings

- **Opening.** It now names `MESA-REVIEW.md` and says that Kevin's note on Mesa references led to the source review.
- **Item 10.** The Mesa section is now numbered item 10. A missing blank line before it was fixed.
- **§3.3 held to the same standard (new in REPORT item 9(d)).** Two phrases in Jim's §3.3 say more than Experiment 1's
  code shows:
  - **"Securely provide inputs":** the grants are discipline in Python (`ac_sim02.py:303`).
  - **"Only read access":** the trader also holds a market handle and submits the chosen quote (`ac_sim02.py:28–29`).

  Fixes are proposed in the report and the letter.
- **"By design."** The Mesa replacement text now says baseAgent's "no reference to the simulation" holds by design, in
  both the letter and MESA-REVIEW §5, to match the Python ceiling.

## The pathway, made explicit (letter item 10 and MESA-REVIEW §3.3)

Jim asked for the pathway behind item 10 to be stated clearly. Re-checking it at `v0.3.2` made two claims narrower:

- **Default reach.** The built-in tools change only the calling agent's position and other agents' memories. So the
  replacement text's "can act on the simulation through every tool the agent holds" was replaced with what the
  defaults do (move the agent anywhere; carry text into other agents' prompts) and what added tools can reach (the
  whole simulation, through the agent).
- **The LLM-to-LLM channel.** Other agents' `internal_state` appears in an LLM's observation, but it is set by the
  modeller, and no built-in tool writes it. So `speak_to` is the only built-in channel from one LLM's text to another
  LLM's prompt.

**Where the changes were made.** The letter now states the pathway as five numbered steps, plus what the default
pathway cannot do. MESA-REVIEW §3.3 has the same pathway with file references, and its §5 replacement text matches the
letter's.
