# Thinking Outputs and the Experiment 1 Roster Proposal

**Project:** LLMWorkflowReliabilityABM · **Date:** 2026-10-02 · **Author:** jlcatonjr@gmail.com (analysis under Claude)
**Status:** audit report, **v3**. v1 was audited the same day for technical accuracy, presuppositions and
consistency with the Experiment 1 spec; §10 lists what changed. v3 adds §11: Kevin's decisions of 2 October and
report #18's release. Everything before §11 is v2's analysis, unchanged except for the A0 note and pointers to §11.
**Written for:** Kevin and John, reading Kevin's roster-replacement proposal of 2 October alongside the LLM battery's
evidence on thinking outputs.
**Reviewed:** `Projects/AgenticCapital/experiment1/proposals/ROSTER_REPLACEMENT_PROPOSAL_2026-10-02.md` and
`results/screens_20261002/` (official and exploratory) on branch `agentic-capital-experiment1-roster-proposal`
(`ab360a5`). The screens are recorded on that branch only; spec A0 on `main` still says no screen has run.

**For Kevin's A0 log.** This report quotes battery results. v2 quoted no report #18 result. v3's §11 quotes report
#18 §1 and §8, released on 2 October (`c3910ee`).

| Source | What is quoted |
|---|---|
| CANARY-2026-09-20 | hidden reasoning used up a 64-token budget; haiku's legal replies at 64 tokens |
| Report #12, F3 and F5 | llama-3.1-8b's step-by-step openings at 8, 64 and 256 tokens |
| Report #16, §4.1, §4.2, §4.5 | valid-reply rates by model and seam; direction of the prompt-form effect; cost per decision |
| Reports #06, #07 and #08 | haiku rated strong at 2,000 tokens; qwen3.8-flash and gpt-5-nano falling back to the rule |
| Report #18, §1 and §8 (v3, §11 only) | llama-3.1-8b's usable rates by answer type; its failure types at T=1; agreement in direction with its official screens |

Jim and Claude have seen one sealed sub-study figure, as `PREREGISTRATION-ADDENDUM-1.md` discloses (Panel N). It is
not used here. *(v3: the analysts had in fact seen report #18's main-run results before llama's screens ran, as
report #18 §8 discloses. §11 now quotes the released results.)*

---

## 1. Summary

**We accept Kevin's proposal.** Keep gpt-4o-mini, gemma-3-27b and Jev. Add llama-3.3-70b-instruct,
qwen3-30b-a3b-instruct-2507 and gemini-2.5-flash-lite. Hold gpt-4.1-mini and gemma-3-12b in reserve. Leave the
prompts, the parser and the pass rule unchanged for every model on the proposed roster. llama-3.1-8b, mistral-nemo,
mistral-small-3.2-24b and claude-haiku-4.5 stay excluded under the registered rule.

**One caveat.** Thinking models are not excluded as a rule when they run under the structured-output fix (§5). This
adds a new, exploratory condition to the spec, so it needs Kevin's agreement. *(v3: Kevin deferred it to future work;
§11.)*

Findings:

1. **No exploratory failure involved hidden reasoning.** Every one of the 20 exploratory runs recorded 0 reasoning
   tokens. The script counted a missing count as 0, but each reply was capped at 8 tokens and none came back empty.
   That is independent evidence that no model spent its budget thinking.
2. **Haiku's failure is visible reasoning, not hidden reasoning, as far as the evidence goes.** Its 30 September
   preflight recorded 0 reasoning tokens, and the quoted failures are visible text. This is inferred, not observed:
   the screen's own call logs were not read. *(v3: Kevin's side reports the screen receipts; §11 item 5.)*
3. **"Reasoning-first habit" fits half the exploratory failures.** Four of the eight failing models opened with
   visible step-by-step text. The other four failed on format (out-of-range numbers, echoed option lines, bolded
   numbers) with no reasoning at all.
4. **Gemini is the proposal's one thinking-model risk.** It can think and must have thinking switched off.
   qwen3-14b's provider ignored that switch on 30 September. Gemini's switch has been shown only outside the
   harness.
5. **The harness handles thinking piecemeal.** We propose one general reasoning contract for every model (§6),
   released in the same harness tag as the new roster.

## 2. Terms

- **Hidden reasoning:** tokens a model spends thinking that are not part of the reply content. The provider reports
  them as `reasoning_tokens`, and they count against the output budget.
