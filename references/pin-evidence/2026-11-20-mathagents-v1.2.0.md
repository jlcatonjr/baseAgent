# Pin evidence: mathagents v1.2.0 (the `proofs` extra), 2026-11-20

- **Source:** `git+https://github.com/jlcatonjr/mathAgents.git@bf4716cf4443f2d3850df8ac70f87dde101517d1`: the peeled
  commit of the signed tag `v1.2.0` (tag object `cbda3ba834be5d1e18fea1b9bc75b1d98c8128f6`), pinned by full SHA because
  a tag can be moved. It replaces v1.1.0 (`274bceaa`, `references/pin-evidence/2026-11-10-mathagents-v1.1.0.md`).
- **Line move:** the operator-signed row `release-line-mathagents-1.2` (#406), derived from `release-policy-1.0`,
  signed before this move. mathAgents is a first-party toolchain-group member (sequence 3), so no cooldown and no
  per-release pin row; the vulnerability search, the signed-tag check and the latest-stable rule still apply.
- **Tag check:** fetched into a fresh bare repository with hooks and fsmonitor off; annotated; `git verify-tag` against
  `~/.config/agentteams/allowed_signers`: Good signature, release key `SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM`.
  IM-verified (infrastructuremanagement-c9): `bf4716cf` = mathAgents `release/1.2`, the #22 merge (^1 `6d5ee15a` =
  `v1.2.0-rc.1`, ^2 `b8128d38`); gates push run 44662919206 on `bf4716cf` all success.
- **S-9:** `agentteams --verify-toolchain-pin` on a lockfile holding `mathagents=jlcatonjr/mathAgents@bf4716cf…`,
  `mathagents.tag=v1.2.0`: "1 pin(s) to toolchain-group members … verify: mathagents" (the pin is in `pyproject.toml`,
  which the check cannot read in place).
- **Change from rc.1:** `git diff 6d5ee15a bf4716cf` touches only `CHANGELOG.md` (+17/−1) and `pyproject.toml` (version
  `1.2.0rc1` → `1.2.0`). No code, test or dependency change, so baseAgent's rc.1 dry run (2026-11-20, PASS) carries over:
  install, `mathagents doctor` after sync, D39, the full suite (3835 passed; the 3 scikit-learn tests CI deselects), and
  `tests/test_codex_confine_hook.py` with mathagents present (768 passed).
- **Dependencies:** `jsonschema>=4.18,<5`, unchanged from v1.1.0; installed here as jsonschema 4.26.0,
  jsonschema-specifications 2025.9.1, referencing 0.37.0, rpds-py 2026.6.3 and attrs 26.1.0 (142 to 437 days old, no OSV
  entry). `pip check` clean.
- **Install and sync on this branch:** mathagents 1.2.0 (`--version`); `scripts/lib/agentteams_provenance.py` matches
  `toolchain.lock` (agentteams `a7ab95e2`); `mathagents sync`: 10 in sync, 27 written, 0 conflicts; `mathagents doctor`:
  PASS. D39: the nine agents' `tools:` lines are unchanged on Claude, none holds `edit` or `agent` on Copilot, no
  `mcpServers`.
- **Not run locally:** G-KERNEL and lake (no Lean toolchain here); CI's `lean-gates` job runs them on this PR.
