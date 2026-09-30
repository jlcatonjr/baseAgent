# K10: Is temperature 1.0 in the core cells right?

2026-09-30. Revision 2, after the `@adversarial` audit; `@conflict-auditor` not yet run. The decision is Kevin's.

**Bottom line.** T=1 is defensible, but for this roster it is not clearly better than T=0.

- Its practical case has gone: every chat model has a working t0 entry.
- What remains is the estimand: T=1 with top_p=1 samples the untruncated distribution, the model as shipped.
- Its bias: sampling noise pushes outcomes towards ZI-C, favouring "equivalent" on C1/C3, against C8 and C6.

Keep T=1 only with three pre-registered additions:
1. a T=0 robustness rule over LS-B-t0, LT-B-t0 and LL-B-t0;
2. screening at both temperatures, or a declaration that the t0 cells inherit the T=1 screen;
3. a reporting label for Jev, decided by Kevin.

Without the robustness cells, a T=0 core is at least as defensible.

**Provenance.** "[p. N]" marks a value checked against the PDF retrieved 2026-09-30 from the listed URL (PDF page N). The texts are not cached: the research integration's `fetch` returned
empty text for PDFs and truncated arXiv HTML at about 4 KB. **Under the audit's standard, every
[p. N] value is UNVERIFIED until it is cached.**

## 1. What T=1 means

Temperature divides the logits by T before the softmax. At T=1 the model samples its unmodified distribution; as
T→0 decoding becomes greedy; intermediate values sharpen towards the mode. With top_p=1 there is no truncation. OpenAI's OpenAPI specification gives a temperature range of 0–2 and defaults of
1 for both temperature and top_p (retrieved, not cached).

T=0 is not deterministic in practice:
- Anthropic's API reference warns that "even with temperature of 0.0, the results will not be fully deterministic"
  (retrieved, not cached).
- Ouyang et al. (TOSEM 2024) [p. 1] and Atil et al. (Eval4NLP 2025, up to 15% accuracy variation) [p. 1] find
  residual non-determinism at T=0.

## 2. The case for T=1

1. **It estimates a sampled policy.** Each LLM arm is one stochastic, stateless policy π(a | state), shared by all
   30 traders. Part A already says this ("not thirty distinct policies"). The analogy with ZI-C is limited (§3.1).
2. **Panel coverage is no longer an argument.** gpt-5-nano was dropped (K6 R13), and gpt-5-mini and gpt-6-luna are
   not on the roster. `llm_uniformity.json` has a t0 entry for all five chat models: llama-3.1-8b, mistral-nemo,
   mistral-small-3.2-24b, gpt-4o-mini, and haiku-4.5 (via R20). Only Jev has none. The claim that later Claude
   models accept only 1.0 is UNVERIFIED, concerns no model on this roster, and is dropped as a reason.
3. **Precedent** (all [p. N], so UNVERIFIED until cached):
   - T=1: Horton, Filippas and Manning, arXiv v2 [pp. 7, 19; one experiment at 0.5, p. 22]; Aher, Arriaga and
     Kalai [p. 7]; Brand, Israeli and Ngwe [p. 16]; Fish, Gonczarowski and Shorrer [p. 41]; Struski et al., a
     double auction [p. 4].
   - T=0: Chen et al., as their baseline [arXiv v2, p. 6].
   - 0.7: Argyle et al. [p. 16].
   - Most wanted a spread of responses, not an efficiency test against a random benchmark.
4. **Power is not an argument:** sampling variance only widens the intervals.

## 3. The case against, and the risks

1. **A bias towards "follow".** ZI-C draws uniformly within its budget constraint, and its efficiency comes from
   the institution (Gode and Sunder 1993). A T=1 LLM follows a learned, state-dependent policy, and on top of it
   the probability mass off its best option adds ZI-like noise. The effects on the A10 contrasts:
   - It favours "equivalent" on C1/C3 (δ=0.02).
   - It works against C8, which requires beating all five informed controls.
   - It works against "disciplined" on C6, since random off-policy picks in LS-U add loss exposure.

   So a T=1 "follow" cannot separate a ZI-like strategy from ZI-like sampling. Argyle et al. report the mirror risk:
   near-argmax sampling (T=0.001) "systematically overstates" the relationships they measured [p. 47].
2. **Randomness differs across models at one temperature.** Post-training reduces calibration (GPT-4 technical
   report [p. 11]). Kadavath et al. find that RLHF policies look miscalibrated until the temperature is adjusted
   [p. 4].
