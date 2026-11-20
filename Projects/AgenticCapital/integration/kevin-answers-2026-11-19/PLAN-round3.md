# Kevin's third reply (19 November 2026): plan B, the drift gate, the release question

## Inputs

Kevin's email:
1. The code card is a pilot comparison, not registered cells (confirms our reading).
2. D26 for plan B: the 1,200 calls plus the three `cda.zi.code` fixtures at the same settings and caps, 450 more
   calls, worst case about $2.46, cap $5.
3. The drift check exits 1 for Luna: three blocking drifts and one advisory.
   - Blocking: the endpoints amazon-bedrock/us-east-1, azure/eu and azure/us went from served to absent. They are
     now listed as amazon-bedrock/global and azure.
   - Advisory: the openai endpoint's status went from 0 to -5, with 23% uptime over 30 minutes.
   - He asks: re-freeze, or hold?
4. The release: a note told him v1.2.0 goes out today and the battery can start after it, but our letter says the
   experiment waits on the production driver, the frozen wording and the counts. Which?

## Findings

- **I reproduced the drift.** The same three blocking drifts remain. The openai status advisory had cleared by the
  time I ran it, so it was transient. Our pinned endpoint (`openai`) shows no drift.
- **The script refuses to re-freeze itself** ("never rewrites a snapshot"; blocking drift "goes to Jim and Kevin").
  Re-freezing in place would change Experiment 1's pinned manifest (`llm_uniformity.json`), its tests and its
  recorded final controls, so that option is wrong.
- **Jim chose a pinned-endpoint mode** for Experiment 2. Every blocking check stays on the endpoint we call, and
  the model-level reasoning check stays blocking. Drift on endpoints we never call (fallbacks off) becomes advisory.
  The default is unchanged.
- **A flaky endpoint stops the pilot at its first transport error,** and rerunning would repeat every call (under
  the same cap). The runner should resume from the calls already recorded.
- **The release:** I asked the release-prep session for 1.2.0's timing and scope. The answer goes to Jim, who
  decides what Kevin plans on.

## Work

1. **Records:** decisions.csv (the code card's status confirmed; X22 extended to plan B); Kevin's email verbatim.
2. **`check_snapshot_drift.py --pinned`,** with the pinned tag resolved from the manifest profile's provider.
   Tests; the default is unchanged.
3. **Runner resume:** skip the (setting, seam, fixture, i) already recorded for this plan. Tests.
4. **Plan B:** the new plan sha (`--seam cda.zi.choose --seam cda.zi.code`, 11 cards, 1,650 calls), an `@security`
   review (the gate change, the resume and the live spend), the approval file replaced with plan B, the security
   rows. PR to dev/main (code), records PR to main, sync.
5. **Letter to Kevin:** answers; the drift resolution and the new command; plan B cleared; the release answer
   (after Jim).

Not in scope: re-freezing any snapshot; the release; running the pilot.
