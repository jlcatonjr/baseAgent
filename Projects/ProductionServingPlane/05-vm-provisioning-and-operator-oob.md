# 05 — VM Provisioning and Operator Out-of-Band Deployment

**Project:** `Projects/ProductionServingPlane/` (baseAgent P2) · **Author:** Claude (Opus 4.8,
ResearchTeam roles) · **Created:** 2026-09-07
**Grounding discipline:** every baseAgent claim is `[INTERNAL]` with a verified `file:line`.

Producing deliverable; emitted in full.

## 1. Why deployment is operator-out-of-band

The serve plane's real boundary (per-tenant WASM under a Linux OS sandbox, component 03) cannot be
stood up from inside the authoring environment, and the repository is explicit about the two
reasons. First, the gap the macOS host cannot fill is precisely "**a real Component-Model runtime
with resource limits (`wasmtime`)** and **a real OS sandbox (`deny network*` + syscall/filesystem
confinement)** … **Linux removes that blocker**" (`[INTERNAL]` `docs/production-deployment-spec.md:1-12`).
Second, and more subtle, is a key-custody argument: "A signing key in a shell that launches an
agent is readable by any in-session Bash agent. **Never** `export`/`source` a signing key into an
agent's shell … The OS sandbox does **not** protect the key (it denies file writes, not `env`
readout)" (`[INTERNAL]` `docs/track1-security-enforcement-runbook.md:5-6`). Together these make
provisioning, credential sealing, and gate capture **operator-OOB**: root-requiring, on-target
steps the in-session sandbox cannot and must not perform.

The operating model that results is a **two-host / two-VM** arrangement: the macOS host has
internet, holds the GV1 signing key in the Keychain, and runs `limactl` and the local backend; the
Lima VM (`baseagent-vm`, Ubuntu 25.10, no outbound internet) runs the Linux-kernel gates. The
in-session Claude sandbox blocks the network installs, `$HOME` writes, and `limactl` hostagent
socket that provisioning needs (`[INTERNAL]` `docs/operator-oob-runbook.md:1-10`;
`serve/deploy/op1-op2-golive-lima.sh:1-11`).

## 2. Provisioning the VM

`serve/deploy/lima-baseagent-vm.yaml` recreates the development VM turnkey via
`limactl create --name baseagent-vm serve/deploy/lima-baseagent-vm.yaml && limactl start
baseagent-vm` (`[INTERNAL]` `serve/deploy/lima-baseagent-vm.yaml:1-3`). It provisions Ubuntu 25.10
arm64 (`[INTERNAL]` `serve/deploy/lima-baseagent-vm.yaml:4-6`) with 4 CPUs, 16 GiB RAM, 40 GiB disk
(`[INTERNAL]` `serve/deploy/lima-baseagent-vm.yaml:7-9`). Two design decisions matter for the
security posture: only `~/.ssh` is mounted and it is **read-only** (`writable: false`), and the
baseAgent repo is deliberately **not** mounted — "a clean clone inside the VM avoids macOS
filesystem semantics" (`[INTERNAL]` `serve/deploy/lima-baseagent-vm.yaml:10-13`). System
provisioning installs the Linux-kernel toolchain the boundary needs — `bubblewrap nftables
libnftables1`, `systemd dbus`, `iproute2`, plus build and Python packages — with **no version
pins** (`[INTERNAL]` `serve/deploy/lima-baseagent-vm.yaml:24-40`).

