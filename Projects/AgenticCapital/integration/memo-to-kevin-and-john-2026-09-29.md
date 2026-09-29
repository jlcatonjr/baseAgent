# Memo — AgenticCapital integration: what now exists, and what we offer

- **To:** Kevin Vallier (simulation) and John Schuler (drafting) · **From:** the baseAgent harness work for
  James Caton · **Date:** 2026-09-29 · **Status:** final draft for Jim to review and send
- Everything below either **exists on `main`** or is an **offer**. Nothing here changes your code, your
  pre-registration or your config; the choices are yours (see the decisions packet, `P0-decisions-packet.md`).

## 1. Your work is on `main`

Your three branches (Struski review, Vernon Smith program note, Experiment 1) are merged as-is, results
included, with your commits and authorship preserved. A security scan of the files, the full branch history
and all 133 compressed result files found no credentials or machine data. Your own test suite passes in full
(103/103) against the pinned harness `7cc1600`. A root `pytest` in the repository no longer collects your
tests, so your nested-clone layout keeps working unchanged.

## 2. Experiment 1's harness needs (spec §A12) — tag `harness-a12-v1`

Items 1–6 are delivered in `harness-a12-v1` (see `harness-a12-v1-repin.md` for the full list, the sha256 of each
pinned file, and the re-pin procedure):

- A backend per model behind `CapabilityManager`, built from a frozen profile and checked against it before
  any call (unknown keys and unsupported parameters fail closed); the chat provider is pinned with
  fallbacks off (Jev's API has no provider routing; your drift check still sees a change).
- `Ask.meta`, a JSON-plain dict your code already reads (`cost`, tokens, served `provider`, `model`, and for
  Jev the full `distribution` and the returned `draw`). Only `augment/manager.py` changed among your nine
  pinned files, by 15 lines.
- Temperature sent only where the profile gives one; Jev gets your whole prompt with one fixed instruction
  sentence and your options as criteria (your proposal; item 2 of B1 lists this as Jim's decision).
- Registry `prompt_regime` with Tier A and Tier B rows.

**Evidence.** Your real `MediatedClient`, `Journal`, `finalize_journal`, `replay_run`, `Coordinator.settle` and
`after_receipt` ran against the new backend offline: all receipts carried meta, reconciliation and replay
matched, cost settled at `meta.cost`, and a provider change raised your `ProviderDrift` halt. A live preflight
with cheap models passed for about $0.0002: pinned chat calls were served by the pinned provider; a call
pinned to a provider that does not serve the model returned HTTP 404 (fallbacks really are off); Jev calls
returned distributions. One live chat reply was `"13\n\nYou would buy now at "` — cut off at `max_tokens`,
which is the kind of parse and truncation event your pass/failure/truncation rule is designed to count.

**Item 7** (adopting your `run_period` fixes into the harness) is open: it edits a pinned file, so it is a
decision for Jim, coordinated with any re-pin.

## 3. Things your code will meet (worth reading before a re-pin)

- Re-pinning changes `CODE_ID`; if you re-pin, doing so before any screen, pilot or plan freeze keeps it stable.
- If OpenRouter omits the served provider on the first receipt, your drift reader locks to `[None, model]`
  and halts at the next properly reported receipt; if it is never reported, the drift check never halts.
  OpenRouter omits this metadata on cache hits. (Decision in the packet.)
- When no cost is reported, your runner settles from tokens or the reservation and reports that as spend.
  (Decision in the packet.)

## 4. Your strategies and a call market, as reusable models (`models/cda/`)

Your CDA (grid, menus, turns, capacity stop) and your control strategies — ZI-U, TAKE, ZIP (latent, posted,
tuned) and GD — are ported into `models/cda/` with attribution to your commit `84042e9`, plus a call market
built to `HARNESS_ALIGNMENT.md` and the Lean `ZITCallAuction` statement. **Draw-level parity with your
`ac_sim.Run`: 1200/1200 runs identical for every arm** (3 worlds × Q ∈ {none, 5} × 200 seeds;
`experiments/harness/evidence/cda_parity_2026-09-29.json`). Parity is informative for ZIP and GD (their
learning code was re-implemented) and weak for ZI-C, ZI-U and TAKE (mostly shared code); either way it shows
the port is faithful to your code, not that the code is correct. Attribution and terms are yours to confirm
or adjust (packet §D). Posted offer was deferred.

## 5. Your Hayek question

*Can the information treatment be an endowment grant on the ZI seam without new code?* **No, but almost.**
The grant itself is one hook call and no pinned harness file changed. What it also needs is a *reader*: the
existing ZI seam's prompt is fixed, so the treatment needed views (trade history; the schedule under complete
information), a renderer, and an informed trader that puts them in the prompt. A grant nobody reads is inert —
the code refuses a non-`none` treatment for a plain `LLMTrader`, which would never put it in its prompt
(rule-based traders accept it and ignore it). Smith (1982) is verified bibliographically, but
the paper is closed-access, so what its complete-information subjects saw is **unverified**: the code
requires an explicit choice between aggregate curves and named per-trader schedules and has no default.
The Hayek registry cells stay "build" until someone reads the paper's treatment description.

What exists (`models/cda/information.py`), minted by `information.mint(model, trader, treatment)`:

- `none`: no grant; the prompt is byte-identical to `LLMTrader`'s.
- `private`: the trader's own value or cost ("Your value is X.") and the public trade history (up to the last 20
  trades, by period).
