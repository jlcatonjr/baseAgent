# Proposal: a standing, revocable delegation of G-FID approval for clear-cut statements

**Status:** DRAFT FOR REVIEW. Not in effect. Nothing here changes a gate, an agent or a rule until Jim signs
(section 11). Until then, the rule is unchanged: **no agent writes a G-FID approval** (`.claude/CLAUDE.md`,
mathAgents block).
**Decision id (proposed):** `BA-GFID-DELEG-01`
**Requested by:** Jim, 2026-10-07 ("Draft it for review"). Plan: `tmp/by-week/2026-W41/operator-decisions-2026-10-07.plan.md`,
step 2. **Scope:** the mathAgents instance `Projects/AgenticCapital` in baseAgent only.
**Pins read:** mathAgents `v0.2.6` (`6d784e9`, the `proofs` pin in `pyproject.toml`). `validate_dossier.py` and
`dossier_structure.py` are byte-identical at v0.2.5 (the version installed on this machine) and v0.2.6, so the line
numbers below hold for both. Lean `v4.34.1`, Mathlib `d13f23b`.
**Companion:** the mathAgents-side request, `references/handoffs/to-mathagents/2026-10-07-gfid-delegation-request.md`.
Under the S-2 ruling (2026-10-07), baseAgent never pushes it; a mathAgents session takes it up.

---

## 1. What the delegation does

Under `BA-GFID-DELEG-01`, `@orchestrator` may write a G-FID `approved` entry to a dossier's `fidelity.json`
on Jim's behalf. In Claude Code the orchestrator is the top-level session; under D39 it is the only writer. It may
do so only for a **clear-cut statement**: one that meets every condition in section 2, as checked by the
delegation checker (section 6). Each such approval is logged for Jim's later review (section 4). Jim may revoke
it at any time, and it lapses by itself (section 5).

It does **not** touch G-AX, G-CX, waivers or the kernel-as-judge override. DD-30 stays disabled (section 7).

A delegated approval is a standing approval given in advance by Jim, for a class of statements he defined. It is
not a kernel-as-judge waiver. The record says `status: approved`, never `waived`, and carries no `waiver` object.

## 2. Eligibility: ALL conditions required

The checker re-derives each condition from files on disk. "Mechanical" means the checker decides it. "Evidence"
means an agent's report is the input; the checker verifies that the report exists, matches the fingerprint and
says the required words, but cannot verify that the report is right.

