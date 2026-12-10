# baseAgent

> **Quick links:** **[API Documentation & Site](https://jlcatonjr.github.io/baseAgent/)** · **[Interactive API Explorer](https://jlcatonjr.github.io/baseAgent/explorer/)** · **[Manuscripts Tab (Interactive Readers & PDFs)](https://jlcatonjr.github.io/baseAgent/explorer/#/manuscripts)** ([Docs Index](https://jlcatonjr.github.io/baseAgent/manuscripts/))

Design and build baseAgent: a generalized, POLA-enforcing agent-based-modeling (ABM) framework whose language-neutral template ports to C, Rust, C++, Python, Julia, and hardened JavaScript (Endo.js/SES). Every agent and object is treated as an object-capability holder that receives only strictly-attributed authority, minimal by default: privileges such as a scoped, attenuated file-write are granted explicitly and confined to the relevant filesystem domain, and an agent that calls the model never inherits the model's authority (confused-deputy-safe). Every agent is FIRST a standard object-oriented agent-based-modeling object (state and behavior, scheduled by the model, like NetLogo, MASON, MESA, Repast, Agents.jl); LLM access and an agentic Goose harness are OPTIONAL, POLA-governed CAPABILITIES an agent may be endowed with -- an augmentation of the agent class, never the base. A plain agent runs native and fast with no LLM or adversarial-confinement overhead; per-agent confinement of a potentially adversarial LLM-augmented agent is a first-class requirement for the augmented case only. The framework is therefore SECURE (confinement and the caveat machinery engage only where the LLM/harness capability is held), HIGHLY EFFICIENT (plain agents pay no per-agent LLM/adversarial-confinement cost, given their interactions stay off the mediated boundary -- the common ABM case of many cheap agents), and FLEXIBLE (capabilities are a la carte; a single model mixes plain and LLM-augmented agents freely, and augmentation itself is attenuable and revocable). The project carries a heavy scholarly-research element: rigorous, source-grounded literature reviews on (1) agent-based computation, (2) agent-based modeling frameworks (NetLogo, MASON, MESA, Repast, Agents.jl, FLAME, Helipad, and peers), and (3) security — agentic security, the Principle of Least Authority, and the object-capability model — feeding an architecture-and-capability specification and reference implementations (an Endo.js managed-ocap baseline and a C bare-metal port). Deliverables span verified research reports and software specifications and implementations; all scholarly claims must be grounded in peer-reviewed or primary computer-science sources and cited, and every privilege example must obey POLA.

## Deliverables

- Markdown research reports (literature reviews and architecture specification)
- BibTeX bibliography
- Object-capability / POLA architecture and capability-model specification
- Reference implementations (Endo.js baseline, C port) and a generalized multi-language template
- Executive summary

- **Output format:** Markdown with Chicago citations; source code with module documentation
- **Primary output directory:** `Projects/`

## Repository layout

| Path | Purpose |
|---|---|
| `Projects/` | Primary deliverables authored by this project |
| `Projects/` | Working project deliverables (active) |
| `references/` | Bibliography, registries, and shared references |
| `.github/agents/` | Agent team infrastructure (generated from `brief.json`) |
| `.claude/` | Claude bridge templates and checklists |
| `docs/` | Project + framework documentation |
| `tmp/by-week/` | Weekly plan and step artifacts |

## Working with the agent team

- **Claude users:** start from [`CLAUDE.md`](CLAUDE.md).
- **Copilot / agentteams users:** start from [`.github/copilot-instructions.md`](.github/copilot-instructions.md).

The agent team is generated from [`brief.json`](brief.json). Edit `brief.json` to describe this
project, then regenerate the team (see below). Do not hand-edit files under `.github/agents/**` —
they are generated and the next sync discards manual edits.

## Keeping the team in sync with the brief

This repository was scaffolded with the **researchteam** framework and receives infrastructure
updates without touching your research content.

- `researchteam update` — sync framework files from upstream and merge agent infrastructure.
- `researchteam materialize` — **re-render** the agent team from `brief.json` after you change
  the project's identity or domain (a plain `update` deliberately preserves enriched bodies and
  will not re-brand them).
- `researchteam personalize` — regenerate this `README.md` and `CLAUDE.md`'s project header from
  `brief.json`.

Full command reference, installation, the two-layer update model, and CI details live in
[`docs/researchteam-framework.md`](docs/researchteam-framework.md).

`brief.json`, `Projects/`, and `references/` are user-owned and are never overwritten by an
update.
<!-- researchteam:generated sha256=19cab85a35c67275659129ec805029097f4f5dfee191c07bd16847685321da66 — regenerate with `researchteam personalize`; edits to generated regions are overwritten -->
