# Claude Interface Bridge for baseAgent

This file is the operating bridge for Claude users working in this repository.

## Project Purpose

Design and build baseAgent: a generalized, POLA-enforcing agent-based-modeling (ABM) framework whose language-neutral template ports to C, Rust, C++, Python, Julia, and hardened JavaScript (Endo.js/SES). Every agent and object is treated as an object-capability holder that receives only strictly-attributed authority, minimal by default: privileges such as a scoped, attenuated file-write are granted explicitly and confined to the relevant filesystem domain, and an agent that calls the model never inherits the model's authority (confused-deputy-safe). Every agent is FIRST a standard object-oriented agent-based-modeling object (state and behavior, scheduled by the model, like NetLogo, MASON, MESA, Repast, Agents.jl); LLM access and an agentic Goose harness are OPTIONAL, POLA-governed CAPABILITIES an agent may be endowed with -- an augmentation of the agent class, never the base. A plain agent runs native and fast with no LLM or adversarial-confinement overhead; per-agent confinement of a potentially adversarial LLM-augmented agent is a first-class requirement for the augmented case only. The framework is therefore SECURE (confinement and the caveat machinery engage only where the LLM/harness capability is held), HIGHLY EFFICIENT (plain agents pay no per-agent LLM/adversarial-confinement cost, given their interactions stay off the mediated boundary -- the common ABM case of many cheap agents), and FLEXIBLE (capabilities are a la carte; a single model mixes plain and LLM-augmented agents freely, and augmentation itself is attenuable and revocable). The project carries a heavy scholarly-research element: rigorous, source-grounded literature reviews on (1) agent-based computation, (2) agent-based modeling frameworks (NetLogo, MASON, MESA, Repast, Agents.jl, FLAME, Helipad, and peers), and (3) security — agentic security, the Principle of Least Authority, and the object-capability model — feeding an architecture-and-capability specification and reference implementations (an Endo.js managed-ocap baseline and a C bare-metal port). Deliverables span verified research reports and software specifications and implementations; all scholarly claims must be grounded in peer-reviewed or primary computer-science sources and cited, and every privilege example must obey POLA.

Primary outputs:
- Deliverables in `Projects/` and/or `Projects/`
- Reference/bibliography data under `references/`
- Governance and execution plans in `tmp/by-week/`

<!-- researchteam:generated sha256=bb79be7542f28ef0b9077bc65f20ca08fc63d248fb998bffad88763a15ab69ff — regenerate with `researchteam personalize`; edits to generated regions are overwritten -->
<!-- >>> researchteam:managed — synced from upstream; do not edit inside this block -->
<!-- Everything ABOVE this marker (title + Project Purpose) is project-owned and preserved across
     `researchteam update`. Everything between the markers is synced from the framework. -->

## Working Rules

1. Keep claims traceable to explicit sources.
2. Do not fabricate references.
3. Preserve existing file structure and naming conventions.
4. For multi-step work, create a plan and step CSV in `tmp/by-week/YYYY-Www/`.
5. Prefer non-destructive changes unless explicitly requested.
6. When the project produces cited research deliverables, run the 2-fold citation & claim audit
   before compiling — `bash scripts/claude_researchteam_bridge.sh citation-audit <project>`
   (mechanical layer), then the doubled semantic audit in
   `docs/citation-claim-audit-protocol.md`. Unresolved citation/claim findings block compilation
   (fail-closed). A clean run means WELL-FORMED, not proof of non-fabrication.
7. Place every load-bearing source in its own time: date, place, audience and text version, with
   anachronism guarded in both directions. Follow `docs/historical-context-protocol.md`, and run
   `bash scripts/claude_researchteam_bridge.sh history-check <project>` before compiling.
8. Define each project's key terms in its term register (`Projects/<project>/terminology/terms.json`)
   and use the preferred labels. Rebuild the term index after editing
   (`bash scripts/claude_researchteam_bridge.sh term-build <project>`, or the optional hooks the operator
   merges), and run `bash scripts/claude_researchteam_bridge.sh term-check <project>` before compiling.
   Follow `docs/term-index-protocol.md`. A clean check means WELL-FORMED AND CURRENT, not that terms
   are used in their defined sense. This rule applies where the repository carries the term-index
   scripts (the scholarly profile).
9. Before writing any referee report, referee persona or journal refereeing standard, run
   `researchteam referee lookup` for the journal and build only the layers it reports as missing. Save a new
   template with `researchteam referee register`, which asks before it changes an existing one. Review only a
   manuscript the requester may put into an AI tool, recorded with `researchteam referee attest`. Follow
   `docs/referee-simulation-protocol.md`. Every output is a simulation and is never submitted as a referee's
   report. This rule applies where the installed researchteam has the `referee` command.

## Quick Start

Run the bridge helper:

