# Residuals register — the PERMANENT ⛔ ceilings

> **Status legend.** ⛔ = **bounded, never closed.** A residual on this register is a channel or
> trust assumption that the four-layer architecture (`Projects/CapabilityArchitecture/03-architecture-spec.md`)
> **cannot eliminate**. It is held small by controls and watched by monitoring — it is *never*
> "closed," "eliminated," "resolved," "fully mitigated," "no longer a risk," or "fully secure."
> Any deliverable that attaches one of those words to a residual below is a bug; the lint
> `scripts/check_no_closed_residual.py` fails the build when it happens.

This register is the standing, single-page record of the two residuals that stay ⛔ **by design**
even after every buildable layer is demonstrated on Linux. It exists so nothing is buried and so
the honest ceiling travels with the architecture rather than being re-argued each release.

Sources: `Projects/CapabilityArchitecture/03-architecture-spec.md` §5.1 (T6) and §6 (residuals and
honest ceilings); `docs/production-deployment-spec.md` (T1–T6 threat table + residuals);
`wasm/boundary-evidence.md`; `serve/deploy/README.md`.

**What is legitimately closed (for contrast, and NOT on this register):** on Linux, T1 (fs-write
escape), T4 (lateral sibling read), and T5 (open egress) are closed by the Layer-C OS sandbox, and
DoS (cpu/mem) is closed by wasmtime fuel/epoch + cgroup v2 — all demonstrated
(`serve/deploy/README.md`, `docs/production-deployment-spec.md` threat table). Those closures are
correct and stay off this register. Only T6 and host-as-TCB are permanent.

---

## R1 — T6: exfiltration *through* the one sanctioned LLM endpoint  ⛔

**Precise statement.** The single sanctioned egress (the one LLM endpoint baseAgent *must* allow so
the agent can call its model at all) is a **bidirectional channel**. An adversarial modeled agent
can **encode data into the prompts and tool-arguments it sends**, and read data back out of
responses. This is the exfiltration channel that Layers A–D **cannot close**
(`03-architecture-spec.md` §5.1; threat-table row T6 in `docs/production-deployment-spec.md`).

**Why it cannot be closed.** Closing it means denying the endpoint — which denies the agent its
model, i.e. denies the product's reason to exist. The channel must stay **open** for the agent to
function; therefore the exfiltration capability it carries is irreducible. Every network layer above
it (`deny network*` default + one-endpoint allow-list) reduces egress to *this* endpoint but cannot
make *this* endpoint safe from encoded payloads. "Confined" here means *fs-confined +
sibling-read-excluded + network-default-denied-to-one-endpoint* — **not** "cannot exfiltrate."

