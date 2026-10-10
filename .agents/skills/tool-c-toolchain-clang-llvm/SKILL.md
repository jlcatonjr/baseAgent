---
name: tool-c-toolchain-clang-llvm
description: "C toolchain (clang/LLVM) operational reference in baseAgent — configuration, API surface, invocation, and verification. Consult when working with C toolchain (clang/LLVM)."
---
<!--
SECTION MANIFEST
| section_id       | designation  |
|------------------|--------------|
| tool_api_surface | FENCED       |
| key_api_surface  | FENCED       |
| output_interpretation| FENCED       |
-->

# C toolchain (clang/LLVM) — CLI Reference — baseAgent

> Operational reference for the **C toolchain (clang/LLVM) ** command-line tool in baseAgent.
> C toolchain (clang/LLVM) is a tool the team *uses* — not an agent. Configuration and execution
> should follow the procedures below; route security-rule changes through `@security`.

**Tool:** `C toolchain (clang/LLVM)` ``
**Configuration files:** `N/A`

---

## Official Documentation

Consult the official C toolchain (clang/LLVM) documentation at: https://clang.llvm.org/docs/

Verify CLI flags, configuration options, and rule/plugin behavior against this documentation.

<!-- AGENTTEAMS:BEGIN key_api_surface v=1 -->
## Key API Surface
<!-- AGENTTEAMS:END key_api_surface -->

<!-- AGENTTEAMS:BEGIN tool_api_surface v=1 -->
{MANUAL:TOOL_API_SURFACE}
<!-- AGENTTEAMS:END tool_api_surface -->

<!-- Document the primary CLI commands, configuration file format, rule/plugin system, and output formats for C toolchain (clang/LLVM). -->

## Common Patterns & Pitfalls

Bare-metal POLA anchor. Reconstruct object-capability discipline from OS mechanisms: FreeBSD Capsicum, Linux Landlock + seccomp-bpf, file-descriptor passing as capabilities, and process isolation. Scope every write to a directory capability, never an ambient path.

<!-- Document common configurations, integration patterns, and known issues for C toolchain (clang/LLVM) . -->

---

## Config Management

Current configuration lives in: `N/A`

Before any configuration change:
1. Read the current configuration file
2. Verify the proposed change is compatible with ``
3. If the change disables security-related rules or checks, request clearance from `@security`
4. Back up the existing config by saving as `<filename>.backup` before writing
5. Apply the change and verify the tool runs successfully

## Command-Line Usage

1. Run `C toolchain (clang/LLVM)` with the project's standard flags and configuration
2. Capture stdout and stderr
3. Check exit code — non-zero exit indicates findings or errors
4. Parse output to identify actionable items vs informational messages

<!-- AGENTTEAMS:BEGIN output_interpretation v=1 -->
## Output Interpretation

After every execution:
- Categorise findings by severity (error, warning, info)
- Identify auto-fixable issues vs those requiring manual intervention
- For auto-fixable issues, apply the fix and re-run to verify
- Report remaining issues with file paths and line numbers
<!-- AGENTTEAMS:END output_interpretation -->

## Integration

- Pre-commit hooks: verify C toolchain (clang/LLVM) runs on staged files before commit
- CI pipeline: ensure C toolchain (clang/LLVM) runs in CI with the same configuration as local development
- Editor plugins: confirm real-time feedback is configured where supported

## When to Involve the Team

Raise with `@orchestrator` (and `@security` for rule changes) when:
- C toolchain (clang/LLVM) exits with an unexpected error (not a findings report)
- Configuration conflicts with another tool in the project
- Security-related rules need to be disabled
