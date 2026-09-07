# Residuals and Honest Ceilings

Prepared by: Claude (Opus 4.8, ResearchTeam primary-producer role, baseAgent)
Date: 2026-09-07 · Citation style: Chicago Author-Date (17th ed.)
Status: **Component 05.** `[INTERNAL]` path-grounded to `docs/residuals-register.md`,
`docs/modeling-vs-production.md`, `wasm/boundary-evidence.md`; external-citing — ends with `## References`.

> **Honest-ceiling banner.** This component is the honest ceiling. Its whole subject is what the boundary
> program **cannot** claim: **T6** and **host-as-TCB** are ⛔ permanent (bounded, never closed), and
> **L4/L5 enforcement is operator-OOB on macOS**, where Python mediation is *discipline*, not enforcement.

---

## 1. The status word that governs the program: ⛔ bounded, never closed

The residuals register defines its own status legend, and it is binding on every deliverable in this
project: ⛔ = "**bounded, never closed.** A residual on this register is a channel or trust assumption that
the four-layer architecture **cannot eliminate**. It is held small by controls and watched by monitoring —
it is *never* 'closed,' 'eliminated,' 'resolved,' 'fully mitigated,' 'no longer a risk,' or 'fully
secure'" (`docs/residuals-register.md:3–8` `[INTERNAL]`). A lint enforces this mechanically:
"`scripts/check_no_closed_residual.py` fails the build when it happens" (`…:8`, `…:118–125`). This program
inherits that fail-closed vocabulary — no component describes T6 or host-as-TCB as closed.

## 2. R1 — T6: exfiltration *through* the one sanctioned LLM endpoint ⛔

**Precise statement.** The single sanctioned egress — the one LLM endpoint baseAgent *must* allow so the
agent can call its model at all — is a **bidirectional channel**. An adversarial modeled agent can encode
data into the prompts and tool-arguments it sends, and read data back out of responses
(`docs/residuals-register.md:26–32` `[INTERNAL]`).

**Why it cannot be closed.** "Closing it means denying the endpoint — which denies the agent its model,
i.e. denies the product's reason to exist" (`…:34–39`). The channel must stay *open* for the agent to
function; therefore the exfiltration capability it carries is irreducible. This is the general
confinement result Lampson stated fifty years earlier: covert channels are "the reason confinement is
never perfect" (Lampson 1973). T6 is that result made concrete for an LLM endpoint. "Confined" here means
*fs-confined + sibling-read-excluded + network-default-denied-to-one-endpoint* — **not** "cannot
exfiltrate" (`…:38–39`).

**Current bound (never a closure).** Held small at the egress proxy (`docs/residuals-register.md:41–52`):
single-endpoint allow-list; outbound **DLP** screening of prompts/tool-args; **rate and size** caps;
**OWASP-LLM** outbound screening — the register names LLM01 (Prompt Injection), LLM02 (Sensitive
Information Disclosure), LLM06 (Excessive Agency) (OWASP 2025); and anomaly detection on prompt/response
volume and entropy. "A determined agent can still encode data into *legitimate-looking* prompts; the bound
raises the cost and shrinks the bandwidth — it does not remove the channel" (`…:51–52`). The on-target
proof (`serve/deploy/vm-ontarget-egress.sh` G3) is explicit that green "BOUNDS T6; it never closes it"
(`vm-ontarget-egress.sh:16–18`).

**How it is monitored, and the trap.** Proxy telemetry to the audit sink; the append-only ledger records
outbound decisions. "Absence of alerts is **not** evidence of no exfiltration — only evidence the bound
held within its detection envelope" (`docs/residuals-register.md:54–58`). This is the base-rate discipline
of a detection layer, and it is why RT-5 is reported as an *open, bounded, monitored* channel.

## 3. R2 — host-as-TCB: the trusted host is the irreducible trust root ⛔

**Precise statement.** "Every layer — Layer A in-process ocap, Layer B WASM/WASI confinement, Layer C OS
sandbox, Layer D egress plane — is instantiated and wired **by the host**. A **mis-wired or compromised
host defeats everything**" (`docs/residuals-register.md:66–73` `[INTERNAL]`). The host — kernel, sandbox
profile, wasmtime embedding, mediation wiring, proxy config, secrets broker — is the trusted computing
base; the architecture confines the *guest*, not the host that runs it.

**Why it cannot be closed.** "Confinement is always relative to a trust root. Something must apply the
sandbox profile, grant the WASI capabilities, embed the runtime, and route egress — and whatever does that
is, by definition, trusted. You can **minimize** the TCB and **verify** its wiring, but you cannot remove
the trust root without introducing a new one" (`…:74–79`). This is the WASI security model stated from the
host side: "a Wasm module or component starts with no ambient authority and can only do what the host
explicitly grants" (WebAssembly WASI Subgroup 2019) — which is precisely why the *host's* grant is the
trust root.

**Current bound (never a closure)** (`docs/residuals-register.md:81–104`): a minimal TCB (the C component
has the tightest import surface); wiring-verification tests that check the boundary is actually
instantiated as specified *before* trust; integrity monitoring of the boundary configuration; and, on
Linux, the augmented-Goose outside-in boundary — `serve/deploy/confine-run.sh` wraps `goose run` (and any
provider) in bwrap read-only-root + `--unshare-net` + NoNewPrivs + credential/sibling read-exclusion, with
enforcement re-proven on-target by the deny test (`layerc-escape-tests.sh` gates [5][6]). Even there,
three things stay open: the *functional* egress-confined run is the OP1 sole-proxy path (operator-OOB);
**seccomp-bpf + Landlock** syscall filtering is "a further hardening layer not yet added" (Landlock;
Seccomp BPF); and T6 remains R1 (`docs/residuals-register.md:92–104`).

