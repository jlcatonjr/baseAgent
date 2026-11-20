# Kevin's answers to X1–X20 (19 November 2026): record, reply, and the offline work they unblock

*v2, revised after audit (adversarial, conflict-auditor, harness-architect, abm-methodology-expert) · 2026-11-19 · follows `remaining-items-2026-11-16/P01-exp2-registration-decisions.md` (v3)*

## 1. What Kevin sent

Kevin answered all nineteen science items (email, relayed by Jim in session on 2026-11-19), asked one question, made
one request and left one note:

- **Answers.** X1 (a) 2×2; X2 (b) later; X3 both, crossed with X1 (a no-rules card and a rules-stated card: the
  market's rules only, how a quote trades or stands and the period length, generated from code as an extra block);
  X4a (a) off; X4b (a) aligned **if** the draws probe shows the pairing holds long enough, else (b) live; X5 (a)
  `trader.surplus`, stated on the card as resetting each period; X6 (b) diagnostic; X7 (a) neutral variant in the
  no-rules arm, ZI-C and ZI-U; X8 (a) reversed menu as full market runs in the no-rules arm, ZI-C and ZI-U, plus the
  per-state sign test; **eight LLM cells per model**; X10 (b) revise, battery, one revision, rerun, freeze; X12
  Luna only, `openai/gpt-6-luna` by exact id; X13 (a); X14 primary efficiency per period averaged over five periods,
  price path secondary, no-quote rate diagnostic, no warm-up drop, no-quotes in the denominator, ITT; X15 MDE 3 pp at
  80% power at the registered level, a planning pilot on fresh seeds, a floor of 100 runs per cell; X16 (a) four
  primary contrasts, Bonferroni 1.25%; X17 (a) complete blocks, same-seed retry; X18 no temperature, OpenAI only,
  fallback off, model and provider checked per reply, a drift check per stage, cap 64 tokens if reasoning stays off,
  **reasoning open**; X19 (a) randomised by block; X20 all three, (a) and (b) required to match the plain runs
  exactly, on every seed of every block.
- **Engineering items:** no objection to X9, X11, P01-Q1. Note on X11: menu prices 10, 15 and 20 are also buyers'
  lowest bids, so for buyers the misread counter is an upper bound, not a count.
- **Question (X21).** The card's last line asks for "the price quote(trader) returns", which asks the model to stand
  in for the random draw, not to choose a price for the trader's earnings. Kevin asks Jim, as the economist, which.
- **Request (X22).** A reasoning pilot: the harness's `cda.zi` fixture cards, no-rules wording, Luna via OpenAI,
  reasoning effort `none` against `low` (perhaps `medium`), about 50 calls per card per setting; usable-reply rate,
  choice pattern, tokens, cost and time per call; cap $5; only with Jim's go and the D26 approval. If reasoning goes
  on, the output cap must be much larger than 64 and P03's reasoning-reply gate must change.

## 2. What the code says about X21 (the card's wording)

(`W1` was the draft id; it is already a wave id in METAPLAN and P02, so the wording question is **X21** and the pilot
**X22**.)

The 27 October proposal anticipated Kevin's point. §4.1: the LLM arm gets "the rule's legal set with its draw
removed". §4.7: "If the rule's draw stays in the code, the 'desired output' is a uniform random draw, and the
experiment measures how well a model emulates a random number generator, not how it trades. The hole is the
recommended reading." The `cda.zi` card keeps the draw and asks for its value while its instruction names an
objective, so it asks two things at once. **Kevin has found a real inconsistency.**

X21 is Jim's (Kevin delegated it). The work builds **all three readings, none selected**, so Jim chooses on the
cards themselves and the battery and pilot can run on whichever he picks:

| wording | code on the card | what the model is asked |
|---|---|---|
| `code` (act as the code) | verbatim, draw included | the price `quote(trader)` returns (the October battery's reading; §4.7's warning applies) |
| `choose` (choose, draw visible) | verbatim, draw included | you choose the price `quote(trader)` returns, in place of its random draw; the menu price expected to give the highest earnings this period |
| `hole` (§4.1's hole) | the draw line replaced by `return CHOICE` (a declared, round-trip-checked T3 rename) | `CHOICE`, the menu price expected to give the highest earnings this period |

All three carry the X5 text (`trader.surplus` is this period's earnings and is set to 0 at the start of each
period). The letter gives the trade-offs, including two cascades:
- under `choose` and `hole`, `matched_rule` measures chance-level agreement with a draw the model cannot see, not
  rule-following;
- under `hole`, the card's code no longer runs, so the X20(a) obedient replay cannot execute the card; X20(b)'s
  placebo (the rule's own value through the mediated path) still works under aligned draws.

The letter may say which Jim prefers once he has said so; this plan recommends nothing for him.

## 3. What the code says about X4b (draws), before the probe runs

With X4a (a), tools off, the model never sees a draw. In aligned mode the harness draws on the trader's substream and
discards the result except as `rule_value`; in live mode it draws nothing. Nothing else reads a script trader's
substream, and all traders in an LLM cell are script traders (X1). So **for any tool-free model the market paths are
identical in the two modes**, and so are every run-level statistic and the pairing with the plain twin, which comes
only from the shared scheduler stream (one shuffle of all agents per turn) and lasts until a period stops on a
different turn. What aligned adds is the rule's own value at every decision, which (i) the X20(b) placebo needs, and
(ii) `matched_rule` records (at chance level under `choose` and `hole`).

**Criterion, stated before the run, for Kevin to adopt or replace:** aligned if (1) the probe confirms identical
paths across modes for every tool-free stub, so aligned costs nothing at run level, and (2) the registered controls
need the rule's value at each decision. The probe reports the numbers; the letter does not interpret beyond this.

## 4. Goal and non-goals

**Goal:** Kevin's answers recorded; a letter for Jim to send; and the offline machinery Kevin's design needs next,
tested, uncommitted in the worktree until Jim says to commit.

**Non-goals:** no model call and no spend (X22 runs only after Jim's go, Kevin's D26 approval and an `@security`
row); no change to `cda.zi`, Experiment 1's pins, cards or configs, or any default of the plain path; no P03 driver;
no commit, push or PR without Jim's word. D9: nothing reads Experiment 1's LLM-arm results.

## 5. Deliverables

Branch `feat/exp2-kevin-answers-2026-11-19`, worktree `baseAgent.worktrees/exp2-kevin-answers`, from
`origin/dev/main` `6e418dfc` (which already carries P02's machinery: per-arm pins, extras-text hashing).

**A. Records**
- A1 (done). `remaining-items-2026-11-16/decisions.csv` is the live record (the memo and Kevin's email point to
  it; P01 §5's `experiment2/registration/decisions.csv` was never created, a drift noted here). X1–X20 recorded with
  Kevin's words, 2026-11-19, the channel. Status values added: `conditional` (X4b: decided, subject to a stated
  condition) and `partial` (X18: decided except reasoning). New rows: X11-n (Kevin's note, pending Jim's adoption),
  X21 (wording, Jim's), X22 (pilot). Kevin's email kept verbatim in `integration/kevin-answers-2026-11-19/`.
- A2. `experiment2/registration/REGISTRATION_SPEC_DRAFT.md` (P01 §5's path): the answers laid out as a registration
  skeleton, every open item marked (X21, X4b, X18 reasoning, the X15 counts, X20 on hole cards, the P03 reasoning
  gate).

**B. Offline machinery (no model calls)**
- B2 first (the probe and battery use it).
  - Nine new seams in `baseagent/markets/script_seams.py`, from one factory, `cda.zi` untouched:
    `cda.zi.{code,choose,hole}`, `cda.zi.neutral.{code,choose,hole}`, `cda.zi.reversed.{code,choose,hole}` (P01's
    `cda.zi.neutral` / `cda.zi.reversed` with a wording suffix until X21 is ruled; the unchosen six are then removed).
  - **Reversed** is real state, not a display trick: a new `CDAMarketModel(menu_order="descending")` (default
    `"ascending"`, the plain path unchanged) gives traders descending menus; the reversed seams refuse an ascending
    menu and the others refuse a descending one. The card then shows the trader's real menu, its own pin, and an
    obedient replay matches a plain twin with the same `menu_order` exactly (X20 holds).
  - **Neutral**: whole-line T3 renames of `ZIC.quote` and `ZITrader._settle` (identifiers, role literals shown as
    'A'/'B'), neutral prose, an extended banned list; a test runs original and neutral code over every role and price
    and asserts equal results (the round-trip check alone does not prove meaning). No extras allowed.
  - **`market_rules` extra** (base wordings only): a named extractor whose text is the source of
    `Market.submit_bid` or `submit_ask` (by role) and `Market._execute`, extracted and round-trip-checked, plus a
    period sentence filled from `trader.period_facts` (turns, quiescence, Q), which the model sets on script
    traders; it fails closed when they are absent, checks its own text against the banned list, and declares its
    fixed text as `wording` (P02 hashes both). Tests: `ObservedMarket` delegates to the shown code unchanged; the
    sentence's facts hold in a real `kevin_cda` period.
  - **Seam selection**: a `CDAMarketModel(llm_seam=...)` parameter (not an `llm_script` key, which P02's pin parser would refuse), limited to
    `cda.zi` and its family, that `ScriptCDATrader.decide` looks up, so the variants run in real markets.
  - Goldens (`python -m augment.script check --write`), the seam page and the spec's seam table regenerated or
    updated; the tool-fixture test applies to seams that declare tools (hole seams declare none); the test model
    reads the header's call and the object name generically.
- B1. `experiments/exp2/probe_crn_divergence.py`, run once, evidence JSON plus a short report. Symmetric world,
  `kevin_cda`, 5 periods, seeds 0–29, ZI-C and ZI-U, aligned and live. Stubs: obedient-with-tool (control);
  placebo (returns `rule_value`, possible only when it exists); truthful (buyer's highest menu price, seller's
  lowest); midpoint; noisy shading on its own stream; uniform emulator on its own stream; a no-quote stub at rate
  0.2. Per cell: identity of paths across modes (also a test assertion), share of periods whose stop turn equals the
  twin's, share of common turn orders, `matched_share`, rule-value availability, the arm-twin variance factor
  `f = Var(arm-twin)/(Var(arm)+Var(twin))` with a bootstrap interval, and decisions per run (for pricing). No
  sample-size figure (it would anchor X15's sizing).
- B3. `experiments/exp2/comprehension_battery.py`: synthetic states disjoint from the run world (values and costs on
  residues mod 7 other than the run world's 5 and 3; asserted: no battery card hash equals a run-card hash), both
  roles, ZI-C and ZI-U menus, every seam; items scored only against what that card states (legal reply, payoff at a
  price, trade price from the standing order, the period reset, what the reply decides; period length only on
  rules-stated cards), correct answers spread across positions, a uniform-guess baseline per item type; tested with
  an oracle (100%) and a garbage model (0%).
- B4. `experiments/exp2/index_misreads.py`: per arm, model and role, the share of usable price replies that are also
  valid indices; buyers labelled an upper bound (Kevin's note, pending Jim's adoption as X11-n).
- B5. `experiments/exp2/reasoning_pilot.py` (X22): dry run by default (plan, card hashes, worst-case cost per call
  and in total; reads no key; aborts if the total worst case exceeds $5, never trims). `--live` refuses unless: a
  TTY; the approval file is identical on `origin/main`; it names Jim's go, Kevin's D26 approval and an `@security`
  row that exists on `origin/main`'s log with PASS or CONDITIONAL PASS for scope X22. Spend through a fixed ledger
  with reservation before every call (`_live_spend.py`); Luna pinned to OpenAI, fallbacks off, served model and
  provider checked on every reply. Settings: effort `none` (cap 64, Kevin's X18), `low`, and `medium` (Kevin's
  "perhaps"); cap 4096 for `low`/`medium` (the plan's choice, cap hits counted). Cards: Kevin's five non-tool
  `cda.zi` fixtures by default; `--seam` adds the X21 wordings if Jim wants them. Not run in this session.

**C. Letter** — `integration/kevin-answers-2026-11-19/letter-to-kevin-2026-11-19.md`, for Jim to send.

## 6. Questions for Kevin (in the letter)

1. X20 on hole cards (the obedient replay cannot execute them; the placebo can).
2. The neutral variant's scope: identifiers only, or identifiers and prose; the substitution table attached.
3. X16 sidedness (two-sided assumed nowhere yet; ask).
4. X12 exact id: OpenRouter's slug is the alias; the dated endpoint `openai/gpt-6-luna-20260922` is checked on every
   reply. Also: the OpenAI endpoint in the frozen snapshot is the `flex` service tier, which matters for X17's
   retries and run time.
5. X22: Kevin's card only, or also the wording Jim picks.
6. X4b: the criterion in §3, his to adopt or replace.
7. A dependency he named: if reasoning goes on, the output cap and P03's reasoning-reply gate change (a P03 row).

## 7. Steps and governance

Steps: `kevin-answers-2026-11-19.steps.csv`. Rule 9 (this plan, in the gitignored `tmp/by-week/` of the shared
checkout: that is the only file written there). Rule 8 (`@conflict-auditor` closes). `@security` reviews B5 and
the branch. C-5: nothing destructive. No spend. D9 holds.

## 8. Risks

- Nine seams are sprawl until X21 is ruled; the plan removes six then.
- The stubs are not a model: the probe shows what the modes make possible, not how Luna behaves.
- `menu_order` touches `model.py`; its default keeps every plain run byte-identical (tested by the existing suite).

## Changes after audit

| Finding | Change |
|---|---|
| W1 collides with a wave id (conflict) | X21, X22 |
| Plan built on its own W1 recommendation; "choose with draw visible" is a third reading (adversarial; conflict) | three wordings built, none selected; cascades for `matched_rule` and X20(a) stated |
| Probe can't separate aligned from live with tools off (methodology; adversarial) | the equality is a test assertion; §3 states it and a criterion before the run; placebo, noisy and no-quote stubs added; stop-turn equality and bootstrap intervals reported |
| Illustrative n would anchor X15 (adversarial) | removed; decisions per run kept for pricing |
| Reversed card shows a menu the trader doesn't hold; X20 can't match (harness; methodology) | `menu_order` model parameter plus reversed seams that refuse the wrong order |
| Parity tests can't run without seam selection (harness) | `llm_script["seam"]` option |
| Whole-line renames unchecked for meaning; extras skip the banned check; `_execute` and period facts missing (harness) | semantic-equivalence test; the extractor checks banned words; `_execute` shown; facts tested in a real period |
| Plan's hashing note out of date: P02 already hashes extras' text (harness) | corrected |
| Battery: legal item trivially passed; horizon on cards that don't state it; disjointness (methodology) | uniform baseline per item; items per card; residue-disjoint states with a hash assertion |
| Approval file self-attesting; budget not shown; plan choices presented as Kevin's (adversarial) | `origin/main` identity and logged row required; worst case shown, abort over cap; choices labelled |
| Local commit without Jim's word (conflict) | no commit; changes stay in the worktree |
| decisions.csv location drift; status values; X11-n adoption (conflict) | noted; `conditional`/`partial` defined; X11-n pending Jim |
