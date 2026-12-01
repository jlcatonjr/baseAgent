# Kevin's nine questions of 1 December 2026: findings and recommended answers

For Jim, before he replies to Kevin. Drafted by Claude (baseAgent), 1 December 2026, from the repository's records.
Not yet reviewed by the authors. Revision 2, after an independent audit of revision 1. The audit's findings and what each
changed are in `AUDIT.md` beside this file.

## 0. Basis and limits

**What was read.**

- **Kevin's draft.** The paper text is Kevin's Word file "Agentic Markets and Agentic Institutions" (Jim's copy, saved 30
  November; converted to plain text for searching). Kevin's message quotes sentences that this copy doesn't contain:
  "carried one added instruction" (§3.2), "the prompt tells each agent to maximize its own earnings" (§5), "asked each
  agent" (§5), and the Table 1 note's reference to Table 9. Nor does it contain his change to Table 2: its Jev row
  still reads "TypeSafe." His working draft is therefore newer than the copy read here. Items 1, 2, 3 and 8 are
  answered from the records, not from his exact text.
- **Code:** the prompt builder (`experiment1/sim/prompts.py`), the OpenRouter backends (`augment/backends/openrouter.py`)
  and the simulation's run measures (`experiment1/sim/ac_sim02.py`). Paths in this report are relative to
  `Projects/AgenticCapital/` unless they start with `augment/`, `experiments/` or `CHANGELOG.md`, which are at the
  repository root.
- **Run records:** every `*.result.json` directly under `experiment1/results/t51/<model>/` for the five reported
  models: 3,923 files, counting pilot, confirmatory and diagnostic runs. For Gemini that is cohort 3, the reported
  cohort. Its earlier cohort 2 (121 files, in the `cohort2/` subfolder) was not counted.
- **Analysis package:** `Statistics/review-response-2026-11-08/` (`reversed_menu.csv`, `descriptive_summaries.csv`).
- **Decision records:** Kevin's Luna proposal (`integration/kevin-proposal-2026-10-26-gpt-6-luna.md`, read from git
  commit `b7007584`; it is not in the current checkout) and the Luna admission record
  (`integration/decisions-2026-11-03-gpt-6-luna-admission.md`).
- **Citation record:** `references/verification/2026-11-07-manuscript-citations.md` and `references/bibliography.bib`.
- **Earlier analysis:** the 30 November menu-order report (`integration/menu-order-confound-2026-11-30/REPORT.md`).
- **Release history:** `CHANGELOG.md` and the git tags `v1.1.0` and `v1.2.0`.

**What was not done.** No run, no new statistic, no edit to the paper or to any record. No journal or reply text was
read.

**How the recommendations were chosen.** One rule throughout: the paper should say only what a record shows. Where
Kevin's text and a record disagree, the recommendation follows the record and names it. Where nothing shows a claim
either way, the recommendation is to cut the claim or mark it unverified, not to keep it on plausibility. Where the
choice is a matter of preference or commitment rather than fact (items 6, 8 and 9), the report says so and gives a
recommendation with its reason.

## Summary

