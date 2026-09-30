# K7: Intake of Kevin's round-8 experiment folder

- **Parent:** `00-metaplan.md` · **Branch:** `ac-k7-intake` · **Status:** SUPERSEDED by K9 step 1 (round 8 is on hold per Kevin's second letter; v11 `251b39c` was taken in under K9 step 1 and merged into `main` at `7a22221`, pushed at `402f426`). Every step below is superseded, none was run under K7. Was: REVISED v2 (after `@adversarial`, `@conflict-auditor`, `@technical-validator` and `@security` reviews, 2026-09-30), **waiting on Kevin**
- **Source:** Kevin's letter L10: "After round 8 we will send you the updated experiment folder (the simulation,
  spec Part A and Parts B to D as they stand then)."

## 1. Scope

This plan brings Kevin's updated `Projects/AgenticCapital/experiment1/` onto `main` **as sent**, the way P1
merged their first three branches. Nothing in it is edited by us. The format of the delivery (branch, patch
or archive) is not yet known, so step 1 adapts to whatever arrives.

## 2. Steps

| Step | Agent | Action | Outputs | Depends on |
|---|---|---|---|---|
| 1 | orchestrator | Identify the delivery (branch, commit range or archive); record its hashes | intake record | Kevin's delivery |
| 2 | `@security` | Scan the text files, the branch history (if any) and every compressed result (`**/*.jsonl.gz`, decompressed with a size limit) for credentials, home paths, private IPs and machine data. If the F3 echoed key was real (asked in the K8a memo), scan for it specifically. Recheck the latent absolute path at `sim/llm_runner.py` `approve_plan` flagged at P1 (`MODEL_STATE.json` must not be committed unsanitized). Review the diff for subprocess, network, `eval` and `pickle` use. Reject any path outside `Projects/AgenticCapital/experiment1/` (including `.github/`, `.gitattributes` and `.gitmodules`). For an archive, check extraction paths for traversal (CWE-22) | log row | 1 |
| 3 | git-operations | Merge `--no-ff` with Kevin's authorship kept (or, for an archive, commit with Kevin credited as author, with their consent) | merge commit | 2 PASS |
| 4 | orchestrator | Run Kevin's suite (the letter says 136 tests, v11) in their layout, against the pin their config names, **in a clean worktree with no `.env`, `OPENROUTER_API_KEY` unset, and no network access**. Record the result and the config's `harness.commit` (the v8 config on `main` still reads `7cc1600`) | pass record | 3 |
| 5 | orchestrator | If the config names `harness-a12-v2`, confirm that its pinned sha256 values match K5's manifest. If it still names `harness-a12-v1`, record that the re-pin is pending on Kevin's side (not an error) | check record | 4, K5 |
| 6 | orchestrator | Confirm root `pytest` collects none of Kevin's tests (`testpaths = tests`) and shows no new failures | pass record | 3 |
| 7 | `@conflict-auditor` | Check the merged spec Parts A–D against the integration docs, the P0 packet and the re-pin manifest (e.g. profile keys, Jev sentence, provider rule) | findings, reported to Jim, not fixed in Kevin's files | 3 |
| 8 | work-summarizer, `@conflict-auditor` | K7's own close-out (Rules 8 and 10), since K7 may finish after K8 | daily summary addendum; final pass | 4–7 |

## 3. Acceptance

- The security scan passes (or its conditions are met and recorded) before the merge.
- Kevin's suite result is recorded exactly as observed. A failure is reported, not fixed.
- Conflicts between Kevin's spec and our docs go to Jim as findings. Our docs may be corrected; Kevin's are not
  touched.

## 4. Note

K7 does not depend on K5. If the folder arrives first, step 5 waits and the rest proceeds.
