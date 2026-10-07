# Starting up baseAgent and its mathAgents integration on another machine

**For:** anyone setting up baseAgent on a new machine (Jim on the Mac, Kevin, John). It covers both the
mathAgents proof gates and how to switch them off. **Last checked:** 2026-10-05, on Linux, with mathagents 0.2.1
and Lean v4.32.1. That was before the 2026-10-06 move to v4.34.1; see the addendum in
`docs/lean-toolchain-dual-version.report.md`.

## 1. What you're setting up, and what's optional

baseAgent is the main repository. The **mathAgents integration is optional on every machine.** Today it adds the
**Lean gates** for the AgenticCapital proofs in `Projects/AgenticCapital/lean`:
- **G-KERNEL:** it builds the project, scans for `sorry` and other escape hatches, replays every proof in Lean's
  kernel, and checks that no theorem uses axioms beyond `propext`, `Classical.choice` and `Quot.sound`.
- **G-NAME:** it checks that every `[Lean: name]` cited in a dossier resolves to a real declaration.
- **Registry and preference checks.**

It comes from the private `mathagents` package, pinned in `pyproject.toml` (the `proofs` extra).

**The nine pipeline agents are live on Copilot and Claude** (§11), under Jim's signed decision of 2026-10-05. These
are `@statement-formalizer`, `@lean-prover` and the rest of the dossier pipeline. Goose and Codex copies are
generated (v0.2.5) but not operational; see the mathAgents block in `.claude/CLAUDE.md`. For which Lean version they must work to, see `.github/agents/references/lean-version-governance.reference.md`.

**If you don't want it,** you have two choices:
- skip the `proofs` extra entirely (§3, step 3);
- or install it and switch it off on your machine (§5).

Either way, the rest of baseAgent works as before, and so does building the Lean project by hand.

**Don't change the Lean version.** The project is pinned to Lean and Mathlib **v4.34.1** since Kevin's decision of
2026-10-06 (`Projects/AgenticCapital/lean/lean-toolchain`, with the exact Mathlib commit in `lake-manifest.json`).
Moving to another version is Kevin's decision and a separate, reviewed change
(`docs/lean-version-update-integration.plan.md`).

## 2. Prerequisites