| # | Kevin's question | Recommended answer | Basis |
|---|---|---|---|
| 1 | Was the maximize instruction in every prompt, or only Jev's? | Both texts are right: every prompt states the goal, and Jev's requests carried one more instruction. Make §3.2 say both. | Prompt code; Jev backend; run records |
| 2 | Were Jev and Luna in the reversed-menu check, and were they unchanged? | Yes, all five were checked. Their prices did change, but not enough to be flagged. Don't say "unchanged." | `reversed_menu.csv`; manuscript §4.6 |
| 3 | Jev's provider cell; Jev's temperature | "TypeSafe", not "OpenRouter": all five went through OpenRouter. Temperature: "Not applicable." | Backend code; all run records |
| 4 | Is Table 7's 2.3 the Gjerstad–Dickhaut trader? | Yes. Define "GD" in the note of any appendix table that shows it. | `descriptive_summaries.csv`; manuscript A.5 |
| 5 | Does the record support "Luna may rely more on reasoning"? | No. Cut it. Also correct the stated reason for adding Luna. | Run records; Luna proposal and admission record |
| 6 | Should we say we plan to release the data? | Jim's decision. Promise only what will happen; the journals' reply text needs a terms check. | Judgement |
| 7 | Is HPL-97-91 §5 the source intended? | Yes. Don't add HPL-97-141 unless someone reads it. §5 read on 1 December (`FOLLOWUPS.md` §1): supported. | Verification record; bibliography |
| 8 | Swap Tables 8 and 9, or call them A1 and A2? | Number appendix tables by their appendix; otherwise number by first mention. | Convention |
| 9 | Harness definition, term changes, cut paragraph | Option 1; accept the term changes; restore the paragraph as a present-tense footnote. Also: the Mesa claim needs a source. | Jim's §3.3; glossary; changelog and tags |

---

## Item 1. The instruction to maximize earnings

**Kevin asks.** §3.2 says each request to Jev "carried one added instruction, to choose the option that maximizes its
own earnings this period." §5 says "the prompt tells each agent to maximize its own earnings." Which is right?

**Answer.** Both. Every agent's prompt states the goal. Jev's requests carried a second instruction on top of it.

**Evidence.**

- **Every prompt states the goal.** `experiment1/sim/prompts.py`, line 59, inside `render()`, the one prompt builder
  for every agent and both prompt tiers: `"Your goal is to maximize your own earnings this period. ..."`. The line is
  unconditional, so it appears for buyers and sellers, with the rule on or off.
- **Jev received that same prompt.** `augment/backends/openrouter.py`, `JevBackend._request` (lines 958–962), sends the
  rendered prompt as the request's `state` and the prompt's option lines as the `criteria`.
- **Jev's request also carried an instruction field.** In the same backend, the request's
  `questions.choice.instructions` field holds the profile's `jev_instruction` (lines 932 and 953).
- **The text of that instruction.** Every Jev run record carries it under `model.jev_instruction`: "Choose the option
  that maximizes your own earnings this period, given the rules above."

**Justification.** Both of Kevin's sentences describe something the code does, so neither is wrong. The risk is a
reader taking §3.2 to mean that only Jev was told to maximize. The fix states both facts in one place.

**Wording note.** An earlier draft of this recommendation said Jev's interface "requires" a separate instruction.
`check_profile` (lines 936–940) shows only that *our* code requires the field to be set and non-empty. Whether
OpenRouter's decisions API itself requires it was not checked, so the wording says "takes."

**Recommended §3.2 text.** "Besides the goal stated in every prompt, Jev's decisions interface takes a separate
instruction, so each request to Jev carried one more: to choose the option that maximizes its own earnings this
period, given the rules above."

---

## Item 2. The reversed-menu check

**Kevin asks.** The text says the check "asked each agent," but names only GPT-4o-mini, Gemma and Gemini as changing
their price. Were Jev and Luna checked? If so, did reversing the menu leave their choices unchanged?

**Answer.** All five were checked. Jev's and Luna's prices changed less, and not enough to meet the flag. Their choices
were not unchanged, so the paper should not say they were.

**Evidence.** `Statistics/review-response-2026-11-08/reversed_menu.csv`. The diagnostic, as manuscript §4.6 and
Appendix A.7 item 5 describe it, is a registered check on 50 pilot states with the rule on, in the symmetric market.
Each state is asked twice with the menu in ascending order and once in descending order. Only states where all three
replies are usable count. The figures are the share of states where the price chosen agrees.