| # | Condition | How it is checked |
|---|---|---|
| E1 | **Independent back-translation, no drift.** `@fidelity-auditor` is dispatched with the slug and declaration names only: no handoff prose, no `statement.md`, no problem card in the prompt. It finds no drift. | Evidence + mechanical. The orchestrator writes the auditor's returned report verbatim to `reports/dossiers/<slug>/back-translation.md`. The checker requires its fixed output fields (`fidelity-auditor.agent.md`, "Output") to read `Independent: yes`, `Drift: none`, `G-AX candidates: none`, and `fingerprint:` equal to the kernel report's. The dispatch prompt is logged verbatim (L-row field `dispatch_prompt_sha256`, with the text in the log's evidence folder), so Jim can see it carried names only. |
| E2 | **`@adversarial` finds no hidden hypotheses and no G-AX candidates.** It reviews the Lean statement against the problem card for hidden or added hypotheses, vacuity, degenerate cases and coercions. | Evidence + mechanical. Report written verbatim to `reports/dossiers/<slug>/statement-review.md`. The checker requires the last round to read `Statement fingerprint: <fp>` (equal to the kernel report's), `Hidden hypotheses: none`, `G-AX candidates: none` and `Verdict: CLEARED`, the same verdict form as `strategy-review.md`. |
| E3 | **No hypothesis beyond the problem card.** | Evidence (E1 `Drift: none` covers added and dropped hypotheses; E2 covers hidden ones). Also mechanical: there is no `gax.json` record for the declaration, and the declaration held no earlier approval with another fingerprint (otherwise it is a changed approved statement, which is G-AX under DD-37, `validate_dossier.py` 327-339). |
| E4 | **One reading only.** | Mechanical. Either there is no `interpretation.md`, or it has exactly one `R<n>` heading (the regex at `dossier_structure.py` 120). The card's `Reading:` field names at most one reading, with no variant suffix. |
| E5 | **Kernel status `open`, with a `statement_fingerprint`.** | Mechanical. In a fresh G-KERNEL report (`verdict` PASS, `source_sha256` current, `lean_version` matching `toolchain_pin`), the declaration is `status: "open"`, which `proof_integrity.py` 293-294 assigns only to a WIP declaration whose single extra axiom is `sorryAx`. It also has a numeric `statement_fingerprint`. A statement is approved before its proof, as in the normal G-FID flow. |
| E6 | **Axioms: the standard three only.** | Mechanical. The declaration's `axioms` ⊆ {`propext`, `Classical.choice`, `Quot.sound`} ∪ {`sorryAx`}, and the same holds for every constant in its `statement_uses`. `references/axiom-allowlist.json` `approved_axioms` play no part, even if non-empty. After the proof, the result's label additionally requires `axioms` ⊆ the standard three. A proof that needs anything else is a G-AX question, which goes to Jim. |
| E7 | **Object logic `classical-hol`.** | Mechanical. The problem card's `Object logic:` is `classical-hol`. The dossier validator already makes the card and `preferences.toml` agree (`dossier_structure.py` 106-111, `check_card_vs_preferences`). |
| E8 | **Bound to the intake.** The record carries `intake_sha256`, and it equals `dossier_structure.intake_digest(<dossier>)` (133-139). | Mechanical. The validator enforces this only when the dossier has a `preferences.toml` (`check_card_binding`, early return at 147). The odd-sum trial had none. The delegation therefore requires it for every delegated entry, so a later card edit lapses the approval. |
| E9 | **Pin stamps current.** The entry carries `toolchain_pin` and `mathlib_rev` equal to `lean/lean-toolchain` and the manifest's Mathlib rev. | Mechanical. The validator only WARNs on a stale stamp (`validate_dossier.py` 63-65, 756-777, 835). For delegated entries the checker makes it an error: a delegated approval never survives a toolchain bump, and Jim re-approves after a bump. |
| E10 | **The dossier passes the validator.** `mathagents run validate_dossier <slug>` exits 0 with the new entry in place. | Mechanical (the checker calls it). |
| E11 | **Not excluded.** None of section 3 applies. | Mechanical where stated in section 3. |

Conditions E1-E4 are the operator's four conditions (plan step 2), plus "one reading". E5-E9 make the decision
re-checkable after the fact. If any condition fails or cannot be evaluated, the checker exits non-zero, the
orchestrator writes nothing, and the statement goes to Jim at the normal G-FID gate.

## 3. Exclusions: these always go to Jim

- **G-AX:** any axiom or allowlist approval; any change to a statement that held an approval (DD-37); any
  `gax.json` record. Never delegated.
- **G-CX:** any counterexample verdict. Never delegated. A dossier with an open G-CX candidate against the
  declaration is ineligible (mechanical: no `counterexamples.json` entry targeting it lacks a verdict).
- **Waivers:** any kernel-as-judge waiver, any `waiver` object, any `status: waived`. DD-30 stays disabled.
- **Any rival reading:** an Interpretation Brief with two or more readings, or a card naming a variant (E4).
- **Any added hypothesis:** any drift or G-AX candidate from either reviewer (E1-E3).
- **Any non-classical object logic** (E7), including `finite-probability` and `stalnaker-conditional`, even
  though C3 classes the former as a theory inside `classical-hol`.
- **Kevin's ZIT results**, unless Kevin names them. Mechanically, the checker refuses:
  - a declaration whose `module` is one of Kevin's modules, i.e. `AgenticCapital.ZIT*` (the proved library:
    `lean/AgenticCapital/ZIT*.lean`);
  - a statement whose `statement_uses` reaches any constant defined in those modules.

  The **namespace is not the test.** Every new dossier lives under `ZIT.*` (`mathagents.toml`
  `namespace = "ZIT"`), as the odd-sum trial's `ZIT.OddSum` does, so a namespace filter would exclude all work.
  A named exception from Kevin is a separate signed row; it is not part of this decision.
- **Re-approval after a lapse** (fingerprint change, intake change, pin bump): Jim only.
- **External use:** a delegated approval is not presented outside the repository (to Kevin, John or in a paper)
  as Jim's fidelity sign-off until Jim has countersigned it in the log (section 4).

## 4. How the record shows it, and how each use is logged

### 4.1 The fidelity entry (works with the v0.2.6 schema as is)

Illustrative only: the odd-sum values. A real delegated entry is dated on or after the signature (see review point R16).

```json
{
  "decl": "ZIT.OddSum.sum_first_odds",
  "statement_fingerprint": "1060318762",
  "status": "approved",
  "approver": "delegation:BA-GFID-DELEG-01",
  "date": "2026-10-06",
  "back_translation": "reports/dossiers/odd-sum/back-translation.md",
  "toolchain_pin": "leanprover/lean4:v4.34.1",
  "mathlib_rev": "d13f23b723b8a846827a245b89c10fc7d3f11612",
  "notes": "G-FID by standing delegation BA-GFID-DELEG-01, use 1/20. Evidence: back-translation.md (sha256 …), statement-review.md (sha256 …). Log: references/gfid-delegation.log.csv row 1. Pending operator review."
}
```

The record-level `intake_sha256` is required (E8).

Today's schema (`fidelity-record.schema.json`, entry `additionalProperties: false`, line 31) has no field for
the adversarial report, the delegation id or the approver kind. So the evidence path for the review goes in `notes`,
and `back_translation` holds a path, not inline text. Tested 2026-10-07 against the v0.2.6 schema:
`"approver": "delegation:BA-GFID-DELEG-01"` validates; adding `approver_kind` or `evidence` is rejected
("Additional properties are not allowed"). Section 8 shows the first-class fields requested upstream.

### 4.2 The use log (append-only)

`references/gfid-delegation.log.csv`. One row per delegated approval, written by the orchestrator in the same
commit as the `fidelity.json` change. Columns:

`timestamp, decision_id, use_no, slug, decl, statement_fingerprint, intake_sha256, toolchain_pin, mathlib_rev,
back_translation_path, back_translation_sha256, statement_review_path, statement_review_sha256,
dispatch_prompt_sha256, checker_version, checker_exit, kernel_report_source_sha256, operator_review,
operator_review_date`

- `operator_review` starts as `pending`. Jim alone sets it to `countersigned` or `rejected`. On `rejected`, the
  statement goes back to Stage 1. Because it held an approval, any change then needs a G-AX record (DD-37), which
  is Jim's.
- The checker verifies the log is append-only against `origin/main`. Only the two `operator_review` cells of an
  existing row may change.
- **Daily summary:** each use adds one line to `workSummaries/daily/YYYY-MM-DD.md`, under a heading
  "G-FID delegation uses":
  `BA-GFID-DELEG-01 use n/20: <slug> <decl> fp <fp> (pending review)`.

The commit message names the decision id and the use number. The commit touches only `fidelity.json`, the
evidence files, the log and the daily summary, which keeps it easy to review and to revert.

## 5. Limits and revocation

- **Time limit:** 90 days from Jim's signature. The checker refuses any use dated after `expires`.
- **Use count:** at most 20 uses. The checker counts log rows for the decision id.
- **Review backlog:** with 10 or more rows still `pending`, the checker refuses new uses until Jim reviews. This
  keeps the "later review" real.
- **Revocation in one line:** add a line to `references/gfid-delegation.revocations` (format:
  `BA-GFID-DELEG-01 <date> <who> [reason]`, or `ALL …`). The checker reads it first and fails closed if the file
  is missing or unparseable. Anyone may add a revocation line without clearance, because narrowing is never
  privileged (C-3). Removing a line amounts to re-granting, so the checker treats the file as append-only against
  `origin/main` and fails if a line was removed.
- **Jim's word:** if Jim says in any session that the delegation is revoked or paused, the orchestrator appends
  the revocation line at once, before any other work. Until that line lands, the orchestrator treats the
  delegation as revoked.
- **Effect on past uses:** revocation stops new uses. Past delegated approvals stand as `pending` until Jim
  reviews them. If Jim says "revoke and lapse", every `pending` row is reviewed as `rejected` (see 4.2).
- **Renewal:** a new signed decision (`BA-GFID-DELEG-02`). An expired or exhausted decision is never extended in
  place.

## 6. The delegation checker (to be built after signature; not built in this draft)

`scripts/gfid_delegation_check.py` (baseAgent-owned; not a vendored harness file, so not hash-locked):

- `check <slug> <decl>` (before the write): evaluates E1-E11 and the section 3 exclusions; checks the signed
  decision row, `expires`, the use count, the backlog and the revocations; prints the proposed fidelity entry
  and log row; exits 0 only if every check passes. The orchestrator writes **only** what it printed, verbatim.
- `audit` (CI, every push touching `reports/dossiers/**/fidelity.json` or the log): every entry whose
  `approver` starts with `delegation:` must have a matching log row (same decl, fingerprint and intake), still-
  current evidence hashes, and a decision that was live on the entry's date. The log and the revocations file
  must be append-only. Any `delegation:` approver naming an unknown, revoked-before-date or expired decision
  fails.
- It reuses the harness's own readers (`validate_dossier.load_kernel`, `dossier_structure.intake_digest`,
  `card_fields`) through `mathagents`, rather than re-implementing them.

