# agentteams ↔ baseAgent Goose confinement — integration docs

Durable, version-controlled copies of the 2026-W36 audit + integration plan for wiring
agentteams' Goose OS-confinement (Layer C/D) into baseAgent's augmented-agent tier, as a
**modeler-selectable option** (`goose_infra = "agentteams" | "blank"`), on **macOS and Linux**
(Windows deferred). The authoring originals live under `tmp/by-week/2026-W36/` (gitignored); these
tracked copies travel with the repo to the Linux development machine.

| File | What it is |
|---|---|
| `LINUX-MACHINE-HANDOFF.md` | **Start here on the Linux box.** Pairs this plan with `linux-integration-kit`. |
| `integration-audit.report.md` | Findings: what agentteams' sandboxing is, DONE vs INCOMPLETE, per-platform boundary matrix. |
| `integration.plan.md` | The phased integration plan (toolchain → emit → verify-before-trust → operator-gated harness selector). |
| `integration.steps.csv` | Step ledger (Rule 9 columns). |

**Load-bearing facts:** agentteams' Goose emission is **macOS-only** (Seatbelt `sandbox.sb`, release
`1b151ef`, no pinnable tag, enforcement-unverified). **Linux confinement is baseAgent's own** outside-in
boundary (bwrap + netns + cgroup + egress + seccomp/Landlock wrapping `goose run` — reuse
`serve/deploy/vm-ontarget-layerc.sh`, don't reimplement). Never claim a boundary confines until a
platform-specific deny test passes. Track C (Capability-Manager + Layer A/B build) stays BUILD-GATED.