| Need | Why | Check |
|---|---|---|
| Git, and SSH access to baseAgent and, **for the gates**, to the private `jlcatonjr/mathAgents` | the `proofs` extra installs from `git+ssh` | `ssh -T git@github.com` greets you, and `git ls-remote git@github.com:jlcatonjr/mathAgents.git` lists refs |
| Python **3.11 or later** | baseAgent and mathagents both require it | `python3.11 --version` (macOS's own `python3` is often older) |
| **elan** (the Lean version manager) | installs the pinned Lean (v4.34.1) automatically from `lean-toolchain` | `elan --version` |
| About **11 GB of disk** and a good connection | the pinned toolchain (about 3 GB) plus Mathlib and its prebuilt cache in `lean/.lake` (about 7.6 GB at v4.34.1) | |

**About access:**
- You need mathAgents access and elan only for the gates, or to build the Lean project.
- **Kevin and John:** mathAgents is private, so the `proofs` extra won't install for you until Jim grants you
  read access. Until then the gates are simply absent on your machine. Ask Jim if you want them.
- **If you use GitHub over HTTPS** rather than SSH, load an SSH key for GitHub (`ssh-add`), or install the extra
  from an HTTPS URL with a token. The pin in `pyproject.toml` uses SSH.

## 3. Install

1. **Clone baseAgent:**

   ```bash
   git clone git@github.com:jlcatonjr/baseAgent.git
   cd baseAgent
   ```

   You don't need a mathAgents clone. The package installs from its pinned commit.
2. **Use a dedicated Python 3.11+ environment.** A virtual environment is recommended:

   ```bash
   python3.11 -m venv .venv && . .venv/bin/activate
   ```

   - `.venv/` is gitignored. A conda environment works the same way.
   - Make sure the environment is active: `which python` and `which mathagents` (after step 3) should both point
     into it, not into another environment such as anaconda's base.
3. **Install baseAgent, with or without the gates:**

   ```bash
   pip install -e ".[proofs]"   # with the mathAgents gates
   pip install -e .             # without them
   ```

   - The `proofs` extra pins `mathagents` to commit `6d784e9`, tagged `v0.2.6`. A commit is pinned, not the tag,
     because a tag can be moved.
   - If pip reports `Permission denied (publickey)` or `Repository not found`, your SSH key can't read the private
     mathAgents repo (§9).
4. **Install elan,** if it's missing. Use the official installer, the same pinned version baseAgent's CI uses.
   Download it outside the repository:

   ```bash
   cd /tmp
   curl -sSfL https://raw.githubusercontent.com/leanprover/elan/v4.2.4/elan-init.sh -o elan-init.sh
   echo "a620ff1641616222c8d37c54845492004bb84d6877cdbc944dd65c1aa685bf53  elan-init.sh" | sha256sum -c -
   sh elan-init.sh -y --default-toolchain none && rm elan-init.sh
   cd -
   ```

   - On macOS, use `shasum -a 256 -c -` in place of `sha256sum -c -`.
   - Open a new shell, or add `~/.elan/bin` to `PATH`.
5. **Fetch Mathlib's build cache and build the Lean project:**

   ```bash
   cd Projects/AgenticCapital/lean
   lake exe cache get    # first run: installs the pinned Lean and downloads Mathlib's prebuilt files
   lake build            # builds AgenticCapital and the (empty) AgenticCapitalWIP library
   cd -
   ```

   - **Expect:** `Build completed successfully`. The source's `#print axioms` lines report
     `[propext, Classical.choice, Quot.sound]` throughout.
   - **Don't run `lake update`.** `lake-manifest.json` pins the exact Mathlib commit, and updating it is a version
     change.

## 4. Check the setup

From the repository root:

```bash
mathagents doctor    # version, harness, instance, switch, lakefile rule, lock drift
mathagents status    # "on" (exit 0) or "off" (exit 3) for this machine
```

A healthy `doctor` prints:
- `instance: …/Projects/AgenticCapital`;
- `lean: libraries AgenticCapital, AgenticCapitalWIP`;
- `doctor: PASS`.

The repository-root `mathagents.toml` points the command at the instance, so you can run it from the repository
root.

## 5. Switching the gates off, or back on

The gates are **on by default** once installed. The switch is **per machine**: it changes nothing for anyone else,
and nothing is committed.

**To switch them off,** add this line to the `.env` file **at the repository root**. Create the file if it doesn't
exist.

```bash
MATHAGENTS_ENABLED=0
```

Keep the line in the repository-root `.env` only. `mathagents run` and `doctor` look for `.env` from
`Projects/AgenticCapital` upward, but `status` looks from your current directory. A second `.env` inside
`Projects/AgenticCapital` would make them disagree.

| | |
|---|---|
| **Accepted values** | off: `0`, `false`, `no`, `off`; on: `1`, `true`, `yes`, `on`. Any other value counts as **off** (fail closed). |
| **On again** | set the line to `1`, or delete it |
| **Precedence** | an environment variable of the same name overrides `.env` (e.g. `MATHAGENTS_ENABLED=1 mathagents status`) |
| **Privacy** | `.env` is gitignored and machine-local, and it may also hold your API keys. mathagents reads the file but uses only its `MATHAGENTS_ENABLED` line; nothing else is kept or sent. |
| **Check** | `mathagents status` prints `off (…/.env)` and exits 3 |

**What "off" means:**
- `mathagents run <gate>` refuses and runs nothing, with exit code 3. A gate that didn't run is never reported as
  passed.
- `mathagents status` reports `off` and exits 3. `doctor` still runs and shows the switch.
- `init`, `sync` and `agents export` still work, because they maintain shared files.
- Building and editing the Lean project by hand works exactly as before.

**What the switch doesn't do.** It governs only your own machine.
- It doesn't stop someone else running the gates on their machine.
- It doesn't affect CI. The repository's `lean-gates.yml` workflow has been enabled since 2026-10-05 (§8). It
  runs the gates on Lean changes whatever any machine's `.env` says.

These behaviours were checked on 2026-10-05:
- `0`, `off`, `false` and `no` give exit 3;
- `1` and `on` give exit 0;
- an unknown value gives exit 3;
- the `.env` line, the environment override and deleting the line all work;
- a gate run while off refuses with exit 3.

## 6. Running the gates

From the repository root, with the gates on:

```bash
mathagents run check_proof_integrity          # G-KERNEL -> Projects/AgenticCapital/reports/kernel/latest.json
mathagents run build_name_index               # Mathlib name index, for G-NAME and G-BLUEPRINT
mathagents run check_lean_bindings --assembled-only   # G-NAME on assembled dossiers
mathagents run validate_registries
mathagents run preferences check
mathagents run validate_dossier --base <commit>      # dossiers since <commit> (structure, G-FID, G-AX, G-CX)
```

`reports/kernel/` holds generated output and is gitignored. A result counts as **proved** only when its declaration
is `proved` in the G-KERNEL report.

**Current results (2026-10-06, mathagents v0.2.5, Lean v4.34.1):**
- G-KERNEL **PASS**: 661 declarations proved, 0 findings, `toolchain_pin` and `lean_version` both 4.34.1; the axioms
  are within the three standard ones.
- `lean_pin`: "known and consistent". `status`: "pin v4.34.1: verified". Name index: 473,806 names. G-NAME and the
  dossier validator: **PASS** (no dossiers yet).

**Earlier results (2026-10-05, mathagents v0.2.1, Lean v4.32.1):**
- G-KERNEL **PASS**: 661 declarations audited (411 theorems, 238 definitions, 12 structure types); 230 theorems in
  source; proved 661, open 0, failed 0.
- Since v0.2.1 the report also lists structure types, so citations such as `[Lean: ZIT.Env]` can resolve under
  G-NAME.
- The name index, registries, preferences, G-NAME and the dossier validator all **PASS** (no dossiers yet).

**First run (same day, mathagents v0.2.0):**
- G-KERNEL **PASS**: 649 declarations audited, 230 theorems in source; proved 649, open 0, failed 0; axioms within the
  three standard ones. It took about 80 s with a warm Mathlib cache.
- The name index has 464,060 names.
- Registries, preferences and G-NAME all **PASS** (no dossiers yet).

Expect the same on a fresh machine. Anything else is a finding to report, not a gate to relax.

## 7. Where things live

| Path | What it is | Edit it? |
|---|---|---|
| `pyproject.toml`, the `proofs` extra | the pinned `mathagents` version | only in an upgrade (§10) |
| `mathagents.toml` (repository root) | a pointer to the instance | no |
| `Projects/AgenticCapital/mathagents.toml` | instance settings: agent export (live, to `.github/agents`), team name, declaration namespace (`ZIT`), excluded agents | rarely |
| `Projects/AgenticCapital/mathagents.lock.json` | sha256 of every vendored file (and of exported agents, once there are any) | no, `mathagents sync` maintains it |
| `Projects/AgenticCapital/references/{schemas/, object-logics.json, prover-engines.json}`, `docs/charter/03-decisions.md`, `docs/kernel-gate.md` | contract files vendored from the harness | **no** (a local edit becomes a sync conflict) |
| `Projects/AgenticCapital/references/{preferences.toml, axiom-allowlist.json}` | the instance's own settings, seeded once | yes, deliberately |
| `Projects/AgenticCapital/reports/dossiers/` | dossiers for new results (none yet) | through the pipeline |
| `Projects/AgenticCapital/lean/` | Kevin's Lean project (v4.34.1 since 2026-10-06), plus the empty `AgenticCapitalWIP` library | Kevin's work; keep the Lean version |
| `.claude/CLAUDE.md`, "mathAgents proof pipeline" | rules and on/off routing | yes |
| `.github/workflows/lean-gates.yml` | CI for the gates; enabled 2026-10-05, advisory | Jim |

baseAgent keeps its own `@interpretation-advisor` and `@lean-informalization`, so mathAgents' versions of those are
excluded.

## 8. CI (Jim, one time; best after Kevin agrees)

**Done on 2026-10-05,** after Kevin agreed to an advisory check: a read-only deploy key on mathAgents, the secret
and the variable are set, and the first run passed (run 37349823865). Branch protection isn't available on this
plan, so the check can't be made required. The steps below are kept for re-keying.

Both repositories are private, so CI needs read access to mathAgents:
1. **Make a key pair for CI only, outside the repository:**
   `ssh-keygen -t ed25519 -f ~/.ssh/mathagents_ci -N "" -C baseagent-ci`.
2. **In mathAgents,** add `~/.ssh/mathagents_ci.pub` as a **deploy key** (Settings → Deploy keys) with "Allow write access"
   **unchecked**.
3. **In baseAgent,** store the contents of `~/.ssh/mathagents_ci` (the private half) as the repository **secret**
   `MATHAGENTS_DEPLOY_KEY`. Then **delete both key files**:
   `rm ~/.ssh/mathagents_ci ~/.ssh/mathagents_ci.pub`.
4. **In baseAgent,** set the repository **variable** `MATHAGENTS_CI` to `true`.

**Skipped vs failing:**
- While `MATHAGENTS_CI` is unset, the `Lean gates` job shows as **skipped**, never as passed.
- If you set the variable without the secret, the job **fails** with "MATHAGENTS_DEPLOY_KEY secret is missing".

**Other rules:**
- Keep it a non-required check unless Kevin agrees otherwise, since it runs on his Lean changes.
- To stop it later, unset the variable.
- The workflow pins GitHub's published SSH host key and its actions to commit SHAs. It must never set
  `MATHAGENTS_ENABLED=0`: a switched-off gate exits 3 and fails the job, by design.
- It also runs the dossier validator from the first run, even with no dossiers, against the last successful run, so
  a verified baseline exists before the first dossier. That needs `actions: read`. G-BLUEPRINT runs once a
  blueprint exists.

## 9. Troubleshooting

| Symptom | Cause, and what to do |
|---|---|
| pip: `Permission denied (publickey)` / `Repository not found` for mathAgents | Your SSH key can't read the private repository. Ask Jim for access, or install without the extra (`pip install -e .`). |
| `mathagents: command not found` | The `proofs` extra isn't installed in the active environment. Activate the right environment, or treat the gates as off on this machine. |
| `mathagents status` exits 3 unexpectedly | Check `.env` and the environment for `MATHAGENTS_ENABLED`. An unrecognised value counts as off. |
| `doctor` reports a lock or harness mismatch | The installed version differs from the one that wrote the lock. Re-run `pip install -e ".[proofs]"`. If the pin changed, follow §10. |
| `doctor` reports a vendored file "missing or edited" | Restore it with `git checkout -- <file>`. Fix it upstream in mathAgents, never locally. |
| `lake build` recompiles Mathlib for a long time | The cache wasn't fetched. Run `lake exe cache get` in `Projects/AgenticCapital/lean` first. |
| A Lean template error in G-KERNEL or the name index | The harness's Lean templates were first verified on v4.34.1. They passed here on v4.32.1 (2026-10-05) and on v4.34.1 (2026-10-06). Report any new error, with its exact Lean message, to mathAgents (a harness fix in a v0.2.x release). Don't patch the harness in baseAgent, and don't bump Lean to work around it. |

## 10. Updating the mathAgents pin (Jim)

1. In `pyproject.toml`, move the `proofs` pin to the new reviewed tag or commit.
2. Run `pip install -e ".[proofs]"`.
3. Run `mathagents sync` as a dry run, review it, then run `mathagents sync --write`.
4. Re-run G-KERNEL.
5. Commit on a feature branch, under `@security` clearance.

**Before any `mathagents sync` (since 2026-10-07):** run `python3 scripts/lib/agentteams_provenance.py` with the
agentteams the sync will use first on `PATH` (the `MATHAGENTS_AGENTTEAMS` launcher's directory, if set). It must
exit 0. It refuses an editable install whose shared checkout is off `origin/main` or has uncommitted sources; a
VCS-pinned install of agentteams `main` passes (for example `pip install "agentteams @ git+ssh://git@github.com/jlcatonjr/agentteams.git@<main sha>"`
into its own venv). Avoid the researchteam venv's agentteams: on 2026-10-07 it was a stale local snapshot (agentteams
`5090eb0`, before #106), which is what dropped mathAgents' adopted routing rows (CA-033). `agentteams/.venv-ci` is rc7
and can't project every Codex agent. The script is vendored from mathAgents; re-copy it on
each mathagents pin bump.

## 11. Governance, and the pipeline agents

**Status (2026-10-06): v0.2.5, researcher agents, on all four surfaces.** Under Jim's signed decision of 2026-10-06,
the nine hold no `edit` on any surface (decision D39), and the orchestrator is the only writer. It scans every Lean
draft with `mathagents run scan_lean_draft`, writes returned artifacts verbatim, runs returned commands as argv
from the agent's own list, and takes the Stage 8 kernel snapshot. `[agents] surfaces = ["claude", "goose", "codex"]`. Goose and Codex are generated but not
operational until their orchestrator carries those duties.

**Earlier status (2026-10-05): exported to Copilot and Claude under Jim's signed decision.** Since the v0.2.3 pin,
`mathagents sync --write` renders, scopes and locks the Claude copies too (`[agents] surfaces = ["claude"]`), so
the manual `agentteams --interop-from` step below is retired. v0.2.3 can project grant-scoped Goose and Codex copies
(Goose: `developer` limited by `available_tools`, `analyze` switched off; Codex: `read-only` unless the agent
edits). Adding `"goose"` and `"codex"` to `surfaces` exports the agents' grants to new surfaces, so it waits for
a signed decision. The history below is how it was done.

**The nine pipeline agents were held back.** They are `@statement-formalizer`, `@fidelity-auditor`,
`@proof-strategist`, `@logic-articulator`, `@tactic-planner`, `@lean-prover`, `@counterexample-hunter`,
`@axiom-auditor` and `@engine-advisor`.
- Several carry `edit` and `execute` grants.
- baseAgent enforces signed decisions (`enforce_decision_signing: true`), with no record-now-sign-later path.
- So they aren't exported until Jim records a **signed** decision.

The signing key is in macOS Keychain, so this happens on the Mac:

```bash
AGENTTEAMS_DECISION_SIGNING_KEY="$(security find-generic-password -s baseagent-decision-key -w)" \
  python scripts/append_signed_decision.py --requesting-agent security --verdict PASS \
    --action "mathAgents Phase 5: export nine pipeline agents (edit/execute grants) into .github/agents" \
    --conditions "mathagents pinned v0.2.1 (ec704b5); interpretation-advisor and lean-informalization excluded" \
    --conditions-verified yes
```

**Then, on a feature branch:**
1. In `Projects/AgenticCapital/mathagents.toml`, uncomment `export_to = "../../.github/agents"`.
2. Run `mathagents sync`, review it, then run `mathagents sync --write`.
3. Derive the Claude form (and, once mathAgents' grant-scoped projection lands, the Goose form; deferred, see the
   status above) with agentteams' interop step, as mathAgents does in
   `scripts/refresh_agent_surfaces.sh`. Don't hand-write them. Work from a temporary copy, so nothing else is
   touched:

   ```bash
   A="statement-formalizer fidelity-auditor proof-strategist logic-articulator tactic-planner lean-prover counterexample-hunter axiom-auditor engine-advisor"
   T="$(mktemp -d)"; mkdir -p "$T/src"; for a in $A; do cp ".github/agents/$a.agent.md" "$T/src/"; done
   agentteams --interop-from "$T/src" --framework claude --output "$T/claude" --yes
   # agentteams --interop-from "$T/src" --framework goose --output "$T/goose" --yes   # Goose: deferred (see the status above)
   for a in $A; do cp "$T/claude/$a.md" .claude/agents/; done; rm -rf "$T"
   ```

4. Check that the `.claude/CLAUDE.md` rule still applies to the derived files: check `mathagents status` first, and
   treat "not installed" as off.
5. Commit, then update the registration block from "HELD" to live.

The fold-in to the generated `@orchestrator` roster is a separate step (`agentteams --adopt-orphans --overwrite`).

**Orchestrator mediation (operator directive, 2026-10-05).** `@orchestrator` dispatches every pipeline stage and
holds the team's write authority. The agents don't chain to one another. Any team that uses them includes the
orchestrator, and where none exists you instantiate an agentteams team first. The rule lives in the
`.claude/CLAUDE.md` mathAgents block and in both orchestrator files' Project-Specific Notes. Until the fold-in, the
pipeline runs on the Claude surface, with the top-level session as orchestrator. The fold-in widens the
orchestrator's `agents:` grant, so it needs a signed decision first. Run it on the Mac, with agentteams 1.0.0rc8
active:

```bash
AGENTTEAMS_DECISION_SIGNING_KEY="$(security find-generic-password -s baseagent-decision-key -w)" \
  python scripts/append_signed_decision.py --requesting-agent security --verdict "CONDITIONAL PASS" \
    --action "Fold the nine mathAgents pipeline agents into the generated @orchestrator roster (agents: only) via agentteams --adopt-orphans --overwrite" \
    --conditions "agentteams 1.0.0rc8; run in a scratch copy, never in place; only orchestrator.agent.md front matter agents: list is carried over; Project-Specific Notes untouched; mathagents doctor PASS after" \
    --conditions-verified no
# --overwrite re-renders EVERY generated agent file in full, which would wipe their Project-Specific Notes.
# So never run it in place. Run it in a scratch copy, then carry over only the orchestrator's front matter:
T="$(mktemp -d)"; cp -R .github/agents "$T/agents"
agentteams --description brief.json --output "$T/agents" --adopt-orphans --overwrite --yes
fm() { awk '/^---$/{n++} {print} n==2{exit}' "$1"; }   # the front matter, both --- lines included
diff <(fm .github/agents/orchestrator.agent.md) <(fm "$T/agents/orchestrator.agent.md")
# Review: the only change should be the nine added to agents: (adoption adds no handoffs:). Apply just that list
# by hand, then run mathagents doctor.
rm -rf "$T"
```

`.claude/agents/orchestrator.md` has its own Claude-specific routing section in its Project-Specific Notes. If
you re-derive that copy, carry the section over, as was done for `@lean-informalization` in `9dcabb9`.

Before running these, check the active toolchain. The interpreter checked on 2026-10-05 (`/opt/anaconda3`) had
agentteams 1.0.0rc6 and no `mathagents`; Phase 5 used rc8.

The upstream fixes are requested in `references/handoffs/to-mathagents/2026-10-05-orchestrator-mediation.md`. They
cover the agents' peer `agents:` entries and an export that refuses a target without an orchestrator.

**Other rules:**
- No agent ever writes a G-FID approval, a G-AX record or a G-CX verdict. Those are human decisions.
- The gates themselves add no agent authority. They were cleared by `@security` on 2026-10-05 and recorded as
  dev-session rows in `references/security-decisions.log.csv`.
- **Background:** mathAgents `docs/module.md` and `docs/baseagent-integration-plan.md`.
