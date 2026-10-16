# baseAgent 1.1.0: confinement integrations (plan, 2026-10-16)

Scope (D46, carried by D51): the agentteams confinement features that baseAgent 1.0 does not take. Built on agentteams
1.x once the coordinated v1.0.0 is cut; each item gets its own @security verdict, and tests that prove the OS
boundary on target (Linux bwrap and macOS Seatbelt) before any confinement claim.

1. **The current launcher for Goose-augmented agents.** `serve/deploy/confine-run.sh` is agentteams' 2026-09-01
   emission (75ec59be); agentteams' current one adds a default-deny guest environment, a signing-key mask and
   control-plane protection. Point `augment/backends/goose_adapter.py` at the agentteams-emitted `sandbox/confine-run.sh`
   (or replace the serve copy byte for byte), re-pin `tests/test_confine_run_parity.py` to the agentteams emission, and
   re-run the deny tests on Linux (Lima) and macOS (`sandbox/mac-escape-tests.sh`, agentteams' fixed version).
   Closes the 1.0 known issue.
2. **The Codex hook (D59).** Compare `scripts/codex_confine_hook.py` with agentteams' Codex gate and launcher (role gate,
   protected CODEX_HOME); move ours to CODEX_HOME/hooks.json or retire it.
3. **Write policy and runner on Claude** (agentteams `--serve-requests`, the sealed status channel, `agentteams_runner`
   MCP with staged writes), piloted on the mathAgents pipeline first; Linux needs agentteams' bwrap measurement of the
   sealed channel.
4. **readfs for goose** (`agentteams_readfs`, hash-pinned), which lifts the goose `exclusive` requirement for readers;
   then the goose surface's remaining blockers (orchestrator `sub_recipes`, D39 duties, launcher wrapper, deny test).
5. **The gate hook's outbound-send gating** (agentteams #211) in baseAgent's constitutional gate drop-in.
6. **T5-5 basis** (confinement where agents gain tools): the runner model, the current launcher for Goose-augmented
   agents, and the egress proxy on the deployed host (the netns wiring is not in either repository yet).
7. **Deferred clean-ups**, keeping public names (semver): the stale `identity.py` docstring, splitting `identity.py`,
   binding the driver lazily in `llm_runner` and `calllog`; gateway clients in the other languages; Wasm host
   forwarding to the gateway.
Open problems on both sides (not promised for 1.1): seccomp and Landlock; macOS memory caps and syscall filtering;
per-agent confinement inside one Wasm guest.