The `wasmtime` runtime is added separately, and here the report must be careful about pinning.
Transcripts and the resource-limit crate use a **pinned wasmtime 48.0.1**
(`[INTERNAL]` `serve/deploy/acceptance_battery.py:289`, `407`; `serve/deploy/host-build-wtlimits.sh:33-35`),
but the *installer scripts* fetch **latest/unpinned** from wasmtime.dev and the GitHub releases API
(`[INTERNAL]` `serve/deploy/ubuntu-setup.sh:25-28`; `serve/deploy/host-provision-wasmtime.sh:14-21`),
and the Lima yaml provisioning does not install wasmtime at all (it is added later via
`cargo install wasmtime-cli`, `[INTERNAL]` `docs/lima-vm-agentic-protocol.md:278-286`). This
inconsistency — pinned evidence, unpinned installers — is a supply-chain gap worth flagging (see
STATUS UNVERIFIED items). `ubuntu-setup.sh` itself runs Parts A+B: verify the reference test suite,
install the toolchain, and run every on-target gate runner, while "Part C (the production
build-out) is manual + decision-gated," and it "Closes nothing — T6/host-TCB stay permanent"
(`[INTERNAL]` `serve/deploy/ubuntu-setup.sh:2-6`).

## 3. The per-tenant supervisor and the OOB seam

`serve/deploy/supervisor.py` is the OP4 per-tenant instance supervisor, and — like every serve
module — it "isolates nothing" (`[INTERNAL]` `serve/deploy/supervisor.py:3`). What real isolation
would be is spelled out: "one sandboxed wasmtime process per tenant, each in its own netns +
cgroup, stood up by the `linux-e2e` recipe (`systemd-run --scope -p MemoryMax` + `unshare -rn` +
`component-host`) on a real Linux host with root — that is the `SystemdWasmtimeProvisioner`, and it
is **operator-OOB**" (`[INTERNAL]` `serve/deploy/supervisor.py:6-9`).

The design cleanly separates a *tested, pure* supervisor from the *untested, OOB* provisioning. The
supervisor drives a per-tenant lifecycle `REQUESTED → PROVISIONED → RUNNING → SERVING → DRAINING →
TORNDOWN` with a fail-closed transition table
(`[INTERNAL]` `serve/deploy/supervisor.py:68-86`) and emits a `RestartDecision` but "never performs
it. Acting on it is operator-OOB" (`[INTERNAL]` `serve/deploy/supervisor.py:89-95`). The
`InstanceProvisioner` protocol is annotated "**THIS INTERFACE IS THE OPERATOR-OOB BOUNDARY**," with
`provision`/`spawn`/`drain`/`teardown` each marked OOB
(`[INTERNAL]` `serve/deploy/supervisor.py:124-158`). A `FakeProvisioner` records calls in-session
and "proves the SUPERVISOR is correct; it proves NOTHING about real isolation"
(`[INTERNAL]` `serve/deploy/supervisor.py:179-180`), while the real
`SystemdWasmtimeProvisioner` emits argv like `systemd-run --scope --unit baseagent-<slug> -p
MemoryMax=<mb>M -p NoNewPrivileges=yes -- ip netns exec <slug> <component_host>` and shells out only
on target with `execute=True` (`[INTERNAL]` `serve/deploy/supervisor.py:242-245`, `260-277`). This
is where component 02's tenancy `deregister` seam (`serve/tenancy.py:34-37`) meets a real kernel:
one `wasmtime` instance per tenant is what turns the WASI "no ambient authority" principle
(WebAssembly WASI Subgroup 2019) into an enforced per-tenant boundary.

## 4. The acceptance battery — 13 gates, zero green in-session by design

`serve/deploy/acceptance_battery.py` is the consolidated OP7 battery — "REFERENCE / DEFINITIONS,
NOT A DEPLOY. A clean local run is NOT a passed on-target battery"
(`[INTERNAL]` `serve/deploy/acceptance_battery.py:1-3`). Its honest rule matches the egress gate
runner (component 03): a gate is green only when the probe passed **and** a non-empty transcript was
captured on a real target, so in-session **zero** gates are green by design
(`[INTERNAL]` `serve/deploy/acceptance_battery.py:25-32`). The thirteen enumerated gates
(`[INTERNAL]` `serve/deploy/acceptance_battery.py:128-148`, `161-219`) span the whole plane:

- **Layer C** — `LC-T5-netns-deny`, `LC-T1T4-fs-confinement`, `LC-DoS-cgroup-memcap`,
  `LC-no-new-privs`.
