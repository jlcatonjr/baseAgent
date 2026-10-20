# Pin evidence (2026-10-19, baseAgent 1.0.1)

Verified with repository config neutralised against ~/.config/agentteams/allowed_signers and the full release-key
fingerprint SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM (also inside the render install clone by
tmp/by-week/2026-W42/repin-render.sh). researchteam v1.0.2 contains v1.0.1 and pins agentteams v1.0.0 (cc5b8c9e),
unchanged in baseAgent's lock; researchteam declares no dependencies, so S-10 carries for the package. Its #100
bootstrap installs agentteams[signing] (cryptography, cffi, pycparser under S-10 pins): running the bootstrap is an
install with its own @security clearance. baseAgent v0.2.3 is the base of the 1.0.1 pre-tag diff and contains the
cherry-picked fix d6c0075.

## researchteam v1.0.2

```
Good "git" signature for jlcatonjr@gmail.com with RSA key SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM
tag object: 5e5aeca593d568b2f57b6ce63283961069afa643
peeled:     10a36758d7fcbb3ccc4c8a8cf1e822c375591f7e
```

## baseAgent v0.2.3 (pre-tag diff base)

```
Good "git" signature for jlcatonjr@gmail.com with RSA key SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM
tag object: 0eff926f76652a789b15a0b80f080e8067101693
peeled:     3b4306df15293c85344c0e0b022741018a280a50
```
