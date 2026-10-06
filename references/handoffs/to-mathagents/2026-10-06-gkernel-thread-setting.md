# Handoff → mathAgents: a thread or memory setting for G-KERNEL (2026-10-06)

**From:** baseAgent, for operator Jim. **To:** mathAgents maintainers.

**The problem.** baseAgent's `lean-gates` CI runs on GitHub-hosted runners for a private repository (about 7 GB of
RAM). Four runs failed partway through G-KERNEL with exit 143 and no error from the gate:
- `37371702943`, attempts 2 and 3;
- `37402291256`, attempts 1 and 2.

None was a cancellation or near the job timeout. The same gate passes locally in about 2.6 minutes. Memory
exhaustion during the build or the kernel replay is the likeliest cause. baseAgent is adding a 12 GB swap file in
its workflow as a workaround.

**What's missing.** `scripts/proof_integrity.py` calls `lake build`, `lake env leanchecker <mod>` and
`lake env lean <audit>` with no `-j`/`--threads`. On this Lean release, `lean --help` offers only `-j`, and no
environment variable was found to set it. A consumer therefore can't bound the gate's parallelism or memory.

**Requested.** An opt-in setting on `check_proof_integrity` (a flag or an environment variable, for example
`MATHAGENTS_LEAN_THREADS`) passed through as `-j` where Lean accepts it. Document its effect on time and memory.

**Done when:** the gate honours the setting, and a test shows the flag reaching the Lean invocations.
