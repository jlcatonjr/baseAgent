# toolchain.lock pin evidence (2026-10-17)

Each pin is the peeled commit of a release-key-signed tag, verified with repository config neutralised (shared release
policy draft 7, s2-s3, s6 2b). The S-10 exemption (s10-exemption-release-key-signed-tags) requires the full fingerprint
SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM, not a Good signature alone. Command, run by the orchestrator:

```
git -C <repo> -c core.hooksPath=/dev/null -c core.fsmonitor=false -c gpg.format=ssh -c gpg.ssh.program=/usr/bin/ssh-keygen \
    -c gpg.ssh.allowedSignersFile=$HOME/.config/agentteams/allowed_signers tag -v <tag>   # stderr shown
```

The same verification was repeated inside the --no-hardlinks clones used for the render install, and each clone was
checked out detached at the peeled commit. researchteam v1.0.0-rc.3 pins agentteams v1.0.0-rc.14 itself (its
`toolchain.lock` and both extras), so the pair is the shipping combination. agentteams rc.12..rc.14 changes only the
version line of pyproject.toml, so the S-10 vetting of `tmp/operator/signing-requirements.txt` carries over.

## researchteam v1.0.0-rc.3

```
Good "git" signature for jlcatonjr@gmail.com with RSA key SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM
tag object: fc292b50325093dc923c262a93f9cf6ef3bfaea8
peeled:     3358b6c22711d326809266a83a90c21c7c53164e
```

## agentteams v1.0.0-rc.14

```
Good "git" signature for jlcatonjr@gmail.com with RSA key SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM
tag object: 3a3e423eda6e00a29b216e3047909167284daaba
peeled:     c22aca0e507885d1e062a736af7fda80003d3151
```
