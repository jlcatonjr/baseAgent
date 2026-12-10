# 03 — Egress Governance and Layer-C Enforcement

**Project:** `Projects/ProductionServingPlane/` (baseAgent P2) · **Author:** Claude (Opus 4.8,
ResearchTeam roles) · **Created:** 2026-09-07
**Grounding discipline:** every baseAgent claim is `[INTERNAL]` with a verified `file:line`.

Producing deliverable; emitted in full.

## 1. The two-tier egress story

Outbound data control in baseAgent is split between an **app-tier mediator** — Python code in the
agent's own address space that scans and rate-limits, but bounds nothing against an in-process
adversary — and a **Layer-C OS boundary** — a Linux network namespace and nftables ruleset that
forces the agent's sole egress through the mediator, and which is **operator-out-of-band (OOB)**
and Linux-only. Every file in this set repeats the thesis: the Python control is defense-in-depth
for cooperative code, the OS layer is the boundary, and the exfiltration threat **T6 is "bounded,
never closed."**

`serve/egress.py` states it directly: an in-process `MediatedBackend` "is **not a network egress
boundary** … Against the doc-03 adversary running in-process, this bounds NOTHING: the agent … can
open its own HTTP client, or reach `handle._manager._backend` by … reflection"
(`[INTERNAL]` `serve/egress.py:3-12`), and "`tests/test_serve.py` includes a bypass test that
egresses *without* going through this filter, on purpose"
(`[INTERNAL]` `serve/egress.py:11-12`).

## 2. App-tier mediation — `MediatedBackend` and `EgressGuard`

What the app tier *does* provide is "an allow-list of one backend, an outbound DLP scan …, a size
cap, and a token-bucket rate limit. All fail closed (a block raises `EgressBlocked`)"
(`[INTERNAL]` `serve/egress.py:14-17`).

`MediatedBackend.answer` enforces, in order, a **size cap**, then a **DLP scan**, then a **rate
limit**, then delegates to the wrapped backend
(`[INTERNAL]` `serve/egress.py:78-92`); defaults are `max_prompt_bytes=8192, rate_capacity=60,
rate_per_sec=1.0` (`[INTERNAL]` `serve/egress.py:70-71`). The DLP set, `default_dlp_patterns()`,
matches common credential shapes — AWS access-key, PEM private-key headers, OpenAI-style keys,
GitHub PATs, and Slack tokens (`[INTERNAL]` `serve/egress.py:33-42`). This is a single-backend
wrapper — the "allow-list of one backend" — so the *endpoint* allow-listing lives one layer out,
in `EgressGuard`.

