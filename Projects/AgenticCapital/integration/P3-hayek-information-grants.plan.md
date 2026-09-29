# P3 — Hayek information treatment as capability grants

- **Parent:** `00-metaplan.md` · **Branch:** `ac-p3-hayek` (branched from `ac-p4-models`) · **Status:** REVISED v3 (second `@conflict-auditor` pass applied) (after `@adversarial` and
  `@conflict-auditor`, 2026-09-29)
- **Source:** Vernon Smith program note §2 (Smith 1982, the Hayek hypothesis). Under private information the
  trader knows its own value, the standing quotes and the public history; under complete information "all
  values and costs are public".

## Findings this rests on

- `MarketHandle` grants only `post_bid`, `post_ask`, `best_bid`, `best_ask`, `ceiling`, `my_fill`
  (`zi_traders.py:126–157`). `Market.transactions` (line 80) is the period's prices, reset each period.
- The ZI LLM seam's prompt is fixed at `zi_traders.py:272–275`; the route for a different prompt is an LLM
  trader class passed to the model (`llm_agent_cls`, line 331).
- Kevin's LLM arm renders its own prompts (`prompts.render`) from its own book mirror, outside the harness tier.

## Design (`models/cda/information.py`; composes with P4's `CDAMarketModel`)

**Composition (same sentence in metaplan, P3, P4):** P4 step 1 ships `CDAMarketModel(information="none")` with a hook that calls `models.cda.information.mint(model, trader, treatment)`; P3 owns `information.py` only and never edits `model.py`. Treatments: `information ∈ {"none", "private", "complete"}`; capabilities are minted per trader at
construction, as endowments (`HARNESS_ALIGNMENT.md` §4). `"none"` mints nothing. The treatment is recorded in
the model's trace metadata by P4's trace output.

- `HistoryView` — the public record: trades so far (prices, by period) and, because every shout is public in an
  oral double auction, the public shout events from P4's `ShoutFeed`. `recent_trades(k)`, `recent_shouts(k)`,
  `trades_this_period()`.
- `OwnQuoteView` — `standing_quote_is_mine()`. **Tier-B parity** with Kevin's prompt, not part of Smith's design;
  labelled so.
- `ScheduleView` — minted **only under `"complete"`**. Returns all values and costs. Its exact content (named
  per-trader values vs aggregated curves) is fixed only after `@reference-manager` verifies Smith 1982
  (Economic Inquiry 20(2)) against the paper's tables, as Kevin's note itself asks.
- `render_information(views) -> str` and `InformedLLMTrader` (an LLM trader whose `_choose_price` adds
  `render_information` to the handle-based context), so the treatment actually reaches a model.

## Verification

- **No-perturbation (placebo) check:** ZI-C outcomes are identical across the three treatments for the same
  seed. This proves granting views consumes no random draws; it is not the manipulation check.
- **Manipulation check:** with `InformedLLMTrader` and a scripted backend, the prompt contains the schedule only
  under `"complete"`, and the history only under `"private"`/`"complete"`.
- **Authority surface:** the public (non-underscore) methods of each trader's capabilities under `"private"`
  return no value or cost other than the trader's own. Python confinement here is discipline, as
  `baseagent/capability.py` states; the object graph is reachable through private attributes, and a real
  boundary is the WASM or SES tier.
- History retention across periods; golden prompt fragments per treatment.

## Outputs

Registry rows for the Hayek cell (after P2), a trace flag for the treatment, and the hand-back to Kevin (P6):
which views exist and how their renderer can read them through grants.

## Steps

| # | Step | Depends |
|---|---|---|
| 1 | Verify Smith 1982 design via `@reference-manager` | — |
| 2 | Trade history, `OwnQuoteView`, `render_information` against plain `Market` fixtures (unit tests) | — |
| 3 | `ScheduleView` (content per step 1), shout history via P4's `ShoutFeed`, `mint()`; `InformedLLMTrader` | 1, P4 step 1 |
| 4 | Placebo, manipulation and authority-surface tests | 3 |
| 5 | Registry row (after P2 merged); `@code-hygiene`; merge after P4 | 4, P2, P4 |