```bash
bash scripts/claude_researchteam_bridge.sh help
```

## Standard Workflow

1. Inspect current repo state.
2. Create/update plan artifacts in `tmp/by-week/` for multi-step edits.
3. Edit target files.
4. Run `bash scripts/claude_researchteam_bridge.sh validate`.
5. Commit and push when requested.

## Key Paths

- Agent infrastructure: `.github/agents/`
- Project definition: `brief.json`
- CI workflow: `.github/workflows/agentteams-sync.yml`
- Bridge docs: `docs/claude-interface-bridge.md`
- Framework + CLI reference: `docs/researchteam-framework.md`
- Claude support folder: `.claude/`

## Keeping Infrastructure Current

Keep framework infrastructure current with the researchteam CLI:

```bash
researchteam update          # interactive — shows diffs before applying
researchteam update --yes    # non-interactive (CI-safe)
researchteam update --dry-run  # preview only
```

`researchteam update` syncs framework files under `docs/`, `scripts/`, `.claude/`, and the
**managed block of this `CLAUDE.md`** from the upstream template, then (unless `.researchteam` sets
`layer1 = off`) runs `agentteams --update --merge` for agent infrastructure. A release-locked
`toolchain.lock` makes it sync from the verified researchteam tag instead of `main`. It never touches `brief.json`,
`Projects/`, or `references/`. This file's title and Project Purpose header, and `README.md`, are
project-owned and are generated from `brief.json` — not synced. To re-render them run
`researchteam personalize`; to re-render the agent team after a domain/identity change in
`brief.json` run `researchteam materialize`.

### Installing the toolchain (agents: verify this before relying on either tool)

`researchteam` is the entry point. `agentteams` is **installed through it as an extra**, never on
its own — it is not published to PyPI, so the base install deliberately declares
`dependencies = []` and a bare `pip install researchteam` leaves layer-1 agent regeneration
unavailable.

```bash
# base CLI only — layer-2 file sync, no agent regeneration
pip install "git+https://github.com/jlcatonjr/researchteam.git"

# recommended — pulls agentteams in, enabling `researchteam update`'s layer-1 pass
pip install "researchteam[update] @ git+https://github.com/jlcatonjr/researchteam.git"

# adds agentteams' research extra (web search, curated-source rating, claim verification)
pip install "researchteam[research] @ git+https://github.com/jlcatonjr/researchteam.git"

# a release instead of main: append the signed tag, e.g. ...researchteam.git@v1.4.2
# (pin the tag's peeled commit in toolchain.lock; see docs/release-policy.md upstream:
#  https://github.com/jlcatonjr/researchteam/blob/main/docs/release-policy.md)
```

Agents must not assume the toolchain is present, and must not assume that an `agentteams` found on
`PATH` belongs to the interpreter they are running under. Check both:

```bash
python -m pip show researchteam agentteams   # both must resolve in the ACTIVE interpreter
which researchteam agentteams                # both should sit in that same environment
python -c "import sys; print(sys.prefix)"    # the environment those two must belong to
```

If `agentteams` is missing, install the `update` extra above; if it resolves from a different
environment than `sys.prefix`, treat the toolchain as unavailable. Do not hand-edit generated
agent infrastructure as a workaround — the next sync discards the edit. Run `researchteam doctor`
for a full diagnosis.

**Pinned toolchain (derived repos).** `toolchain.lock` records the researchteam and agentteams
commits the repo was last synced and verified with; the AgentTeams Autosync rewrites it after each
green sync. To run exactly that pair:

```bash
bash scripts/bootstrap_toolchain.sh          # .venv with the pinned commits (gitignored)
bash scripts/bootstrap_toolchain.sh --local  # editable installs from your own checkouts
python3 scripts/check_toolchain.py           # installed vs toolchain.lock vs upstream main (not for release-locked pins)
```

The bootstrap installs researchteam *without* the `[update]` extra, because that extra pins the
agentteams commit researchteam was released with, which can differ from this repo's lock. It installs
agentteams *with* its `[signing]` extra (`cryptography`, under the S-10 vetted pins), so signed decision rows
verify in `.venv`. researchteam runs the `agentteams` installed beside it, so
`.venv/bin/researchteam` works without activating the venv; it falls back to `PATH` only when none
is installed beside it, and says so. To be warned at the start of each Claude session, merge
`.claude/settings.toolchain.example.json` into `.claude/settings.json` (an operator step;
researchteam never edits `settings.json`). `researchteam doctor` reports both.

## Notes for Claude Users

- If running outside a git worktree context, some validation checks may be reduced.
- Do not manually edit AGENTTEAMS fenced sections in agent docs. Route multi-file agent changes
  through orchestrated workflows.
- Back up research and agent files before update or merge runs.
- Use `.claude/README.md` for reusable templates and preflight checklists.

<!-- <<< researchteam:managed -->
