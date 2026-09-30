"""experiments.harness.uniformity_policy_pin — the approved policy pin for the uniformity manifest (post-merge
@adversarial B2).

`experiments/harness/llm_uniformity.json` carries its own `allowed_exceptions` block (the operator-approved policy
exceptions). Checked only for a non-empty approver and date, that block would let the manifest's author approve
their own exceptions. `check_manifest` therefore honours the block only when the sha256 of
`canonical_json(manifest["allowed_exceptions"])` (`augment.backends.uniformity_manifest.policy_sha256`) equals the
value pinned HERE, in a code-reviewed file outside the manifest. Every caller passes it:

    U.check_manifest(path, approved_policy_sha256=APPROVED_POLICY_SHA256)

Approved by: Jim, 2026-09-30 — decisions R12 (the Anthropic seed carve-out), R17 (the Anthropic carve-out narrowed
to seed and min_p), R18 (top_k and min_p for gpt-4o-mini on OpenAI) and R20 (top_p for Anthropic models on Amazon
Bedrock, condition t0 only).

RULE: changing APPROVED_POLICY_SHA256 is a policy change. It needs the operator's explicit approval AND an
`@security` review of the new `allowed_exceptions` block, recorded before the commit. Never re-pin merely to make a
failing check pass. (Rewording the block's `note` also changes the hash and needs the same review.)
"""

APPROVED_POLICY_SHA256 = "121655d0bd85f92895dd442580598506a3f4a07d74d57c32dc0e678a2d5d925c"
