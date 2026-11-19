# Round 2, 19 November 2026: the operator's caveat and the PI's answers

**Relayed:** by Jim in session, 19 November 2026. **Recorded in:** `../remaining-items-2026-11-16/decisions.csv`.
The text below is the two emails as received (addresses omitted).

---

## Jim to Kevin and John, 06:15

I should note as a caveat that we are moving away from the baseline measure by requesting strategic behavior. I do think the result will be more interesting this way, though we are skipping ahead by changing the rule:

> "My ruling: choose. It is the question you asked, put to the model directly: choose the price you expect to give the trader the highest earnings. It also keeps what makes the script design worth running: The card is still the rule's real code. The model sees exactly what a ZI trader has, the draw included, so the contrast with the rule arm shows what an objective adds to that information (§4.1). The card stays bound to the running code by its hash, with no transformation added. Both of your X20 controls still work. The obedient replay (X20a) can execute the card, and the placebo (X20b) returns the rule's own value under aligned draws. Under hole the card's code no longer runs, so we would lose X20a. code asks the wrong question. It is the reading §4.7 warns against: it measures how well a model imitates a random draw, not how it trades"

## Kevin to Jim and John, 08:25

Jim,

Thanks for all of this. Answers below, a line each.

X21: choose, agreed. On your caveat, I agree we are asking for strategic behavior now, and I think it is the right call. The baseline stays in the design as the plain ZI-C and ZI-U rule arms, and with both card types in the pilot we get a small look at what the code reading would have shown.

X22, D26 approval: I approve the reasoning pilot as you describe it, with the choose cards included: the five tool-free cda.zi fixture cards on the no-rules wording plus their choose versions, Luna via OpenAI with fallback off, reasoning effort none, low and medium, 50 calls per card per setting, output caps of 64, 4,096 and 4,096 tokens, total worst case about $1.79, within the $5 cap.

Q1 (X4b): I adopt your criterion. The probe meets it, so X4b is aligned.
Q2 (neutral variant): identifiers and the prose words that cue double auctions, as the prototype does. The point of X7 is to remove anything that cues that literature, and the prose words cue it as much as the names.
Q3 (X16): two-sided. We don't know in advance whether the LLM arm beats or trails its rule, or whether stating the rules helps or hurts.
Q4 (X12): yes, the frozen snapshot, the drift check before each stage and the per-reply check meet my intent.
Q5 (X6): defer, reason: with Luna the only model, "the models that pass" has nothing to select. For now, report Luna's comprehension score per item type beside the uniform-guess baseline, and set a pass rule in the registration that adds models.
Q6 (X20, reversed cells): yes, the twin holds the same descending menus, so the exact-match check compares like with like.

The ZI-U finding is useful: test 2 then rests on the LLM arm alone, which is fine.

One small thing: your note says release 1.1.2 and the letter says v1.2.0. Which is it?

Best,
Kevin
