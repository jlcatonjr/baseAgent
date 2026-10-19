# Working with baseAgent: branches, releases and contributions

**For:** collaborators: Kevin Vallier (`@selfreferencing`), John Schuler (`@jsschuler`) and anyone else contributing.
The binding rules are in [`docs/release-policy.md`](release-policy.md); this guide explains how to work within them. agentteams, researchteam, mathAgents
and baseAgent all follow the same model, so what you learn here applies to all four.

## The model in brief

- **`main`** is where development happens. Every change, fixes included, lands there first, through a pull request.
- **`release/1.0`** is the stable 1.0 line, and it is what users install. It changes only when Jim copies in a fix
  that is already on `main` (a *backport*).
- **Releases are tags on `release/1.0`.** Each published version (`v1.0.0`, `v1.0.1`, …) is a tag that Jim signs.
  After each tag, `release/1.0` is merged back into `main`.
- **The next minor version gets its own branch.** `release/1.1` will be cut from `main` at its first release
  candidate.

## Branches and tags

| Ref | What it is | Who changes it |
|---|---|---|
| `main` | Development, the next minor version | Anyone, through a pull request |
| `release/1.0` | The stable 1.0 line, where users install from | Jim only, by backport |
| `vX.Y.Z`, `vX.Y.Z-rc.N` | One exact release, signed by Jim, never moved | Jim only |
| Your work branch (`feat/…`, `fix/…`, `docs/…`, `chore/…`) | One change, deleted after merge | Its author |

`release/1.0` carries `1.0.0`. The `v1.0.0` tag is signed by Jim; if it isn't on GitHub yet, it is about to be. After the tag, `release/1.0` is merged into `main`, and `main` moves to `1.1.0.dev0`. Until that merge lands, `main` still reads `1.0.0rc1`.

