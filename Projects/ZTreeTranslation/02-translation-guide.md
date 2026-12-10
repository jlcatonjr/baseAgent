# 02 — Translating z-Tree treatments into baseAgent (C, C++, Rust, Python, Julia, JS, Endo.js/SES)

> **Target reader:** the `@ztree-expert` agent and baseAgent engineers porting a z-Tree treatment into
> one or more of the repository's languages. Read `01-ztree-platform-reference.md` first. This guide
> cites it as `01 §n`, and cites the manual as `[ZT §x.y]` (Fischbacher, Bendrick, and Schmid 2019).
>
> **Grounding:** baseAgent identifiers named here were checked against the working tree on 2026-09-29
> (Python `baseagent/`, `augment/`, `models/`; `ports/{c,cpp,rust,endojs,julia}`). Runnable examples of
> every idiom are in `examples/` and are documented, with their observed build and run status, in
> `03-worked-translations.md`.

---

## 1. Two translation modes, one equivalence obligation

A z-Tree treatment is a **server-authoritative program over tables**. Humans supply the inputs
(`01` §1). A baseAgent model is a **population of capability-holding agents stepped by a model**. The
two differ in more than notation, so every translation must declare its mode:

| Mode | Goal | What is preserved | Typical use |
|---|---|---|---|
| **R — replication** | Reproduce the treatment's computations exactly, given the same inputs | Record-by-record evaluation, scope resolution, z-Tree numerics, record order, append-only logs. Buggy-looking behaviour is kept too. | validating against a z-Tree `.xls`; replicating a published experiment |
| **I — agentized** | Turn the treatment into an ABM whose subjects are agents with decision policies | The economic institution: payoffs, information sets, admissible actions, timing structure | simulation studies, LLM-augmented subjects, parameter sweeps |

**Equivalence obligations.** A Mode-I translation carries two obligations. Both are **necessary**
checks. Neither is sufficient to show that the translation is "the same institution".

1. **Computational equivalence.** Driven by the same recorded inputs, Mode I must agree with Mode R,
   except at departures listed in the translation record (§9), such as a fixed same-program
   table-function bug (§4.1).
   - Under *Wait-for-all* barriers, the recorded inputs are the per-subject input values.
   - Under *Start if possible* / *Start if* stages, programs run per entering subject (`01` §6.2).
     Auction stages depend on the interleaving of events, and *Leave stage after timeout = Yes*
     injects defaults for whoever timed out. For these, the replay must also drive the **scheduler**:
     entry order, the event sequence within the auction, and who timed out. Replaying values alone
     does not test them.
2. **Information-set equivalence.** Each agent's views must match the treatment's screens (§3). The
   Replay policy ignores its views, so obligation 1 cannot detect a view that leaks or withholds
   information. Check the views separately, item by item, against the screen specification.

An obligation that has not been run is reported as undischarged. The double auction in `03` §3 has not
discharged either.

## 2. Concept map

| z-Tree construct | baseAgent construct | Notes |
|---|---|---|
| human **subject** at a z-Leaf | an `Agent` subclass whose `step`/decide method calls a **decision policy** | policy tiers in §3 |
| `subjects` table (one row per subject) | agent fields for Mode I, or a model-owned `subjects` table (struct of arrays or list of records) for Mode R | `Subject` is 1-based in z-Tree. The in-repo ZI models use 0-based `aid`s in every port, Julia included; Julia's *arrays* are 1-based. Keep an explicit `Subject ↔ aid` mapping. The worked examples use `aid = Subject`. |
| `globals` (one row) | model fields | |
| `summary` (row per period) | `Model.collect(...)` series, or a per-period record list | |
| `session` (survives treatments) | a ledger object owned by the host across runs | cross-treatment carry-over (`FinalProfit`, custom `Income`) [ZT §3.13.3] |
| `contracts` / user table | a **model-owned, append-only** table or event log | never delete rows; state codes such as `-1`/`-2` [ZT §3.6.2] |
| `OLD<table>` | previous-period snapshot | one period back only [ZT §3.13.2] |
| period | one iteration of the model's **period driver** | as `ZIMarketModel.run_period` in `models/zi_traders.py` |
| stage | a **phase** inside the period driver | barrier semantics depend on the Start option (§4.9) |
| program (attached to a table) | a model-owned function executed with the §4.1 loop | agents never run programs |
| **input item** (min/max/resolution) | a decision request whose **admissible set** is `{x : min ≤ x ≤ max, x/res is an integer}` | checked by the handle, fail-closed (§6.2) |
| **output items on the subject's screen** | a **read-only view capability** containing exactly those values | the screen *is* the information set |
| button program | a method on a model-minted **handle**; the model runs it with scope `target : subject : globals` | the agent supplies values, never code (§6.2) |
| checker | a validation predicate inside that handle method | *no*-only = reject (fail-closed); *yes*-only = log a warning and accept |
| display condition | dynamic gating of a view, re-evaluated on every state change | |
| `Group` / matching | a model-owned matching function (`01` §9) | stranger matching needs RNG, see §5 |
| `Profit`, `TotalProfit` | per-period payoff field plus a ledger | reset `Profit` to 0 at every period start [ZT §3.1.6] |
| `later(t) do/repeat` | an event queue keyed on model time | needs a time base (§4.11) |
| stage timeout, auction stage | a tick budget plus quiescence or stop flags | §4.11 |
| parameter table | a configuration table applied in the period-start order (`01` §6.3) | |
| External Program, Table Loader/Dumper, Connector | **explicit, attenuated capabilities or host actions; never ambient** | §6 |

