# Handoff → mathAgents: G-KERNEL on GitHub-hosted runners: disk, and an optional thread setting (2026-10-06)

**From:** baseAgent, for operator Jim. **To:** mathAgents maintainers.

**What happened.** baseAgent's `lean-gates` CI runs on GitHub-hosted runners for a private repository. Four runs
failed partway through G-KERNEL with exit 143 and no error from the gate:
- `37371702943`, attempts 2 and 3;
- `37402291256`, attempts 1 and 2.

None was a cancellation or a timeout. The same gate passes locally in about 2.6 minutes.

**The cause was disk, not memory.** The diagnosis run logged `df` before G-KERNEL:
- **The root disk was 97% full, with 2.5 GB free,** after `lake exe cache get` fetched Mathlib (about 7.5 GB).
  The build and the replay then ran out of space. On this image `/mnt` shares that disk: a 12 GB swap file there
  filled it at once ("No space left on device").
- **baseAgent's fix** (`lean-gates.yml`, PR #24) removes unused preinstalled toolchains (dotnet, android, ghc,
  CodeQL, boost). That frees about 19 GB (22 GB free), and then a 6 GB swap file is added.
- **Result:** G-KERNEL PASS, 661 declarations in about 16 minutes, and every later gate passed (run
  `37476249962`).

**Requested:**
1. **Document the disk budget.** Say that the gates need well over 10 GB free after the Mathlib cache, and give
   the step above, in `docs/module.md` or the CI guidance for consumers. If mathAgents' own `gates.yml` runs on the
   same image, check its headroom too.
2. **Optional:** a thread setting on `check_proof_integrity` (a flag or `MATHAGENTS_LEAN_THREADS`), passed as `-j`
   where Lean accepts it. The gate calls `lake build`, `lake env leanchecker` and `lake env lean` without `-j`, and
   this Lean release exposes no environment variable for it. Not needed for this failure; useful on small runners.