**Older lines:** `release/0.1` (Experiment 1's 0.1 record) and `release/0.2` (the 0.2 line, whose head is `v0.2.2`). Both take fixes only when someone asks for one. Which v0.2.x wheel Experiment 1 runs is set by its own pin, not by this branch (`STABILITY.md`). These old branches are pull-request heads, not lines: `release/0.2.0-prep`, `release/0.2.0-date`, `release/0.2.2-gemma4` (the same commit as `release/0.2`) and `release/1.0.0-prep`. Don't base work on them. Jim will archive them.

The name `release/<X.Y>` is reserved for maintained lines. Never create a `release/*` branch, locally or on GitHub.

## Using baseAgent

```bash
# The stable 1.0 line (needs an SSH key with read access to this private repository):
pip install "baseagent @ git+ssh://git@github.com/jlcatonjr/baseAgent.git@release/1.0"
# One exact, signed release (once v1.0.0 is on GitHub):
pip install "baseagent @ git+ssh://git@github.com/jlcatonjr/baseAgent.git@v1.0.0"
# Either form takes the mathAgents proof tooling as an extra: "baseagent[proofs] @ git+ssh://..."
```

The branch install is the 1.0 line as it stands. Between releases it can include reviewed fixes that are queued for the next patch release but not yet signed, while still reporting the last release's version number. When you need exactly what was released and signed, for a paper, an experiment or a pin, use the tag. To update a branch install, run the first command again with `--force-reinstall --no-deps`. The `[proofs]` extra installs mathAgents, a private repository, so it needs read access to mathAgents.

**Don't create a local `release/1.0` branch in the clone you develop in.** You have write access and nothing on GitHub blocks a push, so a habitual `git push` from that branch would change the release line. To read the release code, use `git switch --detach origin/release/1.0`. To keep a stable copy beside your work, use `git worktree add --detach ../baseAgent-1.0 origin/release/1.0`.

**Experiment 1 doesn't follow releases.** Its runs use a v0.2.x wheel pinned by SHA-256 ([`operator/install-0.2.md`](operator/install-0.2.md)). That pin changes only through the T5-1 amendment process, never through a release.

**For development,** clone the repository with `git clone git@github.com:jlcatonjr/baseAgent.git`, stay on `main`, and install it with `pip install -e .`.

**Pins between repositories** (`toolchain.lock`, pinned extras) always name the commit of a verified signed tag, never
a branch.

## Contributing a change

baseAgent is private. Kevin (`selfreferencing`) and John (`jsschuler`) both have write access.

1. **Start from an up-to-date `main`:** `git switch main && git pull --ff-only`.
2. **Branch:** `git switch -c fix/<short-topic>`. Use `feat/`, `fix/`, `docs/` or `chore/`. Keep one change per
   branch. Always branch from `main`, never from `release/*`.
3. **Commit and push your branch** with `git push -u origin fix/<short-topic>`, **then open a pull request against
   `main`.** If GitHub ever proposes `release/1.0` as the base, change it to `main`.
4. **CI.** `tests.yml` runs on every pull request to `main` and must pass. `conformance.yml` runs when a pull request touches the paths it watches, and must pass when it runs. `lean-gates.yml` is advisory, as agreed with Kevin on 5 October: it reports but doesn't block. If CI is down rather than failing, don't merge: ask Jim.
5. **Merge.** You may merge your own pull request into `main` once `tests.yml`, and `conformance.yml` if it ran, are green.
6. **Delete your branch after it merges.**

## Getting a fix into a release

1. **Land the fix on `main` first,** as above.
2. **Ask for a backport.** On the merged pull request, add the label `needs-backport-1.0`. If you can't add labels,
   leave a comment instead: "please backport to 1.0". Either way, say why. Only these qualify:
   - security fixes;
   - correctness fixes;
   - documentation fixes.

   New features wait for the next minor release.
3. **Jim does the rest.** He copies the fix to `release/1.0` in his own pull request, labelled `backport-1.0`, using
   `git cherry-pick -x` and never a squash. When he releases, he signs `v1.0.N`.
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

Nothing enforces the rules yet. GitHub offers branch protection and rulesets on private repositories only with a paid plan, so the rules in this guide work on trust. In practice nothing stops a push to `release/1.0` or a deleted tag, so please follow them exactly. Jim plans to make the repository public within one or two months. At that point he will apply the agentteams rulesets, and GitHub will enforce the rules.

## How a release happens

You only need this for context:

1. **Fixes accumulate.** They land on `main`, and the ones requested for backport are copied to `release/1.0`.
2. **Jim releases.** He bumps the version on `release/1.0` in a pull request, signs `vX.Y.Z` from his own terminal, publishes the GitHub release, and merges `release/1.0` forward into `main`.
3. **Repositories release in order:** agentteams → researchteam → mathAgents → baseAgent. Each one moves its pins only
   after verifying the upstream tag's signature.
4. **Next minor.** When `1.1` reaches its first release candidate, Jim cuts `release/1.1` from `main`. From then on,
   `release/1.0` takes fixes only on request, and the install instructions move to `release/1.1`.

## Verifying a release (optional)

Each tag is SSH-signed with Jim's release key. Its fingerprint begins `SHA256:IPdnLwlF`; the full fingerprint and the
`allowed_signers` line are in agentteams `SECURITY.md`, under "Release signers". Read them on GitHub, not from a
copy inside the repository you are checking, or confirm the fingerprint with Jim.

1. On your own machine, add that line to your own `~/.config/agentteams/allowed_signers`. (Agents never write this
   file; it's yours.)
2. Run this from a clone of the repository:

   ```bash
   git -c gpg.format=ssh -c gpg.ssh.program=/usr/bin/ssh-keygen \
       -c gpg.ssh.allowedSignersFile=$HOME/.config/agentteams/allowed_signers \
       -c gpg.program=/usr/bin/gpg -c core.fsmonitor=false -c core.hooksPath=/dev/null \
       tag -v v1.0.0
   ```

3. Check that the output shows the full fingerprint from `SECURITY.md`, not just "Good signature".

## Notes for baseAgent

- **Pins.** `toolchain.lock` pins agentteams and researchteam, and the `proofs` extra pins mathAgents, each to the commit of a verified signed tag. Only Jim moves them.
- **Autosync is paused** (D49). The workflow is disabled until researchteam v1.0.1.

## Questions

Open an issue, or ask Jim directly.
