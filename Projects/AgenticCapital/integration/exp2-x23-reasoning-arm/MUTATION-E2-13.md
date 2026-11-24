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
