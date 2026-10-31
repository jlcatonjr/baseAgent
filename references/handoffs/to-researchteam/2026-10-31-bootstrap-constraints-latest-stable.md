# Handoff → researchteam: bootstrap signing constraints sit below the latest stable releases

**From:** baseAgent (operator Jim; prepared by session baseagent-f3) · **Date:** 2026-10-31 · **Toolchain:** researchteam
`v1.0.2` (`10a36758`), agentteams `v1.0.4` (`f43a8bc3`)
**To:** researchteam maintainers, who own the managed `scripts/bootstrap_toolchain.sh` (layer 2) and the upstream
`docs/release/constraints-2026-10-16.txt` it mirrors.
**Status:** a request with evidence. baseAgent doesn't edit the managed script (cross-repository rule, 2026-10-07).

## 1. What baseAgent sees

`SIGNING_CONSTRAINTS` pins the `agentteams[signing]` chain to versions vetted on 2026-10-16:

| Package | Pinned (upload date) | Latest stable past the 14-day cooldown (2026-10-31) | OSV, pinned version |
|---|---|---|---|
| cryptography | 50.0.0 (2026-07-31) | 50.0.2 (2026-09-30) | none |
| cffi | 2.1.1 (2026-08-03) | 2.1.1 | none |
| pycparser | 3.0 (2026-01-21) | 3.11 (2026-10-09) | none |

Under Rule S-10 as restored by the 2026-10-29 operator ruling (agentteams `1ec3a632`: 14-day cooldown, latest stable
only, scan-detected remediation carve-out), holding below the latest stable release needs a recorded `@security`
clearance that names the reason.

## 2. What baseAgent did

On 2026-10-31 baseAgent ran the managed script unedited, with `PIP_UPLOADED_PRIOR_TO=2026-10-17T16:00:00Z`, under
`@security` clearance S2. The hold was cleared because the constraints are managed upstream, and this handoff is
the follow-up. `.venv` now matches `toolchain.lock`.

## 3. Request

Re-vet the signing chain under the current S-10 rule. Where the latest stable releases are clean, move
`SIGNING_CONSTRAINTS` and the upstream constraints file to them: cryptography 50.0.2 and pycparser 3.11 as of
2026-10-31. Ship the change in the next researchteam release on the v1.0 line.
