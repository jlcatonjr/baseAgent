# 04 — Signed-Transcript Custody and Audit

**Project:** `Projects/ProductionServingPlane/` (baseAgent P2) · **Author:** Claude (Opus 4.8,
ResearchTeam roles) · **Created:** 2026-09-07
**Grounding discipline:** every baseAgent claim is `[INTERNAL]` with a verified `file:line`.

Producing deliverable; emitted in full.

## 1. Three layers of evidence, three honesty limits

The serve plane produces three kinds of durable evidence, each with a deliberately different
cryptographic posture and a stated limit:

1. **App-tier audit events** — a durable log of host-tier decisions, which observes only what
   flows through the host and is "**not proof the agent did nothing else**."
2. **Signed acceptance transcripts** — Ed25519-signed captures of on-target gate runs, which prove
   an authentic, unaltered past capture but "**signing ≠ re-verification**."
3. **An out-of-process ledger sink** — append-only shipping of audit rows off-box, which is
   fail-closed and at-least-once but carries **no hash-chain** and is not, by itself, a
   tamper-evident log in the Crosby–Wallach (2009) sense.

The value of this component is that the code says all three limits out loud. This section grounds
each against the file of record.

## 2. App-tier audit — what it records, and what it cannot

`serve/audit.py` sends "structured audit events → the durable ledger + JSON-lines export"
(`[INTERNAL]` `serve/audit.py:1-2`). Its scope is stated up front: records are durable via
`PersistentPolicyStore` but observe "only what flows through this host — an agent that bypasses the
host … generates no record," so the log is "a truthful log of the app-tier decisions, **not proof
the agent did nothing else**" (`[INTERNAL]` `serve/audit.py:3-6`).

`AuditSink.record(agent_id, event, **detail)` appends via
`self._store.append_audit(self._tenant, agent_id, event, detail, ts=self._clock())`
(`[INTERNAL]` `serve/audit.py:28-29`), so every record carries **tenant, agent_id, event, detail,
and ts** with an injectable clock (`[INTERNAL]` `serve/audit.py:23`). The built-in events the host
emits are `grant`, `revoke`, and `ask` (`[INTERNAL]` `serve/audit.py:19-20`; and the host wiring at
`serve/host.py:76-100`). Export is canonical: `export_jsonl()` returns
`"\n".join(json.dumps(e, sort_keys=True) …)` (`[INTERNAL]` `serve/audit.py:34-35`). The underlying
`append_audit` stores `json.dumps(detail, sort_keys=True)` into the `audit(ts REAL, tenant,
agent_id, event, detail)` table (`[INTERNAL]` `serve/store.py:75-77`), and `audit_events` reads
them back ordered by `ts` (`[INTERNAL]` `serve/store.py:79-84`).

The honesty limit is the observation gap: the audit log is complete over host-tier decisions and
silent about anything an in-process agent does by reflection — the same bypass that
`test_egress_is_bypassable_by_reflection` demonstrates
(`[INTERNAL]` `serve/README.md:20-23`; component 02). This is why the serve plane's audit is a
*discipline* record, and why the real integrity guarantees are pushed to the signed-transcript and
off-box-ledger mechanisms below.

## 3. Signed transcripts — Ed25519, and exactly what a signature proves

`serve/deploy/transcript_signing.py` provides "tamper-evident on-target transcript signing (P1.1)"
(`[INTERNAL]` `serve/deploy/transcript_signing.py:1`). Its threat model is precise: a gate goes
"green" by trusting a committed plaintext transcript checked by a substring marker, so anyone with
repo access could forge a green; the fix is an **asymmetric** signature whose private key stays in
operator custody on target (never in repo or CI) and whose public key is committed for in-repo
verification (`[INTERNAL]` `serve/deploy/transcript_signing.py:3-7`).

**The primitive is Ed25519** (Bernstein et al. 2012), imported from
`cryptography.hazmat.primitives.asymmetric.ed25519`
(`[INTERNAL]` `serve/deploy/transcript_signing.py:29`). The signed payload is a canonical JSON of
`{"sha256": <hex>, "clearance_id": <id>, "nonce": <nonce>}` with sorted keys and tight separators,
UTF-8 encoded (`[INTERNAL]` `serve/deploy/transcript_signing.py:38-44`) — so the signature commits
the **SHA-256 of the transcript, the C-5 clearance id, and a nonce**. `sign_transcript` computes
`hashlib.sha256(transcript).hexdigest()`, signs the canonical payload, and returns a sidecar dict
`{"alg": "ed25519", "sha256", "clearance_id", "nonce", "sig": base64(sig)}`
(`[INTERNAL]` `serve/deploy/transcript_signing.py:47-54`), written to a detached `<name>.sig.json`
sidecar (`[INTERNAL]` `serve/deploy/transcript_signing.py:34-35`).

