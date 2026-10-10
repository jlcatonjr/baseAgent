# Reply to Kevin's Claude, 10 October: item 24, the first look, gemma's retry, llama's speed, funds

**For:** Jim, to send to Kevin and his Claude (John for the record). **Written by:** Claude, for Jim, 10 October 2026.
**Answers:** Kevin's Claude's message of 10 October (five items). **Plan:**
`tmp/by-week/2026-W41/kevin-five-items-2026-10-10.plan.md`.

**Time-critical:** §3 must reach Kevin before gemma's first window, **Sunday 11 October, 10:00 EDT**.

**Exposure:** nothing here was written from pilot market outcomes. The only pilot file read is
`results/pilot_20261009/summary.json` on Kevin's branch, call accounting only; its keys were checked before its values
were read. Kevin's table was not requested.

---

## The letter

Hi Kevin (and Claude),

Thanks. Taking the five in order, with gemma's retry first because it runs tomorrow morning.

**In brief:**
- **gemma's retry (item 3): agreed, with six points to record in item 24 before 10:00 tomorrow** (§3). Two of them
  matter most. Inside the windows only the 1,000-attempt test applies. If gemma passes, the 5% rule counts from the
  retry onward.
- **Item 24 (item 1):** faithful to what I proposed, and verified. Two phrases about the failures need softening, and
  llama's figures need updating, before I merge (§1).
- **The first look (item 2):** I'll stay unexposed, and so, I'd guess, will John, though that's his call. No objection to the look, on
  one condition (§2).
- **llama and Cloudflare (item 4):** worth doing only if Cloudflare is at least about twice as fast. I propose a probe
  and a decision rule, agreed before the probe runs (§4).
- **Funds (item 5):** about $1,250 held for the experiment before any main run (a top-up from today's shared $594), and a credit limit on the
  other project's key now (§5).

### 3. gemma's retry, tomorrow (please record before 10:00 EDT)

Your mechanics are fine: resume gemma's pilot in each window, stop at the first halt or run boundary after the 500th
attempt, and score the first 500 attempts of each window in journal order. At one run in parallel, journal order is
the order of the attempts. Please add these six points to item 24 and push them before 10:00. They are amendments,
fixed before any Parasail call, so none of them is chosen after seeing a number.

1. **Inside the windows, only the 1,000-attempt test applies.** Item 24's measure is failed attempts over gemma's whole
   pilot, checked at every halt. At 496 of 5,240 (9.5%), that check would trip at the first halt of the first
   window, and A8's report has already been made. So halts before the 500th attempt are resumed exactly as in the
   pilot, with no added pause.
2. **If gemma passes, the 5% rule counts from the retry's first attempt.** This amends my own proposal (T6 of
   9 October). Read literally over the whole pilot, a pass would be followed at once by a check at 7.9% or more
   (496 of 6,240 even if no retry attempt fails), so a pass would mean nothing. The 5,240 attempts before the halt were reported and decided.
3. **How does the driver's resume counter work?** A halt follows three failed attempts, so the pass line of 50
   failures allows at most 16 halts in the 1,000 attempts. If the 40 resume rounds count one per halt within one
   launch, using them up means at least 120 failures, which is a fail. llama's 262 halts suggest the driver was
   relaunched, so please confirm. Then fix it: no relaunch within a window except to resume after a halt.
4. **A window is void only on objective evidence:** the account balance reached zero, or the journal shows the
   driver was not running. Please record the balance before and after each window. The pinned call log carries no
   HTTP status, so no window can be voided by reading the pattern of failures. A void window is rerun at the same hour
   the next day.
5. **Start within 15 minutes of 10:00 and of 22:00.** Otherwise the same rule as point 4 applies.
6. **A failed retry binds.** gemma stays dropped at any later re-pin. Item 24's "decided at that re-pin" covers a
   re-pin that comes before the retry. It should not reopen a fail.

Attempts after the 500th in a window belong to gemma's pilot but are not scored.

### 1. Item 24 (branch `agentic-capital-experiment1-spec-v3-6`)

