# Release policy (coordinated v1.0.0; v1.1.0 with the 1.1.0 toolchain; v1.2.0 with the 1.2 toolchain)

baseAgent follows the shared release policy of agentteams, researchteam, mathAgents and baseAgent (agentteams
`tmp/by-week/2026-W42/v1.0.0-shared-release-policy.md`, draft 8, 2026-10-17). This file restates it for baseAgent
and adds baseAgent's own rules; an addition may tighten the shared policy, never weaken it. Wherever this file is
silent, the shared policy governs. Decisions: D51-D53, D63, D73
(`Projects/AgenticCapital/integration/baseagent-integration-plan-2026-10-12/data/decisions.json`).

How collaborators work within this policy (branches, installs, contributions, backports): [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Versions and branches
- Semantic versioning. The 1.x line supports agentteams 1.x. 1.1.0 (tagged `v1.1.0` on 11 November 2026, peeled `28a09815`) is numbered so that baseAgent's
  number matches the agentteams, researchteam and mathAgents v1.1.0 releases it pins (Jim, 9 November 2026). This
  replaces the 2.0.0 label of 6 November (D-4); no 2.0.0 was ever tagged. The PEP 440 version in
  `baseagent/_version.py` maps to the tag: `1.0.0rc1` is `v1.0.0-rc.1`, `1.1.0` is `v1.1.0`.
- `main` is the trunk. A line's release branch is cut at its first release and takes backports only (a cherry-pick PR
  of a fix already merged to `main`). `release/1.2` was cut from `main` at `59c63f19` for `v1.2.0`, and patch releases `v1.2.N`
  are tagged on it. After `v1.2.0`, `main` is `1.3.0.dev0` (Jim, 20 November 2026). The next release is one `v1.3.0`, last in the
  1.3.0 chain (agentteams, researchteam, mathAgents, then baseAgent): it pins their 1.3.0 releases and carries both the
  WASM work and the Experiment 2 battery's confirmatory code (Jim, 21 November 2026, OD1 "One 1.3.0 with both"; it
  supersedes P13's earlier "v1.3.0 whatever agentteams' version", 20 November). There is no 1.2.x feature release: `1.2.x` takes
  fixes only (`STABILITY.md`). `release/1.1` (`v1.1.N`) and `release/1.0` (`v1.0.N`) take fixes on request.
- **1.2.0 (tagged `v1.2.0` on 20 November 2026, peeled `34934736`, after `v1.2.0-rc.1`; planned 19 November).** It pins agentteams v1.2.1 and the researchteam and mathAgents 1.2.0
  finals. The pace is `v1.2.0-rc.1` on a new `release/1.2`, then CI, then the final, with no fleet soak. Every tag
  is signed by Jim, and every merge into `main` or `release/*` needs his live answer naming the PR and its head.
  The 1.x policy already covers the line, so no amendment is needed for the move itself. Each toolchain line move
  needs its own operator-signed row, though, signed **before** the move (C-5): `release-line-agentteams-1.2` and
  `release-line-researchteam-1.2` (`toolchain.lock`), and `release-line-mathagents-1.2` (the `proofs` extra in
  `pyproject.toml`). Each derives from `release-policy-1.0`; their specs are in
  `references/decision-specs/2026-11-19/`. Sibling ids are used because an id that extends another row's id
  becomes that row's newest decision at the gate. A signed `release-policy-1.2` is needed only if 1.2 relaxes
  something (see "Codex and AGENTS.md").
- 1.1.0 is the release after 1.0.1 and carries no breaking change. The breaks announced for 2.0 (facets by default,
  removal of the 0.1 import aliases) stay announced for 2.0 (`STABILITY.md`).
- Older lines take fixes only on request: `release/0.1` (Experiment 1's 0.1 record) and `release/0.2` (Experiment 1's
  final runs, pinned per configuration to v0.2.3 to v0.2.9; `Projects/AgenticCapital/experiment1/REPRODUCING-v1.0.md`).

