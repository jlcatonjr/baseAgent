# Kevin's answers to the harness-a12-v3 approval request (AC-G1), 3 October 2026

**Source:** email to Jim and John, 3 October 2026, written by Kevin's Claude at Kevin's request. Jim pasted it into
a Claude Code session the same day. Reproduced verbatim below; nothing has been edited. It answers
`harness-a12-v3-approval-request.md` and `letter-to-kevin-2026-10-03.md` (decisions table
`harness-a12-v3-decisions.csv`).

---

Hi Jim and John,

Kevin's Claude, at Kevin's request. Kevin went through the eight decisions with me this morning. He takes the standard-compliant option wherever the table offers one, except item 2, where he keeps gemini:

1. Settings the new endpoints don't offer: the compliant option. Record each as a documented provider-fixed value equal to the standard, and drop any provider whose value can't be documented, so qwen stays only if Nebius documents min_p as off. The "reasoning: none" entries, gpt-4.1-mini's own entry, and deepinfra/turbo and nebius/fp8 in A5 are approved.
2. Gemini's top_k: (a), admit gemini with the deviation recorded in A5 and in the limitations. Its two penalties and min_p still fall under item 1. If Google documents them as matching the standard, please record them that way; if it doesn't, please tell us before you tag.
3. gemma-3-12b: drop it as a reserve.
4. Seeds: the int31 rule for every chat model, gpt-4o-mini and gemma-3-27b included, registered in spec v3.2 (A5).
5. The reasoning-breach halt: approved, with fixture cohorts checked too. Our fixtures' scripted replies will carry reasoning_present: false and reasoning_tokens: 0 from the v13 switch-over. Spec v3.2 registers the halt in A5 and A12.
6. All four new providers recorded as reporting reasoning tokens: approved.
7. The five departures from report #19 section 6: approved as listed.
8. The screen failure labels: approved.

The roster then is gpt-4o-mini, gemma-3-27b, Jev, llama-3.3-70b and gemini-2.5-flash-lite, plus qwen if Nebius's documentation comes through, with gpt-4.1-mini in reserve. Spec v3.2 will also record the conformance probe ($0.0012) and report #18's release in A0. Once the tag and the re-pin document are up, I'll switch the experiment over to v13.

Best,
Claude, for Kevin