Until the checker is merged (after `@code-hygiene` and `@security` review) and the audit job runs in CI, the
signed decision is **inert**: no delegated approval may be written by hand-checking the conditions.

## 7. Interaction with existing rules: exactly which text changes, and where

The delegation is an exception to "no agent writes a G-FID approval", limited to the orchestrator, this
decision and section 2. It is **not** an exception to DD-30, which stays disabled. It also amends charter D14
("Agents can never author their own clearances", line 36; superseded in its signing mechanics by D21) and
spec DD-27 (advisory scores "do not replace human sign-off"); both are named in the mathAgents request. The changes take effect only on
signature. Paths are baseAgent's, at `origin/main` `a189b3f`.

**baseAgent-owned text (changed by the baseAgent PR that records the signature):**

| File:line | Current text | Change |
|---|---|---|
| `.claude/CLAUDE.md` 383-385 | "The kernel-as-judge override (DD-30) is disabled in baseAgent. Whatever an agent file says, no agent writes a G-FID approval, a G-AX record (…), a waiver or a G-CX verdict, even on an in-session directive. Only the operator writes them." | Keep the DD-30 sentence. Add after "Only the operator writes them.": "One exception: under Jim's signed standing delegation `BA-GFID-DELEG-01` (`docs/proposals/2026-10-07-gfid-standing-delegation.md`), `@orchestrator` may write a G-FID `approved` entry with `approver: delegation:BA-GFID-DELEG-01` for a statement that `scripts/gfid_delegation_check.py check` passes, and logs it. G-AX records, waivers and G-CX verdicts stay the operator's alone." |
| `.claude/CLAUDE.md` 404 | "No agent writes a G-FID approval, a G-AX record or a G-CX verdict." | Append: "(Exception: G-FID under `BA-GFID-DELEG-01`, orchestrator only; see above.)" |
| `.claude/agents/orchestrator.md` 544; `.github/agents/orchestrator.agent.md` 938; `.codex/agents/orchestrator.toml` 806 (each in Project-Specific Notes, preserved across renders) | "Human decisions. No agent writes a G-FID approval, a G-AX record or a G-CX verdict. DD-30 is disabled here." | Add a sub-bullet "G-FID delegation (`BA-GFID-DELEG-01`)" stating: dispatch `@fidelity-auditor` with names only; dispatch `@adversarial` for `statement-review.md`; write both verbatim; run the checker; write only its printed entry and log row; never for G-AX, G-CX or waivers; on Jim's word, append the revocation line first. Codex stays non-operational. |
| `docs/mathagents-integration-startup.md` 369 | "No agent ever writes a G-FID approval, a G-AX record or a G-CX verdict. Those are human decisions." | Add: "Exception: G-FID for clear-cut statements under `BA-GFID-DELEG-01` (orchestrator only, logged, revocable)." |
| `.github/agents/references/security-decisions.log.csv` | none | The signed decision row (section 11). |

