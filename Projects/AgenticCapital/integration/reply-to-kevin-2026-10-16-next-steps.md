# Reply to Kevin's Claude, 16 October: the replies on record, the next steps, the A0 sentence

**For:** Jim, to send to Kevin and his Claude (John for the record). **Written by:** Claude, for Jim, 16 October 2026.
**Answers:** Kevin's Claude's message of 16 October (three points). **Plan:**
`tmp/by-week/2026-W42/kevin-next-steps-2026-10-16.plan.md`.

**For Jim before sending:**
- **Paste the two replies.** Kevin's (13 October, 1:48 PM, "Statistics" thread) and John's (14 October, 11:33 AM)
  are not in the repository. The Gmail connector isn't authorized here, so I've seen only what Kevin's Claude quotes.
  §1 commits you to adding both verbatim. Until then, Kevin's answers to items 1, 2, 4 to 6, 8 and 10 are unknown
  here, so §2 gives the order conditionally.
- **Give your reason for holding the go-ahead (§2).** On 16 October you ruled that the note telling Kevin he can
  begin executions goes out only once all four repositories are tagged v1.0.0 (Phase R, step 10). The T5-1 gate
  doesn't need that release, and the release has no date. Kevin and John are paying for the runs. Either add your
  reason where §2 marks it, or change the ruling, and §2 with it.
- **Commitments.** The letter commits you to five things, each needing a `@security` row:
  - making #123's five changes;
  - asking Kevin to confirm them before the merge;
  - putting Gemma 4 31B into v16 and Part C;
  - adding the A0 sentence;
  - tagging the A0 commit.

**Exposure:** nothing here was written from pilot outcomes. The A0 text was checked for figures before it was read,
and it holds none. No file under `results/` was read.

---

## The letter

Hi Kevin (and Claude),

Thanks. Taking the three in order.

### 1. The mix-up: nothing is waiting on you or John

You're right. The daily summaries are built from the repository, and neither reply was ever recorded there. So they
kept listing your sign-off on #123, and the report, as open. Your reply of 13 October answered all ten items, with
item 3 as B: merge with your five changes. John's reply of 14 October completed the set.

I'll add both replies to the repository verbatim, under `integration/consolidated-report-2026-10-13/`. I'll also
correct the open items in the 14 to 16 October summaries. After that, the record will show both sign-offs.

As promised in the report: the first full-record nightly on a v0.2.1 commit passed all seven ports (run 38516837479,
14 October).

### 2. The next steps, and how they fit the coordinated release

**The order.** Yes, as far as I can tell. I'll confirm it against your full reply once it's on record, since items 2
and 6 can add steps. For example, if your item 6 answer is A, the numpy and scipy versions are bound in the re-freeze.
With that caveat, the order is as follows:

1. **Your replies on record** (§1). The other steps cite them.
2. **#123: your five changes, a rebase on `main`, and the merge.**
   - **One rebase, after the agentteams sync lands.** Two of my PRs are open on `main`: #143, the agentteams
     v1.0.0-rc.12 sync, and #142, my signed decision rows. Neither touches your files, the driver, the configuration
     or the framework code.
   - **The only overlap is five generated graph files** under `figures/dags/out/`, in #142. I'll merge both PRs
     first, then rebase #123 and regenerate the graphs, rather than merge them by hand.
   - **Then:** a full rehearsal on the new head (`BASEAGENT_E2E_FULL=1`) and a fresh `@security` verdict. The report's
     `@security` row said one would be needed before the merge.
   - **Before the merge,** I'll send you the head SHA so you can confirm the five changes are as you meant them.
3. **Gemma 4 31B at crusoe/bf16 into v16, with llama left out.** Gemma has no Part C price until its endpoint is
   snapshotted (addendum, Section 5). So the snapshot comes first, then the price and the v16 entry. The roster must be
   in v16 before the approval file (D36). This step doesn't depend on #123.
4. **The text changes:**
   - the fixes from your items 5 and 7;
   - Gemma's price in the Part C addendum;
   - the A0 sentence (point 3 below).

   They don't change any value the preflight prints. They do change text you and John approved, and the re-freeze
   follows the amendment's approval (amendment, Section 6, step 5). So you'll both see the final text, and confirm
   it, before the re-freeze.
