# Pin evidence: Waterfall v1.4.0 upstream pins (`agentteams v1.4.5`, `researchteam v1.4.2`, `mathAgents v1.4.0`), 2026-12-10

All three upstream repositories are members of the operator-signed first-party toolchain group (`.agentteams/toolchain-group.json`), so Rule S-10's 14-day cooldown and per-release operator pin rows are lifted while Rule S-9's signed-tag check, the latest-stable rule, and vulnerability checks remain in force.

## Verified Signed Tags

Verified locally on 2026-12-10 in fresh bare repositories (`core.hooksPath=/dev/null`, `core.fsmonitor=false`) via `git verify-tag` against `~/.config/agentteams/allowed_signers` (release key `SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM`):

| Repository | Tag | Tag Object SHA | Peeled Commit SHA | Verification |
|---|---|---|---|---|
| `jlcatonjr/agentteams` | `v1.4.5` | `0bca8bfdc275de9782aa8059a294fdff35cd1294` | `5c2d1ac7e18bfbc7b1801f86428c67078c830659` | Good SSH signature (`rc=0`) |
| `jlcatonjr/researchteam` | `v1.4.2` | `6bbef1d662be8d7c9fe6c3bf6ce022421f2b615d` | `a55767b13c70b63d537d6720de7e0373e6dacbbd` | Good SSH signature (`rc=0`) |
| `jlcatonjr/mathAgents` | `v1.4.0` | `be73489609e2134a81c62d6dbf9bfad6e1a633e4` | `9b568375f0f1e0955b70c40323002d2e9f5ed002` | Good SSH signature (`rc=0`) |

## Updated Pin Locations

- `toolchain.lock`: `agentteams` (`v1.4.5` @ `5c2d1ac7e18bfbc7b1801f86428c67078c830659`), `researchteam` (`v1.4.2` @ `a55767b13c70b63d537d6720de7e0373e6dacbbd`)
- `.github/agentteams-autosync-ref`: `5c2d1ac7e18bfbc7b1801f86428c67078c830659`
- `pyproject.toml` (`proofs` extra): `mathagents @ git+https://github.com/jlcatonjr/mathAgents.git@9b568375f0f1e0955b70c40323002d2e9f5ed002`

## Upstream Waterfall Provenance

- Stage 1 (`researchteam v1.4.2`) and Stage 2 (`mathAgents v1.4.0`) verified by `infrastructure-management` (`agentteams-coord` handoff `20261210T055800Z-fd67c55b`).
- `mathAgents v1.4.0` itself pins `researchteam v1.4.2` (`a55767b13c70`) and `agentteams v1.4.5` (`5c2d1ac7e18b`).
