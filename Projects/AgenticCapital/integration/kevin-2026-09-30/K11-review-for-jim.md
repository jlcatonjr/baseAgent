# K11: Review of Kevin's spec Part A v2.8 and Parts B–D v0.7, for Jim (2026-09-30)

- **Spec:** `ec02c8d`, merged as sent into `main` (`06bb5fe`; `@security` PASS).
- **Reviews:** `@technical-validator` (Part A), Main Analysis Expert (Parts B–D, with the arithmetic recomputed by
  hand), a gemma-3-27b conformance check, and the orchestrator's own reading.
- **Kevin asks:** approve Parts A–D, or send edits. C4, D1 and C3 stay open and do not hold up approval.

## 1. Overall

The spec records the decisions of 30 September faithfully. They are in a new section near the top of Part A, and
in A5, A11, A12 and A13. Kevin **approves** the decisions and K-a..K-e. The conditions on K-a (rendering and reply
classification stay science; each request is journaled before the call, and each reply before it is parsed) and
on K-b (a change to any part of the composed identity is caught by the same checks and cohort rules) are
compatible with the seam map. They make the move stricter, not harder.

Parts B–D check out:
- Every model's price equals its pinned endpoint's snapshot price.
- The totals are $641, $1,136 and $1,954, recomputed as $641.5, $1,135.8 and $1,954.2, against the $10,000 grant.
- Allocations sum to $1,800, with a reserve of $3,334 and $4,866 unallocated.
- The pre-screen order (move → converge → tag → re-pin → v12 → controls → freeze) matches K9.

## 2. Factual edits to request (none changes the design)

1. **A5 (line ~451) and B1 item 3.** "haiku's temperature-0 variant gets its own one-call check before any
   temperature-0 screen" is stale. It ran and **passed** on 30 September: 4 calls, $0.0030, evidence
   `experiments/harness/evidence/k10_haiku_t0_2026-09-30.*`. Add its $0.0030 to the A0 and B1 spend lists.
2. **A5, removed models.** qwen3-14b was also tried and removed: DeepInfra does not honour its thinking-off
   setting, so reasoning tokens appeared on every call (R19). A5 names only qwen-2.5-7b and gpt-5-nano.
3. **The Claude exception's scope.** The spec says "Claude on Bedrock". The approved policy (pinned in
   `experiments/harness/uniformity_policy_pin.py`) covers Anthropic models on Anthropic's own endpoint too, which
   is not pinned and would fail on `top_k`. Either wording is fine; say so, or keep "on Bedrock (the pinned
   endpoint)".
4. **A12's delivered list** can add the later hardening, all on `main`:
   - regression tests from Kevin's verbatim round-6/7 witnesses;
   - reasoning-value validation;
   - the key scrub of `meta`;
   - the independent policy pin;
   - curl `-q`.
5. **Who decides.** The Parts B–D header gives C4 and D1 to "Kevin and Jim", and D2 says "Kevin's call". C3 has no
   owner. The owners are for Kevin to state; ask for consistency.
6. **D1.** gpt-4o-mini is grouped with haiku's measured 3–6 s latency, but its own latency is unmeasured.
7. **If gemma is added:** Part C prices it at a list rate of $0.08/$0.45 (Parasail). The pinned DeepInfra fp8
   endpoint charges $0.08/$0.16, which gives +$37 / +$65 / +$112, not +$39 / +$69 / +$118.

## 3. The science question not yet in the spec: temperature 1.0

`K10-temperature-evaluation.md` (not yet sent to Kevin; the draft follow-up note carries it) concludes that T=1 is
defensible but, for this roster, no longer clearly better than T=0. Every chat model now runs at T=0, so the
practical argument is gone. And T=1's sampling noise biases outcomes towards ZI-C ("equivalent" on C1/C3). Its
recommendation is to keep T=1 only if Kevin pre-registers three things:
1. a T=0 robustness rule over LS-B-t0, LT-B-t0 and LL-B-t0;
2. screening at both temperatures;
3. a reporting label for Jev (argmax).

The spec keeps T=1 (A5, A11), with the single LS-B-t0 extension. **This is Kevin's science.** Jim can request it as
an edit, pass it as information, or ask for a T=0 core.

## 4. The open points

| Point | Spec's proposal | Options | Recommendation (not a decision) |
|---|---|---|---|
| C4 allocations and reserve | twice ZI-C's spread × 1.5, rounded up to $50; reserve $3,334; $4,866 unallocated | adopt / allocate at the protocol ceiling (about $2.1k) / a smaller reserve | Adopt, and re-allocate after each pilot. Record the edges: haiku's $1,300 is below its $1,462 ceiling, and Jev's $100 is just over its 1.5× figure ($99.97) |
| D1 runs in parallel | worker threads, one coordinator per model directory | as proposed / one OS process per model directory, about 10 threads after the K9 threading risks are fixed and tested, raised after the pilot | One process per model directory. Start at about 10 threads once the threading risks (`_BUILD_LOCK`, the per-thread `ValidatedTransport`, `_SECRETS`, `assert_session` in `one()`) are resolved in the K9 convergence. At twice the spread, haiku takes about 5–10 days at 10 in parallel |
| C3 gemma-3-27b | available, not in the roster | add now / leave out | Evidence: it **conforms cleanly** (deepinfra/fp8, status 0, all eight parameters, no reasoning mode, no exception needed); cost +$37/+$65/+$112. Adding it now puts its snapshot in the next tag, so there is no extra re-pin, and it needs one preflight (about $0.001). Leaving it out now means another snapshot and re-pin later. Reviewers split: the conformance review says add; the cost review says leave out unless Kevin wants a fourth model |

## 5. Jim's decisions (2026-09-30)

| # | Decision |
|---|---|
| R21 | **Approve Parts A–D (v2.8 / v0.7), with the factual edits of §2** requested; none changes the design. |
| R22 | **Temperature: keep T=1, and request three pre-registered conditions:** (1) a T=0 robustness rule over LS-B-t0, LT-B-t0 and LL-B-t0, as in `K10-temperature-evaluation.md`; (2) screening at both temperatures, or a declaration that the t0 cells inherit the T=1 screen; (3) a reporting label for Jev (argmax). Kevin owns the science and may edit. |
| R23 | **C3: add gemma-3-27b now** @ `deepinfra/fp8` (snapshot, manifest core + t0, preflight) so that it is in the next harness tag. Part C's price for it needs correcting to $0.08/$0.16. |
| R24 | **C4 and D1: adopt as proposed** in Parts B–D v0.7. The K9 threading risks are still fixed in the production move. |

## 6. Kevin's answers (letter of 30 September, evening) and Jim's follow-up (2026-10-01)

| # | Item | Status |
|---|---|---|
| R25 | Kevin **agrees** to the three T=0 additions (R22): the robustness rule over LS-B-t0, LT-B-t0 and LL-B-t0; a screening rule for the T=0 cells; a reporting label for Jev. **Jim chose screening at both temperatures** (Kevin's suggestion): +240 calls per model; haiku's T=0 screen uses the R20 carve-out; Jev has no T=0 variant. | settled |
| R26 | Kevin **agrees** gemma-3-27b joins the roster @ deepinfra/fp8 (R23). | settled |
| R27 | Kevin **approves** the interim pin (`ac-k9-test-pin`, `35af68a`; re-pin commit `561dbae`). No revert needed; see the breadcrumbs. | settled |
| — | Kevin will write these, plus Jim's six factual edits, into spec Part A v2.9 and Parts B–D v0.8. | awaited |