| Agent | Usable states | Same order | Reversed | Difference | p (exact sign test) | Flagged |
|---|---|---|---|---|---|---|
| GPT-4o-mini | 46 | 0.61 | 0.28 | 0.33 | 0.003 | yes |
| Gemma | 50 | 0.80 | 0.54 | 0.26 | 0.002 | yes |
| Gemini | 49 | 0.80 | 0.53 | 0.27 | 0.002 | yes |
| Luna | 50 | 0.60 | 0.42 | 0.18 | 0.078 | no |
| Jev | 50 | 0.94 | 0.86 | 0.08 | 0.219 | no |

- **Consequences barely change.** On the action's consequence (trade, stand or change nothing), agreement after
  reversal is 0.86 to 0.98 for all five. Only Gemma is flagged on it (p = 0.016).

**Justification.**

- **Why not "unchanged."** Jev's agreement falls by 0.08 and Luna's by 0.18. "Unchanged" would be false.
- **Why "not flagged" is the right term.** "Not flagged" is the registered rule's own outcome, and it claims no more
  than the test supports. Luna's p of 0.078 is near the line. With 50 states, the panel cannot show that order has no
  effect on Luna, only that the effect did not meet the rule.
- **Luna's baseline is low.** Luna's same-order agreement is only 0.60: it often picks a different price when asked the
  same question twice. The reversal effect has to be read against that.

**Related correction.** The 30 November copy of the draft says in §5: "There was only one menu order of the prices
… We always listed the prices from lowest to highest." That is true of the main runs, but it conflicts with this
diagnostic. Kevin proposed fixing it, and Jim's letter of 30 November agreed ("fix the 'one menu order' sentence as
you say"). Kevin's newer draft should be checked for it.

**Two limits on the wording.**

- **"Less" refers to the change.** Luna's agreement after reversal (0.42) is lower than Gemma's (0.54) or Gemini's
  (0.53). Its *drop* is smaller, because it starts lower.
- **Not every agent was stable on consequences.** Gemma's consequence agreement fell to 0.86, and it was flagged on
  that measure. An earlier draft of the recommended text said consequences "changed little for any agent." The audit
  found that wrong for Gemma.

**Recommended text.** "We asked each agent the same 50 states twice with the menu in its usual order and once
reversed. Reversing the order changed the price that GPT-4o-mini, Gemma and Gemini chose by enough to meet our
registered flag. It also changed Jev's and Luna's choices, by less, and not enough to be flagged. Whether an agent
traded, posted a quote or did nothing changed much less; only Gemma was flagged on that."

---

## Item 3. Jev's provider and temperature in Table 2

**Kevin asks.** §3.2 says we reached Jev through OpenRouter, so he changed the provider cell from TypeSafe to
OpenRouter. Should it read "TypeSafe, via OpenRouter"? Is "None recorded" still right for Jev's temperature?

**Answer.** Change the cell back to "TypeSafe" and say in the table note that all five agents went through OpenRouter.
For temperature, use "Not applicable."

**Evidence.**

- **All five went through OpenRouter.** The backend module has two endpoints, both OpenRouter's: chat at
  `https://openrouter.ai/api/v1/chat/completions` and decisions at `https://openrouter.ai/api/alpha/decisions`
  (`augment/backends/openrouter.py`, lines 88–89). Jev used the second; the other four used the first.
- **The Provider column names the upstream provider.** The run records' `model.provider` gives `openai` (GPT-4o-mini
  and Luna), `deepinfra/fp8` (Gemma), `google-vertex/global` (Gemini) and `typesafe` (Jev). Table 2's other cells
  already follow this. Writing "OpenRouter" for Jev alone would mix two kinds of entry in one column.
- **The chat agents were pinned by routing.** Their requests carry
  `provider: {order: [<provider>], allow_fallbacks: false, require_parameters: true}` (line 714).
- **Jev was pinned differently.** The decisions request carries no routing field. Instead, before any call,
  `check_profile` requires the pinned model snapshot to list exactly one TypeSafe endpoint for `typesafe/jev-1.13`
  (`pinned_endpoint`, lines 157–172).
