# mathAgents v1.1.0 pin evidence (2026-11-10)

The `proofs` extra in pyproject.toml pins the peeled commit of mathAgents' release-key-signed tag v1.1.0. The tag is
on the public github.com/jlcatonjr/mathAgents, a fresh-history repository; the old private one is now
jlcatonjr/mathAgents-private. The S-10 exemption (D54, s10-exemption-release-key-signed-tags) requires the full
fingerprint SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM, not a Good signature alone.

## Method

This departs from the v1.0.0 method, which used file:// clones of local checkouts. Here the tag is fetched from the
public HTTPS URL that the pin uses, with no credentials:

```
GIT_TERMINAL_PROMPT=0 git -c credential.helper= ls-remote https://github.com/jlcatonjr/mathAgents.git 'refs/tags/v1.1.0*'
GIT_TERMINAL_PROMPT=0 git -c credential.helper= -c core.hooksPath=/dev/null clone --no-checkout https://github.com/jlcatonjr/mathAgents.git <dir>
git -C <dir> -c core.hooksPath=/dev/null -c core.fsmonitor=false -c gpg.format=ssh -c gpg.ssh.program=/usr/bin/ssh-keygen \
    -c gpg.ssh.allowedSignersFile=$HOME/.config/agentteams/allowed_signers tag -v v1.1.0   # stderr shown
```

The anonymous `ls-remote` and `clone` both exited 0, so the repository is public.

## mathAgents v1.1.0

```
c3f52b39debaadb9b01895f7261ed1a9b39a16e3	refs/tags/v1.1.0
274bceaa31b6cc483e925eab8e78ec85455c7dfd	refs/tags/v1.1.0^{}

Good "git" signature for jlcatonjr@gmail.com with RSA key SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM
object 274bceaa31b6cc483e925eab8e78ec85455c7dfd
type commit
tag v1.1.0
tagger jlcatonjr <12754578+jlcatonjr@users.noreply.github.com> 1794365952 -0500
mathagents 1.1.0

tag object: c3f52b39debaadb9b01895f7261ed1a9b39a16e3
peeled:     274bceaa31b6cc483e925eab8e78ec85455c7dfd   (Merge pull request #2 from jlcatonjr/chore/release-1.1.0)
```

The peeled commit's `pyproject.toml` says `version = "1.1.0"`. Its only runtime dependency is `jsonschema>=4.18,<5`.

**Cross-checks.** mathagents-ab, the releasing session, sent the same tag object, peeled commit and fingerprint.
baseagent-a4 verified the tag independently from a bare clone with global and system config off, using
`git verify-tag`, and got the same three values. Both are only checks: the record above is this session's own run.

## Install check

A fresh virtual environment installed both packages anonymously over HTTPS:
- `mathagents @ git+https://github.com/jlcatonjr/mathAgents.git@274bceaa…` (non-editable, `--no-deps`);
- agentteams v1.1.0 at the `toolchain.lock` commit `9b16fb54`.

Its dependencies were pinned to the versions already vetted in the shared `.venv`: `jsonschema` 4.26.0,
`jsonschema-specifications` 2025.9.1, `referencing` 0.37.0, `rpds-py` 2026.6.3 and `attrs` 26.1.0. The build tools
were pinned to setuptools 84.0.0, wheel 0.48.0 and packaging 26.3.

Results:
- `scripts/lib/agentteams_provenance.py`, re-copied from v1.1.0: exit 0, "matches toolchain.lock (agentteams
  9b16fb544c03)".
- `mathagents sync`: 28 written, 0 conflicts. Those are the nine agents on Copilot, Claude and Goose, plus the new
  vendored `docs/charter/decisions-summary.md`. Nothing was written to `.codex/`. No tool grant in any agent's front
  matter changed, and no `mcpServers` key was added (D68).
- `mathagents doctor`: PASS (surfaces claude and goose; Lean pin v4.34.1 verified).

## Toolchain

| | baseAgent `toolchain.lock` (main) | mathAgents v1.1.0 `toolchain.lock` |
|---|---|---|
| agentteams | v1.1.0 `9b16fb544c03aad636d3839c37873624f6efbd37` | v1.1.0 `9b16fb544c03aad636d3839c37873624f6efbd37` |
| researchteam | v1.1.1 `8f4dfd512a956267c11465bfbbbe1b0529fd2e31` | v1.1.0 `938dd66317c5bad1fbda9738a3909b202474b082` |

The agentteams pins are identical. researchteam differs by a patch release (v1.1.1, the stable-lock rc fix, #326).
`mathagents doctor` accepts it. baseAgent's `toolchain.lock` is unchanged.

## Vulnerability search (@security condition 1, 2026-11-11)

OSV (`api.osv.dev/v1/querybatch`; MAL-* entries are included in OSV results) and GitHub advisories
(`GET /advisories`, `ecosystem=pip`, `type=reviewed` and `type=malware`) returned no entries for any of these:

| Package | Version | OSV | GHSA reviewed | GHSA malware |
|---|---|---|---|---|
| jsonschema | 4.26.0 | none | 0 | 0 |
| jsonschema-specifications | 2025.9.1 | none | 0 | 0 |
| referencing | 0.37.0 | none | 0 | 0 |
| rpds-py | 2026.6.3 | none | 0 | 0 |
| attrs | 26.1.0 | none | 0 | 0 |
| mathagents (PyPI name) | 1.1.0 | none | 0 | 0 |
| mathAgents commit | 274bceaa | none | | |

baseAgent installs mathagents from the Git commit, not from PyPI; its classifiers include `Private :: Do Not Upload`.
The PyPI-name rows only show that no advisory exists under that name. The commit query covers the source itself.

**Latest stable (condition 2).** `ls-remote --tags` on the public repository lists one tag, `v1.1.0`, so it is the
latest stable release.
