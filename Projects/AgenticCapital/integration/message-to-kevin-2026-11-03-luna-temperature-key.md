# Message to Kevin, 3 November 2026: Luna's temperature key

**Subject:** Re: Luna's temperature key: Luna can stay in Experiment 1 under v22, if you choose

Hi Kevin,

You were right about the cause. Luna's profile has no `temperature` key, and that gap came from our 0.2.8 entry, not from
anything on your side. I wondered whether a date-specific slug would fix it, and it wouldn't. The full findings are in the
attached report, `report-2026-11-03-luna-temperature-key.md`.

**Luna can be included in Experiment 1, but only under baseAgent 0.2.9 and configuration v22.** It can't produce results
under v21, because market runs refuse its profile there. The fix is one line: Luna's profile states `"temperature": null`,
as Haiku's does. The request Luna sends doesn't change, temperature is still not sent, and the other models' pins and v21
are untouched.

## What inclusion requires

1. **Your decision.** You decide as PI, and you confirm that nothing is in flight.
2. **The release.** I sign and publish 0.2.9. CI must pass on the exact commit, and the tag and wheel must match the
   reviewed values.
3. **v22 on `main`.** The earlier pins must still reproduce their approved values after the merge.
4. **A new approval from both of us.** My v21 advance approval doesn't carry over. You accept the amendment addendum or
   state your changes.
5. **`@security`'s clearance of the paid runs,** in its own log row, before the first paid call.
6. **The runs, in order.** A new cohort, one new screen, then the remaining stages, under the registered analysis code
   (`881628d9`), with no temperature-zero cells. The new cohort withdraws the v21 screen and keeps those records in
   `cohort1/`, with their spending still counted. The comparator block is generated under v22 after the last stage.
7. **Luna passing under the registered rules.** Its v22 screen has to pass and isn't repeated for a preferred result. Any
   other stop is your decision, as before.

Offline tests show that every stage accepts Luna, but they use fixture replies. They can't show whether Luna will pass its
screen or finish its paid stages, so inclusion depends on those real runs.

## How it would be reported

- The paper discloses the withdrawn v21 cohort and why it was withdrawn.
- Luna is reported as the amendment says: added after the first four models' results were seen, with its temperature
  recorded as OpenAI's documented default, not measured.
- Its contrasts are reported as not checked at temperature zero, because Luna has no temperature-zero variant.

## When Luna isn't included

- **You decline:** Luna ends as incomplete under v21 and is reported that way, with the reason.
- **Another fix is needed:** any further change to code, configuration, wheel or roster also ends Luna as incomplete. This
  exception to the rule I gave you covers only the temperature key.
- **A new dated model appears:** that's a stop for you. You can wait, end Luna as incomplete, or go ahead and record it as a
  departure.

## Two questions

1. Do you want to run Luna under v22, or end it as incomplete under v21?
2. Is anything still running or in flight on your side? I won't move `main` until you've confirmed nothing is.

If you go ahead, I'll sign and publish the release and put v22 on `main`, then tell you when it's ready. The steps are in
the attached `note-to-kevin-2026-11-03-v22-luna.md`, and the amendment addendum is
`AMENDMENT-T5-1-gpt-6-luna-addendum-v22-draft.md`.

Thank you for catching this and for pinning down the cause.

Best,
Jim