- **Every run record names the expected provider.** Across the 3,923 result files, `served_by` is:
  - OpenAI / `openai/gpt-4o-mini` for all 770 GPT-4o-mini runs;
  - DeepInfra for all 672 Gemma runs;
  - Google for all 801 Gemini runs;
  - TypeSafe / `typesafe/jev-1.13-20260917` for all 940 Jev runs;
  - OpenAI for all 740 Luna runs.
- **Gemini's record is coarser than its pin.** "Google" is the name OpenRouter's snapshot gives every Vertex endpoint
  for this model (`global`, `eu`, `us` and others). So the record confirms Google served each call. It cannot by
  itself confirm the `global` endpoint. That rests on the routing pin with no fallback.
- **Jev's temperature isn't a missing value.** `check_profile` (lines 947–951) refuses any profile that sets
  `temperature` or `max_tokens` for Jev, because the decisions API takes no sampling or length settings. Every Jev run
  records both as null.

**Justification.**

- **Why "TypeSafe" over "TypeSafe, via OpenRouter."** "TypeSafe, via OpenRouter" is accurate. But it would imply the
  other four were reached directly, which they weren't. One note covering all five is both shorter and accurate.
- **Why not say all five were "pinned."** An earlier draft said every agent "was pinned to the provider shown." The
  audit of that draft found that only the chat agents are pinned by routing, so the note describes Jev separately.
- **Why "Not applicable."** "None recorded" suggests something was lost; in fact the setting cannot be sent. "Not
  applicable" says what happened. It is also distinct from Luna's "Not sent," where a temperature exists (the
  provider default) but was not sent.
- **"Google" versus "Google Vertex."** Table 2's "Google Vertex" follows the pin and needs no change. The paper note
  below doesn't claim more than the records show for Gemini, so it leaves out "every run was served by the provider
  shown."

**§3.2 as well.** Kevin's message reports that §3.2 says "we reached Jev through OpenRouter." If that sentence names Jev
alone, it implies the others were reached some other way. It should say that all five went through OpenRouter, or
leave routing to the table note.

**Recommended Table 2 note.** "All agents were reached through OpenRouter. Requests for the four chat agents were
pinned to the provider shown, with no fallback; Jev's went to its only endpoint, TypeSafe's. Jev's decisions
interface accepts no sampling settings, so no temperature could be set."

---

## Item 4. Table 7's 2.3 row

**Kevin asks.** Is the 2.3 price-error row the Gjerstad–Dickhaut trader? The text names it so in §§4.5 and 6, but no
appendix table says so directly.

**Answer.** Yes.

**Evidence.**

- **The figure.** `Statistics/review-response-2026-11-08/descriptive_summaries.csv`, row `control|v16|lopsided|5|GD`,
  metric `abs_err`: mean 2.33 over 1,000 runs (95% interval 2.23–2.43). It is identical in all five benchmark blocks
  in the file (v15, v16, v19, v20 and v22).
- **The zero-intelligence row checks out too.** The same file gives ZI-C at 11.79, Table 7's 11.8.
- **"GD" is the Gjerstad–Dickhaut trader.** Manuscript Appendix A.5 defines it: "GD, a grid-based adaptation of
  Gjerstad and Dickhaut's (1998) acceptance-belief … approach."
- **The caption is right.** `abs_err` is, for each run, the distance between the run's trade-weighted mean price and
  the competitive midpoint (`experiment1/sim/ac_sim02.py`, lines 834–847). Table 7's figures are means of that
  quantity over runs, which matches its caption, "distance of the mean trade price from the competitive midpoint."

**Justification.** Kevin's concern is that the label rests only on the main text. The appendix tables use the code
"GD", defined once in A.5. A note in each table that shows GD makes the table stand on its own. This is better than
renaming GD in every appendix table, which would change tables the reporting scripts generate.

**Recommended action.** Add "GD = Gjerstad–Dickhaut trader (Appendix A.5)" to the note of each appendix table that
shows GD.

---

## Item 5. "Luna may rely more on reasoning"

