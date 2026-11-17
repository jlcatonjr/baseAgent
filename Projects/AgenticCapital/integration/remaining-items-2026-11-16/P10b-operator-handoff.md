# P10b: operator handoff — sign and run the roster adoption of the six read-only bespoke agents

*2026-11-17 · branch `gov/p10b-roster-adoption` · plan `P10-governance-promotion-and-roster.md` §3b (steps b2–b5) ·
@security P10 CONDITIONAL PASS, `references/security-decisions.log.csv` row `2026-11-16T21:40:03Z`, conditions 4–7 ·
Jim's choices: P10-Q2 (b), P10-Q3 (b), P10-Q4 `jim-operator-2026-10`*

Nothing has been signed or adopted. This note says what Jim signs, what must happen first, and what the run changes.

## 1. What Jim signs

One operator Ed25519 decision row, appended to `.github/agents/references/security-decisions.log.csv` (in a scratch
copy, then carried back), minted by `agentteams --sign-decision` from the tracked spec
`references/decision-specs/2026-11-17/adopt-orphans-merge-p10b.json` (sha256
`c0d8ab06fee7e8f69aa3b5bad851386d9d59e5bed2f5a9c84bd0904198dc9c5d`; the script sets only `date` to the signing day).

| field | value |
|---|---|
| `action_reviewed` = `scope` | `adopt-orphans-merge` |
| `verdict` | `PASS` |
| `effect_grants` | `agents:abm-methodology-expert;agents:agent-computation-expert;agents:d3-expert;agents:data-exploration-expert;agents:harness-architect;agents:ux-designer` |
| `effect_targets`, `effect_relaxes` | empty |
| destructive / cross-repo / bulk | False / False / False |
| `derives_from` | `security-review-roster-adoption-p10b` (the b3 row, §3) |
| `key_id`, `sig_scheme` | `jim-operator-2026-10`, `ed25519` |
| `conditions`, `evidence` | bound by `text_digest`; they name both surfaces (below) |

agentteams prints exactly this before asking `[y/N]`. Type `y` only if the grants are the six `agents:<slug>`, write
targets and relaxes are empty, the three flags are False, and `derives_from` and `key_id` are as above.

**Every surface (condition 4).** The Claude orchestrator has no `agents:` list, so agentteams applies no gate there.
The one signed decision names both surfaces in its signed conditions, and the script runs the Claude adoption only
after that decision has been consumed on Copilot and its receipt matches. @security should confirm this reading of
condition 4 when it logs the b3 row; agentteams has no way to consume a decision for a routing-only surface.

## 2. The command

From any directory, in Jim's own terminal (it refuses agent sessions):

```bash
CHECK_ONLY=1 /bin/bash -p "$HOME/githubrepositories/baseAgent/tmp/operator/sign-p10b-roster-adoption.sh"
ASSUME_YES=1 /bin/bash -p "$HOME/githubrepositories/baseAgent/tmp/operator/sign-p10b-roster-adoption.sh"
```

- **Script:** `tmp/operator/sign-p10b-roster-adoption.sh` in the shared checkout (gitignored), sha256
  `9a0cd8ec3f1d48d941d9e282b0e29dcfe91b212796255a377673023257c3ff10`. Check it with `shasum -a 256` before running.
- `CHECK_ONLY=1` runs every check, both dry runs and the signing display (answered `n`), then stops: nothing is
  signed. `ASSUME_YES=1` answers the script's two own prompts (run the adoption; copy four files back) and logs them
  to `tmp/operator/assume-yes.log`. **agentteams' own signing `[y/N]` is never auto-answered**; it reads `/dev/tty`.
- The script makes no commit and no push.

**What the script does, fail-closed:**
1. **Worktree checks.** It checks the branch and that the tree is clean. Commit `22f30b42` must be an ancestor, and
   21 input files must match their sha256 pins: the six Copilot copies, the six Claude sources, both orchestrators,
   the receipt, the verify key, the spec, the lock and the three toolchain scripts. The team log must be append-only
   since `22f30b42`, and the P10 @security row must be present.
