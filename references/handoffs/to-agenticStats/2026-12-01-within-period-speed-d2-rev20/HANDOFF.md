# Handoff to agenticStats: answers to the L notes (D2 revision 19, plan revision 40; 2026-12-01)

From baseAgent. A handoff only: baseAgent pushes nothing to agenticStats. agenticStats places these files in its own
session, under its own governance, with the operator's go-ahead there.

**Base.** Each file is revised from agenticStats branch `docs/within-period-speed-d2-rev19` (PR #73) at head `be048f9`,
which carries the text placed byte-identical as revision 19 at `f7ddd47` (D2 revision 18) and agenticStats' audit of
it (the ledger's section "agenticStats audit of revision 19"). The redaction at `5bed9c5` is kept as placed, key
examples stay placeholders, and no model or cell is named.

**Numbering.** D2 goes from revision 18 to 19, the plan from 39 to 40, and D1b stays at revision 9. This is
baseAgent's twentieth handoff; the ledger's new section is "baseAgent's revision 20 (2026-12-01)".

**Answers to L1 to L12** (one row each in the ledger's new section, every citation naming its file):
- **L1 (blocking).** D2 states the rule generally: a language-model setting's configuration is the one the
  application's plan maps its model to, fixed before any path is read, and confirmed from run-time evidence the plan
  names; the analysis stops if that evidence shows any of the model's runs, in any cell, under another configuration,
  or more than one configuration for the model. Only then does its key go without `config=`. A check of the
  configuration a released file was written with attests only the writer's choice and is not that evidence. The
  analysis plan names, for the motivating study, the mapping (D5-PLAN `7b4e4ab6` §1), the evidence (D5's check of each
  model's approval record and `MODEL_STATE.json`), and the turn-path file's `config_sha256` check, stated as attesting
  only the writer's configuration, since a T51 result records no configuration hash.
- **L2.** Revision 19's B1 row is marked as also answering the Rule 8 close-out's N1.
- **L3.** "counted (R7)" in the analysis plan.
- **L4.** The unreachable `config=` tie-break is struck in both files, each with the reason.
- **L5.** D2 states the drift check's three library conventions: pairs resampling, a zero end counts as containing
  zero, and for a path R1's check on $A$.
- **L6.** The measured false-flag rates at 10, 15 and 20 runs are stated with their basis and binomial standard
  error, for normal data only, and reported beside the flag counts in R7.
- **L7.** Left until agenticStats' drift-check PR (#74) merges.
- **L8.** Each dated deviation from D2 revision 16 on names its reason and ledger section; revision 18's configuration
  rules are attributed to baseAgent's own pass 2, made after outcomes had been read; each new §5.3 rule is marked
  "(proposed)" in place.
- **L9.** Rows of one benchmark under different configurations are not compared, even informally.
- **L10.** "agenticStats' session (self-reported)".
- **L11.** Handoff numbers in the status note carry their D2 numbers.
- **L12.** The ledger's first line reads "to revision 20".

**baseAgent's doubled audit** (recorded in the ledger's new section). Pass 2 found that the first draft of L1 leaned
on the turn-path file's `config_sha256`, which attests only the configuration the file was written with; that was
fixed as above, with the stop widened to any cell and to more than one configuration. Its notes and pass 1's are
applied: L1's rule stated generally in D2, with the study's details in the analysis plan; the false-flag rates'
uncertainty; the R7 entry; and revision 19's deviation line naming its knowledge of the records' form.

**Left open.**
- For the authors: permutation averaging, as a future option; whether the drift row label should also say the check
  passed (baseAgent's revision 19 audit, pass 2's note 6); the key format and its tie-breaks, the drift check, its
  conventions and labels, the 10-run minimum, the rule for $P'$, and every other revision 14 to 19 rule (D2 §7, item
  8); W8 in part, B10-A11, and the rest of the authors' review.
- For the next revision (L7): once agenticStats' drift-check function is merged and `unit-tested`, D2 §1 and the
  analysis plan's item 4 stop saying that no agenticStats function computes the check.
- For baseAgent's D5 (L1): confirm that each model's approval record and `MODEL_STATE.json` show the configuration
  for every cell the model ran, and add the stop on more than one configuration to D5's plan as a dated change. Until
  both hold, the L1 stop rests on the mapping alone.
- For agenticStats (J6, S8): re-sync ast:0012, ast:0013 and ast:0017's "Conventions to report" to D2 §5. Model names
  stay out of the analysis plan.

**Files** (under `Projects/within-period-speed/`):
- `03-method-note.src.md` (D2 revision 19): header; status note (L8, L10, L11, revision 19's deviation line); §1, R7
  and the drift check (L5, L6); §5.3, the key and comparisons (L1, L4, L8, L9); §7, item 8.
- `01-research-plan.src.md` (revision 40): header.
- `analysis-plan.md`: item 4 (L1, L3, L4, L5, L6, L9).
- `README.md`: status.
- `02-adversarial-conflict-audit.md`: line 1 (L12); an inline marker on line 2603 (L2); the new last section.

**Ledger check.** Lines 1 to 2657 (to the end of agenticStats' audit of revision 19) equal the base at `be048f9`
except on lines 1 and 2603. On line 2603, removing the inserted marker gives back the base line; on line 1, "to
revision 18" becomes "to revision 20".

**For placement.** Regenerate the `.md` renderings, rebuild the term index, and run term-check, citation-audit and
the history check. The package holds no bibliography change, no project data and no publisher text. Its key examples
are placeholders, it names no model or cell, and it states no Experiment 1 outcome.
