# E2-12 mutation check (head 76c5cf09)

Each mutant is applied to a `git archive` copy of 76c5cf09 (re-initialised as a git repository) and its named tests are run with Python 3.13. The mutants are defined in `e2-12-mutants.py` (id, file, the original text, the mutated text, the tests). The harness is the operator session's scratch script; it records the last line of each pytest run.

| mutant | result | pytest |
|---|---|---|
| M01-no-scope-refusal | KILLED (1 failed) | 1 failed in 0.67s |
| M02-no-ledger-gate-check | KILLED (1 failed) | 1 failed, 9 passed in 354.32s (0:05:54) |
| M03-permit-not-armed | KILLED (1 failed) | 1 failed, 26 passed in 0.86s |
| M04-no-settle-halt | KILLED (1 failed) | 1 failed, 26 passed in 0.84s |
| M05-no-plan-total | KILLED (1 failed) | 1 failed, 26 passed in 0.51s |
| M06-family-ignored | KILLED (2 failed) | 2 failed, 11 passed in 767.64s (0:12:47) |
| M07-no-max-tokens-check | KILLED (1 failed) | 1 failed, 9 passed in 370.26s (0:06:10) |
| M08-contract-off | KILLED (3 failed) | 3 failed, 7 passed in 524.79s (0:08:44) |
| M09-no-approval-plan-check | KILLED (1 failed) | 1 failed, 12 passed in 746.08s (0:12:26) |
| M10-halt-ignored | KILLED (1 failed) | 1 failed, 12 passed in 744.37s (0:12:24) |
| M11-resume-cell-fixed | KILLED (1 failed) | 1 failed, 9 passed in 382.66s (0:06:22) |
| M12-profile-wrong | KILLED () | 13 errors in 34.04s |
| M13-cap-check-missing | KILLED (1 failed) | 1 failed, 12 passed in 708.05s (0:11:48) |
| M14-unknown-cell-unchecked | KILLED (3 failed) | 3 failed, 7 passed in 208.73s (0:03:28) |
| M15-halt-by-sha-ignored | KILLED (1 failed) | 1 failed, 12 passed in 535.33s (0:08:55) |

15 of 15 killed. M12 is killed by the fixture's no-errors assertion: the mutated profile fails the gate's max_tokens check in every check.
