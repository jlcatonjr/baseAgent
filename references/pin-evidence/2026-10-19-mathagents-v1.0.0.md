# mathAgents v1.0.0 pin evidence (2026-10-19)

The `proofs` extra in pyproject.toml pins the peeled commit of mathAgents' release-key-signed tag v1.0.0, verified
with repository config neutralised (shared release policy, s2-s3, s6 2b). The S-10 exemption
(s10-exemption-release-key-signed-tags) requires the full fingerprint SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM,
not a Good signature alone. Command, run by the orchestrator in clones made from the local repositories via file://:

```
git -C <repo> -c core.hooksPath=/dev/null -c core.fsmonitor=false -c gpg.format=ssh -c gpg.ssh.program=/usr/bin/ssh-keygen \
    -c gpg.ssh.allowedSignersFile=$HOME/.config/agentteams/allowed_signers tag -v <tag>   # stderr shown
```

Each clone was then checked out detached at the peeled commit, clean, and installed from it non-editable
(`--no-build-isolation --no-deps git+file://<clone>@<peeled>`). The two toolchain tags were re-verified alongside it.
mathAgents v1.0.0's own `toolchain.lock` pins the same pair as baseAgent's (researchteam v1.0.0 at a21e7db7 and agentteams
v1.0.0 at cc5b8c9e, both with `.tag=v1.0.0`): the four pin lines are identical and only the explanatory comments differ,
so baseAgent's `toolchain.lock` (baseagent-bd's, from the Phase T sync) is unchanged.

## mathAgents v1.0.0

```
Good "git" signature for jlcatonjr@gmail.com with RSA key SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM
tag object: 6c3bf510a2f4fbd7edb90e9485a6af87207c24c7
peeled:     04b5ec86eb3c520d5b182c443d9b18bcc1710960
```

## agentteams v1.0.0

```
Good "git" signature for jlcatonjr@gmail.com with RSA key SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM
tag object: 5b0ac7746dc49106f074d1cc1e24d2aa8f506773
peeled:     cc5b8c9ec4efdcb479939e0c1246a0ac11913259
```

## researchteam v1.0.0

```
Good "git" signature for jlcatonjr@gmail.com with RSA key SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM
tag object: 1c04237087a6f24872c852b3b19d72e8cc90d8c4
peeled:     a21e7db7d632664253d4796444ee8b57069c05b2
```