**Kevin asks.** Does the record support "Luna may rely more on reasoning than the other models"? If not, should we
cut it?

**Answer.** No record supports it. Cut it. A second sentence in the same paragraph also conflicts with the record.

**Evidence.**

- **Luna ran with reasoning off.** Every Luna run record has `model.reasoning = {"effort": "none"}`. Gemma and Gemini
  have `{"enabled": false}`. GPT-4o-mini and Jev carry no reasoning setting. So "as we did for Gemma and Gemini" is
  correct.
- **Nothing compares reasoning on and off in the study.** No study run of Luna had reasoning on, and no analysis compares
  the two. Two probes outside the study bear on it, and neither measures market behaviour:
  - Kevin's exploratory check of 26 October, in his proposal, sent the 240 screen prompts with a 1,024-token limit.
    With effort `none`, 0 of 240 replies reasoned. With effort `minimal`, all 240 did, averaging 290 reasoning
    tokens.
  - His capped probe of 2 November, cited in the admission record, found 240 of 240 replies usable at the study's
    8-token limit, with no reasoning reported.
  - Together they show that Luna reasons when allowed to. They don't show that its trading would differ with reasoning
    on.
- **The draft states the reason for adding Luna three ways.**
  - §3.4: "We added Luna late because we wanted to see how a more recent model would perform (section 5)."
  - §5: "we added it anyway to see how a more recent model would behave."
  - §5: we added Luna after the first four's results because "those four exhibited errors we were not sure a more
    recent model would replicate."

  The first two fit the records. The third does not. Two records state the reason:
  - **Kevin's own proposal** of 26 October (`kevin-proposal-2026-10-26-gpt-6-luna.md`, commit `b7007584`) gives his
    aim ("I don't want them to reason, I just don't want to not use their intelligence just because they might
    reason"), currency ("OpenAI's current small model"), the format check, and cost. Its disclosure item says the
    reasons are "the model's currency and this format check, not those results." The file is no longer in the
    working tree, so it was read from git commit `b7007584`. The independent audit could not run git and marked it
    uncheckable; it was re-read for revision 2.
  - **The admission record** of 3 November (`decisions-2026-11-03-gpt-6-luna-admission.md`, item 4) repeats that:
    "The reasons are the model's currency and the format check, not those results."

**Justification.**

- **Why cut the reasoning sentence.** It is a claim about Luna's dependence on reasoning that no study run tests. The
  26 October probe shows that Luna reasons readily when allowed to, but not that its choices depend on it. Under the
  paper's own standard (claims scoped to evidence), it should go. The fair point behind it is that results with
  reasoning off may not show how Luna behaves with reasoning on. That can be kept as a limit.
- **Why correct the stated reason.** The paper discloses that Luna was added after the first results. That disclosure
  is only useful if the stated reason matches the reason recorded *before* Luna ran. As drafted, the reason ties the
  addition to the results, which is the very concern the disclosure is meant to answer. It also conflicts with the
  draft's own §3.4.

**Recommended text.** "We ran Luna with reasoning off, as we did Gemma and Gemini. We added it because it is a current
model that answers in the required format with reasoning off; we chose it after seeing the first four agents' results,
but not because of them. Our results do not show how Luna behaves with reasoning on."

---

## Item 6. Data and code availability

**Kevin asks.** The statement says there is "currently no public data archive." Are we planning to release the
specification, frozen plans, run journals and analysis output? If so, should we say so?

**Answer.** This is Jim's decision, not a matter of record. The 30 November copy of the draft already adds "We plan to
release the specification, frozen plans, run journals and analysis output." The recommendation is to promise only
what will happen.

**What bears on it.**

- **Low-risk items.** The specification, frozen plans and analysis output are our own documents.
- **The journals.** They hold the models' reply text. Whether a provider's terms allow republishing outputs was not
  checked for OpenAI, Google, DeepInfra or TypeSafe.
- **"Plan to" versus "will."** "Plan to" commits to nothing checkable. "Will be released on publication" is stronger
  and is what a referee will read as a commitment.

**Justification.** A data statement is a commitment the journal and readers may hold us to. Splitting what is certain
from what depends on terms keeps the statement true whatever the terms check finds.

**Recommended text, if Jim agrees.** "On publication we will release the specification, the frozen plans and the
analysis output. We will release the run journals as far as the model providers' terms allow."

---

## Item 7. Cliff and Bruten (1997)

**Kevin asks.** We cite their asymmetric-market result (§5 of their report) from HPL-97-91. Their "Zero Is Not Enough"
report (HPL-97-141) states the same result. Is HPL-97-91 §5 the source intended?

**Answer.** Yes.

**Evidence.**

- **HPL-97-91 is the version checked.** The verification record of 7 November (`references/verification/
  2026-11-07-manuscript-citations.md`) inspected its cover: Cliff and Bruten, HP Laboratories Bristol, HPL-97-91,
  August 1997, with the scan's SHA-256.
- **What the record verified about §5.** It found that "the cover abstract supports the asymmetric-schedule motivation"
  and that "contents place the critique in Section 5." Its visual check of the body covered printed pp. 80–82, within
  Appendix A.4.2 (pp. 80–83, the learning-trader code), not §5.
- **The same report supplies the learning traders.** The bibliography entry (`CliffBruten1997HPL9791`) and manuscript
  A.5 cite §§6.1–6.2 and Appendix A.4.2 of HPL-97-91 for the three learning traders.
- **HPL-97-141 is not in the record.** It is not in the bibliography and was not checked.

**Justification.**

- **Why keep HPL-97-91.** One verified report supports both uses, so a second citation adds nothing.
- **Why not add HPL-97-141.** Adding it without reading it would break the project's rule against unverified
  references, even though Kevin may well be right that it states the same result.
- **What was still unverified before 1 December.** The record establishes that §5 is where the report says the critique is, not that §5
  says exactly what our sentence attributes to it. Someone should read §5's pages before submission.

**Recommended action.** Keep the citation. Before submission, read HPL-97-91 §5 and check our sentence against it.

**Done, 1 December 2026** (`FOLLOWUPS.md` §1). §5 (printed pp. 27–38) was read from the same scan.

- **The manuscript's "can produce" is supported.**
- **Kevin's "miss … if supply and demand are not symmetric" is supported in substance, but slightly overstated.**
  §5 says "in general," with special cases where the mean equals P₀. Suggested wording: "generally miss … when
  supply and demand are not symmetric."

---

## Item 8. Appendix table numbers

**Kevin asks.** The Table 1 note cites Table 9 before §3.6 cites Table 8. Should we swap the two numbers, or call them
Appendix Tables A1 and A2?

**Answer.** If the tables are in an appendix, number them by that appendix (for example D1 and D2). If they stay in the
main sequence, number them by first mention, which means swapping 8 and 9.

**Basis and limits.** The 30 November copy has only Tables 1–7. It has a §3.6 ("Analysis"), but no Table 8 or 9 in
it. So where Tables 8 and 9 sit in Kevin's newer draft could not be checked.

**Justification.**

- **Why number by appendix.** Tables in an appendix are conventionally numbered by that appendix. Their numbers then
  stay fixed when main-text tables are added or moved, so a cross-reference from the main text can't go stale.
- **Why not "A1 and A2."** "A1 and A2" would be correct only if both tables are in Appendix A. The manuscript's
  appendices run A to D, and in the 18 November manuscript A, B and D each hold tables. So "A1 and A2" fits only if
  both tables sit in Appendix A.
- **Why first-mention order otherwise.** A reader meets Table 8 before Table 9.

---

## Item 9. The harness (Jim's §3.3 text)

**Kevin asks.** (a) Which glossary definition of "harness": Option 1 (the software that sets the menu and records
replies) or Option 2 (that software with the rules it enforces)? (b) Are his term changes in Jim's text all right?
(c) Should the cut paragraph on future releases come back as a footnote?

### (a) Definition: Option 1

**Evidence.**

- **Jim's §3.3 describes software.** It says the harness "can determine the acceptable menu, or range, of response
  forms," fails a turn on a nonconforming reply, and records each reply in an append-only journal.
- **Kevin's own glossary already recommends Option 1.** It says Option 1 "keeps the harness (how the rules are applied)
  distinct from the institutions (the rules themselves)."
- **The paper's argument is subtler than a clean split.** It says the harness/parameter distinction is "thin" (§§1–2),
  and that the agent that doesn't keep the no-loss rule itself "needs the harness." Read alone, that phrase casts the
  harness as supplying the rule, which leans toward Option 2.

**Justification.**

- **Why Option 1 still fits better.** The paper's claim is that *where* a rule sits (inside the agent, or imposed from
  outside) varies by agent. To say that, the paper needs one word for the rule and another for the machinery that
  imposes it. Under Option 1, "needs the harness" means "needs the rule imposed by the harness," which is what the
  paper means. Under Option 2, the harness would *be* the rule, and the sentence would lose the contrast between
  imposing a rule and holding it.
