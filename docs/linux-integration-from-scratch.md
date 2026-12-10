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

### 1a. Get the code (this repo is PRIVATE — pick one auth method)
- **HTTPS + a token** (simplest): create a fine-grained PAT (repo `baseAgent`, Contents: read) and clone:
  ```bash
  git clone https://github.com/jlcatonjr/baseAgent.git ~/baseAgent   # prompts for username + the PAT as password
  ```
- **SSH deploy key** (best for an unattended box — repo-scoped, read-only, revocable):
  ```bash
  ssh-keygen -t ed25519 -C "baseagent-deploy-$(hostname)" -f ~/.ssh/baseagent_deploy -N ""
  cat ~/.ssh/baseagent_deploy.pub          # add this at GitHub → repo → Settings → Deploy keys (leave "write" UNCHECKED)
  cat >> ~/.ssh/config <<'EOF'
  Host github.com
    HostName github.com
    User git
    IdentityFile ~/.ssh/baseagent_deploy
    IdentitiesOnly yes
  EOF
  chmod 600 ~/.ssh/config
  ssh -T git@github.com                    # expect: "Hi jlcatonjr/baseAgent! ... does not provide shell access."
  git clone git@github.com:jlcatonjr/baseAgent.git ~/baseAgent
  ```
  The target needs outbound SSH (port 22) to reach GitHub for this method; if that is blocked, use HTTPS.

### 1b. Check the toolchain
```bash
cd ~/baseAgent
bash serve/deploy/integrate-linux.sh prereqs
```
You need: `python3` + the `cryptography` package, `git`, `unshare` (user/network namespaces),
`nft` or `iptables`, and `systemd`. On a minimal box:
`sudo apt-get update && sudo apt-get install -y python3 python3-cryptography git nftables iproute2`.

### 1c. Provision wasmtime (only for the LC / WT / SV gates)
The egress and TEL gates need **no** wasmtime. The Layer-C, wasmtime-limits, and per-tenant SV gates do —
install the standalone CLI (no root, ~1 binary; the box needs outbound internet):
```bash
bash serve/deploy/host-provision-wasmtime.sh          # unpacks wasmtime into /tmp; the gate scripts discover it there
```
If wasmtime is absent, `capture` marks those gates PENDING and keeps going (fail-closed, never a false green).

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

## A note on evidence across machines
The committed signed transcripts were captured on a reference target (Ubuntu 26.04 aarch64). Two things
matter on a **different** machine:
- Most capture scripts (`egress`, `layerc`, `wasmtime`, `sv`, `sc`) print their proof to **stdout** and
  do **not** overwrite the committed transcript files, so `verify` still reflects the committed, signed
  evidence — your fresh run re-proves the controls hold live on your kernel.
- **TEL is the exception**: `vm-ontarget-tel.sh` writes its transcript file, and that file embeds the
  host platform string. On a machine whose `uname`/arch differs from the reference, the re-written TEL
  transcript no longer matches the committed signature, so TEL shows not-green under `verify` until you
  **re-sign it on your trusted host** (step 4) against a recorded clearance. This is correct, not a
  regression: a signature binds *a specific capture on a specific machine* to a clearance.

So on a genuinely new box, the honest loop is: `capture` (re-proves everything live) → for machine-specific
evidence of record, copy the fresh transcripts to your trusted host and re-sign them.

## Troubleshooting (seen on real fresh boxes)
| Symptom | Cause & fix |
|---|---|
| `curl … bootstrap-integrate.sh` → **404** | Private repo; the raw URL needs a token. Use the clone-then-run form (§Quick start) or the token `curl` in §1a. |
| `git pull` → *untracked working tree files would be overwritten* (a transcript) | A prior on-target capture left an untracked file. `git clean -f serve/deploy/transcripts/` (all are committed on `main`), then pull. Or use `git pull --rebase --autostash`. |
| `python: command not found` (older checkout) | Fixed — scripts now fall back to `python3`. `git pull` to get it. |
| wasmtime probe says `[MISS] wasmtime` but it's installed | Fixed — the probe now also discovers wasmtime in `/tmp` (where `host-provision-wasmtime.sh` unpacks it). `git pull`; or ensure `~/.wasmtime/bin` is on `PATH`. |
| egress preflight → `No module named pytest` | Fixed — the preflight now skips the dev-host test sweep on a minimal target. `git pull`. |
| `verify` shows fewer greens after a fresh capture | Expected for machine-specific transcripts (see *evidence across machines*). Re-sign on the trusted host. |
| `ssh -T git@github.com` hangs / DNS fails | The box's outbound SSH (22) is blocked; use the **HTTPS + token** clone instead. |

---
### What stays operator-OOB no matter what
Applying the boundary, sealing the credential, live alert evaluation, and the deploy itself are executed
by *you* on the target under a recorded clearance — the kit makes them reproducible and fail-closed, not
automatic. T6 and host-as-TCB remain bounded, never closed.
