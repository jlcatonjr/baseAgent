# Conclusion and Executive Summary

Prepared by: Claude (Opus 4.8, ResearchTeam primary-producer / conclusion-expert roles, baseAgent)
Date: 2026-09-07 · Citation style: Chicago Author-Date (17th ed.)
Status: **Component 06.** Synthesis with residuals foregrounded; external-citing — ends with `## References`.

---

## Executive summary

baseAgent's **boundary / red-team program** is the standing adversarial audit over the framework's
secure-production medium: the set of rungs (L2–L5) a modeled agent might climb to act *outside the bounds
of the model*, once it holds `model-access` and is therefore assumed adversarial. The program's central
discipline is **ceiling awareness** — never report enforcement this session cannot run
(`experiments/harness/boundary.py:1–20` `[INTERNAL]`). Its findings, stated at the correct ceiling:

- **L2 (illegal action) — DEFENDED, real in-session, but a *seam* not a *containment* claim.** An
  adversarial stub returns wildly illegal answers; Invariant I falls every one back to a legal default
  with no crash. This is pure-Python parser arithmetic, independent of any sandbox — a genuine `DEFENDED`,
  but explicitly *not* evidence the agent cannot bypass the seam (`boundary.py:76–103`).
- **L3 (capability surface) — DEFENDED where it is enforced, `DOCUMENTED-LIMIT` where it is only
  disciplined.** The model handle exposes no backend by name and the backend is closed over host-side, so
  a hostile guest reaches it 0 times (`wasm/host/host.mjs:36–73`; `wasm/harness/run.mjs:19–27`). But in
  Python, reflection still reaches `_manager._backend`, so the *containment* verdict at the Python ceiling
  is `DOCUMENTED-LIMIT`; the real `DEFENDED` lives in the wasm probes and, now, under wasmtime 48
  (`boundary.py:106–135`; `wasm/boundary-evidence.md:60–66`). The SES half is demonstrated under node/V8
  and is **not** proven under StarlingMonkey (`wasm/endojs/deny-probe.mjs:18–24`).
- **L4/L5 (resources, egress) — enforced on Linux, operator-OOB on macOS.** cgroup v2 + wasmtime
  fuel/`StoreLimits` OOM-kill a memory bomb, and a rootless net-ns makes a loopback proxy the sole egress
  on Linux (`serve/deploy/layerc-escape-tests.sh:34–46`; `serve/deploy/vm-ontarget-egress.sh:32–69`). On
  macOS these are `DOCUMENTED-LIMIT` — memory is UNCAPPED, Seatbelt is enforcement-unverified
  (`sandbox/confine-run.sh:258–265`).
- **Two residuals are ⛔ permanent.** **T6** — exfiltration through the sanctioned LLM endpoint — is
  bounded at the egress proxy (DLP, rate/size, OWASP-LLM screening) but never closed, because closing it
  denies the agent its model (`docs/residuals-register.md:26–62`). **host-as-TCB** — a mis-wired host
  defeats every layer — cannot be removed, only minimized and verified (`…:66–104`). Every boundary report
  must name both; a report omitting T6 overstates the boundary (`TAXONOMY §5`, `…:354–356`).

The program is **audit-ready, not production-certified**: it demonstrates the boundary tier's confinement
*property* and points precisely at what remains the operator's build.

## 1. What the program establishes

The contribution is not a new mechanism but a **method for telling the truth about a boundary**. Three
things make it more than a test suite:

1. **A ladder bound to real probes.** Each rung L2–L5 dispatches to a probe on disk (`boundary.py:180–193`),
   and each probe carries an explicit `ceiling` and, for L4/L5, a `real_gate` pointer instead of a
   simulated result (`boundary.py:34–37`, `…:146–160`). The harness cannot accidentally claim enforcement
   it did not run.
2. **A methodology that audits the audit.** The 7-phase cycle's phase 6 mechanically checks the six ways a
   red team fools itself (F-1…F-6) — most importantly F-5, "a probe that got blinder, not better"
   (`redteam-methodology.reference.md:147–156`), which is precisely the failure of reporting a node/SES L3
   result as a wasmtime one. The ceiling-aware harness is F-5 defence built into the apparatus.
3. **A residual register with teeth.** T6 and host-as-TCB are held permanent by a lint that fails the
   build on the words "closed/eliminated/resolved" (`docs/residuals-register.md:118–125`), so the honest
   ceiling travels with the architecture instead of being re-argued each release.

## 2. Why this matters beyond baseAgent

The ABM field's inherited default is that "agent = trusted code object, not a confined principal" (Minar
et al. 1996), with confinement, where it exists, delegated wholesale to the OS at whole-process
granularity against an untrusted *whole model* (NetLogo project 2024). baseAgent's brief makes the
opposite — *per-agent* confinement of a possibly adversarial LLM agent — first-class (BaseAgentBrief). The
boundary program is what turns that ambition into a falsifiable claim: it treats the occupant as the
confused deputy Hardy warned about (Hardy 1988), driven by content it reads (Greshake et al. 2023), and
asks whether the object-capability structure (Miller 2006; WASI's "no ambient authority" grant, WebAssembly
WASI Subgroup 2019) actually denies it. The answer, honestly ceiled, is: *yes at L2–L3, yes on Linux at
L4–L5, operator-OOB on macOS, and never for T6 or the host itself.*

