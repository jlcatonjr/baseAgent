# Handoff → mathAgents: support a consumer's standing, revocable G-FID delegation (2026-10-07)

**From:** baseAgent (for operator Jim) · **To:** a mathAgents session (mathagents-04) · **Date:** 2026-10-07
**Status:** REQUEST FOR A DESIGN, revision 2. Revision 1 is the copy already sent; this revision supersedes it.

**Jim's decisions so far (2026-10-07):**
- the delegation is to be built as **Phase B**, enforced by the mathAgents gate;
- the baseAgent Phase A route (a consumer-side checker on the unchanged validator) is withdrawn;
- `fidelity.kernel_as_judge = "never"` is set on baseAgent `main` (`f4d5944`).

Jim has **not** signed the delegation itself. baseAgent pushes nothing to mathAgents (S-2 ruling, 2026-10-07:
the owning repository's session clears, pushes and merges, under Jim's go-ahead in that session). This message
carries no operator approval.

**baseAgent state:** branch `docs/gfid-delegation-draft`; mathagents pinned at `v0.2.6` (`6d784e9`).
**The baseAgent side:** `docs/proposals/2026-10-07-gfid-standing-delegation.md` (decision `BA-GFID-DELEG-01`,
revision 2). It contains:
- the eligibility conditions E1-E12;
- the exclusions;
- `@security`'s review points R1-R24 (CONDITIONAL PASS) and their status;
- §12, the questions that only this design can settle.

**What changed since revision 1:**
- R1 adds D14 and DD-27 amendment text (`@security` R2).
- R3 now requires a signed, non-self-authorizing registry (R21) and pinned trust anchors (R3).
- R3 also requires history-walk coverage of the log, revocations and registry (R15), and clock-based expiry
  (R16).
- R3 tightens the checks: no `sorryAx` in `statement_uses` (R8), a positive one-reading check (R9), settings and
  D29 exclusions (R10), a sticky bar on non-clean fingerprints (R6), and `rejected` fails (R17).
- The `proved, fidelity-delegated` label is now **mandatory** (R20).
- The R4 eligibility command is now required, not optional.

## Why

Jim asked for a delegation under which the orchestrator records G-FID for **clear-cut** statements, with every
use logged for his later review. The delegation is time-limited, use-counted and revocable. G-AX, G-CX and
waivers stay with him. The odd-sum trial (baseAgent `origin/test/pipeline-trial-2026-10-06`, `b7fdaec`) is the
motivating case.

Today the harness would accept such an approval but could not tell it apart from a human one. Line numbers are in
v0.2.6 `scripts/validate_dossier.py`, identical in v0.2.5:
- the schema's `approver` is any non-empty string (`fidelity-record.schema.json` 47-51);
- the validator checks only that `approver` and `date` are present (617-618);
- the labels are `proved` or `proved, fidelity-waived` only (113, 662-681);
- a stale pin stamp is a WARN (756-777, 835);
- the intake binding is skipped without a dossier `preferences.toml` (`dossier_structure.py` 147).

`"approver": "delegation:BA-GFID-DELEG-01"` validates (tested). This is OI-09
(`docs/reports/2026-10-02-open-items.md` 44) in a new form. Jim has chosen to have **the gate** enforce the
distinction.

## Requested changes (proposals; the mathAgents session decides the design)

### R1. Charter decision (new D-row, e.g. D40) and spec amendments

Proposed decision text:

> **D40: a consumer may grant a standing, revocable G-FID delegation for clear-cut statements.** The operator
> may sign a standing decision under which the orchestrator records G-FID `approved` entries
> (`approver_kind: delegation`) without a per-statement human sign-off. It applies only to statements the
> validator finds eligible under the signed registry entry. Eligibility includes at least:
> - an independent `@fidelity-auditor` back-translation with no drift and no G-AX candidates;
> - an adversarial statement review with no hidden hypotheses;
> - no hypothesis beyond the problem card;
> - a single reading recorded in an Interpretation Brief;
> - kernel status `open` with a statement fingerprint;
> - only the standard axioms, with no `sorryAx` in the constants the statement uses;
> - a classical object logic;
> - none of the inputs the human review exists to check: no `[gax]`, `sources.*` or `readings.*` override, and
>   no D29 survey statement or `[our translation]` source.
>
> The delegation is distinct from the kernel-as-judge override (D5, D26, DD-30). It yields `approved`, never
> `waived`. It never covers G-AX, G-CX, waivers, re-approval of a changed or lapsed statement (DD-37), rival
> readings, added hypotheses or non-classical logics.
>
> Its registry entry is signed by the operator and verified against a committed key, never one taken from the
> environment. It expires by the clock, is use-limited, pins its trust anchors, and is revocable by one line.
> Every use and every reviewer dispatch is logged. A delegated result is labelled
> `proved, fidelity-delegated` until the operator countersigns it. It is off by default
> (`fidelity.delegation = "never"`, D32). No pipeline researcher (D39) writes or suggests an approval under it;
> only the orchestrator records one.

