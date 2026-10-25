"""experiments.harness.uniformity_policy_pin — the approved policy pin for the uniformity manifest (post-merge
@adversarial B2).

WHAT THE PIN COVERS. `experiments/harness/llm_uniformity.json` carries three operator-approved POLICY BLOCKS
(`augment.backends.uniformity_manifest.POLICY_BLOCKS`):
  * `allowed_exceptions` — the policy exceptions `check_manifest` may accept;
  * `reasoning_reporting` — which providers report `reasoning_tokens` (a `false` row switches part of the reasoning
    halt off, so it is policy too; P3 harness-a12-v3, brought under this pin by @security's AC-G1 conditions);
  * `provider_fixed` — the provider-fixed values that let a parameter go unsent (each non-reasoning row needs a real
    approver; brought under this pin by @security's step-13d follow-up, P3 step 14).
Checked only for a non-empty approver and date, any of these blocks would let the manifest's author approve their
own policy. `check_manifest` therefore honours them only when

    policy_sha256(manifest) == sha256(canonical_json(policy_object(manifest)))
    policy_object(manifest) == {block: manifest[block]
                                for block in ("allowed_exceptions", "reasoning_reporting", "provider_fixed")
                                if block in manifest}

(`augment.backends.uniformity_manifest.policy_sha256`; an absent block is left out of the object) equals the value
pinned HERE, in a code-reviewed file outside the manifest. Every caller passes it:

    U.check_manifest(path, approved_policy_sha256=APPROVED_POLICY_SHA256)

An approver (or rule decision) containing "pending" is a placeholder and fails `check_manifest` as "not yet approved"
whatever the pin says.

Approved by:
  * Jim, 2026-09-30 — R12 (the Anthropic seed carve-out), R17 (the Anthropic carve-out narrowed to seed and min_p)
    and R20 (top_p for Anthropic models on Amazon Bedrock, condition t0 only).
  * Kevin Vallier, AC-G1 (3 Oct 2026; Projects/AgenticCapital/integration/kevin-reply-2026-10-03-ac-g1.md) —
    item 1: the v3 "reasoning: none" provider_fixed rows and gpt-4.1-mini's documented penalties (0); item 2(a):
    gemini-2.5-flash-lite's documented top_k = 64 admitted as a recorded deviation; item 6: the four
    `reasoning_reporting` rows (all `true`). (Item 1 added at harness-a12-v5; the v4 re-pin document noted it missing.)
  * Jim, AC-G1b (4 Oct 2026; Projects/AgenticCapital/integration/jim-decision-2026-10-04-ac-g1b.md) — option (b):
    gemini's undocumented frequency/presence penalties recorded as deviations; the absent-sampler rule, which retires
    R18 (gpt-4o-mini's top_k/min_p exception; those settings are now provider_fixed rows under the rule).
  * Jim, 2026-09-30 — R17 (as above) also approves haiku's two provider_fixed penalty rows (documented 0;
    K6-decisions-2026-09-30.md §5). R17/R20 remain provisional subject to Kevin; haiku is excluded from the roster
    and must not run until Kevin's approval of R17/R20 is recorded (@security, step-14 re-pin, condition 3).
@security: CONDITIONAL PASS for the re-pin over three blocks (P3 step 14, 4 Oct 2026, after the step-13d review;
references/security-decisions.log.csv). Computed at branch commit eb78850 in a clean detached worktree and recomputed
independently: check_manifest ok, 0 failures, 20 entries. The two previously pinned blocks are unchanged (their
two-block hash at eb78850 is still 0fcc538c..., the step-13d value); only `provider_fixed` is newly pinned.

PROVISIONAL until Kevin's objection window on AC-G1b closes (the end of 6 Oct 2026, or later if the notice was sent
later). Until then: no tag, and no experiment run on this policy. If Kevin chooses (a) or (c), revert or re-pin under
a new @security review.
Status (harness-a12-v5, 6 Oct 2026): closed. Kevin agreed to AC-G1b on 4 and 5 Oct 2026
(Projects/AgenticCapital/integration/kevin-reply-2026-10-05-update.md; spec Part A), and harness-a12-v3 and v4 were
tagged on this policy.

harness-a12-v5 (6 Oct 2026): `provider_fixed` changes; `allowed_exceptions` and `reasoning_reporting` are
unchanged. gemma-3-27b-it moves to parasail/fp8 and llama-3.3-70b-instruct to akashml/fp8. Their two reasoning rows
move to the new endpoints and snapshots, and two min_p rows are added: llama's under the absent-sampler rule
(AkashML's documented API has no min_p); gemma's on a documented-default basis (Parasail supports all vLLM
parameters; vLLM's documented min_p default is 0.0, off; the endpoint lists no min_p, so OpenRouter does not forward
it). Operator approval: Jim Caton, 6 Oct 2026 (the endpoint move, this pin change and the documented-default basis).
Kevin Vallier approved the endpoint move (kevin-status-and-questions-2026-10-06.md §6, e30027e) and is notified of
gemma's basis. Previous pin: 67183e9d827ab2e208d977ee3170626390693803b02bfadae0afb21ac5a0e632. @security review of all
three blocks: see references/security-decisions.log.csv (harness-a12-v5 policy-pin row), recorded before the commit.

0.2.4 (21 Oct 2026): `allowed_exceptions` and `provider_fixed` change; `reasoning_reporting` is unchanged.
gemini-3.1-flash-lite at google-vertex/global replaces gemini-2.5-flash-lite (OpenRouter's upstream quota for 2.5
refused 164 of 529 calls in a 30-minute probe; experiments/harness/evidence/gemini31_replacement_probe_2026-10-21.json).
It takes 2.5's recorded deviations unchanged in kind: three `allowed_exceptions` rules (top_k, frequency_penalty,
presence_penalty) for provider "Google" and the exact slug google/gemini-3.1-flash-lite (top_k documented as 64,
fixed, on the Gemini 3.1 Flash-Lite model page; the penalties undocumented), and one `provider_fixed` min_p row under
the absent-sampler rule. The approver line of `allowed_exceptions` gains the new decision and its date moves to
2026-10-21. No `reasoning_reporting` row: provider "Google" is treated as reporting (fail-closed), and it reported
reasoning_tokens (0) on every probe call. Operator approval: Jim Caton, 21 Oct 2026 (the replacement, this pin change;
report-to-kevin-2026-10-21-gemini-replacement.md). Previous pin:
ae8c507059feffd38839655f4b03366b6fe0493676de26f204c2aa784f76f5bc. @security review of all three blocks: see
references/security-decisions.log.csv (0.2.4 policy-pin row), recorded before the commit.

RULE: changing APPROVED_POLICY_SHA256 is a policy change. It needs the operator's explicit approval AND an
`@security` review of ALL THREE policy blocks (`allowed_exceptions`, `reasoning_reporting` and `provider_fixed`),
recorded before the commit. Never re-pin merely to make a failing check pass. (Rewording any block's `note`, or any
row's approver or source, also changes the hash and needs the same review.)
"""

APPROVED_POLICY_SHA256 = "9c2f7a7bb178c25f2dc8fd82fdd9edb34f953f2c7603ae718796dd9a2b221925"
