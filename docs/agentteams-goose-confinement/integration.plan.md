# Plan — Complete agentteams sandbox integration into baseAgent (Layer C/D)

- **Date:** 2026-08-31 (ISO week 2026-W36)
- **Owner:** baseAgent `@orchestrator`
- **Realizes gaps A–E** from `agentteams-baseagent-integration-audit.report.md`
- **Status:** AUDITED + REVISED (self-audit in §6). **PLANNING ONLY — authorizes no framework code.**

---

> ## ⚠ SCOPE / GATE BANNER (read first)
> This plan finishes the **consumption of agentteams' emitted OS-confinement** (Layer C/D) and its
> **verify-before-trust** check for baseAgent's *augmented* Goose tier. It does **not** unblock and
> does **not** perform Track C's Capability-Manager / Layer A/B build — that stays BUILD-GATED on
> operator-go + Track-G evidence (`C-…confinement.plan.md`). Phases 1–3 below are non-code
> (toolchain, emission, verification harness authoring); Phase 4 is a small, reversible harness
> wiring change and is the only step that touches framework code — it is **gated on the operator's
> explicit go** and on Phase 3 passing.

---

## 1. Objectives

1. Make the agentteams toolchain **available and correct** in a known interpreter, and **pin the
   agentteams source SHA** (`1b151ef` — there is no release tag) that contains Goose P1-1 (gap A/C).
2. **Make the augmented Goose tier's infrastructure a modeler-selectable OPTION** (operator directive):
   `goose_infra = "agentteams" | "blank"`. The **agentteams** option consumes an agentteams-*generated*
   Goose infrastructure; the **blank** option is a simpler, self-built Goose infra (≈ today's behavior:
   `GOOSE_SANDBOX=1` env, no emitted profile). Neither is hard-wired; the model chooses (gap B).
   **The OS boundary behind each option is platform-specific (see the matrix below).**
3. **Cover BOTH macOS and Linux** (operator directive 2026-08-31; **Windows explicitly deferred**):

   | Platform | Layer-C/D boundary for the augmented Goose tier | Source |
   |---|---|---|
   | **macOS** | agentteams-emitted Seatbelt `sandbox.sb` + `GOOSE_SANDBOX` (**Layer D**) | agentteams P1-1 (`1b151ef`) — emitted |
   | **Linux** | **outside-in**: wrap `goose run` in baseAgent's existing **bwrap + rootless netns + cgroup + egress-proxy** boundary (+ seccomp/Landlock) (**Layer C**) | **baseAgent** `serve/deploy/vm-ontarget-layerc.sh` etc. — agentteams emits NOTHING here |
   | **Windows** | deferred | — |

   *Key fact:* agentteams' Goose emission is **macOS-only**; on Linux the boundary is baseAgent's own
   outside-in Layer C. baseAgent already proves the Linux **primitives** enforce
   (`vm-ontarget-layerc.sh`: netns-egress-deny, bwrap-write-deny, NoNewPrivs), but **they do not yet
   wrap the Goose process** (`grep goose` in the Layer-C scripts is empty) — that wrapping is the
   Linux-Goose work.
4. **Verify before trust, per platform**: macOS — `verify_goose_sandbox_wiring` (wiring) **+** a manual
   deny test under the emitted profile; Linux — a Goose-specific proof-of-denial (write-outside-root,
   sibling-scratch-read, raw-egress all denied) with `goose run` inside the bwrap/netns boundary.
   Enforcement, not just wiring, before any "confined" claim (gap C).
5. **Reconcile the cross-repo ledger** so agentteams' P1-1 status matches reality (re-check vs
   `1b151ef`) (gap E).
6. Leave a clean **decision record** on whether to proceed to Track C (gap D) — do not build it here.

## 2. Non-goals (owned elsewhere / explicitly out)

- Building the Capability-Manager, Layer A (SES) / Layer B (WASM) wiring — **Track C, BUILD-GATED**.
- Weakening the existing Claude `.claude/settings.json` sandbox block or the constitutional gate.
- Any Linux/Windows OS-enforcement claim beyond "advisory / outside-in guidance" (honest fail-closed).
- Pushing/merging changes in the **agentteams** repo — coordination-only, governed by agentteams'
  own `@security` (Repo-Liaison Invariant Core).

## 3. Phases

### Phase 0 — Gate check (blocks everything)
Confirm this is a consumption+verification task only; confirm operator authorization for the Phase-4
harness edit is **not yet assumed**. If any Phase-4 prerequisite is unmet, stop before Phase 4 and
report.

### Phase 1 — Toolchain resolution (gap A) — non-code
1. Decide the **canonical interpreter** for agentteams emission in baseAgent's context (recommend a
   dedicated baseAgent venv, or the anaconda env where `agentteams 1.0.0rc6` already resolves).
