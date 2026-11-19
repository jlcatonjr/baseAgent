# The draws probe (X4b), 19 November 2026

**What ran:** `experiments/exp2/probe_crn_divergence.py --seeds 30 --jobs 12`, offline. Stub models only: no model
was called and nothing was spent. **Evidence:** `probe_crn_divergence_2026-11-19.json` beside this file, which
records the script's and the stubs' sha256 and the base commit (`6e418dfc`); the code was uncommitted when it
ran, so the sha256 values identify it. **World:** `kevin_cda`, the symmetric world
(15 buyers with values 110 to 12 and 15 sellers with costs 10 to 108, both in steps of 7; grid 10..110 step 5), 5
periods, seeds 0–29, card `cda.zi.code`. The stubs read only a card's inputs, so the wording changes no path. No
Experiment 1 result was read (D9).

## The criterion, stated before the run

Aligned draws if (1) market paths are identical across the two modes for every tool-free stub, so that aligned draws
cost nothing at the run level, and (2) the registered controls need the rule's own value at each decision. This is
offered to the PI to adopt or replace. This report gives the numbers and does not apply the criterion.

## Results

| | ZI-C | ZI-U |
|---|---|---|
| Paths identical, aligned against live, for every tool-free stub (truthful, midpoint, noisy shade, emulator, no-quote 20%) | yes, on all 30 seeds | yes, on all 30 seeds |
| Rule's own value on the card at each usable decision | aligned 100%; live 0% | aligned 100%; live 0% |
| X20(a) obedient replay (with the tool) matches the plain twin | yes, both modes | yes, both modes |
| X20(b) placebo matches the plain twin | aligned: yes; live: no (it has no value to return) | the same |
| `matched_share` (aligned), tool-free stubs | 0.20–0.36 | 0.045–0.048 |
| First decision whose quote differs from the twin's (mean index) | 1.07–1.27 | 1.00–1.20 |
| Share of turns whose shuffled order equals the twin's (stubs that quote) | 100% | 19–40% |
| Share of periods that end on the twin's turn (stubs that quote) | 100% | 11–30% |
| `f = Var(arm − twin) / (Var(arm) + Var(twin))` of run-mean efficiency, with 95% bootstrap interval | truthful 0.68 [0.49, 1.01]; noisy shade 0.76 [0.45, 1.13]; emulator 0.59 [0.32, 0.94]; no-quote 0.66 [0.50, 0.91]; midpoint 1.0 (its arm has no variance) | not defined: every arm and the twin have efficiency 0.0735 on every seed |
| Calls per run (mean; max) | 1,120–2,810; at most 2,810 | 207–278; at most 311 |
| Card bytes per call (no-rules cards) | 866–1,006 | 930–1,066 |

## What the numbers say

- With the tool off (X4a), the choice between aligned and live draws changes no market path, so it changes no
  run-level outcome and no pairing with the plain twin. What aligned draws add is the rule's own value at every
  decision: the placebo control (X20b) needs it, and `matched_rule` records it. Under the `choose` wording of X21 (and
  the `hole` wording, since retired), `matched_rule` measures chance agreement with a draw the model cannot see (here 1/|menu| on average), not
  rule-following.
- Pairing with the twin comes only from the shared scheduler stream. The paths split at about the second decision
  in every mode. Under ZI-C the turn orders stay common, because every period runs its 20 turns, and run-mean
  efficiency is partly paired (`f` 0.59–0.76 for the varied stubs, with intervals reaching about 1). Under ZI-U,
  periods end on different turns, so the orders drift apart.
- **ZI-U efficiency has no variance in this world.** Every stub and the plain rule trade every buyer with a seller
  in every period. When all 30 traders trade, total surplus is the sum of values minus the sum of costs (915 − 885 =
  30), whatever the prices, so efficiency is 30/408 = 0.0735 on every seed. A ZI-U arm's efficiency differs from
  that only when some traders do not trade. This bears on the ZI-U contrasts in X16 and on X15's power: the ZI-U
  rule arm is a constant.
- **Pricing (an upper bound, not a forecast).** A run makes at most 30 traders × 20 turns × 5 periods = 3,000 calls.
  At Luna's frozen `openai` tariff ($0.10 per million prompt tokens, $0.50 per million completion tokens), with bytes
  taken as an upper bound on tokens and a 64-token output cap, the worst case is about $0.45 per run on a no-rules
  card (about 1,070 bytes) and about $0.76 on a rules-stated card (about 2,150 bytes). For 6 no-rules cells and 2
  rules-stated cells at 100 runs each, that is about $420, before any reasoning tokens. The stubs' ZI-C runs made
  about 1,100–2,800 calls; ZI-U runs about 200–310.

The stubs are not a model: these figures show what each mode makes possible and how far the paths can stay paired
under stated policies. They do not show how Luna will behave.