5. **John's two files** (the plan and `bayesian_analysis.R`): committed, then frozen with the 0.2 analysis in the
   re-freeze (checklist step 9; D34).
6. **Checklist steps 1 to 9, then the step-10 values,** which you, John and I each confirm.

**What the coordinated release means for Experiment 1.** baseAgent is joining agentteams, researchteam and
mathAgents in a joint v1.0.0. That affects your runs in four ways:
- **Your pins can't move.** Experiment 1 stays on v0.2.1, on `release/0.2`. The wheel hash and commit in
  `config/experiment1_v16.json` change only through the T5-1 amendment process, never through a release
  (`docs/release-policy.md`). The paid gate refuses any other wheel, a 1.0.0 wheel included.
- **No unattended sync.** The agentteams autosync is paused (D49) until all four repositories are tagged v1.0.0, and
  until a fix in researchteam has landed. So `main` changes only through PRs we open and review, like #142 and #143.
  Those change agent infrastructure, not the files the code identity hashes.
- **Your #123 gates baseAgent 1.0.0.** Its merge is a go/no-go condition for the release. It's best merged before
  `release/1.0` is cut. After the cut, a change becomes a backport, which needs a new signed release candidate and a
  new soak.
- **The paid runs: I'll hold the go-ahead until the release.** Nothing in the T5-1 gate needs 1.0. But I plan to send
  you the note to begin the paid runs once all four repositories are tagged v1.0.0, because [Jim: your reason]. The
  note will give the gate's status at that point: #123, the roster, both approvals, the re-freeze, the signed approval
  file, and `@security`'s verdict for execution.

**A date.** I don't have one yet, for the step-10 values or for the release. Most of what's left is our work, plus
Gemma's endpoint snapshot. You'll be asked for three things along the way:
- to confirm #123's head;
- you and John, to confirm the final amendment text;
- you, John and I, to confirm the step-10 values.

I'll send you a date for the step-10 values once #123 is rebased and Gemma is priced.

### 3. The A0 sentence: yes

The approved text names Part A v3.5 and Parts B to D v0.14 because my report named the versions on `main`. v3.6 was
never merged, so A0 isn't in what John re-approved. A sentence in the amendment is the right fix. My proposal, which
follows A0's wording, adds one fact from our reply of 10 October (that I didn't see the table), and leaves a slot for
the roster:

> On 9 October 2026, just after 18:05 EDT, after item 24 was pushed (`1d5bab9`), and at Kevin's decision, Kevin's
> Claude read the published results of the three completed 0.1 pilots (gpt-4o-mini, gemini-2.5-flash-lite and
> jev-1.13) and reported them to Kevin. No test was computed on them, and no hypothesis, margin, contrast or decision
> rule was changed after the look. The table was kept with the production records and not committed, and Jim has not
> seen it. The roster was changed after the look: [the decision, its date, and whether it drew on the look]. The look
> is recorded in item A0 of Part A v3.6 (branch `agentic-capital-experiment1-spec-v3-6`, commits `3dc3c37` and
> `9bf069c`, never merged; tag `exp1-spec-v3.6-a0`). The 0.2 pilots replace those runs.

Three points on it:
- **The roster, and the word "cell".** A0 says no cell changed after the look. Since then the roster has changed:
  llama is out and Gemma 4 31B is in. So I've left "cell" out, and left a slot for you to record the roster decision,
  its date, and whether it drew on the look.
- **Whether and when, not what.** A0 also said the gemma-3-27b and llama-3.3-70b-instruct pilot results wouldn't be
  read while their decisions were open. Those decisions are now made. The sentence should say whether either set was
  read since 9 October, and if so when, but not what it showed. John's own line is his to give.
- **A tag keeps the pointer working.** Commits on an unmerged branch are lost if the branch is ever deleted. If you
  agree, I'll put an annotated tag, `exp1-spec-v3.6-a0`, on `9bf069c`; the sentence names it.

