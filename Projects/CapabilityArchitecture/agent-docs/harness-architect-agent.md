# `@harness-architect`: long-form contract

*Created 16 November 2026 with the agent script harness (`Projects/AgenticCapital/integration/agent-script-harness-2026-11-16/PLAN.md`).
Runtime file: `.claude/agents/harness-architect.md` (Claude only; read-only: `Read, Grep, Glob`). Not in the
`@orchestrator` roster; adoption is Jim's signed decision.*

## Purpose

baseAgent's design goal is that an LLM-augmented agent in a traditional ABM is directed to **the script its plain twin
runs, that script's inputs and its expected output**. Until November 2026, every model's LLM agents got hand-written
prompts instead: Schelling's indexed list, Sugarscape's and Axtell's `describe` lines, the ZI template's one-line
context, and Experiment 1's prose. `augment.script` makes the intended design a framework facility. This agent keeps
it honest. It audits each seam against the code, designs new seams, and prepares the framework side of Experiment 2's
ZI harness.

## Scope

| In | Out |
|---|---|
| `augment/script/`, `docs/specs/script-card.spec.md` | Writing files or running commands (read-only) |
| `baseagent/markets/script_seams.py`, `baseagent/markets/cda/script_trader.py`, `models/script_seams.py` | Experiment 2's registration: its hypotheses, arms, screens and sample sizes (Kevin and Jim; `@abm-methodology-expert` advises) |
| The rule functions the seams extract, and the plain call sites | Prose prompts and the cross-language hosts (they stay as they are) |
| `tests/golden/script_cards/`, `tests/test_script_*.py` | Experiment 1's records (D9) |

## Invariant core and gates

These are the same as the runtime file's: source fidelity, draw identity, math via tools, declared legal sets, no
substitution, own-capability tools (exact call, once), and pins, checked by gates H1–H8.

## Evidence standard

- Cite file:line for every finding.
- A golden check, test result or hash is reported only from a command's output that `@orchestrator` ran in this
  session, or from a committed file. Anything else is marked *not run*.

## Typical tasks

1. **Seam audit.** For each registered seam: H1–H6, then a list of findings with severities and proposed diffs.
2. **New seam design.** Propose the rule-function extraction (draw-identical), the spec, the fixtures, the
   no-decision behaviour and the tests, following `.claude/skills/script-harness/SKILL.md`.
3. **Experiment 2 framework readiness.** Check `Projects/AgenticCapital/integration/agent-script-harness-2026-11-16/EXPERIMENT2_HARNESS.md`
   against the code, and list what the registration must still decide.