3. **Format failures and the screen.**
   - With max_tokens 8, one off-format token at T=1 (such as a preamble) can use up the budget and truncate the
     reply. K6 J5 records the cap visibly shaping a reply ("13\n\nYou would buy now at").
   - Chen et al. report invalid responses of 4.7% at T=0.5 and 9.8% at T=1 [p. 18], on a different task.
   - The A8 screen (at most 6 unusable replies in 240) runs on the T=1 core profile, so which models pass depends
     on temperature. The t0 cell runs "under the same checks", so it inherits models screened at T=1.
   - No rates by temperature have been measured here.
4. **Jev** takes the argmax over whole options: Part A5 calls it "the API's argmax policy". A T=0 chat model instead
   decodes greedily token by token. The two are related but not identical, and neither is comparable with the T=1
   core.
5. **The battery** ran at T=0 (`openrouter_backend.mjs`). Its results bear on the t0 cells, not the core.
6. **The R20 carve-out** (top_p 0.999 at T=0) cannot change the greedy choice, because nucleus truncation always
   keeps the top token. It is vacuous under greedy decoding.

## 4. Alternatives

- **T=0 core, T=1 as the extension.** Now feasible for all five chat models. It removes the sampling bias but
  estimates the mode policy instead, and it requires re-registering the core.
- **An intermediate T (0.7).** Arbitrary; neither the unmodified distribution nor the mode. Not recommended.
- **Sampling Jev from its returned distribution (seeded, recorded RNG).** A stochastic policy over whole options,
  still not token-level T=1; calibration UNVERIFIED; needs new runs. A possible declared extension.
- **Per-model temperature to equalize entropy.** Conflicts with K6 R1 and erases what is measured. Not recommended.

## 5. Recommendation

**For Kevin (the science):**
1. State the estimand: "market outcomes of the model's untruncated T=1 sampled policy".
2. Robustness cells:
   - Keep LS-B-t0 (C1, C2, C8).
   - Add LT-B-t0 for the steep efficiency contrasts (C3, C4).
   - Add LL-B-t0 for price convergence (C5).
   - C7 (LS-B minus LS-A) is in the symmetric world, so checking it at T=0 would need LS-A-t0.
3. Pre-register a rule:
   - A contrast is **temperature-robust** if its t0 classification matches the T=1 classification, or is
     unresolved. With 60 runs per t0 cell, an unresolved result must not count against the headline.
   - It is **temperature-dependent** if both classifications are resolved and differ, and it is reported as such.
4. Decide Jev's reporting label (an argmax over whole options; beside the t0 cells, or on its own).

**For Jim (the uniformity standard):**
1. Keep one temperature per condition (1.0 core, 0.0 t0).
2. Leave Jev out of the manifest. Writing "argmax ≈ t0" there would be a declared deviation, which R1 forbids.
3. Screen at both temperatures, or have Kevin declare that the t0 cells inherit the T=1 screen.
4. Label battery results "T=0" wherever cited.

## Unverified

Every [p. N] value; the vendor quotes; "later Claude models accept only 1.0"; Jev's calibration.

## Sources (accessed 2026-09-30)

- OpenAI, OpenAPI specification: https://github.com/openai/openai-openapi
- Anthropic, Create a Message: https://platform.claude.com/docs/en/api/messages/create
- Gode and Sunder 1993, JPE (Crossref-resolved): https://doi.org/10.1086/261868
- Horton, Filippas and Manning, arXiv preprint: https://arxiv.org/pdf/2301.07543v2
- Aher, Arriaga and Kalai, arXiv preprint: https://arxiv.org/pdf/2208.10264v5
- Argyle et al. 2023, Political Analysis, https://doi.org/10.1017/pan.2023.2; pages from https://arxiv.org/pdf/2209.06899v1
- Brand, Israeli and Ngwe, HBS WP 23-062: https://www.hbs.edu/ris/Publication%20Files/23-062_1f58623a-ee21-44b9-a262-276047bc5543.pdf
- Chen et al. 2023, PNAS, https://doi.org/10.1073/pnas.2316205120; pages from https://arxiv.org/pdf/2305.12763v2
- Fish, Gonczarowski and Shorrer, arXiv preprint: https://arxiv.org/pdf/2404.00806v4
- Struski et al. 2026, arXiv preprint: https://arxiv.org/pdf/2609.02580
- Ouyang et al. 2024, TOSEM, https://doi.org/10.1145/3697010; page from https://arxiv.org/pdf/2308.02828
- Atil et al. 2025, https://doi.org/10.18653/v1/2025.eval4nlp-1.12; page from https://arxiv.org/pdf/2408.04667v5
- OpenAI, GPT-4 Technical Report, arXiv preprint: https://arxiv.org/pdf/2303.08774v6
- Kadavath et al. 2022, arXiv preprint: https://arxiv.org/pdf/2207.05221v4