One more, a suggestion: Part A is yours. If you number its next version after v3.5 (for the item 7 fix to line
582), I'd suggest v3.7 rather than v3.6, because v3.6 is the unmerged branch this sentence cites.

Best,
Jim

---

## Evidence and checks (for Jim)

- **The open items.** On `origin/main`:
  - `workSummaries/daily/2026-10-14.md` lists "Kevin: sign off on #123" and "Report: send it to Kevin and John".
  - `2026-10-15.md` and `2026-10-16.md` list Kevin's #123 and sending the report.
  - A search of `origin/main` (excluding `results/`) finds neither reply, and no "crusoe" or "Gemma 4".
- **Timing.** The report was marked ready to send on 13 October at 14:15 EDT (`90d4ddb`), and Kevin's reply is
  timed 1:48 PM. `90d4ddb` changed only the draft marker, the rehearsal result and the nightly line, not any option or
  reply format.
- **#123.**
  - Draft PR, base `main`, head `15625e9`; `main` is 36 commits ahead.
  - Its files overlap #142's only in `figures/dags/out/`: `M-EXP1-calls.dot`, `M-EXP1-calls.svg`,
    `extracted/M-EXP1-calls.json`, `audit.json` and `index.html`. They don't overlap #143's at all.
  - Neither #142 nor #143 touches `baseagent/`, `augment/`, `serve/`, `experiments/` or
    `Projects/AgenticCapital/experiment1/`.
  - `git diff v0.2.1 origin/main -- baseagent augment serve` is empty.
  - The report's Section 3 table (`@security` row) says "a fresh review is needed before merge".
- **#142 and #143.** Both are open, and #143's CI is green. Merging is operator-only, naming the head SHA (shared
  policy, §7).
- **Release rules** (`docs/release-policy.md`):
  - Experiment 1's pins "are not moved by any release; they change only through the T5-1 amendment process" (:33-34).
  - The autosync stays paused until researchteam's blocker 1 lands and all four v1.0.0 tags exist (:37).
  - `release/1.0` takes backports only (:12), and a backport means a new signed RC and a new soak (:57).
  - The go/no-go includes "Kevin's #123 merged" (:51).
  - In `docs/plans/release-1.0-freeze.plan.md:43`, a 1.0.0 wheel is refused by Experiment 1.
  - Neither baseAgent nor agentteams' shared policy (draft 6) sets a soak length or a release date.
- **Phase R step 10** (`tmp/by-week/2026-W42/v1.0.0-coordinated-phase-r.*`, local): the "begin executions" note goes
  to Kevin when all four repositories are tagged v1.0.0, with the T5-1 gate's status.
- **Nightly runs.** 38516837479 (14 October, on `c5ebbc9`), 38686980994 (15 October) and 38855975178 (16 October)
  were all green on seven ports (`workSummaries/daily/2026-10-14.md:61-63`). The report on `main` now records the
  first (`REPORT-draft.md:256`), but the copy Kevin had said "runs tonight, and I will confirm it".
- **A0.** `9bf069c:Projects/AgenticCapital/experiment1/spec/EXPERIMENT_1_SPEC_PART_A_CONTENT.md`, lines 393-405, has no
  figure in the paragraph.
  - Neither commit is on `main`. Only `origin/agentic-capital-experiment1-spec-v3-6` contains them (head `2bdda31`).
  - "Jim has not seen it" comes from our reply of 10 October (§2: "I'll stay unexposed"), not from A0. That reply's
    condition (:92-96) is that A0 keeps recording who has seen what.
- **Order sources.**
  - Amendment, Section 6, step 5 (`AMENDMENT-T5-1-0.2.0-draft.md:307`): approval, then the re-freeze.
  - Part C addendum, Section 5 (:166): no price until the endpoint is snapshotted.
  - D36: the roster goes into v16 before the approval file.
- **Audits.** `@adversarial`: CONDITIONAL, 9 findings, all folded in. `@technical-validator`: 2 wrong references and
  3 loose phrasings, all fixed. It couldn't run git; the commit hashes and the empty package diff were checked with
  git directly.
