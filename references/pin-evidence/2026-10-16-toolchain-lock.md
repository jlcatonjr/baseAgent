# toolchain.lock pin evidence (2026-10-16)

Each pin is the peeled commit of a release-key-signed tag, verified with repository config neutralised (shared release
policy draft 6, s2-s3). The S-10 exemption (s10-exemption-release-key-signed-tags) requires the full fingerprint
SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM, not a Good signature alone. Command, run by the orchestrator:

```
git -C <repo> -c core.hooksPath=/dev/null -c core.fsmonitor=false -c gpg.format=ssh -c gpg.ssh.program=/usr/bin/ssh-keygen \
    -c gpg.ssh.allowedSignersFile=$HOME/.config/agentteams/allowed_signers tag -v <tag>   # stderr shown
```


## researchteam v1.0.0-rc.1

```
Good "git" signature for jlcatonjr@gmail.com with RSA key SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM
tag object: db7b017ca906ec115b17fe7933b7e8abd461eb2f
peeled:     ed57c334a63f056fa6bff77661c2b6219a47bf03
```

## agentteams v1.0.0-rc.12

```
Good "git" signature for jlcatonjr@gmail.com with RSA key SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM
tag object: 8bc1cd175567ca8db888cba2048d766c883ab541
peeled:     69fe9447ae80bed6652586323d81672a1a8a8757
```
