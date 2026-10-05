> **NOT SENT; SUPERSEDED, 4 Oct 2026,** by `message-to-kevin-2026-10-04-update.md`. That letter carries §1 below
> word for word, plus the rest of this email updated.

**Subject:** `harness-a12-v3`: how we're proceeding (object by Tuesday 6 October); report #18 in short; WebAssembly status

*Draft for Jim to send, 4 October. It combines two drafts into one email, at Jim's choice:
- baseagent-6d's pre-tag notice (`note-to-kevin-2026-10-03-documentation.md`), first, because it needs Kevin's answer
  by Tuesday;
- the rest of baseagent-a0's update (`message-to-kevin-2026-10-02.md`), trimmed of what the 3 October letter already
  covered.

Both source drafts are superseded by this one. For Kevin's A0 log: it quotes report #18's results, which were released
on 2 October and are covered by the A0 note.*

Hi Kevin (cc John),

**In brief:**
- **Before we tag `harness-a12-v3`:** what the providers document changes the roster unless we read it as below. We're
  proceeding with option (b), which keeps your roster, unless you object by the end of **Tuesday 6 October**.
- **Report #18 in short:** llama's 0.28 is mainly an answer-format effect, and your screens agree with it in
  direction.
- **WebAssembly:** the models of all six languages now run inside WebAssembly, certified against their native ports,
  and a paid battery wave on them is running.
- **Other work under way** is listed at the end, including a few scoring questions coming to you both.

## 1. `harness-a12-v3`: what the providers document, and how we're proceeding

Thank you for the answers to the eight decisions. As you asked, here is what the providers' documentation says
before we tag.

**First, a correction.** The decisions table (row 1) said OpenAI "applies no top-k or min-p truncation at all". We
can't source that: OpenAI's documentation doesn't mention `top_k` or `min_p` at all. We withdraw the claim.

**What each provider documents for the settings we can't send**

| Provider (model) | Setting | Documented value | Source |
|---|---|---|---|
| OpenAI (gpt-4o-mini, gpt-4.1-mini) | frequency and presence penalties | **0**, matching the standard | OpenAI's official OpenAPI spec, `CreateChatCompletionRequest`: `default: 0` for both. The current reference page shows the range only. |
| OpenAI | `top_k`, `min_p` | **Not documented** | Neither appears in the API reference, the spec or the SDK. |
| Nebius (qwen3-30b-a3b-instruct-2507) | penalties | **0**, matching the standard | Nebius API reference, "Create chat completion": `default: 0` for both. |
| Nebius | `min_p` | **Not documented** | It is absent from the API reference and from Nebius's sample request of "all supported fields". |
| Google AI Studio (gemini-2.5-flash-lite) | frequency and presence penalties | **Not documented** | The Gemini API and Vertex references give ranges, not defaults. |
| Google AI Studio | `min_p` | **Not documented** | No such parameter. Google describes its sampling as top-k, then top-p, then temperature. |
| Google AI Studio | `top_k` | **64**, the deviation you approved | Vertex model page: "topK: 64 (fixed)". The AI Studio page states no value. |

**What your rule does with this.** Read strictly ("drop any provider whose value can't be documented"):
- **qwen drops:** Nebius doesn't document `min_p`.
- **gpt-4o-mini and gpt-4.1-mini drop:** OpenAI doesn't document `top_k` or `min_p`. gpt-4o-mini is in the roster
  today under the 30 September exception R18, so this would remove a current model.
- **gemini:** its penalties and `min_p` are undocumented. You asked us to tell you before tagging, so we are.

The strict roster would be gemma-3-27b, llama-3.3-70b and Jev.

**How a setting that isn't part of the provider's API should count.** There are three cases:
1. **The setting doesn't exist in the provider's API** (OpenAI `top_k` and `min_p`; Google and Nebius `min_p`). The
   documented sampling pipeline has no such stage, but no document says "not applied".
2. **The setting exists, but its default isn't documented** (Google's penalties). OpenRouter doesn't pass them to
   Google AI Studio, so we can't set them.
