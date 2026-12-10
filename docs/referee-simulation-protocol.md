# Referee Simulation Protocol

**Status:** draft, 2026-11-30. The template catalog it uses is specified in
`researchteam/referee/catalog/CONTRACT.md`. The commands named here are `researchteam referee lookup`,
`register`, `harvest`, `attest`, `hash` and `prompt`. The bundled catalog holds the core procedure, the report
layouts, an economics field profile and referee team, and the standards of two economics journals and their
publishers. Every other field, publisher and journal is built on first use and kept in the user's own store.

## What it is

A procedure for simulating the peer review of a manuscript against one journal's standards. A team of agent
personas (an editor, several referees with different perspectives, a citation and claim auditor, and a fairness
reviewer) reads the manuscript and produces referee reports, an editor's letter and one consolidated report.

It is for an author who wants to know what referees at a journal are likely to say before submitting, and for
teaching. It is field-agnostic: the field, the publisher and the journal enter through templates.

## The honest ceiling (read this first: it is binding)

1. **The output is a simulation.** Every report, letter and compiled file says so in its first lines, and says
   that it must not be pasted into a journal's review system or presented as a referee's work.
2. **One model plays every role.** The referees' errors and blind spots are correlated. Agreement between them is
   weaker evidence than agreement between human referees. Every consolidated report discloses this.
3. **It does not predict a decision.** It applies a journal's published standards as captured on a stated date.
   Editors and referees use judgment that no published standard records.
4. **A clean audit means the reports are well-formed and their citations and pointers check out.** It does not
   mean the criticisms are right.

## Standing: which manuscripts may be reviewed

Journals and publishers commonly forbid a referee to put a manuscript received for review into an AI tool. The
publisher template (L2) records each publisher's rule, quoted with its source.

- The protocol reviews only a manuscript that is the requester's own work, that the authors have permitted the
  requester to use in this way, or that is a preprint or a published paper.
- It never reviews a manuscript the requester holds as an invited referee.
- Before a run, the requester states which of these applies. `researchteam referee attest` records the statement in
  the run folder. The run does not start without it, and it stops when the status is a reviewer's duty or unknown.
- The agent does not answer for the requester, and does not infer the status from the file.

## Templates: look before building

The catalog has six layers:

| Layer | Holds |
|---|---|
| L0 | The core procedure of this document, as files a run copies |
| L1 | A field's review culture and its set of referee perspectives |
| L2 | A publisher's rules for reviewers |
| L3 | One journal's standards |
| L4 | Referee personas for a field, and a journal's addendum |
| L5 | Report, decision and consolidated-report layouts |

1. Run `researchteam referee lookup` with the journal, ISSN, publisher, field, article type and review model.
   Copy its result into the run's plan.
2. Use every layer it finds. Never use another journal's L3 in place of a missing one.
3. Refresh a stale L2 or L3: fetch its pages again and show the user what changed.
4. Build only the missing layers, by the two procedures below.
5. Save each new template with `researchteam referee register`. If it would change an existing template, the
   command stops and the user chooses: keep, replace, or save as a new version.

### Building a journal's standards (L3) and a publisher's rules (L2)

Fetch each page, and record its URL, the date and whether it was live or an archived capture:

1. the aims and scope, and any statement on fit for methods outside the journal's core;
2. the guide for authors: review model, desk screening, length, data and code policy, pre-registration, fees,
   exclusivity;
3. the referee guidelines, where the journal or its society publishes them;
4. the publisher's rules for reviewers on AI tools and confidentiality, quoted exactly, with the page each
   sentence comes from and whether the rule covers journals or only books;
5. the recommendation menu, and decision statistics where published;
6. sibling and cascade venues;
7. a checklist of about twenty questions a referee at this journal answers.

Tag every statement `[JOURNAL]`, `[PUBLISHER]`, `[PROFESSION]` or `[SYN]` (your own synthesis). Mark as
`UNVERIFIED` anything not confirmed from a fetched page. Keep exact quotations short and summarise the rest. When a
page refuses the fetch, use an archived capture and give its date (rule F6).

### Building a field profile (L1) and personas (L4)

Work from the field's own sources: society and journal guidance for referees, and the reporting guidelines the
field uses. Record how reports are written, what referees are asked to judge, and which perspectives a full review
needs. A persona states a perspective and a mandate. It contains no criticism of any manuscript (rule F1). For a
humanities field, the sources perspective applies `docs/historical-context-protocol.md` and the terms perspective
applies `docs/term-index-protocol.md`.

## The team

| Role | Task |
|---|---|
| R0, the editor | Desk screen against the journal's fit gate; later, the decision letter |
| R1 to R5, the referees | One perspective each, from the field profile. A field may need fewer |
| R6, the auditor | Fail-closed audit of citations, claims about citations, manuscript pointers and journal-policy claims |
| R7, the fairness reviewer | The authors' advocate: strikes coercive or costly requests and checks that tags are honest |

R6 applies `docs/citation-claim-audit-protocol.md`. That protocol is not restated here.

