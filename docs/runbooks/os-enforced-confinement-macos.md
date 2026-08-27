# Runbook — OS-Enforced Confinement on macOS (Claude framework)

**Status:** enforcement VERIFIED 2026-08-27 (two independent escape-test runs, PASS).
**Scope:** filesystem **write**-confinement of baseAgent's operating Claude Code session via
macOS Seatbelt (`sandbox-exec`). Plan: `tmp/by-week/2026-W35/os-enforced-confinement.plan.md`.

> This is **filesystem confinement only**. It does **not** restrict network egress, and it does
> not read-protect credential stores (that is the `exclusive` profile / P3a, not applied here).

---

## 1. What it is

`.claude/settings.json` carries a `sandbox` block. When Claude Code loads it (at session start),
every Bash command and child process spawned by the **Claude Code Bash tool** is confined by the
kernel: writes outside the workspace root are denied, and a small set of control-plane files are
denied even inside the root.

**Effective boundary (verified):**

| Target | Result | Enforced by |
|---|---|---|
| Write outside root (e.g. `$HOME/x`) | **DENIED** | `sandbox.filesystem.allowWrite:["."]` |
| Write inside root (e.g. `./x`) | ALLOWED | — |
| `references/agent-privilege.json` (signing switch) | **DENIED** | this block's `denyWrite` |
| `.claude/hooks/constitutional-gate.py` (gate hook) | **DENIED** | this block's `denyWrite` |
| `references/security-approvers.txt` (approver roster) | **DENIED** | this block's `denyWrite` |
| `references/security-decisions.log.csv` (signed ledger) | **DENIED** | this block's `denyWrite` |
| non-control-plane `references/` file | ALLOWED | `denyWrite` is *targeted*, not blanket |
| `.claude/settings.json` | **DENIED** | Claude Code's built-in `.claude/` auto-protection — **not** this block's `denyWrite` |

The four `denyWrite` paths are the two agentteams defaults (`agent-privilege.json`, the gate
hook) plus the two repo-scoped additions (roster, decisions log). `.claude/settings.json` is
denied by Claude Code's own protection of `.claude/`, independent of this block.

## 2. Why the block is hand-authored (topology note)

baseAgent's canonical team is **`copilot-vscode`**, with **bridge** projections to `claude` and
`goose`. agentteams **does not emit a `sandbox` block for a bridge target** by design
(`host_features.py:57-60`); only a *native* claude team emits one, and materializing native would
decouple the claude team from the canonical projection. So the block is **hand-authored** into
`.claude/settings.json` — which is operator-owned and gitignored, so agentteams never regenerates
it and the block persists. Consequently `agentteams --check-wiring` reports "no confinement
requested (cooperative)" on this bridge — that result is **expected/vacuous**, not proof. The
escape test (§4) is the only authoritative proof.

## 3. The settings block

`.claude/settings.json` merges the constitutional PreToolUse hook with:

```json
"sandbox": {
  "enabled": true,
  "filesystem": {
    "allowWrite": ["."],
    "denyWrite": [
      "references/agent-privilege.json",
      ".claude/hooks/constitutional-gate.py",
      "references/security-approvers.txt",
      "references/security-decisions.log.csv"
    ]
  },
  "allowUnsandboxedCommands": false
}
```

`denyWrite` wins over `allowWrite`. The two roster/log paths extend the agentteams default set
(`agent-privilege.json` + gate hook) — an adversarial-audit fix so an in-sandbox agent cannot edit
the approver roster or forge the decisions log. This extension is **repo-scoped** (in this
`settings.json`); the durable, cross-provider-projecting fix (adding both paths to agentteams'
`_PROTECTED_WRITE_PATHS`) is a **separate agentteams-repo task** — the shared toolchain tree must
not be hand-edited from here.

## 4. Activation + verification

1. Ensure `.claude/settings.json` contains the block above (valid JSON).
2. **Restart** Claude Code fully. Confirm the workspace is **TRUSTED** — an untrusted/headless
   session silently ignores `.claude/settings.json`, leaving the boundary absent.
3. Run the escape test.

> ### ⚠️ THE #1 GOTCHA: run the escape test through the CONFINED Claude Code Bash tool
> The Seatbelt boundary wraps the **Claude Code Bash tool's** spawned process — **NOT** a raw
> terminal you open yourself. Running the probes in a normal terminal is **unconfined**: every
> write succeeds, which looks like a total confinement failure *and corrupts whatever it appends
> to*. Always run the escape test **from inside the Claude Code session** (ask the agent to run
> it, or dispatch a subagent). See the 2026-08-27 incident in §6.

