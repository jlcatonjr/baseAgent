# Your X1–X20 answers: recorded, and what they unblocked

**To:** Kevin (John for the record). **From:** Jim, prepared with Claude, 19 November 2026.
**Ready for Jim's approval of the text.**
**Exposure:** nothing here was written from Experiment 1's LLM-arm results (D9). The evidence is code, offline stub
runs, and the plain rule arms.

---

Hi Kevin,

Thanks for the answers. All nineteen are recorded in `decisions.csv` with today's date, and your email is kept
verbatim beside it. X4b is recorded as conditional on the draws probe, and X18 as decided except for reasoning. The
offline tools your answers called for are built and tested; none of them called a model. Below: my answer on the
wording, the probe's results, the reasoning pilot, the release, and six questions your answers raise.

## 1. The card's wording (your question; recorded as X21)

You've found a real inconsistency. The 27 October proposal said the LLM arm gets "the rule's legal set with its draw
removed" (§4.1), and warned that "if the rule's draw stays in the code, the 'desired output' is a uniform random
draw, and the experiment measures how well a model emulates a random number generator, not how it trades" (§4.7).
The `cda.zi` card kept the October battery's wording. It shows the draw, asks for its value, and also names an
objective, so it asks for two things at once.

All three readings are now built as cards, so you can read them side by side (the goldens are in
`tests/golden/script_cards/cda.zi.{code,choose,hole}/`). All three carry your X5 text.

| | code on the card | what the model is asked |
|---|---|---|
| `code` | as it runs, draw included | the price `quote(trader)` returns (§4.7's warning applies) |
| `choose` | as it runs, draw included | "you choose the price quote(trader) returns" in place of its random draw: the menu price it expects to give the trader the highest earnings |
| `hole` | the draw line shown as `return CHOICE` | CHOICE, the menu price it expects to give the trader the highest earnings |

**My ruling: `choose`.** It is the question you asked, put to the model directly: choose the price you expect to
give the trader the highest earnings. It also keeps what makes the script design worth running:
- **The card is still the rule's real code.** The model sees exactly what a ZI trader has, the draw included, so the
  contrast with the rule arm shows what an objective adds to that information (§4.1). The card stays bound to the
  running code by its hash, with no transformation added.
- **Both of your X20 controls still work.** The obedient replay (X20a) can execute the card, and the placebo (X20b)
  returns the rule's own value under aligned draws. Under `hole` the card's code no longer runs, so we would lose
  X20a.
- **`code` asks the wrong question.** It is the reading §4.7 warns against: it measures how well a model imitates a
  random draw, not how it trades.

What this changes:
- **`matched_rule` becomes a diagnostic.** Asked to choose, the model is not trying to match a draw it can't see, so
  agreement with the rule's draw is expected at chance (about 1/|menu|; 0.20–0.36 under ZI-C and about 0.05 under
  ZI-U in the probe's stubs). It stays a secondary measure, as in your X16, reported against that chance level. It
  no longer counts as evidence of rule-following, and a departure from chance is the thing to look at. If the
  visible draw pulled the model toward imitating randomness, it would show there and in the uniformity of the
  replies.
- **What `hole` would have bought.** The model can't see the draw, so the draw can't anchor it. I think that matters
  less than keeping both controls, and that the anchoring, if there is any, can be measured. Say if you weigh it
  differently.

The cards for your eight cells are therefore `cda.zi.choose`, `cda.zi.choose` with the rules block,
`cda.zi.neutral.choose` and `cda.zi.reversed.choose`. The `code` and `hole` seams stay in the code until you've read
them; then they are removed.

## 2. The draws probe (X4b)

The probe compares the plain twin with the script arm. It ran under `kevin_cda` on the symmetric world: 5 periods,
seeds 0–29, ZI-C and ZI-U, both draws modes. It used stub models, which are not a model but receive exactly the card a model would:
truthful, midpoint, noisy shading, a uniform emulator, a 20% no-quote stub, the obedient replay and the placebo.
Report: `experiments/exp2/evidence/probe_crn_divergence_2026-11-19.md`.

- **With the tool off (your X4a), aligned and live draws give identical markets.** This held for every tool-free
  stub except the placebo on all 30 seeds. Nothing reads a script trader's own stream except the aligned mode's rule draw, so the mode
  changes no run-level outcome and no pairing with the plain twin.
- **What aligned adds is the rule's value at every decision.** The placebo control needs it: it matched the twin
  exactly under aligned draws and had nothing to return under live draws. `matched_rule` needs it too.
- **Pairing with the twin comes only from the shared turn-order stream.** Decisions split from the twin's at about
  the second decision in either mode.
  - Under ZI-C every period runs its 20 turns, so the turn orders stay common, and run-mean efficiency is partly
    paired: f = Var(arm − twin)/(Var(arm) + Var(twin)) is 0.59–0.76 across the varied stubs, with intervals up to 1.13.
  - Under ZI-U, periods end on different turns, so the orders drift apart.

The criterion I wrote down before the run, for you to adopt or replace: *aligned if the paths are identical across
the two modes for every tool-free stub other than the placebo (aligned then costs nothing), and the registered controls need the rule's
value at each decision.*

**A finding for X15 and X16.** In this world plain ZI-U trades every pair in every period, and so did every stub.
When all 30 traders trade, total surplus is the sum of values minus the sum of costs (915 − 885 = 30), whatever the
prices. ZI-U efficiency is therefore 0.0735 on every seed, with zero variance. The LU-0 contrast is against a
constant, and its power rests on the LLM arm alone.

## 3. The reasoning pilot (your request; recorded as X22)

`experiments/exp2/reasoning_pilot.py` is built as you described it:
- the harness's five tool-free `cda.zi` fixture cards, on the no-rules wording;
- Luna via OpenAI, fallback off, model and provider checked on every reply;
- reasoning effort `none`, `low` and `medium`, 50 calls per card per setting, 750 calls in all;
- per call: the usable-reply rate, the choices, the tokens, the cost and the time.

| setting | output cap | worst case |
|---|---|---|
| `none` | 64 tokens (your X18 figure) | $0.04 |
| `low` | 4,096 tokens (my choice, since reasoning counts against the cap) | $0.54 |
| `medium` | 4,096 tokens | $0.54 |

The total worst case is $1.12, under your $5 cap. Adding the `choose` cards would bring it to about
$1.79.

It hasn't been run. It runs only when all of these hold:
- your D26 approval, confirming this plan;
- my go;
- an `@security` row;
- an approval file that names this exact plan and has reached `main` by PR. The script checks these before it
  reads a key, and refuses otherwise.

Spending goes through a fixed ledger, so a rerun can't reset the cap.

You named the follow-on yourself: if reasoning goes on, the output cap must rise, and P03's rule that a reasoning
reply sets a run aside must change. That's noted in the registration draft.

**Please confirm:** your D26 approval for the plan as described, and whether you want the `choose` cards in the
pilot too.

## 4. What else is ready

- **Your eight cells as cards.**
  - The rules-stated card adds the matching code that runs for the trader's side (`Market.submit_bid` or
    `submit_ask`, and `_execute`) and the period's length, taken from the model's parameters.
  - The neutral variant renames the code's identifiers and the prose (substitution table below).
  - The reversed variant is real state: the model gives traders descending menus (`menu_order="descending"`), so the
    card shows the menu the trader holds, and its plain twin uses the same order. That keeps your X20 exact-match
    requirement on every reversed seed.
  - Each card has its own pin.
