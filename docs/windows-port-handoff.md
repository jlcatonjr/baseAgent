# baseAgent — Windows Port: Enumeration & Developer Handoff

> **Audience:** John, developing on a Windows machine.
> **Author:** Claude (Opus 4.8), from a macOS checkout, 2026-09-29.
> **Status:** Enumeration complete and verified on disk; work not yet started.

---

## TL;DR — read this first

baseAgent is authored **Linux-first**. The split is clean and it works in your favor:

- **The simulation *substance* is already portable.** The Python core (`baseagent/`,
  `models/`, `augment/`, `serve/*.py`), the tests (`pytest`), and the **C / C++ / Rust
  source** compile and run cross-platform with only trivial fixes.
- **Everything that *drives, builds, provisions, or secures* that substance is POSIX-only.**
  ~64 maintained bash scripts (73 by raw `*.sh` glob, less ~9 git backups and throwaway
  `tmp/` artifacts), `/opt` and `~/.cargo` install paths, and an OS-enforced security layer
  (bubblewrap on Linux, Seatbelt on macOS) that **deliberately refuses to run on any other
  OS** — see [confine-run.sh:317-320](../sandbox/confine-run.sh#L317-L320).

**Recommended path: target WSL2 (Ubuntu) for the full system, and native Windows only for
the pieces that genuinely benefit from it (the C/C++/Rust builds, the Python core).** The
security stack is Unix *by design*; native Windows parity is a re-architecture (AppContainer /
Job Objects / WFP / DPAPI), not a port. Do not sign up for that unless a native-Windows
confinement story is a stated product requirement.

There are **no `.bat`, `.ps1`, or `.cmd` files in the repo today (0 of them)** and **no
`.gitattributes`** — so the very first thing to fix is line endings, before anyone clones.

---

## Tier 0 — Hygiene (do this before writing any code)

These block or silently corrupt everything downstream.

| # | Task | Target | Why |
|---|------|--------|-----|
| 0.1 | Add `.gitattributes` with `*.sh text eol=lf` (and `* text=auto`) | repo root (new file) | No `.gitattributes` exists. On a Windows clone, Git may rewrite `.sh` to CRLF, and every `#!/usr/bin/env bash` shebang then fails with `bad interpreter: /usr/bin/env bash^M`. Fix this *first* or debugging is miserable. |
| 0.2 | Install **WSL2 + Ubuntu** and clone the repo *inside* the WSL filesystem (`~/…`, not `/mnt/c/…`) | your machine | WSL is the intended host for the bash/security layers. Cloning inside the Linux fs avoids CRLF and gives you real `chmod`/symlinks. |
| 0.3 | Decide the support matrix and write it down | `docs/` | Recommendation: **WSL2 = full support; native Windows = build+run the ports and the Python core only.** Everything below is scoped against that decision. |

---

## Tier 1 — Portable today, with minor fixes (native Windows)

These run natively on Windows with small, well-scoped changes. Highest value per hour.

### 1.1 — Python simulation core + tests
- **State:** No `pyproject.toml`/`requirements.txt` at root — only `pytest.ini`. Modules
  import in place; tests run `python3 -m pytest tests/`.
- **Windows fixes:**
  - `python3` → `py -3` (or `python`) — the `python3` name usually doesn't exist on Windows.
  - Verify any path handling in `serve/*.py` uses `os.path`/`pathlib`, not string `/`.
  - `augment/backends/goose_adapter.py:226` and `augmented_goose_backend.py:55` read
    `~/.config/goose/config.yaml` (XDG). On Windows that's `%APPDATA%\goose\config.yaml` —
    add an OS branch or use `platformdirs`.
- **Acceptance:** `py -3 -m pytest tests/` green on native Windows.

### 1.2 — C port
- **State:** `ports/c/*` is clean C11 — includes only `<math.h> <stdio.h> <stdlib.h>
  <string.h> <stdint.h> <stdbool.h> <time.h>`. No `unistd.h`/`pthread`/`mmap`.
- **One real fix:** [ports/c/core/ba_trace.c:4](../ports/c/core/ba_trace.c#L4) uses
  `#define _POSIX_C_SOURCE 200809L` + `strdup()` (lines 86, 93, 180). Under **MSVC**,
  `_POSIX_C_SOURCE` is a no-op and `strdup` is spelled `_strdup` (or define a 3-line shim).
  Fine as-is under **clang** or **MinGW-w64**.
- **Build wrapper:** [ports/c/run.sh](../ports/c/run.sh) hardcodes `CC=clang`,
  `-std=c11 -O2 -Wall -Wextra -Wpedantic`, `-lm`. Provide a Windows equivalent —
  cheapest is a `run.ps1` calling `clang` (flags port as-is; drop `-lm`, math is in the CRT)
  or MSVC `cl /std:c11 /W4`.
- **Acceptance:** the C model builds and produces identical trace output to the macOS run.

### 1.3 — C++ and Rust ports
- **State:** `ports/cpp` is std-only C++17; `ports/rust` and `wasm/rust` are `std`-only,
  zero-dependency. `Cargo.toml` is cross-platform; `cargo build --release` works natively.
- **Windows fixes:**
  - Compiler flags: `ports/cpp` uses `-Wall -Wextra` (GCC/Clang). MSVC wants `/W4`. Use
    clang++/MinGW to keep flags, or add an MSVC branch to `CMakeLists.txt`
    ([ports/cpp/CMakeLists.txt:22](../ports/cpp/CMakeLists.txt#L22)).
  - Ignore the macOS-Seatbelt `TMPDIR` note in `ports/cpp/README.md:64-66` — not applicable.
  - Rust: nothing to fix in the crate; only the surrounding `.sh` wrappers need a Windows twin.
- **Acceptance:** `cargo build --release` + `cmake --build` succeed on native Windows.

---

## Tier 2 — Reprovide the wrappers (WSL, or PowerShell rewrites)

The tools underneath mostly *have* Windows builds; the blocker is the bash + `/opt` +
`sudo`/`chown` provisioning around them. Two options per script: **(A)** run under WSL2/Git-Bash
unchanged (cheap), or **(B)** rewrite as PowerShell (native, more work).

### 2.1 — WASM / WAT toolchain (`wasm/scripts/`) — highest effort in this tier
- **State:** `wasm/scripts/00-install-toolchain.sh` is the master installer and is
  hard-branched Unix:
  - `:26-27` defaults `WASI_SDK=/opt/wasi-sdk`, `ADAPTER=/opt/wasm/…` — `/opt` doesn't exist
    on Windows.
  - `:116-119` `case "$OS" in darwin) … linux) … *) die "unsupported OS"` — **no Windows
    branch; it dies.**
  - Uses `curl … | sh`, `sudo`, `chown -R $(id -u):$(id -g)`, `find -user 0`, `mktemp -d`,
    `tar -xzf`, `uname -s|-m`.
  - `wasm/scripts/lib.sh:33-34` `os_id()` returns only `darwin|linux`.
- **Good news:** wasmtime, wasm-tools, jco, cargo-component, and wasi-sdk **all ship Windows
  binaries.** Only the provisioning shell needs replacing.
- **Recommendation:** Option A (WSL2) unless native Wasm builds on Windows are required. If
  native: rewrite `00-install-toolchain.sh` + `lib.sh` as PowerShell, retarget install dirs to
  e.g. `%LOCALAPPDATA%\baseagent\wasi-sdk`, add a `windows` case to `os_id`, and parameterize
  the per-language build scripts (`build-{rust,ccpp,cxx,endojs,python,julia}.sh`).

### 2.2 — Viz / run / battery scripts
- `viz/serve.sh` — bash: `${BASH_SOURCE[0]}`, backgrounds `node &`, `trap … INT TERM EXIT`,
  `kill -0`, `seq`, `sleep 0.1`, and OS-dispatches browser open (`open`/`xdg-open`/
  `powershell.exe` — the last only via a WSL branch). Rewrite as `serve.ps1` or run under WSL.
- `scripts/run_battery.sh` — bash + secret-file hardening (see Tier 3 note on `chmod`).
- `scripts/claude_researchteam_bridge.sh` — the CLAUDE.md entry-point helper; bash + `python3`.
- **Path/tool constants to retarget across this tier:** `python3`→`py`/`python`; `~/.cargo`
  (`source $HOME/.cargo/env`, colon-separated `PATH` — Windows uses `;`); POSIX heredocs
  (`python3 - <<'PY' … PY`) which don't exist in PowerShell/cmd — inline as `-c` or temp files.

### 2.3 — CI
- Single workflow [.github/workflows/agentteams-sync.yml:36](../.github/workflows/agentteams-sync.yml#L36)
  is `runs-on: ubuntu-latest`. **Leave it** — it's GitHub-hosted, unaffected by your local OS.
  Only if you *add* a Windows runner do the `run:` steps need `shell: bash` or a rewrite.

---

## Tier 3 — Re-architecture (recommend: run inside WSL2, do NOT port natively)

This is the OS-enforced security layer. It is Unix *by design* and there is no drop-in Windows
equivalent. The scripts already know this and fail closed off-target.

- **The single biggest blocker — `sandbox/confine-run.sh`:**
  [confine-run.sh:317-320](../sandbox/confine-run.sh#L317-L320) dispatches
  `Linux → bwrap`, `Darwin → sandbox-exec (Seatbelt)`, and **`* → die "unsupported OS … FAIL
  CLOSED."`** On Windows the confined agent (goose/claude/codex) simply will not launch. There
  is no Windows arm and adding one means re-implementing confinement on **AppContainer / Job
  Objects / WFP**.
- **macOS-only:** `sandbox/mac-escape-tests.sh` (Seatbelt), `scripts/gv1_activate.sh` +
  Keychain (`security find-generic-password`), `sandbox/dedicated-uid-provisioning.example.sh`
  (`dscl`).
- **Linux-only:** `serve/deploy/supervisor.py:237-244` (`systemd-run --scope`, `ip netns exec`),
  `egress-netns-wiring.sh`, `ubuntu-setup.sh` (`apt`/`sudo`), `layerc-escape-tests.sh` (cgroup
  v2 `MemoryMax`), `vm-*.sh` (`/proc/self/ns/net`, `nftables`, `unshare`). `serve/secrets_providers.py`
  `SystemdCredsProvider`.
- **Signals/process/IPC:** `trap`/`kill -0`, SIGXCPU/SIGKILL semantics, `AF_UNIX socketpair`
  (`serve/deploy/ledger_sink.py:101`), `rc=137` expectations (`acceptance_battery.py:173`).
- **Secret-file hardening has no direct Windows analog:** `scripts/run_battery.sh:98-112`
  (`chmod 700/600`, `umask 177`) and the group/other-readable check using `stat -f`/`stat -c`
  map to Windows **ACLs**, not POSIX mode bits — a rewrite, not a flag change.

**Recommendation:** run the entire `sandbox/` + `serve/deploy/` stack inside **WSL2** (real
Linux kernel → real bubblewrap, netns, cgroups). A native-Windows confinement port is a
separate, funded workstream — flag it to the team rather than attempting it inside a "port."

---

## Non-issues (checked, no action needed)

- **pandoc / LaTeX:** not in any runnable build path. Present only as agent-doc reference
  material (`.claude/skills/tool-pandoc`, `.goose/recipes/…`).
- **C/C++/Rust *sources*:** portable (the one exception is the `strdup` fix in 1.2).
- **The `wasm/` tools themselves:** all have Windows binaries — only the shell provisioning is
  the problem (2.1).

---

## Suggested order of work for John

1. **Tier 0** — `.gitattributes`, WSL2, write down the support matrix. *(hours)*
2. **Tier 1** — get `pytest` green and all three ports building natively. *(1–2 days)*
3. **Tier 2.3** — confirm CI is unaffected (no work, just verify). *(minutes)*
4. **Tier 2.1/2.2** — decide WSL-vs-PowerShell per script; if native Wasm is wanted, rewrite
   the `wasm/scripts` provisioning. *(days)*
5. **Tier 3** — run the security stack under WSL2; escalate native-Windows confinement to the
   team as a separate decision. *(do not start blind)*

## Open questions to settle before starting

1. Is **native-Windows confinement** an actual requirement, or is WSL2 acceptable for the
   security layer? (This is the biggest scoping fork.)
2. For the ports and scripts, is the toolchain **clang/MinGW** (flags port cleanly) or
   **MSVC** (needs flag translation + the `strdup` shim)?
3. Should Tier-2 scripts be **rewritten in PowerShell** (native, dual-maintenance burden) or
   is **"run under WSL2/Git-Bash"** the supported answer?
