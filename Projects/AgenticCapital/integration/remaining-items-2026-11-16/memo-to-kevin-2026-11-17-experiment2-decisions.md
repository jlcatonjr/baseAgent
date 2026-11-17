# Experiment 2: the design decisions that are yours

**To:** Kevin (John for the record). **From:** Jim, prepared with Claude, 17 November 2026.
**Plan:** `P01-exp2-registration-decisions.md` (v3) in this folder, item ids X1–X20. **Record:** `decisions.csv`
beside this memo.

**Answer by:** no fixed date. Experiment 2's code waves (W3 and W4) wait for your answers; the framework, CI and documentation work (W0–W2) and the first promotion proceed meanwhile.
**If the date passes:** the framework work that doesn't depend on your answers goes ahead (waves W0–W2 and the first
`dev/main` → `main` promotion). The Experiment 2 production driver (W3) and the tool arm (W4) wait for your answers.
Nothing is decided for you by default.

**Exposure:** nothing here was written from Experiment 1's LLM-arm results, and no results file was read (D9). The
evidence cited is code, the script proposal of 27 October, and the harness note of 16 November.

---

Hi Kevin,

Experiment 2 is the script-card experiment: each LLM trader gets the code its ZI rule runs (`ZIC.quote`), its own
inputs, the payoff code (`ZITrader._settle`), an objective, and a reply checked against the menu. The framework now
has all of that, offline and tested (`EXPERIMENT2_HARNESS.md` §1, `docs/specs/script-card.spec.md`). An obedient
test model that runs the card's code reproduces the plain ZI-C and ZI-U runs exactly under `kevin_cda`. That shows the
code and inputs on the card are sufficient; it says nothing about how a real model reads the wording.

What is left before registration is the design. Below are 19 science decisions, which are yours, and 3 engineering
ones, which are Jim's and listed only so you can object. **For the science items, no option is recommended.** The
options are listed in no order of preference. Where a prototype or probe would help you decide, it is named; the
prototypes are built offline only if you lean toward an option that needs them, and no model is called.

Two of your earlier decisions carry over: the reply is **a price checked against the menu**, not an index (27 October),
and **Experiment 1 keeps the prose design** (27 October). Experiment 1's pins, tag and code identity don't change, and
script-prompt runs are never pooled with prose-prompt runs.

## How to answer

One line per item id is enough, for example:

```
X1: (a)
X6: (a), pass rule: ...
X14: primary = (a); warm-up: drop period 1; no-quotes in the denominator; ITT for unusable replies
X15: defer, reason: ...
```

"Defer" with a reason is a valid answer. Reply to Jim by whatever channel suits you. Your answer counts once Jim
records it in the session with its date and channel, or if it carries your Ed25519 signature. Each answer goes into
`decisions.csv`.

## What waits on what

- **Pins and identity (P02)** wait on X1, X2, X3, X8, X10 and X18.
- **The production driver (P03)** waits on X4b, X5, X13, X17, X19 and X20.
- **The tool arm (P11)** runs only if X4a registers a tool arm, and then waits on X15 and X18.

## A. Arms and what the card states

### X1. Which arms

- **(a) ZI-C and ZI-U script arms against their rules (2×2).** The cleanest answer to A1's question ("do LLM traders
  act like zero-intelligence traders"): the LLM trader has exactly the ZI trader's information, so the contrast shows
  what an objective adds. Four cells.
- **(b) As (a), plus mixed populations** (script traders alongside rule traders in one market). Adds the question of
  how LLM traders do against ZI traders, and more cells and cost.
- **(c) ZI-C only.** Half the cost; drops the no-loss vs unconstrained comparison, and with it the institution
  interaction.

*Informs it:* A1 (proposal §4.1); the cost per cell once the roster (X12) and replications (X15) are fixed.

### X2. Tier B's computed consequences

The card gives no book and no computed consequences, so Experiment 1's C7 (Tier B minus Tier A, your Q4) has no
analogue (proposal §4.9). The framework can add a declared *extra block*, extracted from code, never hand-written.

- **(a) An extra block, and its own arm.** A *new* contrast, defined separately; it does not re-map C7.
- **(b) A later registration.** Experiment 2 runs without it.
- **(c) Drop it.**

*Informs it:* an extras prototype (consequences extracted from code), built offline if you lean (a). If they can't be
extracted as code, (a) falls to (b).

### X3. Whether the market rules are stated

Your standing feature is that wherever a design states rules, it states them accurately. Under the script criterion
the card states none, and neither ZI rule reads them (§4.2). A goal-directed model then answers from its priors about
double auctions, which becomes part of what is measured. Stating them changes the information criterion (§4.3).

- **(a) None.** The card stays the rule's script.
- **(b) In the X2 arm only,** as an extra block.
- **(c) In every arm,** as an extra block.

*Informs it:* §4.2 against §4.3; the same extras prototype as X2.

### X4a. Tools: a treatment

The RNG tool (`rng_randint`) runs the trader's own draw with the rule's own bounds, once per decision.

- **(a) Off.**
- **(b) On** (needs P11, the two-request tool exchange in production).
- **(c) Both, as arms.**

*Informs it:* the battery design; P11's cost (about 2–3 sessions of framework work).

### X4b. Draws: a design device, not a treatment

This is recorded in the run parameters, not in the template pin.

- **(a) Aligned.** Common random numbers: the harness draws the rule's value first at each decision, and
  `matched_rule` records whether the reply matched.
- **(b) Live.** The October battery's semantics: the arm uses its own stream.