- **The audit's correction.** An earlier draft said Option 2 would "blur the very distinction the paper draws." That
  overstated the paper, which itself calls the distinction thin.
- **A wording fix to go with it.** If Kevin adopts Option 1, "the second needs the harness" could read "the second
  needs the harness to impose it."

### (b) Term changes: accept them

**Evidence.** Kevin's changes are:

- "model object" and "the model" (meaning the simulation) to "the simulation";
- "the LLM model" to "the model";
- "model performance" to "performance";
- "LLM-agents" to "LLM agents";
- cutting "In Experiment 1."

The first four follow his glossary's rule (A.1) that "model" means the LLM an agent consults and "the simulation"
means the agent-based model. The cut follows from the paper not numbering its experiments.

**Justification.** None of the changes alters what a sentence claims; they remove an ambiguity in the word "model."
The cut of "In Experiment 1" loses nothing, since the paper reports only that experiment.

### (c) The cut paragraph: restore it as a present-tense footnote

**Evidence.**

- **Jim's original wording was not found.** It is not in the repository or in the 30 November copy, which records only
  that it mentioned "the _run reference, the decision seam, WebAssembly and ENDO.js."
- **The features already exist.**
  - **Script mode.** The annotated tag `v1.2.0` (20 November 2026) contains `augment/script/` (11 files; absent from
    `v1.1.0`), and its changelog has a `[1.2.0] - 2026-11-20` section. That is the experimental script mode, in which
    an LLM-augmented agent is handed the script its coded twin runs.
  - **Why `main` disagrees.** The tag sits on a release line that `main` doesn't yet contain. So `main`'s
    `CHANGELOG.md` still lists script mode under "Unreleased", and its version reads `1.2.0.dev0`. That is why the
    audit, reading only the working tree, could not confirm the release.
  - **Endo.js and WebAssembly.** The Endo.js core (`ports/endojs/`) and the WebAssembly builds (`wasm/`) are in the
    repository and appear in the 1.1.0 changelog entries.
