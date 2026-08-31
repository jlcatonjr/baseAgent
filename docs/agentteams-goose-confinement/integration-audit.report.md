# Findings Report — Is agentteams' agent-sandboxing properly integrated into baseAgent?

- **Date:** 2026-08-31 (ISO week 2026-W36)
- **Requested by:** operator
- **Author:** baseAgent Claude session (`baseagent-1a`)
- **Method:** repo + toolchain inspection, git/stash/branch review, one subagent sweep, one
  cross-session query to an `agentteams` peer session (reply pending at time of writing)
- **Status:** AUDITED + REVISED (self-audit pass recorded in §7)

---

## 0. TL;DR

The premise is sound, with one correction: **agentteams' "sandboxing" is a *generative
confinement emitter*, not a runtime library baseAgent imports.** Via open-item **P1-1 (merged,
PR #154, 2026-08-29)** agentteams can emit a macOS **Seatbelt `sandbox.sb` + `GOOSE_SANDBOX`**
boundary for the Goose framework; it already emits a Claude `sandbox` settings block, `denyRead`
read-exclusion, and capability grants. Enforcement is always by the **host** (Claude Code's OS
sandbox / Goose / macOS Seatbelt), never by agentteams at runtime.

baseAgent's own `Projects/CapabilityArchitecture` spec **already designates this as Layer C/D** of
its four-layer confinement model (A = Endo/SES · B = WASM/WASI · C = OS sandbox · **D =
agentteams-emitted macOS boundary**) — so the operator's framing ("agent sandboxing from agentteams,
on top of the WASM and ENDO.js security") is architecturally correct.

**Integration is PARTIAL.** The mechanism exists on the agentteams side and baseAgent has an active
hand-authored Claude sandbox block plus a hand-set `GOOSE_SANDBOX=1`, but the *emission → consumption*
wiring the architecture calls Layer D **is not actually flowing from agentteams into baseAgent**, the
verify-before-trust check is unrun, and the deeper Capability-Manager confinement build (Track C) is
**BUILD-GATED and unbuilt**. Separately: **the work interrupted ~30 min ago was NOT sandbox
integration** — it was Linux-deploy docs; there is no half-finished sandbox change to resume.

---

## 1. What agentteams' "sandboxing" actually is (premise correction)

| Claim in the request | Accurate finding |
|---|---|
| agentteams is "a package that provides agent sandboxing" | Partly. agentteams (`1.0.0rc6`) is primarily an **agent-team infrastructure generator**. It *also* ships a **generative OS-confinement emitter** (`frameworks/_sandbox_emit.py`, `frameworks/_goose_sandbox_emit.py`, `host_features.py`), with a `sandbox` host-feature token for the `claude` and `goose` namespaces. |
| It sandboxes at runtime | No. It **emits** config — a Seatbelt `sandbox.sb`, a Claude `sandbox` settings block, a `GOOSE_SANDBOX` example, `denyRead` read-exclusions, capability grants — which the **host** enforces. agentteams itself confines nothing at run time. This is the honest "ship-an-example, never clobber" contract in the P1-1 request. |
| Useful "on top of WASM and ENDO.js" | Correct, and already designed for. In baseAgent's spec it is **Layer C/D**, the outside-in OS boundary that confines the host process the WASM guest can't (`03-architecture-spec.md` §4.C; `Projects/CapabilityArchitecture/development/C-capability-manager-and-confinement.plan.md` §2.1). |

**Toolchain evidence (active interpreter = `researchteam/.venv`, py3.14):**
```
python -m pip show agentteams   → Package(s) not found        # NOT in the active interpreter
which agentteams                → /opt/anaconda3/bin/agentteams  # a DIFFERENT (anaconda, py3.12) env
python -c "import sys;print(sys.prefix)" → /Users/.../researchteam/.venv
/opt/anaconda3/bin/agentteams --version → agentteams 1.0.0rc6 (editable @ ~/githubrepositories/agentteams)
```

**agentteams P1-1 — provenance (confirmed with the `agentteams-43` peer, live tree):** Goose P1-1
(`f932f15`) **is folded into agentteams' current release** — the repo was squashed into a single
"initial public release" commit `1b151ef` (dated today) that contains all recent security work;
`local main == origin/main == 1b151ef`. The red-team battery reads **0 EXPLOITED / 33 DEFENDED** in
that released state. **Remaining caveats for baseAgent's trust decision (all real):** (1) there is
**no released *tag*** a consumer can pin to guarantee P1-1 is present; (2) the boundary is
**macOS-only** (Linux/Windows stay advisory/outside-in); (3) `verify_goose_sandbox_wiring` verifies
**wiring, not runtime enforcement** — it explicitly refuses to claim enforcement it can't establish,
returning "NOT ENFORCEABLE HERE" off-macOS and, on macOS, OK **plus a "run the manual deny test"
build-variance reminder**. So enforcement in baseAgent's actual Goose build is **UNVERIFIED** until a
deny test is run there. baseAgent's "COMPLETED / merged PR #154" registry line is directionally
right but should be re-pinned to `1b151ef` and qualified (no tag, macOS-only, enforcement-unverified).

---

## 2. How baseAgent's harness is meant to consume it (the design)

- baseAgent's LLM/Goose agents are the **augmented, assumed-adversarial tier**; plain ABM agents
  bypass all confinement (`brief.json`; `C-…confinement.plan.md` §1).
- Four-layer confinement: **A** Endo/SES compartment → **B** WASM/WASI substrate → **C** OS sandbox
  → **D** the *agentteams-emitted* macOS Seatbelt profile. Some Layer-C boundary is **mandatory** for
  the augmented tier because "the host runs with OS authority" — WASM confines the guest, not the host
  (`C-…plan.md` §3 step 6, §4). **agentteams-emitted Layer D is one *option* for supplying that
  boundary, not the only one** (see the operator directive below).
- **Operator directive (2026-08-31) — agentteams is an OPTION, per-model selectable.** A modeler may
  endow the augmented tier with **(i) an agentteams-generated Goose infrastructure** (recipes +
  emitted `sandbox.sb`/`GOOSE_SANDBOX` Layer-D boundary) **or (ii) a blank, simpler Goose
  infrastructure** they build themselves. The harness must support both and let the model choose; the
  agentteams path is a richer default, not a hard dependency. This fits baseAgent's à-la-carte
  capability philosophy (`brief.json`).
- **Platform directive (2026-08-31): cover macOS AND Linux; defer Windows.** The Layer-C/D boundary
  differs by OS: **macOS** uses the agentteams-emitted Seatbelt profile (Layer D); **Linux** uses
  **baseAgent's own** outside-in boundary (Layer C — bwrap + rootless netns + cgroup + egress proxy,
  already proven at the primitive level in `serve/deploy/vm-ontarget-layerc.sh`), because **agentteams
  emits nothing for Linux Goose**. The Linux-Goose gap is that those primitives do not yet **wrap the
  `goose run` process** (`grep goose` in the Layer-C scripts is empty). This plan's Linux work is
  handed off to the native Linux machine alongside `linux-integration-kit.plan.md`.
