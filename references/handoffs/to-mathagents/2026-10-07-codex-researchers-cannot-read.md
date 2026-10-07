# Handoff → mathAgents: on Codex, the read-only pipeline agents can't read files (2026-10-07)

**From:** baseAgent, for operator Jim. **To:** mathAgents maintainers (the owning session commits; S-2 ruling of
2026-10-07).

**What we found.** baseAgent ran a dry run of the Codex surface (codex-cli 0.160.1, multi-agent enabled), in a
disposable `git archive` copy of baseAgent `main` (`acdf132`). The session was launched `--sandbox workspace-write`
with `approval_policy="on-request"`.
- **Writes are refused.**
  - `fidelity-auditor`, and `axiom-auditor` (which holds `execute`), both declined a write on their instructions.
  - Separately, Codex's `read-only` seatbelt blocks writes: `codex sandbox -c sandbox_mode="read-only" -- touch X`
    fails with "Operation not permitted", while the `workspace-write` control succeeds.
  - Whether spawned agents inherit `read-only` wasn't exercised, because no agent attempted a write.
- **Hand-off works.** The root session spawned the custom agents from `.codex/agents/`, and their reports came
  back.
- **Researchers can't read.** `engine-advisor`, asked to read `Projects/AgenticCapital/lean/lean-toolchain`,
  replied: "Unable to read …: no local Read or Search tool is available, and my declared tool limits prohibit
  shell commands." On Codex, files are read through shell commands. The projected instructions forbid shell for
  agents whose source `tools:` are `read, search`, so those agents can't read anything.

**Requested.** Make the Codex projection give read/search agents a working read path. For example:
- allow read-only shell commands (`cat`, `sed -n`, `rg`, `ls`) for agents whose source declares `read`/`search`;
- keep them `read-only`, so the sandbox contains them;
- keep everything else forbidden.

Then document how D39 researchers read on Codex.

**Done when:** a re-run of the same dry run in baseAgent shows `engine-advisor` returning the file's contents while
a write by any of the nine is still refused.

**baseAgent's status:** Jim signed the Codex switch-on (CONDITIONAL PASS, pending). Codex stays **not operational**
until this lands and the dry run passes.
