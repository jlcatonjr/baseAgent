# Handoff — native Linux machine: two paired plans to complete

- **Date:** 2026-08-31 (2026-W36)
- **Directive (operator):** finish the Linux development on the native Linux box, **including Goose
  on Linux** (not just macOS). **Windows is deferred.** Both plans below hand off together.

## The two plans (run in this order)

### Plan 1 — `linux-integration-kit.plan.md` (stand up baseAgent on Linux)
The from-scratch, config-driven on-target path: prereqs → provision (wasmtime) → capture gates → sign
(guided, key stays on the trusted host) → egress preflight/apply (gated) → alert config → acceptance
battery → deploy (gated). Driver: `serve/deploy/integrate-linux.sh` (safe/dry-run by default;
`--check` prints the plan). Config: `serve/deploy/deploy.env` (from `deploy.env.example`). Runbook:
`docs/linux-integration-from-scratch.md`. Ubuntu handoff notes: `serve/deploy/HANDOFF-ubuntu.md`.
Bring it to its go-live point (acceptance battery is 12/13; G4 is record-only by design — do not
fabricate greens).

### Plan 2 — `agentteams-baseagent-integration.plan.md` (add Goose-on-Linux confinement) — the NEW part
On the **same** Linux box, after Plan 1 is up, execute the Linux-specific steps:
- **Phase 2 step 5** — define the outside-in wrapper that runs `goose run` inside baseAgent's
  **existing** bwrap + rootless netns + cgroup + egress-proxy boundary (reuse
  `serve/deploy/vm-ontarget-layerc.sh` / `egress-netns-wiring.sh` — **do not reimplement**; add
  seccomp/Landlock write-confine + sibling-read-exclude).
- **Phase 3 step 8** — Goose-specific proof-of-denial: `goose run` in the wrapper, assert
  write-outside-scratch / sibling-scratch-read / raw-egress **all denied**; extend
  `serve/deploy/layerc-escape-tests.sh` (today it proves the primitives, **not** Goose).
- **Phase 4 (operator-gated)** — the `goose_infra = "agentteams" | "blank"` selector, Linux dispatch:
  `"agentteams"` launches `goose run` inside the wrapper; `"blank"` is today's behavior (default).

## Platform boundary matrix (what enforces where)
| Platform | Boundary | Source | Status |
|---|---|---|---|
| macOS | Seatbelt `sandbox.sb` + `GOOSE_SANDBOX` (Layer D) | agentteams P1-1 (`1b151ef`, emitted) | no pinnable tag; **enforcement-unverified** — run deny test |
| **Linux** | bwrap + netns + cgroup + egress + seccomp/Landlock wrapping `goose run` (Layer C) | **baseAgent** `serve/deploy/*layerc*` | primitives proven; **Goose wrap + deny test = the work** |
| Windows | — | — | **deferred** |

## Non-negotiables carried from both plans
- **POLA / fail-closed / no overclaim**; mark in-repo vs operator-OOB honestly.
- **Wiring-verified ≠ enforcement-verified** — never claim a Goose boundary confines until a deny
  test passes on that box's actual Goose build (CLI vs Desktop detected, not assumed).
- **Anti-sprawl:** drive existing `serve/deploy/*` scripts; do not reimplement them.
- **Custody:** the transcript-signing private key never goes on the target; `--apply`/destructive
  steps stay HARD-GATED on a signed C-5 row.
- **Residuals:** T6 exfil + host-as-TCB stay bounded, never closed; Biscuit/Datalog engine = HARD STOP.
- **Track C (Capability-Manager + Layer A/B build) stays BUILD-GATED** — not part of this handoff.

## Pointers
- Plans: `tmp/by-week/2026-W36/linux-integration-kit.plan.md`,
  `tmp/by-week/2026-W36/agentteams-baseagent-integration.plan.md` (+ `.steps.csv`)
- Audit: `tmp/by-week/2026-W36/agentteams-baseagent-integration-audit.report.md`
- Architecture: `Projects/CapabilityArchitecture/03-architecture-spec.md` §4.C (Layer C, Linux path)
