# toolchain.lock pin evidence (2026-10-19, Phase T)

Each pin is the peeled commit of a release-key-signed tag, verified with repository config neutralised (shared release
policy draft 9, s2-s3). The S-10 exemption (s10-exemption-release-key-signed-tags) requires the full fingerprint
SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM. Command, run by the orchestrator:

```
git -C <repo> -c core.hooksPath=/dev/null -c core.fsmonitor=false -c gpg.format=ssh -c gpg.ssh.program=/usr/bin/ssh-keygen \
    -c gpg.ssh.allowedSignersFile=$HOME/.config/agentteams/allowed_signers tag -v <tag>   # stderr shown
```

The same verification ran again inside the --no-hardlinks clones used for the render install
(tmp/by-week/2026-W42/repin-render.sh). researchteam v1.0.0 pins agentteams v1.0.0 itself, and mathAgents v1.0.0 pins
both. agentteams v1.0.0's pyproject differs from rc.14 only in the version line, and researchteam declares no
dependencies, so the S-10 vetting of tmp/operator/signing-requirements.txt carries over. The mathAgents v1.0.0 pin
(`proofs` extra) has its own evidence, written with that pin move.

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