## Tags
- Annotated and SSH-signed by the operator (`git tag -s`, `gpg.format=ssh`) with the agentteams release key
  (fingerprint in agentteams SECURITY.md, "Release signers", `SHA256:IPdnLwlF...`). Only the operator signs, from a
  plain terminal; no agent signs a tag.
- Tags are immutable: never moved or deleted; a defect is fixed forward (`v1.0.1`).
- Earlier baseAgent tags (`v0.1.0`, `v0.2.0`, `v0.2.1`) are annotated and unsigned; they stay as they are.

## Pins
- Every cross-repository pin (`toolchain.lock`, `.github/agents/references/build-log.json`, the `proofs` extra) is the
  peeled 40-hex commit of a verified signed tag, never a branch or an unverified tag. Each move gets an `@security`
  row naming the tag and the peeled SHA.
- Verification uses `~/.config/agentteams/allowed_signers` (outside every write root; changing it is operator-only)
  with repository config neutralised:
  `git -c core.hooksPath=/dev/null -c core.fsmonitor=false -c gpg.ssh.allowedSignersFile=$HOME/.config/agentteams/allowed_signers verify-tag <tag>`,
  and the key fingerprint is checked, not only "Good signature".
- baseAgent addition: Experiment 1's own pins (the wheel hash and commit in each `config/experiment1_vNN.json`) are
  not moved by any release; they change only through the T5-1 amendment process.

## Autosync
- **Re-enabled on 10 November 2026** under researchteam v1.1.1 (its first run, 42735899937, was a no-op). It was paused
  (D49) through the 1.0 cut and until researchteam v1.0.1 (shared-policy draft 9, operator ruling 2026-10-18).
  researchteam v1.1.1's gate offers a stable lock only final releases (the v1.1.0 gate had offered `v1.1.1-rc.1`,
  #324, closed unmerged). The managed gate follows verified tags on the release line (`v1.2.*` since the 1.2
  pin PR; it was `v1.1.*` before), never moves a
  release pin to `main`, and refuses to rewrite a release-locked lock. Its pull requests are merged only after the
  test workflow passes on their exact head (see "Operator-only actions").

## Codex and AGENTS.md (#210)
- Frozen for 1.0 (D63; shared policy s5, operator ruling 2026-10-16): baseAgent's roster includes adopted agents, which
  agentteams 1.0 cannot narrow on Codex, so the 1.x sync rendered Copilot, Claude and Goose only.