- **Visible reasoning:** step-by-step text in the reply itself ("## Step 1", "To maximize your earnings, you
  should..."). Report #12 F3 calls this a chain-of-thought preamble. Under an 8-token cap it is cut off before the
  number.

Kevin's note uses "reasoning" for the second. That is fair usage. The distinction matters because the two call for
different remedies.

## 3. What the battery says about thinking outputs

**Hidden reasoning needs budget.**
- In the canary, gpt-5-nano and qwen3.8-flash at `max_tokens=64` returned empty content, all 64 tokens spent on
  hidden reasoning. At 2,000 tokens both answered (CANARY-2026-09-20, finding 3).
- Budget is not always enough. In the in-loop run, qwen3.8-flash "mostly truncated at `max_tokens=1200`" and fell
  back to the rule, and gpt-5-nano fell back more often than the others on ZI (report #08, finding 3).

**Visible reasoning depends on the parser, the prompt and the model.**
- Under the strict first-token parser, a bigger budget did not help llama-3.1-8b. Its "## Step 1" openings persisted
  at 8, 64 and 256 tokens (report #12 F5). That was one probe, n = 6 per setting, on the schelling prompt.
- Under a last-integer parser at 2,000 tokens, llama-3.1-8b and mistral-nemo were legal 3 times in 3 (CANARY v2).
  So whether budget helps depends on the parser.
- In the same probe, qwen-2.5-7b, mistral-nemo and gpt-5-nano returned bare integers (report #12 F3).
- haiku was legal 3 times in 3 at 64 tokens in the canary, and was rated "strong" in the 2,000-token shadow battery
  (reports #06, #07). Its Experiment 1 failure is specific to the setting.
- Across the battery, the form of the prompt moved usability more than anything else varied (report #16 §4.2).
  - The role-framed "state a price" seam lowered every chat model; llama-3.1-8b fell to 0.28.
  - The neutral, described-option seams lifted llama-3.1-8b to 0.99–1.00.
  - Report #16 cannot separate framing from answer type, seam or the 8-token cap. Report #18 addresses that.

**Reasoning alone does not reach Experiment 1's bar.** gpt-5-nano had 2,000 tokens and no structured output. It
reached 0.874 on the role-framed seam and 0.936 on contentless dga (report #16 §4.1). Experiment 1's screen needs
about 0.975 (at most 6 unusable in 240). It also cost about 19 times qwen-2.5-7b, 47 times llama-3.1-8b, 126 times
mistral-nemo and 9 times Jev per decision (§4.5). Hidden reasoning without a constrained answer bought cost, not
usability.

## 4. The audit, claim by claim

**K1. Haiku and mistral-small "open almost every reply with reasoning" that the 8-token limit cuts off.**
Right about the mechanism, imprecise in scope.
- **Visible, not hidden.** For haiku, see §1 item 2 (preflight evidence: `k2_preflight_2026-09-30.strings.md`,
  lines 12 and 23). mistral-small-3.2-24b has no reasoning parameter at its endpoint, according to its snapshot.
- **"Almost every" fits haiku, not mistral-small.** Unusable replies out of 240:

  | Model | Temperature 1 | Temperature 0 |
  |---|---|---|
  | haiku | 216 | 217 |
  | mistral-small-3.2-24b | 114 (48%) | 154 (64%) |

  mistral-small fails more at temperature 0, so the opening is its most likely reply, not sampling noise.
- **What the prompt does.** Experiment 1's prompt tells the trader what it earns, and some failures echo it:
  - mistral-small-24b-instruct-2501, a different build from the screened 3.2-24b, opened all 7 failures with "To
    maximize your earnings";
  - phi-4 opened 4 of its 7 that way;
  - llama-4-scout's failures did not echo the prompt (6 of 7 open "## Step 1").

  This fits the battery's finding that the form of the prompt matters (§3). It does not show the prompt causes the
  openings, because there is no condition without it.

**K2. The exploratory failures "are mostly the same reasoning-first habit."** Half right. Failures by type, from
the reply files on the branch:

| Failure type | Models (unusable replies at stop) |
|---|---|
| Visible reasoning (4) | phi-4 (7/7), llama-4-scout (7/7), mistral-small-24b-instruct-2501 (7/7), nova-pro-v1 (7/7) |
| Format, no reasoning (4) | ministral-8b-2512 (7 out of range), mistral-medium-3.1 (7 out of range), ministral-14b-2512 (6 out of range, 1 bolded "\*\*3\*\*"), nova-lite-v1 (4 out of range, 3 echoed option lines such as "11: bid 65") |

Each failing model stopped at its 7th unusable reply, per the exploratory stopping rule.

The passing models had 16 misses:
- 13 were out-of-range numbers. Only 5 of these are prices on the grid (10, 15, ..., 110), so the proposal's "mostly
  a price" does not hold.
- 3 were visible prose: two llama-3.3-70b replies ("None of the options provided would allow me") and gemini's one
  miss ("Given that I value the unit at ").

**K3. Gemini with reasoning off.** Supported outside the harness, not yet inside it.
- **For:** 480 calls, 1 and 0 unusable replies, and every reply non-empty at 8 tokens.
- **Gap 1: snapshot.** The harness sends a reasoning setting only if the frozen snapshot of the endpoint lists one
  (`augment/backends/openrouter.py`, lines 689–690). No gemini snapshot exists yet, so this is Kevin's harness item 1.
- **Gap 2: honouring.** qwen3-14b's provider accepted the same off-setting and still produced 8–9 reasoning tokens
  per call (`experiments/harness/llm_uniformity.json`, note). §7 R2 makes the check a condition of entry.

**K4. qwen3-30b-a3b-instruct-2507.** Right as far as thinking goes.
- The 2507 instruct build has no thinking mode, and all 9 of its misses were out-of-range numbers.
- Its risk is margin: 5 and 4 unusable against a cutoff of 6.
- The slug must be the instruct build. The hybrid `qwen3-30b-a3b` would raise qwen3-14b's problem again.

**K5. No thinking model is proposed.** Consistent with spec A5 and the limitations as they stand. The caveat below
changes this going forward.

## 5. The caveat: thinking models under the structured-output fix

*(v3: Kevin deferred this to future work, not Experiment 1; §11 item 2. It is kept as the design's starting point.)*

**The fix.** The request carries a JSON schema whose answer field is an enum of the legal option indices, and the
endpoint constrains its output to that schema. A thinking model then reasons in hidden tokens and must emit a legal
index. It cannot reply with prose or an out-of-range number.

**The caveat.** A thinking model is not excluded as a rule if it runs under this fix and meets the conditions
below. Because Kevin's side has read battery results about reasoning models (A0), the condition is registered as
**exploratory**: it is outside the confirmatory family of contrasts and is reported descriptively.

**Conditions of entry**

1. **Support, plus a test of enforcement that can fail.**
   - The frozen snapshot must list `structured_outputs` for the pinned endpoint.
   - Most current snapshots list it, including gpt-4o-mini, haiku at Bedrock, gemma-3-27b, mistral-nemo,
     mistral-small-3.2-24b and gpt-5-nano at OpenAI. llama-3.1-8b at DeepInfra does not.
   - A legal reply cannot show that the endpoint enforced anything, since the model may simply have complied. So the
     preflight must also send schemas that exclude the model's likely answer, and check that the output still obeys
     them.
   - If the endpoint applies the schema by changing the prompt, that change must be recorded against the frozen
     prompt text.
2. **A declared, sealed budget.**
   - The profile seals an output budget and a reasoning effort from the declared values.
   - A reply cut off by the budget counts as unusable.
   - Report #08 shows budgets of 1,200 tokens can be too small, so the pilot measures actual use.
3. **Sampling settings meet A5, at temperature 1 only.**
   - Many thinking models accept no temperature or `top_p`. The value the provider fixes must be documented and equal
     to the standard, or the model does not enter.
   - Such a model has no temperature-0 profile, so the condition declares no temperature-0 variant, as Jev's does.
   - gpt-5-nano accepts neither setting. Its status under this condition is open until the fixed values are
     documented.
4. **The screen, plus an unconstrained companion count.**
   - Under the constraint, prose and out-of-range replies cannot occur. The registered panel and pass rule (at most
     6 unusable in 240) then mainly certify that the budget is large enough.
   - The same panel is therefore also run without the constraint, at the condition's budget, and that count is
     reported alongside. It is a descriptive measure of the model's own reliability, not an entry rule.
5. **Its own estimand.** A2's estimand is the model's untruncated sampled policy. Constrained decoding renormalises
   that policy over the legal answers. The condition states its own estimand, as Jev's does: "the model's sampled
   policy, with hidden reasoning, constrained to the legal options." It is analysed as its own condition, never pooled
   with the 8-token chat arms.
6. **Funding.** Under C4, production work needs a finite, positive allocation before the screen. The condition
   takes a provisional allocation from unallocated funds for the screen and pilot, and C4's amendment clause revises
   it after the pilot. The cost case for caution is §3's: 9 to 126 times the other models per decision in the
   battery.

**The parser.** A structured reply is a JSON object, which `parse_index` rejects. The condition needs one decode
step: read the answer field, then apply the unchanged range check. This is a parser change. It must be made
identically in the Python and JavaScript hosts, covered by fixtures, and re-pinned. Every model in the condition
shares it, and no other arm uses it.

**Spec sections affected:** A0, A2, A5, A6, A8, A10, A11 (declared parameters), A12, the limitations ("No reasoning
models"), the Appendix's parsing paragraph, B1, and C1–C4.

**Scope.** The fix constrains any model, not only thinking models; haiku at Bedrock also lists
`structured_outputs`. The caveat as Jim states it covers thinking models. Offering the condition to
visible-reasoning models such as haiku is a separate question (§9).

## 6. A general reasoning contract for every model

*(v3: Kevin accepted this contract (R5). The implementation departs from items 1 and 2 in five places, all going to
Kevin before the tag; see §11 item 7.)*

**Today's mechanisms are piecemeal.**
- No current profile sends a reasoning setting. "None" is recorded as a provider-fixed value for each chat model
  (`llm_uniformity.json`).
- The backend refuses to disable reasoning on an endpoint whose snapshot marks it mandatory, and refuses any
  reasoning setting the snapshot does not list (`openrouter.py`, lines 689–694).
- Reasoning tokens are checked only by per-model preflight scripts (`k2_preflight.py`, `k10_haiku_t0_check.py`,
  `k11_gemma_preflight.py`). Runs record the count and act on nothing.
- The parser removes one closed `<think>` or `<thinking>` block and code fences.
- The classifier has three failure labels (`empty`, `unparseable`, `out_of_range`), and `finish_reason` is not
  recorded.

**The proposed contract, applied to every model:**

1. **Derive the request.** Send the standard's reasoning setting whenever the endpoint's snapshot lists a reasoning
   parameter, instead of declaring it per model. This changes the requests of models that already pass, so every
   model is screened again under the new tag. Kevin's plan already rescreens all models (proposal §6.2).
2. **Verify every call.**
   - Pin, per provider, which usage field is authoritative for reasoning tokens.
   - Treat a missing count as a failure, not as 0.
   - Require `message.reasoning` and `reasoning_details` to be empty where reasoning is off.
   - Keep qwen3-14b's recorded responses as a fixture the check must fail.
   - A breach is a conformance failure, under A5's existing rule that a provider which does not honour a setting is
     not used. The affected run is void and is not resumed under that profile. The model is flagged, and the journal
     records the disposition.
3. **Classify every unusable reply.**
   - Record `finish_reason`.
   - Label each failure: empty at the budget (hidden reasoning), reasoning leak, visible reasoning cut off, out of
     range (flagging grid prices), echoed option line, or other.
   - This only labels; it does not change which replies count as unusable, so the pass rule and the frozen analysis
     are unaffected.
   - §4 would then come out of every screen automatically.

Outside the §5 condition, the strict parser stays as it is.

The contract changes `augment/backends/openrouter.py`, which is bound by digest to the uniformity manifest. Under A5
and B2.5, a code correction starts a new cohort. So the contract needs re-pinned digests, a new harness tag and new
screens for every model, including the three that passed. The roster change needs all of these anyway.

## 7. Revisions to Kevin's plan

- **R1. Restate the diagnosis** in proposal §2–3 and in the A8 record of excluded models.
  - Haiku and mistral-small-3.2-24b: "visible reasoning under the earnings prompt, cut off by the 8-token limit."
  - Give mistral-small's actual rates.
  - Split the exploratory failures into visible reasoning and format.
  - Before A8 records this, read the production call logs (reasoning tokens and, once recorded, `finish_reason`).
- **R2. Make gemini's reasoning-off a condition of entry.**
  - A snapshot listing the reasoning parameter.
  - A sealed off-setting.
  - A preflight showing 0 reasoning tokens and no reasoning content on every call.
  - The §6 per-call check throughout.

  If Google AI Studio does not honour the setting inside the harness, gemini leaves as qwen3-14b did. gpt-4.1-mini
  (0 reasoning tokens; 1 and 1 unusable) then fills the frontier role, leaving no closed Google model.
- **R3. Pin `qwen/qwen3-30b-a3b-instruct-2507` exactly**, and check the model string the provider reports.
- **R4. Release report #18 before the spec records A8.** *(v3: done, `c3910ee`; §11 item 4.)*
  - The sealing terms provide for release once llama's Experiment 1 screens are recorded (`SEALED.md`;
    `PREREGISTRATION.md`, "Contamination guard"). They now are, on the proposal branch. Jim holds the passphrase, and
    the disclosure is Kevin's.
  - Report #18 bears on R1 only indirectly. It studies llama-3.1-8b and mistral-nemo, not haiku or mistral-small. It
    does not use Experiment 1's prompt. And it varies the cap in two arms only (8 against 64 tokens), not as a full
    factor. *(v3: corrected from v2, which said it did not vary the cap.)*
- **R5. Release the §6 contract in the same harness tag**, and add the §5 condition to the next spec version (Kevin's
  v3.2) if Kevin agrees. *(v3: the contract is accepted; the §5 condition is deferred. How it is implemented: §11
  item 7.)*

## 8. What this report does not show

- **The official screens' raw replies.** The call logs for haiku and mistral-small are in the production directory.
  K1 rests on the proposal's quoted examples and haiku's preflight. *(v3: Kevin's side has reported on the receipts
  (§11 item 5). We still have not read them, and R1's step of reading them before A8 records the exclusions remains
  open.)*
- **Anything inside the harness for the new models.** No snapshot, preflight or screen exists yet for gemini,
  llama-3.3-70b or qwen3-30b-a3b-instruct-2507. *(v3: snapshots and a conformance probe now exist on branch
  `ac-harness-a12-v3`; see the approval request. No screen has run.)*
- **Any thinking model under §5.** No such run exists. The battery's gpt-5-nano ran without structured output, with
  reasoning at the provider default.
- **Temperature 1 in the battery.** The battery ran at temperature 0. *(v3: report #18's sub-study also ran
  temperature-1 arms; §11 item 6.)*
- **Report #18's results.** They were sealed when v2 was written. *(v3: released; §11 item 6.)*

## 9. Questions for Kevin

*(v3: Kevin answered all three; §11 items 2–4.)*

1. Do you agree to the §5 caveat as an exploratory condition, and to the spec changes it implies?
2. Should the §5 condition also be offered to visible-reasoning models such as haiku?
3. Report #18 is due for release now that llama's screens are recorded. Do you want it before spec v3.2 records A8,
   as R4 proposes?

## 10. Changes from v1

The draft was audited by three independent reviewers: technical accuracy against disk, presuppositions, and
consistency with the spec and sealing terms. Changes:

- **Terms.** v1 called Kevin's term "mislabelled." v2 uses "visible versus hidden reasoning."
- **K2 counts.** v1 split the failures 4 prose, 3 out-of-range, 1 mixed. v2 makes it 4 visible reasoning and 4
  format: nova-lite's "prose" replies were echoed option lines. v2 also adds the 3 prose misses among passing models,
  including gemini's.
- **K1.** Corrected the phi-4 count (4 of 7, not 7 of 7) and separated the two mistral-small builds.
- **Budget claims.** "Budget does not help" is narrowed to the strict parser and the tested model. v2 adds CANARY v2
  and report #08.
- **Prompt claims.** Report #16's confound between framing, answer type and cap is carried over. The claim that the
  prompt elicits the openings is downgraded to "consistent with."
- **Reasoning-token evidence.** The exploratory script counted a missing count as 0. v2 rests the claim on non-empty
  8-token replies as well.
- **§5.** Added:
  - the exploratory status;
  - an enforcement test that can fail;
  - no temperature-0 variant;
  - an unconstrained companion count;
  - a separate estimand;
  - a provisional allocation under C4;
  - the decode step treated as a parser change;
  - the full list of affected spec sections.
- **§6.** Corrected the account of the current mechanisms (no profile sends a reasoning setting; mandatory-reasoning
  refusal already exists). Added:
  - a missing count treated as a failure;
  - a fixture that must fail;
  - disposal of a stopped run;
  - the rescreen that a new cohort requires.
- **R4.** Corrected the sealing terms (release is due on recording, and Jim holds the passphrase). Narrowed what
  report #18 bears on.
- **Header.** Itemised the A0 disclosure, and noted that the screens are recorded only on the branch.

## 11. Decisions and later evidence (v3, 2 October)

1. **Kevin's reply.** Saved verbatim in [`19b-kevin-reply-2026-10-02.md`](19b-kevin-reply-2026-10-02.md). He accepts
   the roster (no change to the prompts, the parser or the pass rule) and revisions R1, R2, R3 and R5.
2. **Q1, the §5 caveat:** not for Experiment 1. Thinking models under the structured-output fix are worth testing
   as later work, and spec v3.2 will name it as future work. The design note is report #20
   ([`20-structured-output-thinking-models-design.md`](20-structured-output-thinking-models-design.md), draft).
3. **Q2, offering §5 to haiku:** not now.
4. **Q3, report #18:** released by baseagent-a0 with Jim's approval in `6072cf1` (merged in `c3910ee`), before spec
   v3.2 records A8, as
   R4 asked. See report #18 §8 for the terms, the integrity check and the disclosures for Kevin's A0 log.
5. **R1's evidence, as reported by Kevin's side.** We have not read these records, which are in the production
   directory.
   - All 2,880 chat-model receipts of the official screens carry a reasoning-token count, and none is above zero.
     2,880 is 6 chat models × 240 prompts × 2 temperatures.
   - Haiku's and mistral-small's failed replies all stop at the 8-token cap. Kevin's reply does not say how this was
     established. The receipts carry no `finish_reason`, so it presumably rests on the completion-token counts (our
     reading). `finish_reason` can be recorded only from `harness-a12-v3` on.

   §1 item 2's inference now rests on Kevin's side's report of the screen receipts, as well as on haiku's
   preflight.
6. **Report #18's bearing on R1.** This is descriptive: report #18 does not use Experiment 1's prompt.
   - **Answer type.** With a listed answer (a price from the grid, or a menu index), llama-3.1-8b was usable
     0.93–1.00 of the time at T=0 under every framing, against 0.20–0.65 for a free integer. At T=1 the figures were
     0.87–0.95 and 0.39–0.75 (report #18 §3.1).
   - **Failures under a menu at T=1.** On the nearest analogue to Experiment 1, a "market for one good" role with a
     menu, 10 of llama's 12 failures were format slips: 7 out-of-range numbers and 3 indices with a trailing period.
     The other two were 1 stated choice and 1 cut-off lead-in.
   - **Direction.** In both that analogue and llama's official screens, T=1 was worse than T=0: 4 then 12 unusable
     in the analogue, 1 then 15 in the screens (report #18 §8).

   This is consistent with treating llama-3.1-8b's exclusion as a format failure, distinct from haiku's and
   mistral-small's visible reasoning. But it comes from the analogue, not from llama's screen replies, and report #18
   §4 says it does not predict Experiment 1's own screen. mistral-nemo's failures have not been inspected.
7. **How R5 is being implemented** (plan `harness-a12-v3`). *(Updated 2 Oct, later: superseded by the approval
   request to Kevin, `Projects/AgenticCapital/integration/harness-a12-v3-approval-request.md`, item 7, which lists
   five departures from §6.)*
   - The request side keeps the existing manifest rule instead of §6.1's "derive the request". An approved
     `not_sendable_reason` stays the exception, as for haiku. So no request changes.
   - A "reports / doesn't report" flag per provider replaces §6.2's authoritative-usage-field pin. All four new
     providers are recorded as reporting, so the "missing count is tallied" departure noted earlier does not arise.
   - The qwen3-14b test fixture is built from its recorded token counts, since no raw responses were kept.
   - gemini's fixed `top_k` (64, per Google's Vertex documentation) triggers R2's fallback only if Kevin chooses it.
   - A breach halts the model's directory, not just the run.
   - The final design will be recorded in the `harness-a12-v3` re-pin document.
   - *(Later, 3–4 Oct.)* Kevin approved the five departures (AC-G1 item 7) and chose item 2(a), admitting gemini with
     `top_k` 64 recorded as a deviation (`kevin-reply-2026-10-03-ac-g1.md`). Jim then chose AC-G1b (b): a setting a
     provider's API lacks counts as off, and gemini's undocumented penalties are recorded as a deviation
     (`jim-decision-2026-10-04-ac-g1b.md`). The design is in `Projects/AgenticCapital/integration/harness-a12-v3-repin.md`.
