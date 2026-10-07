# Proposal: a standing, revocable delegation of G-FID approval for clear-cut statements

**Status:** DRAFT FOR REVIEW, revision 2 (2026-10-07). Not in effect. Nothing here changes a gate, an agent or a
rule until Jim signs (section 11) **and** the mathAgents Phase B support it depends on is released, pinned and
synced. Until then, the rule is unchanged: **no agent writes a G-FID approval** (`.claude/CLAUDE.md`,
mathAgents block).
**Decision id (proposed):** `BA-GFID-DELEG-01`
**Requested by:** Jim, 2026-10-07 ("Draft it for review"). Plan: `tmp/by-week/2026-W41/operator-decisions-2026-10-07.plan.md`,
step 2. **Scope:** the mathAgents instance `Projects/AgenticCapital` in baseAgent only.
**Pins read:** mathAgents `v0.2.6` (`6d784e9`, the `proofs` pin in `pyproject.toml`). `validate_dossier.py` and
`dossier_structure.py` are byte-identical at v0.2.5 (the version installed on this machine) and v0.2.6, so the line
numbers below hold for both. Lean `v4.34.1`, Mathlib `d13f23b`.
**Companion:** the mathAgents-side request, `references/handoffs/to-mathagents/2026-10-07-gfid-delegation-request.md`.
mathagents-04 has it. Under the S-2 ruling (2026-10-07), baseAgent never pushes to mathAgents.

**Revision 2 changes, after `@security`'s CONDITIONAL PASS** (Open review points):
- **Phase B only.** Phase A (a baseAgent-side checker on the unchanged validator) is dropped (R19).
- R22 is done on `main` (`f4d5944`).
- Revised for R2, R3, R8, R9, R10, R15, R16, R20 and R21.
- R23 stays with Jim.

---

## 1. What the delegation does

Under `BA-GFID-DELEG-01`, `@orchestrator` may write a G-FID `approved` entry to a dossier's `fidelity.json`
on Jim's behalf. In Claude Code the orchestrator is the top-level session; under D39 it is the only writer. It may
do so only for a **clear-cut statement**: one that meets every condition in section 2.

Whether a statement qualifies is decided by **the mathAgents dossier validator itself**, extended in Phase B
(section 8). The gate checks every delegated entry, on every run and in CI. It is not decided by a script
baseAgent wrote, and not by the orchestrator's judgement.

Each approval is logged for Jim's later review (section 4). Jim may revoke the delegation at any time, and it
lapses by itself (section 5).

It does **not** touch G-AX, G-CX, waivers or the kernel-as-judge override. DD-30 stays disabled, and since
`f4d5944` the instance preference `fidelity.kernel_as_judge = "never"` makes the validator reject any waiver
record. A delegated approval is a standing approval given in advance by Jim, for a class of statements he
defined. The record says `status: approved` with `approver_kind: delegation`, never `waived`.

## 2. Eligibility: ALL conditions required

"Mechanical" means the Phase B validator decides it from files on disk. "Evidence" means an agent's report is
the input. The validator checks that the report exists, matches the fingerprint and has the required fields,
but cannot check that it is right (R5, residual risk).

