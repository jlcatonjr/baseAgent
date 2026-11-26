# Mutation checks: E2-14 (25 November 2026)

Resumes with pauses (D3-07), the bound of 12 (X31), the planning pilot's parallel sets (X29, pending the PI), and a fault's result (D3-09). Fixes in PR #508 (merged as 0545e4e4).

Each mutant (`e2-14-mutants.py`) ran in its own `git archive` copy of 413e7937, the code of the merged head, against `tests/test_exp2_confirmatory.py`, five at a time. `BASE-noop` changes only a comment and must pass, so every failure below comes from its mutant. A count of `error` means a fixture crashed under the mutant: E01 because the plan refuses three pauses for one resume, E12 because the pilot runs where it should refuse. Those kills are valid but coarse.

| Mutant | Result |
|---|---|
| BASE-noop | SURVIVED |
| E01-one-resume | KILLED (38 error) |
| E02-no-pause | KILLED (1 failed) |
| E03-pause-not-interruptible | KILLED (1 failed) |
| E04-drain-no-pauses | KILLED (1 failed) |
| E05-sets-unlinked | KILLED (1 failed) |
| E06-breach-always-per-set | KILLED (1 failed) |
| E07-budget-per-set | KILLED (1 failed) |
| E08-interrupt-no-stop | KILLED (1 failed) |
| E09-blocking-wait | KILLED (1 failed) |
| E10-fault-result-lost | KILLED (1 failed) |
| E11-sets-contiguous | KILLED (1 failed) |
| E12-level-untied | KILLED (38 error) |
| E13-group-final-hidden | KILLED (1 failed) |
| E14-no-stop-event | KILLED (1 failed) |

14 of 14 killed; the baseline passes. Not mutation-checked: the `Budget` thread lock. On this platform `flock` already excludes a second open of the ledger file in the same process, so removing the lock is an equivalent mutant here; the lock guards platforms where `flock` is per process (@security 2).
