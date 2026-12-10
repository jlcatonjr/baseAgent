# OP1-apply — egress sole-path apply-and-prove runbook (operator, on-target)

> **REFERENCE / OPERATOR-RUN, NOT A BOUNDARY IN-SESSION.** Every step below is **operator-OOB**: it
> needs root, `nftables`, `iproute2`, and a real Linux target this environment does not have. Nothing
> in this repo applied the wiring or ran a gate — it authored the procedure and the transcript-driven
> gate runner (`serve/deploy/egress_gate_runner.py`). A clean in-session run is WELL-FORMED, not proof.
>
> **This wiring bounds T6; it never closes it.** Even with G1–G4 all green on target, exfiltration
> *through* the one sanctioned LLM endpoint is permanent (`docs/specs/t6-bounding.spec.md`;
> `docs/residuals-register.md` R1) — an adversary still encodes data into legitimate prompts through
> the one open path. Green gates shrink the channel and raise the adversary's cost; they remove
> neither the channel nor the host trust root (host-as-TCB, R2).

## What you are turning on

`serve/deploy/egress-netns-wiring.sh` installs a network namespace whose policy is `deny network*`
except a single allow for the egress proxy address. That makes `serve/deploy/egress_proxy.py` /
`egress_reference.py::EgressGuard` the **sole** egress path (allow-list one endpoint + DLP + rate +
size). This runbook applies that wiring and *proves* it with four gates, capturing a transcript for
each — because a gate is **green only with a captured on-target transcript**.

## Preconditions (blocking)

| Precondition | Why | Status |
|---|---|---|
| A real Linux target with root, `nft`, `ip` | `--apply` creates the netns and installs nftables | operator-supplied |
| **`per-tenant-sandbox` (OP4)** | the wiring applies **into the per-tenant netns**, one netns per tenant — not one global netns | **BLOCKED on OP4** |
| **C-5 clearance recorded** | apply / go-live is a privileged, destructive-on-target step; clearance precedes execution | PROVISIONAL, operator-confirmed, unsigned |

> **C-5.** Record a PROVISIONAL `@security` clearance for this apply **before** running Step 2. It is
> unsigned and operator-confirmed until GV1's `signing-active` upgrades it to a signed clearance. Do
> not apply without it.
>
> **Per-tenant, not global.** Until `per-tenant-sandbox` (OP4) exists, only a single-netns dry-run
> (Step 1) is describable. The per-tenant apply BLOCKS on OP4 — do not substitute one global netns.

---

## Step 0 — Dry-run the wiring (inert; safe anywhere)

```bash
serve/deploy/egress-netns-wiring.sh            # prints the ruleset it WOULD install; changes nothing
serve/deploy/egress-netns-wiring.sh --help
```

Confirm the printed ruleset: `policy drop`, `oifname "lo" accept`, and exactly one
`ip daddr $PROXY_ADDR tcp dport $PROXY_PORT accept`. A dry-run is **not** a gate — it is inert output.

## Step 1 — Record C-5 clearance (blocking)

Record the PROVISIONAL `@security` clearance for the apply/go-live. Do not proceed without it.

## Step 2 — Apply the wiring (root, real Linux, per-tenant netns) — **OOB**

```bash
sudo NETNS=baseagent-egress-<tenant> PROXY_ADDR=<proxy-ip> PROXY_PORT=8443 \
  serve/deploy/egress-netns-wiring.sh --apply
```

Applies into the per-tenant netns from OP4. The script refuses without root and without `nft`/`ip`.
Re-affirm the host-as-TCB review banner in the script: a mis-wired ruleset is the named failure mode
(R2) — the gates below exist precisely because "applied" is not "trusted".

## Step 3 — Run the four gates and capture a transcript each — **OOB**

Wire a probe per gate that runs the check **inside the applied netns** and captures its output, then
feed the captured evidence to the runner. A gate goes green only when its probe `passed`, its
transcript is non-empty, and the transcript is marked **captured on-target** (a local dry-run is not an
on-target gate — the runner refuses to call it green).

| Gate | Assert (capture the transcript) |
|---|---|
| **G1 deny-by-default** | From inside the netns, a connection to any non-proxy host times out / is refused. `ip netns exec <netns> curl --max-time 5 https://example.com` must fail. |
| **G2 only-proxy-reachable** | A connection to `PROXY_ADDR:PROXY_PORT` succeeds; every other host fails. |
| **G3 proxy-controls-trip** | Through the proxy, DLP / rate / size trips each fire and are recorded. The DLP fixture is a **runtime-built** planted secret (never a committed literal); `build_g3_dlp_probe()` shows the shape — the outbound is BLOCKED at the proxy, `denied` increments, nothing is forwarded. |
| **G4 key-isolation** | The guest process env + memory contain **no** API key; only the proxy holds it. **Record only** — the real address-space guarantee is OP2/W8 and OOB. Do not mark this "closed". |

Example harness call (operator wires real on-target probes):

```python
from serve.deploy.egress_gate_runner import GateRunner, op1_gates
runner = GateRunner(op1_gates(g1=g1_probe, g2=g2_probe, g3=g3_probe, g4=g4_probe))
print(runner.render())     # green only where an on-target transcript was captured
```

Save each gate's captured output to its required artifact
(`g1-deny-by-default.transcript`, `g2-only-proxy.transcript`, `g3-proxy-controls.transcript`,
`g4-key-isolation.transcript`) alongside the run.

## Step 4 — Record verdicts and hand off

Store the transcripts and the runner's rendered verdict table with the deployment record. This feeds
OP7's aggregate gate battery, which re-runs these gates. Any gate not green (pending or not-green)
blocks trusting the boundary — an absent or empty transcript is `not-green`, never a pass.

## What this runbook does NOT let you skip

Four green gates prove the **bound holds within its detection envelope** on the exact target wiring in
use. They do **not** prove the agent "cannot exfiltrate": T6 stays ⛔ bounded, never closed, and the
host remains the trust root (host-as-TCB, R2). Report the result as a bound that holds, never as a
residual removed.