- **Experiment 1 used none of them.** Manuscript A.11 lists baseAgent 0.2.3 (GPT-4o-mini and Jev), 0.2.6 (Gemma),
  0.2.7 (Gemini) and 0.2.9 (Luna). The v15 benchmark traders ran under 0.1.0.

**Justification.**

- **Why the tense matters.** An earlier draft of this recommendation phrased the footnote as "later releases will add …"
  The audit found that wrong: the features exist now. A footnote should say what exists, and that this paper's runs
  didn't use it.
- **Spelling.** The project spells it "Endo.js."
- **Why a footnote.** It tells readers the harness is a general tool without taking main-text space from the
  economics.

**Recommended footnote, for Jim to check against his own paragraph.** "Our experiments used early versions of
baseAgent (Appendix A.11). The framework also has an Endo.js core and WebAssembly builds, and version 1.2.0 adds an
experimental script mode, in which an LLM agent is given the decision rule its coded counterpart runs."

An earlier draft gave the range "0.2.3–0.2.9." The audit found that this implies 0.2.4, 0.2.5 and 0.2.8, which no
cohort used, and leaves out the benchmark traders' 0.1.0. Pointing to A.11 avoids both problems.

### Added flag: the Mesa claim (checked against the source; see `MESA-REVIEW.md`)

