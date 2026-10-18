# mathAgents v1.0.0-rc.1 pin evidence (2026-10-18)

The `proofs` extra in pyproject.toml pins the peeled commit of mathAgents' release-key-signed tag v1.0.0-rc.1, verified
with repository config neutralised (shared release policy draft 7, s2-s3, s6 2b). The S-10 exemption
(s10-exemption-release-key-signed-tags) requires the full fingerprint SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM,
not a Good signature alone. Command, run by the orchestrator in clones made from the local repositories via file://:

```
git -C <repo> -c core.hooksPath=/dev/null -c core.fsmonitor=false -c gpg.format=ssh -c gpg.ssh.program=/usr/bin/ssh-keygen \
    -c gpg.ssh.allowedSignersFile=$HOME/.config/agentteams/allowed_signers tag -v <tag>   # stderr shown
```

Each clone was then checked out detached at the peeled commit, clean, and installed from it non-editable
(`--no-build-isolation --no-deps git+file://<clone>@<peeled>`; researchteam was verified, not installed). The two
toolchain tags were re-verified alongside it: mathAgents rc.1's own `toolchain.lock` names researchteam v1.0.0-rc.3
(3358b6c2) and agentteams v1.0.0-rc.14 (c22aca0e), the pair baseAgent's `toolchain.lock` already release-locks
(2026-10-17-toolchain-lock.md), so that file is unchanged.

## mathAgents v1.0.0-rc.1

```
Good "git" signature for jlcatonjr@gmail.com with RSA key SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM
tag object: 40b3cf99bd5bc48926990c5634a8f37f8e2c2ed1
peeled:     e370a0372e589a48dd60945defb1698507ace9c9
```

## agentteams v1.0.0-rc.14

```
Good "git" signature for jlcatonjr@gmail.com with RSA key SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM
tag object: 3a3e423eda6e00a29b216e3047909167284daaba
peeled:     c22aca0e507885d1e062a736af7fda80003d3151
```

## researchteam v1.0.0-rc.3

```
Good "git" signature for jlcatonjr@gmail.com with RSA key SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM
tag object: fc292b50325093dc923c262a93f9cf6ef3bfaea8
peeled:     3358b6c22711d326809266a83a90c21c7c53164e
```