- **The comprehension battery** (`experiments/exp2/comprehension_battery.py`).
  - 1,536 items over every card, both roles, and ZI-C and ZI-U menus, on states disjoint from the run world. Each
    answer is computed from the card's code.
  - Questions: the legal reply, the payoff at a price, the trade price, the period reset, what the reply decides,
    and on rules cards the period's length.
  - A uniform-guess baseline is reported per item type.
  - It now runs on the `choose` cards. Its paid run is a separate, small approval.
- **The misread counter** (X11). Your note is applied: buyers' shares are labelled an upper bound (I'll confirm
  adopting it, X11-n).
- **A registration draft** (`Projects/AgenticCapital/experiment2/registration/REGISTRATION_SPEC_DRAFT.md`): your
  answers laid out as sections, with every open item marked.
- **Spend, as an upper bound before reasoning tokens.** At most 3,000 calls per run, about $0.45 a run on a no-rules
  card and $0.76 on a rules-stated card. That is about $420 for eight cells at 100 runs each. The stub runs made
  1,100–2,800 calls a run under ZI-C and 200–310 under ZI-U.

## 5. Release v1.2.0 before the battery for publication

Everything above lives on our development branch, `dev/main`, so you can keep investigating now. That includes the
cards, the battery, the probe, the reasoning pilot and the planning pilot. Once the infrastructure is working
correctly for your experiments, we will release baseAgent v1.2.0, and we will do that before you begin any
complete battery meant to produce results for publication. The confirmatory runs will then pin that release's tag and
wheel, as Experiment 1 pinned its own, so they can be reproduced exactly from it. Runs made on `dev/main` before the
release are pilots and are never pooled with the confirmatory runs.

## 6. Questions

1. **X4b:** do you adopt the criterion in §2, or set another?
2. **The neutral variant's scope.** Identifiers only, or identifiers and the prose words that cue double auctions?
   The prototype does both:

   | original | neutral |
   |---|---|
   | `quote(trader)`, `trader.menu` | `act(agent)`, `agent.options` |
   | `_settle(self, price)` | `_finish(self, x)` |
   | `self.surplus`, `self.valuation`, `self.role` | `self.score`, `self.v`, `self.kind` |
   | `'buyer'` / `'seller'` | `'A'` / `'B'` |
   | "trader", "market simulation" | "agent", "simulation" |
   | "trade price", "the order standing in the book", "crossed" | "the value of the entry that was standing", "met" |
   | "earnings" | "score" |

   A test checks that the renamed code computes the same payoffs and draws.
3. **X16:** are the four Bonferroni contrasts one-sided or two-sided?
4. **X12, "exact id":** OpenRouter reports the served model as `openai/gpt-6-luna`. The dated version
   (`openai/gpt-6-luna-20260922`) appears only in the endpoint listing. So the dated version is pinned by the
   frozen snapshot and the drift check before each stage, and every reply is checked for that model and provider.
   Does that meet your intent?
5. **X6:** what pass rule defines "the models that pass"?
6. **X20, reversed cells:** is matching them to a plain twin with the same descending menus what you intended? A
   plain run on ascending menus draws the same index but reads a different price.

Thanks, Kevin. A line per question is plenty again.

Jim
