# serve/deploy/keys — transcript-signing public key (P1.1)

This directory holds the **committed Ed25519 PUBLIC key** that the acceptance battery uses to verify
on-target transcripts (`serve/deploy/transcript_signing.py`; `acceptance_battery.signed_recorded_probes`).

- **`transcript-signing.ed25519.pub`** — the operator commits their public key here (PEM,
  SubjectPublicKeyInfo). Until it exists, `battery_with_signed_transcripts` verifies nothing and yields
  **0 green** — the honest state (an unsigned transcript is untrusted).
- The matching **private key is operator-custody / OOB** — it lives on the target (e.g. macOS Keychain,
  systemd-creds, an HSM), never in this repo or CI, exactly like the GV1 decision-signing key. It is used
  by the on-target capture step (`transcript_signing.sign_transcript`) to write a `<transcript>.sig.json`
  sidecar next to each captured transcript.

## The flow

1. **Once:** generate the keypair in custody; commit only the public key here.
   ```python
   from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
   from serve.deploy.transcript_signing import public_key_pem
   sk = Ed25519PrivateKey.generate()                 # keep sk in custody (Keychain / HSM), NEVER commit
   open("serve/deploy/keys/transcript-signing.ed25519.pub","wb").write(public_key_pem(sk.public_key()))
   ```
2. **Per on-target capture (OOB, under a recorded C-5 clearance):** sign the captured transcript with
   the custody private key, committing the transcript hash + the clearance id + a nonce, and write the
   sidecar `<name>.sig.json` beside it.
3. **In-repo / CI:** `battery_with_signed_transcripts()` wires a green probe for a gate ONLY when its
   transcript's sidecar signature verifies against the committed public key (and the transcript is
   unaltered). A forged marker, a missing/invalid sidecar, or a tampered transcript yields no green.

## Honest limit

A valid signature proves the transcript is an **authentic, unaltered capture of a past on-target run** —
it does **not** re-verify the property now; re-holding still needs a fresh on-target run. Signing ≠
re-verification. T6 and host-as-TCB remain bounded, never closed.