## 3. Replacing humans: policy tiers and information sets

The translation replaces each human subject with a **decision policy**. baseAgent's founding
distinction applies: every subject is first a plain ABM agent, and LLM access is an optional,
POLA-governed augmentation (`CLAUDE.md` Project Purpose).

| Tier | Policy | Capabilities held | Use |
|---|---|---|---|
| **Replay** | returns the input a real subject gave, read from a z-Tree `.xls` (after *Fix File*, `01` §2) or a script | a read-only input script view | **the Mode-R oracle and cross-language conformance** |
| **Rule** | a closed-form or stochastic rule, e.g. zero-intelligence draws inside the admissible set (`models/zi_traders.py`; Gode and Sunder 1993) | screen view + own RNG substream | baselines, sweeps |
| **Augmented** | an LLM chooses inside the admissible set | the above plus `model` (`ModelAccess`) granted by `augment/manager.py` `CapabilityManager.grant`, with a budget and caveats | LLM-subject studies |

Rules that carry over from z-Tree to the policy tiers:

- **The screens bound the information set, but they are not the whole of it.** The baseline view
  exposes the values the subject's active screen renders: output items, contract list boxes filtered
  by *Condition*, and whatever *Display condition* shows. Values are exposed **as displayed**, meaning
  rounded to the item's layout, with `!text` labels in place of raw values, because a raw binary64
  reveals more than the screen did. This is POLA read from the treatment itself. It is also how the
  repo already models information treatments (`models/cda/information.py`: `OwnValuationView`,
  `HistoryView`, `ShoutView`, minted per trader and added with `Endowment.augmented`). Three
  differences must be decided and recorded:
  - **Recall.** A human remembers earlier screens, while `OLD` tables reach back only one period.
    Decide whether the agent sees the history of its rendered screens (perfect recall) or only the
    current one.
  - **Common knowledge outside the tables.** The instructions (payoff function, group size, horizon,
    value distributions) and any oral announcements belong to the information set. Give them to the
    policy as static context.
  - **Timing channels.** A human sees the countdown and the "Please make your decision now" prompt,
    can infer others' speed from how long the waiting screen lasts, and watches offers appear and
    vanish between their own actions. An instantaneous agent loses these. That loss is a recorded
    departure (§4.11).
- **The input item defines the action set.** The policy must return a value in the admissible set
  (`01` §8.1). An augmented agent's answer goes through `augment/llm_choice.py`
  `request_value(model_cap, lo, hi, *, default, ...)`, which **fails closed** to the rule-tier
  default. That guarantees an **integer in `[lo, hi]`**. Any other admissible set (a resolution other
  than 1, fractional values, `!text`/`!radio` label sets) must be mapped to an index range first, with
  the handle re-checking the value. A plain agent pays no LLM cost.
- **LLM-augmented subjects need three further rules:**
  - **Designations are view-minted refs.** Some treatments' inputs *are* designations: whom to
    punish, which partner to choose, which link to form. Those choices must be opaque refs minted by
    the view and valid only in the current view, re-checked for membership when used. They are never
    subject numbers or row indices.
  - **Other subjects' text is untrusted content.** Chat messages and `!string` inputs from other
    subjects reach an LLM's prompt through the model, which holds server authority. Mark them as
    untrusted data in the prompt, never as instructions. The prompt contents also go to an external
    provider, so name the provider as a data recipient in the translation record.
  - **The fallback rate is a study output.** Every failed-closed default is a rule decision
    substituted for an LLM decision. Report how often it happened.
- **The model, not the agent, holds z-Tree's server authority.** Button programs write to other
  records and tables (`contracts.do{…}`, `subjects.do{…}`). In the translation they are model code,
  triggered through a handle, and the agent is given no table access (the confused-deputy rule,
  §6.2). How strongly that is enforced depends on the port: by construction in Rust, only under SES
  for Endo, and by discipline in Python and C, where a handle's private reference to the model is
  reachable by determined code (§6.2).
- **Timing becomes a modeling choice.** Real subjects arrive asynchronously and take seconds to decide.
  An agent decides instantly when stepped. Response-time and `gettime()` semantics are not reproduced,
  and the time base used for timeouts and `later` goes in the translation record (§4.11).

## 4. The preservation contract (Mode R; Mode I except at recorded departures)

### 4.1 Record-by-record execution [ZT §3.2.2]