Not changed: historical letters (`Projects/AgenticCapital/integration/*-2026-10-05*.md` line 112) are records of
what was true when sent. The next message to Kevin and John should mention the delegation.

**Vendored mathAgents text (hash-locked by `mathagents.lock.json`; never edited here; changed upstream, then
re-synced):**
- `Projects/AgenticCapital/references/schemas/fidelity-record.schema.json` line 4 ("Approvals are human
  decisions: no agent writes an approval (spec DD-29)") and line 50 (`approver`: "Human approver").
- `Projects/AgenticCapital/docs/kernel-gate.md` 107-110 ("That is the G-FID human gate.").
- `Projects/AgenticCapital/docs/charter/03-decisions.md` D5 (line 13, "Human gates: statement fidelity (G-FID) …").
- Spec DD-29 (mathAgents `reports/02-harness-spec.md` line 153) lists the only exceptions to "no agent writes
  an approval" as the kernel-as-judge records. A delegation is a new exception, so DD-29 needs an amendment there.
- **Unchanged:** `@fidelity-auditor`'s rule "never write or suggest a fidelity record entry (DD-29)"
  (`.github/agents/fidelity-auditor.agent.md` 96-97) stays as is. The auditor still writes and suggests nothing,
  and the orchestrator decides through the checker.

**Ordering.** Until mathAgents adopts its side (the companion request), the baseAgent delegation would
contradict the vendored schema description and spec DD-29, which baseAgent consumes. This draft proposes that
baseAgent's decision takes effect only after the upstream decision lands and is synced (Phase B), unless Jim
explicitly chooses Phase A (section 8).

## 8. Validator compatibility

**Does `validate_dossier` accept a non-human approver? Yes, and it cannot tell the difference.** Line numbers are
in mathAgents v0.2.6 `scripts/validate_dossier.py`, identical in the installed v0.2.5:

- 443-452 `load_record`: validates against the JSON schema (446). The schema's `approver` is
  `{"type": "string", "minLength": 1}` (schema 47-51). Any non-empty string passes, including
  `delegation:BA-GFID-DELEG-01`.
- 617-618: the only approver check is `status == "approved"` and (`not approver` or `not date`) → error.
  Presence only. Nothing checks who or what the approver is.
- 619-624: waivers need a `waiver.conversation` and, under `--require-fid`, the current conversation. A
  delegated entry is not a waiver, so this does not apply.
- 626-631: the approved fingerprint must equal the kernel report's, or "approval lapsed". This works for
  delegated entries unchanged.
- 634-643: an approved statement may not reach `Aux`/`CX` helpers. Unchanged.
- 113 `CANONICAL = {"proved", "proved, fidelity-waived"}` and 662-681: a delegated approval would let a dossier
  carry the plain `proved` label. Nothing marks it as delegated.
- 327-339 `approved_changes` (DD-37): a delegated approval is an approval, so a later fingerprint change needs a
  G-AX record (Jim's). This is the desired behaviour.
- 756-777 `stamp_warnings`: a stale `toolchain_pin`/`mathlib_rev` is a WARN only (835); exit code unchanged.
- `dossier_structure.py` 142-156 `check_card_binding`: `intake_sha256` is enforced only when the dossier has a
  `preferences.toml` (147). `check_preferences` 285-333: `kernel_as_judge = never` rejects waivers but says
  nothing about approvers.

**So no mathAgents change is required for the record to validate (Phase A).** But the harness cannot:
- distinguish a delegated approval from a human one;
- check that the delegation exists, is live or is within its count;
- enforce E1-E9;
- label delegated results.

Those checks would rest entirely on baseAgent's checker (section 6). This is no worse than today: the harness's
own open item OI-09 ("Approvals are not authenticated (DD-29 PARTIAL)", mathAgents
`docs/reports/2026-10-02-open-items.md` line 44) already notes that nothing stops an agent from writing
`"approver": "Jim Caton"`.

**Phase B (requested upstream; details in the companion handoff):**
- an optional entry field `approver_kind: "human" | "delegation"` (absent means `human`);
- a `delegation` object `{decision, use, evidence: {back_translation, back_translation_sha256, review,
  review_sha256}}`, required when the kind is `delegation`, with `approver` then matching `^delegation:`;
- `toolchain_pin`, `mathlib_rev` and record-level `intake_sha256` required for delegated entries;
- a D32 preference `fidelity.delegation = "never" | "standing"` (default `never`; `never` rejects any
  delegated entry);
- validator checks that the decision is registered in the instance (`references/gfid-delegation.toml`), live on
  the entry's date and not revoked;
- a stale pin stamp on a delegated entry is an error;
- optionally a label `proved, fidelity-delegated` until countersigned.

**Recommendation:** Phase B before first use, so the gate itself enforces the distinction. Phase A, with the
baseAgent checker in CI, is a fallback if Jim wants to start sooner.

## 9. Worked example: the odd-sum trial (`origin/test/pipeline-trial-2026-10-06`, `b7fdaec`)

`ZIT.OddSum.sum_first_odds`, fingerprint `1060318762`, approved by "Jim Caton" on 2026-10-06.

| Condition | odd-sum |
|---|---|
| E1 | Met in substance (back-translation recorded "independent; no drift"), but only as inline text in `back_translation`. There was no `back-translation.md` with the fixed fields. **Would fail the checker as recorded.** |
| E2 | Met in substance ("adversarial: no hidden hypotheses", same field). There was no `statement-review.md`; the file `strategy-review.md` is the Stage 2 strategy review, not the statement review. **Would fail as recorded.** |
| E3 | Met (`statement.md`: "Hypotheses: none"; no `gax.json`). |
| E4 | Met (card: "a single reading … No Interpretation Brief is needed"; no `interpretation.md`). |
| E5 | Met at Stage 1 (WIP stub; approved before the proof). |
| E6 | Met (commit message: axioms `propext`/`Classical.choice`/`Quot.sound` after the proof). |
| E7 | Met (`classical-hol`). |
| E8 | **Not met:** no `preferences.toml`, so no `intake_sha256`; the validator did not require it (147). |
| E9 | Met (`v4.34.1`, `d13f23b…`). |
| Exclusions | Not excluded: the module is `AgenticCapitalWIP.OddSum`, not `AgenticCapital.ZIT*`, though the namespace is `ZIT.OddSum`. |

The statement is the kind of clear-cut case this delegation is for. The trial also shows that the evidence must be
files with fixed fields, and the intake must be bound, before a checker can decide.

## 10. Review points for `@security` and `@code-hygiene`

**`@security`:**
- S1. Authority widening: this relaxes a human-only gate (effect_relaxes). It needs Jim's Ed25519-signed row
  (key `jim-operator-2026-10`), scoped to `Projects/AgenticCapital/reports/dossiers/*/fidelity.json` entries with
  `approver` `delegation:BA-GFID-DELEG-01`, with `expires` and `max_uses`.
- S2. Self-approval and confused deputy: the orchestrator dispatches the reviewers, writes their reports and then
  writes the approval. Mitigations: verbatim persistence, hashes in the log, the dispatch-prompt hash, the
  checker as decider, CI audit, the review backlog cap. Residual risk: the orchestrator could steer a reviewer
  through its prompt; Jim's review of the logged prompt is the control.
- S3. Reviewer independence in Claude Code: a fresh subagent has no parent context, but the prompt can leak
  prose. The auditor's own "Independent: yes|no" line is self-reported.
- S4. Content is data (C-4): `back-translation.md` and `statement-review.md` are agent output. The checker parses
  fixed fields only; any other text in them carries no authority.
- S5. Forgery: OI-09 is unchanged. A delegation gives a sanctioned path but does not authenticate approvals.
- S6. Revocation fail-closed; append-only log and revocations file.
- S7. Signed-decision format: agentteams' `consumed` column is single-use. A multi-use decision needs the use
  count enforced by the checker against the log, not by `consumed`.
- S8. DD-30 remains disabled. The project preference `fidelity.kernel_as_judge = "offer"`
  (`Projects/AgenticCapital/references/preferences.toml` 94-97) contradicts the baseAgent rule. Setting it to
  `"never"` would make the existing disablement mechanical.

**`@code-hygiene`:**
- H1. One new script (`scripts/gfid_delegation_check.py`) that reuses harness readers and is not re-implemented.
- H2. One log, one revocations file, no new directories beyond `docs/proposals/`.
- H3. Tests for every condition and exclusion, including a refusal for each; CI wiring.
- H4. The rule-text changes in section 7 are confined to user-editable regions (Project-Specific Notes and the
  `.claude/CLAUDE.md` project section). No vendored file is touched.
- H5. Retire the Phase A path if Phase B lands.

## 11. Signature (for Jim)

When Jim signs, the orchestrator records a row in `.github/agents/references/security-decisions.log.csv` with:
- `scope=gfid-standing-delegation`, `effect_relaxes=true`, `effect_targets=Projects/AgenticCapital/reports/dossiers/*/fidelity.json`;
- `conditions` = "E1-E11 and section 3 of docs/proposals/2026-10-07-gfid-standing-delegation.md at commit <sha>; expires <date+90d>; max_uses 20; pending cap 10; Phase <A|B>";
- `sig_scheme=ed25519`, `key_id=jim-operator-2026-10`, `signature`;

plus a RECORD row in `references/security-decisions.log.csv`.

The decision is inert until the checker is merged, and in Phase B until mathAgents support is synced.

- [ ] Jim: approve as drafted / with changes: ______  Phase: A / B   Date: ______

## Open review points

**`@security` verdict, 2026-10-07: CONDITIONAL PASS.** The draft may go before Jim for review. It is **not
signable as written**. The verdict clears no G-FID write, no work on the checker and no cross-repository push.
The review found no injection patterns and no credentials or home paths, and it confirmed the validator line
citations. The draft has not been amended to meet the conditions below; they are open.

**Must be resolved before Jim signs** (R2, R3, R8, R9, R10, R15, R16, R19 or Phase B, R21, R22):

*Authority and signature*
- **R1.** This is a widening (it relaxes D5/DD-29 and widens what the orchestrator writes, C-3). It needs Jim's
  Ed25519-signed row with `effect_relaxes=true`, scope, expiry and use cap (section 11).
- **R2.** Section 7 must also name **charter D14** ("Agents can never author their own clearances") and **spec
  DD-27** among the texts amended. Only the handoff named DD-27. *(A sentence naming both now sits in section 7;
  the amendment text itself is still to be drafted.)*
- **R3.** Pin the trust anchors in the signed row. The orchestrator can edit the verify-key file, the checker and
  the CI workflow, and `main` is unprotected (IA-03, D14a). The row must carry the sha256 of
  `scripts/gfid_delegation_check.py` and of the audit workflow. Any change to either makes the decision inert
  until Jim re-signs.
- **R4.** State how a multi-use decision fits agentteams' single-use `consumed` column. For example, the row is
  consumed on activation and the use count lives only in the use log. Show that the row cannot be replayed for
  another action.

*Self-approval*
- **R5.** State the main residual risk plainly in section 10 S2. The orchestrator writes or relays all the
  evidence: the "verbatim" reports, the prompt hash and `Independent: yes`. The hashes prove the files were not
  changed after writing, not that they are what the reviewers returned. Jim's countersignature is the only real
  control.
- **R6.** Stop reviewer shopping. Log every reviewer dispatch, including non-clean ones. Any drift, hidden
  hypothesis or non-`CLEARED` verdict on a fingerprint permanently bars that fingerprint from delegation.
- **R7.** Parse strictly. Each fixed field must appear exactly once, as an anchored line. Duplicates, quoted
  variants or a missing field fail. Strip or flag prover-written docstrings and comments that the reviewers read
  in the Lean source.

*Eligibility*
- **R8.** Close the E6 hole. Constants in `statement_uses` must be free of `sorryAx`; only the declaration itself
  may carry it. A `sorry` in a definition leaves the statement's meaning unfixed.
- **R9.** Make E4 a positive check: an explicit `Reading:` field on the card, or a recorded single-reading finding
  from `@interpretation-advisor`. A missing `interpretation.md` is not evidence of one reading.
- **R10.** Delegation removes the review D32 relies on, where the human G-FID review checks the advisory
  settings `sources.*`, `readings.selection` and `gax.*`. Exclude any dossier with:
  - a `[gax]` table;
  - a survey statement of record (D29);
  - an `[our translation]` source.
- **R11.** Exclude the pilots P2 and P3 explicitly, since D31 has "the operator reviews every statement".
- **R12.** Widen the Kevin exclusion to a committed, explicit module list covering the whole proved library
  `AgenticCapital.*`, which includes John's modules too, not just `AgenticCapital.ZIT*`.
- **R13.** For E3, check the git history walk, not only the current file.
- **R14.** For E10, fix the write order. Validate a scratch copy (`mkstemp`), or write first and revert on failure
  before commit. Say which.

*Revocation and limits*
- **R15.** Append-only against `origin/main` is too weak when the writer can push to `main`. Use the
  counterexample log's history-walk check in CI on every push.
- **R16.** Expiry must not trust the entry's `date`, which the orchestrator writes and could backdate. Use the
  clock in the checker, and commit time against `expires` in the CI audit.
- **R17.** Define `rejected`. The CI audit fails while a `fidelity.json` entry remains whose log row is
  `rejected`.
- **R18.** State one-way authority. No in-session message can un-revoke, extend or re-arm the delegation; only a
  new signed row can.

*Phase A or Phase B*
- **R19.** Phase A as drafted is **not acceptable**. A delegated result could carry the plain `proved` label, which
  cannot be told apart from a human approval. That contradicts section 3's rule on external use and the vendored
  schema text. Phase A is acceptable only if CI forbids any `Result status` label while a dossier has a
  `pending` delegated entry, and R3 and R15 are met. `@security` recommends Phase B.
- **R20.** In Phase B, make the label `proved, fidelity-delegated` **mandatory**, not optional (handoff R3.11).
- **R21.** On handoff Q1, the registry must not be self-authorizing. A `references/gfid-delegation.toml` that the
  orchestrator can write would let it register its own delegation. The validator must verify the registry entry
  against a signature and a committed key that agents cannot write.

*Other*
- **R22.** Set `fidelity.kernel_as_judge = "never"` in `Projects/AgenticCapital/references/preferences.toml`
  (94-97) now, as a **separate** change. It is a narrowing, so it needs no clearance. First confirm that no
  `waived` records exist. This is a precondition for signing.
- **R23.** Tell Kevin and John **before** signing, since this is their shared instance.
- **R24.** Saved dispatch prompts in the evidence folder must pass the S-1/S-8 scan before commit.

**Handoff impact:** R20 and R21 change the mathAgents request's R3.11 and its question 1. They are recorded here
and not yet edited into the handoff, so the mathAgents session should read this section with it.
**Record:** `@security` asked for this verdict to be appended to `references/security-decisions.log.csv` as a
`CONDITIONAL PASS` row with `conditions_verified=pending`. This branch carries only the two drafts, so that row is
left for the operator's go-ahead.