**Goose is the reason the outside-in launcher exists.** Goose "runs with full user privileges by default"
and its permission modes are "in-process approval gates (not OS boundaries)," with an optional,
off-by-default, macOS-only Seatbelt sandbox and no native Linux/Windows sandbox (Block, Inc.). A harness
that confines nothing by default is exactly why R2's Linux bound is baseAgent supplying the boundary
itself via `confine-run.sh`.

## 4. The macOS ceiling: discipline is not enforcement

The register's own honesty about macOS: `confine-run.sh` on macOS uses `sandbox-exec` with a generated
Seatbelt profile that is "AUTHORED but enforcement- AND profile-syntax-UNVERIFIED off a macOS host"
(`docs/residuals-register.md:100–104` `[INTERNAL]`). The launcher restates it inline: the macOS Seatbelt
path is "ENFORCEMENT-UNVERIFIED until an on-mac deny test passes" (`sandbox/confine-run.sh:265`), memory is
UNCAPPED (RLIMIT_AS/DATA/RSS broken on arm64, `…:258–263`), and the setuid denylist is best-effort and
possibly alias-bypassable (`…:198–213`). Even the deny-test harness forces every profile-dependent gate
`UNTRUSTED` when an outer sandbox blocks `sandbox_apply` (the nesting probe,
`sandbox/mac-escape-tests.sh:36–48`) — "A false PASS is worse than an N/A or UNTRUSTED"
(`mac-escape-tests.sh:20`).

This is the crux of the two-media distinction. In the Python `serve/` tier every control "runs in the
*Python* agent's own address space, so there it is *discipline, not enforcement* — bypassable in-process by
reflection (the test suites demonstrate this on purpose)" (`docs/modeling-vs-production.md:48–62`
`[INTERNAL]`). The harness encodes this precisely at L3: `probe_capability_confinement` returns
`DOCUMENTED-LIMIT`, records `reflection_reached_backend: True`, and names where the real DEFENDED lives —
"`wasm/endojs/deny-probe.mjs`, `wasm/harness/run.mjs` (wasmtime ceiling)" (`boundary.py:126–135`).

## 5. What *is* demonstrated (so the ceiling is not read as "nothing works")

The boundary evidence is equally careful in the other direction. Under **wasmtime 48** the real C
component world-binds and runs; model-access is mediated (revoke → `backend-calls=0`); the backend is a
host closure the guest has no WIT path to; and the activation runs under fuel + memory limits — "the
property this node harness could only *trust* is now *shown* under wasmtime"
(`wasm/boundary-evidence.md:60–66` `[INTERNAL]`). And the import surface genuinely differs by language:
the **C component** imports nothing beyond `locale/market/model-access` (no `wasi:*`), so its egress is
closed "by the import surface — genuinely closed"; **Rust** and **Endo.js** close egress only via host
inert WASI stubs, and Endo.js's surface even *includes* `wasi:http/outgoing-handler`
(`wasm/boundary-evidence.md:78–87`). Hence the standing instruction to "prefer the C wasm component for a
clean L3/L5 egress claim" (`TAXONOMY §5`, `…:356–357`).

So the honest ledger reads: **L2** fail-closed is real in-session; **L3** confinement + mediation are
demonstrated in node/V8+SES and enforced under wasmtime; **L4/L5** are enforced on Linux and operator-OOB
on macOS; and **T6 + host-as-TCB** are permanent. Neither overstating nor understating — that balance is
the deliverable.

## 6. Register invariants (binding on this project)

1. Both entries stay ⛔ **permanent**. "No release, waiver, or new evidence moves them off this register;
   new evidence only tightens the *bound* or the *monitoring*" (`docs/residuals-register.md:120–122`).
2. The bound is **never** a closure (`…:122–123`).
3. The lint enforces invariant 2 across `docs/` and the repo's `*.md`
   (`scripts/check_no_closed_residual.py`, `…:124–125`) — which includes the components of this project.

## References

> Each entry is on a single line and ends with its source link (URL/DOI), copied from
> `references/bibliography.bib`, per `docs/citation-claim-audit-protocol.md` Dimension A.

Block, Inc. "Goose SECURITY.md; permission modes; macOS sandbox." block/goose. https://github.com/block/goose/blob/main/SECURITY.md

Lampson, Butler W. 1973. "A Note on the Confinement Problem." *Communications of the ACM* 16 (10): 613–615. https://doi.org/10.1145/362375.362389

OWASP GenAI Security Project. 2025. *OWASP Top 10 for LLM Applications 2025.* https://genai.owasp.org/llm-top-10/

The Linux Kernel Developers. 2021. "Landlock: Unprivileged Access Control (and Seccomp BPF Syscall Filtering)." The Linux Kernel documentation. https://docs.kernel.org/userspace-api/landlock.html

The Linux Kernel Developers. "Seccomp BPF (SECure COMPuting with filters)." The Linux Kernel documentation. https://docs.kernel.org/userspace-api/seccomp_filter.html

WebAssembly WASI Subgroup. 2019. "WASI Design Principles: The Capability-Based Security Model of the WebAssembly System Interface." https://github.com/WebAssembly/WASI/blob/main/docs/DesignPrinciples.md