2. **Toolchain (condition 7).** It builds the bootstrap venv with `scripts/bootstrap_toolchain.sh` (agentteams v1.1.4
   `b82d78e7`, `--strict` against `toolchain.lock`) at `~/.local/share/baseagent-operator/p10b-toolchain-b82d78e74382`,
   outside every git work tree. A venv inside the repository is refused by agentteams' signer-location check (criterion
   (a)), and the script does not use `--allow-checkout-signing`. It then runs `scripts/lib/agentteams_provenance.py`,
   which must exit 0.
3. **Dry runs in a git-less scratch copy of HEAD** (condition 5). It runs `--adopt-only <six> --dry-run --json` on
   Copilot and on Claude. Each must show exactly the six slugs, `tools:` read-only, and routing rows +6/−0. Copilot must
   also reach the `adopt-orphans-merge` gate ("not cleared: no unconsumed decision"). Two pre-checks follow: the b3
   parent row must be present, and every team-log row must end in CRLF.
4. **Signing.** It checks that the key file is the private half of the committed `jim-operator-2026-10.pub.pem` (only
   hashes are printed), then runs `--sign-decision` (interactive). Afterwards the header must be unchanged, the
   existing bytes untouched, and exactly one row added. The Copilot dry run must now say `cleared` with key
   `jim-operator-2026-10`.
5. **Adoption.** It runs the gated Copilot adoption, which consumes the decision and writes the receipt. The receipt's
   `signature_prefix` must equal the signed row's. Then it runs the Claude routing adoption, and a second Copilot run
   must be a no-op.
6. **Verify and carry back.** The scratch copy may differ from HEAD in exactly four files. The added lines must sit
   only in the `agents:` list and the `routing_table_rows` fence. It copies those four files into the worktree and
   checks `git diff --numstat`.

## 3. Before Jim runs it (blockers)

1. **The b3 @security row (plan step b3).** @security reviews §5's dry runs and logs a CONDITIONAL PASS:
   - in `references/security-decisions.log.csv`;
   - **and** as a team-log row with `action_reviewed` = `security-review-roster-adoption-p10b`.

   The gate resolves `derives_from` only within the team log, and the 10-07 precedent row 3 has the same shape.
   - The team-log row needs **23 fields and a CRLF ending**, like every row in that file. A row with only an LF ending
     is rewritten by the signer, and the script then stops ("the signer changed existing log bytes"); that was
     reproduced in the rehearsal.
   - Template:
     `<UTC ts>,security,security-review-roster-adoption-p10b,CONDITIONAL PASS,<conditions; see references/security-decisions.log.csv at <ts>>,pending,2026-11-17,,,security,,,,,,,,,,,,,`
     followed by `\r\n`.
   - Commit it to this branch. The script's pins allow appended rows.
2. **Condition 7, the 10-07 minter bugs, checked against agentteams v1.1.4.** A @security ruling is needed:
   - **Log header: fixed.** The signer appends without rewriting the header, and agentteams' reader accepts the minted
     row (rehearsal, §5).
   - **Lineage: NOT fixed in the minter.** v1.1.4 signed a row whose `derives_from` named no recorded row (rehearsal,
     throwaway key). The gate refused it fail-closed: "lineage reference … names no recorded decision row".
     - Compensation in the script: the parent-row pre-check before signing, and a post-signing dry run that must say
       `cleared`.
     - @security must rule whether this satisfies condition 7. If it doesn't, stop and hand the fix to agentteams (via
       researchteam, per the cross-repository rule).
   - **`prev_digest`: fixed in code, but it doesn't apply here.** The minter fills `prev_digest` only in a chained log.
     This team log has no `prev_digest` column: the 10-07 run dropped it, and `--verify-integrity` reports "chain:
     none". So the new row is unchained, as rows 2 and 4 are. `--migrate-decision-log` never adds the column.