**Current bound (never a closure).** Held small at the **egress proxy — this control lives in
Plan A's egress plane** (`[D]` in `docs/production-deployment-spec.md`; the concrete controls are
specified for Plan A in `docs/specs/t6-bounding.spec.md`):
- single-endpoint allow-list (the proxy is the only reachable host; it holds the API key);
- outbound **DLP** screening of prompts/tool-args for secrets and policy-violating payloads
  (the real network-boundary home of `serve/egress.py`'s scan logic);
- **rate and size** caps (bounding the channel's bandwidth);
- **OWASP-LLM** outbound prompt-injection / disclosure screening (`OWASP-LLM-2025`: LLM01 Prompt
  Injection, LLM02 Sensitive Information Disclosure, LLM06 Excessive Agency);
- anomaly detection on prompt/response volume + entropy.
A determined agent can still encode data into *legitimate-looking* prompts; the bound raises the
cost and shrinks the bandwidth — it does not remove the channel.

**How it is monitored.** Proxy telemetry shipped to the audit/observability sink (`[G]`): DLP hits,
rate/size trips, injection-screen blocks, and volume/entropy anomalies, with alerting on each. The
append-only audit ledger (`serve/store.py`) records outbound decisions. Absence of alerts is **not**
evidence of no exfiltration — only evidence the bound held within its detection envelope.

**Owner.** Egress-plane / platform-security owner (Plan A egress proxy `[D]` + telemetry `[G]`).

**Review cadence.** Every release, and on any change to the allow-listed endpoint, the DLP ruleset,
the rate/size caps, or the OWASP-LLM screening. Re-affirm ⛔ status; never downgrade to closed.

---

## R2 — host-as-TCB: the trusted host is the irreducible trust root  ⛔

**Precise statement.** Every layer — Layer A in-process ocap, Layer B WASM/WASI confinement,
Layer C OS sandbox, Layer D egress plane — is instantiated and wired **by the host**. A **mis-wired
or compromised host defeats everything** (`docs/production-deployment-spec.md`;
`03-architecture-spec.md` §6.4, where **mis-wiring is the named failure mode**). The host (kernel,
sandbox profile, wasmtime embedding, mediation wiring, proxy config, secrets broker) is the
**trusted computing base**; the architecture confines the *guest*, not the host that runs it.

**Why it cannot be closed.** Confinement is always relative to a trust root. Something must apply
the sandbox profile, grant the WASI capabilities, embed the runtime, and route egress — and whatever
does that is, by definition, trusted. You can **minimize** the TCB and **verify** its wiring, but you
cannot remove the trust root without introducing a new one. A boundary is only as good as its
instantiation (`03-architecture-spec.md` §6.4, §6.5).

**Current bound (never a closure).** Held small by, and specified for Plan A in
`docs/specs/host-tcb-hardening.spec.md`:
- **minimal TCB** — smallest host surface: the C component (tightest import surface,
  `wasm/boundary-evidence.md`), least-privilege host process, no ambient authority handed in;
- **wiring-verification tests** — verify the boundary is actually instantiated as specified
  (`GOOSE_SANDBOX`/sandbox-profile enforcement in the exact build, WASI grant = none beyond the 4
  caps, mediation fail-closed, net-ns deny-network in force, proxy on) *before* trust — the §6.4
  verification debt;
- **integrity monitoring** of the boundary configuration (sandbox profile, WASI grants, mediation
  wiring, proxy allow-list, cgroup/limits) so drift or tampering is detected.
- **Linux augmented-Goose outside-in boundary (bound, not a closure).** On Linux, agentteams emits no
  Goose OS profile, so baseAgent supplies the boundary itself: `serve/deploy/confine-run.sh` wraps
  `goose run` (and any agentic provider) in bwrap read-only-root + `--unshare-net` + NoNewPrivs +
  credential/sibling read-exclusion. Enforcement — not just wiring — is re-proven on-target by the
  deny test (`serve/deploy/layerc-escape-tests.sh` gates [5][6]): write-outside-scratch, sibling/
  credential read, and the real `goose` process's raw egress are all denied on this kernel + Goose
  build. **Still open, never closed:** the *functional* egress-confined run is the OP1 sole-proxy
  path (root + applied netns, operator-OOB); **seccomp-bpf + Landlock** syscall-filtering is a
  further hardening layer not yet added; and T6 exfil through the sanctioned endpoint remains R1.
  The provider-agnostic launcher `serve/deploy/confine-run.sh` OS-dispatches; on **macOS** it uses
  `sandbox-exec` with a generated Seatbelt profile. The macOS **reference build** of the launcher passed an unnested
  deny test on 2026-09-01 (7 pass, 0 fail, 3 honest N/A; `docs/runbooks/confine-run-macos.md`); the committed
  `serve/deploy/confine-run.sh` is an older agentteams emission than the current one and was not itself re-tested
  (its replacement is planned for the release after 1.0, with the deny tests re-run on both OSes). The `confine`
  axis (independent of the Goose harness) never *claims* confinement the on-target deny test has not
  established for that OS + build.

**How it is monitored.** Integrity monitoring / attestation of the boundary config with alerting on
drift; the acceptance gates re-run as escape tests (each must **fail closed**) before every
gate-lift, per the recorded gate-lift + signed-decision flow (`serve/deploy/README.md`).

**Owner.** Deploy / platform owner (host build, sandbox wiring, gate-lift authority).

**Review cadence.** Every deploy and every change to the host build, sandbox profile, WASI grant,
mediation wiring, or runtime version — plus the standing release review. Re-affirm ⛔; never
downgrade to closed.

---

## Register invariants

1. Both entries stay ⛔ **permanent**. No release, waiver, or new evidence moves them off this
   register; new evidence only tightens the *bound* or the *monitoring*.
2. The bound is **never** a closure. Bounding controls reduce bandwidth and raise cost; they do not
   eliminate the channel (R1) or remove the trust root (R2).
3. `scripts/check_no_closed_residual.py` enforces invariant 2 mechanically across `docs/` and the
   repo's `*.md`; `tests/test_no_closed_residual.py` guards the lint itself.