The introduction's four sentences on Mesa and Mesa-LLM were checked against Mesa-LLM's source: release `v0.3.2` and the
development branch. The full review is in `MESA-REVIEW.md` beside this file.

- **Accurate.** Mesa-LLM builds on Mesa, and a Mesa agent holds a reference to the whole simulation.
- **Overstated: "path of escape."** The LLM cannot leave the set of tools it is offered.
- **Inaccurate: "if malicious code is injected."**
  - Mesa-LLM never runs the LLM's output as code. Tool arguments are parsed as JSON and filtered.
  - Injected code would defeat baseAgent's Python core too, so the clause marks no difference between the frameworks.
- **The real, checkable difference.**
  - Tools can be handed the whole agent, and so the simulation.
  - In the current release, every LLM agent gets world-changing tools by default: teleport anywhere, and write into
    any agent's memory and so into its prompt.
  - So misleading text, not code, can act on the simulation, and can spread from one LLM agent to others.
  - The development branch makes tools opt-in. That is unreleased, and enforced only by convention.

**Recommendation.** Replace the four sentences with the text in `MESA-REVIEW.md` §5. Add its version footnote and
the two references in §6.

### (d) Jim's §3.3, held to the same standard

The Mesa review asks that a claim about another framework say only what its code shows. The same test, applied to our
own §3.3 against Experiment 1's simulation (`experiment1/sim/ac_sim02.py`), supports it, with two exceptions.

**What holds.**

- **The trader's endowment.** Each LLM trader's endowment holds a decision capability bound to that trader, and its own
  model access (lines 28–37, 386 and 413).
- **The LLM's reply.** It is parsed into one option from the computed menu, or treated as unusable, in which case
  "the trader submits nothing." That matches "No agent output is executed" and the failed-turn sentence.

**Exception 1: "securely provide inputs only through the views granted to each agent."**

- The grants are real, but in Python they are a design discipline, not an enforced boundary. The code itself says so
  (`Exp1Decision` docstring, line 303: "Discipline in Python, as baseagent/capability.py states").
- **Suggested fix:** drop "securely."
- **Optional sentence:** "In Python these grants are a design discipline rather than an enforced boundary; what
  confines the model here is that its reply can only select from the menu."

**Exception 2: "who has only read access to the simulation's states."**

- The trader also holds a market handle and submits the quote the LLM chose (lines 28–29: "besides its market handle
  and its views").
- What has no access is the LLM. Its reply is only an index.
- **Suggested fix:** "The trader sees the market only through its own views and can submit only the option chosen;
  the model itself has no access to the simulation."

**Why.** If the paper corrects its claim about Mesa-LLM but leaves these two, it applies a stricter standard to the
other framework than to its own.

---

## What this report does not settle

- Kevin's newer draft was not read; items 1, 2, 3 and 8 should be checked against it.
- HPL-97-91 §5: read on 1 December 2026 (`FOLLOWUPS.md` §1); HPL-97-141 still unread (item 7).
- The providers' terms for republishing reply text were not checked (item 6).
- Jim's original future-releases paragraph was not found (item 9c).
- The Mesa-LLM review rests on reading the source, not on running it (item 9, added flag). Both references were
  verified and entered in the bibliography on 1 December 2026 (`FOLLOWUPS.md` §2).
