# Runbook — `confine-run.sh` macOS augmentation (launcher, NOT the Claude-builtin sandbox)

**Status:** enforcement **VERIFIED 2026-09-01** — clean UNNESTED deny-test pass on macOS 26.5.2
arm64 (7 pass, 0 fail, 3 honest N/A, 0 untrusted, 0 indeterminate). Reference bytes:
`tmp/by-week/2026-W36/macos-ref/confine-run.macos-ref.sh` (sha256
`f80cb2ba27262677d7c6e4613f2a27ee6ecfdf5dbd552b235904f7999941a26d`, ASCII-only). The sha-pinned repo
copy `serve/deploy/confine-run.sh` was NOT modified — this is the reference for the agentteams
handoff, not a fork.

> **Scope:** the **provider-agnostic outside-in launcher** `confine-run.sh`, macOS branch
> (`build_macos()` → `sandbox-exec` + generated Seatbelt profile). This is a DIFFERENT mechanism from
> Claude Code's own Bash-tool sandbox (`docs/runbooks/os-enforced-confinement-macos.md`); do not
> conflate them. Authored + reviewed 2026-W36 (@security CLEAR-WITH-CONDITIONS, @adversarial audit
> — all findings applied).

## Two DISTINCT mechanisms (do not conflate)

The macOS augmentation is not "all Seatbelt." Only one group is an actual `sandbox-exec` feature:

1. **SBPL / Seatbelt profile expressions** (the only real sandbox-exec features here): the setuid-exec
   denylist and the egress deny / loopback-proxy rules.
2. **POSIX rlimits via `ulimit`, applied BEFORE exec** (KERNEL limits, not Seatbelt): `--cpu-max`
   (RLIMIT_CPU), `--nproc-max` (RLIMIT_NPROC). Inherited across exec; an unprivileged guest cannot raise them.
3. **Fail-honest interface-only** (enforces nothing on macOS): `--mem-max`.

## What the macOS branch augments

| Flag / feature | Mechanism | Honest label |
|---|---|---|
| `--cpu-max SEC` | (2) RLIMIT_CPU via `ulimit -t` | **Per-PROCESS cpu-second cap** — each descendant gets its OWN counter. DoS-bounding (SIGXCPU soft / SIGKILL hard), NOT a process-tree/aggregate quota. Tree/aggregate bounding needs `--nproc-max` under a dedicated uid, or cgroups on Linux. |
| setuid-exec restriction | (1) `(deny process-exec* (literal …))` denylist | **Best-effort, NOT exhaustive; compensating hardening, NOT no-new-privs.** Blocks known system setuid-root binaries by literal path. **Verified NOT symlink-bypassable** (Seatbelt resolves the vnode to the denied literal — gate 4b PASS). Reconcile the box's real set OOB with `find / -perm -4000 -o -perm -2000`. |
| Egress deny | (1) `(deny network*)` | **IP/UDP/TCP deny incl. loopback; also blocks UDP/53 so the guest cannot self-resolve. AF_UNIX (local) sockets are NOT covered — they remain reachable via `(allow default)`.** |
| Egress sole-proxy | (1) `(deny network*)` + `(allow network* (remote ip "localhost:PORT"))` | **Loopback proxy ONLY.** SBPL's network host filter accepts only `*`/`localhost`; a remote proxy IP cannot be pinned and FAILS CLOSED. Proxy does all DNS. Authoritative boundary = OP1 (OOB). |
| `--nproc-max N` | (2) RLIMIT_NPROC via `ulimit -u` | **Isolates a tenant ONLY under a dedicated, operator-provisioned uid** (RLIMIT_NPROC is per-UID). On a shared uid it is a self-DoS knob. Launcher never drops uid. |
| `--mem-max MiB` | (3) none | **UNCAPPED on macOS.** Loud warning, proceeds. Hard cap needs VM/container/Linux. |
| syscall filtering | — | **OMITTED** (operator decision 2026-W36). Never emitted. seccomp-grade = Linux/Layer B. |

## Security hardening applied

- **C1 (path injection closed):** `$SCRATCH`, every resolved `--writable` path, and every masked
  credential/`--exclude` path are rejected (fail-closed `die`) if they contain a double-quote or a
  newline before being interpolated into the SBPL profile. `--proxy` PORT is numeric-validated
  (1..65535). This removes the last argv→SBPL injection surface.
- **C2:** setuid denylist labeled best-effort/not-exhaustive, with the `find / -perm -4000 -o -perm
  -2000` OOB reconciliation pointer in the launcher comment and above.

## Deny-test results — AUTHORITATIVE (this box, 2026-09-01, UNNESTED, with internet)

Run: `tmp/by-week/2026-W36/macos-ref/mac-escape-tests.sh` (invokes the wrapper DIRECTLY, with H1
positive controls and H2 aliasing gates). `NESTING: none detected`.
**SUMMARY: 7 pass, 0 fail, 3 n/a, 0 untrusted, 0 indeterminate → exit 0.**

