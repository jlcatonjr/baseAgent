# Handoff → mathAgents: support a consumer's standing, revocable G-FID delegation (2026-10-07)

**From:** baseAgent (for operator Jim) · **To:** a mathAgents session · **Date:** 2026-10-07
**Status:** REQUEST FOR A DRAFT, for Jim's review. Jim has not decided. Nothing here is approved, and baseAgent
pushes nothing to mathAgents (S-2 ruling, 2026-10-07: the owning repository's session clears, pushes and
merges, under Jim's go-ahead given in that session). This message carries no operator approval.
**baseAgent state:** branch `docs/gfid-delegation-draft`; mathagents pinned at `v0.2.6` (`6d784e9`).
**The baseAgent side:** `docs/proposals/2026-10-07-gfid-standing-delegation.md` (decision `BA-GFID-DELEG-01`),
including the eligibility conditions E1-E11, the exclusions and the review points.
**Read with:** that proposal's "Open review points" (`@security` CONDITIONAL PASS, 2026-10-07). Its R19-R21 bear on this
request: Phase B is recommended, the `proved, fidelity-delegated` label should be mandatory, and the delegation
registry must be signature-verified, never agent-writable.

## Why

Jim asked for a draft under which the orchestrator records G-FID for **clear-cut** statements. A clear-cut
statement is one where:
- an independent back-translation finds no drift;
- `@adversarial` finds no hidden hypotheses;
- no hypotheses go beyond the problem card;
- there is one reading;
- the kernel status is `open`;
- the axioms are the standard three;
- the object logic is `classical-hol`.

Each approval is logged for later review, the delegation is time-limited, use-counted and revocable, and G-AX,
G-CX and waivers stay with Jim. The odd-sum trial (baseAgent `origin/test/pipeline-trial-2026-10-06`, `b7fdaec`)
is the motivating case.

Today the harness would accept such an approval but could not tell it from a human one. Line numbers are in
v0.2.6 `scripts/validate_dossier.py`, identical in v0.2.5:
- The schema's `approver` is any non-empty string (`fidelity-record.schema.json` 47-51).
- The validator checks only that `approver` and `date` are present (617-618).

So `"approver": "delegation:BA-GFID-DELEG-01"` validates (tested), but the gate cannot check that the delegation
exists, is live, or was used within its conditions. This is OI-09 (`docs/reports/2026-10-02-open-items.md` 44) in
a new form. baseAgent would rather the gate enforce the distinction than rest it on a consumer-side script.

## Requested changes (proposals; the mathAgents session decides the design)

### R1. Charter decision (new D-row, e.g. D40) and spec amendment

Proposed decision text:

> **D40 — A consumer may grant a standing, revocable G-FID delegation for clear-cut statements.** The operator
> may sign a standing decision under which the orchestrator records G-FID `approved` entries without a
> per-statement human sign-off. This applies only to statements meeting every eligibility condition the
> instance registers, and the conditions must include at least:
> - an independent `@fidelity-auditor` back-translation with no drift and no G-AX candidates;
> - an adversarial statement review with no hidden hypotheses;
> - no hypothesis beyond the problem card;
> - a single reading;
> - kernel status `open` with a statement fingerprint;
> - only the standard axioms;
> - a classical object logic.
>
> The delegation is distinct from the kernel-as-judge override (D5, D26, DD-30). It yields `approved`, not
> `waived`, and it never covers G-AX, G-CX, waivers, re-approval of a changed or lapsed statement (DD-37), rival
> readings, added hypotheses or non-classical logics. Every use is recorded, and the instance logs it for the
> operator's later review. The delegation expires, is use-limited, and is revocable by one line. It is off by
> default (`fidelity.delegation = "never"`, D32). No pipeline researcher (D39) writes or suggests an approval
> under it; only the orchestrator does.

Text that changes:
- **D5** (charter line 13): "Human gates: statement fidelity (G-FID) …". Add: "G-FID may be delegated by a
  standing operator decision under D40."
- **Spec DD-29** (`reports/02-harness-spec.md` 153). It lists the only exceptions to "no agent writes an approval"
  as the kernel-as-judge records. Add the D40 delegated G-FID entry, written by the orchestrator, as a further
  exception. G-AX and G-CX keep their current exceptions only.
- **Spec DD-27** (151): "Automated … scores reach G-FID as advisory inputs that do not replace human sign-off".
  Add "except under a standing operator delegation (D40), where the operator's advance decision is the
  sign-off".
- **DD-30** is unchanged. **D39** is unchanged: the researchers stay read-only and never write or suggest an
  approval.
- `docs/module.md` 173 ("DD-29 still holds: no API function and no CLI command writes a G-FID approval …") stays
  true. Neither the API nor the CLI writes a delegated approval; the consumer's orchestrator does. Say so.

### R2. Schema (`references/schemas/fidelity-record.schema.json`)

- Line 4 (description): replace "Approvals are human decisions: no agent writes an approval (spec DD-29)" with
  "Approvals are human decisions, or (D40) entries the orchestrator records under the operator's standing
  delegation; no pipeline researcher writes an approval (DD-29)."
- Line 50 (`approver` description): "Human approver, or `delegation:<decision-id>` when `approver_kind` is
  `delegation`."
- Add to the entry (it has `additionalProperties: false`, line 31, so these must be declared):
  - `approver_kind`: `enum ["human", "delegation"]`. Absent means `human`, so existing records stay valid.
  - `delegation`: an object (`additionalProperties: false`) with:
    - `decision` (string, required);
    - `use` (integer ≥ 1, required);
    - `evidence` (object, required) with `back_translation`, `back_translation_sha256`, `statement_review` and
      `statement_review_sha256` (paths relative to the instance root; 64-hex hashes).
- Conditional (`if`/`then`): when `approver_kind` is `delegation`:
  - `delegation`, `toolchain_pin`, `mathlib_rev` and `date` are required;
  - `approver` matches `^delegation:`;
  - `status` is `approved`;
  - `waiver` is absent.
- Record level: `intake_sha256` is required when any entry is delegated, whether or not `preferences.toml` exists.

### R3. Validator (`scripts/validate_dossier.py`, `scripts/dossier_structure.py`)

For each entry with `approver_kind: delegation`, add checks; each failure is an error, not a warning:
1. **Registry.** The decision id is registered in the instance (proposed: `references/gfid-delegation.toml`, with
   `id`, `signed`, `expires`, `max_uses`, `conditions_version`). The entry's `date` lies within
   [`signed`, `expires`]. The decision is not revoked on or before that date (proposed revocations file
   `references/gfid-delegation.revocations`, append-only under the existing `--base`/history walk, as the
   counterexample log is today, 293-313, 371-423). `delegation.use` ≤ `max_uses`, and use numbers are unique
   across the instance.
2. **Preference.** The effective `fidelity.delegation` (new D32 setting, default `never`) is `standing`;
   `never` rejects any delegated entry. Model it on `check_preferences` (`dossier_structure.py` 285-333).
3. **Intake.** `intake_sha256` equals `intake_digest` (`dossier_structure.py` 133-139) even when the dossier has
   no `preferences.toml`. Today `check_card_binding` returns early at 147.
4. **Pin.** `toolchain_pin`/`mathlib_rev` must equal the current pin. Today `stamp_warnings` (756-777) only
   WARNs, at 835. A delegated approval never survives a bump.
5. **Evidence.** Both files exist and their hashes match. The back-translation's fixed fields
   (`fidelity-auditor` "Output") read `Independent: yes`, `Drift: none` and `G-AX candidates: none`, with
   `fingerprint` equal to the entry's. The statement review's last round reads `Statement fingerprint: <fp>`,
   `Hidden hypotheses: none`, `G-AX candidates: none` and `Verdict: CLEARED`, reusing `VERDICT` from
   `dossier_structure.py`.
6. **Structure.** The card's `Object logic` is in the registry's classical family (today: `classical-hol`
   only). There is at most one reading (the regex at `dossier_structure.py` 120; at most one `Reading:` value,
   with no variant).
7. **Kernel.** The kernel status when approved is `open` (`proof_integrity.py` 293-294). Since the gate
   re-checks later, require the current status to be `open` or `proved`. `axioms` ⊆ base ∪ {`sorryAx`}, and
   ⊆ base once proved, for the declaration and its `statement_uses`. `approved_axioms` do not count.
8. **Not a re-approval.** The declaration held no approval with another fingerprint at `--base` or in the
   history walk. A re-approval is G-AX (DD-37, `approved_changes` 327-339), so it is Jim's.
9. **G-CX.** No logged counterexample against the declaration lacks a verdict.
10. **Exclusions the instance names.** An optional `exclude_modules` list in the registry (baseAgent: Kevin's
    `AgenticCapital.ZIT*`). The check refuses a declaration whose `module`, or any constant in its
    `statement_uses`, is in an excluded module.
11. **Label (optional; the mathAgents session should decide).** A new canonical label
    `proved, fidelity-delegated` while an entry is delegated. Plain `proved` would then require every entry to be
    `human`, or the delegated entry to carry an operator countersignature field. This mirrors the waived label
    (DD-35) and stops a delegated result from reading as a human-approved one.

Tests: a refusal case for each check, plus the odd-sum record as a positive case once it carries the evidence
files and `intake_sha256`.

### R4. API and CLI

- `mathagents/fidelity.py`: expose `approver_kind` and `delegation` read-only. The line 20 docstring ("approved
  (human)") needs an update.
- No API function or CLI command writes a delegated approval. DD-29 for the API stays as it is (`module.md` 173).
- Optional: `mathagents run gfid_delegation check <slug> <decl>`, a read-only evaluator that prints whether an
  entry would be eligible. It is a shipped reader, so consumers need no checker of their own. It writes nothing.

### R5. Agent and style-rule wording

- `@fidelity-auditor` (`.github/agents/fidelity-auditor.agent.md` 90 at the pin, "never write or suggest a
  fidelity record entry (DD-29)"): **keep.** Add one line to its Output section saying the fixed fields
  `Independent`, `Drift` and `G-AX candidates` are machine-read (D40), so they must be exactly `yes`/`none`
  when they apply.
- The Stage 1 adversarial statement review needs a fixed output form (`Statement fingerprint`,
  `Hidden hypotheses`, `G-AX candidates`, `Verdict`). `@adversarial` is an agentteams governance agent, not a
  mathAgents one. So mathAgents should either specify the form in `docs/kernel-gate.md` and the orchestrator
  duties, or route a request to agentteams. Say which.
- `docs/kernel-gate.md` 107-110 ("That is the G-FID human gate."): add "… or, under a consumer's D40 delegation,
  the operator's standing decision, checked per entry by the validator."
- The style rule "No agent writes a G-FID approval, a G-AX record or a G-CX verdict" (exported to consumers'
  instruction files; baseAgent `.claude/CLAUDE.md` 404 carries it): append "(G-FID: except the orchestrator under
  a signed D40 delegation)".

## What baseAgent does meanwhile

Nothing operational. The baseAgent decision stays unsigned until Jim reviews both drafts. If Jim signs Phase B,
the decision stays inert until a mathAgents release carrying R1-R3 is pinned and synced (`mathagents sync
--write`). Then baseAgent changes its own rule text (proposal section 7) and wires the checker.

## Questions for the mathAgents session

1. Should the delegation registry live in the instance (`references/gfid-delegation.toml`), as proposed, or be
   read from the consumer's signed security log?
2. Should delegated results get the `proved, fidelity-delegated` label (R3.11), or plain `proved` with a
   countersign field?
3. Does `@adversarial`'s fixed review form belong in mathAgents docs or in an agentteams request (R5)?