- The consumption seam is the Goose transport: `augment/backends/goose_adapter.py` drives
  `goose run` headlessly and is explicitly derived from agentteams patterns (its docstring names the
  "agentteams→Goose" transport and "agentteams runtime-pattern-guide best practice").

---

## 3. What is DONE

1. **agentteams P1-1 is in agentteams' current release** — Goose macOS Seatbelt emission
   (`_goose_sandbox_emit.py`, `is_sandbox_capable('goose')==True` on macOS), folded into release
   commit `1b151ef`; `local main == origin/main`. Red-team battery 0 EXPLOITED / 33 DEFENDED there
   (per `agentteams-43` peer, live tree). *Caveats: no pinnable tag; macOS-only; enforcement (vs
   wiring) unverified — see gap C.*
2. **baseAgent harness already engages the Goose sandbox mechanism**: `goose_adapter.py:107,118,146-147`
   sets `env["GOOSE_SANDBOX"]="1"` when `sandbox=True` (default), as documented defence-in-depth.
3. **Active Claude-harness confinement in baseAgent**: `.claude/settings.json` carries a
   constitutional PreToolUse gate **and** a workspace-confinement `sandbox` block
   (`allowWrite:["."]`, `allowUnsandboxedCommands:false`, `denyWrite` over the control-plane files).
   *Loads after a Claude Code restart (macOS Seatbelt).*
4. **Cross-orchestrator coordination fully recorded**:
   `.github/agents/references/cross-orchestrator-requests/2026-W35-agentteams-goose-os-confinement.md`
   (the request) and `adjacent-repos.md` / `adjacent-repos-coordination-log.csv` (marks P1-1
   COMPLETED, 2026-08-29).

---

## 4. What is INCOMPLETE (the gaps)