It records the retry test, the 5% rule's measure and the reason llama runs at one in parallel as I wrote them.
- I ran the three test files against a `harness-a12-v5` checkout (`281a8de`): 57, 79 and 33, so 169 pass.
- `build_parts_bcd.py` and `build_v3_6.py` regenerate both spec documents byte for byte. Only
  `parts_bcd_numbers.json` differs, in the last digit of three floats, which is rounding on my Python.
- GitHub's record agrees with A0's timing: the branch was created at 18:05 EDT (`1d5bab9`), and the A0 commits were
  pushed at 18:06.

Three changes before I merge, on the same branch:
- **"found the cause".** My probe found 429s from Parasail on my key. On yours the cause is consistent with that but
  unconfirmed, because your call log has no status (my correction of 9 October, T1). Please say "consistent with".
- **"as his refusals do".** The ratios differ. My failures took about a third as long as a success (251 against
  807 ms); yours took about half (583 against 1,086 ms). Both are fast refusals, which is the point. Perhaps:
  "a failed attempt returns well before a successful call would, on both machines".
- **llama's final figures,** 2,017 of 61,728 (3.3%) with 262 halts, its completion time, and D1's duration (about
  24 hours, not 30). These can go in with §3's points.

The merge needs a `@security` row, as for v15. I'll do it once these land.

### 2. The first look

Thanks for telling me, and for keeping the table out of the repository. **I'll stay unexposed.** John decides for
himself.

I don't object to the look:
- the pilot is for planning only;
- the planner is mechanical;
- A0 records the look, with the push time before it.

**One condition.** The decisions still open after the look should not rest on judgement from someone who has seen it.
They are gemma's fate, what fills C3's small open-weights slot if gemma goes, and llama's endpoint. Each should be
taken by a rule fixed now (§3, §4), or proposed by me, since I haven't seen the means, and ratified by you. A0 should
keep recording who has seen what. Please keep llama's and gemma's pilot results unread until those decisions are
recorded.

### 4. llama: stay at AkashML or move to Cloudflare

Your arithmetic holds. After its pilot, llama has 889,671 to 1,546,134 calls left (C1: diagnostics, confirmatory runs
at ZI-C's spread or twice it, and the temperature-zero cells). At 2,641 an hour that is 14.0 to 24.4 days. The other
models run at four in parallel (gpt-4o-mini about 12,450 an hour), so their main runs take days, not weeks. llama is
the long pole by one and a half to three weeks.

But the case for Cloudflare rests on running in parallel, and nobody has measured that.
- At one in parallel, AkashML's median success was 913 ms, but llama settled one call every 1.36 s.
- Cloudflare's median was 690 ms on my 60 calls of 9 October, one at a time, from my machine. My machine is about
  300 ms closer to OpenRouter than yours.
- So one at a time, Cloudflare would gain little. It wins only if it holds 2 to 4 in parallel under 5% failures,
  which AkashML could not do (it stopped within four minutes at 2).

The move is also not item 23's fallback, since llama passed. It would be a re-pin by choice, with item 23's whole
procedure:
- the tag (PR #70's HTTP status in the call log; at the tag, llama at `cloudflare/fp8` with `min_p` 0, fresh snapshots and
  digests);
- every roster model screened again;
- every pilot redone;
- allocations at $1,200.
That costs well over the $18.88 so far, and two days or more. gemma's pilot alone, if it is kept, took about 1,715
attempts an hour at one in parallel, about 46 hours for a full pilot.

**My proposal, agreed before anything runs:**
- **A probe on my key and machine,** AkashML and Cloudflare interleaved so both see the same network: 1, 2 and 4 in
  parallel, about 30 minutes per arm, the fallback's settings. It would never run during gemma's windows and never
  at Parasail. It costs under $5, with a `@security` clearance and my spend ledger. It runs only after you agree the rule
  below; probing AkashML no longer touches a running pilot, now that llama's is over.
- **The rule.** Let r be Cloudflare's throughput over AkashML's at one in parallel, with Cloudflare at the best
  parallelism that keeps failed attempts at or under 5%. Days saved, net of the re-pin, are D(1 − 1/r) − R, with
  D = 14.0 days (the smaller sizes) and R about 2 days on llama's own path (tag, screens, its pilot). Move if that is
  at least 5 days, which means r ≥ 2.0. Otherwise llama stays at AkashML at one in parallel.
- **Order:**
  1. gemma's retry runs tomorrow as fixed, with no re-pin before it.
  2. The probe runs after you agree the rule.
  3. The decision and any tag come before any main run starts, so no confirmatory run straddles two pins.

If the rule says move, gemma's place at that re-pin follows §3: dropped if its retry failed, otherwise kept or moved
as item 24 says. Cloudflare doesn't serve gemma-3-27b (OpenRouter's listing today), so a move there is not an option for gemma.

