# Pin evidence: agentteams v1.5.3, 2026-12-13

**Why.** agentteams v1.5.3 fixes two published medium advisories that affect the previous pin, v1.4.5:

- GHSA-f5r8-788f-39f9: key retirement does not apply to verifiers that use the user verify-key store (affected >= 1.4.0, <= 1.5.2).
- GHSA-c747-wgxg-pgcw: a single-use clearance can be reused, and a waiver can outlive a retracted HALT (affected <= 1.5.2).

Both advisories were checked on 2026-12-13 through the GitHub advisory API. Both are published, not withdrawn, and list 1.5.3 as patched:
https://github.com/jlcatonjr/agentteams/security/advisories/GHSA-f5r8-788f-39f9 and
https://github.com/jlcatonjr/agentteams/security/advisories/GHSA-c747-wgxg-pgcw.

**Basis: Rule S-10's remediation carve-out.** v1.5.3 was tagged on 2026-12-12, inside the 14-day cooldown. The public repository has no `.agentteams/toolchain-group.json`, so the first-party group exemption does not apply here. The carve-out applies instead: the pinned v1.4.5 is inside both advisories' affected ranges, and no release that fixes them has cleared the cooldown. Rule S-9's signed-tag check, the latest-stable rule, the vulnerability search, the @security review and the operator's per-release decision row all apply.

## Signed tag (Rule S-9 and the first-party tag check)

Verified on 2026-12-13 in a fresh bare repository (`core.hooksPath=/dev/null`, `core.fsmonitor=false`), with `git verify-tag` against the allowed-signers file naming the release key `SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM`:

| Repository | Tag | Tag object | Peeled commit | Result |
|---|---|---|---|---|
| `jlcatonjr/agentteams` | `v1.5.3` | `42821025f83078a1ebc842a8911c78f067b26292` | `d616ea9ef8146d5aa69fa8fa531025316baa041c` | Good signature (rc=0) |

`agentteams --verify-toolchain-pin toolchain.lock` (run with agentteams v1.5.3): "2 pin(s) in toolchain.lock verify against the release key: researchteam, agentteams" (rc=0).

## Latest stable

v1.5.3 (tagged 2026-12-12) is the latest stable agentteams release, and v1.5.2 predates the fixes.

## Vulnerability search

OSV (`api.osv.dev/v1/querybatch`) over everything `agentteams[signing]` at `d616ea9e` installs: attrs 26.1.0, cffi 2.1.1, cryptography 50.0.2, jsonschema 4.26.0, jsonschema-specifications 2025.9.1, pycparser 3.12, referencing 0.37.0, rpds-py 2026.9.1. No advisories.

agentteams itself: OSV has no entries for `agentteams` (no advisories and no `MAL-*` record). The two GitHub advisories above are the only ones published, and both are fixed in v1.5.3.

**Dependency change: none.** v1.4.5 and v1.5.3 declare the same runtime dependency (`jsonschema>=4.20`) and the same `signing` pin (`cryptography==50.0.2`). Both resolve to the eight versions listed above, which are also what the current `.venv` holds. Each was published at least 51 days before 2026-12-13, and each is the latest release except `cryptography`: agentteams pins 50.0.2 while 51.0.1 exists. That pin is the same in both versions, so this move doesn't introduce it.

## Compatibility

- Changelog from 1.4.5 to 1.5.3: no breaking change to the CLI options this repository uses. 1.5.3 adds `--migrate-decision-log` for duplicate single-use rows; there is no team decisions log under `.github/agents/references/` in the public repository, so it has nothing to migrate.
- researchteam v1.4.2 and mathAgents v1.4.0 are still the latest releases; both were built against agentteams v1.4.5. The bootstrap installs agentteams separately from researchteam's `[update]` extra.
- Tests: `tests/test_supply_chain_pins.py`, `test_harness_pin_guard.py`, `test_script_pins.py` and `test_agentteams_runner.py` give 40 passed, 1 skipped.

## Pin locations changed

- `toolchain.lock`: `agentteams=jlcatonjr/agentteams@d616ea9ef8146d5aa69fa8fa531025316baa041c`, `agentteams.tag=v1.5.3`
- `.github/agentteams-autosync-ref`: `d616ea9ef8146d5aa69fa8fa531025316baa041c`

The agent surfaces are re-rendered by the AgentTeams Autosync PR that follows this pin, under its own review.