| # | Gap | Evidence |
|---|---|---|
| **A** | **Toolchain unavailable in the active interpreter.** agentteams is not in `sys.prefix`; `which` resolves to a foreign anaconda env — the exact mismatch `CLAUDE.md` names ("treat the toolchain as unavailable"). Emission/regeneration can't be trusted from this env. | §1 toolchain block |
| **B** | **baseAgent consumes the Goose sandbox *mechanism* by hand, not the agentteams-*emitted* profile.** No `sandbox.sb` exists anywhere in baseAgent (`find . -name sandbox.sb` → none); `GOOSE_SANDBOX=1` is set directly, and the Claude `sandbox` block is *hand-authored* (agentteams does not emit for bridge targets — `host_features.py`, and the settings.json `_comment`). So the Layer-D "emission→consumption" flow the architecture calls for is not actually flowing from agentteams. *Under the new optionality directive this is the "agentteams-generated" branch that is not yet wired; the "blank/simpler" branch is effectively today's default.* | `.claude/settings.json:1-15`; `goose_adapter.py:146`; `find` |
| **C** | **verify-before-trust residual OPEN — and enforcement, not just wiring, is what's missing.** Per the peer: `verify_goose_sandbox_wiring` checks only whether the emitted boundary is *wired into* live config, **not** that it *enforces* at runtime; on macOS it returns OK **plus a "run the manual deny test" reminder**. That deny test has **not** been run against baseAgent's actual Goose build (CLI vs Desktop). Provenance is now settled (in `1b151ef`) but there is **no pinnable release tag** and the boundary is **macOS-only**. | peer reply Q2; `C-…plan.md` §4 rows "GOOSE_SANDBOX build variance", "P1-1 provenance beyond local" |
| **D** | **Track C (Capability-Manager + Layer A/B/C wiring) is BUILD-GATED and unbuilt** — planning only, blocked on (1) operator go and (2) Track-G empirical confinement evidence. This is the deeper "wire agentteams confinement into the harness" work. *(The red-team battery being green — 33 DEFENDED — removes one earlier blocker on adopting agentteams' constitutional audit, but does not lift the Track-C build gate.)* | `C-…plan.md` BUILD-GATE banner, §3 step 0; peer reply Q3 |
| **E** | **RESOLVED (agentteams peer, this session).** The `goose-os-confinement.steps.csv` all-`pending` rows **were** genuinely stale (steps 1-8 shipped in `f932f15`/`1b151ef`) — the peer marked them done. But P1-1's **`open` status is CORRECT, not stale**: `f932f15` shipped only the **Goose-macOS slice**; P1-1 as a whole = OS write-enforcement for *all* non-Claude hosts, and codex/copilot-cli/agents-md stay advisory-only while Goose on Linux/Windows has no native OS sandbox. Peer appended a Rule-13 cross-reference recording exactly what shipped vs what remains. **Net for baseAgent: Layer D is a Goose-**macOS-only** slice** — reinforcing gaps B/C, not a bookkeeping nit. | agentteams peer reply; `privilege-open-items.csv:6` |
| **F** | **The interrupted ~30-min session was NOT sandbox integration.** Recent edits (16:36-16:37) + last commits (`4c93e5e`…) are the **Linux-deploy runbook**; the stash `WIP on production-phases` is **researchteam agent-doc parallelization**; the uncommitted diff is a **bridge-manifest refresh**. There is no half-finished sandbox change to resume. | git log; `git stash show`; `git diff --stat` |

---

## 5. Direct answer to "have we properly integrated agentteams as part of baseAgent?"

**No — integration is partial, and it is not what the last session was doing.** The confinement
*mechanism* is designed-in and the upstream emitter is merged, but (i) the emitted Layer-D profile
is not consumed by baseAgent (gap B), (ii) the enforcement is unverified against the live Goose
build (gap C), (iii) the deeper Capability-Manager build is gated (gap D), and (iv) the toolchain
is not installed in the working interpreter (gap A). The active protection today is the
**hand-authored** Claude sandbox block + `GOOSE_SANDBOX=1` env — real defence-in-depth, but not the
agentteams-emitted, verified boundary the architecture specifies.

---

## 6. Collaboration status (per operator directive)

- Queried peer session `agentteams-43`; **reply received and reconciled into §1/§3/§4.** Confirmed:
  emission is **purely generative + host-enforced** (agentteams enforces nothing at runtime); Goose
  P1-1 is **in release `1b151ef`** but has **no pinnable tag, is macOS-only, and is
  wiring-verified-not-enforcement-verified** (run a deny test in the target Goose build); the
  red-team battery reads **0 EXPLOITED / 33 DEFENDED** in the released state (E3 closed, not
  EXPLOITED). Peer's initial git-anomaly caveat was retracted as benign (squash-release).

## 7. Self-audit pass (what this revision changed)

1. **Corrected an over-strong draft conclusion** that "agentteams provides no sandboxing / the
   premise is a misunderstanding" (an early subagent framing). Direct evidence (P1-1 merge, the
   `_sandbox_emit`/`_goose_sandbox_emit` modules, the `sandbox` host-feature, baseAgent's own
   Layer-D dependency row) shows agentteams **does** provide *generative* confinement. Revised to
   the accurate "emitter, host-enforced" framing.
2. **Separated two senses of "integrate agentteams"** that were being conflated: (i) agentteams as
   baseAgent's *agent-infrastructure generator/bridge* (the update/bridge-refresh layer — what the
   last session touched) vs (ii) agentteams' *sandbox emission* as baseAgent's Layer-C/D confinement
   (what the operator is asking about). §4 gap F makes the distinction explicit.
3. **Added the stale-ledger discrepancy (gap E)** after cross-checking agentteams' own open-items
   CSV against baseAgent's registry — the two repos disagree on P1-1 status.
4. **Reconciled Track-C/red-team status with the peer's live read**: red-team is green (33 DEFENDED,
   E3 closed) — one earlier blocker gone — but the Track-C build gate stands.
5. **Post-peer revision (round 2):** corrected P1-1 provenance from "contested/unmerged" to "in
   release `1b151ef`, no pinnable tag, macOS-only, enforcement-unverified"; sharpened gap C from
   "wiring unverified" to "**enforcement** unverified — the agentteams verifier checks wiring only."
6. **Optionality directive folded in (round 3):** agentteams Layer-D is now framed as one
   *selectable* option (vs a blank/simpler Goose infra), reshaping gap B and the plan's Phase 4.