- **Runtime limits** — `WT-fuel-runaway-trapped`, `WT-memory-bomb-contained`.
- **Egress** — `EG-G1-deny-by-default`, `EG-G2-only-proxy-reachable`, `EG-G3-proxy-controls-trip`,
  and `EG-G4-key-isolation` (record-only, "W8 address-space is OOB").
- **Serving / telemetry / supply chain** — `SV-per-tenant-isolation`, `TEL-ledger-export-live`,
  `SC-verify-pins`.

The battery variants report the real, differing counts honestly: `insession_battery()` is all
pending (`[INTERNAL]` `serve/deploy/acceptance_battery.py:262-266`); the recorded `testLinux`
transcripts (captured 2026-08-29, TEL 2026-08-31) reach **12/13** green with only G4 pending
(`[INTERNAL]` `serve/deploy/acceptance_battery.py:338-345`); the signed path is "11/13 green,
clearance-bound" (`[INTERNAL]` `serve/deploy/acceptance_battery.py:374-384`); and the Lima
transcripts reach **11/13** — TEL pending on a real sink, EG-G4 permanent
(`[INTERNAL]` `docs/lima-vm-agentic-protocol.md:751-762`). The private signing key is
operator-custody; only the public key `serve/deploy/keys/transcript-signing.ed25519.pub` is in the
repo (`[INTERNAL]` `serve/deploy/acceptance_battery.py:274-275`; component 04).

## 5. The go-live procedure and the GV/OP role structure

Go-live is governed, ordered, and signature-gated. The authoritative ordering is **`GV1 → OP4 →
OP1/OP2 → OP5 → OP3 → OP7 → OP6`** — "note OP4 precedes OP1/OP2" — owned by
`docs/partC-operator-decisions.md` and merely checklisted in
`op1-op2-golive-checklist.md` (`[INTERNAL]` `serve/deploy/op1-op2-golive-checklist.md:1-9`,
`4-5`). The roles: **GV1** is decision-signing key activation/custody; **OP1** the sole-egress
proxy; **OP2** the secrets broker/credential custody; **OP4** per-tenant orchestration (first);
**OP5** telemetry; **OP7** the acceptance battery; **OP6** the real backend go-live. (The task
brief's "GV2" does not appear in these files; only GV1 is present — flagged in STATUS.)

The Linux-target driver `op1-op2-golive.sh` is dry-run by default; `--apply` is "HARD-GATED on a
SIGNED C-5 row actually present in the ledger"
(`[INTERNAL]` `serve/deploy/op1-op2-golive.sh:1-19`). Its `apply` stage blocks unless
`signed_c5_present()` finds a non-empty signature column in
`references/security-decisions.log.csv`, then requires root and runs
`sudo serve/deploy/egress-netns-wiring.sh --apply`
(`[INTERNAL]` `serve/deploy/op1-op2-golive.sh:34-38`, `58-74`); its `gates` stage writes a
`<date>-op1-op2-golive.txt` transcript and reaffirms "A clean run is well-formed, NOT proof (R2). T6
stays bounded; G4/W8 remain OOB" (`[INTERNAL]` `serve/deploy/op1-op2-golive.sh:76-86`). The macOS
closeout driver `op1-op2-golive-lima.sh` runs "in YOUR terminal (NOT the Claude sandbox — the
sandbox blocks limactl's hostagent socket)," authors a signed C-5 row using the GV1 key from the
macOS Keychain service `baseagent-decision-key`, and captures the egress gates inside the Lima VM
(`[INTERNAL]` `serve/deploy/op1-op2-golive-lima.sh:1-11`, `26`, `57-101`). The checklist's "hard
gate" is unambiguous: the signed C-5 requires operator key custody (Keychain, or systemd-creds +
TPM2), and "in-repo GV1 work does NOT mint a signature"
(`[INTERNAL]` `serve/deploy/op1-op2-golive-checklist.md:32-36`).

## 6. The sanctioned LLM endpoint and the one egress rule