| # | Condition | How it is checked |
|---|---|---|
| E1 | **Independent back-translation, no drift.** `@fidelity-auditor` is dispatched with the slug and declaration names only: no handoff prose, no `statement.md`, no problem card in the prompt. It finds no drift. | Evidence + mechanical. The orchestrator writes the returned report verbatim to `reports/dossiers/<slug>/back-translation.md`. Its fixed output fields (`fidelity-auditor.agent.md`, "Output") must read `Independent: yes`, `Drift: none` and `G-AX candidates: none`, with `fingerprint:` equal to the kernel report's. The dispatch prompt is saved and hashed into the use log, so Jim can see it carried names only. |
| E2 | **`@adversarial` finds no hidden hypotheses and no G-AX candidates.** It reviews the Lean statement against the problem card for hidden or added hypotheses, vacuity, degenerate cases and coercions. | Evidence + mechanical. Written verbatim to `reports/dossiers/<slug>/statement-review.md`. The last round must read `Statement fingerprint: <fp>` (equal to the kernel report's), `Hidden hypotheses: none`, `G-AX candidates: none` and `Verdict: CLEARED`. |
| E3 | **No hypothesis beyond the problem card.** | Evidence (E1 `Drift: none`; E2). Mechanical: no `gax.json` record for the declaration. The declaration held no approval with another fingerprint at any commit in the validator's history walk (`check_history`/`history_step`, `validate_dossier.py` 371-423), not just in the current file. Otherwise it is a changed approved statement, which is G-AX under DD-37 (`approved_changes`, 327-339). |
| E4 | **One reading, recorded positively (R9).** An absent Interpretation Brief does not count. | Mechanical. The dossier **must** have an `interpretation.md` (from `@interpretation-advisor`) with exactly one `R<n>` heading (regex at `dossier_structure.py` 120). The card's `Reading:` must name exactly that reading, with no `:variant` suffix (`check_card`, 118-127, already enforces the match). |
| E5 | **Kernel status `open`, with a `statement_fingerprint`.** | Mechanical. In a fresh G-KERNEL report (`verdict` PASS, `source_sha256` current, `lean_version` matching `toolchain_pin`), the declaration is `status: "open"`. `proof_integrity.py` 293-294 gives that status only to a WIP declaration whose single extra axiom is `sorryAx`. It has a numeric `statement_fingerprint`. |
| E6 | **Axioms: the standard three only (R8).** | Mechanical. The **declaration's own** `axioms` ⊆ {`propext`, `Classical.choice`, `Quot.sound`} ∪ {`sorryAx`}. `sorryAx` is allowed only there, for the unproved stub. **Every constant in `statement_uses`** must have `axioms` ⊆ the standard three, with no `sorryAx`: a `sorry` inside a definition the statement uses leaves the statement's meaning unfixed. `approved_axioms` in `references/axiom-allowlist.json` play no part. Once proved, a delegated result's `axioms` ⊆ the standard three. Anything more is G-AX, which goes to Jim. |
| E7 | **Object logic `classical-hol`.** | Mechanical. The card's `Object logic:` is `classical-hol`, and it agrees with `preferences.toml` (`dossier_structure.py` 106-111, `check_card_vs_preferences` 163-177). |
| E8 | **Bound to the intake.** The record carries `intake_sha256` equal to `intake_digest` (`dossier_structure.py` 133-139). | Mechanical. Phase B enforces it for delegated entries even without a dossier `preferences.toml` (today `check_card_binding` returns early at 147). |
| E9 | **Pin stamps current.** `toolchain_pin` and `mathlib_rev` equal the instance pin. | Mechanical. An error for delegated entries, not today's WARN (`validate_dossier.py` 63-65, 756-777, 835). A delegated approval never survives a bump. |
| E10 | **No input the human review exists to check (R10).** D32 says `sources.*`, `readings.selection` and `gax.*` are advisory settings checked *at the human G-FID review*. A delegation removes that review, so it must not apply where they matter. | Mechanical. The dossier's `preferences.toml`, if any, has **no** `[gax]` table and **no** `sources.*` or `readings.*` override. Neither the problem card nor `statement.md` carries a D29 marker: a survey statement-of-record label ("per <survey>", "statement of record") or `[our translation]`. The source must be an openly available primary text quoted on the card. |
| E11 | **Not excluded.** None of section 3 applies, including the signed exclusion lists. | Mechanical. |
| E12 | **Within limits and live.** The decision is registered and its signature verifies (R21). It is not revoked, not expired by the clock, within its use count and under the backlog cap. Its trust anchors are unchanged (R3). | Mechanical (sections 5, 6). |

If any condition fails or cannot be evaluated, the entry is invalid. The orchestrator must not write it, and if
one is written anyway the validator fails. The statement goes to Jim at the normal G-FID gate.

**Write order (R14):** the orchestrator first runs the Phase B read-only eligibility command
(`mathagents run gfid_delegation check <slug> <decl>`, requested upstream) against a scratch copy of the dossier
made with `mkstemp`. Only on exit 0 does it write the entry the command printed, verbatim, and then re-run the full
validator before committing. On any failure it reverts the working-tree change before commit.

## 3. Exclusions: these always go to Jim

- **G-AX:** any axiom or allowlist approval; any change to a statement that held an approval (DD-37); any
  `gax.json` record. Never delegated.
- **G-CX:** any counterexample verdict. Never delegated. A declaration with a logged counterexample that has no
  verdict is ineligible.
- **Waivers:** any kernel-as-judge waiver. DD-30 stays disabled, and the instance preference is `never`
  (`f4d5944`).
- **Any rival reading** (E4), **any added hypothesis** (E1-E3), **any non-classical object logic** (E7), and **any
  survey, translated or settings-dependent statement** (E10).
- **The proved library, which includes Kevin's and John's results (R12; this draft folds it into the signed
  exclusion list).** The signed registry entry (section 6) lists excluded modules explicitly: every module of the
  `AgenticCapital` library, today `AgenticCapital.ZITAudit`, `.ZITCDAInterface`, `.ZITCallAuction`,
  `.ZITEntryCapacity`, `.ZITOwnedProfits`, `.ZITProfitWealth` and `.ZITSinglePair`
  (`lean/AgenticCapital/*.lean`). The validator refuses a declaration in one of them, and a statement whose
  `statement_uses` reaches a constant defined in one. A new module in the proved library is not covered until
  Jim re-signs, so the CI check fails when the library's module set differs from the signed list. Matching by
  namespace would not work: every new dossier lives under `ZIT.*` (`mathagents.toml` `namespace = "ZIT"`). A
  named exception from Kevin is a separate signed decision.
- **The pilots (R11; folded in):** `p2-lewis-triviality` and `p3-dutch-book` (D31: "the operator reviews every
  statement"). They are listed in the signed registry entry's `exclude_dossiers`.
- **Re-approval after a lapse** (fingerprint, intake or pin change): Jim only.
- **External use:** until Jim countersigns, a delegated result carries the mandatory label
  `proved, fidelity-delegated` (R20), never plain `proved`. It is not presented outside the repository as Jim's
  sign-off.

## 4. How the record shows it, and how each use is logged

### 4.1 The fidelity entry (Phase B form; the exact field names are mathAgents' to settle)

Illustrative only, using the odd-sum values. A real entry is dated on or after the signature, and the validator
does not trust the date (R16).

```json
{
  "decl": "ZIT.OddSum.sum_first_odds",
  "statement_fingerprint": "1060318762",
  "status": "approved",
  "approver_kind": "delegation",
  "approver": "delegation:BA-GFID-DELEG-01",
  "date": "2026-10-08",
  "delegation": {
    "decision": "BA-GFID-DELEG-01",
    "use": 1,
    "evidence": {
      "back_translation": "reports/dossiers/odd-sum/back-translation.md",
      "back_translation_sha256": "…",
      "statement_review": "reports/dossiers/odd-sum/statement-review.md",
      "statement_review_sha256": "…"
    }
  },
  "toolchain_pin": "leanprover/lean4:v4.34.1",
  "mathlib_rev": "d13f23b723b8a846827a245b89c10fc7d3f11612"
}
```

The record-level `intake_sha256` is required (E8). Today's v0.2.6 schema rejects `approver_kind` and
`delegation` (entry `additionalProperties: false`, line 31; tested 2026-10-07). This is one reason Phase B must
land first.

### 4.2 The use log (append-only, in the instance)

`Projects/AgenticCapital/references/gfid-delegation.log.csv`. It lives in the instance, so the Phase B validator
can check it and its history walk can cover it (R15). The orchestrator writes one row per use, in the same commit
as the `fidelity.json` change. The columns:
- identity: `decision_id, use_no, slug, decl, statement_fingerprint`;
- the bindings: `intake_sha256, toolchain_pin, mathlib_rev, kernel_report_source_sha256`;
- the evidence: `back_translation_sha256, statement_review_sha256, dispatch_prompts_sha256`;
- the review: `operator_review, operator_review_date`.

**Also logged (R6, folded in): every reviewer dispatch, clean or not.** A row with `operator_review = n/a` and a
`result` column records each `@fidelity-auditor` and `@adversarial` round. Any drift, hidden hypothesis or
non-`CLEARED` verdict on a fingerprint **permanently bars that fingerprint** from delegation, and the validator
checks this against the log. Re-dispatching until a clean report comes back therefore gains nothing.

`operator_review` starts as `pending`; only Jim sets `countersigned` or `rejected` (R17):
- While a delegated entry's row is `rejected`, the validator fails until that entry is removed. Removing it is a
  change to an approved statement, so it needs Jim's G-AX record under DD-37.
- `countersigned` lets the label become plain `proved`.

**Daily summary:** each use adds one line to `workSummaries/daily/YYYY-MM-DD.md` under "G-FID delegation uses":
`BA-GFID-DELEG-01 use n/20: <slug> <decl> fp <fp> (pending review)`.

The commit message names the decision id and the use number. The commit touches only `fidelity.json`, the
evidence files, the log and the daily summary. Saved dispatch prompts pass the S-1/S-8 scan before commit (R24).

## 5. Limits and revocation

- **Time limit:** 90 days from the signature. **The clock decides, not the entry's `date` (R16).**
  - Before writing, the eligibility command compares the current UTC time with `expires`.
  - In CI, the validator takes the committer time of the commit that first added the entry (found in its
    history walk) and requires it to fall within [`signed`, `expires`], before any revocation.
  - A backdated `date` therefore buys nothing. An entry whose own `date` is earlier than its commit time by more
    than one day fails.
- **Use count:** at most 20 uses, counted from the log and checked against the fidelity entries.
- **Review backlog:** with 10 or more rows `pending`, new uses are refused.
- **Revocation in one line:** add a line to `Projects/AgenticCapital/references/gfid-delegation.revocations`
  (`BA-GFID-DELEG-01 <date> <who> [reason]`, or `ALL …`).
  - The validator fails closed if the file is missing or unparseable.
  - Anyone may add a line without clearance, because narrowing is never privileged (C-3).
  - The history walk keeps the file **append-only across every commit** (R15), so removing a line fails.
- **One-way authority (R18, folded in):** no message in any session can un-revoke, extend or re-arm the
  delegation. Only a new signed decision can.
  - If Jim says in a session that the delegation is revoked or paused, the orchestrator appends the revocation
    line first, before any other work.
  - Until that line lands, the delegation counts as revoked.
- **Effect on past uses:** revocation stops new uses. Past entries stay `pending` until Jim reviews them. "Revoke
  and lapse" means every `pending` row becomes `rejected`, which makes the validator fail until each entry is
  resolved (section 4.2).
- **Renewal:** a new signed decision (`BA-GFID-DELEG-02`). Nothing is extended in place.

## 6. The signed registry and its trust anchors (R3, R21)

**The registry is not self-authorizing (R21).** `Projects/AgenticCapital/references/gfid-delegation.toml` holds
one entry per decision. Each entry carries an **Ed25519 signature by Jim** over its canonical bytes. The signed
fields are:
- `id`, `signed` and `expires`;
- `max_uses` and `pending_cap`;
- `conditions_sha256` (this proposal at the signed commit);
- `exclude_modules` and `exclude_dossiers`;
- the trust anchors below.

The Phase B validator verifies the signature against a **committed** verify key:
- The key is `.github/agents/references/authorized-verify-keys/jim-operator-2026-10.pub.pem`.
- agentteams documents that directory as write-denied to sandboxed agents, and never writes `*.pub.pem` there
  itself.
- The key path is set in `mathagents.toml`, never taken from the environment. Taking the key from the environment
  is the D14a flaw: the verifier's key came from its own environment, so an agent could choose it.

A registry entry the orchestrator wrote itself has no valid signature and authorizes nothing. CI fails any push
that changes `authorized-verify-keys/` in the same range as a delegated fidelity entry.

**Trust anchors pinned in the signed entry (R3):**
- `harness_sha256` from `Projects/AgenticCapital/mathagents.lock.json`: the gate logic that enforces the
  delegation;
- the sha256 of `.github/workflows/lean-gates.yml`, which runs `mathagents run validate_dossier --base` on every
  push (line 184);
- the sha256 of the verify-key file.

If any of these differs from the signed value, every delegated entry fails and the decision is **inert** until
Jim re-signs. A mathagents pin bump or a workflow edit therefore needs a re-signature, which fits E9.

**Residual (stated plainly).** `main` is unprotected (IA-03, D16b), so anyone with push access can change the
workflow, the key directory or the harness pin. The anchors make such a change *visible and disabling*; they do
not prevent it. Closing the gap needs branch protection or CODEOWNERS on those paths, which is an operator
action (section 10).

**No baseAgent decider script.** With Phase A dropped, the only baseAgent-side code would be a thin CI step that
computes the anchor hashes and the proved-library module set, and passes them to the validator. Even that may
be unnecessary if mathAgents computes them (open question; section 12).

## 7. Interaction with existing rules: exactly which text changes, and where

The delegation is a narrow exception to "no agent writes a G-FID approval": the orchestrator only, this signed
decision only, section 2 only. It is **not** an exception to DD-30, which stays disabled. The changes take effect
only on signature and after the Phase B sync. Paths are baseAgent's, at `origin/main` `f4d5944`.

**baseAgent-owned text (changed by the baseAgent PR that records the signature):**

| File:line | Current text | Change |
|---|---|---|
| `.claude/CLAUDE.md` 383-385 | "The kernel-as-judge override (DD-30) is disabled in baseAgent. Whatever an agent file says, no agent writes a G-FID approval, a G-AX record (…), a waiver or a G-CX verdict, even on an in-session directive. Only the operator writes them." | Keep the DD-30 sentence. After "Only the operator writes them." add: "One exception: under Jim's signed standing delegation `BA-GFID-DELEG-01` (`docs/proposals/2026-10-07-gfid-standing-delegation.md`), `@orchestrator` may write a G-FID entry with `approver_kind: delegation` that `mathagents run gfid_delegation check` passes, and must log it. G-AX records, waivers and G-CX verdicts stay the operator's alone." |
| `.claude/CLAUDE.md` 404 | "No agent writes a G-FID approval, a G-AX record or a G-CX verdict." | Append: "(Exception: G-FID under `BA-GFID-DELEG-01`, orchestrator only; see above.)" |
| `.claude/agents/orchestrator.md` 544; `.github/agents/orchestrator.agent.md` 938; `.codex/agents/orchestrator.toml` 806 (Project-Specific Notes, preserved across renders) | "Human decisions. No agent writes a G-FID approval, a G-AX record or a G-CX verdict. DD-30 is disabled here." | Add a sub-bullet "G-FID delegation (`BA-GFID-DELEG-01`)". It says: dispatch `@fidelity-auditor` with names only, and `@adversarial` for `statement-review.md`; log every dispatch; write the reports verbatim; run the eligibility command on a scratch copy; write only the printed entry and log row; never for G-AX, G-CX or waivers; on Jim's word, append the revocation line first. |
| `docs/mathagents-integration-startup.md` 369 | "No agent ever writes a G-FID approval, a G-AX record or a G-CX verdict. Those are human decisions." | Add: "Exception: G-FID for clear-cut statements under `BA-GFID-DELEG-01` (orchestrator only, logged, revocable, validator-checked)." |
| `.github/agents/references/security-decisions.log.csv` | none | The signed decision row (section 11). |
| `Projects/AgenticCapital/references/gfid-delegation.toml`, `.revocations`, `.log.csv` | none (new) | The signed registry entry, an empty revocations file, and the log header. |

Not changed: historical letters (`Projects/AgenticCapital/integration/*-2026-10-05*.md` line 112) record what was
true when sent. R23: Kevin and John are told **before** signing.

**Vendored or upstream mathAgents text (hash-locked here, so never edited in baseAgent; changed upstream and
re-synced). All of it is in the companion request:**

| Where | Current text | Amendment (proposed) |
|---|---|---|
| Charter **D5** (`docs/charter/03-decisions.md` 13) | "Human gates: statement fidelity (G-FID), axiom/assumption changes (G-AX), and counterexample verdicts (G-CX)." | Add: "G-FID may be delegated by a standing, signed operator decision under D40; G-AX and G-CX may not." |
| Charter **D14** (line 36; its signing mechanics superseded by D21) **(R2)** | "Agents can never author their own clearances. This is D5's human-gate principle applied to the harness itself." | Add: "A D40 delegated G-FID entry is not an agent-authored clearance: the clearance is the operator's signed registry entry, verified against a committed key, and the agent records only an entry the validator accepts under it." |
| Spec **DD-27** (`reports/02-harness-spec.md` 151) **(R2)** | "Automated alignment or back-translation scores reach G-FID as advisory inputs that do not replace human sign-off" | Add: "except under a signed standing delegation (D40), where the operator's advance, signed decision is the sign-off and the back-translation is a machine-checked condition of it." |
| Spec **DD-29** (line 153) | lists the only exceptions to "no agent writes an approval" as the kernel-as-judge records | Add the D40 delegated G-FID entry, written by the orchestrator, as an exception. G-AX and G-CX are unchanged. |
| Schema `fidelity-record.schema.json` line 4 and line 50 | "Approvals are human decisions: no agent writes an approval (spec DD-29)"; "Human approver" | As in the request, R2. |
| `docs/kernel-gate.md` 107-110 | "That is the G-FID human gate." | "…or, under a signed D40 delegation, the operator's standing decision, checked per entry by the validator." |
| **Unchanged:** `@fidelity-auditor` "never write or suggest a fidelity record entry (DD-29)" (`.github/agents/fidelity-auditor.agent.md` 96-97) | | It stays. The auditor writes and suggests nothing. |

## 8. Validator compatibility

**Today (v0.2.6) the validator accepts a non-human approver and cannot tell it apart.** Line numbers are in
`scripts/validate_dossier.py`, identical in v0.2.5:
- 443-452 `load_record`: schema validation (446). The schema's `approver` is any non-empty string (schema
  47-51).
- 617-618: the only approver check is that `approver` and `date` are present for `approved` entries.
- 619-624: waiver checks; a delegated entry is not a waiver.
- 626-631: a fingerprint mismatch means the approval lapsed. This already works.
- 634-643: an approved statement may not reach `Aux`/`CX` helpers.
- 113 and 662-681: the only canonical labels are `proved` and `proved, fidelity-waived`.
- 327-339 (DD-37) and 371-423 (history walk): a later change to an approved statement needs a G-AX record.
- 756-777 / 835: a stale stamp is only a warning.
- `dossier_structure.py` 147: the intake binding is enforced only when the dossier has a `preferences.toml`.

So the harness could not distinguish a delegated approval, check the delegation, enforce E1-E12 or label the
result. OI-09 (mathAgents `docs/reports/2026-10-02-open-items.md` 44) already notes that nothing stops an agent
writing `"approver": "Jim Caton"`.

**Phase B, committed (Jim, 2026-10-07; handed to mathAgents).** No delegated entry may be written before
mathAgents ships, and baseAgent pins and syncs:
- the `approver_kind`/`delegation` schema fields;
- the signed registry with a committed-key check;
- the E1-E12 checks, including history-walk coverage of the log, revocations and registry;
- clock-based expiry;
- the mandatory `proved, fidelity-delegated` label (R20);
- the `fidelity.delegation` preference (default `never`);
- the read-only eligibility command.

Phase A (a baseAgent checker on the unchanged validator) is **withdrawn** (R19).

## 9. Worked example: the odd-sum trial (`origin/test/pipeline-trial-2026-10-06`, `b7fdaec`)

`ZIT.OddSum.sum_first_odds`, fingerprint `1060318762`, approved by "Jim Caton" on 2026-10-06.

| Condition | odd-sum as recorded |
|---|---|
| E1, E2 | Met in substance, but only as inline text in `back_translation`. There is no `back-translation.md` or `statement-review.md` with fixed fields. **Fails.** |
| E3 | Met (`statement.md`: "Hypotheses: none"; no `gax.json`). |
| E4 | **Fails under revision 2:** no `interpretation.md`. The card's "a single reading" is not a positive record (R9). |
| E5, E6, E7, E9 | Met (WIP stub; standard three after the proof; `classical-hol`; `v4.34.1`/`d13f23b`). |
| E8 | **Fails:** no `intake_sha256`. |
| E10 | Met (classical identity from an open source; no dossier `preferences.toml`; no D29 markers). |
| Exclusions | Not excluded: the module is `AgenticCapitalWIP.OddSum`. |

It is the kind of statement the delegation is for, and it shows the paperwork the validator would demand.

## 10. Review points for `@security` and `@code-hygiene` (on the Phase B design and the signing PR)

**`@security`:**
- **S1. Signature form.** Jim's Ed25519-signed row (key `jim-operator-2026-10`) with `effect_relaxes=true` and a
  scope limited to delegated `fidelity.json` entries in this instance. **R4 is still open:** how a multi-use
  decision sits beside agentteams' single-use `consumed` column. The proposal is that the security-log row is
  consumed on activation, and the use count lives only in the signed registry and the log.
- **S2. Self-approval (R5).** The main residual risk. The orchestrator dispatches the reviewers and persists
  their reports. The hashes prove the files were not changed after writing, not that they are what the reviewers
  returned. Jim's countersignature is the real control. Logging every dispatch and the sticky bar on non-clean
  fingerprints (R6) remove the incentive to shop for a clean review; they do not authenticate the reports.
- **S3. Parsing (R7, open).** Each fixed field exactly once, as an anchored line. Duplicates or quoted variants
  fail. Prover-written docstrings and comments are stripped or flagged before the reviewers read the Lean.
- **S4. Content is data (C-4).** Evidence files are agent output; only the fixed fields are read.
- **S5. Forgery (OI-09)** is unchanged for human-kind entries. The delegation does not authenticate
  `"approver": "Jim Caton"`.
- **S6. Unprotected `main`.** Recommend branch protection or CODEOWNERS on `authorized-verify-keys/`,
  `.github/workflows/` and `mathagents.lock.json` before signing (operator action).

**`@code-hygiene`:** no new baseAgent decider script. At most a thin CI step for the anchors; three instance files
(registry, revocations, log); the rule-text changes confined to user-editable regions; no vendored file edited.

## 11. Signature (for Jim)

Signing requires all of the following:
1. mathAgents Phase B is released, pinned and synced.
2. Kevin and John have been told (R23).
3. Branch protection or CODEOWNERS is in place, or the S6 residual is explicitly accepted.
4. R4 and R7 are resolved.

The orchestrator then records:
- the signed registry entry in `Projects/AgenticCapital/references/gfid-delegation.toml`;
- a row in `.github/agents/references/security-decisions.log.csv` with `scope=gfid-standing-delegation`,
  `effect_relaxes=true`, `effect_targets=Projects/AgenticCapital/reports/dossiers/*/fidelity.json`,
  `conditions` = "E1-E12 and section 3 of docs/proposals/2026-10-07-gfid-standing-delegation.md at <sha>;
  expires <date+90d>; max_uses 20; pending_cap 10; anchors <harness_sha256, workflow sha256, key sha256>",
  `sig_scheme=ed25519`, `key_id=jim-operator-2026-10` and `signature`;
- a RECORD row in `references/security-decisions.log.csv`.

- [ ] Jim: approve as drafted / with changes: ______   Date: ______

## 12. Open until mathAgents' Phase B design exists

These can only be settled against the upstream design:
- **Field names and schema shape.** `approver_kind`, the `delegation` object and the evidence keys (section 4.1).
  The baseAgent rule text in section 7 refers to them.
- **The registry format and canonical bytes signed** (R21). This covers TOML versus another format, the
  canonicalisation, where the key path is configured, and whether mathAgents can verify Ed25519 at all, given
  its D21 pause of key-signed clearances.
- **Who computes the anchors** (R3). Does the validator read `harness_sha256` and the workflow hash, or does a
  baseAgent CI step pass them in? A validator vouching for its own hash is circular; CI must compute it.
- **History-walk coverage** (R15, R16). Can the walk be extended (its `RECORD` regex is at `validate_dossier.py`
  347) to the registry, the revocations file and the log, and can it supply the committer time of the commit that
  first added an entry?
- **The fixed form of `@adversarial`'s statement review** (E2). `@adversarial` is an agentteams agent, so the form
  may need an agentteams request.
- **The label lifecycle** (R20). How a `countersigned` log row turns `proved, fidelity-delegated` into `proved`.
  Options: a countersign field on the entry, or Jim re-recording the entry as human-kind.
- **The D29 marker scan** (E10). The text markers are defined by D29 practice, not by a field. mathAgents may
  prefer an explicit card field (for example `Statement of record: primary`).
- **The proved-library module set** (section 3). Can the validator derive it from the lakefile, or must it be a
  signed list compared in CI?

## Open review points

**`@security` verdict, 2026-10-07: CONDITIONAL PASS** (recorded in `references/security-decisions.log.csv`,
`conditions_verified=pending`, `unsigned-dev-session`). The draft may go before Jim; it is **not signable as
written**. It clears no G-FID write, no checker build and no cross-repository push.

Status after revision 2:

| Point | Status | Where |
|---|---|---|
| R1 widening; Ed25519 signed row | addressed in text | §10 S1, §11 |
| **R2** D14 and DD-27 amendments | **resolved in draft** (amendment text written) | §7 vendored table; handoff R1 |
| **R3** pin trust anchors | **resolved in draft**; mechanism depends on Phase B | §6; §12 |
| R4 multi-use vs `consumed` | proposal stated; **open** | §10 S1 |
| R5 residual self-approval stated plainly | addressed in text | §10 S2 |
| R6 log every dispatch; sticky bar | folded in | §4.2 |
| R7 strict parsing; strip docstrings | **open** | §10 S3 |
| **R8** no `sorryAx` in `statement_uses` | **resolved in draft** | E6 |
| **R9** positive one-reading check | **resolved in draft** | E4 |
| **R10** exclude `[gax]`, D29 survey, `[our translation]` | **resolved in draft** | E10 |
| R11 pilots excluded | folded in | §3 |
| R12 explicit proved-library module list | folded in | §3, §6 |
| R13 E3 via history walk | folded in | E3 |
| R14 write order | folded in | §2 "Write order" |
| **R15** append-only via history walk in CI | **resolved in draft**; needs Phase B | §4.2, §5; §12 |
| **R16** expiry by clock and commit time | **resolved in draft**; needs Phase B | §5; §12 |
| R17 `rejected` fails CI | folded in | §4.2 |
| R18 one-way authority | folded in | §5 |
| **R19** Phase A unacceptable | **resolved:** Phase A withdrawn, Phase B committed (Jim) | §8 |
| R20 mandatory `fidelity-delegated` label | folded in | §3, §8; handoff R3.11 |
| **R21** registry not self-authorizing | **resolved in draft**; format depends on Phase B | §6; §12 |
| **R22** `kernel_as_judge = "never"` | **resolved on `main`** (`f4d5944`, Jim) | — |
| R23 tell Kevin and John before signing | **action for Jim** | §11 |
| R24 S-1/S-8 scan of saved prompts | folded in | §4.2 |

"Resolved in draft" means the text now states what is required. `@security` should re-review revision 2 before
Jim signs.
