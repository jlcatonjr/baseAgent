> **SUPERSEDED (not sent):** folded into `message-to-kevin-2026-09-30-spec-approval.md`.

> **Draft for Jim.** Review, edit and send it yourself; no agent sends it. The links resolve only after the K10
> commits are pushed (K10 step 8). Before sending, confirm that the post-merge fixes have landed, or keep the
> word "underway".

**To:** Kevin · **Cc:** John

**Subject:** Experiment 1: your reproduction inputs merged, one correction, and a temperature question

Hi Kevin (cc John),

Thanks for the round-6/7 reproduction inputs. They're merged as you sent them, and all 136 of your tests still pass offline. Your two `repro.py` scripts are kept but not run here, because one of them runs `git checkout` on a harness file.

**What they caught.** Your inputs exposed two gaps in our backend, and both are now fixed with regression tests built from your witnesses, verbatim:
- `reasoning` values weren't validated (for example, `effort: "NOT_AN_EFFORT"` or `max_tokens: -1` got through);
- an echoed key could reach strings in the reply metadata. It is now scrubbed.

**A correction to my memo.** The memo said haiku's temperature-0 variant hadn't been run live yet. It has now been run, and it passed: Bedrock accepts temperature 0 on its own, serves it as Amazon Bedrock, and returns no thinking output (4 calls, $0.003).
https://github.com/jlcatonjr/baseAgent/blob/main/experiments/harness/evidence/k10_haiku_t0_2026-09-30.strings.md

**Code moves** (no change in behaviour):
- The manifest checker now lives in `augment/backends/uniformity_manifest.py`. `uniformity.py` still re-exports it.
- The exception policy is now data in the manifest's `allowed_exceptions` block rather than code. An independent pin of that block, in a code-reviewed file, is being added now.
https://github.com/jlcatonjr/baseAgent/blob/main/augment/backends/uniformity_manifest.py
https://github.com/jlcatonjr/baseAgent/blob/main/experiments/harness/llm_uniformity.json

**Temperature, for your decision.** I asked whether temperature 1.0 in the core cells is right. The short answer: it's defensible, but for this roster it's no longer clearly better than 0. I'd keep it only if you add three things to the pre-registration:
1. a temperature-0 robustness rule over LS-B-t0, LT-B-t0 and LL-B-t0;
2. screening at both temperatures, or a statement that the t0 cells inherit the T=1 screen;
3. a reporting label for Jev (it takes an argmax over whole options).

https://github.com/jlcatonjr/baseAgent/blob/main/Projects/AgenticCapital/integration/kevin-2026-09-30/K10-temperature-evaluation.md

**Still waiting on:**
1. Approve or edit the provisional decisions (the checklist in §7 of the memo).
2. Approve or edit K-a to K-e.

https://github.com/jlcatonjr/baseAgent/blob/main/Projects/AgenticCapital/integration/memo-to-kevin-2026-09-30-early.md

Best,
Jim
