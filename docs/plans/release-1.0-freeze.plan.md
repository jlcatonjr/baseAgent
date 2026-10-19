# baseAgent 1.0.0 freeze, and the next release (2026-10-14)

Jim's decisions (2026-10-14): freeze baseAgent as 1.0.0 (a major release: STABILITY.md's public names become a
semver promise); release only after Kevin's sign-off merges #123; maintain on release/1.0 (fixes only); main becomes
the next release's line, and the confinement integrations wait until agentteams completes its own upgrade wave.

A. 1.0.0 (prepared now, released after #123):
 1. Release PR (draft): version 1.0.0; CHANGELOG [1.0.0]; STABILITY.md as a semver commitment (what 1.0 promises,
    what stays private, the deprecation path for the 0.1 aliases D29); release procedure for 1.0 (from
    release-0.2.0.md); doc-only fixes found in the confinement survey (R2 "macOS unverified", wasm/README deny-probe).
    No framework refactors: identity.py split, lazy driver binding, the stale docstring stay for the next release.
 2. After #123 merges: rebase, full suite + conformance green, @security verdict, merge, build the wheel offline
    twice (reproducible), tag v1.0.0 (its own @security verdict), cut release/1.0, verify (conformance, oracle,
    scripted, installed identity).
 3. Experiment 1 stays pinned to v0.2.1; 1.0.0 changes nothing for T5-1.

B. Next release (planned now, built after agentteams' wave): docs/plans/next-release-confinement.plan.md.
 Gate: agentteams tags a release that completes its wave (write-policy P5 / per-agent grant interface; sealed channel
 measured on Linux; decision-log D1/D2 remediation; interop no-widening; readfs), and baseAgent syncs to it.
 Items: current launcher + escape tests and parity re-pin; surface decisions (Codex under the launcher with the role
 gate; readfs for goose; AGENTS.md); write-policy + runner pilot on Claude (mathAgents first); gate hook (#211);
 T5-5 basis (runner model, launcher for Goose-augmented agents, egress proxy on the deployed host); deferred
 clean-ups (identity.py split, lazy driver binding, stale docstring); port gateway clients; Wasm host forwarding.

C. mathAgents freeze (Jim, 2026-10-14): mathAgents also freezes, at v1.0.0, built on agentteams 1.0 final; D40
 (G-FID delegation) is deferred past the freeze. Its pending work is completed and released as a final
 version, which baseAgent 1.0 pins (today: v0.2.7, 05a7f37). baseAgent may not push to mathAgents (cross-repository
 rule): the pending list goes to mathAgents' own session as a handoff; that session finishes, releases and tags; then
 baseAgent moves its pin (under @security, CI lean-gates green) before tagging 1.0.0. Order: survey -> handoff ->
 mathAgents release -> baseAgent pin move -> #123 -> 1.0.0.

D. Order (revised 2026-10-14): agentteams completes its wave and tags 1.0 final -> mathAgents re-renders on it and
 tags v1.0.0 -> baseAgent syncs its agent infrastructure to agentteams 1.0 and moves its mathagents pin (PR, CI
 lean-gates green, @security) -> (independently) Kevin merges #123 -> baseAgent 1.0.0 (draft PR prepared) is tagged and release/1.0 cut.
 Collaboration: handoffs in references/handoffs/to-mathagents/2026-10-14-freeze-v1.0.0.md and
 references/handoffs/to-agentteams/2026-10-14-freeze-and-next-release.md, and cross-session messages to the
 mathAgents, agentteams and researchteam sessions. Each acts under its own governance with Jim's go-ahead there.

E. Revisions after @adversarial (2026-10-14):
 - Scope wording: package code unchanged from v0.2.1 apart from the version string; agent infrastructure and the
   proofs pin updated; a pre-tag diff check proves it. The next release is 1.1.0 (additive); the identity.py split and
   lazy driver binding keep public names or wait for 2.0.
 - Known issues in CHANGELOG [1.0.0]: the stale Goose launcher; Experiment 1 stays on v0.2.1 (a 1.0.0 wheel is refused
   by the T5-1 gate by design).
 - #123 and the mathAgents pin move are independent; both precede the tag.
 - Open for Jim: a fallback date for the agentteams wait (then tag on the current pins, or keep waiting); whether to
   pause baseAgent's agentteams autosync for the freeze (it causes the Codex drift); where Experiment 1 fixes land
   (a release/0.2 branch from v0.2.1); the per-surface #210 choice and the #212 decision-log migration for baseAgent's
   own sync (signed decisions); cutting agentteams 1.0; the Linux sealed-channel measurement (needs a Linux host).
 - Handoff to researchteam added (it runs mathAgents' Codex refresh).

F. Revision 2 (Jim, 2026-10-14, after agentteams confirmed its 1.0 gates have no date):
 - baseAgent 1.0.0 is tagged on the CURRENT pins (agentteams b821b3d, mathAgents v0.2.7) as soon as Kevin's #123
   merges (D48). Draft #133 holds it.
 - The agentteams 1.0 sync and the mathAgents v1.0.0 pin move to 1.1.0, with the confinement integrations. mathAgents
   still freezes at v1.0.0 on agentteams 1.0 (D45); agentteams 1.0 keeps both gates (M6 go; injection evaluation).
 - baseAgent's agentteams autosync is paused until that 1.1.0 sync (D49); release/0.2 is cut from v0.2.1 for
   Experiment 1 (D50).
 - 1.1.0 order: M6 -> agentteams v1.0.0 on release/1.0 -> mathAgents v1.0.0 -> baseAgent sync + pin + confinement
   integrations -> 1.1.0.

G. Revision 3 (Jim, 2026-10-16): D48 is superseded by D51. baseAgent joins the coordinated v1.0.0 under the shared
 release policy (docs/release-policy.md): Phase R pins agentteams v1.0.0-rc.10 (verified; peeled f0dcdc85) and
 mathAgents v1.0.0-rc.1; Phase T pins their v1.0.0. #210 orchestrator-only (D52); tags signed by Jim (D53). Draft #133
 is revised for 1.0.0rc1 then 1.0.0. Steps: tmp/by-week/2026-W42/v1.0.0-coordinated-phase-r.plan.md.

H. Close-out notes (2026-10-16): Phase R pins the then-current signed agentteams RC; with the Codex fixes and
 text-bound signed rows, that is rc.11 (rc.10 was the dry run). Jim's signed rows (#210, S-10 exemption D54, HALT row 9
 retraction D57) are signed after rc.11, inside Phase R. Pre-rc.11 configuration merged in #136 (D55, D56, D58); the
 Codex verify-key copy awaits Jim's own hash check (security log rows 296-299; revert #136 if it fails or is not done by
 2026-10-23). #133 is at 1.0.0rc1 (draft).

I. Follow-ups after v1.0.0 (Jim, 2026-10-19):
 - D68 / mathAgents #53: re-pin to mathAgents v1.0.1 when it ships the conditional M6 notes; re-sync, confirm the notes follow
   `mcp_grants`, and close D68 and @security's grant condition. Until then, any write-capable grant to the nine is a HALT.
 - Goose: fix the readfs launch path (recipes name `scripts/goose-readfs-mcp.py`; the server is at
   `.agentteams/bin/goose-readfs-mcp.py`) and pass an outside-workspace deny test before Goose is switched on.
 - CI hardening in 1.0.x, together with mathAgents (its 1.0.1 backlog item 6): pip takes no hashes in a constraints file,
   so lean-gates installs the build tools (setuptools, wheel, packaging) with `pip install --require-hashes -r` from a
   hash-pinned requirements file (the same content as `tmp/operator/build-requirements.txt`), then builds agentteams with
   `--no-build-isolation --no-deps`. A workflow change: its own @security row.
 - Codex: frozen for 1.0 (D63, D67); adopt the agentteams 1.0.x write_policy interop backport, then restore "codex" to the
   mathagents surfaces.
 - D64 tripwire: the pycparser 3.11 recheck is due 2026-10-23 (`docs/operator/recheck-s10-tripwires.sh`); @security closes it.
 - Kevin: once baseAgent's v1.0.0 tag exists, a repository-delivered note (as #145) tells him he can begin executions,
   with the four v1.0.0 tags and the T5-1 gate status.
 - The .gitignore `.env.*` / `*.env` lines below the fence go when the lock moves past researchteam v1.0.0's #85 block.
