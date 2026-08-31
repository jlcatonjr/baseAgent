# baseAgent on Linux — integration from scratch

A single, reproducible path to stand baseAgent's security plane up on **your own Linux system** and
capture the acceptance evidence that proves the controls actually hold on a real kernel. It is
config-driven: you fill in one file, then run one orchestrator step at a time.

> **What this gives you, honestly.** Green acceptance gates are *evidence a control held on target*, not
> a claim the residual is gone. Two residuals are permanent and never close: **T6** (exfiltration through
> the sanctioned LLM endpoint — bounded by DLP/rate/entropy screening) and **host-as-TCB** (a compromised
> host defeats everything). The **Biscuit/Datalog policy engine is a HARD STOP** — do not build it. The
> transcript-signing **private key never goes on the target**; signing happens on your trusted host.

## Quick start (one command)
The whole safe sequence in a single driver — it clones/updates the repo, makes you fill in the config
once, runs plan → prereqs → capture → alerts → egress-preflight → verify, and stops at the gated /
cross-host steps (sign, egress `--apply`, deploy) with the exact next command. It never signs, applies,
or deploys for you.
```bash
# clone with your credentials (this repo is PRIVATE), then run the driver:
git clone https://github.com/jlcatonjr/baseAgent.git ~/baseAgent && cd ~/baseAgent
bash serve/deploy/bootstrap-integrate.sh
```
The first run creates `serve/deploy/deploy.env` and stops so you can edit it; re-run to proceed.

> **`curl | bash` only works if the repo is public.** For a private repo the raw URL returns 404 unless
> you pass a token, e.g.
> `curl -fsSL -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/vnd.github.raw" https://api.github.com/repos/jlcatonjr/baseAgent/contents/serve/deploy/bootstrap-integrate.sh | bash`.
> The clone-then-run form above is simpler.

The step-by-step path below is the same thing, one command at a time.

## 0. Model of the two hosts
- **Trusted host** — holds the custody signing key; where you *sign* transcripts and *push* to git.
- **Target** — a Linux box (VM or server) where the controls run and gates are captured. Treat it as
  disposable for build/test; **never build or test on a production host.**

## 1. Prerequisites on the target
```bash
git clone https://github.com/jlcatonjr/baseAgent.git ~/baseAgent   # or your fork
cd ~/baseAgent
bash serve/deploy/integrate-linux.sh prereqs
```
You need: `python3` + the `cryptography` package, `git`, `unshare` (user/network namespaces),
`nft` or `iptables`, and `systemd`. The wasmtime gates (Layer-C, wasmtime limits, per-tenant SV) also
need the runtime — see [host-provision-wasmtime.sh](../serve/deploy/host-provision-wasmtime.sh).

## 2. Configure — the one file you edit
```bash
cp serve/deploy/deploy.env.example serve/deploy/deploy.env
$EDITOR serve/deploy/deploy.env          # deploy.env is gitignored; never commit it
```
Set your clearance id, custody key path, egress allowlist + sanctioned model endpoint, secrets-provider
reference, real alert SLO thresholds, and deploy target. **No secret values go in this file** — only
references (ids/paths). Everything downstream reads it.

See the whole ordered plan any time (safe, prints nothing destructive):
```bash
bash serve/deploy/integrate-linux.sh          # == plan
```

## 3. Capture the acceptance gates (on the target)
```bash
bash serve/deploy/integrate-linux.sh capture
```
This drives the on-target gate scripts (`vm-ontarget-{egress,tel,layerc,wasmtime,sv,sc}.sh`) and writes
transcripts to `serve/deploy/transcripts/`. Each writes its green marker **only** on a full pass
(fail-closed). Egress and TEL need no root and no wasmtime; the wasmtime/Layer-C gates need the
provisioner from step 1.

## 4. Sign — on the trusted host
Move the transcripts back to your trusted host (git, or `scp`), then:
```bash
bash serve/deploy/integrate-linux.sh sign     # prints the exact command; it does NOT sign for you
# which is:
CLEARANCE_ID="<your C-5 id>" KEY_FILE="<custody-key.pem>" bash serve/deploy/sign-all-transcripts.sh
```
Signing binds each transcript's `sha256 + clearance_id + nonce` under your Ed25519 custody key; the
committed **public** key verifies it in-repo. A wrong clearance id verifies **nothing** (binding is real).

## 5. Set your real alert SLOs (O10)
Put your thresholds in `deploy.env` (a full `BASEAGENT_ALERT_RULES_FILE`, or per-rule
`BASEAGENT_ALERT_THRESHOLD_<id>` overrides), then:
```bash
bash serve/deploy/integrate-linux.sh alerts   # resolves + validates fail-closed; prints the effective rules
```
The shipped `DEFAULT_ALERT_RULES` thresholds are **placeholders, not production SLOs**. Live evaluation
against a running collector is operator-OOB (RB2).

## 6. Bring the egress plane into force (O4)
```bash
bash serve/deploy/integrate-linux.sh egress            # preflight — safe, non-applying
bash serve/deploy/integrate-linux.sh egress --apply    # applies deny-all-but-proxy — GATED on a signed C-5 row
```
`--apply` runs [op1-op2-golive.sh](../serve/deploy/op1-op2-golive.sh), which refuses unless a **signed
C-5 clearance row** is actually present in `references/security-decisions.log.csv`. Seal the model API
key into your secrets provider per [gv1-op2-custody-runbook.md](../serve/deploy/gv1-op2-custody-runbook.md).

## 7. Verify the signed acceptance battery
```bash
bash serve/deploy/integrate-linux.sh verify
```
Expect every non-permanent gate **green + clearance-bound**. **G4** (key-isolation) stays record-only by
design — that is the expected terminal state, not a failure.

## 8. Deploy (last, gated)
```bash
bash serve/deploy/integrate-linux.sh deploy   # prints the gated checklist; never auto-deploys
```
Only after step 7 is green, follow [deploy-runbook.md](../serve/deploy/deploy-runbook.md) under a recorded
C-5 clearance. **Never build or test on prod.**

---
### What stays operator-OOB no matter what
Applying the boundary, sealing the credential, live alert evaluation, and the deploy itself are executed
by *you* on the target under a recorded clearance — the kit makes them reproducible and fail-closed, not
automatic. T6 and host-as-TCB remain bounded, never closed.