Execute each z-Tree program with **the record loop outside and the statements inside**. Table
functions read the **live** columns, including cells already overwritten earlier in the same pass and
cells not yet computed, which read as 0 (§4.3):

```text
run_program(T, prog, cond):
    for r in records(T) in table order:          # Subject order for subjects; creation order for contracts
        if cond is None or cond(r): prog(r)      # every statement of prog, for this r, before the next r
```

- **Vectorizing is safe only when** no table function in the program reads a column that the same
  program assigns. A translator may apply this check statically, and when it passes, a column-wise or
  SIMD implementation is equivalent. When it fails, Mode R keeps the loop. The manual's guessing-game
  and first-price-auction examples are split across programs precisely to avoid this trap
  [ZT §3.2.10, §3.3.8].
- A treatment that *does* contain the trap (a table function over a column assigned earlier in the
  same program) yields order-dependent results in z-Tree. Mode R reproduces them. Mode I may correct
  them only as a recorded departure.

### 4.2 Scope resolution [ZT §3.2.4, §9.2]

- Resolve every variable reference **statically** to *(table, depth)* using the scope chain of the
  program's context (`01` §6.4). Inside a nested table function or `do`, `V` is the innermost record,
  `:V` is one level out, and `\V` is `globals`.
- **Autoscope:** an unqualified name that the current table lacks resolves outward. Freeze that
  resolution in the translation record. z-Tree would silently rebind it if a same-named column were
  added later [ZT §3.2.4, §7.2].
- `same(x)` becomes `x(inner) == x(outer)`.
- Translate `t.do{…}` into an explicit loop whose body receives the outer record as a parameter. Do
  **not** use closures that capture a mutable "current record" variable. Passing the chain as
  arguments makes the scope depth visible in the code.
- Button programs in the target table without a condition run on the **target record** (the selected
  or new contract), with `:` = the acting subject and `::` = globals. Programs in any other table cannot
  reach the target record directly (`01` §6.4). In a contract creation box, the new record is **not
  yet** in the table for conditioned programs, and programs and checker conditions run only in the new
  record, so table functions need an explicit table prefix [ZT §3.6.8, §9.2.2–9.2.3].

### 4.3 Definedness and zero cells [ZT §3.2.2, §3.2.10]

Initialize every translated column to `0` (`""` for strings, `FALSE` for booleans), and run the
Background programs first. z-Tree's observed behaviour is that an unassigned cell reads as zero
(`01` U10). Keep a list of the sites that depend on this: they are usually bugs in the original
treatment, and they are the likeliest places for Mode R and Mode I to diverge.

### 4.4 Numerics [ZT §9.1.3, §9.1.11]

- `real` → IEEE-754 binary64 everywhere (`double`, `f64`, `Float64`, JS `number`). Do not use `float`
  or `f32`.
- **Rounding must be ties-away-from-zero**, a rule inferred from the manual's examples (`01` §5.3),
  and **several language defaults are not**:

| Language | Built-in default | z-Tree-faithful `round(x, y)` |
|---|---|---|
| Python | `round()` rounds **half to even** ✗ | `examples/public_goods/pg.py` `zt_round` (floor(\|q\|); +1 if fraction ≥ .5; copysign) |
| C | `round()` ties away ✓ | `round(x / y) * y` (`<math.h>`, link `-lm`) |
| C++ | `std::round` ties away ✓ | `std::round(x / y) * y` |
| Rust | `f64::round` ties away ✓ | `(x / y).round() * y` |
| Julia | `round(x)` rounds **half to even** ✗ | `round(x / y, RoundNearestTiesAway) * y` |
| JS / Endo | `Math.round` rounds **half toward +∞** ✗ (`Math.round(-2.5) === -2`) | `Math.sign(q) * Math.round(Math.abs(q)) * y` with `q = x / y` |

- `rounddown(x,y)` = `floor(x/y)*y`, and `roundup(x,y)` = `ceil(x/y)*y`, for negative values as well
  [ZT §9.1.11].
- The manual's examples `round(345.67,20)=340`, `round(2.5,1)=3`, `round(-2.5,1)=-3`,
  `rounddown(-3.6,1)=-4`, and `roundup(-3.6,1)=-3`, plus a `zt_mod` sign check, run through the helpers
  in **every built example port** (`pg.*`). The **array clamp** (`p[30]` writes `p[20]`, `01` §5.2–5.3)
  is likewise tested in every required port by `examples/semantics/zt_array.{c,cpp,rs,mjs,jl}` next to
  the Python reference `examples/zt_semantics.py`, all wired into `run_all.sh`'s semantics-kernel
  section. `round(345.67,0.1)` is still tested only in the Python kernel.
- `zt_round(x,y)` computed as `round(x/y)*y` in binary64 can miss a **decimal** tie (`01` U12):
  `round(0.15, 0.1)` gives `0.1`. Flag rounding sites whose inputs can land on such ties, and validate
  them against a session file.
