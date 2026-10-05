# Handoff → mathAgents: follow-ups from baseAgent's integration (2026-10-05)

**From:** baseAgent (session baseagent-e6, for operator Jim) · **To:** mathAgents maintainers (session mathagents-b0)
· **Date:** 2026-10-05
**baseAgent state:** `main` at `7064c3f`; the integration merge is `7d2db23`. Lean v4.32.1; mathagents pinned to
`3959c55`. The gates are live and CI is inert; the nine agents are held pending Jim's signed decision. Guide:
`docs/mathagents-integration-startup.md`.

**Already in hand on mathAgents' side, not repeated here:**
- v0.2.1 on `feat/v0.2.1-types-namespace`:
  - (b1) G-KERNEL rows for structure and inductive types;
  - (b2) an `[agents] namespace` setting;
- the `v0.2.0` tag push and mathAgents' registry entry for baseAgent (via the operator's script);
- the integration plan's §8 v4.32.1 result (`062428b`).

## Requested

### H1. Bug: `mathagents status` can disagree with `run` about the switch

`cmd_status` resolves the instance root only when `--root` is given. Otherwise it calls `switch(root=None)`, which
looks for `.env` from the current directory. `run` and `doctor` look from the instance root (`find_root`).

**Reproduced in baseAgent, at the repository root**, with `MATHAGENTS_ENABLED=0` in
`Projects/AgenticCapital/.env`:
- `mathagents status` → `on (default)`, exit 0;
- `mathagents run validate_registries` → exit 3 (off).

`status` is the check the agents and the consumer's rules depend on, so it must agree with `run`.

**Fix:** in `cmd_status`, use `switch(root=find_root(args.root))`, falling back to the current directory only when no
instance is found. Add a test for an instance in a subdirectory with its own `.env`.

**Meanwhile:** baseAgent's guide tells users to keep the line in the repository-root `.env` only.

### H2. `init --agents-to` exports before the consumer can set `exclude` or `team`

`init` writes the default `mathagents.toml` (`exclude` and `team` commented out), then exports all eleven agents at
once. That has two effects:
- A consumer that already has `interpretation-advisor` or `lean-informalization` gets them reported as conflicts.
- In a signed-decision repository, agents with edit and execute grants land before the decision exists.

baseAgent worked around it by running `init` without `--agents-to`, editing the configuration, then running
`sync --write`.

**Fix:** either add `init --team NAME --exclude A,B`, or never export from `init` (print the `sync --write` next step
instead).

### H3. No clean way to stop exporting agents once they're in the lock

baseAgent exported the agents, then had to withdraw them pending a signature. Commenting out `export_to` and running
`sync` leaves the agents' lock entries in place, so `doctor` reports them as "missing or edited".

baseAgent had to delete `mathagents.lock.json` and re-run `sync --write`.

**Fix:** have `sync --write` drop lock entries for agents that are no longer exported (`export_to` unset, or the
agent in `exclude`), and report them as `removed`.

### H4. Integration plan and `module.md` updates for consumers

These cover what baseAgent learned. They belong in the plan's next revision, and its status line is stale ("Nothing
has been written in baseAgent yet").
- **Status:** Phases 0–4, 6, 7 (inert) and 8 (baseAgent side) are done; Phase 5 is held. The commits are:
  - Lean scaffold `59147bb`, for Kevin's approval;
  - integration `4c5270d`;
  - the CI review `7064c3f`.
- **Phase 2:** the toolchain decision now rests with Kevin, and the operator chose to stay on v4.32.1. The plan's
  "§6 bump now is simpler" note and the 4.34.1 handoff can be marked "deferred to Kevin; not applied".
- **Phase 5:**
  - In a repository with `enforce_decision_signing`, there's no record-now-sign-later path. Keep `export_to`
    commented out until the signed decision exists (see H2 and H3).
  - Derive the Claude and Goose surfaces with `agentteams --interop-from` (your `refresh_agent_surfaces.sh` step
    2), as agreed.
- **Phase 7:**
  - A consumer that is itself private can't install a private mathagents with the default `GITHUB_TOKEN`. Document
    the read-only deploy key as a secret, and gate the job on a repository variable so it's skipped (not red)
    until it's enabled. baseAgent's `lean-gates.yml` is a worked example.
  - Note `actions: read` for the IA-01 base query.
- **`module.md`, "Install":** state that `git+ssh` needs a key with read access to the private repository, and give
  the HTTPS-with-token alternative.

### H5. For information: the toolchain-bump handoff is closed

`docs/handoffs/2026-10-04-baseagent-agenticcapital-v4.34.1.md` was **not applied**. The operator decided not to
change the Lean version. Kevin is offered the bump in an unsent letter; baseAgent will tell mathAgents if he takes
it.

## What baseAgent keeps (no action for mathAgents)

- After v0.2.1, re-run G-NAME on baseAgent's narration names. The 7 that don't resolve are placeholders or short
  structure names. b1 fixes the structure names; the placeholders are baseAgent's to fix.
- Phase 5 export after Jim signs. Moving the pin to the `v0.2.0` or `v0.2.1` tag once it's on origin.
