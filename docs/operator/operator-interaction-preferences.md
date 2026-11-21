# Working with the operator: decisions and out-of-sandbox scripts

Standing preferences from Jim, the operator, for every agent session in this repository (first given 2026-11-19 and
restated 2026-11-21).

## Decisions

- When a decision is the operator's to make, ask through the session's interactive question interface (in Claude
  Code, `AskUserQuestion`), not in prose. The operator clicks or selects.
- Offer the options you think best, and put your recommendation first, marked "(Recommended)".
- Make each question self-contained: say what you found and name the items it concerns.
- Don't ask about things you can settle from the code, the rules or a sensible default. Pick the default and say so.

## Scripts the operator runs outside the sandbox

- Hand over a `.sh` file, not loose commands to paste.
- Give a location-agnostic command to run it, so it works from any working directory, for example
  `ASSUME_YES=1 /bin/bash -p "$HOME/githubrepositories/baseAgent/<path>.sh"`. Never give a command that relies on the
  current directory.
- The operator-scripts rule in `.claude/CLAUDE.md` (Project-Specific Rules, "Operator scripts run non-interactively by
  default") still applies: `ASSUME_YES=1` support, `CHECK_ONLY=1`, SSH authentication, and no auto-answered
  destructive prompts.

## Agent scope

- Agents do everything they can inside the sandbox themselves, including GitHub management. They hand the operator
  only the steps that must run outside it.
