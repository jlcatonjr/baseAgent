# P3 — Hayek information treatment as capability grants

- **Parent:** `00-metaplan.md` · **Branch:** `ac-p3-hayek` (branched from `ac-p4-models`) · **Status:** MERGED to `main` 2026-09-29 (REVISED v3 plan;
  the Design and Verification sections below describe what was built)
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

**Composition (same sentence in metaplan, P3, P4):** P4 step 1 ships `CDAMarketModel(information="none")` with a hook that calls `models.cda.information.mint(model, trader, treatment)`; P3 owns `information.py` only and never edits `model.py`. Treatments: the strings in `information.TREATMENT_STRINGS`, i.e.
`"none" | arm | arm "+tierb"` with `arm ∈ {"private", "complete:aggregate", "complete:named"}`; any other string,
including bare `"complete"`, is refused. Capabilities are minted per trader at
construction, as endowments (`HARNESS_ALIGNMENT.md` §4). `"none"` mints nothing. The treatment is recorded in
the model's trace metadata by P4's trace output.

- `OwnValuationView` (every arm) — the holder's own value or cost, rendered as "Your value is X." / "Your cost
  is X."; under `complete:named` also the holder's id in the schedule.
- `HistoryView` (every arm) — the public trade record (prices, by period; last `MAX_TRADES = 20` trades).
- `ScheduleView` — only under `complete:aggregate` (demand and supply steps, no identities) or
  `complete:named` (per-trader schedule). There is no default: which content Smith's complete-information
  subjects saw is unverified (closed access; see `P3-smith1982-verification.md`), so the caller must choose.
- `+tierb` — Kevin's two Tier-B views, **not part of Smith's design**: all public shouts including rejected
  ones (last `MAX_SHOUTS = 10`, from P4's `ShoutFeed`) and `OwnQuoteView.standing_quote_is_mine()`.
- `render_information(views) -> str` and `InformedLLMTrader` (an LLM trader whose `_choose_price` adds
  `render_information` to the handle-based context), so the treatment actually reaches a model. Minting a
  non-`none` treatment for a trader that does not read it raises `TypeError`.

## Verification

- **No-perturbation (placebo) check:** zero-intelligence outcomes are identical across all 7 treatment strings for
  the same seed. This proves granting views consumes no random draws; it is not the manipulation check.
- **Manipulation check:** with `InformedLLMTrader` and a scripted backend, each treatment's prompt contains
  exactly its treatment's sections (schedule only under the `complete:*` arms; shouts and own-quote only with
  `+tierb`; nothing added under `none`, whose prompt is byte-identical to `LLMTrader`'s).
- **Authority surface:** the public (non-underscore) methods of each trader's capabilities under `"private"`
  return no value or cost other than the trader's own. Python confinement here is discipline, as
  `baseagent/capability.py` states; the object graph is reachable through private attributes, and a real
  boundary is the WASM or SES tier.
- History retention across periods; golden prompt fragments per treatment.

## Outputs

Registry rows `CDA-E1H-A` (complete:aggregate vs private) and `CDA-E1H-N` (complete:named vs private), status
`build` until the Smith content is verified, a trace flag for the treatment, and the hand-back to Kevin (P6):
which views exist and how their renderer can read them through grants.

## Steps

| # | Step | Depends |
|---|---|---|
| 1 | Verify Smith 1982 design via `@reference-manager` | — |
| 2 | Trade history, `OwnQuoteView`, `render_information` against plain `Market` fixtures (unit tests) | — |
| 3 | `ScheduleView` (content per step 1), shout history via P4's `ShoutFeed`, `mint()`; `InformedLLMTrader` | 1, P4 step 1 |
| 4 | Placebo, manipulation and authority-surface tests | 3 |
| 5 | Registry row (after P2 merged); `@code-hygiene`; merge after P4 | 4, P2, P4 |
