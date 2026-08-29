# GV1 + OP2 custody runbook — credential sealing on this Linux host (interactive-root)

> **Scope.** The one-time custody setup that unblocks **GV1** (decision-signing key) and **OP2** (backend
> credential) together, on a single Ubuntu host with systemd 257, `systemd-creds`, and a usable **TPM2**.
> Corrects the reference's Mac framing ("Keychain") to the Linux mechanism (systemd-creds, TPM2-sealed).
>
> **You (the operator) run this.** Every command here is **root** — this host has no passwordless sudo,
> and credential sealing/unsealing is a service-manager operation the agent user cannot perform. Sealing
> a real credential needs a recorded **PROVISIONAL C-5** clearance first (GV1's own activation clearance
> is necessarily unsigned — accept that explicitly). **Closes nothing** — T6 and host-as-TCB stay ⛔.

## 0. Confirm the host can seal (already verified in-session)

```bash
systemd-analyze has-tpm2      # expect: yes (+firmware +driver +system)
systemctl --version | head -1 # expect: systemd 257 or newer
```

## 1. Seal the keys (root, one-time)

`systemd-creds encrypt` needs the root-only host key and/or TPM access — it fails as an unprivileged
user (verified). Seal both secrets with `tpm2+host` so the blob is bound to this machine's TPM **and**
survives to the service manager:

```bash
sudo install -d -m 0700 /etc/baseagent/creds

# GV1 signing key (symmetric HMAC — custody IS the control; never commit it)
printf '%s' "$SIGNING_KEY" | sudo systemd-creds encrypt --name=signing-key \
    --with-key=tpm2+host - /etc/baseagent/creds/signing-key.cred

# OP2 backend credential (e.g. the Anthropic API key)
printf '%s' "$MODEL_API_KEY" | sudo systemd-creds encrypt --name=model-api-key \
    --with-key=tpm2+host - /etc/baseagent/creds/model-api-key.cred

unset SIGNING_KEY MODEL_API_KEY   # do not leave plaintext in the shell/env/history
```

The `.cred` blobs are TPM-sealed ciphertext — safe at rest on this host, useless off it.

## 2. Mount them into the unit (NOT plaintext)

In the per-tenant / service unit, use **`LoadCredentialEncrypted=`** (not `LoadCredential=`, which is
plaintext). systemd decrypts each blob into a tmpfs it owns and points `$CREDENTIALS_DIRECTORY` at it:

```ini
[Service]
LoadCredentialEncrypted=signing-key:/etc/baseagent/creds/signing-key.cred
LoadCredentialEncrypted=model-api-key:/etc/baseagent/creds/model-api-key.cred
```

- **OP2** reads the file directly: `serve.secrets_providers.SystemdCredsProvider` resolves
  `$CREDENTIALS_DIRECTORY/model-api-key` per call, fail-closed — no change needed.
- **GV1** wants an **env var**, not a file, so bridge it for one command only (next section).

## 3. Bridge the signing key file → env var (per-command, never exported)

The signing gate reads `AGENTTEAMS_DECISION_SIGNING_KEY`. Feed it from the mounted credential for the
single invocation, matching DEPLOYMENT.md's "per-command injection, never exported":

```bash
# runs INSIDE the unit, where $CREDENTIALS_DIRECTORY/signing-key exists
AGENTTEAMS_DECISION_SIGNING_KEY="$(cat "$CREDENTIALS_DIRECTORY/signing-key")" \
    python -m scripts.verify_decision_signing "$@"
```

The key lives only in that process's environment for that one command — it is never written to a
profile, a persistent export, or the repo.

## 4. Activate governance (fail-closed)

```bash
# assert this workspace is governed so an absent switch fails CLOSED (enforce_signing_guard.py)
touch signing-governed.marker && git add signing-governed.marker
printf '{"enforce_decision_signing": true}\n' > references/agent-privilege.json
```

Then author the operator's signed authorizing rows and apply the hardened constitutional gate
(`.claude/hooks/` swap + session restart — operator-OOB). Verify with the repo's signing tests
(`pytest tests/test_decision_signing.py tests/test_signing_guard.py` — green once agentteams is present).

## What this does NOT do

- It does not remove the secret from the agent's **address space** (W8) — that is OP4's per-tenant WASM.
- It does not make the HMAC gate non-repudiable — symmetric key, custody is the whole control.
- It does not close T6 or host-as-TCB. Both stay ⛔ bounded, never closed.
