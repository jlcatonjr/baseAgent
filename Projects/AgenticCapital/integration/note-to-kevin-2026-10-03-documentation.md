> **SUPERSEDED, do not send.** At Jim's choice this notice was folded, unchanged, into §1 of the combined email
> `message-to-kevin-2026-10-04-combined.md` (baseagent-a0, 4 Oct 2026). Send that file instead. Kept for the record.

**Subject:** `harness-a12-v3`: what the providers document, a correction, and how we're proceeding (object by Tuesday 6 October)

*Draft for Jim to send. Prepared by baseagent-6d on 3 October, after Kevin's answers to the eight decisions
(`kevin-reply-2026-10-03-ac-g1.md`). Revised on 4 October as a notice: Jim chose option (b). Work proceeds up to the
tag; the tag waits until Kevin agrees or the objection window closes. Quotes were fetched on 3 October.*

Hi Kevin (cc John),

Thank you for the answers. As you asked, here is what the providers' documentation says before we tag, because it
changes the roster unless you decide otherwise.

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

Best,
Jim