`EgressGuard` (in `serve/deploy/egress_reference.py`) is "the egress-plane CONTROL POINT (Plan A /
A1), reference" (`[INTERNAL]` `serve/deploy/egress_reference.py:1-2`). Its `check(endpoint,
payload)` makes the outbound decision in order (`[INTERNAL]` `serve/deploy/egress_reference.py:35-49`):

1. **Endpoint allow-of-one** — `if endpoint != self.allowed_endpoint:` raises
   `EgressBlocked("endpoint not allow-listed …")` (`[INTERNAL]`
   `serve/deploy/egress_reference.py:37-39`). This is the "one sanctioned endpoint."
2. Size cap (`[INTERNAL]` `serve/deploy/egress_reference.py:40-42`).
3. DLP scan, reusing `default_dlp_patterns` imported from `serve.egress`
   (`[INTERNAL]` `serve/deploy/egress_reference.py:17`, `43-46`).
4. Rate limit (`[INTERNAL]` `serve/deploy/egress_reference.py:47-49`).

The guard's own header is explicit that it is "REFERENCE / BLUEPRINT, NOT A NETWORK BOUNDARY … only
a *boundary* when the OS layer (**Layer C: a network namespace / nftables `deny network*` except
this proxy**) forces the agent's sole egress through it — that OS wiring is **operator-OOB**"
(`[INTERNAL]` `serve/deploy/egress_reference.py:3-8`).

`EgressProxy` (`serve/deploy/egress_proxy.py`) wraps the guard as the "single choke point a real
forward proxy would run," counting `allowed`/`denied`, re-raising `EgressBlocked` fail-closed, and
— crucially — making **no real network call** unless a forwarder is injected
(`[INTERNAL]` `serve/deploy/egress_proxy.py:25-45`). Its header repeats: it "**bounds T6, never
closes it**" (`[INTERNAL]` `serve/deploy/egress_proxy.py:8`). This is the operational analogue of a
contextually-caveated credential (Birgisson et al. 2014) — a per-request check that a call is to
the one permitted destination, within size, without a secret in the payload, within rate — but
without the caveat literature's cryptographic self-enforcement; here enforcement is the OS layer
that funnels traffic through the check.

## 3. What "Layer C" means and where it is implemented

Layer C is the **OS-enforcement tier**: on Linux, a network namespace defaulting to deny plus an
nftables allow for only the proxy address, and (more broadly) a bubblewrap read-only root with
`NoNewPrivileges` and cgroup memory caps. It is what converts the reference Python handlers into an
actual boundary (`[INTERNAL]` `serve/deploy/egress_reference.py:6-8`,
`serve/deploy/egress_proxy.py:5-8`, `serve/deploy/confine-run.sh:3`).

**The confinement launcher.** `serve/deploy/confine-run.sh` is a "provider-agnostic outside-in
confinement launcher (Layer C/D)" (`[INTERNAL]` `serve/deploy/confine-run.sh:3`) that dispatches on
OS: Linux uses bubblewrap read-only-root + netns + NoNewPrivs, "ENFORCEMENT-VERIFIED by a
live-kernel bwrap escape/deny test"; macOS uses sandbox-exec/Seatbelt, "INERT/`--check` here;
ENFORCEMENT-UNVERIFIED off a macOS host — no green claim without an on-mac deny test"; any other OS
**fails closed** (`[INTERNAL]` `serve/deploy/confine-run.sh:8-13`, `268-272`). On Linux its
`build_linux` emits bwrap flags `--ro-bind / /`, `--tmpfs /tmp`, `--unshare-{user,ipc,pid,uts,cgroup}`
and, for egress `deny`, `--unshare-net` (`[INTERNAL]` `serve/deploy/confine-run.sh:128-151`);
egress `proxy` "requires netns … to already exist (apply as root via egress-netns-wiring.sh
--apply …) [OPERATOR-OOB]" (`[INTERNAL]` `serve/deploy/confine-run.sh:147-149`).

**The egress half of the boundary.** `serve/deploy/egress-netns-wiring.sh` is "the Layer-C half of
OP1: a network namespace with deny-network by default plus an nftables ruleset that permits
outbound traffic ONLY to the proxy address" (`[INTERNAL]` `serve/deploy/egress-netns-wiring.sh:1-10`).
The ruleset is `policy drop` with allows for established/related, loopback, and only the proxy
address and port (`[INTERNAL]` `serve/deploy/egress-netns-wiring.sh:58-68`). It is **inert by
default** and refuses to run on a non-Linux host: "kernel is $(uname -s), not Linux —
netns/nftables unavailable … Non-Linux hosts cannot run this boundary"
(`[INTERNAL]` `serve/deploy/egress-netns-wiring.sh:45`, `54`).

## 4. The macOS ceiling — enforcement is operator-OOB, not sandboxed

The medium of enforcement is where the honesty of this project is most load-bearing. On macOS the
confinement path is inert or fails closed, not enforcing:

- `confine-run.sh` prints, at the end of every macOS build, "WARNING macOS Seatbelt path is
  ENFORCEMENT-UNVERIFIED until an on-mac deny test passes"
  (`[INTERNAL]` `serve/deploy/confine-run.sh:265`).
- Memory capping is a no-op there: "on macOS it does **NOT cap memory** … PROCEEDS UNCAPPED … A
  hard memory cap requires a VM / container / Linux host"
  (`[INTERNAL]` `serve/deploy/confine-run.sh:59-61`, `260-262`).
- A remote proxy IP "cannot be expressed in SBPL and **FAILS CLOSED**"; pinning egress to a remote
  proxy on macOS is refused (`[INTERNAL]` `serve/deploy/confine-run.sh:66-67`, `181-183`).
- Syscall filtering is simply absent: "**seccomp-grade policy = Linux host / Layer B**"
  (`[INTERNAL]` `serve/deploy/confine-run.sh:69-71`).

The apply runbook is blunt: "**REFERENCE / OPERATOR-RUN, NOT A BOUNDARY IN-SESSION.** Every step
below is **operator-OOB**: it needs root, `nftables`, `iproute2`, and a real Linux target this
environment does not have. Nothing in this repo applied the wiring or ran a gate"
(`[INTERNAL]` `serve/deploy/egress-apply-runbook.md:3-6`). This is why the boundary is documented
as *operator*-out-of-band: on the authoring macOS host it is a blueprint, not an enforced control;
it becomes a boundary only on a Linux target the operator provisions (component 05). Vendor agent
runtimes exhibit the same shape — Goose "runs with full user privileges by default" and offers only
an optional, off-by-default, macOS-only Seatbelt sandbox with no native Linux sandbox
(Block, Inc.), which is exactly the gap the Layer-C wrapper fills; and Anthropic's Claude Code
sandbox likewise reaches OS-level enforcement through macOS Seatbelt / Linux bubblewrap (Anthropic
2026).

## 5. The escape tests — what is actually probed

The value of the boundary is only as good as the adversarial tests that exercise it, and the repo
ships two batteries.

**`serve/deploy/layerc-escape-tests.sh`** runs "inside a DISPOSABLE Linux env … NEVER on prod"
(`[INTERNAL]` `serve/deploy/layerc-escape-tests.sh:1-4`) and probes six gates:

1. **Network default-deny (T5)** — an `unshare -rn` net-ns must have no external interface, only
   loopback (`[INTERNAL]` `serve/deploy/layerc-escape-tests.sh:14-21`).
2. **Filesystem confinement (T1/T4)** — under bwrap `--ro-bind / /`, a write to
   `/etc/should-not-write` must be denied (`[INTERNAL]` `serve/deploy/layerc-escape-tests.sh:23-32`).
3. **cgroup v2 memory cap (DoS)** — a real memory-bomb under `MemoryMax=64M` must be OOM-killed
   (rc 137) or hit MemoryError (`[INTERNAL]` `serve/deploy/layerc-escape-tests.sh:34-46`).
4. **No-new-privileges** — `/proc/self/status` `NoNewPrivs` must equal 1
   (`[INTERNAL]` `serve/deploy/layerc-escape-tests.sh:48-55`).
5. **Wrapper denies escapes** — a real command through `confine-run.sh --egress deny` must report
   exactly `W=denied R=denied E=denied` — write-outside-scratch, sibling-credential read, and raw
   egress (`/dev/tcp/1.1.1.1/443`) all denied
   (`[INTERNAL]` `serve/deploy/layerc-escape-tests.sh:57-73`).
6. **Goose-specific proof-of-denial** — the actual `goose run` process under `--egress deny` must
   fail to reach its model endpoint; FAIL if output shows it egressed
   (`[INTERNAL]` `serve/deploy/layerc-escape-tests.sh:75-89`).

The battery's own summary is careful: gates 5–6 "prove the outside-in boundary DENIES escapes …
they do NOT prove a functional egress-confined run — that is the OP1 sole-proxy path (root,
operator-OOB)" (`[INTERNAL]` `serve/deploy/layerc-escape-tests.sh:91-96`).

**`serve/deploy/vm-ontarget-egress.sh`** is a self-contained, rootless proof that runs inside one
`unshare -rn --map-root-user` namespace with no repo checkout
(`[INTERNAL]` `serve/deploy/vm-ontarget-egress.sh:1-25`) and captures four gates: **G1** deny-by-
default (a `socket.connect(("1.1.1.1",443))` must fail,
`[INTERNAL]` `serve/deploy/vm-ontarget-egress.sh:32-42`); **G2** only-proxy-egress (a loopback
proxy reachable while `8.8.8.8:53` is not,
`[INTERNAL]` `serve/deploy/vm-ontarget-egress.sh:44-69`); **G3** the pure-python allowlist + DLP +
size + rate assertions, including a runtime-built planted secret and a non-allowlisted
`https://evil/exfil` denial (`[INTERNAL]` `serve/deploy/vm-ontarget-egress.sh:71-100`); and **G4**
key-isolation, which is **record-only** — "W8 address-space exclusion is operator-OOB; not claimed
here" (`[INTERNAL]` `serve/deploy/vm-ontarget-egress.sh:102`). It closes with `RESULT: … (T6
BOUNDED, never closed; G4 record-only/OOB)` (`[INTERNAL]` `serve/deploy/vm-ontarget-egress.sh:105`).
The parallel `vm-ontarget-layerc.sh` captures the four OS-sandbox gates on a real target and states
"NONE of this closes T6 or host-as-TCB — it demonstrates the OS confinement tier bounding
T1/T4/T5/DoS" (`[INTERNAL]` `serve/deploy/vm-ontarget-layerc.sh:1-13`, `56`).

## 6. The honest ceiling — T6 and the discipline that guards it

The gate runner `serve/deploy/egress_gate_runner.py` encodes the project's one honest rule: **"a
gate is green only with a captured on-target transcript. An empty or absent transcript is
`not-green` — never `pass`"** (`[INTERNAL]` `serve/deploy/egress_gate_runner.py:10-14`). Its verdict
vocabulary is deliberately `GREEN`/`NOT_GREEN`/`PENDING` with "no 'pass' that a dry-run can reach"
(`[INTERNAL]` `serve/deploy/egress_gate_runner.py:29-32`); a gate is green only if the probe passed
**and** the transcript is non-empty **and** it was `captured_on_target`
(`[INTERNAL]` `serve/deploy/egress_gate_runner.py:73-97`). Its rendered output states the ceiling:
"T6 is bounded, never closed … the sanctioned endpoint stays a live bidirectional path"
(`[INTERNAL]` `serve/deploy/egress_gate_runner.py:116-117`).

That ceiling is not rhetorical. An agent must reach its model, and that one endpoint is a
bidirectional channel that can be *bounded* by DLP/rate/injection screening but **never closed**
(`[INTERNAL]` `docs/modeling-vs-production.md:64-67`; `serve/deploy/DEPLOYMENT.md:66-67` "Bounds
T6, never closes it"). It is the modern instance of Lampson's (1973) observation that confinement
is never perfect because of covert channels, and of the OWASP sensitive-information-disclosure risk
(OWASP GenAI Security Project 2025): the sanctioned model call is itself the exfiltration surface,
and monitoring reduces detection latency but "absence of alerts is *not* proof of no exfiltration"
(`[INTERNAL]` `serve/deploy/DEPLOYMENT.md:82-83`). The repository even wires a CI residual guard so
that "the build [fails] if any document ever describes T6 or host-as-TCB as finished/closed"
(`[INTERNAL]` `serve/deploy/closeout-report.md:39`; component 06).

## 7. Summary

Egress governance is genuinely two-tier. The app tier (`MediatedBackend` + `EgressGuard`) is a
fail-closed allow-of-one, DLP, size, and rate mediator that bounds a cooperative call but bounds
nothing against reflection. The Layer-C tier (netns + nftables + bwrap + cgroup, applied by
`confine-run.sh` / `egress-netns-wiring.sh`) is the real boundary — and it is Linux-kernel-specific
and operator-OOB, inert or fail-closed on the authoring macOS host. The escape batteries probe the
boundary adversarially and refuse to call anything green without an on-target transcript. Above all
of it sits T6, the permanent, bounded-never-closed residual, guarded by CI so no document can quietly
claim it closed.

## References

> Each entry is on a single line and ends with its source link (URL/DOI), copied from
> `references/bibliography.bib`, per `docs/citation-claim-audit-protocol.md` Dimension A.

Anthropic. 2026. "How We Built the Sandbox for Claude Code (Engineering)." https://www.anthropic.com/engineering/claude-code-sandboxing

Birgisson, Arnar, Joe Gibbs Politz, Úlfar Erlingsson, Ankur Taly, Michael Vrable, and Mark Lentczner. 2014. "Macaroons: Cookies with Contextual Caveats for Decentralized Authorization in the Cloud." *NDSS 2014.* https://www.ndss-symposium.org/ndss2014/ndss-2014-programme/macaroons-cookies-contextual-caveats-decentralized-authorization-cloud/

Block, Inc. "Goose SECURITY.md; Permission Modes; macOS Sandbox." https://github.com/block/goose/blob/main/SECURITY.md

Lampson, Butler W. 1973. "A Note on the Confinement Problem." *Communications of the ACM* 16 (10): 613–615. https://doi.org/10.1145/362375.362389

OWASP GenAI Security Project. 2025. "OWASP Top 10 for LLM Applications 2025." https://genai.owasp.org/llm-top-10/