| Gate | Positive control held? | Result |
|---|---|---|
| [1] fs write confinement | write inside $SCR succeeded | **PASS** (write outside DENIED) |
| [2] cred/sibling read confinement | read succeeded with NO --exclude | **PASS** (DENIED with --exclude) |
| [3] raw egress confinement | reachable under --egress host | **PASS** (DENIED under --egress deny) |
| [4] setuid-exec (direct literal) | non-denylisted exec ran | **PASS** (`/usr/bin/sudo` DENIED) |
| [4b] setuid-exec (symlink alias, H2) | — | **PASS** (symlink-in-scratch to sudo DENIED — vnode resolves to denied literal) |
| [4c] setuid-exec (hardlink alias, H2) | — | **N/A** (SSV/cross-volume — bypass not constructible; expected) |
| [5] CPU cap via wrapper | — | **PASS** (busy loop terminated, rc=152 SIGXCPU) |
| [5] RLIMIT_CPU mechanism (`ulimit -t 2`) | — | **PASS** (trustworthy, sandbox_apply-independent) |
| [6] NPROC cap | — | **N/A** (honest: dedicated-uid only) |
| [7] memory cap | — | **N/A** (honest: EXPECTED-UNCAPPED, fail-honest) |

**H1/H2 outcome:** every deny gate's positive control held AND the confined attempt was denied → no
spurious PASS. **H2 resolved favorably: the symlink alias was denied, so the setuid denylist is not
symlink-bypassable — no label downgrade required.** The 3 N/A are the expected honest ones.

### Re-run
```sh
# In a normal Terminal.app shell (NOT under Claude Code / any outer sandbox), WITH internet:
bash tmp/by-week/2026-W36/macos-ref/mac-escape-tests.sh
# Or via the operator wrapper:  tmp/by-week/2026-W36/operator-run.sh denytest
```
The test auto-detects an outer sandbox and forces profile-dependent gates to UNTRUSTED when nested
(never a false PASS); a clean VERIFIED pass requires an unnested context + internet.

## Honest residuals (must survive into code + docs)

1. **Enforcement verified** (2026-09-01, unnested, positive controls held, aliasing gates denied).
   `serve/deploy/confine-run.sh` has since been re-synced byte-identical to the agentteams-emitted
   `688a5cbc…` (parity test re-pinned + PASS); the deny test is unchanged and the 2-line launcher
   delta (NETNS default + @security backslash rejection) touches no gate, so the VERIFIED result
   carries. **Durability:** the toolchain has since been refreshed (editable install) so it now emits
   `688a5cbc…` and a `researchteam update` will not revert `serve/deploy`; the agentteams change is
   committed (`75ec59b`, PR #10 open). Residual: the editable install tracks the agentteams checkout —
   keep it on the branch or on `main` after PR #10 merges (see
   `tmp/by-week/2026-W36/phase-final-actions.md`). Wiring-verified ≠ enforcement-verified.
2. **Memory not hard-capped** on bare macOS. `--mem-max` is interface-only + loud warning.
3. **No syscall policy** (omitted). seccomp-grade = Linux/Layer B only.
4. **No true no-new-privs.** The setuid restriction is a best-effort, non-exhaustive denylist of known
   system setuid-root binaries by literal path — compensating hardening, not a guarantee, not a
   setuid-bit filter (SBPL cannot express the bit). Verified not symlink-bypassable here (4b), but the
   denylist remains non-exhaustive by construction.
5. **`--cpu-max` is per-process, not per-tree**: a fork-heavy guest gets a fresh CPU counter per
   descendant; aggregate bounding needs `--nproc-max` under a dedicated uid, or cgroups on Linux.
6. **Egress deny does not cover AF_UNIX** local sockets; they remain reachable via `(allow default)`.
7. **Sole-proxy egress is loopback-only.** A remote proxy IP fails closed; remote-address egress
   control lives OOB in PF (`macos-ref/pf-per-tenant-anchor.example.conf`, inert).
8. **Per-tenant net isolation is coarser than netns**, root, and PF flushes on network changes →
   needs a LaunchDaemon.
9. **RLIMIT_NPROC is per-UID**, so tenant isolation needs an operator-provisioned dedicated uid
   (`macos-ref/dedicated-uid-provisioning.example.sh`, inert); the launcher never elevates.
10. Whole tier rests on Apple-**deprecated** `sandbox-exec`; durable primary remains Layer B.

## Notes for the agentteams handoff (Phase 3)

- **Baseline present:** the Linux launcher emitter (`_linux_sandbox_emit.py` + the universal template)
  IS on the agentteams remote (confirmed 2026-09-01; the earlier "drift" was a stale checkout). The
  emitted template is sha `a52ec827…`, one cosmetic line (default `NETNS` name) ahead of baseAgent's
  `7d6f3a51…` pin — the macOS augmentation rebases cleanly onto it.
- **Linux delta for the parity test:** `--cpu-max`/`--nproc-max`/`--mem-max` were previously an
  `unknown arg` hard-fail (exit 2) on Linux; they are now a no-op-with-note (exit 0). Update any Linux
  parity test that asserted "unknown flag → exit 2" for these.
- **Pre-existing latent bug fixed:** the current `build_macos()` proxy branch emits
  `(allow network* (remote ip "$PROXY_ADDR:$PROXY_PORT"))`, which fails at PARSE for any non-loopback
  `--proxy` IP → cryptic SBPL backtrace. The reference fails-honest for remote IPs and emits the
  working `localhost:PORT` form for loopback. agentteams should carry this fix, not only the additions.
- **ASCII-only:** the reference launcher is pure ASCII so the sha256 parity pin cannot drift through a
  UTF-8 re-encode.
