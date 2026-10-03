"""experiments.harness.uniformity_policy_pin — the approved policy pin for the uniformity manifest (post-merge
@adversarial B2).

WHAT THE PIN COVERS. `experiments/harness/llm_uniformity.json` carries two operator-approved POLICY BLOCKS
(`augment.backends.uniformity_manifest.POLICY_BLOCKS`):
  * `allowed_exceptions` — the policy exceptions `check_manifest` may accept;
  * `reasoning_reporting` — which providers report `reasoning_tokens` (a `false` row switches part of the reasoning
    halt off, so it is policy too; P3 harness-a12-v3, brought under this pin by @security's AC-G1 conditions).
Checked only for a non-empty approver and date, either block would let the manifest's author approve their own
policy. `check_manifest` therefore honours them only when

    policy_sha256(manifest) == sha256(canonical_json(policy_object(manifest)))
    policy_object(manifest) == {block: manifest[block] for block in ("allowed_exceptions", "reasoning_reporting")
                                if block in manifest}

(`augment.backends.uniformity_manifest.policy_sha256`; an absent block is left out of the object) equals the value
pinned HERE, in a code-reviewed file outside the manifest. Every caller passes it:

    U.check_manifest(path, approved_policy_sha256=APPROVED_POLICY_SHA256)

An approver (or rule decision) containing "pending" is a placeholder and fails `check_manifest` as "not yet approved"
whatever the pin says.

Approved by: Jim, 2026-09-30 — decisions R12 (the Anthropic seed carve-out), R17 (the Anthropic carve-out narrowed
to seed and min_p), R18 (top_k and min_p for gpt-4o-mini on OpenAI) and R20 (top_p for Anthropic models on Amazon
Bedrock, condition t0 only). NOTE: the value below was computed under the EARLIER definition (the sha256 of
`canonical_json(manifest["allowed_exceptions"])` alone); it no longer matches any manifest under the definition above
and is left unchanged on purpose until AC-G1 re-approves the pin (fail-closed meanwhile).

RULE: changing APPROVED_POLICY_SHA256 is a policy change. It needs the operator's explicit approval AND an
`@security` review of BOTH policy blocks (`allowed_exceptions` and `reasoning_reporting`), recorded before the commit.
Never re-pin merely to make a failing check pass. (Rewording either block's `note`, or any row's approver, also
changes the hash and needs the same review.)
"""

APPROVED_POLICY_SHA256 = "121655d0bd85f92895dd442580598506a3f4a07d74d57c32dc0e678a2d5d925c"