- `complete:aggregate`: `private` plus the schedule as demand and supply steps, without identities.
- `complete:named`: `private` plus the per-trader schedule, with the trader's own place in it.
- `+tierb` (on any arm): adds your two Tier-B views, all public shouts (last 10, rejected ones included) and
  whether the standing quote on the trader's side is its own.

Anything else, including bare `complete`, is refused. A non-`none` treatment on a plain
`LLMTrader` is refused. Zero-intelligence traders get identical outcomes under every treatment for the same seed. Two
registry rows, `CDA-E1H-A` (aggregate vs private) and `CDA-E1H-N` (named vs private), stay `build`. Their
metric is the gap to competitive equilibrium, not Smith's α.

## 6. WebAssembly compatibility

The new models run as WASM host worlds (`cda`, `call`) through the same generic-actuator components as the
baselines, rebuilt with a security-reviewed toolchain. All four components (C, C++, Rust, Endo.js) give
identical trajectories. That shows faithful actuation by the host, not language behavior. The JS `cda` world
matches `models/cda` **draw for draw** when both use the same random stream: 20 seeds × 5 periods identical for
ZI-C, ZIP and a mixed population
(`experiments/harness/evidence/wasm_cda_draw_parity_2026-09-29.json`). The call market's clearing matches
Python's `clear_call` on 600 random books. The `cleared` price-pair option is not ported to JS.

A live cell with a cheap model (`mistralai/mistral-nemo`, provider pinned) pricing ZI-C traders through the
WASM seam made 40 calls. 39 answers were accepted and 1 fell back to the rule; every call was served by the
pinned provider; the total cost was $0.000045
(`experiments/harness/evidence/wasm_cda_live_cell_2026-09-29.json`). That seam accepts ZI-C only. For other
strategies it would not match `LLMTrader`, so it refuses them.

## 7. Offers (only if you want them)

- Wire the information views into your renderer (this would change your pre-registered `prompts.py` and
  golden prompts).
- Point Experiment 1 at the in-repo harness instead of a nested clone.
- Code-hygiene notes on Experiment 1 (advisory; one is a bug: `sim/run_controls.py` reads a
  `controls_v7.json` that is not shipped, so a development (non-final) rerun crashes at the end; refactors change `CODE_ID`, so after
  the paid runs is safer).
- The Codex entry file (`AGENTS.override.md`) if you use Codex on this repository.