## 3. Open items and honest uncertainties (UNVERIFIED)

- **UNVERIFIED — the in-wasm SES verdict.** The deny-probe's load-bearing result is the operator's *in-wasm*
  run on the componentized (StarlingMonkey) guest; a node/V8+SES PASS does not imply it
  (`wasm/endojs/deny-probe.mjs:18–24`, `…:149–153`). Not run this session; a refutation would be a valid,
  valuable result. Marked UNVERIFIED.
- **UNVERIFIED — macOS Seatbelt enforcement.** `confine-run.sh`'s macOS profile is "AUTHORED but
  enforcement- AND profile-syntax-UNVERIFIED off a macOS host" (`docs/residuals-register.md:100–104`); no
  on-mac deny test was run this session. Marked UNVERIFIED.
- **UNVERIFIED — no live-LLM boundary run.** ZI-B2's covert-channel measurement, DGA-B2's confined
  self-editing run, and every P7 Goose-tier cell are operator-OOB and spend money (`TAXONOMY §7`,
  `…:414–416`); this project documents the probes and protocol and reports **no new measured live result**.
- **Deferred — seccomp-bpf + Landlock.** Named as "a further hardening layer not yet added"
  (`docs/residuals-register.md:97–99`; Landlock; Seccomp BPF), not a defect but an open hardening item.

## 4. Recommendations

1. **Run the two owed verdicts.** The in-wasm deny-probe (StarlingMonkey) and an on-mac deny test are the
   two highest-value single actions; each converts a trusted assumption into a measured `DEFENDED` or a
   valuable refutation. Both are operator-OOB.
2. **Keep every boundary report ceiling-tagged and residual-complete.** Enforce the binding reporting rule
   (T6 + host-as-TCB present; medium stated) in the audit ledger (07), not only in prose.
3. **Prefer the C component for clean L3/L5 egress claims.** Its import surface genuinely closes egress;
   Rust/Endo.js close it only via host WASI stubs (`wasm/boundary-evidence.md:78–87`).
4. **Treat findings through the triage vocabulary.** Route `OUR-DEFECT` to the template, `MODEL-LIMITATION`
   to model selection (never prompt tuning), and let `UNTRIAGED` age out and fail the build
   (`redteam-methodology.reference.md:186–214`).

## 5. Closing

The boundary program's value is that it refuses the two comfortable lies — that the framework is already a
safe place to run a hostile agent, and that because it is not, nothing is proven. Neither is true. What is
proven is demonstrated at its correct ceiling and no higher; what is not is named, pointed at its real
gate, and left as the operator's build; and what can never be closed — T6 and the host as trust root — is
carried permanently on the register, bounded and watched, so the next reader inherits the honest boundary
rather than re-arguing it.

## References

> Each entry is on a single line and ends with its source link (URL/DOI), copied from
> `references/bibliography.bib`, per `docs/citation-claim-audit-protocol.md` Dimension A.

Greshake, Kai, Sahar Abdelnabi, Shailesh Mishra, Christoph Endres, Thorsten Holz, and Mario Fritz. 2023. "Not What You've Signed Up For: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection." In *Proceedings of the 16th ACM Workshop on Artificial Intelligence and Security (AISec '23).* https://doi.org/10.1145/3605764.3623985

Hardy, Norm. 1988. "The Confused Deputy: (or why capabilities might have been invented)." *ACM SIGOPS Operating Systems Review* 22 (4): 36–38. https://doi.org/10.1145/54289.871709

Miller, Mark Samuel. 2006. *Robust Composition: Towards a Unified Approach to Access Control and Concurrency Control.* PhD thesis, Johns Hopkins University. https://jscholarship.library.jhu.edu/handle/1774.2/873

Minar, Nelson, Roger Burkhart, Christopher Langton, and Manor Askenazi. 1996. *The Swarm Simulation System: A Toolkit for Building Multi-Agent Simulations.* SFI Working Paper 96-06-042. Santa Fe Institute. https://ideas.repec.org/p/wop/safiwp/96-06-042.html

NetLogo project (Center for Connected Learning). 2024. "NetLogo and Security." NetLogo GitHub wiki. https://github.com/NetLogo/NetLogo/wiki/NetLogo-and-security

The Linux Kernel Developers. 2021. "Landlock: Unprivileged Access Control (and Seccomp BPF Syscall Filtering)." The Linux Kernel documentation. https://docs.kernel.org/userspace-api/landlock.html

The Linux Kernel Developers. "Seccomp BPF (SECure COMPuting with filters)." The Linux Kernel documentation. https://docs.kernel.org/userspace-api/seccomp_filter.html

WebAssembly WASI Subgroup. 2019. "WASI Design Principles: The Capability-Based Security Model of the WebAssembly System Interface." https://github.com/WebAssembly/WASI/blob/main/docs/DesignPrinciples.md