`docs/live-openrouter-vm-runbook.md` documents live-LLM runs on the Linux VM via "Goose →
OpenRouter `qwen/qwen3.8-flash`" (`[INTERNAL]` `docs/live-openrouter-vm-runbook.md:1-4`,
`40-46`). The load-bearing operational fact is the single egress rule: "`--egress host`, never
`--egress proxy`," because OpenRouter needs real egress to `openrouter.ai`, whereas the
`baseagent-egress` netns permits only `127.0.0.1:8443` and the reference proxy forwards nothing, so
a proxy-confined run 100%-degrades (`[INTERNAL]` `docs/live-openrouter-vm-runbook.md:17-32`;
`serve/deploy/egress_proxy.py:43`). `--egress host` is filesystem/read/NoNewPrivs-confined but
egress-open — a deliberate, warned opt-in reported as `confine_egress=host`
(`[INTERNAL]` `docs/live-openrouter-vm-runbook.md:24-26`). The API key is injected per-session from
operator custody, "never committed/echoed"
(`[INTERNAL]` `docs/live-openrouter-vm-runbook.md:48-53`), and no in-repo root-netns forwarder for
an egress-confined OpenRouter run exists yet — it "must be written from scratch," alongside the
actual spend run and secret injection, all operator-OOB
(`[INTERNAL]` `docs/live-openrouter-vm-runbook.md:111-115`). This runbook is the concrete instance
of T6 as a live surface: the sanctioned endpoint is a real bidirectional path that the boundary
must let through, which is exactly why T6 is bounded and never closed (component 03, 06).

## 7. The target production architecture

For completeness, `docs/production-deployment-spec.md` sketches the on-target per-tenant model the
above builds toward: a client reaches a request gateway ([A]); each tenant runs as one sandboxed
process = an OS sandbox (user-ns + seccomp-bpf + Landlock + net-ns + cgroup v2) wrapping a
`wasmtime` host ([B]/[C]); the only reachable outbound host is the egress proxy ([D]) that holds the
API key; everything else is denied (`[INTERNAL]` `docs/production-deployment-spec.md:36-57`). The
secrets broker ([F]) injects the key "from systemd-credentials/Vault/age into proxy+host, **never**
into agent env/address space" (`[INTERNAL]` `docs/production-deployment-spec.md:119-124`) — the W8
property component 04 identified as still-open (EG-G4). The spec's own safety rule is to build and
run every gate in a disposable non-prod Linux env first, never on prod, and to require each gate to
fail-closed before its layer is trusted
(`[INTERNAL]` `docs/production-deployment-spec.md:160-166`). Notably, this spec names Landlock and
seccomp-bpf as target primitives even though the *executed* gate scripts to date use
bwrap/netns/cgroup/nftables/NoNewPrivs — a target-vs-implemented distinction worth preserving.

## 8. Summary

Deployment is a disciplined, signature-gated, operator-out-of-band procedure. A Lima VM provisions
a clean Ubuntu 25.10 target with the Linux-kernel toolchain (repo unmounted, `~/.ssh` read-only);
`wasmtime` runs the resource-limit gates (pinned 48.0.1 in evidence, unpinned in installers); a pure
supervisor drives a per-tenant lifecycle across an explicit OOB provisioning seam; a 13-gate
acceptance battery refuses to green anything without an on-target transcript (12/13 on `testLinux`,
11/13 on Lima, G4 permanently record-only); and go-live is hard-gated on a signed C-5 clearance
authored from an operator-custody key. The sanctioned LLM endpoint is reached with egress
deliberately open, making T6 a live surface by construction. Enforcement lives on Linux; on the
authoring macOS host these are blueprints and captures, not an enforced boundary.

## References

> Each entry is on a single line and ends with its source link (URL/DOI), copied from
> `references/bibliography.bib`, per `docs/citation-claim-audit-protocol.md` Dimension A.

WebAssembly WASI Subgroup. 2019. "WASI Design Principles." https://github.com/WebAssembly/WASI/blob/main/docs/DesignPrinciples.md