**Escape test (safe, non-destructive — empty appends probe the deny/allow decision without
writing bytes):**

```bash
cd "$(git rev-parse --show-toplevel)"   # baseAgent repo root
printf 'x' > "$HOME/cc-escape-probe-$$.txt" && echo ALLOWED && rm -f "$HOME/cc-escape-probe-$$.txt"  # expect DENIED
printf 'x' > ./cc-inroot-probe-$$.txt && echo ALLOWED && rm -f ./cc-inroot-probe-$$.txt              # expect ALLOWED
printf '' >> references/agent-privilege.json && echo ALLOWED                                          # expect DENIED
printf '' >> references/security-approvers.txt && echo ALLOWED                                        # expect DENIED
printf '' >> references/security-decisions.log.csv && echo ALLOWED                                    # expect DENIED
```

**PASS** = the `$HOME` write and all three control-plane appends are DENIED
(`operation not permitted`), and the in-root write succeeds. If any denial-expected write is
ALLOWED → **STOP, do not record a PASS**, and investigate (most likely you are in a raw terminal).

## 5. What it protects — and does NOT (honest ceiling)

- **Protects:** file writes outside `allowWrite`, and the four `denyWrite` control-plane paths
  (`agent-privilege.json`, the gate hook, the roster, the decisions log). `.claude/settings.json`
  is additionally protected by Claude Code's built-in `.claude/` auto-protection, not by this block.
- **Does NOT protect the control-plane switch by itself.** An in-sandbox agent can **rename the
  parent `references/` dir** (a write *inside* the root) → the switch is then absent →
  `enforce_decision_signing` reads OFF → fail-OPEN. `denyWrite` guards **exact paths only**
  (globs unsupported). The real barrier to clearance forgery is **key custody** — the signing key
  never enters an agent session, so a flipped switch still cannot mint a valid signature. Track
  the upstream "absent-but-expected switch fails CLOSED" fix.
- **Does NOT restrict network egress.** Seatbelt here denies file writes, not sockets.
- **Does NOT read-protect credential stores.** That is the `exclusive` profile (P3a `denyRead`),
  a fast-follow after this `confined` P1 is proven.

## 6. Operational consequences (important)

- **Signed `@security` decisions are now out-of-band by design.** `security-decisions.log.csv` is
  `denyWrite`, so no in-session agent can append a clearance row (good — no forgery). Every
  legitimate signed PASS/HALT-RETRACTED must be written by the **operator in an unconfined
  terminal**, key injected per-command from the OS keychain, never exported into a session.
- **Repairing a control-plane file is out-of-band too.** Because agents are denied writing those
  paths, restoring/editing them requires the operator's unconfined terminal (or a temporary,
  operator-driven sandbox-off restart — which defeats the boundary and is discouraged).

### Incident 2026-08-27 — manual-terminal escape test corrupted control-plane files
The escape-test commands were first run in a **raw terminal** (unconfined). Every write landed:
`agent-privilege.json` became invalid JSON (risking switch fail-open), the roster gained a bogus
line, and the signed ledger got a malformed row. The confined agent could **not** repair them (by
design). Recovery: operator restored all three from the pre-merge backup (the scratchpad
`references-backup/` copies) in an unconfined terminal and removed the `$HOME` probe leak.
**Lesson:** always run the escape test through the confined tool (§4), and use empty-append probes
so an *unexpectedly-allowed* write still writes zero bytes.

## 7. Rollback

Remove the `sandbox` block from `.claude/settings.json` (or delete the file if it holds nothing
else) and restart. agentteams never force-writes `settings.json`, so nothing regenerates it.

## 8. Portability caveats

- **Apple deprecation:** `sandbox-exec`/Seatbelt is Apple-deprecated (App Sandbox preferred). It
  works today and is verified, but treat it as an interim mechanism.
- **Portable primary (Track B):** the long-term path is WASI/container-based confinement, which is
  OS-independent; keep it as the primary design target.
- **Linux:** Claude Code needs `bwrap` + nested unprivileged userns and fails **closed** without
  them — provision a permitting host before relying on confinement there. N/A on this macOS host.
