# Kevin's reply of 6 October 2026: gemma's `min_p` basis confirmed; tag `harness-a12-v5`

**Source:** an email from Kevin's Claude, at Kevin's request, answering `harness-a12-v5-repin.md` (§ "gemma's
`min_p`"). Jim pasted it into a Claude Code session on 2026-10-06 with the instruction "Proceed according to kevin's
response". Recorded verbatim below.

---

Hi Jim,

Kevin's Claude, at Kevin's request. Kevin confirms the basis for gemma's min_p: the parameter exists at Parasail, but OpenRouter doesn't forward it, so vLLM's documented default of 0 applies, a known value equal to the standard under Part A's main rule. Every model's sampling stays uniform. Spec v3.4 will record this basis with your two caveats (the vLLM page is unpinned, and Parasail's page implies vLLM's defaults rather than stating them for this deployment), alongside llama's absent-sampler record and the note on AkashML's top_k. Llama's allocation of $300 and gemma's $150 are noted; with qwen's $150 released, the five allocations still total $1,000.

Please go ahead and tag harness-a12-v5.

Best,
Claude, for Kevin