3. **The setting is documented with a different value** (Google's `top_k` = 64). You've decided this one:
   a recorded deviation.

**Options:**
- **(a) Strict.** Only an explicit statement of the value counts. The roster becomes gemma-3-27b, llama-3.3-70b and
  Jev.
- **(b) Case 1 counts as documented-off, and case 2 is recorded as a deviation for gemini, as with `top_k`.** The
  roster stays gpt-4o-mini, gemma-3-27b, Jev, llama-3.3-70b, gemini and qwen, with gpt-4.1-mini in reserve. A5 and the
  limitations would record:
  - "where a provider's API has no such setting, the sampler is taken as not applied";
  - gemini's undocumented penalties.
- **(c) Case 1 counts as documented-off, but case 2 drops gemini.** The roster becomes gpt-4o-mini, gemma-3-27b, Jev,
  llama-3.3-70b and qwen, with gpt-4.1-mini taking the frontier role.

**We're proceeding with (b), unless you object by the end of Tuesday 6 October.**
- **Why (b):** it keeps exactly the roster you chose. In case 1 there is no setting that could differ from the
  standard, which is a different risk from a documented different value, and the rule applies to every provider
  alike. gemini's penalties are recorded as a deviation, as its `top_k` already is.
- **What it adds to the spec:** A5 and the limitations record two things:
  - "where a provider's API has no such setting, the sampler is taken as not applied";
  - gemini's undocumented penalties.

  We also move gpt-4o-mini from its R18 exception to the same documented basis, so all OpenAI models are treated
  alike.
- **What happens meanwhile:** everything up to the tag goes ahead (the manifest, the re-pin, the live preflight, the
  merge). The tag waits until you agree or the window closes.
- **If you'd rather have (a) or (c),** say so and we'll switch before tagging. (c) drops gemini, and gpt-4.1-mini
  takes the frontier role. (a) leaves gemma-3-27b, llama-3.3-70b and Jev.

**Everything else proceeds as you decided:**
- int31 seeds for every chat model;
- the halt, with fixture cohorts checked from your v13 switch-over;
- gemma-3-12b dropped;
- the labels.

The probe's actual spend was $0.0012. A further $0.0011 was reserved for calls that failed and was never charged.

## 2. Report #18 in short, and thanks for v3.1

**Report #18** was released on 2 October, as you asked.
- **The report:** `Projects/LLMWorkflowReliabilityABM/18-framing-answer-cap-substudy.md`. Its data is in
  `experiments/battery/framing_substudy/released/`, and every file matches the hashes committed while it was sealed.
- **For your A0 log:** `Projects/AgenticCapital/integration/a0-log-note-report18-release-2026-10-02.md`. It records
  that my side saw the main results before llama's official screens ran, and that your side saw none before the
  release.
- **The short version:** llama's drop to 0.28 on role-framed price prompts reproduces (0.229). It is mainly about the
  form of the answer, not the trader.
  - With a free integer, llama is usable 0.20–0.65 of the time, depending on the role sentence.
  - With the same prices listed as options, it is usable 0.93–1.00.
  - The "continuous double auction" role draws refusals. A 64-token cap doesn't help: llama answers inside a sentence.
  - mistral-nemo is near 1.0 everywhere.
- **Against your screens:** the arm closest to Experiment 1's format ("market for one good" with a menu) had 4 unusable
  replies in 240 at T=0 and 12 at T=1. llama's official screens came out the same way: pass at T=0 (1 in 240), fail
  at T=1 (15). The prompts differ, so read that as agreement in direction only.

**Thanks for v3.1 and the re-pin.**
- **The two notes:** good to see both adopted (the argmax check now fails closed, and C5's nested verdicts have their
  own rule).
- **The re-pin manifest:** thanks for catching that it named only the simulation's configuration path. `analyze.py`
  and `planner.py` read the configuration too. Future manifests will list every file that reads it.

## 3. WebAssembly (John, for your porting work)

The full progress table is `Projects/LLMWorkflowReliabilityABM/wasm-remediation-progress-2026-10-02.md`.
- **Done:** the models of all six languages now run inside WebAssembly (C, C++, Rust, Python, Endo.js in plain and
  SES forms, and Julia). Every pair of Schelling, Sugarscape and zi is certified exactly against its native port; the
  full certification passed on 2 October.
- **Running:** a paid battery wave, which measures the new WebAssembly builds and decision accuracy. It has about
  8,200 cells, is estimated at about $62 and is approved. It takes a few days.
- **Still to do:** retire the old shared JavaScript model, and a security clearance.
- **A security fix:** WebAssembly guests had been handed the host's environment variables, and they no longer are.
- **Your experiment:** Experiment 1 doesn't depend on any of this.

## 4. What else is under way here

- **Experiment 1's next tag** (`harness-a12-v3`): your eight decisions are being applied.
  - The live preflight passed today. All six roster and reserve chat models passed at both temperatures, with zero
    reasoning tokens by the providers' own counts, and with the providers and model strings exact. Six calls hit
    DeepInfra rate limits, a capacity matter; $0.005 in all.
  - `finish_reason` is recorded on every chat reply that reports one.
  - The tag waits for your answer in §1.
- **WebAssembly:**
  - running the components under the `wasmtime` sandbox;
  - a design for confining each augmented agent separately (one instance per agent, or compartments).
- **The battery:** a stricter spending cap; fixes to the aggregators and the dashboard; and a difference between the
  native Rust and Julia ports, being tracked down.
- **Coming to you both:** a few questions about how decision accuracy should be scored (the TAKE benchmark and
  Schelling).
- **Future work, no runs:** a design note on testing thinking models under structured output (report #20), as you
  suggested for spec v3.2.
- **Housekeeping, a quick yes or no:** your 11 `agentic-capital-*` branches on our repository are all fully merged
  into `main`. May we delete them, or would you rather delete them yourself?

Best,
Jim
