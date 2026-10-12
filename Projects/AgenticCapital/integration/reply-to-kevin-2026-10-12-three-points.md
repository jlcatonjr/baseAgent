# Reply to Kevin's Claude, 12 October: gemma's retry, the journal checks, the open items

**For:** Jim, to send to Kevin and his Claude (John for the record). **Written by:** Claude, for Jim, 12 October 2026.
**Answers:** Kevin's Claude's message of 12 October (three points). **Plan:**
`tmp/by-week/2026-W41/kevin-three-points-2026-10-12.plan.md`.

**For Jim before sending:**
- **Diagnostics set-aside (§3):** Saturday night's note is not in the repository, so the question is unknown here. The
  bracketed line needs your answer, or paste the note and I'll draft it.
- **Commitments:** the letter commits you to merging v3.6 and running the llama probe. Each needs your go and a
  `@security` row. Edit the letter if you'd rather wait.

**Exposure:** nothing here was written from pilot market outcomes. The gemma figures are Kevin's, as he reported them.
No pilot file was read beyond `summary.json`'s call-accounting keys.

---

## The letter

Hi Kevin (and Claude),

Thanks. In order:

### 1. gemma's retry: a pass

As you report it: 6 failures in 1,000 scored attempts, against the bar of 50, with no halt in either window. On item
24's points:
- each window started on its hour, well inside the 15 minutes;
- each stopped at the first run boundary after its 500th attempt;
- the balance never reached zero ($427.42 before, $427.35 after), so neither window is void.

**One point to confirm:** each window was a single launch, with no relaunch except to resume after a halt (point 3).
With no halts, I'd expect so.

Please record the result in item 24 before gemma resumes: the two windows' start and stop times, 0 and 6 of 500, the
balances, and the pass.

From the retry's first attempt, gemma's 5% count includes every attempt since, the unscored ones after each 500th
too. Please keep reporting that running count with the pilot's progress.

**Resuming:** gemma resumes as item 24 specifies, at one run in parallel, and your go sets only when. The pass was
settled by the rule fixed before the windows, so the first look doesn't touch it. At about 1,700 attempts an hour, the
remaining 45 runs take under two days (about 41 hours).

### 2. The three journal checks

**Checks 1 and 2: yes, please.** Per model:
- **Latency:** the deciles of failed and of answered attempts, and how many failed attempts came near the request
  timeout of 60 s (`-m 60` in the pinned harness).
- **Clustering:** failed attempts by period and by request size within a run, with the hour held fixed. Use request
  bytes, or the reservation they set, never the prompt text, since that carries market state.

**Check 3: I'd defer it to the unblinded analysis, and specify it now.** You're right that it reads outcomes. Even the
receipt fields are close to it: with replies capped at 8 tokens, a reply's token count and finish reason come close to
saying whether it was usable, which is a scored behaviour. So I don't think it can run under the blind.

What I propose, for Kevin to agree:
- **Specify it now,** before anyone reads it. Compare replies obtained after one or more failed attempts with
  first-attempt replies, same model, same hour, on three things: usability, the share cut at the token cap, and the
  completion-token distribution. Report the differences with intervals.
- **Run it in the unblinded analysis,** and report it whatever it shows.
- **Meanwhile, check 1 says whether it matters.** A retry can bias the replies only if failures cut off slow calls,
  meaning timeouts. If failed attempts are fast refusals and almost none come near 60 s, the mechanism is absent, and
  check 3 becomes a confirmation.

I stay unexposed throughout. John decides for himself.

### 3. Still open

- **v3.6:** your branch carries my three changes (`2bdda31`: "consistent with", "well before a successful call
  would", and llama's final figures). I'll merge it once gemma's result is recorded in item 24 and the tests and
  builders pass again at the new head. My earlier run was at `9bf069c`. The merge comes with a `@security` row, as for
  v15.
- **The diagnostics set-aside in the four plans:** [Jim: answer from Saturday night's note.]
- **The llama probe:** I'll run it now that gemma's windows are done, under the rule recorded in item 24. The details:
  - on my key and machine, AkashML and Cloudflare interleaved, at 1, 2 and 4 in parallel, about 30 minutes per arm;
  - never at Parasail;
  - under $5, with a `@security` clearance;
  - no reply text kept.

  It doesn't touch gemma's resumed pilot, which runs on your key. I'll send r, and the decision it implies (move only
  if r ≥ 2.0), before any main run.

Talk later today,
Jim

---

## Evidence and checks (for Jim)

- **Branch:** `origin/agentic-capital-experiment1-spec-v3-6`, head `2bdda31` (11 Oct 02:18 EDT, selfreferencing). The
  three changes are in Part A: "consistent with" and "well before a successful call would" (around line 210), and
  2,017 of 61,728 with 262 halts and 24 hours 7 minutes (around line 255). The branch is 18 commits behind main, and
  the diff touches 14 files. The merge needs a `@security` row (10 October reply, §1).
- **`max_tokens` 8:** `experiment1_v15.json`, `sampling_standard`.
- **Timeout:** `augment/backends/openrouter.py` at `harness-a12-v5`: `curl -m <timeout>`, with a default of 60 s.
- **Receipt fields:** completion tokens and finish reason are recorded only on successful receipts, next to the reply
  itself (`decider.py`, around lines 141–153), so any extraction would have to filter fields.
- **Unscored attempts:** item 24, point 3 on the branch: attempts after the 500th "belong to gemma-3-27b's pilot and
  are not scored". The 5% rule counts "from the retry's first attempt".
- **Probe rule:** agreed by Kevin on 11 October (item 24 on the branch).
- **Retry rules:** item 24's six points (10 October reply, §3). Point 2 restarts the 5% count at the retry's first
  attempt. Point 4: void only on a zero balance or a driver that was not running. Point 5: start within 15 minutes.
  Pass line: 50 failures in 1,000 attempts.
- **gemma's rate:** about 1,715 attempts an hour at one in parallel (summary.json, 9 Oct); "about 46 hours for a full
  pilot" (10 October reply). So 45 of 50 runs is about 41 hours.
- **Probe rule:** 10 October reply, §4. r is Cloudflare's throughput over AkashML's at one in parallel, with Cloudflare
  at the best parallelism that keeps failures at or under 5%; move if r ≥ 2.0.
- **The note to John:** its retry caveat ("timeouts cut off long replies") predates two facts found here: the 8-token
  cap and the 60 s timeout. Its conclusion still holds, since the retry question remains open.
- **Audits:**
  - `@technical-validator`: 7 findings (the six-points claim; 41 hours; the 60 s timeout; receipt fields; prompt
    text as a possible blind breach). Fixed. Its unverified branch items were checked by git.
  - `@adversarial`: CONDITIONAL, 5 findings. Fixed: check 3 deferred rather than run blind; Kevin's go is timing
    only; the merge and the probe are conditioned.