## The run folder

One folder per run, outside every repository or in an ignored path. All paths are absolute and every write stays
inside it (rule F5).

| Path | Holds |
|---|---|
| `attestation.json` | The standing check |
| `submissionDocs/` | The manuscript as received, read-only |
| `extracted/manuscript.md` | The extracted text. Every line pointer refers to it |
| `extracted/claims-register.md` | Headline numbers, table arithmetic, interpretive claims |
| `standards/`, `team/`, `templates/` | Copies of the catalog templates used, with their versions |
| `references/` | One dossier per referee perspective, with verified citations |
| `inputs/run-prompts.md` | The launch prompts, fixed and hashed before the run |
| `inputs/run-deviations.md` | Every departure from this protocol, dated |
| `inputs/hashes.txt` | The SHA-256 of every input, before and after |
| `reports/`, `audit/` | Referee reports (every version kept), audits, the agreement map |
| `consolidated-report.md` | The compiled output |

## The procedure

1. **Plan.** Write the plan and steps file. Have the plan reviewed adversarially and record what was adopted.
2. **Prepare.** Extract the manuscript. Write the claims register. Copy the templates. Write the dossiers.
   Audit the manuscript's own citations.
3. **Audit the pre-briefing.** If the orchestrator writes a pre-briefing for the referees, R6 audits it before any
   referee reads it. Errata are dated and stay visible (rule F2).
4. **Fix the prompts.** Write every launch prompt into `inputs/run-prompts.md`, one `## <id>` section each.
   Review them for cues about an expected outcome. Fix every input with `researchteam referee hash`. Each launch
   prompt is then printed by `researchteam referee prompt`, never typed by hand (rule F3).
5. **Desk screen.** R0 runs alone and first, with no outcome suggested.
6. **Referees, in two passes.** R1 to R5 run in parallel.
   - *Pass A, blind:* the manuscript, the journal's standards, the referee's own dossier and the perspective part
     of its persona. Nothing else.
   - *Pass B:* the pre-briefing and the editor's question.
   - Every point in a report is tagged `[independent]` (raised in pass A) or `[seeded]` (rule F1).
7. **Audit and fairness review.** R6 audits every report and classes each fix as mechanical or substantive. R7
   strikes coercive requests, checks the tags, builds the agreement map from independent points only, adds up the
   work the requests would cost the authors, and proposes the smallest set that would meet the concerns (rule F7).
8. **Fix round.** Each referee corrects its own report. The orchestrator does not substitute its judgment. The
   first versions are kept. R6 audits again. **If any item stays open, the run is blocked and no decision letter
   is written.**
9. **Decision letter.** R0 writes it from the audited reports. It has at most five binding points and lists the
   requests the editor does not require. For an author's own manuscript it is headed "advice for revision".
10. **Compile and check.** One consolidated report: the verdict at a glance, an action checklist, the letter, the
    audit summaries, and the reports as appendices. Every section the compiler wrote is checked against its
    sources before delivery (rule F4). The inputs are compared with `researchteam referee hash --verify`.

## Rules from observed failures

Each rule answers a failure seen in the first runs of this procedure.

| Rule | Failure | What the protocol requires |
|---|---|---|
| F1 | Personas and a pre-briefing written by the orchestrator loaded referees with criticisms in advance | Two passes with tags. Agreement counts independent points only. Personas carry no criticism |
| F2 | Factual errors in the pre-briefing spread into several referee reports | The pre-briefing is audited before referees read it. Errata are dated and visible |
| F3 | The editor's question was pasted into launch prompts, so referees saw it before the blind pass | Prompts are generated from the hashed prompts file. A deviations log is mandatory |
| F4 | Summaries written by the compiler contained errors | Every compiler-written section is checked against its sources |
| F5 | A relative path created a stray folder outside the run | Absolute paths only. Writes stay in the run folder |
| F6 | Publisher pages refused the fetch | Archived captures with their dates, marked as archived in the template |
| F7 | The referees' requests added up to more new work than the paper contained | R7 computes the total burden and a minimal set. The editor lists what is not required |
| F8 | One model plays every role, so errors are correlated | Disclosure in every consolidated report |

Rules F3 and F5, and the hashing of inputs, are checked mechanically. The others are checked by R6, R7 and the
final consistency check.

## Variants

- **A single referee.** One first-person report with the same extraction, dossiers, audit ledger and standing
  check. There is no agreement map, and the report says that it is one simulated opinion.
- **A second journal for the same manuscript.** Add the new journal's L3 and its addendum to the personas, which
  swaps the standards, the recommendation menu and the venue-fit line. Use a journal-neutral copy of the
  pre-briefing. Referees do not see the first run's reports or outcome. Sibling venues are described in the same
  terms as each other. The first run's complete review is one of the hashed inputs.

## What this protocol does not do

- It does not review a manuscript held under a reviewer's confidentiality duty.
- It does not produce text for submission to a journal as a referee's report.
- It does not verify the requester's attestation.
- It does not replace the citation and claim audit of a project's own deliverables.
