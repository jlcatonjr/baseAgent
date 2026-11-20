# Working with baseAgent: branches, releases and contributions

**For:** collaborators: Kevin Vallier (`@selfreferencing`), John Schuler (`@jsschuler`) and anyone else contributing.
The binding rules are in [`docs/release-policy.md`](https://github.com/jlcatonjr/baseAgent/blob/main/docs/release-policy.md); this guide explains how to work within them. agentteams, researchteam, mathAgents
and baseAgent all follow the same model, so what you learn here applies to all four.

## The model in brief

- **`main`** is where development happens. Every change, fixes included, lands there first, through a pull request.
- **Releases are signed tags,** `v1.2.0`, `v1.2.1`, …, and they are what users install and pin.
- **`release/1.2`** collects the reviewed fixes for the next patch release. It changes only when Jim copies in a fix
  that is already on `main` (a *backport*). Between tags its commits are unsigned, so it is not for installing or
  pinning.
- **Each tag is cut on `release/1.2`** and signed by Jim. After each tag, `release/1.2` is merged back into `main`.
- **The next minor version gets its own branch,** cut from `main` at its first release.

## Branches and tags

| Ref | What it is | Who changes it |
|---|---|---|
| `main` | Development, the next minor version | Anyone, through a pull request |
| `release/1.2` | Reviewed fixes queued for the next patch release; unsigned between tags; not for pinning | Jim only, by backport |
| `release/1.1` | The 1.1 line (`v1.1.N`); fixes only on request | Jim only, by backport |
| `release/1.0` | The 1.0 line (`v1.0.N`); fixes only on request | Jim only, by backport |
| `vX.Y.Z`, `vX.Y.Z-rc.N` | One exact release, signed by Jim, never moved; what you install and pin | Jim only |
| Your work branch (`feat/…`, `fix/…`, `docs/…`, `chore/…`) | One change, deleted after merge | Its author |

`release/1.2` was cut from `main` at `59c63f19` on 20 November 2026. It carries `1.2.0`, tagged `v1.2.0` and signed by Jim on 20 November 2026, after the pre-release `v1.2.0-rc.1`. `release/1.1` carries `1.1.0` (`v1.1.0`, 11 November 2026), and `release/1.0` carries `1.0.1` (`v1.0.1`).

**Older lines:** `release/0.1` (Experiment 1's 0.1 record) and `release/0.2` (the 0.2 line, whose head is `v0.2.9`). Both take fixes only when someone asks for one. Which v0.2.x wheel Experiment 1 runs is set by its own pin, not by this branch (`STABILITY.md`). These old branches are pull-request heads, not lines: `release/0.2.0-prep`, `release/0.2.0-date`, `release/0.2.2-gemma4` (the same commit as `release/0.2`) and `release/1.0.0-prep`. Don't base work on them. Jim will archive them.

The name `release/<X.Y>` is reserved for maintained lines. Never create a `release/*` branch, locally or on GitHub.

## Using baseAgent

Install a signed release tag: `v1.2.0`, and later `v1.2.N`.

```bash
pip install "baseagent @ git+ssh://git@github.com/jlcatonjr/baseAgent.git@v1.2.0"
```

**Verified install,** for a governed team, an experiment or a paper. Clone the tag into a directory of its own, check its signature with repository config neutralised, then install from that checkout:

```bash
git clone --branch v1.2.0 git@github.com:jlcatonjr/baseAgent.git baseAgent-v1.2.0
cd baseAgent-v1.2.0
git -c gpg.format=ssh -c gpg.ssh.program=/usr/bin/ssh-keygen \
    -c gpg.ssh.allowedSignersFile=$HOME/.config/agentteams/allowed_signers \
    -c gpg.program=/usr/bin/gpg -c core.fsmonitor=false -c core.hooksPath=/dev/null \
    tag -v v1.2.0 && pip install .
```

The `&&` stops the install if the signature check fails. The output must also show the release key's full fingerprint, which begins `SHA256:IPdnLwlF`, not just "Good signature"; if it doesn't, stop and uninstall. "Verifying a release" below explains how to set up `allowed_signers` once. For a patch release, repeat this with the new tag in a new directory.

Both forms need an SSH key with read access to this private repository. For the mathAgents proof tooling, install the `[proofs]` extra (`"baseagent[proofs] @ ..."`, or `pip install ".[proofs]"` in the checkout). mathAgents is public since v1.1.0, so the extra needs no extra access: it installs from `git+https://github.com/jlcatonjr/mathAgents.git`, pinned to the v1.2.0 commit `bf4716cf`.

**Don't create a local `release/*` branch in the clone you develop in.** You have write access and nothing on GitHub blocks a push, so a habitual `git push` from that branch would change the release line. To read the release code, use `git switch --detach origin/release/1.2`.

**Experiment 1 doesn't follow releases.** Its runs use a v0.2.x wheel pinned by SHA-256 ([`operator/install-0.2.md`](https://github.com/jlcatonjr/baseAgent/blob/main/docs/operator/install-0.2.md)). That pin changes only through the T5-1 amendment process, never through a release.

**`release/1.2` is not an install source.** It holds reviewed fixes queued for the next patch release. Those commits are unsigned between tags, so don't install from the branch or pin it.

**For development,** clone the repository with `git clone git@github.com:jlcatonjr/baseAgent.git`, stay on `main`, and install it with `pip install -e .`.

**Pins between repositories** (`toolchain.lock`, pinned extras) always name the commit of a verified signed tag, never
a branch.

## Contributing a change

baseAgent is private. Kevin (`selfreferencing`) and John (`jsschuler`) both have write access.

1. **Start from an up-to-date `main`:** `git switch main && git pull --ff-only`.
2. **Branch:** `git switch -c fix/<short-topic>`. Use `feat/`, `fix/`, `docs/` or `chore/`. Keep one change per
   branch. Always branch from `main`, never from `release/*`.
3. **Commit and push your branch** with `git push -u origin fix/<short-topic>`, **then open a pull request against
   `main`.** If GitHub ever proposes a `release/*` branch as the base, change it to `main`.
4. **CI.** `tests.yml` runs on every pull request to `main` and must pass. `conformance.yml` runs when a pull request touches the paths it watches, and must pass when it runs. `lean-gates.yml` is advisory, as agreed with Kevin on 5 October: it reports but doesn't block. If CI is down rather than failing, don't merge: ask Jim.
5. **Merge.** You may merge your own pull request into `main` once `tests.yml`, and `conformance.yml` if it ran, are green.
6. **Delete your branch after it merges.**

## Getting a fix into a release

1. **Land the fix on `main` first,** as above.
2. **Ask for a backport.** On the merged pull request, add the label `needs-backport-1.2`. If you can't add labels,
   leave a comment instead: "please backport to 1.2". Either way, say why. Only these qualify:
   - security fixes;
   - correctness fixes;
   - documentation fixes.

   New features wait for the next minor release.
3. **Jim does the rest.** He copies the fix to `release/1.2` in his own pull request, labelled `backport-1.2`, using
   `git cherry-pick -x` and never a squash. When he releases, he signs `v1.2.N`. (`release/1.1` and `release/1.0` take fixes only on request.)
4. **Urgent?** Say so in the pull request and message Jim.

## What only Jim does

- Pushing or merging to any `release/*` branch.
- Creating a `release/*` branch.
- Creating, moving or deleting tags.
- Signing a release.
- Moving a cross-repository pin.
- Signed decision rows and the security-decision logs.
- Re-enabling autosync.

If you work through this repository's agent team (Claude, Copilot, Codex or Goose), the agents will stop and ask
before any of these actions. In your own session, they are asking *you*: answer no, and contact Jim.

## Please don't

- Commit straight to `main` or `release/*`. Use a branch and a pull request.
- Force-push `main` or `release/*`, or delete or move a tag. A defect is fixed forward, in a new patch release.
- Put a branch name into `toolchain.lock` or a pinned extra.

## Enforcement

Nothing enforces the rules yet. GitHub offers branch protection and rulesets on private repositories only with a paid plan, so the rules in this guide work on trust. In practice nothing stops a push to a `release/*` branch or a deleted tag, so please follow them exactly. Jim plans to make the repository public within one or two months. At that point he will apply the agentteams rulesets, and GitHub will enforce the rules.

## How a release happens

You only need this for context:

1. **Fixes accumulate.** They land on `main`, and the ones requested for backport are copied to `release/1.2`.
2. **Jim releases.** He bumps the version on `release/1.2` in a pull request, signs `vX.Y.Z` from his own terminal, publishes the GitHub release, and merges `release/1.2` forward into `main`.
3. **Repositories release in order:** agentteams → researchteam → mathAgents → baseAgent. Each one moves its pins only
   after verifying the upstream tag's signature.
4. **Next minor.** For the next minor version's first release, Jim cuts its `release/X.Y` from `main`. From then on,
   `release/1.2` takes fixes only on request, and installs move to the new tags. (`release/1.2` was cut this way for
   `v1.2.0`, and `release/1.1` at `v1.1.0`.)

## Verifying a release

Each tag is SSH-signed with Jim's release key. Its fingerprint begins `SHA256:IPdnLwlF`; the full fingerprint and the
`allowed_signers` line are in agentteams `SECURITY.md`, under "Release signers". Read them on GitHub, not from a
copy inside the repository you are checking, or confirm the fingerprint with Jim.

1. On your own machine, add that line to your own `~/.config/agentteams/allowed_signers`. (Agents never write this
   file; it's yours.)
2. Run this from a checkout of the tag (the verified install above does this for you):

   ```bash
   git -c gpg.format=ssh -c gpg.ssh.program=/usr/bin/ssh-keygen \
       -c gpg.ssh.allowedSignersFile=$HOME/.config/agentteams/allowed_signers \
       -c gpg.program=/usr/bin/gpg -c core.fsmonitor=false -c core.hooksPath=/dev/null \
       tag -v v1.2.0
   ```

3. Check that the output shows the full fingerprint from `SECURITY.md`, not just "Good signature".

## Notes for baseAgent

- **Pins.** `toolchain.lock` pins agentteams and researchteam, and the `proofs` extra pins mathAgents, each to the commit of a verified signed tag. Only Jim moves them.
- **Autosync is on.** Jim re-enabled it on 10 November 2026 under researchteam v1.1.1, whose gate offers a stable lock only final releases; its first run (42735899937) was a no-op. An autosync pull request is still merged only after its checks pass on its exact head.

## Questions

Open an issue, or ask Jim directly.
