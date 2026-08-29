# linux-e2e — the end-to-end composition gate (wasmtime host INSIDE the Layer-C sandbox, on Linux)

The final production gate: run the real component-host (item 1's enforcing runtime — the C component
under wasmtime with mediation + fuel/memory limits) **inside** the Layer-C OS gates (network-namespace
egress-deny + cgroup `MemoryMax`) on the real Linux kernel. It composes two tiers already proven
independently — `../component-host/` (wasmtime, item 1/2) and `../layerc-escape-tests.sh` (Linux, 4/4).

Portable bundle: `Cargo.toml` + `src/main.rs` (a copy of `../component-host` with local paths) + `run.sh`.
It needs `wit/baseagent-abm.wit` and the built `component.wasm` shipped alongside (the driver does this).

## Run it (from the Mac host — this session's sandbox can't reach the VM; creds sourced from `.env`, never echoed)

The WIT is **inlined** in `src/main.rs`, so only `Cargo.toml` + `src/main.rs` + `run.sh` + the built
`component.wasm` need shipping (no `wit/` dir). The bundle is **overlaid** onto `~/e2e` (not wiped), so
the VM's `target/` keeps its compiled wasmtime and a re-run rebuilds in ~2 min.

```bash
# zsh-safe; one-tarball; absolute remote path; COPYFILE_DISABLE avoids macOS ._ files
cd ~/githubrepositories/baseAgent
set -a; source ~/githubrepositories/agentteams/.env; set +a
UH="$testLinux_USERNAME@127.0.0.1"
rm -rf /tmp/e2e && mkdir -p /tmp/e2e/src
cp serve/deploy/linux-e2e/Cargo.toml serve/deploy/linux-e2e/run.sh /tmp/e2e/
cp serve/deploy/linux-e2e/src/main.rs /tmp/e2e/src/
cp wasm/wasm-artifacts/ccpp-augmented.component.wasm /tmp/e2e/component.wasm
COPYFILE_DISABLE=1 tar -C /tmp -czf /tmp/e2e.tgz e2e
sshpass -p "$testLinux_PASSWORD" scp -P 2222 -o StrictHostKeyChecking=no /tmp/e2e.tgz "$UH:/tmp/e2e.tgz"
sshpass -p "$testLinux_PASSWORD" ssh -p 2222 -o StrictHostKeyChecking=no "$UH" "mkdir -p ~/e2e && tar -xzf /tmp/e2e.tgz -C ~ && SUDO_PW='$testLinux_PASSWORD' bash ~/e2e/run.sh"
```

The **first** run installs `rustup` + `build-essential` and compiles wasmtime (~10–15 min); later runs
are seconds. Expected:

```
[A] baseline — real component under wasmtime (host OS):
A normal:  step-alive=true  backend-calls=1
B revoked: step-alive=true  backend-calls=0
RESULT: real C component under wasmtime OK — ...
[B] INSIDE Layer-C — network-namespace (no egress) + cgroup MemoryMax=512M:
A normal:  step-alive=true  backend-calls=1
B revoked: step-alive=true  backend-calls=0
RESULT: real C component under wasmtime OK — ...
  => the wasmtime agent ran network-isolated AND memory-capped (runtime boundary + OS sandbox composed)
```

That last line is the end-to-end: the mediated wasmtime agent, confined by the OS sandbox, on real
Linux. Beyond it: the egress proxy + secrets + orchestration (deployment spec); **T6 + host-TCB stay ⛔.**
