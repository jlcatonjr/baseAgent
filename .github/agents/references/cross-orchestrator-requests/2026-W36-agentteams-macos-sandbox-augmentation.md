# Request — macOS sandbox augmentation (onto the existing Linux launcher emitter)

- **From:** baseAgent `@orchestrator` (operator-directed, 2026-W36)
- **To:** agentteams `@orchestrator` / sandbox emitter owner
- **Re:** bring the macOS branch of the provider-agnostic confinement launcher toward Linux-parity,
  emitted so every newly-created and newly-updated team inherits it.
- **Status:** COMPLETED — clearance recorded (§7, CLEAR-WITH-CONDITIONS), drift refuted (§2),
  implemented + committed in agentteams (`75ec59b`, PR #10), baseAgent re-synced/re-pinned to
  `688a5cbc`. **Outcome + current state:** see the RESPONSE doc
  (`…-macos-sandbox-augmentation.RESPONSE.md`). Sections §6–§8 below are point-in-time handoff notes,
  superseded by that RESPONSE.
- **Companion plan:** baseAgent `tmp/by-week/2026-W36/macos-sandbox-augmentation-parity.plan.md`

---

## 1. Directive

Rely on the OS-independent core; add macOS-specific augmentation **only** for features the Linux
sandbox expresses but macOS cannot express through the core. Where even the augmentation cannot
reach parity, **fail honest** (label the residual, defer to Layer B / a Linux host) — never emit a
confined claim that does not enforce. Emit the result for **all** frameworks.

## 2. Baseline status — Linux launcher emitter IS present (drift verdict CORRECTED)

An earlier baseAgent Phase-0 pass, reading an **un-fetched** local checkout (the anaconda editable
clone stuck at `1b151ef`), reported the Linux emitter as absent. **An operator `git fetch --all`
(2026-09-01) refuted that:** `origin/main` = 17 commits; `bb2ecea` and `bd7521a` **both exist**;
5 commits touch `confine-run`/`_linux_sandbox_emit`; and `frameworks/_linux_sandbox_emit.py` +
`templates/universal/sandbox/confine-run.sh` are present. The RESPONSE doc's landing claim is
corroborated. It was a stale checkout, not drift — exactly the caveat Phase-0 flagged.

**This is therefore a SINGLE-part handoff: add the macOS augmentation onto the existing baseline.**
One thing to note: the current emitted template is sha **`a52ec827…`**, which differs from the sha
baseAgent pins (`7d6f3a51…`) by **exactly one cosmetic line** — the default `NETNS` value
(`baseagent-egress` → `agentteams-egress`), *outside* `build_macos()`. The macOS augmentation diff
applies cleanly onto `a52ec827…`; the resulting emitted launcher will differ from baseAgent's
`f80cb2ba…` reference only by that same one NETNS line. (baseAgent will re-pin to the new canonical
sha at Phase 4 — its `7d6f3a51…` pin is now one cosmetic revision behind regardless of this work.)

## 3. Reference bytes (authored + verified in baseAgent Phase-1)

- Augmented prototype (post-review, corrected): baseAgent scratchpad `confine-run.macos-ref.sh`
  **sha256 `f80cb2ba27262677d7c6e4613f2a27ee6ecfdf5dbd552b235904f7999941a26d`** (ASCII-only for pin
  stability), and the self-contained additive diff `confine-run.macos-ref.diff`. **All changes are
  in the macOS (`build_macos`) branch + arg parsing; the Linux (`bwrap`) branch is untouched** and
  treats the three new resource-cap flags as no-ops (Linux reaches those via cgroups on its OOB
  path). This is the reference agentteams should emit; consuming projects sha-pin it.
- Inert Tier-B examples: `dedicated-uid-provisioning.example.sh`, `pf-per-tenant-anchor.example.conf`
  (self-guarded, never auto-run, never elevate).
- Deny test: `mac-escape-tests.sh` (invokes the launcher directly; auto-detects the outer sandbox
  and refuses false PASS when nested).
- Launcher runbook draft: `confine-run-macos.runbook.md`.

## 4. Patch spec (parity target = the LAUNCHER path only, not the Goose emitter)

1. **`templates/universal/sandbox/confine-run.sh` `build_macos()`** — apply the reference diff:
   - **Tier A (in-core, unprivileged):** `--cpu-max SEC` → `ulimit -t` (RLIMIT_CPU, DoS-bound,
     kernel-enforced); `(deny process-exec* (literal …))` denylist of the known macOS system
     setuid-root binaries (never `(with no-sandbox)`); DNS-through-proxy contract comments.
   - **Tier B (interface only, NEVER elevates):** `--nproc-max N` → `ulimit -u` with a loud caveat
     that it isolates only under an operator-provisioned dedicated uid. **No uid-drop code.**
   - **Tier C (fail-honest):** `--mem-max MiB` accepts the flag, prints a LOUD "memory UNCAPPED on
     macOS" warning, proceeds. **No syscall filtering emitted at all** (operator decision 2026-W36).
   - **REQUIRED FIX (not just an addition):** SBPL's network address filter accepts **only** host
     `*` or `localhost` (verified 26.5.2 arm64) — `(remote ip "<real-IP>:port")` **fails at parse.**
     The *current* proxy branch emits exactly that for a non-loopback `--proxy` → an unparseable
     profile and a cryptic runtime death. The reference **fails closed** (die) for a non-loopback
     proxy IP and emits the working `localhost:PORT` form for loopback. Carry this fix.
2. **`frameworks/_linux_sandbox_emit.py`** carries the new launcher bytes verbatim (single source of
   truth; consuming projects sha-pin). Do **not** claim single-source with
   `_goose_sandbox_emit._build_seatbelt_profile` — if that Goose profile is updated for consistency
   it is a separate, explicitly-secondary change.
3. **`host_features.py`** — new manifest field `mac_resource_caps`; rewrite
   `privilege_profile_advisory` to state honestly what macOS augments (Tier A/B) vs. WON'T-DO
   (Tier C: memory, syscall, true no-new-privs). No syscall-filtering field.
4. **`base.extra_output_files`** — wire the launcher + `mac-escape-tests.sh` into **every** framework
   (claude, goose, codex, copilot-vscode, copilot-cli, agents-md), matching the launcher's existing
   agents-dir-depth handling. Tier-B OOB scripts ship as inert examples.
5. **Tests:** `tests/test_mac_sandbox_augment.py` — emission, flag gating, the proxy fail-closed
   path, and the honest advisory. **Add a test that a non-loopback `--proxy` fails closed.**
6. **Docs:** `workspace-privilege-scoping.md` — macOS augmentation runbook + honest residuals.

## 5. Honest residuals (must survive VERBATIM into emitted code + docs)

Memory not hard-capped on bare macOS (Tier C); no syscall policy (omitted); setuid path is a
denylist = compensating hardening, **not** no-new-privs; sole-proxy egress is **loopback-only**
(remote-address egress control lives OOB in PF); per-tenant net isolation is coarser than netns,
root, PF-churn-prone; whole tier rests on Apple-deprecated `sandbox-exec` (durable primary = Layer
B); **wiring-verified ≠ enforcement-verified** — no macOS boundary is claimed to confine until
`mac-escape-tests.sh` passes on that box's actual build in an **unnested** context.

## 6. Verification status handed over

baseAgent ran `mac-escape-tests.sh` on macOS 26.5.2 arm64: the **RLIMIT_CPU mechanism gate PASSES
(trustworthy, kernel-enforced)**; the profile-dependent gates (write/read/egress/setuid-exec)
returned **UNTRUSTED** because a nested `sandbox-exec` under Claude Code's own Bash sandbox returns
`sandbox_apply: Operation not permitted` (guest never starts). Those gates need an operator re-run
in a plain, unnested Terminal — expected result: gates 1–4 PASS, both CPU lines PASS, NPROC/mem N/A,
0 fail. No false PASS was recorded.

## 7. Clearance + operator preconditions

- baseAgent `@security` design-time clearance: **CLEAR-WITH-CONDITIONS** (2026-W36). No escalation
  introduced (no sudo/launchctl/uid-drop; ulimit sub-shell injection closed by `is_posint`;
  fail-honest integrity confirmed; proxy fail-closed is strictly safer). **Binding conditions the
  emission MUST carry (verified before emit):**
  - **C1 (only remaining injection gap):** numeric-validate `PROXY_PORT`; reject/escape `"`/newline
    in `$SCRATCH`, `--writable`, `--exclude`, and credential-MASK paths — all are interpolated
    verbatim into the generated `.sb`, so untrusted argv could inject SBPL directives and widen the
    profile. *(Applied in the corrected reference; see §3.)*
  - **C2:** ship the setuid denylist labeled **non-exhaustive**, with a `find / -perm -4000 -o -perm
    -2000` reconciliation note.
  - **C3:** the §5 honest residuals survive **verbatim** into emitted code + docs; no "confined"
    claim until `mac-escape-tests.sh` passes on-host, **unnested, with positive controls**.
  - **C4:** append the verdict to baseAgent `references/security-decisions.log.csv`
    (`conditions_verified=pending`) — **operator-OOB** (that ledger is `denyWrite` by design).
- baseAgent `@adversarial` reference audit folded into the corrected reference (§3): positive
  controls + path-aliasing gates added to the deny test (H1/H2); per-process CPU-cap label, rlimit-
  vs-Seatbelt header, `::1`/`--check` divergence, and **ASCII-only emitted strings to protect the
  sha-pin** (H1,H2,M1–M5,L2–L4). agentteams must add a **round-trip byte-parity test** (emitter
  output == reference) and a **non-loopback-`--proxy` fail-closed test**.
- Operator OOB (baseAgent `tmp/by-week/2026-W36/phase0-operator-actions.md`): install
  `researchteam[update]` into the active venv (toolchain currently unavailable per CLAUDE.md
  mismatch); `git fetch --all` in agentteams to confirm the §2 drift verdict.

## 8. Hand-back

On completion, reply with a RESPONSE doc: the new canonical `confine-run.sh` sha (baseAgent updates
`tests/test_confine_run_parity.py`) and the emitted macOS runbook path. baseAgent then re-syncs
byte-identical and re-runs `mac-escape-tests.sh` against the **emitted** launcher (Phase 4).