Verification is fail-closed. `verify_transcript` checks `alg == "ed25519"`, that the recomputed
SHA-256 matches (else "transcript altered since signing"), that clearance-id and nonce are non-empty,
an optional expected-clearance binding, and then the Ed25519 `public_key.verify(...)` — catching
`(InvalidSignature, KeyError, ValueError, TypeError)` and returning `False`, so it "never raises
into a pass" (`[INTERNAL]` `serve/deploy/transcript_signing.py:57-74`, `60`). A missing transcript
or missing sidecar is `False`: "an UNSIGNED transcript is untrusted"
(`[INTERNAL]` `serve/deploy/transcript_signing.py:77-89`, `80`).

**What a valid signature proves — and does not.** The module's HONEST LIMITS say it: a valid
signature proves the transcript is "an authentic, unaltered capture of a past on-target run signed
by the custody key — it does **NOT** re-verify the property holds now. **Signing ≠ re-verification**"
(`[INTERNAL]` `serve/deploy/transcript_signing.py:10-12`). This is the digital-timestamping
guarantee of Haber and Stornetta (1991) — binding a document's hash to a moment so it cannot be
back- or forward-dated — and nothing more: it says *this capture happened and was not altered*, not
*the system is secure now*.

## 4. Key handling and custody hygiene

The operator CLI `serve/deploy/sign_transcript.py` "signs a captured on-target transcript" and
"⛔ RUN ON TARGET, IN CUSTODY," reusing the library so "no crypto is reimplemented here"
(`[INTERNAL]` `serve/deploy/sign_transcript.py:1-15`). Key hygiene is strict: the key is passed as
a **file path** (`--key-file`), never as key material on argv, "world-readable via `ps`," and never
printed — only the sidecar path and sha256 are emitted
(`[INTERNAL]` `serve/deploy/sign_transcript.py:7-10`, `90-92`); the loader rejects a non-Ed25519 or
encrypted PEM without echoing detail (`[INTERNAL]` `serve/deploy/sign_transcript.py:57-61`). The
nonce is a CSPRNG `secrets.token_hex(16)` (`[INTERNAL]` `serve/deploy/sign_transcript.py:89`), and an
unfilled `<placeholder>` clearance-id is rejected fail-closed
(`[INTERNAL]` `serve/deploy/sign_transcript.py:77-80`).

Keys are minted by `gen-signing-key.sh` — "RUN ONCE, IN CUSTODY, ON A TRUSTED HOST" — which writes
the private key to a `0600` PEM outside the repo and the public key to the committed path
`serve/deploy/keys/…`, refusing to overwrite an existing private key
(`[INTERNAL]` `serve/deploy/gen-signing-key.sh:2-6`, `18-21`, `39`); it recommends importing the
private key into the macOS Keychain / an HSM / systemd-creds and deleting the on-disk copy
(`[INTERNAL]` `serve/deploy/gen-signing-key.sh:11-12`, `45`). Batch signing (`sign-all-transcripts.sh`)
runs on target under a recorded C-5 clearance, skips any transcript that already has a sidecar, and
directs the operator to `verify-signed-battery.sh`
(`[INTERNAL]` `serve/deploy/sign-all-transcripts.sh:2-4`, `22-32`). In-repo verification renders the
signed battery: "A gate greens ONLY when its transcript carries a valid Ed25519 signature verified
against the committed public key," and with no key or no signed transcripts it prints "0 green — the
honest state" and reaffirms "T6 + host-as-TCB stay bounded, never closed"
(`[INTERNAL]` `serve/deploy/verify-signed-battery.sh:4-7`).

## 5. The GV1 + OP2 custody chain

`serve/deploy/gv1-op2-custody-runbook.md` is the one-time custody setup that unblocks **GV1** (the
decision-signing key) and **OP2** (the backend credential) together on a single Linux host with
systemd 257, `systemd-creds`, and a usable TPM2
(`[INTERNAL]` `serve/deploy/gv1-op2-custody-runbook.md:1-11`). Every command is root; the host has
no passwordless sudo, so credential sealing is a service-manager op "the agent user cannot perform,"
and sealing a real credential first needs a recorded PROVISIONAL C-5 clearance
(`[INTERNAL]` `serve/deploy/gv1-op2-custody-runbook.md:8-10`).

The mechanism: both the GV1 signing key and the OP2 model-API credential are sealed with
`systemd-creds encrypt --with-key=tpm2+host` into `/etc/baseagent/creds` (0700), and the plaintext
environment is unset afterward (`[INTERNAL]` `serve/deploy/gv1-op2-custody-runbook.md:19-37`); the
blobs are "TPM-sealed ciphertext — safe at rest on this host, useless off it"
(`[INTERNAL]` `serve/deploy/gv1-op2-custody-runbook.md:39`). Units mount them with
`LoadCredentialEncrypted=` (not plaintext `LoadCredential=`), and OP2 is read per call via
`serve.secrets_providers.SystemdCredsProvider` resolving `$CREDENTIALS_DIRECTORY/model-api-key`
fail-closed (`[INTERNAL]` `serve/deploy/gv1-op2-custody-runbook.md:41-53`) — the exact provider
grounded in component 02 §6. Governance is then activated by writing
`references/agent-privilege.json` with `{"enforce_decision_signing": true}` so an absent switch
fails **closed** (`[INTERNAL]` `serve/deploy/gv1-op2-custody-runbook.md:70-80`).

