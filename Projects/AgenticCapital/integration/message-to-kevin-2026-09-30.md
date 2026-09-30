**Subject:** Experiment 1: v11 merged, provisional decisions for your approval, and the production-layer handover

Hi Kevin (cc John),

Thanks for both letters and for pushing v11. Agreed on holding round 8. I'll take over the production layer (your option 1), and I've made the open decisions so work can move. **Each decision is provisional. Approve it or edit it, and I'll follow your edit.**

**Start here:** the memo covers everything below in one place and ends with a short checklist of what I need from you.
https://github.com/jlcatonjr/baseAgent/blob/main/Projects/AgenticCapital/integration/memo-to-kevin-2026-09-30-early.md

**In brief**

- **v11 is merged as you sent it,** with your authorship kept. The security scan is clean, and all 136 of your tests pass with no API key and no network. The key echoed in your round-7 test is a test fixture, so nothing needs rotating.
- **Your four backend findings are fixed in the harness itself:** price validation, invalid-usage marking, Jev reply checking, and the deep copy of the profile. A Jev choice outside the options now comes back as an empty reply that your parser counts as unusable, so there are no retries and no extra spend.
- **LLM parameters are uniform and sealed.**
  - Every model gets one full set of parameter values.
  - A value a provider fixes must be documented and must equal the standard. Otherwise the model is not used.
  - There are three narrow exceptions, each listed in the memo for your approval.
  - Each backend's settings are frozen when it is built and re-checked before every call. Every reply carries fingerprints of what was sent.
- **Proposed roster:**
  - llama-3.1-8b, mistral-nemo and mistral-small-3.2-24b on DeepInfra fp8;
  - gpt-4o-mini, replacing gpt-5-nano, which can't take temperature or `top_p`;
  - claude-haiku-4.5 via Bedrock;
  - Jev.
  
  Each chat model and Jev passed a small live preflight ($0.004 in total).
- **Your items:**
  - Item 7 (`run_period`) is deferred.
  - Your unreported-provider rule is accepted.
  - Your Jev instruction sentence is adopted.
- **Production layer:** I'll move it into the harness as-is, with your 136 tests as the acceptance gate, then converge it with the harness piece by piece. The seam map proposes five small changes on your side (K-a to K-e). I'd like to make the move before the next harness tag, so you re-pin and re-freeze only once.

**What I need from you:**
1. Approve or edit the decisions (the checklist is in §7 of the memo).
2. Approve or edit K-a to K-e.
3. Optionally, the exact inputs from your round-6/7 reproductions, so the regression tests use them verbatim.

**Supporting documents** (all on `main`):
- Decision record, R1–R20, with the options considered: https://github.com/jlcatonjr/baseAgent/blob/main/Projects/AgenticCapital/integration/kevin-2026-09-30/K6-decisions-2026-09-30.md
- Production/science seam map (K-a to K-e): https://github.com/jlcatonjr/baseAgent/blob/main/Projects/AgenticCapital/integration/kevin-2026-09-30/K9-production-science-seam.md
- Parameter-conformance table, per model and parameter, with sources: https://github.com/jlcatonjr/baseAgent/blob/main/Projects/AgenticCapital/integration/kevin-2026-09-30/K2-conformance-table.md
- Preflight results (provider and model strings, costs): https://github.com/jlcatonjr/baseAgent/blob/main/experiments/harness/evidence/k2_preflight_2026-09-30.strings.md
- The uniformity manifest (standard values, exceptions, fingerprints): https://github.com/jlcatonjr/baseAgent/blob/main/experiments/harness/llm_uniformity.json
- The overall plan: https://github.com/jlcatonjr/baseAgent/blob/main/Projects/AgenticCapital/integration/kevin-2026-09-30/00-metaplan.md
- Code: `augment/backends/openrouter.py` (the sealed backends) and `augment/backends/uniformity.py` (the manifest and receipt checks), also on `main`.

No rush. A short "approved", or a list of edits, is all I need.

Best,
Jim