2. Install/confirm the pinned pair: `python -m pip show researchteam agentteams` both resolve in the
   **same** `sys.prefix`; `which` agrees. **Pin agentteams to source commit `1b151ef`** (the current
   release contains Goose P1-1 but exposes **no release tag** — pin the SHA, and re-verify P1-1 is
   present in whatever is installed). Record the resolved SHA/version.
3. Document the chosen env in `docs/agentteams-update-policy.md` (or a short note) so the mismatch
   can't silently recur.

### Phase 2 — Produce the per-platform boundary (gap B) — non-code (generates config, not framework code)
4. **macOS (Layer D):** from the canonical env, run the agentteams **goose sandbox emission**
   (`--target-host-features goose:sandbox` per `host_features.py`), producing an **inert** `sandbox.sb`
   example + `GOOSE_SANDBOX` config example. **Ship-an-example, never clobber** live config. Place
   under a clearly-marked path (e.g. `augment/sandbox/goose.sandbox.sb.example`).
5. **Linux (Layer C — agentteams emits nothing here):** define the outside-in wrapper that runs
   `goose run` inside baseAgent's existing **bwrap + rootless netns + cgroup + egress-proxy** boundary,
   reusing `serve/deploy/vm-ontarget-layerc.sh` / `egress-netns-wiring.sh` primitives (do NOT
   reimplement — anti-sprawl). Add seccomp/Landlock write-confine + sibling-read-exclude. Emit an
   inert launcher/profile example, not a live wiring.
6. Diff both boundaries against baseAgent's requirements: `deny file-write*` outside scratch root;
   `deny file-read*` of credential stores **and sibling/model scratch roots**; **`deny network*` by
   default** with only the sanctioned LLM endpoint re-allowed via egress proxy. Record any deviation
   as a finding, not a silent edit.

### Phase 3 — Verify before trust, per platform (gap C) — non-code (authors + runs verifiers) — **runs on the native Linux machine + a macOS host**
7. **macOS:** run `verify_goose_sandbox_wiring` (agentteams `--check-wiring` analog, wiring only)
   against the **actual** Goose build (CLI vs Desktop detected), then a manual proof-of-denial under
   the emitted profile.
8. **Linux (the native Linux box):** run a **Goose-specific** proof-of-denial — `goose run` inside the
   bwrap/netns wrapper, assert write-outside-scratch, sibling-scratch-read, and raw-egress are all
   **denied**. Extend `serve/deploy/layerc-escape-tests.sh` with a Goose case (today it covers the
   primitives, not Goose).
9. For **either** platform: if any denial fails, mark that platform's boundary **UNVERIFIED** and stop
   — do not claim enforcement. Record results in `docs/residuals-register.md` (R2 / GOOSE_SANDBOX
   residual) and the report, per platform.

