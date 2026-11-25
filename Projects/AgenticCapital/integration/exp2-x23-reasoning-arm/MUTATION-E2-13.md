# E2-13 mutation check

Each mutant is applied to a `git archive` copy of the commit named, re-initialised as a git repository, and its named tests run with Python 3.13. Definitions: `e2-13-mutants.py` (id, file, original text, mutated text, tests).

| mutant | commit | result | pytest |
|---|---|---|---|
| C01-no-drain | 364dfdcf | KILLED (2 failed) | 2 failed, 18 passed in 320.63s (0:05:20) |
| C02-second-breach-no-stop | 364dfdcf | KILLED (1 failed) | 1 failed, 19 passed in 987.64s (0:16:27) |
| C03-open-while-draining | 364dfdcf | KILLED (3 failed) | 3 failed, 17 passed in 1008.09s (0:16:48) |
| C04-breached-run-not-refused | 364dfdcf | KILLED (1 failed) | 1 failed, 19 passed in 996.17s (0:16:36) |
| C05-no-deadline | 364dfdcf | KILLED (1 failed) | 1 failed, 19 passed in 999.98s (0:16:39) |
| C06-verdict-not-thread-local | 364dfdcf | KILLED (1 failed) | 1 failed, 19 passed in 991.78s (0:16:31) |
| C07-unset-verdict-open | 364dfdcf | KILLED (1 failed) | 1 failed, 19 passed in 939.31s (0:15:39) |
| C08-abandoned-counts | 364dfdcf | KILLED (1 failed) | 1 failed, 19 passed in 848.48s (0:14:08) |
| C09-permit-shared | 364dfdcf | KILLED (1 failed) | 1 failed, 28 passed, 1 warning in 1.50s |
| C10-no-backoff | 364dfdcf | KILLED (1 failed) | 1 failed, 19 passed in 839.01s (0:13:59) |
| C11-cap-no-stop | 364dfdcf | KILLED (2 failed) | 2 failed, 18 passed in 842.30s (0:14:02) |
| C12-bounds-open | 364dfdcf | KILLED (1 failed) | 1 failed, 19 passed in 846.05s (0:14:06) |
| C13-no-restart-check | 364dfdcf | KILLED (1 failed) | 1 failed, 19 passed in 821.58s (0:13:41) |
| C14-escape-no-stop | 364dfdcf | KILLED (1 failed) | 1 failed, 19 passed in 838.05s (0:13:58) |
| C15-pilot-breach-drains | 364dfdcf | KILLED (1 failed) | 1 failed, 19 passed in 553.21s (0:09:13) |
| C16-drain-limit-unchecked | 0fc9bf29 | KILLED (1 failed) | 1 failed, 20 passed in 388.50s (0:06:28) |

16 of 16 killed. C09 was first defined wrongly (it shared nothing and survived at cac355a6); it was redefined to replace the thread-local store with a shared object, and is killed.

## The PI's conformance review (25 November 2026)

The C-set above and the R-set for the review fixes (`e2-13-review-mutants.py`), all run on 483a9a7c, the merged head of PR #499. Each mutant ran in its own `git archive` copy against `tests/test_exp2_confirmatory.py` (C09: `tests/test_spend.py`). Five ran side by side. `BASE-noop` changes only a comment and must pass: it shows that the tests are stable under that load, so every failure below comes from the mutant. C05 is redefined as C05b, R04 as R04b and R10 as R10b, because the code they targeted changed. A count of `()` means the review fixture crashed under the mutant, so every test reading it errors: a kill, but a coarse one.

| Mutant | Result |
|---|---|
| BASE-noop | SURVIVED |
| C01-no-drain | KILLED () |
| C02-second-breach-no-stop | KILLED (1 failed) |
| C03-open-while-draining | KILLED (4 failed) |
| C04-breached-run-not-refused | KILLED (1 failed) |
| C05b-no-deadline | KILLED () |
| C06-verdict-not-thread-local | KILLED (1 failed) |
| C07-unset-verdict-open | KILLED (1 failed) |
| C08-abandoned-counts | KILLED (6 failed) |
| C09-permit-shared | KILLED (1 failed) |
| C10-no-backoff | KILLED (1 failed) |
| C11-cap-no-stop | KILLED (2 failed) |
| C12-bounds-open | KILLED (1 failed) |
| C13-no-restart-check | KILLED (2 failed) |
| C14-escape-no-stop | KILLED (1 failed) |
| C15-pilot-breach-drains | KILLED (2 failed) |
| C16-drain-limit-unchecked | KILLED (1 failed) |
| R01-drain-max | KILLED (2 failed) |
| R02-no-watchdog | KILLED (1 failed) |
| R03-pilot-no-settle-halt | KILLED (1 failed) |
| R04b-pilot-estimate-abandoned | KILLED (1 failed) |
| R05-pilot-no-restart-check | KILLED (1 failed) |
| R06-resume-breach-unrecorded | KILLED (1 failed) |
| R07-late-at-processing | KILLED (1 failed) |
| R08-comparison-union | KILLED (1 failed) |
| R09-summaries-overwritten | KILLED (2 failed) |
| R10b-counts-from-gate | KILLED (1 failed) |
| R11-late-ignored | KILLED (1 failed) |
| R12-run-end-no-deadline | KILLED (1 failed) |
| R13-deadline-ignores-idle | KILLED (1 failed) |
| R14-pilot-forgets-earlier | KILLED (1 failed) |
| R15-census-narrow-catch | KILLED (1 failed) |
| R16-pilot-summary-only-on-success | KILLED (1 failed) |

32 of 32 killed; the baseline passes.
