# Specification: the v15 continuous double auction (Experiment 1's market)

**Status:** draft v1, 2026-10-12. Integration plan item T1-6 (decision D4). Kevin approved it in Jim's consolidated
report (D26; item 5: B, 13 October) with five text corrections, made on 2026-10-18 (§1, §5, §5.1, §9, §10, §11).
**Normative source:** Experiment 1's driver `Projects/AgenticCapital/experiment1/sim/ac_sim.py` (v15) on
baseAgent `v0.1.0` (commit `281a8de`); where this text and that code disagree, the code and the recorded runs decide,
and the disagreement is a defect in this text. **Vectors:** `docs/specs/cda-v15-vectors/` (§11). **Random numbers:**
`docs/specs/rng-cpython-mt19937.spec.md` (T1-7, pull request #84).

## 1. Purpose and scope

This document defines the market Experiment 1 runs, precisely enough that an independent implementation —
`baseagent.markets.cda` (the `models.cda` alias) on baseAgent 0.2 (plan item T2-1 to T2-3), the Wasm component (T4-2)
and the five native ports (T4-3 to T4-7) — can reproduce Experiment 1's control runs event for event. It covers the
parameters, the roster and its random streams, the order book, one period, the four non-LLM strategies (covering
seven arms), the event
stream and its hash, the LLM decision seam, and the conformance levels. It does not cover the analysis (run measures and tests), the production layer (journal, call caps,
receipts) or the prompt text, which is fixed by reference (§9).

Line references are to `sim/ac_sim.py` on `main` (v15) and to baseAgent files at `v0.1.0`.

## 2. Parameters (configuration v15, `config/experiment1_v15.json`)

| Name | Value |
|---|---|
| Periods per run | 5 |
| Quote turns per period | 20 |
| Quiescence ticks | 8 |
| Price grid | low 10, step 5 by default (a run may set `grid_step`, e.g. 1); `high` 110 is informational |
| Capacity `Q` | `null` (no cap) or 5; "first come, first served; the period ends at the trade that reaches the cap" |
| Initial wealth per trader | 100 |
| Formal capacity when uncapped | 15 (a check, not a rule) |

**Worlds.** Each has 15 buyer values and 15 seller costs, in this order, and the band `c_min` = 10, `v_max` = 110:

| World | Values | Costs |
|---|---|---|
| symmetric | 110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12 | 10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108 |
| steep | 110, 95, 80, 65, 50, 47, 44, 41, 38, 35, 32, 29, 26, 23, 20 | 10, 25, 40, 55, 70, 73, 76, 79, 82, 85, 88, 91, 94, 97, 100 |
| lopsided | 110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12 | 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 32, 34, 36, 38 |

**Arms.** `ZI-C` (policy `zi`, constrained), `ZI-U` (`zi`, unconstrained), `TAKE` (`take`), `ZIP`, `ZIP-posted`,
`ZIP-tuned` (`zip`), `GD` (`gd`); and the LLM arms `LLM-A`, `LLM-B`, `LLM-B-U` (§9). All are constrained except ZI-U
and LLM-B-U. ZIP's
parameter sets:

| Set | beta | gamma | initial margin m | cr | ca |
|---|---|---|---|---|---|
| `zip_published` (ZIP, ZIP-posted) | [0.1, 0.5] | [0.0, 0.1] | [0.05, 0.35] | 0.05 | 0.05 |
| `zip_tuned` (ZIP-tuned) | [0.09931934366455454, 0.15430917194595967] | [0.09410636327257658, 0.1420406940239633] | [0.025620849224528078, 0.11793171767758118] | 0.03461330719729248 | 4.2764120994758725 |

ZIP and ZIP-tuned learn from the latent price; ZIP-posted from the posted (rounded) price (§6.3).

## 3. Roster and random streams

- **Traders.** Buyers get agent ids 0–14 in the world's value order; sellers 15–29 in its cost order. The model's agent
  list is in id order and never changes.
- **Streams** (T1-7 spec, §2): the model stream `Random(seed)` (integer seed), used only for the activation order; and
  one substream per trader, `Random(f"{seed}\x00{aid!r}")`, used for that trader's draws. Building the model draws
  nothing (no LLM selection, no harness assignment).
- **ZIP initial state** (`ac_sim.py:297-303`), for each trader in id order, from its own substream, in this order:
  `mg = m_lo + (m_hi − m_lo)·random()`; `beta = beta_lo + (beta_hi − beta_lo)·random()`;
  `gamma = gamma_lo + (gamma_hi − gamma_lo)·random()`; `prev = 0.0`; `margin = −mg` for a buyer, `+mg` for a seller.
  No other arm draws at construction.
- **Menus** (`ac_sim.py:91-101, 264-267`). A trader's legal range is `[c_min, value]` for a constrained buyer,
  `[cost, v_max]` for a constrained seller, and `[c_min, v_max]` for every trader in an unconstrained arm. Its menu is
  every grid point `10 + k·step` with `ceil((lo − 10)/step) ≤ k ≤ floor((hi − 10)/step)`, ascending.

## 4. The order book (baseAgent `models/zi_traders.py` `Market`, at `v0.1.0`)

- The book holds at most one standing bid and one standing ask, each a price and its owner.
- **A bid** at price `x`: if a standing ask exists and `x ≥ ask`, the trade executes **at the standing ask's price**;
  otherwise, if there is no standing bid or `x >` the standing bid, `x` becomes the standing bid; otherwise nothing
  changes ("ignore").
- **An ask** at price `x` is the mirror image: it trades at the standing bid's price when `x ≤ bid`; it stands when
  there is no standing ask or `x <` the standing ask; otherwise it is ignored.
- **A trade** records the price for both the buyer and the seller (a "fill"), appends the price to the period's
  transactions, and clears both sides of the book.
- A trader's realized surplus is `value − price` (buyer) or `price − cost` (seller); booking a fill sets it and makes
  the trader inactive for the rest of the period.

## 5. One run, period by period (`ac_sim.py:539-569, 595-671, 674-808`)

For each period `p` = 0…4:

1. Emit `pstart`. Reset the market (empty book, no fills, no transactions) and every trader (active, surplus 0).
   ZIP and GD learning state carries over from earlier periods.
2. **Turns** `t` = 0…19. At the start of each turn draw the activation order: copy the agent list (id order) and
   `shuffle` it with the model stream; emit `turn` with that order. Then, for each trader in order (its position is
   the slot `s`):
   - an inactive trader does nothing and emits nothing;
   - a trader with an unbooked fill (it was the standing side of a trade) books it: its surplus is set, it becomes
     inactive, and a `book` event with `when: "turn"` is emitted; it makes no decision this turn;
   - otherwise the trader has a **decision opportunity** (opportunities are numbered from 1 across the run; with a cap
     the turn ends before a further trader is reached): the context
     is `{oid, p, t, s, a, bk, n}` where `bk` is the book `[bid price, bid owner, ask price, ask owner]` (nulls when
     empty) and `n` the number of trades so far this period (the period's transactions); for ZIP and GD a learning-state snapshot `st` is added
     (§6). The strategy chooses a price (§6), the quote is submitted (§5.1), and an `opp` event is emitted.
   - With a cap `Q`: after any slot, once the period has `Q` trades, the turn ends at once and the period stops with
     cause `capacity`.
3. After each turn (including the one a capacity stop ends), the tick count rises by one. If the turn had no trade, a
   counter of consecutive quiet turns rises, and the period stops with cause `quiet` once the counter is at least 8
   **and**, at the end of that turn, the book is empty; a turn with a trade resets the counter. The tick count and the quiet counter start at 0 each period. If no rule stops it, the period ends after turn 19 with cause
   `turn_limit`.
4. **End of period.** `expired` lists the standing bid's quote id, then the standing ask's (side order, whichever
   stand); GD marks their messages rejected; ZIP gets no feed. Empty the book.
   Then, for each trader in id order that is still active and holds an unbooked fill, book it and emit `book` with
   `when: "end"` (the settlement rule: every outstanding fill is booked when a period ends). Each trader's period
   surplus is added to its wealth. Emit `pend`.

After the last period emit `end` with every trader's wealth, in id order.

### 5.1 Submitting a quote (`ac_sim.py:595-671`)

Every submitted price gets the next quote id (`qid`, from 0 across the run), ignored quotes included; a no-quote gets
none. Trades are numbered likewise (`tid`). The market ceiling is `v_max` (110); it does not affect matching. The driver keeps a mirror of which quote
id stands on each side. A buyer submits a bid, a seller an ask, through its market handle; the outcome is one of:

- **trade** — the crossing trader books its fill at once (it becomes inactive); the counterparty (the standing quote's
  owner) books later (§5 step 2 or 4). **Order of effects (the reference: Experiment 1's driver, `ac_sim.py:641-649`):**
  the trade records both fills first (each trader of the trade now holds a fill), then the crossing trader books its
  fill, then the ZIP feed runs, then GD updates its message statuses and its trade count, and the `opp` event is
  emitted last. **Permitted:** booking the crossing trader after the ZIP feed instead (GD's update, then the feed, then
  the booking); the two orders give identical draws, because a trader holding an unbooked fill is unavailable to the
  feed either way (and all five ports reproduce the record with either order). What a conforming
  implementation must ensure is that both fills are recorded before the feed runs. The outcome records `tr = {tid, sq, cl, buyer, seller, price, booked_now}`:
  `sq` the standing quote it crossed, `cl` the same-side standing quote the trade cleared (or null), and `booked_now`
  the crossing trader. The mirror empties.
- **stand** — the quote improves its side; `x` is the same-side quote it displaced (or null).
- **ignore** — the quote did not improve its side.

## 6. Strategies (non-LLM)

### 6.1 ZI (ZI-C, ZI-U) — `ac_sim.py:352-354`

Choose `menu[randint(0, len(menu) − 1)]` from the trader's substream. (The ZI market's own pricing rule in
`zi_traders.py` is not used.)

### 6.2 TAKE — `ac_sim.py:356-362`

A buyer with a standing ask below its value bids the ask price; a seller with a standing bid above its cost asks the
bid price; otherwise ZI. No draw is made when it takes.

### 6.3 ZIP — `ac_sim.py:365-408`

- **Latent price** `valuation·(1 + margin)`. **Posted price**: clamp the latent price into the constrained legal range,
  then the nearest point of the menu on that range at the run's grid step, ties to the lower price. The quote is always the posted price.
- **Learning price** `p`: the latent price (ZIP, ZIP-tuned) or the posted price as a float (ZIP-posted).
- **Update** toward a target `τ`: `change = (1 − gamma)·beta·(τ − p) + gamma·prev`; `prev = change`;
  `new = (p + change)/valuation − 1`; a buyer adopts `new` only if `−1 ≤ new < 0`, a seller only if `new > 0`.
- **Feed.** After every trade (`accepted`, at the trade price `q`, on the standing side) and after every quote that
  stands (`not accepted`, at its price, on its side) — not after an ignored quote — every trader, in id order, considers
  an update (a trader's `prev` changes on every update, whether or not its new margin is adopted). For each trader: compute `p`, then whether it is **available** (active and without an unbooked fill), then
  apply the first rule that matches:

  | Trader | Accepted | Not accepted |
  |---|---|---|
  | seller | `p ≤ q` → raise toward `up(q)`; else if side is bid, available and `p ≥ q` → lower toward `down(q)` | side is ask, available, `p ≥ q` → `down(q)` |
  | buyer | `p ≥ q` → lower toward `down(q)`; else if side is ask, available and `p ≤ q` → raise toward `up(q)` | side is bid, available, `p ≤ q` → `up(q)` |

  where `up(q) = q·(1 + cr·r₁) + ca·r₂` and `down(q) = q·(1 − cr·r₁) − ca·r₂`, with `r₁` then `r₂` drawn from **that
  trader's** substream only when the rule applies. **Normative:** draw `r₁` and `r₂` as two separate statements, `r₁`
  first; in languages that do not fix the order of evaluation within an expression (C, C++), never draw both inside one
  expression. Evaluate the arithmetic in the order written, in IEEE-754 binary64, without fused multiply-add or
  fast-math.
- **Snapshot** `st = {margin, prev}` before the decision.

### 6.4 GD — `ac_sim.py:411-451, 642-665, 714-719`

- **Messages.** A quote that stands becomes a message `{side, price, status: pending, episode}`, where the episode is
  the number of trades so far in the run. When a trade crosses a standing quote that quote's message becomes
  `accepted`; a same-side standing quote cleared by the trade, a displaced quote and a quote that expires at period
  end become `rejected`. Messages carry across periods. One shared message history for all GD traders is conformant: every GD
  trader sees the same public events from the start of the run, so per-trader copies are always identical.
- **Window**: messages with `episode ≥ trades so far − 5` and status not pending, in the order the messages were
  created (quote order). The trade count is run-wide (not reset at a period's start).
- **Belief** of a seller at price `x`: `num` = asks accepted at ≥ `x` plus bids (accepted or rejected) at ≥ `x`; `den` = `num` + asks
  rejected at ≤ `x`; a buyer's is the mirror (bids accepted at ≤ `x` plus asks at ≤ `x`; plus bids rejected at ≥ `x`).
  The belief is `num/den`, or 0 when `den` is 0.
- **Choice** over the menu: a price that would cross has value `v − ask` (buyer) or `bid − c` (seller); a price that
  would be ignored has 0; a price that would stand has `(v − x)·belief` (buyer) or `(x − c)·belief` (seller), or no
  value when the window is empty. With an empty window, choose among strictly profitable crossings only, or fall back
  to ZI when there are none. Scan in descending price order for a buyer, ascending for a seller, and keep the first
  price whose value exceeds the best so far by more than 1e−12.
- **Snapshot** `st = {window: |W|, fp}`, where `fp` is the first 16 hexadecimal digits of the SHA-1 of the window
  joined as `{side initial}{price}{status initial}{episode}` with commas (lowercase hex; an empty window gives
  `da39a3ee5e6b4b0d`).

## 7. Ledger rules and checks

The driver checks, and records as violations (never in the stream): the book transition of every submission against
§4, the quote-id mirror, one unit per trader per period, the capacity and its stop, surplus conservation, per-trader
ledgers, the formal and sharp gain caps, and (constrained arms) the no-loss and quote-certificate conditions. Every
control run of the record has zero violations. A conforming implementation should make the same checks.

## 8. The event stream and its hash

Every event is a JSON object with `e` (its index from 0) and `k` (its kind), plus:

| `k` | Fields |
|---|---|
| `start` | `world`, `arm` (the resolved arm: `label`, `policy`, `unconstrained`, and for ZIP `zip_params` with all eight values and `zip_learning`; for LLM arms `tier` and `model`), `Q`, `seed`, `periods`, `grid_step`, `descending`, `code`, and `run` when given |
| `pstart` | `p` |
| `turn` | `p`, `t`, `order` (agent ids) |
| `opp` | `oid`, `p`, `t`, `s`, `a`, `bk`, `n`, `st` (ZIP and GD), `d` (the price, or null), `who` (`rule` or `model`), `r` (the reason a reply was unusable, or null), `llm` (LLM arms), `q` (the quote id, or null), `o` (`trade`, `stand`, `ignore`, or null), and `tr` (trade) or `x` (stand) |
| `book` | `p`, `t`, `s` (both null at period end), `a`, `price`, `when` (`turn` or `end`) |
| `pend` | `p`, `stop` (`turn_limit`, `quiet` or `capacity`), `ticks`, `bk` (the book before expiry), `expired`, `trades` |
| `end` | `wealth` |

**Encoding.** The stream is the list of events encoded as JSON with keys sorted, separators `,` and `:` and no
whitespace, Python `json` with `ensure_ascii` (non-ASCII and DEL as lowercase `\uxxxx`, UTF-16 surrogate pairs above
U+FFFF; `/` not escaped), `null` for none, integers as integers, and floats as Python's `repr` (the
shortest text that round-trips). **Trace hash**: the SHA-256 hex digest of that text's UTF-8 bytes
(`ac_sim.py:136-145`).

`start.code` is the code identity of the implementation that made the run, so it differs between implementations. Two
derived hashes make streams comparable:

- **Recorded-identity hash.** Set `start.code` to the identity recorded with the controls (`vectors.json`,
  `recorded_code_identity`) and hash. For a conforming run this equals the recorded `trace_sha`.
- **Canonical hash.** Set `start.code` to null and hash. `vectors.json` gives it for every saved stream.

## 9. The LLM decision seam (`ac_sim.py:465-488`; tiers A and B)

An LLM arm replaces §6 with: render a prompt from the trader's role, value, menu, the capacity, the turns and
quiescence settings, whether the menu is unconstrained, the menu order (`descending`) and, in tier B only, the book with
a flag on each side saying whether the standing quote is the trader's own and, in capped cells, the trades so far this
period (`sim/prompts.py`, whose SHA-256 is part of the code
identity); ask the model through the production layer; classify the reply with the strict index parser
(`classify_reply`: a usable reply gives a menu index; otherwise `empty`, `out_of_range` or `unparseable`). **No
substitution**: an unusable reply is a no-quote (`d`, `q`, `o` null; `who` `model`; `r` the reason). The `opp` event
carries `llm = {ps, rp, ix, att, rid, meta?}`: the prompt hash, the reply, the parsed index, the attempts and the
request id. Tier B shows the book, and in capped cells also the trades so far this period, which tier A does not
(`sim/prompts.py:41`); that is the only market information tier A lacks. Implementations other than Python reproduce
LLM runs by **replay** (§10) until the shared gateway (plan item T4-9) lets them make new calls.

## 10. Conformance levels

1. **Replay.** Given a saved stream, serve each opportunity's recorded decision (`d`, `who`, `r`, and `llm`), regenerate
   every other event, and produce the same canonical hash. Test: the 132 saved streams (`vectors.json`).
2. **Draw level.** From `(world, arm, Q, seed, grid_step)` alone, produce the stream whose recorded-identity hash equals
   the recorded `trace_sha`. Test: all 44,000 control runs (`vectors.json`, `controls`), the development block, seeds
   100001 to 101000 (not the comparator block, 300001 to 301000). This needs §6 to the bit:
   IEEE-754 binary64 arithmetic in the order written (no fused multiply-add, no fast-math) and the T1-7 generator.
3. **Statistical** (for LLM arms with new calls; to be specified with T4-9): distributions of run measures, not
   identity.

An implementation reports the framework version, this specification's version (v15), Experiment 1's configuration
version it was checked against (v15), and the highest level it meets.

## 11. Vectors (`docs/specs/cda-v15-vectors/`)

- `vectors.json` (made by `make_vectors.py`, which runs no simulation): pins the control-run record
  (`results/controls_v15_runs.jsonl.gz`, by sha256; 44,000 runs: the development block, seeds 100001 to 101000, not
  the comparator block, 300001 to 301000), gives the recorded code identity, and lists the 132
  saved streams (three seeds per cell) with each file's sha256, its recorded trace hash and its canonical hash.
  `make_vectors.py` checks that every saved stream hashes to its recorded `trace_sha`; `--check` confirms that the file
  regenerates byte-identically.
- The record itself was made at `v0.1.0`, and the replay oracle (plan item T0-3) confirmed on 2026-10-12 that `v0.1.0`
  reproduces all 44,000 runs and all 132 streams.
- Inputs are control arms only (decision D9). LLM-arm records join after John and Kevin release the results (T5-2).

## 12. Open points for Kevin's review

1. **GD ties.** "Ties to the price more likely to trade" is implemented by scan order with a 1e−12 margin (§6.4).
2. **Settlement.** Fills are booked at the owner's next turn, or at period end (§5); confirm this is the v15 rule the
   analysis assumes. **Confirmed (Kevin, 13 October: "Section 12: settlement, yes").**
3. **Parameter provenance.** The configuration marks ZIP's published parameters and GD's source "[verify]".