"Live" is the framework's default setting; that is not a choice for this registration. One consideration (from the
ABM methodology review): aligned pairs each script decision with the rule's on the same stream, which sharpens the
arm contrast, while live keeps the arm's own stream and comparability with the battery. Aligned draws are tested per
decision, not yet over whole runs, where activity differs between arms.

*Informs it:* `probe_crn_divergence.py`, offline with a stub model on seeds 0–29: the first step at which the arms'
streams diverge, and the share of decisions matched, per draws mode.

### X5. Which earnings the objective names

- **(a) `trader.surplus`,** which resets every period. The registration states that.
- **(b) Wealth across periods** (`kevin_cda` keeps that ledger). New card text and a new pin.

*Informs it:* the card states no horizon (§4.2), so under (a) the model optimises within a period it isn't told the
length of.

## B. Validity checks

### X6. A comprehension gate

Synthetic states (never pilot journals), both roles, and the menu, with a pass rule fixed in advance (§4.6).

- **(a) A gate before paid runs.** A model that fails doesn't run. Cost: the results then generalise only to models
  that read code. The gate's states are disjoint from run states, and it is re-run if the wording changes (X10).
- **(b) Diagnostic only.** Every model runs; the score is reported beside the results.

*Informs it:* `comprehension_battery.py`, offline; the pass rule is yours to set under (a).

### X7. A contamination probe

The card keeps double-auction vocabulary (`post_bid`, `valuation`, `surplus`), which cues the literature (§4.5).

- **(a) A neutral-identifier variant,** reported per model (the model × variant interaction). Its own pin.
- **(b) None.**

*Informs it:* a `cda.zi.neutral` variant, built offline if you lean (a).

### X8. A position diagnostic

Low-position bias maps to the lowest price, which pushes buyers and sellers in opposite directions (§4.8).

- **(a) A reversed menu,** its own pin. Because replies are prices, the sign test is per state: the sign of (the reply's
  rank in the menu under the reversed order − its rank under the original order).
- **(b) None.**

*Informs it:* a `cda.zi.reversed` variant, built offline if you lean (a).

### X10. The wording

The header, notes and instruction are text the model acts on. Tests bind only their facts about the code.

- **(a) Freeze after the gate** (X6).
- **(b) Revise first,** then gate.

*Informs it:* the comprehension gate's results on synthetic states.

## C. Roster, analysis and running

### X12. Roster and spend

- **(a) The run manifest's roster.**
- **(b) The subset that passes the gate** (only if X6 is (a)).

The spend cap per run is Jim's, and every paid run needs the D26 approval and Jim's go. *Informs it:*
`manifest_preflight.py --pricing-check`, offline.

### X13. Unit of analysis

- **(a) The run is the replicate;** decisions nest within it.
- **(b) Other** (please say which).

*Informs it:* the ABM error catalogue's output items.

### X14. Primary outcomes and analysis

Choose the primary outcome(s):
- **(a) Allocative efficiency per period.**
- **(b) The price path.**
- **(c) The no-quote rate.**

And fix three details:
- how the warm-up is handled;
- whether no-quotes are in the denominator;
- intention-to-treat for unusable replies (an unusable reply is a no-quote; the alternative is to report it apart).

*Informs it:* §4.4; E-DOC-04 (the question and the patterns the model must reproduce).

### X15. Replications and power

- The minimum detectable effect you want.
- **(a) A planning pilot on fresh seeds** to size the cells (never Experiment 1's seeds), or **(b)** fixed counts
  set now without one.

*Informs it:* §4.9 (prose-prompt runs don't size script cells).

### X16. Multiplicity

- **(a) One primary family,** the rest exploratory.
- **(b) A correction across all tests.**

### X17. Stopping rules

Counts are fixed in advance. If a budget or a provider's rate limit truncates a run:
- **(a) complete blocks only,** or
- **(b) report what finished, as partial.**

*Informs it:* Experiment 1's reserve practice (as a procedure, not its outcomes).

### X18. Sampling

- **Temperature.**
- **The snapshot or provider** for each model.
- **The output-token cap:** **(a)** 8 tokens, as in Experiment 1, or **(b)** larger. Code-framed cards invite
  code-shaped replies such as `DECISION(0, 20) = 4`, which a short cap cuts off (§4.4).

*Informs it:* §4.4; E-PAR-01 (which parameters vary in sensitivity runs, and how).

### X19. Run order

- **(a) Randomised and interleaved** across models and arms, against model-by-time confounding.
- **(b) Blocked.**

### X20. Controls

Any combination:
- **(a) An obedient exact-replay control,** re-run under the registered pins.
- **(b) A minimal-harness placebo** that returns the rule's own value through the mediated path.
- **(c) Random and informed controls,** as in Experiment 1.

*Informs it:* the parity tests (`tests/test_script_seams.py`).

## D. Jim's engineering items (for information)

Jim accepted these defaults in session on 16 November. Say if you see a scientific reason against them.

- **X9. Screens.** New screens keyed to the card template's hash (`template_sha256`). Experiment 1's prose screens
  don't transfer.
- **X11. Index misreads.** Replies are prices, but a reply meant as an index can equal a menu price. Report, per arm and
  model, the share of usable replies that equal a menu price which is also a valid index.
- **P01-Q1. Prototypes before your answers.** The offline prototypes above (extras, the neutral and reversed variants,
  the comprehension battery, the misread counter, the draws probe) may start before you answer, by PR, once the
  Experiment 1 identity check (X-E1) has landed. They change no default card and make no model calls.

Thanks, Kevin. Answers per item id are all that's needed; questions about any item are welcome first.

Jim