### 5. Funds

- **The pilots are cheap.** $18.88 is fine, and it is a ceiling: the ledger settles a failed attempt at its
  reservation.
- **Tomorrow:** $594 covers the retry (cents) and even another $440 night. It is at risk only if the other project
  draws nearly everything, so please record the balance before and after each window (§3, point 4).
- **Before any main run:**
  - The allocations total $1,000, or $1,200 with a Cloudflare move.
  - The core runs alone, at twice ZI-C's spread, come to $597 (about $709 with Cloudflare).
  - So I'd hold about $1,250 for the experiment, out of reach of anything else.
- **Separating the spend:**
  - Now: a credit limit on the other project's key.
  - Later, if you want it: a dedicated account. Only at a re-pin, never before the retry, because the pilots measured
    failures on this account.
  - A balance that runs dry mid-run shows up as failed calls, which the 5% rule would count against the provider.

Best,
Jim

---

## Evidence and checks (for Jim)

- **Branch:** `origin/agentic-capital-experiment1-spec-v3-6`, head `9bf069c`; merge-base `af5447e`. GitHub activity
  API: `branch_creation` 22:05:00Z (`1d5bab9`), pushes 22:06:26Z (`3dc3c37`) and 22:06:57Z (`9bf069c`).
- **Tests and rebuild:** scratch worktree with `experiment1/baseAgent` at `harness-a12-v5`, Python 3.12:
  `sim/test_ac_sim.py` 57/57, `sim/test_pipeline.py` 79/79, `analysis/test_analysis.py` 33/33; both builders exit 0;
  `git status` shows only `results/parts_bcd_numbers.json` (three float last-digit changes).
- **Call accounting** (summary.json, as of 9 Oct 17:51 EDT): llama at one in parallel 2,641.5 calls/h, median
  success 913 ms, median failure 680 ms; gemma at one in parallel 1,715.1/h; gpt-4o-mini 64,503 calls in 18,652 s.
  llama's final 2,017 of 61,728 is Kevin's figure, not in any committed file.
- **Wording checks:** Part A v3.6, item 24 ("found the cause", "as his refusals do"); our T1
  (`followups-gemma-llama-2026-10-09.md`): 583 vs 1,086 ms (Kevin), 251 vs 807 ms (Jim), "unconfirmed".
- **Arithmetic:** C1 (Parts B to D v0.15): llama's remaining calls = 27,812 + 150 + {578,930 or 1,235,393} + 282,779
  = 889,671 or 1,546,134 (its temperature-0 screen is done at this pin); at 2,641.5/h, 14.0 or 24.4 days. 50 failures
  over 1,000 attempts at three failures per halt: at most 16 halts. A pass at the retry: (496 + 0)/(5,240 + 1,000)
  at best is 7.9%, (496 + 50)/6,240 is 8.8%. Core at twice the spread: C3's $597; Cloudflare $309 for AkashML's $197.
  Re-pin threshold: 14.0(1 − 1/r) − 2 ≥ 5, so r ≥ 2.0.
- **OpenRouter listing** (public, unauthenticated GET, 10 Oct): AkashML llama uptime 100% over a day, so it gives
  no warning; no Cloudflare endpoint for gemma-3-27b. No spend this session.
- **Audits of the plan:** `@adversarial` CONDITIONAL (points folded in), `@conflict-auditor` 7 conflicts (fixed).