### Phase 4 — Harness: the modeler-selectable, platform-aware Goose-infra option (gap B) — **framework code, operator-gated, reversible**
10. **Only after operator go + Phase 3 green for the target platform:** add a **selector** to the
    augmented-tier construction seam — `goose_infra: Literal["agentteams","blank"] = "blank"` (safe
    default = today's behavior).
    - **`"blank"` branch:** current path — simpler self-built Goose infra, `GOOSE_SANDBOX=1` env, no
      emitted profile. Zero behavior change; the regression-safe default.
    - **`"agentteams"` branch, platform-dispatched:** **macOS** → launch Goose under the emitted
      `sandbox.sb` (`sandbox-exec -f …` / verified `GOOSE_SANDBOX`); **Linux** → launch `goose run`
      inside the bwrap/netns/cgroup/egress wrapper (Phase 2 step 5). Keep `GOOSE_SANDBOX=1` as
      defence-in-depth (never the primary control). Refuses to *claim* confinement unless Phase-3
      enforcement was verified on that platform's build.
    - Wire the selector through `augment/backends/goose_adapter.py` (`sandbox_profile: Path | None`)
      and the augmentation endowment so a model mixes agentteams-backed and blank agents freely.
    Additive + test-covered; the agentteams path is a richer option, not a dependency.
11. Add harness tests for **both** branches on **both** platforms: (a) `"agentteams"` agent has
    writes-outside-root / raw-egress denied (macOS profile; Linux wrapper); (b) `"blank"` agent
    behaves exactly as today; (c) plain (non-augmented) agents untouched by either; (d) **Windows /
    other unsupported** → the `"agentteams"` path degrades honestly (advisory, no false enforcement
    claim).

### Phase 5 — Cross-repo reconciliation (gap E) + Track-C decision record (gap D) — non-code
12. **Ledger already reconciled this session** (agentteams peer marked the `goose-os-confinement.steps.csv`
    rows done and kept P1-1 `open` correctly, since only the Goose-macOS slice shipped). Remaining:
    confirm the Rule-13 cross-reference is present and that baseAgent's registry line is re-pinned to
    `1b151ef` with the macOS-only / no-tag / enforcement-unverified qualifiers.
13. Write a one-paragraph **Track-C go/no-go decision record**: state per-platform Layer-C/D
    consumption status (verified or not), and that Track C's Capability-Manager build remains gated on
    operator-go + Track-G evidence. Update `adjacent-repos-coordination-log.csv`.

### Phase 6 — Closeout
14. `@adversarial` + `@conflict-auditor` over the changed set; update the daily work summary per
    Constitutional Rule 10.

## 4. Execution environment / handoff (operator directive 2026-08-31)
- **This plan is handed off to the native Linux machine, together with `linux-integration-kit.plan.md`.**
  The two are complementary: the Linux-integration kit stands up baseAgent on the Linux box (deploy,
  egress, telemetry, acceptance battery); **this plan adds the Goose-on-Linux confinement wrapper +
  deny test on top of that same box.** Run the kit first (or to its go-live point), then Phases 2 (step
  5), 3 (step 8), 4 (Linux dispatch) here.
- **macOS-side steps** (Phase 2 step 4 emission; Phase 3 step 7) run on a macOS host and their inert
  artifacts travel with the repo to the Linux box.
- **Windows is explicitly deferred** — no Windows enforcement is attempted or claimed.

## 5. Sequencing / parallelism
- Phase 1 precedes Phase 2. Phase 5 step 12 (ledger, already largely done) runs in parallel with
  Phases 1–3. Phase 4 is strictly gated on operator-go **and** Phase 3 green **for the target platform**
  (macOS and Linux verified independently — one may be green while the other is pending).

## 6. Honest ceilings
- **T6 exfil residual stays OPEN**: "confined" means fs-confined + read-excluded +
  network-default-denied-to-one-endpoint — **never** "cannot exfiltrate."
- **Two enforcement sources, both real, neither universal:** macOS = agentteams-emitted Seatbelt
  (Layer D); Linux = baseAgent's own bwrap/netns/cgroup/egress outside-in (Layer C). **Windows
  deferred** — advisory only, no OS enforcement claimed.
- **agentteams P1-1 has no pinnable release tag** — the integration pins a SHA (`1b151ef`) and
  re-verifies P1-1 is present; a future released tag should replace the SHA pin.
- **The `"agentteams"` option must never *claim* enforcement it hasn't proven** on the live Goose
  build (wiring-verified ≠ enforcement-verified); the `"blank"` option makes no OS-enforcement claim.
- This plan does **not** cure Route-C native forgeability, nor build the Capability-Manager.
- Enforcement is the **host's** (Claude Code / Goose / Seatbelt); agentteams only emits.

## 7. Self-audit pass (what this revision changed)
1. **Split the operator-gated code edit (Phase 4) from the non-code emission/verification (Phases
   1–3)** so the plan can deliver verified value without tripping the standing "no premature build"
   guardrail; only Phase 4 touches framework code and it is explicitly gated.
2. **Added the verify-before-trust phase as a hard stop** (Phase 3) rather than folding it into
   wiring — matches `C-…plan.md`'s "never trust the boundary before a proof-of-denial."
3. **Made Phase 4 feature-flagged/reversible** (degrade to current behavior) after noting an
   un-flagged edit could regress the working live-Goose path.
4. **Added the cross-repo ledger reconciliation (Phase 5 step 11)** once the audit surfaced the
   stale agentteams P1-1 status — originally absent from the draft.
5. **Explicitly fenced off Track C** so the plan is not misread as authorizing the gated build.
6. **Round 2 (post-peer + operator directive):** reframed Phase 4 from a single "consume the emitted
   profile" edit into a **modeler-selectable `goose_infra` option** (`agentteams` vs `blank`), with the
   blank branch as the regression-safe default; pinned agentteams at SHA `1b151ef` (no release tag);
   sharpened Phase 3 to require an **enforcement** deny test, since the agentteams verifier proves
   wiring only.
7. **Round 3 (macOS + Linux directive, Windows deferred):** added the platform matrix (macOS = emitted
   Seatbelt Layer D; Linux = baseAgent bwrap/netns Layer C wrapping `goose run`, since agentteams emits
   nothing for Linux Goose); made Phase 2/3/4 platform-split; added the Linux-Goose deny test extending
   `layerc-escape-tests.sh`; added the **§4 handoff** pairing this plan with `linux-integration-kit.plan.md`
   on the native Linux box; updated Phase 5 to reflect the ledger already reconciled with the agentteams
   peer this session (P1-1 correctly stays `open` as a macOS-only slice).
