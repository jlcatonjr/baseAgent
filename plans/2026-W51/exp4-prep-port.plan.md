# Experiment 4 prep: port the runner battery code to main, records private (2026-12-15)

- The multi-agent (agentteams runner) prep ran on `feat/agentteams-runner-live-pilot` with the operator's own key,
  under the prep plan's rule: own key up to $10, PI approval above that. Own-key spend stays under $10.
- That branch shares no history with `main` and holds plan files that report outcomes. baseAgent is public.
- Operator decision (picker, 2026-12-15): move the readouts to the private repository, port the code without them,
  and delete the public branch after confirmation.
- The capped re-run launcher stays private (`experiment4/prep-2026-12/`); its run already happened (15 Dec).
