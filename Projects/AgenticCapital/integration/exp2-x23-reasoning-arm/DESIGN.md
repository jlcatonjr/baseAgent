# X23: the reasoning-on cells as a registered secondary family (design, draft 2)

**Status:** the code is built (E2-5 machinery and E2-12, PR #481, merged into dev/main as 7d786169 on 23 November 2026;
see `DESIGN-E2-12.md` §10-11, which hold where they differ from this design). The PI's Q1-Q5 and the amendments to X16,
X17 and X23 are still open. Written 21 November 2026, baseagent-3c (Experiment 2 lane), for the PI's approval.
- **Draft 2** takes in the reviews by `@abm-methodology-expert` (2 blockers, 4 majors, 3 minors) and `@security`
  (CONDITIONAL PASS, 7 conditions). Both are recorded in §10.

**Rests on:**
- decisions.csv X15, X16, X17, X18, X19, X20 and X23;
- the PI's email of 21 November (`../kevin-answers-2026-11-19/email-2026-11-21-battery-plan2-done.md`);
- the operator's approval of a registered reasoning comparison (Jim, in session, 21 November);
- the code on `dev/main` at `16735b58`.

**Release:** E2-5 in the v1.3.0 metaplan. It lands before the battery freeze (E2-4).

## 1. What changes, and what doesn't

- **Before.** X23 was a reasoning-on arm (effort low) on the two no-rules choose cards. It sat outside the primary
  family as exploratory and unadjusted (X16).
- **Now.** The PI asks for it to be a *registered* secondary comparison, with the confirmatory cells' runs per cell. The
  operator agrees. That amends X16 and X23, and it may amend X15 (§5). The PI makes the amendments; this design sets out
  their shape.
