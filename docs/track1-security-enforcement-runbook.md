# Track 1 — Security Enforcement Runbook (decision signing + OS confinement)

Operating runbook for `decision-signing-key` and `os-enforced-confinement`. Split into **agent-done** (already implemented) and **operator-only** (you run these out-of-band / in a dedicated session). The custody rule below is load-bearing.

## Custody rule (do not violate)
A signing key in a shell that launches an agent is readable by any in-session Bash agent. **Never** `export`/`source` a signing key into an agent's shell. Inject it **per-command, out-of-band**, only for the specific operator-run invocation. The OS sandbox does **not** protect the key (it denies file writes, not `env` readout). Every step that touches key material is an **operator** step.

## Authoritative control-plane dir (pinned)
The `@security` gate reads `references/agent-privilege.json`, `references/security-decisions.log.csv`, and `references/security-approvers.txt` relative to the workspace root (`grants.py`, `decision_log.py`). That dir is **`<workspace>/references/`** — verified from source, and where you placed the roster.

## Agent-done (implemented 2026-08-27 — no action needed)
- `references/security-approvers.txt` — populated: `security` (keeps the sentinel able to clear) + `jlcatonjr` (human grant approver). A blank roster fails closed for P2 grants; a roster naming only you would have locked out `@security`.
- `references/agent-privilege.json` — `enforce_decision_signing: true`, colocated at the gate's read path.
- `references/security-decisions.log.csv` — header with a `signature` column (activates signing enforcement independent of the env key).
- Leak sweep clean; `baseagent-decision-key` confirmed present in Keychain (value never read); corpus deps (`fitz`/`pytesseract`/`fastembed`) confirmed installed **before** confinement (they write to `$HOME`/site-packages, which the sandbox will deny).

## Operator-only — Step A: verify decision signing (throwaway ledger, NOT the production log)
With the key injected per-command, confirm the gate signs/verifies and refuses unsigned authorizing rows. Use a **temp copy** of the control-plane dir — never author test rows into `references/security-decisions.log.csv`:
```bash
tmp=$(mktemp -d); mkdir -p "$tmp/references"
cp references/agent-privilege.json references/security-approvers.txt "$tmp/references/"
printf 'timestamp,requesting_agent,action_reviewed,verdict,conditions,conditions_verified,signature\n' > "$tmp/references/security-decisions.log.csv"
# Exercise the gate with the key present (per-command injection from Keychain):
AGENTTEAMS_DECISION_SIGNING_KEY="$(security find-generic-password -s baseagent-decision-key -w)" \
  agentteams --verify-grants --output "$tmp"   # sanity: roster/ledger parse cleanly
# Then confirm your @security workflow REFUSES an unsigned authorizing row against "$tmp"
# (an unsigned PASS/HALT-RETRACTED must fail closed), and clears a signed one.
rm -rf "$tmp"
```
Signing is **active** when the key is in the gate's env OR the `signature` column is present (it is). Because the key lives only in Keychain and never in an agent session, the `@security` **agent cannot self-author a signed clearance** — signed authorizing rows are authored by **you**, out-of-band. That is the intended fail-closed posture.

## Operator-only — Step B: OS confinement (run as its OWN dedicated session)
Merging the sandbox confines the running session's writes, so do this when nothing else is in flight.
1. **Generate the claude config** (emits the sandbox block into `.claude/settings.hooks.example.json`; inert until merged):
   ```bash
   agentteams --description brief.json --project . --framework claude --update --merge
   ```
   (No `--allow-unenforced-confinement` — this macOS host is sandbox-capable.)
2. **Harden the emitted `denyWrite`** (step 2b): extend it beyond the default (`agent-privilege.json` + gate hook) to also deny **`references/security-approvers.txt`** and **`references/security-decisions.log.csv`**, so an in-sandbox agent cannot edit the roster or forge the log. Note the residual: an agent can still rename the parent `references/` dir (→ switch absent → fail-open); the durable fix is the upstream "absent→fail-closed" change — track it, and rely on key custody (a flipped switch still can't mint a valid signature).
3. **Back up + merge:** back up any existing `.claude/settings.json` (none exists yet — create it from the example), merge the hardened `sandbox` block.
4. **Restart** the Claude Code session.
5. **Verify wiring:** `agentteams --description brief.json --project . --framework claude --check-wiring`.
6. **Escape test (the real proof):** from a sandboxed Bash command — write to `$HOME/<name>` (a **non-temp** path; `/tmp` is allowed and proves nothing) → expect `Operation not permitted`; in-root write succeeds; editing `references/agent-privilege.json` and `references/security-approvers.txt` → denied.
7. **Record a signed PASS** (Step A's mechanism) documenting confinement is live + verified.
8. **Caveat:** `sandbox-exec`/Seatbelt is Apple-deprecated (App Sandbox preferred); the portable primary for untrusted code remains the WASI/container path (Track 3).

## Rotation & fail-closed
- Rotate a key: `security add-generic-password -U -s baseagent-decision-key -a "$USER" -w "$(openssl rand -hex 32)"`. Prior signatures become invalid (acceptable on a fresh log).
- Absent/unreadable switch → treated as OFF (fail-open) — the reason step B.2 hardens the control-plane `denyWrite`. Absent key with `enforce_decision_signing` ON → the gate refuses to clear (fail-closed, not open).
