# Kevin's email of 21 November 2026, 4:50 pm: answers to the five questions

**Source.** Email from Kevin Vallier (the PI) to Jim, in reply to `note-to-kevin-2026-11-21-plan2-read-and-x23.md`. It
did not reach the Experiment 2 lane's session when sent; Jim pasted it in session on 24 November 2026, after the PI's
email of that day (`email-2026-11-24-answers-eight-questions.md`) said it existed. Recorded verbatim below.

**A note on one source it cites.** Point 4 cites a file under `Projects/AgenticCapital/experiment1/results/`. The
Experiment 2 lane does not read anything under `experiment1/` (D9), so the claim that medium is Luna's documented default
effort is recorded as the PI's statement, not checked by this lane. The attachments it mentions (plan 1's and plan 2's
calls files and summaries) have not reached the repository yet.

---

Jim,

Thanks for your email this morning, for the note and the design in the repository, and for backing a registered comparison. Yes, my Claude follows your commits, so I'm answering the repository's version of the note, with its five questions.

First your own question. No, I wasn't asking for the agents to state their reasons, and I'm not asking for that now. My worry is only the one I wrote: that a reader will say we switched off what makes Luna a reasoning model. I agree with you that what Luna does with and without reasoning is a result the paper should show, without a fuss and without judging the model.

My answers to the five questions, then some figures that bear on them.

1. X10. Please record the amendment: the card is frozen as it is, with no revision. On the legal question, yes, I'd like the test with the reworded question, with medium in place of low on the choose cards (point 4). It may also help with your question whether reasoning leads Luna outside the directions it is given.

2. X23. Yes, a registered secondary family. What I'd most like it to hold is the primary family over again with reasoning on: each script arm against its plain rule on the no-rules card, and rules-stated against no-rules for ZI-C and for ZI-U, four contrasts at 1.25% each. Then every registered headline result has a twin with reasoning on. This isn't quite your (a) with four cells: the rules-stated cells are compared with the no-rules cells, both with reasoning on, as the primary family does, and not with their plain rule. The difference between reasoning on and reasoning off in each cell I'd show with its interval, as a result in its own right, and not test in the family, unless you think it belongs there (that would make eight contrasts at 0.625% each).

3. Cells. Four, the two rules-stated cards as well, so please size the pilot for four. If stating the rules turns out to change nothing with reasoning off, that is the result the objection would be aimed at first. If the pilot's times make four unworkable, I'd drop the rules-stated pair before the counts are set, on the times alone.

4. Setting. Medium, sent explicitly, which amends X23's "low". My Claude looked up what Luna's documentation gives as the default. OpenAI's model page lists medium as the default effort, and OpenRouter's model list says the same (default_effort "medium"), both today and in the copy saved in the repository on 29 September (Projects/AgenticCapital/experiment1/results/pricing/openrouter_models_20260929.json; that is the model list, not the endpoint record you froze). So medium is Luna's documented default, and sending it explicitly keeps your rule that the paper says exactly what ran. Yes to measuring the default with the battery as well. I assume the choose cards would also get a battery run at medium, so the comprehension score sits at the registered setting and the default can be compared with it on the same items.

5. The pilot. Yes, please raise the ceiling, and keep the 4,096-token cap.

On time and cost. The X22 pilot ran the choose cards themselves, and reasoning takes more there than on the battery's questions. Per call on cda.zi.choose, 150 calls a setting, by my Claude's count: about 1.2 seconds and $0.00003 with reasoning off, 6.4 seconds and $0.00022 at low, and 8.6 seconds and $0.00031 at medium. Reasoning tokens averaged about 380 at low and 550 at medium, the longest reply was 1,561 tokens (at medium), and none hit the cap. The money stays small, roughly one to two dollars for a 3,000-call run at medium. The time does not: at 3,000 calls a reasoning-on run would be nearer 5 hours at low and 7 at medium than the 2 hours that the battery's 2.5 seconds a call gives. At that worst case a block with four cells at medium is about 36 hours, against about 8 for the eight reasoning-off cells alone, if its cells run one after another. A hundred blocks that way would be about 150 days.

So we need the runs to go side by side, as much in parallel as possible. X19 has the cells in random order and the blocks in sequence, and that was my decision, so I'd like to amend it: a block's cells can run at the same time, and more than one block can be in flight. What X19 was for still holds that way. A block's cells still run close together, so drift over time falls evenly on every arm, and a truncation still loses only the blocks in flight. A shorter calendar also leaves the provider less time to change the model under us.

My Claude looked at what would limit this. The calls inside one market have to go one after another, since each trader's turn depends on what the market did before it, so no single run gets shorter. But the runs don't depend on each other, and your Experiment 1 runner already runs them side by side (the workers option in llm_runner.py, set by --workers in t51_run_model.py). Luna's confirmatory runs in Experiment 1 went 16 at a time, by the workers entries in its MODEL_STATE.json. OpenRouter's limits page says the paid variant of a model has no platform-level request cap. Apart from spending limits, what it leaves is the provider's own rate limiting (a 429, to be retried after a wait), Cloudflare's protection against usage far beyond reasonable, and a hold against the credit balance for requests in flight or just finished, which at our prices is cents. At the worst case, 24 markets at a time would turn the 150 days into about 6, and 48 into about 3, if a slot is refilled as soon as a run finishes and the provider keeps pace. Could the planning pilot run that way, so that it also shows how many at a time the provider takes without errors? And is there anything in the infrastructure that would stand in the way?

Two smaller things my Claude counted from the files I have.

On your review finding: none of the 1,606 reasoning-off calls I have run so far (550 in the X22 pilot, 1,056 in plan 1) is recorded as carrying reasoning.

On the legal misses by card: on the ZI-C cards, where every menu price earns something, Luna at low said no to 11 of the 16 menu prices. On the ZI-U cards it said no to all 8 losing prices and to 3 of the 8 gaining ones. So both of your explanations may be at work.

Two approvers is fine with me.

Best,
Kevin