- **Unchanged:**
  - the primary family (X16's four contrasts at 1.25% each);
  - the primary cells' cards and seeds;
  - their setting (effort none, cap 64, X18), byte for byte (tested, §4.7);
  - every card text and golden (X23 uses the same seams).
- **Changed for every cell:**
  - the configuration's hash and the code identity;
  - each block's random order, because there are more cells to shuffle (X19);
  - a block's length, which roughly doubles.

  Each run's position in its block is recorded already (`run_info.position`), and drift by position is reported
  (E-LLM-04).

## 2. The PI's open choices

| id | choice | options | this design's default |
|---|---|---|---|
| Q1 | contrasts | (a) script arm at low against its plain rule; (b) script arm at low against the same arm at none; (c) both | (c) |
| Q2 | cells | (i) the two no-rules choose cards (LC-0, LU-0); (ii) also the two rules-stated ones (LC-R, LU-R) | (i) |
| Q3 | effort | low, sent explicitly; or another explicit effort | low |
| Q4 | the default | measure Luna's default once with the battery (§7), or not | measure it |
| Q5 | the pilot's budget, and the reasoning-on cells' output cap | §6 | the PI's call |

The family sizes follow from Q1 and Q2:

| Q1 \ Q2 | (i) 2 cells | (ii) 4 cells |
|---|---|---|
| (a) or (b) | 2 contrasts, 2.5% each | 4 contrasts, 1.25% each |
| (c) | 4 contrasts, 1.25% each | 8 contrasts, 0.625% each |

- **Two-sided** (X16), with Bonferroni within the secondary family.
- **Across both families,** at most 10% (5% + 5%).
- **What contrast (b) measures.** It is a *configuration* contrast: effort, output cap (4,096 against 64) and the
  reasoning contract (enforced only in the none cells) change together. It is registered as "Luna at effort low with
  its cap, against Luna at effort none with its cap". Its claim is about effort low in that configuration, not
  "reasoning" in general (E-VAL-03).

## 3. Cells

New entries in the configuration's `cells`. Each cell gets a `setting` key, and every existing cell gets
`"setting": "none"` explicitly:

| label | strategy | seam | extras | setting | family |
|---|---|---|---|---|---|
| LC-0-L | ZI-C | cda.zi.choose | none | low | secondary (X23, registered) |
| LU-0-L | ZI-U | cda.zi.choose | none | low | secondary (X23, registered) |
| LC-R-L (Q2 ii) | ZI-C | cda.zi.choose | market_rules | low | secondary (X23, registered) |
| LU-R-L (Q2 ii) | ZI-U | cda.zi.choose | market_rules | low | secondary (X23, registered) |

- **Blocks and seeds.** A block runs every cell on one seed (X17), so each reasoning-on cell shares its seed with its
  none counterpart and its plain twin. That gives the pairing contrast (b) needs, and X23's "same runs per cell".
- **Twins and controls.**
  - The plain twin of LC-0-L is LC-0's twin (ZI-C).
  - `required_arms` adds an obedient and a placebo control per new cell. They call no model and use the same card, so
    they repeat LC-0's and LU-0's controls exactly. They test the configuration's plumbing, not the reasoning-on path.
  - They're kept, for one rule across all cells (X20).

## 4. Code changes (one reviewed PR, after the PI approves this design)

### 4.1 The configuration
- The new cells.
- `setting` on every cell.
- A settings table (each setting's `reasoning` and `max_tokens`), the one source every runner reads.
- `_paid_pilot.gate_sources()` gains the configuration file, so a change to a setting changes every plan's hash: the
  X10, X22 and X15 runners' (`@security` condition 3).

### 4.2 Per-cell profiles
- Each LLM cell's profile is the core profile with that cell's setting.
- `run_block` already asks `llm_client_for(label)`. The pilot and the confirmatory runner pass a per-label factory
  that reads the cell's setting from the hashed configuration, never from `run_info`.
- An unknown cell is refused (fail-closed).
- The plan records each cell's profile.

### 4.3 Per-cell spend bounds (`@security` condition 1)
- **The problem.** `PilotGate` takes one `max_tokens` and one request builder from the plan's single profile
  (`ac_sim_exp2.py:700-702`). In a mixed plan, a 4,096-token call would reserve the 64-token worst case, about 7
  times too little, and the cap would stop being a hard stop.
- **The fix.** The gate keys its reservation to the calling cell's setting in the configuration, and refuses if the
  client's `max_tokens` doesn't match that setting.
- `pilot_plan` prices each cell at its own cap.
- The `--setting` flag goes.
- Test: a mixed plan, with a mutation check.

### 4.4 The reasoning verdict, per cell, on both paths (`@security` condition 2; HIGH; blocks the freeze)
- **Confirmed by `@security`:** X18's "reasoning off" is sent on every Experiment 2 path but enforced on none.
  - `PilotGate` has no `reasoning_check`, so the decider's check is off for every pilot call
    (`decider.reasoning_scope`).
  - The confirmatory path passes `gate=None` (`run_block`).
  - `client_for().for_run()` adds no verdict.
- **The fix:**
  - the verdict is per cell: on for none cells, off for reasoning-on cells, and fail-closed for an unknown cell;
  - `reasoning_check()` takes no arguments and one gate serves every cell, so the verdict travels by a cell-scoped
    context variable set around each run (or a signature change). That's a production-layer change, reviewed with
    it.
  - a none-cell reply that carries reasoning is a breach, recorded as Experiment 1's contract does;
  - reasoning-on cells record `reasoning_present`, `reasoning_tokens` and `finish_reason` on every call.
- **A precondition of contrast (b)** (`@abm-methodology-expert` blocker 1):
  - an offline probe shows that a reply carrying reasoning, sent through the confirmatory path in a none cell, is
    recorded as a breach;
  - each cell's breach rate is reported.

### 4.5 Analysis (`@abm-methodology-expert` major 3)
- **Unit:** each run's mean efficiency over its five periods (registration §8).
- **Test:** for each contrast, the paired difference by block, with a paired t-test (Wilcoxon signed-rank as the
  stated alternative). Report 95% intervals and the effect in percentage points.
- **Complete blocks only** (X17); a partial block is reported apart.
- **Reported by cell beside efficiency** (E-DOC-05, E-LLM-03, E-LLM-07):
  - cap hits (`finish_reason = length`);
  - reasoning breaches;
  - unusable replies and no-quotes;
  - transport errors and retries, kept apart from unusable replies;
  - reasoning tokens per call;
  - cost and time per run.

### 4.6 The confirmatory runner
Not part of X23, but X23 needs it. The release plan's new item E2-12 (`@security` condition 5, HIGH) covers:
- the entry point;
- its dry-run plan hash;
- a per-run dollar ledger that enforces `spend_cap_usd_per_run`;
- the per-cell verdict (§4.4);
- the path to mint the Experiment 2 approval.

It's built and reviewed before any confirmatory paid call.

### 4.7 Tests
- cells and settings round-trip;
- per-cell profiles, and an unknown cell refused;
- the none cells' profiles byte-identical to today's (`@security` condition 7);
- per-cell reservation in a mixed plan (mutation-checked);
- the per-cell verdict (mutation-checked) and the probe in §4.4;
- `required_arms` and `complete_blocks` with the new cells;
- every runner's plan hash changes with any setting.

## 5. Runs per cell and power (`@abm-methodology-expert` major 4)

- **What X15 requires.** A 3-point MDE at 80% power between any two registered cells, at the registered level. For the
  secondary family that level is its own (2.5%, 1.25% or 0.625%; §2), not the primary family's.
- **Power depends on the spread of each contrast's paired differences,** not on each cell's variance. The planning pilot
  estimates that spread for every registered contrast, the secondary ones included. The counts (E2-6) are set from the
  upper 80% bound of each estimate.
- **If the reasoning-on contrasts need more runs than the primary ones,** the PI chooses before E2-6:
  - (a) raise every cell's count;
  - (b) raise only the reasoning-on cells' counts, which amends X23;
  - (c) keep the counts and state the lower power, which amends X15.

## 6. Cost, pilot size and time

From the planning pilot's dry run on `dev/main` `16735b58` (no calls, no key). These are worst cases: every trader uses
its full budget of 100 successful calls (3,000 a run), each at its cap.

| setting | cap | worst case a call | worst case a run |
|---|---|---|---|
| none | 64 | $0.000337 | $1.01 |
| low (or medium) | 4,096 | $0.002353 | $7.06 |

- **Pilot size** (`@abm-methodology-expert` major 5): at least 10 blocks. Two to four blocks give one to three degrees
  of freedom.
- **A pilot block's worst case** is $22.20 with two reasoning-on cells, or $36.32 with four. Ten blocks is therefore
  $222 or $363 worst case. The current ceiling (`PILOT_CAP_CEILING_USD`, $100) allows 4 or 2 blocks.
  *Note (25 Nov 2026, the PI's question):* these figures price every cell at the dearest card in its setting ($0.000337 a call at none, $0.002353 at medium). They are an upper bound. The driver prices each cell at its own card (`_cell_pricing`), and so does the ledger, which reserves each call's own worst case and settles at the reported cost. That gives the plan's figure: $32.73 a block, or $327.27 for ten blocks with four medium cells (`pilot_plan`, dev/main 08713f5a), within the $350 ceiling (X25). The approved cap, at most $350, is what the ledger can reserve.
- **The PI's options (Q5):**
  - (a) **raise the ceiling.** That's its own code PR, a new plan hash, a `@security` row naming it, and the
    operator's word (`@security` finding 4). The approved cap stays the binding limit.
  - (b) **run several pilot plans,** each under $100, each with its own hash, D26, approval and `@security` row.
  - Not (c), a lower cap for the reasoning-on cells, to save money. A lower cap truncates more replies and so changes
    what's measured. Plan 2's average of about 102 reasoning tokens comes from battery prompts and doesn't show how
    long the tail runs on market cards. If a lower cap is chosen for other reasons, the same cap goes into the pilot
    and the confirmatory runs, it's registered, and cap hits are reported.
- **Expected cost is far lower** than the worst case. At plan 2's rate (about $0.00009 a call at low) a full run would
  be about $0.28. That's an estimate from battery prompts; the pilot measures it.
- **Confirmatory runs.** The worst case at 100 runs is about $706 per reasoning-on cell. The expected cost is in the
  tens of dollars.
- **Time is the larger cost.**
  - Plan 2 averaged 2.5 seconds a call at low against 0.9 at none.
  - At the worst case of 3,000 calls, a reasoning-on run takes up to about 2 hours, against about 45 minutes.
  - Blocks run in sequence (X19).
  - The pilot gives the real figures, and the PI sets the counts knowing them.

## 7. Luna's default setting (Q4)

- **The record.** The frozen endpoint snapshot lists the reasoning parameters, not the default effort.
- **Registered cells always send an explicit effort.** A provider default can change without notice, and the drift
  check watches the endpoint record, not the default.
- **Measuring the default with the battery:**
  - a `default` setting in the X10 runner: no `reasoning` key, cap 4,096;
  - run the choose cards: 256 calls, about 3 cents expected, worst case about $0.58;
  - compare reasoning tokens per call with plan 2 (low) and the X22 pilot (medium).
- **The `reasoning` key has to be removed explicitly** (`@security` finding 5). The core profile carries
  `reasoning: {effort: none}`, and `profile_for` merges with `update`, so a setting without the key would still send
  none. A test checks that the sealed request carries no `reasoning` field.
- **It stays a battery setting, never a registered cell,** so it doesn't conflict with X18.
- **It goes in the same reviewed PR as the battery's other extensions** (the battery-freeze plan's B1; the release plan's E2-11), with its own
  plan hash, the PI's D26, an approval and a `@security` row.

## 8. Effects on the v1.3.0 metaplan

- **E2-5:** this design, then the build in §4.
- **NEW, E2-12:** the confirmatory runner (§4.6).
- **E2-10a:** the secondary family (Q1, Q2), its level and estimator (§4.5), and the counts rule (§5).
- **E2-3:** at least 10 blocks, with the reasoning-on cells; the budget per Q5.
- **E2-6:** counts per §5.
- **F's diff gate:** unchanged in form. Check 2 needs E2-12's confirmatory dry-run hash.

## 9. Decisions this needs

- **The PI:** Q1 to Q5, and the amendments to X16, X23 and possibly X15.
- **The operator:** any change to the ceiling, the go for each paid stage, and the merges.
- **`@security`:** the build PR (conditions 1 to 7), each approval row, and E2-12.

## 10. Review record

- **`@security`, 21 November 2026: CONDITIONAL PASS** for the design and for building it in one reviewed PR. It clears
  no paid call and no ceiling change. Its conditions:
  1. per-cell reservation keyed to the configuration, with a check that the client's `max_tokens` matches;
  2. a per-cell reasoning verdict on both paths, fail-closed;
  3. the configuration in `gate_sources()`;
  4. `default` removes `reasoning` explicitly;
  5. a confirmatory runner with a per-run dollar ledger and the per-cell verdict, before any confirmatory paid call;
  6. a ceiling change through its own reviewed PR;
  7. the none cells' profiles byte-identical.

  It rated two findings HIGH: §4.4, and the missing runner in §4.6.
- **`@abm-methodology-expert`, 21 November 2026.** All of its findings are taken in:
  - B1, the verdict as a precondition, with its probe: §4.4;
  - B2, contrast (b) as a configuration bundle: §2;
  - M3, the estimator: §4.5;
  - M4, power at the family's level, from the paired spread: §5;
  - M5, at least 10 pilot blocks: §6;
  - M6, against a lower cap: §6;
  - m7, what the controls test: §3;
  - m8, position drift: §1;
  - m9, transport errors kept apart from unusable replies: §4.5.

  It left two points to the PI: Q4, and whether his worry argues for making the reasoning-on cells primary. This
  design keeps them secondary, for the reason given in the note to him (spreading the primary family over eight
  contrasts costs power). He can still choose primary.
