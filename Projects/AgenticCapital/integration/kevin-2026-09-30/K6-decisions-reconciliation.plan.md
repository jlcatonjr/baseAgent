# K6: Decisions reconciliation and the pre-tag query to Kevin

- **Parent:** `00-metaplan.md` · **Status:** REVISED v2 (after `@adversarial`, `@conflict-auditor`,
  `@technical-validator` and `@security` reviews, 2026-09-30)
- **Source:** Kevin's answers to the P0 packet (letter items 1–6), L9 and L11; the decisions K1–K4 raise.
- **IDs:** these decisions are numbered `K6-D1` to `K6-D9`, to avoid a clash with the P0 packet's own D1/D2
  (spec items).

## 1. What this plan produces

1. **An addendum to `../P0-decisions-packet.md`** ("Kevin's answers, 2026-09-30"). It records each answered row
   in Kevin's words, with the date, and rewrites nothing.
2. **`K6-decisions-2026-09-30.md`**: the open decisions, each with its options, consequences, who decides, and
   a recommendation marked as not a decision. K6 owns this file; K2 supplies the D4 table.
3. **`K6-pretag-query-to-kevin.md`**: a short query (a final draft that **Jim sends**) asking for Kevin's answers
   on D3a, D4, D7, D8 and D9 **before** any snapshot or manifest value is fixed for the tag. It also asks for
   Kevin's round-6/7 reproduction inputs, and whether the echoed key in their F3 test was a real key. Without
   it, a "no" from Kevin after K5 would force a second re-pin.

## 2. Recorded (no decision needed): five answers

| Packet row | Kevin's answer | Record |
|---|---|---|
| Timing of the re-pin | Re-pinned to `harness-a12-v1`; 44,000 control runs rerun with identical cell means. Note: the v8 config on `main` still reads `harness.commit: 7cc1600`, so it predates the re-pin. K7 confirms against the new folder | closed; the next re-pin is K5 |
| Cost-source marking | Each receipt records where its cost came from; estimates are reported separately | closed |
| `run_controls.py` bug | Fixed | closed |
| `models/cda` attribution | Confirmed: `84042e9` | closed |
| Hayek (Smith 1982) | Kevin will establish what the complete-information subjects saw | open, owned by Kevin; registry rows `CDA-E1H-A`/`-N` stay `build` |

Letter items 2 and 6 are decisions (D2, D6 below).

## 3. For decision

| ID | Decision | Options | Who (per P0 where the row exists) | Recommendation (not a decision) |
|---|---|---|---|---|
| K6-D1 | A12 item 7: adopt Kevin's `run_period` fixes | A adopt, opt-in, in `harness-a12-v2` / B defer / C adopt as the default | Jim | **B defer** (K4 §1). The `@adversarial` review agrees: Kevin's config names their own driver and calls `models/zi_traders.py` "unmodified". |
| K6-D2 | Kevin's unreported-provider rule (L2) | accept / accept with a condition / ask Kevin to reconsider | Kevin, Jim | **Accept for the chat models.** Their argument holds there: the provider pin with fallbacks off prevents a silent switch (Jim's 404 check). For Jev, the argument does not apply, because `JevBackend` sends no provider pin; Kevin's rule already covers Jev by requiring every Jev reply to report both provider and model. On the chat side, "same slug, new weights" is not prevented by the pin. It shows up in the dated model suffix and in `system_fingerprint` (K1 X8 counts both). Whether to also cap consecutive receipts that lack a model report should be decided **after** K2 measures how often reports go missing (cache hits), not fixed in advance. |
| K6-D3a | Common chat settings (K1 X4) | one `temperature`/`max_tokens` for all chat models, reasoning off wherever the endpoint allows it / per-model values | Jim, **Kevin (before the tag)** | Common settings, each unavoidable difference declared in the manifest. Cell overrides such as `LS-B-t0` become manifest variants. |
| K6-D3b | Digests in `Reply.meta` | opt-in / always | Jim; offered to Kevin | Opt-in: `meta` stays unchanged unless Kevin chooses otherwise. |
| K6-D3c | Parameters not sent (`top_p`, `top_k`, penalties, `seed`) | record them / send explicit values | Jim, Kevin | Record them. Sending them adds profile keys. |
| K6-D4 | Provider pin for each of the four new models | from K2 step 3's table | Jim, **Kevin (before the tag)**: `provider` is a pre-registered profile key | per the table |
| K6-D5 | Spend cap for K2's live preflight | ≤ $0.30 total / other | Jim | ≤ $0.30 as a **new approval**, separate from the 2026-09-29 $1 approval (of which P2 and P5 were capped at $0.55 together). The cap is enforced before each call against the worst case (prompt cost plus `max_tokens` × the completion price), retries included. |
| K6-D6 | Jev instruction sentence | Kevin's proposal / other wording | Jim, Kevin | Accept Kevin's proposal: it restates the goal already in the prompt and adds nothing else. |
| K6-D7 | Frontier model | `anthropic/claude-haiku-4.5`, reasoning off / other | Kevin (Jim informed), **before the tag** | Ask Kevin to confirm. K2 fetches its snapshot, but runs no frontier preflight until confirmed. |
| K6-D8 | Add `reasoning` to Kevin's profile keys | add / do not add (then `gpt-5-nano` is unusable if its reasoning is mandatory, and haiku relies on reasoning being off by default) | **Kevin** | Add it, if the snapshots show it is needed. K2's snapshots answer that before the query is sent. |
| K6-D9 | How a Jev reply outside the criteria is surfaced (K3 F3) | an empty reply with `reply_invalid` (keeps Kevin's "unusable reply" class) / raise `BackendError` (Kevin's infrastructure retry, then a halt) | **Kevin** | The empty reply with a marker: it keeps today's classification and costs no retried calls. |

## 4. Steps

| Step | Agent | Action | Outputs | Depends on |
|---|---|---|---|---|
| 1 | primary-producer | Write the P0 addendum (§2) | P0 packet addendum | — |
| 2 | orchestrator | Write `K6-decisions-2026-09-30.md` from §3; add the D4 table and the D8 evidence after K2 steps 2–3 | decisions file | K2 steps 2–3 |
| 3 | `@adversarial` | Challenge each recommendation for neutrality and for whether it follows from the facts | findings | 2 |
| 4 | orchestrator | Present to Jim; record each answer with the date | decision rows | Jim |
| 5 | primary-producer | Draft the pre-tag query (D3a, D4, D7, D8, D9, reproduction inputs, the echoed key), marked as a final draft for Jim to send | `K6-pretag-query-to-kevin.md` | 4 |
| 6 | orchestrator | Record Kevin's answers when Jim relays them | decision rows | Kevin |

## 5. Acceptance

- The five answers are recorded in the P0 packet with the date; no earlier text changes.
- Every open decision states its options and consequences neutrally, and names who decides.
- No agent sends the query; Jim does.

## 6. Selections (2026-09-30)

Jim's selections are recorded in `K6-decisions-2026-09-30.md` §3. Summary:
- D1: defer.
- D2: accept; cap later.
- D3a: split by model type.
- D3b: always on.
- D3c: explicit neutral values plus a derived seed.
- D5: formula cap, ceiling $0.30.
- D6: Kevin's wording.

K6 steps 1–4 are done by this record. D3a–c, D4, D7, D8 and D9, and the seed-plumbing design point (K1 §7), go
to Kevin in the pre-tag query (step 5).
