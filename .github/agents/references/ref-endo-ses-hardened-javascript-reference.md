<!-- AGENTTEAMS:BEGIN content v=1 -->
# Endo / SES (Hardened JavaScript) Reference — baseAgent

> Quick-reference for **Endo / SES (Hardened JavaScript) ** (library) in baseAgent.
> This is a lightweight reference file, not an agent. For operational procedures, consult the tool's reference/skill document, or escalate to `@orchestrator`.

---

## Version

`Endo / SES (Hardened JavaScript)` ``

## Configuration

**Config files:** `N/A`

## Official Documentation

https://github.com/endojs/endo

## Key API Surface

lockdown() — freeze intrinsics; harden(obj) — transitively freeze a capability; new Compartment({...endowments}) — a scope with only the authority explicitly endowed; E(target).method() — eventual-send for attenuated remote/compartment references.

<!-- Document the primary classes, functions, or APIs that project code depends on from Endo / SES (Hardened JavaScript). -->

## Common Patterns & Pitfalls

Model agents/objects as Compartments endowed only with the capabilities they are strictly attributed. Expose the model to agents as narrow hardened facets (attenuated forwarders), never the model object itself, so calling the model cannot leak its write authority (confused-deputy-safe).

<!-- Document common usage patterns, best practices, and known issues for Endo / SES (Hardened JavaScript) . -->

## Key Conventions

- Follow project style rules when using Endo / SES (Hardened JavaScript)
- Refer to authority sources for API contract accuracy
- Validate changes against existing tests before committing

## Related Agents

- `@technical-validator` — verify technical accuracy of Endo / SES (Hardened JavaScript) usage
- `@primary-producer` — implements code that depends on Endo / SES (Hardened JavaScript)
<!-- AGENTTEAMS:END content -->
