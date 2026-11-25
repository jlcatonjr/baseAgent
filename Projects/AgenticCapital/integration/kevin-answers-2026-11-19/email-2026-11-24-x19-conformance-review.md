# Kevin's email of 24 November 2026 (night): the merged runner read against X19

**Source.** Email from Kevin Vallier (the PI) to Jim, pasted by Jim in the Experiment 2 lane's session on 24 November
2026. Recorded verbatim below.

---

Thanks for building this so fast, and for taking the wording as I wrote it. My Claude read the merged runner (dev/main at 464d757c) against each clause of X19. On the paths it traced, the scheduler and the confirmatory gate do what the wording says. Here is where it found the two coming apart, in case it's useful before the plans. Line numbers are in ac_sim_exp2.py unless I say otherwise.

1. The drain's worst case (line 1369) is the larger of the longest run and the open blocks' runs divided among the workers. With runs handed out as workers come free, the finish can be as late as about the sum of the two. Eight equal runs on three workers take three run lengths, and the formula gives 2.67. So a limit can pass the readiness check and still be up to a run short.

2. The limit is checked only when a run asks for its next call (line 1126). A drain whose last calls are already out when the limit passes ends as a normal drain.

3. In the pilot, a cost above its reservation stops nothing: Budget.settle in _paid_pilot.py only records it. The pilot's mean and variance take every finished run, including runs in abandoned blocks (lines 1290 to 1295). And pilot_run has no check that I have ruled before it starts again, as confirmatory_run has (line 1576).

4. Breaches are kept as a list of reasons, with no count by cell. summary.json is rewritten by each invocation, so an earlier stop's breaches leave it. A breach found only at a resume (check_resume, lines 1102 to 1111) raises without joining the list.

5. Whether a block was in flight at a full stop is judged when its last result is processed (line 721), so a block whose last run ended just before another run's stop can be marked abandoned.

6. Nothing yet computes the blocks complete in both families. The rule is in STOPPING_RULES as text only (line 1338).

7. In tests/test_exp2_confirmatory.py, one assert in test_stops_escapes_lost_runs_and_the_pilot has the form "A and B or C", so its lost_cause check is skipped when the status has the integer key.

It also found no test for a block that is complete for one family before a full stop but still in flight, for the cost and provider-change stops with runs side by side, or for a real run passing the drain's limit.

None of this is urgent, since nothing runs until a plan is approved.

Kevin
