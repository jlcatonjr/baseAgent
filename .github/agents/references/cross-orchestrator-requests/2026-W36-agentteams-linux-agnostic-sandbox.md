# Cross-Orchestrator Request — emit a FRAMEWORK-NEUTRAL Linux OS-sandbox (Linux "works like Seatbelt")

- **From:** baseAgent `@repo-liaison` (operator-directed, 2026-08-31 / 2026-W36)
- **To:** agentteams `@orchestrator` / `@security` / framework-emitter owner
- **Status:** REQUEST — author under agentteams governance; baseAgent supplies the reference impl.
- **Why baseAgent can't apply it:** agentteams changes are coordination-only from baseAgent (CLAUDE.md);
  cross-repo writes are also blocked by this session's permission classifier. baseAgent ships the
  reference launcher (`serve/deploy/confine-run.sh`) and this spec; agentteams implements + tests.

## Intent (two operator corrections that shape this)

1. **Linux mode works like Seatbelt.** Add a Linux OS-confinement emission structurally analogous to the
   macOS Seatbelt path (`_goose_sandbox_emit.py`): an emitted, provider-agnostic launcher that wraps any
   argv. macOS = `sandbox-exec -f profile <argv>`; Linux = a bwrap launcher (`confine-run.sh`).
2. **No harness preference in agentteams.** The boundary is **framework-NEUTRAL** — NOT goose-gated, NOT
   under `.goose/`. Any Goose preference lives ONLY in the consumer (baseAgent's augmented tier). bwrap
   wraps any process, so Linux enforceability is framework-neutral by nature.

## Patch spec

### 1. `agentteams/host_features.py::is_sandbox_capable` — Linux framework-neutral
Make Linux enforceable for **any** framework (the emitted bwrap launcher is argv-agnostic). Keep macOS as
today (claude always; goose via Seatbelt). Concretely, before the per-framework checks:
```python
plat = sys.platform if platform is None else platform
if plat.startswith("linux"):      # emitted bwrap launcher is framework-neutral — wraps any process
    return True
if framework_id == "claude":
    return True
if framework_id == "goose":
    return plat == "darwin"
return False
```
Update the docstring to state Linux is framework-neutral (not goose-scoped, not `.goose/`-pathed).

### 2. `privilege_profile_advisory` message
Linux is no longer advisory-only. The advisory should fire only where NO boundary can be emitted (e.g.
Windows). Reword the "On Linux/Windows … confine from OUTSIDE" text so Linux is stated as ENFORCED via
the emitted launcher; Windows stays advisory.

### 3. New `agentteams/frameworks/_linux_sandbox_emit.py`
`linux_sandbox_output_files(manifest) -> list[tuple[str,str]]`, **platform-guarded to linux**,
**framework-neutral** (emit whenever a confined/exclusive profile is requested, for any framework), to a
**neutral** path (e.g. `sandbox/confine-run.sh`, NOT `.goose/`). Content = the reference launcher at
**baseAgent `serve/deploy/confine-run.sh`** (byte-for-byte, or generated with the manifest's
`workspace_write_roots` → `--scratch`/write roots, credential/sibling read-deny set → `--exclude`,
`goose_egress_proxy`/neutral egress endpoint → `--egress proxy --proxy …`). The script must stay
executable (shebang `#!/usr/bin/env bash`). Mirror `_goose_sandbox_emit.py`'s structure and return shape.

### 4. `agentteams/frameworks/goose.py::extra_output_files`
Call `linux_sandbox_output_files(manifest)` alongside `goose_sandbox_output_files(manifest)`; each
self-gates by platform (macOS emits Seatbelt, Linux emits the launcher). Better: lift the call so the
neutral Linux launcher is emitted for **any** confined framework, not only from the goose adapter.

### 5. `agentteams/frameworks/_goose_sandbox_emit.py`
Guard `goose_sandbox_output_files` with an explicit `sys.platform == "darwin"` check so framework-neutral
Linux capability never triggers Seatbelt emission on Linux.

### 6. Tests to update (the now-outdated "Linux = advisory" assertions) + new
- `tests/test_goose_os_confinement.py` (linux exit-neutral / advisory cases, ~lines 164, 249).
- `tests/test_workspace_privilege_scoping.py` (goose-Linux advisory ~145–146; codex "advisory
  everywhere" ~139 — codex is now Linux-enforceable).
- `tests/test_host_features.py` — `is_sandbox_capable(<any>, "linux")` is True.
- **New:** Linux emission test — `linux_sandbox_output_files` returns the launcher (neutral path,
  shebang, write-confine + read-deny + egress rules present) on linux; `[]` off linux; framework-neutral.

## Enforcement status (honest)
- **Linux launcher: enforcement-VERIFIED** — baseAgent's deny test (`serve/deploy/layerc-escape-tests.sh`
  gates [5][6]) proves write-outside-scratch, credential/sibling read, and raw egress are all denied for a
  real process (incl. `goose`) on a live kernel (6/6).
- **macOS Seatbelt: enforcement + profile-syntax UNVERIFIED** off a macOS host.
- T6 + host-as-TCB stay bounded, never closed; seccomp/Landlock is a further layer not yet added.

## Consumption (baseAgent side — already done / to keep in step)
baseAgent consumes the emitted launcher; `serve/deploy/confine-run.sh` carries a provenance header naming
this request as the source of truth and must remain identical to what agentteams emits. Goose is preferred
ONLY in baseAgent (`augment/backends/augmented_goose_backend.py`), never in agentteams.