- Input **resolution checks** ("multiple of the layout value") compare `|x/res - round(x/res)| ≤ ε`
  with a small `ε`. Never test `fmod(x, res) == 0` on binary floats, because 0.1 is not representable.
- **`mod` is `[UNSPECIFIED]` for negative operands** (`01` U3). The built-ins disagree: C `fmod`, C++
  `std::fmod`, Rust `%`, JS `%`, and Julia `rem` truncate (the result takes the dividend's sign), while
  Python `%` and Julia `mod` floor (the result takes the divisor's sign). Route every `mod` through one
  named helper `zt_mod`, use truncation as the documented default, and flag each site whose operands
  can be negative. The manual's own uses (`mod(Subject-1, NumInGroup)`) have non-negative operands, so
  all conventions agree there.
- `power(x,y)` for `x < 0` follows the rule stated in `01` §5.3. Implement it explicitly. The built-ins
  fail for a negative base with a fractional exponent, each in its own way: C/C++ `pow` and JS
  `Math.pow` return NaN, Python `**` returns a complex number and `math.pow` raises `ValueError`, and
  Julia `^` throws `DomainError`.
- z-Tree has no exception handling (`01` §5.3). Guard division by zero, `ln`/`log`/`sqrt` of negatives,
  and similar cases, and **report** them rather than reproduce the unpredictable result.

### 4.5 Arrays [ZT §3.12.5]

An index is **rounded to the nearest declared index and clamped** into range. With `p[10,20,5]`, a
write to `p[30]` lands in `p[20]`. Implement `ZtArray(lo, hi, step)` with `n = (hi − lo)/step + 1`
slots and `slot = clamp(zt_round((idx - lo) / step, 1), 0, n-1)`, and flag half-way indices
(`01` U5). The reference implementation is `ZtArray` in `examples/zt_semantics.py`. Where the
translation finds an out-of-range access, it is almost always a treatment bug. Mode R reproduces the
clamp and logs a warning.

### 4.6 Loops

- `for (i, x, y[, d])` leaves `i` equal to the **last value assigned**; after `for(i,3,7)`, `i == 7`
  [ZT §3.10.2]. A C-style `for (i = x; i <= y; i += d)` leaves `i == y + d`, so copy the value out
  explicitly if later code reads `i`.
- The bare form `for (i)` runs `1..#subjects`.
- `for` creates no scope, whereas `do` does [ZT §3.10.2].
- `while`/`repeat` translate directly. Add an iteration cap that reports, since z-Tree's only escape
  is Ctrl+Alt+F5.

### 4.7 Record order and table functions [ZT §3.2.1, §9.1.14]

- `find` returns the value from the **first matching record from the top**. Preserve table order:
  `subjects` by `Subject` ascending, `contracts` and user tables by creation order. A hash map is
  never an acceptable table container.
- When sorting is needed for display (contract list *Sorting* `a; -b`), use a **stable** sort on a
  copy. Never reorder the table itself.
- Empty-selection results (`find`, `average`, `minimum`, …) and the `stddev` convention are
  `[UNSPECIFIED]` (`01` U4). Choose a convention, implement it in the helper, and record it.

### 4.8 Program ordering, Participate, period start [ZT §9.3, §3.5.1]

- Keep the period-start sequence of `01` §6.3 in order.
- Within a *Wait for all* stage, run program 1 over all records, then program 2, and so on. For other
  Start options, see `01` §6.2.
- `Participate` is decided **after** all of the stage's programs have run, and it gates only which
  agents are asked to act in that phase. The programs still run for every record.

### 4.9 Stage flow → phases

| z-Tree | baseAgent period-driver shape |
|---|---|
| *Wait for all* stage with simultaneous inputs | **barrier phase.** Every participating agent decides against the **same snapshot**, then all inputs are applied, as `SimultaneousActivation` (step then advance) in Python, C++, Endo, and Julia, or as an explicit collect-then-apply loop (C and Rust have no simultaneous scheduler; `CDAMarketModel._period_call` is the Python pattern). Stepping agents one after another and letting each write immediately, as the worked examples do, is equivalent **only** when no agent's view reads a cell written in the same stage. |
| sequential roles via `Participate` (ultimatum) | successive phases: proposer phase, then responder phase with a view of the offer |
| *Start if possible* / *Start if* | not only an ordering constraint: it changes the **computation**, because programs run per entering subject and `globals` programs run only for the first entrant (`01` §6.2). Make the entry order an explicit, recorded, replayable input (§1). Expose what a later mover observes through its view. |
| *At most one per group in stage* (+ previous stages), `Priority` | a **serial queue** per group: sequential activation ordered by `Priority`, otherwise random order from a named RNG substream. Rust has `SequentialActivation`; the other ports write the loop in the driver. |
| auction stage(s) | a tick loop with random activation, run until the timeout budget, a quiescence rule, or `AuctionStop` (§4.11). Every ZI port already has such a run-period function (`run_period` in Python, C++, and Rust; `zi_run_period` in C; `runPeriod` in Endo; `run_period!` in Julia). |
| `LeaveStage = 1` for a group | mark those agents done for the phase |
| `RepeatTreatment` | an outer loop whose continuation draw is recorded (§5) |

### 4.10 The contracts idiom [ZT §3.6]

Keep the contracts table as an **append-only log** with the `Seller/Buyer/Creator/Price` state codes
(`01` §8.3):

- An accept operation marks the record traded, withdraws **both counterparties'** other open offers
  (`-2`), and settles goods and money in the subjects' records. All of this happens as one atomic model
  operation behind the accepting agent's handle.
- Checkers (no short-selling `:Goods >= 1`; improvement rule `Price > contracts.maximum(Seller == -1,
  Price)`) become **preconditions of the handle method** that reject the action. They are not advice.

baseAgent's ZI market (`models/zi_traders.py` `Market`, and its C, C++, Rust, Endo, and Julia twins)
is **not** a drop-in for a z-Tree double auction. It keeps only a single best bid and best ask, clears
the whole book after each trade, and allows one unit per trader. It does not keep the full offer log.
`models/cda/market.py` `ObservedMarket` adds a quote lifecycle and a public `ShoutEvent` feed. It is
the closer Python analogue, and a starting point, but a faithful z-Tree double auction needs the full
contracts log. See `03` §3 for the mapping and the gaps.

### 4.11 Time

z-Tree is real-time: stage timeouts, `later`, and continuous auctions all run in seconds. baseAgent is
discrete-time. Choose a **time base** `Δt` (seconds per tick) and record it. With that base:

- A timeout of `T` becomes `⌈T/Δt⌉` ticks.
- `later(t) do` schedules the event at `tick + ⌈t/Δt⌉`, in the same scope environment it was created
  in.
- `later(t) repeat` re-evaluates `t` at each firing and is **cancelled at the period end** [ZT §9.1.10].
- A continuous-auction stage becomes the random-activation tick loop, ended by the tick budget,
  quiescence, or `AuctionStop`.

These are modeling decisions, not facts about z-Tree. Response-time data (`gettime`, event times)
cannot be regenerated. A tick loop **loses or distorts** these features of a continuous double auction
with humans. List the ones that matter to the study in the translation record:

- **Races.** Two subjects can try to accept the same offer at the same moment, which is why z-Tree
  re-checks availability. In a sequential tick loop there are no races.
- **Heterogeneous speed.** Humans act at different rates. A random-activation tick gives every agent
  exactly one action.
- **Deadline dynamics.** Humans snipe and trade late near the end of a timed stage.
- **Order-flow information.** Humans watch offers arrive and vanish (§3, timing channels).
- **Revising one's own offers.** Humans can post again or withdraw, where the treatment allows.
- **Actions per unit of time.** In a tick loop this scales with the number of agents, so equating a full
  sweep of agents with `Δt` seconds is itself a modeling claim.
- **Quiescence.** Stopping after `k` idle ticks is **not a z-Tree concept**. It is a stop rule the
  translation introduces, it can end markets early, and it must be recorded as a departure.

### 4.12 Payoffs

- Reset `Profit` to 0 at every period start.
- `TotalProfit` is Σ `Profit` over the treatment, plus the lump sum at period 1.
- Money = `TotalProfit × exchange rate`, and the show-up fee counts once per session [ZT §3.1.6, §7.2].
- Trial periods have `Period ≤ 0` and pay nothing.
- Translate bankruptcy rules only if the study depends on them (`01` §8.5).

## 5. Randomness

- **z-Tree's generator is `[UNSPECIFIED]`** (`01` U1), so no translation reproduces a z-Tree random
  stream. For Mode-R validation, **replay the random outcomes** instead: the realized `Group`
  assignments, random winners, and draw results that the `.xls` stores as ordinary columns.
- **baseAgent's ports do not share a generator.** Python uses `random.Random` (Mersenne Twister) with
  string-hashed substreams; C, Rust, and Julia use SplitMix64 variants with *different* substream
  derivations; C++ uses `std::mt19937_64` seeded through SplitMix64; Endo uses mulberry32 with xmur3
  seed hashing. The repo contract is therefore **internal determinism per port and qualitative
  cross-port agreement** (`viz/trace-schema.md` rules; the port READMEs). Cross-language
  **identical results are attainable only with RNG-free, scripted inputs**, which is what the Replay
  tier provides (§3; demonstrated in `03` §2). Even then, identity rests on floating-point
  presuppositions that must be stated with any claim:
  - binary64 evaluation (SSE2 on x86-64, never x87), with no `-ffast-math`;
  - no FMA contraction. gcc's `-std=c11`/`-std=c++17` imply `-ffp-contract=off`, but the GNU dialects
    and clang default to contracting, and aarch64 or `-march=native` can fuse `a*b+c`;
  - the same operation and summation order in every port;
  - formatting: printed decimals can hide differences of a few ULPs, and implementations round printed
    ties differently. Compare **exact bit patterns**, as the examples' `checksum_bits` line does.

  Port-to-port identity says nothing about agreement with z-Tree itself. That needs the replay oracle
  (§8).
- **Key every random use to a purpose.** Draw each subject's policy randomness from its own substream,
  e.g. Python `Model.rng_substream(("policy", subject))`, C `ba_rng_substream(seed, key)`, C++
  `Model::rng_substream(key)`, Rust `Rng::substream(seed, key)`, Julia `rng_substream(seed, key)`,
  Endo `Model.rngSubstream(key)`. Draw model-level randomness (stranger matching, tie-breaks, random
  stopping) from separately keyed streams. Then adding one agent or one draw does not shift everyone
  else's stream.
- Reproduce tie-breaking constructions **as written**. The manual's first-price auction adds
  `random() * .8`, which is smaller than the bid resolution [ZT §3.3.8]. Its stranger matching re-draws
  on ties [ZT §3.3.10]. Neither should be replaced with a "cleaner" method in Mode R.

## 6. POLA: mapping z-Tree's authorities to explicit capabilities

### 6.1 Treatment-level (ambient) authorities

z-Tree grants these through dialog fields. **The translation grants none of them ambiently.** Note that
the host languages still give agent *code* ambient authority (Python `open`/`import`, Node `require`
and `fs`, Julia `open`) unless the code runs inside an SES Compartment or behind the Route-W Wasm
boundary. For plain agents that code is trusted modeler code. For augmented agents the untrusted input
is LLM output, which the handles treat as data:

| z-Tree feature (`01` §11) | Default translation | If the study truly needs it |
|---|---|---|
| **External Program** (arbitrary Windows command on the server or clients, failing silently) | **Not translated.** Re-implement the external computation inside the model, or run it once in the host and pass its *data* in. | A process-execution capability is a privilege widening (C-3). It requires `@security` clearance and would be a fixed command with no caller-controlled arguments. |
| **Table Loader** (append/replace tables from a file) | The **host** reads the file once, before the run, and passes the parsed rows to the model constructor. No agent or model component receives a file handle. | A read-only capability for **one named file** that returns parsed rows. It never takes a path parameter. |
| **Table Dumper** (write tables to a path) | The model's **trace/data output**, written by the model or host, never by an agent: Python `baseagent/trace.py` `Trace.write`, C `ba_trace_*`, and the per-port writers. | **baseAgent has no agent-level file-write capability today.** If one is required, it must be a new, directory-confined, append-only writer capability, specified and cleared through `@security` before use. The translation must not invent one. |
| **Connector / Inlet / Outlet** (socket connection from z-Leaf, inlets that create records and run programs) | The in-model equivalent of the external peer. Most connector uses are "delegate a calculation" [ZT §3.15]. | If the peer is an LLM, that is the **augmented tier**: `ModelAccess` via `CapabilityManager.grant` with a budget and caveats. It is never a raw socket. Any other network peer is a host-mediated channel and a privilege widening that needs `@security`. |
| Multimedia / picture files | Presentation only. Drop. | — |
| Command-line data directories, `/treatment` auto-start | Host configuration. Output directories belong to the host, not the model. | — |

### 6.2 Subject-level authorities: what each translated agent may hold

| Grant | Content | Maps from |
|---|---|---|
| `screen` / view | read-only values of **its own** active-screen items. Contract views are pre-filtered by the box *Condition* and *Display condition*. | output items, contract list and grid boxes |
| `act` / handle | one method per button. Each method validates the admissible set and the checkers, then runs the button program **as model code** on the target record. | input items, buttons, checkers |
| `rng` | own RNG substream (Rule tier with randomness) | — |
| `model` | `ModelAccess` (Augmented tier only) | — |

**Confused-deputy rule.** A handle method takes only the **values** the subject could type or click.
It never takes a table name, a program, a subject ID, or a raw row index. When the input is a
*choice among displayed items* (an offer, a punishment target, a partner), it takes an opaque ref
minted by the subject's view and re-checks that the ref is still in that view. `:Subject` is bound
inside the handle when the model mints it, as `MarketHandle(market, owner)` already does in
`models/zi_traders.py`. Through the handle API an agent therefore cannot act as another subject, and
cannot use the model's write authority for anything the button did not do in z-Tree.

**Enforcement strength differs by port.** Say which one applies instead of claiming uniform
confinement:

- **Python:** discipline plus `CapabilityError`. `baseagent/capability.py` describes itself as not a
  runtime boundary. A handle's private `_m` still reaches the whole model.
- **C:** opaque `void*` endowment structs. Handles are forgeable, and a `const Model*` can be cast
  to writable.
- **C++:** a move-only `Endowment` with `grant`/`get_as`.
- **Rust:** owned fields; `Endowment::augmented` consumes `self`.
- **Julia:** discipline only. `cap`/`capof` are conventions, and struct fields are reachable.
- **Endo.js:** hardened closures, real only under SES `lockdown()` (otherwise `maybeHarden` is a no-op).
  `harden` freezes the handles. Confining agent *code* additionally needs SES Compartment evaluation.

The runtime-confinement story for augmented agents is `@wasm-wat-expert`'s Route-W boundary, not this
guide's.

## 7. Per-language idioms

Every target implements the same four pieces: a **z-Tree numerics helper**, a **table** (ordered
records, zero-initialized), a **subject agent** with a policy, and a **period driver**. The runnable
versions are in `examples/public_goods/` (`03` §2). Each `pg.*` defines `zt_round`, `zt_rounddown`,
`zt_roundup`, and `zt_mod` (JS spells them `ztRound`, …). `ZtArray` (index round-to-nearest + clamp,
`01` §5.2–5.3) is ported to C, C++, Rust, JS, and Julia in `examples/semantics/zt_array.*` alongside
the Python reference in `examples/zt_semantics.py`; reuse that port when a treatment uses arrays. The
notes below cover what differs by language.

### 7.1 Python (reference tier: `baseagent/`, `augment/`, `models/`)

- `class Subject(Agent)` with `__slots__`. Capabilities come from `self.cap("screen")`, and the
  endowment is built with `Model.endow(screen=..., rng=self.rng_substream(("policy", sid)))`.
- The model subclasses `Model(seed)`. Replace or wrap `step()` with a period driver.
- Tables are `list[dict]` or `list[dataclass]`. Use `rec.get(name, 0.0)` for zero-default reads.
- Keep `zt_round` as its own function. **Never use built-in `round` on z-Tree values.**
- For the Augmented tier, `CapabilityManager(backend).grant(agent_id, budget=..., caveats=...)` returns
  `ModelAccess`, and the decision goes through `request_value(...)`, which fails closed.

### 7.2 C (plain-tier anchor: `ports/c/core/ba_core.{h,c}`)

- Embed `ba_agent` as the **first member** of `struct Subject`, with `step` as the function pointer.
  The endowment is a model-specific struct pointer (a pattern like `ZIEndow`).
- RNG comes from `ba_rng_substream(model_seed, key)` and `ba_rng_next` (uniform [0,1)). Use
  `ba_rng_int_in(r, lo, hi)` for inclusive integers.
- Tables are fixed arrays of structs for `subjects`, plus growable arrays (`realloc`) for contracts.
- Build as the port does: `-std=c11 -O2 -Wall -Wextra -Wpedantic`, link `-lm`.
- `round` in `<math.h>` is already ties-away. `fmod` truncates, so route every `mod` through
  `zt_mod`.

### 7.3 C++17 (`ports/cpp/include/baseagent/*.hpp`, header-only)

- `class Subject : public baseagent::Agent` overriding `bool step()`. Grant capabilities with
  `Endowment::grant(name, make_capability<T>(...))` and read them with `cap<T>(name)` or `get_as<T>`.
- Randomness: `Model::rng_substream(key)` returns a `unique_ptr<RNGStream>`.
- Tables: `std::vector<Record>` (ordered), never `unordered_map`.
- Build with `g++ -std=c++17 -O2 -Wall -Wextra -Werror -ffp-contract=off -I ports/cpp/include`. The repo scripts use `clang++`,
  which was not tested with these examples. clang contracts FMAs by default, so pass
  `-ffp-contract=off` for replay identity (§5).

### 7.4 Rust (`ports/rust`, crate `baseagent`, std-only)

- `impl baseagent::agent::Agent for Subject { fn step(&mut self) -> bool }`. Capabilities are owned
  fields (the ZI port holds `market: MarketHandle, rng: Rng`), so the compiler enforces that an agent
  holds only what its constructor was given.
- `Rng::substream(seed, key)` and `next_f64()`.
- Avoid `Rng::randint` where exact uniformity matters: it uses modulo, so it is slightly biased.
- Use `f64::round` (ties away) and `rem_euclid` only if the floored or Euclidean `mod` convention was
  chosen.
- A shared mutable market uses `Rc<RefCell<...>>`, as in `bin/zi_traders.rs`.

### 7.5 Julia (`ports/julia/src/BaseAgent.jl`, stdlib-only)

- `mutable struct Subject <: Agent` with `aid` and `endowment` fields. Implement `step!(a::Subject)`,
  get capabilities via `cap(a, :screen)`, and endow with `endow(screen=..., rng=rng_substream(seed,
  key))`. Draw uniforms with `rand01(rng)`.
- **`round` defaults to ties-to-even.** Always pass `RoundNearestTiesAway`.
- Julia arrays are **1-based**, which matches z-Tree `Subject` and array indices. Do not "correct" them
  to 0-based.
- `mod` is floored and `rem` is truncated.
- `randint`/`int_below` use plain modulo, like Rust, so they are slightly biased. C's `ba_rng_int_in`
  uses rejection sampling.
- For the build status of the Julia example, see `03` §1.

### 7.6 JavaScript (plain Node, `ports/endojs/core/*.mjs` without lockdown)

- `class Subject extends Agent` with `step()`. Endowments come from `makeEndowment({...})` or
  `Model.endow(caps)`, and randomness from `Model.rngSubstream(key)` (mulberry32).
- **`Math.round` is wrong for negative ties.** Use the helper.
- `%` truncates.
- All numbers are binary64, so integer-valued reals are exact up to 2⁵³.

### 7.7 Endo.js / SES (hardened)

- Same code as 7.6. Additionally, every handle and view passes through `maybeHarden` (or `harden` once
  SES is live), and the entry point calls `lockdown()` before any model code runs, as
  `ports/endojs/harden.mjs` does.
- Handles are closures over the model's private state and are **not** objects with public fields, so
  an agent cannot reach the tables through a handle.
- `sesActive()` reports whether the hardening is real. A run where it reports false is plain JS and must
  not be described as confined. For the observed SES status, see `03` §1.

## 8. Validation ladder

1. **Numerics unit tests** (every port): the manual's rounding examples and a `zt_mod` sign check,
   run through the helpers, plus the array-clamp example (`01` §5.2–5.3), which now runs in every
   required port (`examples/semantics/zt_array.*`, driven by `run_all.sh`) beside the Python kernel.
2. **Semantics kernel tests** (Mode R): the manual's own worked examples. These are the scope table of
   `01` §6.4, the flawed `TotalValue` program (first record wrong, second right), the guessing-game
   same-program `BestDiff` trap, `find` first-from-top, the array clamp, and the `for` end value.
   Encoded in `examples/zt_semantics.py`, which checks **documented** outcomes. It is not validated
   against a running z-Tree.
3. **Replay oracle:** drive the translation with the inputs recorded in a z-Tree `.xls` (run *Fix
   File* first when contracts or user tables are involved, and keep the original), and compare every computed column per (period, subject) within a float tolerance. For
   non-barrier stages, also replay entry and event order (§1). This is the only check against z-Tree
   itself. It needs a real session file, so it is operator-provided, and **it has not been run for
   anything in this project yet**. The scripted inputs of `03` §2 are synthetic conformance inputs,
   not a z-Tree session.
4. **Cross-language conformance:** under the Replay tier with scripted inputs, all ports must produce
   identical output **and identical bit patterns** (`checksum_bits`), under the floating-point
   conditions of §5. `03` §2 does this for all seven targets — Python, C, C++, Rust, JS, Julia, and
   the SES-hardened Endo run (`pg-ses.mjs`, `ses=true`, 2026-09-29). Under stochastic tiers, agreement
   is qualitative only (§5).
5. **Honest status:** a build or run is reported only if it was observed. Unbuilt targets are marked
   as such.

## 9. Procedure and translation record

**Procedure.**

1. Obtain the **exported text** treatment, the z-Tree version, and (for Mode R) a session `.xls`.
2. Inventory the stage tree: tables (lifetime, program-execution option), Background, the parameter
   table, and the stages (Start, timeout, leave rule, "at most one per group").
3. List the programs in order, with table, condition, and owner variable. Resolve every name to
   *(table, depth)* (§4.2). Run the §4.1 vectorization check.
4. Extract the admissible action sets (items, checkers) and the information sets (screen items, box
   conditions, display conditions).
5. Mark every `[UNSPECIFIED]` dependency (`01` §13) and every §6 authority.
6. Choose the mode, the policy tier, the time base, and the `mod` and empty-set conventions.
7. Implement the numerics helper and the table, then the programs, then the phases, then the handles
   and views, then the policies.
8. Climb the §8 ladder and record the results.

**Translation record** (keep it next to the translated model):

```text
treatment: <file>, export sha256: <…>, z-Tree version: <…>
mode: R | I      policy tier: Replay | Rule | Augmented      time base Δt: <…> s/tick
name resolution: <var> in <program> → <table>@depth<k>   (autoscope sites marked)
vectorized programs: <list, with the §4.1 check result>
UNSPECIFIED sites: <U-code, location, convention chosen>
authorities: <feature → default translation | cleared capability + @security ref>
departures from z-Tree (Mode I): <what, why>
validation: numerics ✓/✗, kernel ✓/✗, replay oracle ✓/✗/not run, cross-lang ✓/✗/not built
```

## References

Fischbacher, Urs. 2007. "z-Tree: Zurich Toolbox for Ready-made Economic Experiments." *Experimental Economics* 10 (2): 171–178. https://doi.org/10.1007/s10683-006-9159-4.

Fischbacher, Urs, Katharine Bendrick, and Stefan Schmid. 2019. *z-Tree 4.1 Tutorial and Reference Manual*. University of Zurich, Department of Economics; Thurgau Institute of Economics at the University of Konstanz. https://www.ztree.uzh.ch/static/doc/manual_v4.pdf.

Gode, Dhananjay K., and Shyam Sunder. 1993. "Allocative Efficiency of Markets with Zero-Intelligence Traders: Market as a Partial Substitute for Individual Rationality." *Journal of Political Economy* 101 (1): 119–137. https://doi.org/10.1086/261868.