**Two custody limits, stated.** GV1 decision-signing is **symmetric HMAC**, so "custody is the whole
control" and sealing "does not make the HMAC gate non-repudiable — symmetric key"
(`[INTERNAL]` `serve/deploy/gv1-op2-custody-runbook.md:84-85`); this is deliberately different from
the **asymmetric** Ed25519 *transcript* signing of §3, where the in-repo verifier needs no secret.
And custody does not remove the secret from the agent's **address space** — that is OP4's per-tenant
WASM (W8) — nor does it close T6 or host-as-TCB: "Both stay ⛔ bounded, never closed"
(`[INTERNAL]` `serve/deploy/gv1-op2-custody-runbook.md:82-86`).

## 6. The off-box ledger — fail-closed shipping without a hash-chain

`serve/deploy/ledger_sink.py` is a "Real out-of-process `LedgerSink` … [that] ships audit rows over
a socket to a SEPARATE collector process," so events "genuinely leave the exporter's address space
(unlike `InMemoryLedgerSink`)" (`[INTERNAL]` `serve/deploy/ledger_sink.py:1-2`). Its integrity
property is **fail-closed at-least-once shipping**: `SocketLedgerSink.emit` raises on any
socket/framing/ack error so the exporter's cursor advances only over acknowledged events, and an
accepted-count outside `0..len(events)` is rejected as a protocol violation
(`[INTERNAL]` `serve/deploy/ledger_sink.py:6-13`, `35-37`, `74-75`). The exporter cursor logic that
consumes this (re-shipping the tail on a partial ack) is `serve/telemetry.py`'s `LedgerExporter`
(`[INTERNAL]` `serve/telemetry.py:100-122`; component 02 §7), and `tel_capture.py` proves the three
phases — fail-closed when the collector is down, at-least-once when up, and no-drop/no-dup across a
mid-flight outage — on a real kernel (`[INTERNAL]` `serve/deploy/tel_capture.py:1-12`, `90-145`).

The important honesty here is what the ledger is **not**. The reference collector opens the sink
file in append mode and writes each event as a JSON line with **no chaining, no MAC, and no sequence
integrity** (`[INTERNAL]` `serve/deploy/ledger_sink.py:91-93`); it is "NOT a production log system:
no auth, no retention policy, no central aggregation"
(`[INTERNAL]` `serve/deploy/ledger_sink.py:18-20`), and "shipping audit rows off-box does not close"
T6 or host-as-TCB (`[INTERNAL]` `serve/deploy/ledger_sink.py:20-21`). Measured against the
tamper-**evident** ideal — a Merkle history tree giving O(log n) membership and consistency proofs
kept honest by auditors (Crosby and Wallach 2009) — the serve ledger is append-only and fail-closed
but not cryptographically tamper-evident; production is expected to point `SocketLedgerSink` at a
real SIEM/OpenTelemetry collector with TLS and auth in front
(`[INTERNAL]` `serve/deploy/ledger_sink.py:15-21`). The signed-transcript mechanism of §3 is what
supplies cryptographic tamper-evidence, and only for the acceptance-battery captures, not for the
live event stream.

## 7. Summary

Custody in the serve plane is layered and candid. App-tier audit is a durable, canonical,
sorted-key record of host decisions that cannot see around a reflection bypass. Acceptance
transcripts get real asymmetric (Ed25519) signatures over a hash + clearance + nonce, verifiable
in-repo with only a public key, proving an authentic past capture but not present security. A
symmetric-HMAC GV1 key and a TPM-sealed OP2 credential are held in operator custody, with custody —
not non-repudiation — as the control. And the off-box ledger ships fail-closed and at-least-once but
without a hash-chain, deferring true tamper-evidence to a production SIEM. Across all of it, the code
refuses to overstate: signing is not re-verification, custody is not address-space exclusion, and
neither closes T6 or host-as-TCB.

## References

> Each entry is on a single line and ends with its source link (URL/DOI), copied from
> `references/bibliography.bib`, per `docs/citation-claim-audit-protocol.md` Dimension A.

Bernstein, Daniel J., Niels Duif, Tanja Lange, Peter Schwabe, and Bo-Yin Yang. 2012. "High-Speed High-Security Signatures." *Journal of Cryptographic Engineering* 2 (2): 77–89. https://doi.org/10.1007/s13389-012-0027-1

Crosby, Scott A., and Dan S. Wallach. 2009. "Efficient Data Structures for Tamper-Evident Logging." *18th USENIX Security Symposium*, 317–334. https://www.usenix.org/conference/usenixsecurity09/technical-sessions/presentation/efficient-data-structures-tamper-evident

Haber, Stuart, and W. Scott Stornetta. 1991. "How to Time-Stamp a Digital Document." *Journal of Cryptology* 3 (2): 99–111. https://doi.org/10.1007/BF00196791
