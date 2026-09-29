# 03 — Worked translations: public goods (7 targets) and the contracts-table double auction

> **Target reader:** anyone who wants to see the guide (`02`) applied end to end, and anyone who needs
> a template to copy.
>
> **Provenance.** Every result below was **observed in-session on 2026-09-29**, and each is quoted
> with the command that produced it. Anything not observed is marked **NOT BUILT** or **NOT RUN**.
>
> **Environment.**
> - Present: Python 3.11.7, gcc/g++ 15.2.0 (x86-64), rustc 1.98.0 (linked against the prebuilt
>   `ports/rust/target/release/libbaseagent.rlib`), and Node 22.22.1.
> - **Julia was absent.** SES (`npm i ses`) is operator-out-of-band, so JS ran unhardened.
> - clang/clang++ were not installed, so the repo's own clang-based scripts were not used.

## 1. Artifacts

`examples/run_all.sh` builds C and C++ with `-Werror -ffp-contract=off`, using `$CC`/`$CXX`
(default gcc/g++), runs the kernel, the public-goods **replay** in every
available language, and the double auction at seed 42, then diffs the replay outputs. It exits 0.

| Path | What it is | Status |
|---|---|---|
| `examples/zt_semantics.py` | Mode-R kernel covering record-by-record execution, the scope operator, zero-initialized cells, numerics, and `ZtArray`. Its 7 tests come from the manual's worked examples. | **7/7 pass.** These check the manual's *documented* outcomes, not a running z-Tree. |
| `examples/public_goods/SPEC.md` | Shared specification | — |
| `examples/public_goods/pg.py` | Python (`baseagent.Agent`, `Model`, `Capability`) | built, ran |
| `examples/public_goods/pg.c` | C (`ports/c/core/ba_core.h`: `ba_agent`, `ba_rng_substream`) | built under `-Wall -Wextra -Wpedantic -Werror`, ran |
| `examples/public_goods/pg.cpp` | C++17 (`baseagent::Agent`, `Endowment::grant`, `make_capability`) | built under `-Wall -Wextra -Werror`, ran |
| `examples/public_goods/pg.rs` | Rust (`baseagent::{Agent, Capability, Rng}`) | built, ran |
| `examples/public_goods/pg.mjs` | **One source for both the JS and the Endo.js targets** (`ports/endojs/core`, `maybeHarden`) | ran once, under plain Node. Printed `ses=false`, so this run was **not confined**. The hardened (Endo) run is **NOT RUN**. |
| `examples/public_goods/pg.jl` | Julia (`BaseAgent.jl`, `step!`, `cap`, `endow`) | **NOT BUILT** (Julia absent). Written to the port's idiom. |
| `examples/double_auction/da.py` | The manual's contracts-table double auction, with ZI-C subjects | ran; its invariants hold |

**Target count.** There are 7 targets and 6 source files, because JS and Endo share `pg.mjs`. Five
targets were built and run (Python, C, C++, Rust, JS). Endo ran only as the unconfined JS run, and
Julia was not built.

The kernel's seven tests:

- numerics (the §9.1.11 rounding examples);
- array clamp;
- `for` end value;
- the scope table C/D/E;
- the flawed `TotalValue` program;
- the guessing-game same-program `BestDiff` trap;
- `find` first-from-top.

**Kernel convention:** its table functions **raise** on an empty selection (`01` U4). That is the
convention recorded for this kernel.

## 2. Public goods game [ZT §3.2.9]

### 2.1 The treatment as z-Tree defines it

```
Background   the manual's example uses 24 subjects (this port: 8), groups of 4, 10 paying periods
  program    EfficiencyFactor = 1.6; Endowment = 20;   (the manual does not name the table;
                                                         globals is this port's reading)
Stage "Contribution Entry"            Start: Wait for all
  active screen / standard box:  item Endowment (output, layout 1)
                                 item Contribution (INPUT, layout 1, min 0, max Endowment)
                                 button OK
Stage "Profit Display"                Start: Wait for all
  program (subjects)  SumC   = sum( same( Group ), Contribution );
                      N      = count( same( Group ) );
                      Profit = Endowment - Contribution + EfficiencyFactor * SumC / N;
  active screen:  items Contribution, SumC, Profit (layout .1); button "continue"
```

### 2.2 How each element was translated (guide §2)

