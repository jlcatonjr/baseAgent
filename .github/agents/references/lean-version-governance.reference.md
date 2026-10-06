# Lean version governance in baseAgent (pointer)

**The rules now ship with the harness.** Since mathagents v0.2.4 (baseAgent pins v0.2.5),
`Projects/AgenticCapital/docs/lean-version-governance.md` is vendored into the instance and hash-locked by
`mathagents sync`. It carries:
- the pin files, P1–P4;
- rules R1–R10;
- the read-only checks and the per-agent table.

Every exported pipeline agent links to it. **Read that file; this one only adds what is specific to baseAgent.** It
replaces the hand-written rule set of 2026-10-05 (git history keeps the old text).

## Specific to baseAgent

- **The instance:** `Projects/AgenticCapital`.
- **The pin, today:**
  - Lean `leanprover/lean4:v4.34.1`;
  - Mathlib tag `v4.34.1`, commit `d13f23b`.
  - It moved from v4.32.1 on Kevin's D9 decision of 2026-10-06
    (`Projects/AgenticCapital/integration/kevin-decision-2026-10-06-lean-4.34.1.md`).
  - Always read the pin from the files (R1), not from this line.
- **Who decides a bump:** Kevin decides the timing (D9). Jim signs, and `@security` clears.
- **The procedure:** `docs/lean-version-update-integration.plan.md`.
- **Background:** `docs/lean-toolchain-dual-version.report.md`.
- **Tools that replace baseAgent's hand-built checks:**
  - `mathagents status`: the pin against the harness's verified-toolchain list (it replaces our version register);
  - `mathagents run lean_pin`: the P1–P4 consistency checks;
  - `mathagents doctor`: flags stale version text in exported agents and vendored docs;
  - `mathagents run lean_docs`: the documentation for the pin;
  - `mathagents bump {trial,statement-types,statement-drift}`: the upgrade tools.
- **What G-KERNEL enforces:** it fails when the Lean that ran differs from `lean-toolchain` (LV1, since v0.2.4).
  R5's manual check of `lean_version` against `toolchain_pin` is now a cross-check, not the only guard.
- **G-FID approvals don't lapse on a bump.** They're keyed to `statement_fingerprint`, which stops at the Mathlib
  boundary. Re-approval on a bump is a human gate (step 3.5 of the procedure), and v0.2.4+'s `toolchain_pin`
  stamp makes a missing re-approval visible.
- **Files that name the version (R10).** A bump updates these in the same PR. Find any others with
  `git grep -n -E 'v4\.[0-9]+\.[0-9]+'`.
  - `.claude/CLAUDE.md`, the "Paths and versions" and "Instance" bullets;
  - `.github/copilot-instructions.md`, rule 11 (it names no version; check it still holds);
  - `@lean-informalization`'s Project-Specific Notes, in both copies;
  - `Projects/AgenticCapital/STATUS.md` and `Projects/AgenticCapital/lean/README.md`'s opening paragraph;
  - `docs/mathagents-integration-startup.md`;
  - this file's pin line;
  - an addendum to `docs/lean-toolchain-dual-version.report.md`.
  Dated records are kept as they are: the `*_MANIFEST.md` files, the README's referee lines and
  `Projects/AgenticCapital/docs/lean-companion.tex`.
- **Coverage:**
  - Claude sessions are pointed here by `.claude/CLAUDE.md`, and Copilot sessions by rule 11 of
    `.github/copilot-instructions.md`.
  - `@lean-informalization` (baseAgent's own copy) is pointed here by its Project-Specific Notes.
