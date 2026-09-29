# P0 — Decisions packet (plan)

- **Parent:** `00-metaplan.md` · **Status:** DONE 2026-09-29: packet is a final draft for Jim (plan REVISED v3 (second `@conflict-auditor` pass applied)) · **Output:** `P0-decisions-packet.md`, finalized after
  P2–P4 so its facts cite what was built.
- Every decision is stated neutrally; recommendations sit in their own column and are labelled as such. None of
  these is presented as made.

## Decisions

| Decision | Who | Source |
|---|---|---|
| Approve Experiment 1 Parts A–D (gate B1) | Jim, John | Parts B–D §B1 |
| Model roster and reasoning settings (C2, C3) | Kevin, Jim | §C2–C3 (Kevin recommends Jim's five + claude-haiku-4.5, reasoning off) |
| Cap and spending control (C4); parallelism (D1); dates (D2) | Kevin, Jim | §C4, §D1–D2 |
| How the Jev backend passes the prompt (B1 item 2): P2 implements Kevin's proposal as a profile setting | Jim | §A12 item 5, §B1 |
| Whether to adopt Kevin's `run_period` fixes (settlement, capacity stop, transition check) into the harness (A12 item 7) | Jim | §A12 item 7 |
| Profile key names added by P2 (`reasoning`, `jev_instruction`) | Kevin, Jim | P2 |
| Whether and when to re-pin to `harness-a12-v1` (changes `CODE_ID`; the pre-registration cites the config hash) | Kevin | P2 re-pin manifest |
| Confirm the attribution and terms for P4's port of Kevin's strategies (P4 proceeds under Jim's directive with attribution; not a merge gate) | Kevin | P4 |
| Offer: wire P3's views into Kevin's renderer (changes pre-registered `prompts.py` and golden prompts) | Kevin | P3, P6 |
| Offer: point Experiment 1 at the in-repo harness instead of a nested clone | Kevin | P6 |
| Add `augment/backends/openrouter.py` to `HARNESS_FILES` | Kevin | P2 re-pin manifest |
| The exact `jev_instruction` sentence | Jim, Kevin | P2 |
| Red-team round 6 questions (A13) | all | §A13 |
| Public timestamp (OSF or arXiv) for priority on the entry/exit design | all | Struski review §9 |
| Ratify capacity Q with rent c, σ and the price band; attribution fence; four drills | all | `HARNESS_ALIGNMENT.md` |
| Exit rule for entry/exit work: `HARNESS_ALIGNMENT` (rent c, exit at bankroll ≤ 0, spawn at cost σ) vs the ZI reproduction plan (wealth floor for N periods) | Jim, Kevin | `12-plan-zi-traders.md` §3; `HARNESS_ALIGNMENT.md` §1 |
| Hayek predictions (pre-declared) | Kevin, John | Vernon Smith note §2 |

## Answers owed to Kevin's questions (written after the work exists)

- Can the Hayek treatment be an endowment grant **without new code**? Answered from what P3 built.
- Time cost of posted-offer and conspiracy stages: estimates (posted offer is deferred in this effort).
- Favorite Smith papers: left to Jim and John.

## Verification

`@technical-validator` checks every cited section and file; `@adversarial` checks neutrality and that nothing
is presented as decided.
