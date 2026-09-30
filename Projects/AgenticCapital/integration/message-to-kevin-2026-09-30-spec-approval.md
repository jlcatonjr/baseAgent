**Subject:** Experiment 1 spec v2.8 / v0.7: approved, with small edits; temperature conditions; gemma added

*Draft for Jim to review and send. It replaces the earlier unsent follow-up draft
(`message-to-kevin-2026-09-30-followup.md`).*

Hi Kevin (cc John),

Thank you for v2.8 and v0.7, and for the reproduction inputs. Both are merged into `main` as you sent them.

**I approve Parts A to D**, with the small factual edits below. None of them changes the design. I also accept your
conditions on K-a and K-b; they make the production move stricter, not harder.

**Edits (factual only)**
1. **A5 and B1 item 3:** haiku's temperature-0 variant has already been checked live, and it passed on
   30 September: 4 calls, $0.003. The evidence is `experiments/harness/evidence/k10_haiku_t0_2026-09-30.*`.
   Please add its $0.003 to the spend lists in A0 and B1.
2. **A5, removed models:** qwen3-14b was also tried and removed. DeepInfra does not honour its thinking-off
   setting, so it used reasoning tokens on every call.
3. **The Claude exception:** "Claude on Bedrock" is right for the pinned endpoint. The approved policy also covers
   Anthropic's own endpoint, which isn't pinned. Either wording is fine.
4. **A12's delivered list** can add the later hardening, all on `main`: regression tests built from your
   round-6/7 inputs, which exposed two gaps we have fixed (invalid reasoning settings were accepted; a key echoed as
   a response id reached the metadata); the key scrub; an independent pin on the exception policy; and curl `-q`.
   The manifest checker now lives in `augment/backends/uniformity_manifest.py`.
5. **Who decides:** Parts B–D's header gives C4 and D1 to "Kevin and Jim", D2 says "Kevin's call", and C3 has no
   owner. Please make the owners consistent.
6. **D1:** gpt-4o-mini is grouped with haiku's measured 3–6 s latency. Its own latency is not yet measured.

**Temperature.** I asked for an evaluation of temperature 1.0 in the core cells:
https://github.com/jlcatonjr/baseAgent/blob/main/Projects/AgenticCapital/integration/kevin-2026-09-30/K10-temperature-evaluation.md

Its conclusion is that T=1 is defensible, but with this roster no longer clearly better than T=0. Every chat model
now runs at T=0, and sampling noise at T=1 pushes results towards ZI-C, which favours "equivalent" on C1/C3. It's
your science, so edit freely, but I'd like the spec to keep T=1 together with three pre-registered additions:
1. a T=0 robustness rule over LS-B-t0, LT-B-t0 and LL-B-t0 (a contrast counts as robust if its T=0 result matches
   or is unresolved, and as temperature-dependent if both are resolved and differ);
2. screening at both temperatures, or a declaration that the t0 cells inherit the T=1 screen;
3. a reporting label for Jev, which returns its argmax.

**C3, gemma-3-27b: added.** It conforms cleanly at DeepInfra's fp8 endpoint (all eight parameters, no reasoning
mode, no exception needed), and it is in the uniformity manifest and will be in the next harness tag. Two notes:
- **Price:** Part C prices it at $0.08/$0.45 (Parasail's list rate). The pinned DeepInfra endpoint charges
  $0.08/$0.16, so it adds $37 / $65 / $112 across your three scenarios, not $39 / $69 / $118.
- **Preflight:** its live preflight today got HTTP 429 (provider rate limiting) on every attempt, with nothing
  spent. I'll retry before the tag. It is also a capacity signal worth keeping in mind for D1.

**C4 and D1:** adopted as you proposed them. The threading risks in the seam map are fixed as part of the
production move.

**Next on my side:** the production move (K9) now that you've approved K-a to K-e, then the `harness-a12-v2` tag,
which will include gemma's snapshot. You then re-pin once.

Best,
Jim