3. **Toolchain skew (FYI).** The shared `.venv` has agentteams 1.1.0, and the root-owned `/opt/agentteams-signing`
   install has 1.0.0rc12, which predates `--adopt-only`. The script uses neither.

## 4. What changes

**Already committed** on this branch (`22f30b42`, prep, not adoption):
- `.github/agents/{abm-methodology-expert,agent-computation-expert,d3-expert,data-exploration-expert,harness-architect,ux-designer}.agent.md`
  (new). They were generated by `agentteams --interop-from <the six Claude files> --interop-source-framework claude
  --framework copilot-vscode` (v1.1.4).
  - Front matter from interop: `tools: ['read', 'search']` exactly, `user-invocable: false`, and the Copilot default
    model.
  - Body: interop dropped each `## Handoffs` section, and harness-architect's "Read-only." line. So the body is the
    Claude source **verbatim** (diff of the body against `.claude/agents/<slug>.md`: 0 removed lines, in all six).
  - Each body ends with an appended "Binding on this surface" block (read-only; D9; the Experiment 1 exposure rule).
    That is condition 6: before it, D9 appeared only in harness-architect, and the exposure rule only in the other five.
- `references/decision-specs/2026-11-17/adopt-orphans-merge-p10b.json` (the spec).

**What the script changes** (git numstat, not committed):

| file | +/− | what |
|---|---|---|
| `.github/agents/orchestrator.agent.md` | +12/−0 | six `agents:` entries (append-only) and six adopted routing rows inside the fence |
| `.claude/agents/orchestrator.md` | +6/−0 | six adopted routing rows inside the fence |
| `.github/agents/references/security-decisions.log.csv` | +1/−0 | the signed decision, `consumed=yes` |
| `.github/agents/references/adopt-orphans-merge.log.csv` | +1/−0 | the gate receipt (six slugs, key, signature prefix) |

**After the script (plan step b5 and closing block C1–C8, by @orchestrator):**
- Commit the four files.
- `mathagents doctor` must PASS, with DD-30 untouched.
- Update `.claude/CLAUDE.md` Project-Specific Rules to say "adopted", with the date and the receipt. Then run
  `scripts/sync_project_rules.py --write` and `--refresh-index`.
- The six bodies still say "not in the @orchestrator roster". Edit the Claude sources, then regenerate the copies.
  Stale text is not a grant.
- Open a PR to `dev/main`.

## 5. Evidence: dry runs and rehearsal (no key)

**Pre-signing dry runs.** They ran in a git-less copy of this branch plus the copies, with agentteams v1.1.4 from a
bootstrap venv built outside every work tree. `agentteams_provenance.py`: "VCS install … @ b82d78e74382; matches
toolchain.lock", exit 0.

```
copilot-vscode: slugs = the six; agents_list true; agents_to_add = the six;
  adopt_orphans_merge: action adopt-orphans-merge, status "not cleared",
  reason "no unconsumed 'adopt-orphans-merge' decision in references/security-decisions.log.csv";
  routing_rows added 6, removed 0; every tools: "tools: ['read', 'search']", wider_than_read_only false
claude: slugs = the six; agents_list false; adopt_orphans_merge null (routing-only, no gate);
  routing_rows added 6, removed 0; every tools: "tools: Read, Grep, Glob", wider_than_read_only false
```

**Full rehearsal.** A test copy of the script ran against a scratch clone with a throwaway key `rehearsal-p10b` (its
public key registered only in the clone, and the private key deleted afterwards). It used the same steps, with
signing confirmed by `--confirm-review-sha256` because the agent shell has no terminal. Results:
- The decision was signed, and the dry run said `cleared`.
- The gated Copilot run added exactly the six to `agents:` and the six rows, and the decision was consumed. The
  receipt's `signature_prefix` matched the signed row's.
- The Claude run added six rows, and a second Copilot run was "already current".
- Clone numstat: 12/0, 6/0, 1/0, 1/0, with nothing else changed.

The S-10 toolchain-group `::error` that agentteams prints in a git-less copy ("repo:<no GitHub origin>") is advisory
there and does not change the exit code.
