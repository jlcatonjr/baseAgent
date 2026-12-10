# Thinking Models under Structured Output: A Future-Work Design

**Project:** LLMWorkflowReliabilityABM · **Date:** 2026-10-02 · **Author:** jlcatonjr@gmail.com (design under Claude)
**Status:** design note, **v2**. v1 was audited (`@adversarial`); §8 lists what changed. **No runs and no results.**
**Written for:** Jim, Kevin and John, as the reference for the future-work entry that Experiment 1's spec v3.2 will
add.
**Origin:** report #19 §5 proposed admitting thinking models to Experiment 1 under a structured-output fix. On
2 October Kevin deferred it to later work, outside Experiment 1 (report #19 §11 item 2; `19b`). This note turns §5
into a design that a later, pre-registered study can adopt.
**For Kevin's A0 log:**
- This note quotes released battery results (reports #16, #18).
- It also contains one item not reported elsewhere: §4's table of which endpoints list structured-output support.
  That is endpoint metadata, not model behaviour.

---

## 1. The question, posed as a hypothesis

**Hypothesis.** When an endpoint constrains a thinking model's answer to the legal options, its usable rate reaches
a level that reasoning alone does not, at a cost a study can bound.

**What the battery says, and what it cannot say:**
- **gpt-5-nano with reasoning and no constraint** was usable at least 0.962 of the time on 6 of its 8 seam × regime
  cells. Its two minima were 0.874 on the role-framed zi seam and 0.936 on contentless dga (report #16 §4.1).
  - The 0.874 is on a free-integer seam, where llama-3.1-8b scored 0.28. So on that answer type reasoning appears to
    help rather than fail.
  - The battery did not capture nano's zi failures. They may be empty replies at the budget, which a schema would
    not fix.
- **Listing the answer helped a model that does not reason.** Moving llama-3.1-8b from a free integer to a listed
  answer raised its usable rate from 0.20–0.65 to 0.93–1.00 at T=0, and from 0.39–0.75 to 0.87–0.95 at T=1 (report
  #18 §3.1).
  - That list was in the prompt, not enforced by the endpoint.
  - It was one model with an 8-token cap.
  - None of the T=1 rates reaches Experiment 1's screen bar (about 0.975).
- **The battery cannot separate reasoning from constraint.** No arm combined them, and no arm varied either one with
  the other held fixed. Hence the 2×2 design below.

**Cost context.** gpt-5-nano cost 9 to 126 times as much per decision as the other models (report #16 §4.5). Those
figures come with three caveats: reasoning effort was at the provider default, routing was unpinned, and part of
jev's cost was imputed. A pilot's own figures supersede them.

## 2. Design: reasoning × constraint (2×2)

| | No schema (prompt-listed options, `parse_index`) | Schema (endpoint-enforced enum) |
|---|---|---|
| **Reasoning off** | A: today's chat condition | B: constraint alone |
| **Reasoning on** (sealed effort and budget) | C: reasoning alone | D: both |

- **Same model, reasoning toggled where possible.** Prefer one model whose reasoning can be switched on and off, with
  honouring verified per call (report #19 R2). Add a second model family if a single model cannot carry all four
  cells.
- **Paired.** The same panel of states and the same seeds in every cell, with identical prompt bytes across cells.
  If a provider injects the schema into the prompt, that is recorded, and the arms are compared knowing they differ
  by it.
- **Arms without a schema** send no `response_format` and use `parse_index` unchanged. Arms with a schema use the
  decode step (§3).
- **Budget and truncation.** A and B use Experiment 1's 8-token chat budget. C and D use a sealed reasoning budget
  and effort, with the same truncation rule throughout: a cut-off reply is unusable.
- **Temperature 1 only.** Many thinking models accept no temperature or `top_p`. A provider-fixed value must be
  documented and equal to the standard, or the model is not used. gpt-5-nano's status is open until its fixed values
  are documented.

**Outcomes:**
1. **Usable rate,** with paired McNemar tests between cells.
2. **Decision quality** on usable replies, using the accuracy measure in the battery's hosts (report #16 Appendix B).
   Usability is near 1 by construction under a schema, so quality is the outcome that can differ.
3. **Choice distributions,** with and without the schema, on usable replies. Constrained decoding masks tokens one at
   a time. That is not the same as conditioning the model's policy on the legal options, so the two distributions can
   differ even where both arms are usable.
4. **Position bias:** an enum-order permutation arm (options re-ordered in the schema and the prompt).
5. **Cost per usable decision,** including reasoning tokens.

**Estimand for the schema cells:** the model's sampled policy under token-level constrained decoding (with hidden
reasoning in D). This is not the untruncated policy of an 8-token chat arm. The cells are analysed separately and
never pooled, as Jev's argmax condition is.

## 3. Harness changes the condition would need

- **The decode step.** A structured reply is a JSON object, and `parse_index` rejects it. The step reads the answer
  field, then applies the unchanged range check.
  - It cannot go into `augment/llm_choice.py` while Experiment 1 runs; that file is pinned at `7cc1600`.
  - It goes into a separate module, implemented identically in the Python and JavaScript hosts, with shared fixtures
    as `parse_index_ref.mjs` provides for the parser.
- **The request side.** A per-call `response_format` touches:
  - `augment/backends/openrouter.py`, which is digest-bound to the uniformity manifest;
  - the profiles and the manifest entries;
  - the confused-deputy envelope, which forbids `response_format` today (`augment/llm_params.py`,
    `_FORBIDDEN_FIELDS`). Admitting it needs a `@security` review.
- **A guard.** A test that Experiment 1's backends never emit `response_format`, so the condition cannot leak into
  Experiment 1's requests.
- **Failure labels.** Use the `harness-a12-v3` labels, plus `refusal` and `truncated_json`. Schema errors returned
  by the provider count as unusable here. The battery's `format_ok` drops provider errors from both numerator and
  denominator (report #16 §2.2), and a schema error must not disappear that way.

**Enforcement test (preflight).** Each check must be able to fail:
- send schemas that exclude the model's likely answer, and confirm the output obeys them;
- confirm that integer enums specifically are enforced, not only types;
- check reasoning tokens under the schema, since a grammar applied from the first token can suppress thinking and
  would turn cell D into cell B;
- pin the provider and check the reported provider on every call;
- count schema errors as unusable.

## 4. Endpoint support (listed, not yet shown to be honoured)

Of the endpoints pinned for the `harness-a12-v3` roster and reserves, these list `structured_outputs`:

| Endpoint | Lists `structured_outputs` | Snapshot |
|---|---|---|
| llama-3.3-70b at `deepinfra/turbo` | yes | frozen for `harness-a12-v3` (branch `ac-harness-a12-v3`) |
| qwen3-30b-a3b-instruct-2507 at `nebius/fp8` | yes | same |
| gemini-2.5-flash-lite at `google-ai-studio` | yes | same |
| gpt-4.1-mini at `openai` | yes | same |
| gemma-3-12b at `deepinfra/bf16` | yes | same |
| gpt-5-nano at `openai` (removed from Experiment 1's roster) | yes | `harness-a12-v2` |
| llama-3.1-8b at `deepinfra/fp8` | **no** | `harness-a12-v2` |

Only the enforcement test in §3 shows whether an endpoint honours what it lists.

## 5. Contamination guard (keyed to models, not seams)

Spec A0 logs valid-reply rates on any seam as author exposure, and five of the endpoints above serve Experiment 1's
roster or reserves. So the guard is keyed to models:
- **No run of this design on any Experiment 1 roster or reserve model** until that model's screens at the final tag
  are recorded and Experiment 1's analysis is frozen; or
- **sealed under report #18's protocol:** a pre-registration committed before any call, `SEALED.sha256`, a named
  passphrase holder and a stated release trigger.

Models outside Experiment 1's roster and reserves are not restricted. Their results are still logged for Kevin's A0
if read.

## 6. What a study adopting this design must add

- A pre-registration: hypotheses, decision rules and a frozen analysis.
- A defined panel of states (which seams; how they are drawn and balanced).
- A sample-size or power case for the paired contrasts.
- A model list (§2's reasoning-toggle criterion).
- A provisional budget under Experiment 1 C4's pattern, revised after a pilot.

## 7. Open questions

1. gpt-5-nano's fixed temperature and `top_p`, and whether a documented value exists.
2. Which models can carry the reasoning toggle with verified honouring (gemini-2.5-flash-lite is a candidate).
3. The rollout order of the decode module across the Python and JavaScript hosts.
4. Whether to add the lenient "any in-range number" parser as a descriptive comparison. Report #18 found it recovers
   llama's sentence-wrapped answers, but it changes the instrument.

## 8. Changes from v1

- **§1 is now a hypothesis.** v1's "constraint, not reasoning, is the lever" overreached: report #18's list was in
  the prompt, for one model that does not reason. v2 adds T=1 figures and gpt-5-nano's full range.
- **The 2×2 design** (reasoning × constraint) replaces a single condition, so the question can be answered.
- **New outcomes:** decision quality, choice distributions and a position-bias arm. The estimand is restated for
  token-level constrained decoding.
- **The companion count** is now the paired no-schema cells, fully specified.
- **The contamination guard** is keyed to models, with report #18's sealing protocol as the alternative.
- **The harness impact** now covers `openrouter.py`, the manifest, the envelope's `_FORBIDDEN_FIELDS` and a guard
  test.
- **The enforcement test** gains the reasoning-suppression, integer-enum, provider-pin and schema-error checks.
- **Labels** gain `refusal` and `truncated_json`.
- **The cost caveats** are stated.
- **§4** cites the snapshots, and the header discloses that table to the A0 log.