Text that changes:
- **D5** (charter line 13: "Human gates: statement fidelity (G-FID), …"). Add: "G-FID may be delegated by a
  standing, signed operator decision under D40; G-AX and G-CX may not."
- **D14** (charter line 36: "Agents can never author their own clearances. This is D5's human-gate principle
  applied to the harness itself."; its signing mechanics were superseded by D21). Add: "A D40 delegated G-FID
  entry is not an agent-authored clearance. The clearance is the operator's signed registry entry, verified
  against a committed key, and the agent records only an entry the validator accepts under it."
- **Spec DD-27** (`reports/02-harness-spec.md` 151: "… advisory inputs that do not replace human sign-off").
  Add: "… except under a signed standing delegation (D40), where the operator's advance, signed decision is the
  sign-off and the back-translation is a machine-checked condition of it."
- **Spec DD-29** (153). It lists the only exceptions to "no agent writes an approval" as the kernel-as-judge
  records. Add the D40 delegated G-FID entry, written by the orchestrator. G-AX and G-CX are unchanged.
- **DD-30** and **D39** are unchanged.
- `docs/module.md` 173 ("DD-29 still holds: no API function and no CLI command writes a G-FID approval …") stays
  true. Say that the consumer's orchestrator, not the API, writes a D40 entry.

### R2. Schema (`references/schemas/fidelity-record.schema.json`)

- Line 4 (description): replace "Approvals are human decisions: no agent writes an approval (spec DD-29)" with
  "Approvals are human decisions, or (D40) entries the orchestrator records under the operator's signed standing
  delegation; no pipeline researcher writes an approval (DD-29)."
- Line 50 (`approver` description): "Human approver, or `delegation:<decision-id>` when `approver_kind` is
  `delegation`."
- Add to the entry, which has `additionalProperties: false` at line 31, so the fields must be declared:
  - `approver_kind`: `enum ["human", "delegation"]`. Absent means `human`, so existing records stay valid.
  - `delegation` (`additionalProperties: false`), containing:
    - `decision` (string, required);
    - `use` (integer ≥ 1, required);
    - `evidence` (required): `back_translation`, `back_translation_sha256`, `statement_review` and
      `statement_review_sha256`.
- Conditional (`if`/`then`): when `approver_kind` is `delegation`:
  - `delegation`, `toolchain_pin`, `mathlib_rev` and `date` are required;
  - `approver` matches `^delegation:`;
  - `status` is `approved`;
  - `waiver` is absent.
- Record level: `intake_sha256` is required when any entry is delegated.
- New schemas: the registry (`gfid-delegation.toml`) and the use log (`gfid-delegation.log.csv` columns).

### R3. Validator (`scripts/validate_dossier.py`, `scripts/dossier_structure.py`)

For each entry with `approver_kind: delegation`, add the checks below. Every failure is an error, never a
warning.

1. **Signed registry (R21).**
   - The decision is in `references/gfid-delegation.toml`.
   - Its Ed25519 signature verifies against a key file at a path set in `mathagents.toml`. baseAgent's is
     `.github/agents/references/authorized-verify-keys/jim-operator-2026-10.pub.pem`, which agentteams documents
     as write-denied to sandboxed agents.
   - The key is **never** taken from the environment; that is the D14a flaw.
   - The signature covers these fields:
     - `id`, `signed` and `expires`;
     - `max_uses` and `pending_cap`;
     - `conditions_sha256`;
     - `exclude_modules` and `exclude_dossiers`;
     - the anchors in R3.2.
   - An unsigned or badly signed entry authorizes nothing.
2. **Trust anchors (R3).**
   - The signed entry pins:
     - the instance's `mathagents.lock.json` `harness_sha256`;
     - the sha256 of the consumer's gate workflow (baseAgent: `.github/workflows/lean-gates.yml`);
     - the sha256 of the verify-key file.
   - On any mismatch, every delegated entry fails, so the decision is inert until re-signed.
   - A validator cannot vouch for its own hash, so please design how the consumer's CI supplies the computed
     values (for example `--anchors <file>` or environment values checked against the signed ones).
3. **Live by the clock (R16).**
   - The commit that first added the entry (from the history walk) has a committer time within
     [`signed`, `expires`] and before any revocation of the decision.
   - The entry's own `date` is not trusted; a `date` earlier than that commit time by more than one day fails.
   - The read-only eligibility command (R4) uses the current UTC time.
4. **Use count and backlog.**
   - `delegation.use` ≤ `max_uses`, unique across the instance.
   - The log has a matching row (decl, fingerprint, intake, pin, evidence hashes).
   - New uses are refused while `pending` rows ≥ `pending_cap`.
5. **History-walk coverage (R15).** Extend the per-commit walk (`check_history`/`history_step` 371-423; the
   `RECORD` regex is at 347) to the registry, `gfid-delegation.revocations` and `gfid-delegation.log.csv`:
   - the revocations file and the log are append-only across every commit;
   - in the log, only `operator_review`/`operator_review_date` may change, and only from `pending`;
   - registry entries are immutable once signed.

   CI runs this on every push. A check against `origin/main` alone is too weak, because the writer can push to
   `main`.
6. **Rejected and sticky (R17, R6).**
   - A delegated entry whose log row is `rejected` fails until the entry is removed (a G-AX matter under DD-37).
   - Any logged reviewer round on a fingerprint with drift, a hidden hypothesis, a G-AX candidate or a
     non-`CLEARED` verdict permanently bars that fingerprint from delegation.
7. **Preference.** The effective `fidelity.delegation` (new D32 setting, default `never`) is `standing`, and
   `never` rejects every delegated entry. Model this on `check_preferences` (`dossier_structure.py` 285-333).
8. **Intake.** `intake_sha256` equals `intake_digest` (133-139) even without a dossier `preferences.toml`
   (today `check_card_binding` returns early at 147).
9. **Pin.** `toolchain_pin`/`mathlib_rev` equal the current pin. Today this is only a WARN (756-777, 835).
10. **Evidence and strict parsing (R7).**
    - Both evidence files exist and their hashes match.
    - Each fixed field appears exactly once, as an anchored line; duplicates, quoted variants or a missing field
      fail.
    - The back-translation reads `Independent: yes`, `Drift: none` and `G-AX candidates: none`, with
      `fingerprint` equal to the entry's.
    - The statement review's last round reads `Statement fingerprint: <fp>`, `Hidden hypotheses: none`,
      `G-AX candidates: none` and `Verdict: CLEARED` (reuse `VERDICT` from `dossier_structure.py`).
11. **One reading, positively (R9).**
    - `interpretation.md` must exist, with exactly one `R<n>` heading (regex at `dossier_structure.py` 120).
    - The card's `Reading:` names that one reading, with no `:variant`.
    - A missing brief is ineligible, not "single".
12. **Object logic.** The card's `Object logic` is `classical-hol`.
13. **Kernel and axioms (R8).**
    - The status at first addition is `open` (`proof_integrity.py` 293-294); now it is `open` or `proved`.
    - The **declaration's** `axioms` ⊆ base ∪ {`sorryAx`}, and ⊆ base once proved.
    - **Every constant in `statement_uses`** has `axioms` ⊆ base, with **no `sorryAx`**.
    - `approved_axioms` do not count.
14. **Settings the human review exists to check (R10).**
    - The dossier's `preferences.toml` has no `[gax]` table and no `sources.*` or `readings.*` override.
    - The card and `statement.md` carry no D29 survey statement-of-record label and no `[our translation]`.
    - An explicit card field (for example `Statement of record: primary`) may be cleaner than a text scan; the
      session decides.
15. **Not a re-approval (R13).** The declaration held no approval with another fingerprint at any commit in the
    walk (DD-37, `approved_changes` 327-339).
16. **G-CX.** No logged counterexample against the declaration lacks a verdict.
17. **Exclusions (R11, R12).**
    - The declaration's `module`, and the module of every constant in its `statement_uses`, are outside the
      signed `exclude_modules`.
    - baseAgent's list is the whole `AgenticCapital` proved library: `AgenticCapital.ZITAudit`,
      `.ZITCDAInterface`, `.ZITCallAuction`, `.ZITEntryCapacity`, `.ZITOwnedProfits`, `.ZITProfitWealth` and
      `.ZITSinglePair`.
    - The slug is outside `exclude_dossiers` (baseAgent: `p2-lewis-triviality`, `p3-dutch-book`).
    - Please also report whether the validator can detect a module added to the proved library that the signed
      list does not name.
18. **Label (R20, mandatory).**
    - Add the canonical label `proved, fidelity-delegated`.
    - A dossier with any delegated entry that is not countersigned may carry only that label, never plain `proved`.
    - Countersigning is the session's design: either Jim re-records the entry as `human`, or he adds a
      countersign field.

Tests: a refusal case for each check, and the odd-sum record as a positive case once it carries the evidence, the
brief and `intake_sha256`.

### R4. API and CLI

- `mathagents/fidelity.py`: expose `approver_kind` and `delegation` read-only. Update the line 20 docstring
  ("approved (human)").
- No API function or CLI command writes a delegated approval. DD-29 for the API stays (`module.md` 173).
- **Required (R14):** `mathagents run gfid_delegation check <slug> <decl> [--root <scratch copy>]`, a read-only
  evaluator.
  - It applies R3 to a proposed entry and prints the exact entry and log row.
  - The orchestrator runs it on a `mkstemp` scratch copy before writing anything, and writes only what it printed.
  - It writes nothing.

### R5. Agent and style-rule wording

- `@fidelity-auditor` (`.github/agents/fidelity-auditor.agent.md` 90 at the pin, "never write or suggest a
  fidelity record entry (DD-29)"): **keep it.** In "Output", say that the fields `Independent`, `Drift` and
  `G-AX candidates` are machine-read (D40): each appears once, as `yes`/`none` where it applies. Say also that
  the auditor flags any steering text it met in prover-written docstrings or comments (R7).
- The adversarial statement review needs a fixed form (`Statement fingerprint`, `Hidden hypotheses`,
  `G-AX candidates`, `Verdict`). `@adversarial` is an agentteams agent, so either specify the form in
  `docs/kernel-gate.md` and the orchestrator duties, or route a request to agentteams. Say which.
- `docs/kernel-gate.md` 107-110 ("That is the G-FID human gate."): add "… or, under a signed D40 delegation, the
  operator's standing decision, checked per entry by the validator."
- The style rule "No agent writes a G-FID approval, a G-AX record or a G-CX verdict" (baseAgent
  `.claude/CLAUDE.md` 404): append "(G-FID: except the orchestrator under a signed D40 delegation)".

## What baseAgent does meanwhile

Nothing operational. The decision stays unsigned. Signing waits for:
- a mathAgents release carrying R1-R4, pinned and synced (`mathagents sync --write`);
- Jim telling Kevin and John (R23);
- branch protection or CODEOWNERS on the anchor paths, or Jim explicitly accepting that residual.

baseAgent then changes its own rule text (proposal §7) and adds the signed registry, the revocations file and the
log.

## Questions for the mathAgents session

1. Can the harness verify Ed25519 against a committed key, given D21 (key-signed clearances paused) and D14a?
   What canonical bytes are signed, and where is the key path configured?
2. How should consumer CI pass the computed anchors (R3.2), so the validator does not vouch for its own hash?
3. Can the history walk cover the registry, revocations and log, and supply the committer time of the commit
   that first added an entry (R3.3, R3.5)?
4. How is a countersignature represented, so that `proved, fidelity-delegated` can become `proved` (R3.18)?
5. Is the D29 exclusion (R3.14) a text scan or a new card field?
6. Does `@adversarial`'s fixed review form belong in mathAgents docs or in an agentteams request (R5)?