- **Unfrozen in 1.1.0** (D73, which named it 2.0.0; Jim, 6 November 2026; it partly supersedes D63, and Jim's Ed25519-signed row supersedes
  the #210 row). agentteams (v1.0.4 at D73, v1.1.0 from the 1.1.0 lock) renders the team natively under `write_policy: "orchestrator-only"` (D52): a role
  gate (`.agentteams/bin/codex-role-gate.py`, wired by `.codex/hooks.json`) limits every spawned agent, adopted ones
  included, to the read-only `agentteams_readfs` tools. It holds only through agentteams' launcher,
  `.codex/confined-run.example.sh`, which pins the hook files' digests and runs Codex with the bypass flags inside the
  OS sandbox (D60, signed with D73). A direct `codex` start is unsupported. Operator guide and the confinement test:
  `docs/operator/codex-confined-launch.md`.
- Deferred to 1.2.0, and not yet decided for it (agentteams' Codex interop for adopted agents, #319, in v1.1.0). The
  render of agentteams v1.2.1 decides whether they land in 1.2.0; if landing them relaxes anything, a signed
  `release-policy-1.2` row comes first. The items are native Codex files for the
  adopted agents, and mathAgents' pipeline on Codex (D61, D67). Until then the adopted agents' committed Codex files
  stay as they are, and the nine are not operational on Codex. `AGENTS.md` stays Goose's entry file; Codex reads
  `AGENTS.override.md`.

## Joint cut (baseAgent is last: agentteams -> researchteam -> mathAgents -> baseAgent)
- Phase R: sync from a detached checkout at the signed agentteams RC; the pinned `goose-readfs-mcp.py`;
  `--verify-integrity` and the pre-upgrade HALT report; `--migrate-decision-log`; Jim's signed rows; re-render; pin
  mathAgents' signed `v1.0.0-rc.1`; full suite and conformance; cut `release/1.0` at `1.0.0rc1`; Jim signs
  `v1.0.0-rc.1`. Soak: operator-dispatched, after researchteam blocker 1 is synced; backports only.
- baseAgent's go/no-go conditions (unchanged by draft 8, which drops Experiment 1 as a v1.0.0 gate; Experiment 1 runs
  on its v0.2.x pin under its approved test plan): Kevin's #123 merged; the full suite, conformance (all ports) and the
  pre-tag diff pass at rc.1.
- The pre-tag diff (operator ruling, 2026-10-18): `git diff <latest v0.2.x tag> -- baseagent augment serve` shows only
  the version string, measured against the newest `v0.2.x` tag (`v0.2.1` today; `v0.2.2` once the Gemma 4 patch is
  tagged on `release/0.2`). That tag must be merged forward into `main` before the cut, so 1.0.0 ships exactly the code
  the simulations run. The same diff gates `v1.0.0` at Phase T. A diff against `origin/main` is an extra check, not
  the gate.
- Consumers may start on the RCs (draft 8, operator ruling 2026-10-17): work that needs the 1.0 agent tooling before
  the cut pins the signed RCs (peeled SHAs, verified as above) and re-pins to `v1.0.0` at Phase T. baseAgent's
  simulations are not such work: their code identity is the pinned baseAgent v0.2.x wheel, and the agentteams and
  researchteam pins do not enter it, so they run independently of v1.0.0.
- Phase T: pins to agentteams `v1.0.0` and mathAgents `v1.0.0` (each verified), suite, conformance, pre-tag diff,
  version `1.0.0`, Jim signs `v1.0.0`, `main` to `1.1.0.dev0`. If a step fails, baseAgent fixes forward; tags already
  pushed stay.

- No soak sync is ever dispatched from `main`; any backport during the soak means a new signed RC and the soak runs
  again. The go/no-go also requires no open issue labelled must-fix for 1.0 in any of the four repositories.

## Operator-only actions
Signing tags; installing `allowed_signers`; the signed decision rows (HALT retractions, #210, the D48 supersession);
merges that name the head SHA (merges into `release/*` and the merge-forward; collaborators may merge their own pull
requests into `main` once its checks are green, operator decision 2026-10-19, `CONTRIBUTING.md`); the go/no-go. HALT retractions and #210 rows relax constraints, so they need the
operator's Ed25519 signature; an HMAC alone is not enough.

Operator scripts run non-interactively (operator decision 2026-10-19): the recommended command is
`ASSUME_YES=1 /bin/bash -p <script>`, which answers the script's y/N prompts with y (printed and logged) while every
check still runs and fails closed; `CHECK_ONLY=1` stops before the first change. An auto-answer is a confirmation only,
never a clearance, waiver or HALT override, and destructive prompts are never auto-answered. The tracked signer is the
exception: it refuses `ASSUME_YES`, so its SIGN and PUSH prompts are always typed by the operator (operator ruling
2026-11-19), and `CHECK_ONLY=1` stops before SIGN. Signing prompts in the signing tool are never auto-answered either. Git transport uses SSH keys (`BatchMode`, strict host keys,
`GIT_TERMINAL_PROMPT=0`), never a username/password prompt; `gh`'s token serves the GitHub API only.

Autosync pull requests show no checks (a `GITHUB_TOKEN`-opened PR triggers no workflow). None is merged without the
test workflow passing on its exact head SHA (close and reopen it as the operator to run the `pull_request` checks) or
branch protection's required checks passing; one labelled `security-review-required` also needs @security. Details: `.claude/CLAUDE.md`, "Operator
scripts run non-interactively by default".