| z-Tree element | Translation (all ports) |
|---|---|
| Background constants | module constants (`ENDOWMENT`, `EFFICIENCY`) |
| `subjects` table | model-owned table, 1-based, every cell zero-initialized (guide §4.3) |
| partner matching | `Group = roundup(Subject / 4, 1)` at period start, using the manual's code [ZT §3.3.10] |
| `Profit` reset | `Profit` set to 0 at period start (guide §4.12) |
| output item `Endowment` | `screen` capability exposing `period()` and `endowment()`, the Contribution Entry screen's values |
| input item `Contribution` + OK button | `act` capability with `submit(x)`: it checks `0 ≤ x ≤ 20` and that `x` is a multiple of 1 (ε = 1e-9), writes only the owner's own cell, and returns false on a failed check |
| "Wait for all" stage | agents are stepped one after another, each writing its own cell immediately. This equals a snapshot barrier **here only because** no view reads another subject's contribution during the stage (guide §4.9). |
| Profit Display program | record-by-record loop (guide §4.1). The table functions read only `Contribution`, which was set in the previous stage, so a column-wise version would be equivalent. The loop is kept as the template. |
| the human | **Replay** policy `C(s,p) = (7s + 3p) mod 21`, which is synthetic and RNG-free, or **Rule** policy (uniform 0..20 from the agent's own substream, key `1000 + s`) |

Through its handles, an agent in every port holds only `{screen, act}`, plus `rng` in the Rule tier.
It can neither read another subject's contribution nor write anything except its own `Contribution`,
which matches what a z-Leaf screen allowed. How strongly that holds depends on the port (guide §6.2):
- by construction in Rust;
- by discipline in Python and C, where the handle's private model reference is reachable;
- under SES only for Endo, which was not run here.

### 2.3 Observed results

**Replay tier: cross-language identity.** Commands:
`python3 …/pg.py replay` (reference), `…/pg_c replay`, `…/pg_cpp replay`, `…/pg_rs replay`, and
`node …/pg.mjs replay`. They are built and diffed by `run_all.sh`. The five runs produced
**byte-identical stdout, 11 lines**:

```
numerics=PASS
S1 group=1 TotalProfit=257.000000
S2 group=1 TotalProfit=250.000000
S3 group=1 TotalProfit=285.000000
S4 group=1 TotalProfit=257.000000
S5 group=2 TotalProfit=252.800000
S6 group=2 TotalProfit=287.800000
S7 group=2 TotalProfit=259.800000
S8 group=2 TotalProfit=252.800000
checksum=2102.200000
checksum_bits=0x40a06c6666666666
```

What this shows, stated precisely:
- **Identical printed values in every port.**
- **An identical IEEE-754 bit pattern for the checksum.** That is exact, not just equal after
  6-decimal printing.
- **Agreement with an independent closed-form evaluation** of the manual's profit formula over the
  same script.

The conditions are x86-64 SSE2, gcc with explicit `-ffp-contract=off`, no fast-math, and
the same operation order in every port (guide §5). The test exercises one integer-input formula. It
does not exercise `round`, `mod`, or ties. It is port-to-port conformance, **not** agreement with
z-Tree: no z-Tree session file was replayed (guide §8 rung 3: NOT RUN). Julia: NOT BUILT.

**Rule tier: expected to differ.** Commands: the same binaries with `rule`. Mean `TotalProfit` was
Python 254.000, C 252.425, C++ 258.200, Rust 258.650, and JS 257.675. The ports use different
generators (guide §5), so these differ by design. The repo's contract (`viz/trace-schema.md`) is that
each port is deterministic internally and the ports agree qualitatively.

## 3. Continuous double auction in the contracts table [ZT §3.6]

### 3.1 What follows the manual

`examples/double_auction/da.py` keeps the manual's **contracts-table encoding and button logic**:

- `Contracts` is an ordered, append-only list of `{Seller, Buyer, Creator, Price}` records using the
  `-1` (open) and `-2` (withdrawn) codes [ZT §3.6.2]. It is recreated each period, because the table
  has period lifetime.
- `Trader.make_offer(price)` is the contract-creation-box button. Its checks run first:
  - the price is in the input range;
  - short-selling: the seller must hold its unit;
  - the improvement rule `Price > contracts.maximum(Seller == -1, Price)` for bids, mirrored for
    asks [ZT §3.6.8].
  A record is created only if all the checks pass.
- `Trader.accept(ref)` is the contract-list-box button.
  - It re-checks that the offer is still open (the automatic check of versions 3.2.4 and later) and
    that it is not the acceptor's own offer.
  - It then sets the counterparty field, withdraws **both counterparties'** other open offers
    (`contracts.do`), and settles goods and money (`subjects.do`). All of this happens in one model
    operation [ZT §3.6.7].
- `OfferList` is the list-box view: `Buyer == -1` shows asks, and `Seller == -1` shows bids.

The subjects are **ZI-C policies** (Gode and Sunder 1993) on the symmetric schedule of
`models/zi_traders.py`: 20 buyers and 20 sellers, CE price 105, q* = 10, max surplus 1000.

### 3.2 Recorded departures and design choices (not facts about z-Tree)

- **Stop rules.** The stage ends at `max_ticks = 200`. There are two further stops:
  - **Quiescence** (8 idle ticks). This is a rule the translation introduces (guide §4.11). An offer
    rejected by the improvement rule does not count as activity, so the stop rule is coupled to the
    policy.
  - **AuctionStop**, set when no buyer without a unit or no seller with a unit remains. z-Tree only
    provides the `AuctionStop` flag [ZT §3.6.9]. This trigger condition is the translation's choice.
- **Views.**
  - A buyer's view shows asks only, and a seller's shows bids only. A human screen in the manual's
    layout also shows one's own side (Figure 3.33), so buyers here post without seeing the bids they
    must improve on, and the improvement rule rejects some posts (as legal no-ops).
  - `OfferList` refs are **raw row indices**. That departs from guide §6.2, because the gaps between
    refs leak how many offers, withdrawals, and trades exist. A faithful port mints per-view opaque
    refs.
- **No withdraw or revise button.** Humans can revise where the treatment allows it. These agents
  cannot.
- **ZI-C adapted to an accept-based institution.** In z-Tree a crossing bid does not execute by itself:
  someone must *accept* a standing offer. The policy draws its budget-constrained price. If that price
  crosses the best counter-offer, the agent accepts that offer at the offer's price. Otherwise it tries
  to post the price. Accept and post are merged into one draw, whereas humans decide them separately.
- **Stale offers stay open** after an unrelated trade, as z-Tree's accept program leaves them. The
  in-repo ZI market instead clears the whole book on every trade.
- **Empty improvement rule.** `maximum`/`minimum` over an empty set is `[UNSPECIFIED]` (`01` U4). The
  convention chosen: when there is no open offer on the agent's side, any in-range price counts as an
  improvement.
- **One unit per trader per period**, as in the manual's example [ZT §3.6.1]. Multi-unit schedules
  would use a cost table like the manual's `marginalcosts` example [ZT §3.6.12].
- **Equivalence (guide §1): undischarged.** There is no Mode-R replay of a z-Tree double-auction
  session, and the views have not been audited against a screen specification.

### 3.3 Observed results (25 periods)

Command: `python3 Projects/ZTreeTranslation/examples/double_auction/da.py <seed> 25`. The seed-42
row is also produced by `run_all.sh`.

| Seed | Mean efficiency | Min efficiency | Trades/period | Mean trade price |
|---|---|---|---|---|
| 42 | 0.9756 | 0.9200 | 10.72 | 104.33 |
| 0 | 0.9600 | 0.8800 | 11.04 | 105.33 |
| 7 | 0.9588 | 0.8700 | 11.04 | 103.16 |

The contracts-table invariants hold in every period: goods and money are conserved, and every log row
has non-zero `Buyer`/`Seller`.

Trades per period exceed q* = 10 because ZI-C traders also make **extramarginal** trades. A buyer
whose value is below the CE price can still trade with a seller whose cost is below that buyer's
value. Those trades are what keep efficiency below 1.

For orientation only, the in-repo ZI market gives efficiency 0.9728 and 10.96 trades per period
(`python3 -c "from models.zi_traders import run_simulation; print(run_simulation(42, 25))"`, seed 42).
That market is a different institution, and §3.2 lists the differences, so the comparison is
qualitative.

### 3.4 How this maps onto the in-repo markets, and what is missing

| Feature | z-Tree DA (`da.py`) | `models/zi_traders.py` `Market` and its C/C++/Rust/Endo/Julia twins | `models/cda/market.py` `ObservedMarket` |
|---|---|---|---|
| Order history | full append-only log | best bid/ask plus a transaction list | quote lifecycle + public `ShoutEvent` feed |
| Execution | explicit **accept** | automatic on crossing, at the standing price | automatic on crossing (inherited) |
| After a trade | withdraw both counterparties' offers | **clear the whole book** | clear the whole book (inherited; the module "changes no matching rule") |
| Improvement rule | checker on post | a non-improving order is ignored | a non-improving order is ignored (inherited) |
| Ports | Python example only | all six languages | Python only |

**Porting `da.py` to the other languages** follows the public-goods template. `Contracts` becomes a
growable vector of records (`realloc` in C, `Vec` in Rust, `std::vector` in C++, arrays in JS and
Julia), and `Trader`/`OfferList` become handles bound to one subject, with view-minted refs. Those
ports are **not written yet**.

## 4. Reproducing these results

```bash
bash Projects/ZTreeTranslation/examples/run_all.sh     # exit 0: kernel + every built port identical
```

Rule-tier and extra DA seeds: run the commands given in §2.3 and §3.3.

- **Julia** (operator-out-of-band): install it with `ports/julia/install-julia.sh`, then run
  `julia Projects/ZTreeTranslation/examples/public_goods/pg.jl replay`. The output must equal the §2.3
  block, including `checksum_bits`.
- **Endo (hardened):** once SES is installed, a small launcher must call `lockdown()` and then
  dynamic-import `pg.mjs`. No such launcher exists yet, because `ports/endojs/harden.mjs` only loads
  `run.mjs`. Confirm that the run prints `ses=true`.
- **Rust:** if `ports/rust/target/release/libbaseagent.rlib` is missing, rebuild it with
  `cd ports/rust && cargo build --release --offline`.

## References

Fischbacher, Urs, Katharine Bendrick, and Stefan Schmid. 2019. *z-Tree 4.1 Tutorial and Reference Manual*. University of Zurich, Department of Economics; Thurgau Institute of Economics at the University of Konstanz. https://www.ztree.uzh.ch/static/doc/manual_v4.pdf.

Gode, Dhananjay K., and Shyam Sunder. 1993. "Allocative Efficiency of Markets with Zero-Intelligence Traders: Market as a Partial Substitute for Individual Rationality." *Journal of Political Economy* 101 (1): 119–137. https://doi.org/10.1086/261868.
