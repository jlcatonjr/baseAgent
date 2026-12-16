# Survey toolkit: contract

**Status: version 1, frozen 2026-11-23.** Agreed with the first integrating project after two checks and
a line-by-line comparison with its reference implementation (as revision 2 of this contract,
2026-11-19), then frozen once
that project had its S0 and S5 gates signed and had run a stage that writes evidence rows (operator
ruling, 2026-11-21: enumeration alone was not enough). What the freeze changed is listed in section 12.
Open point 1 (the per-study log's folder and the HALT rule, 6.2) was settled on 2026-11-24; nothing version 1
fixed was changed.
From here a change to a shape, rule or command is a new version of this contract, not an edit. The survey
tools of steps A to D (part 1) and F are implemented, first released in researchteam 1.4.0; steps E, G and H
are not yet (status note of 2026-12-11; no rule is changed by it). Step G's offline parts `survey-enumerate` (rounds
recorded by hand and `--closed-list`), `survey-packets` and `survey-quotecheck` are implemented, not yet in a release;
the query-plan runner, held by operator ruling on 2026-12-12, was released from that hold the same day by the ruling
"build both in parallel" after its design note merged, and is implemented as `survey-queryplan`, not yet in a release;
the fetcher, `survey-fetch`, which writes fetch receipts, is implemented as
`docs/design/survey-fetch-receipts.design-note.md` was ruled on 2026-12-12, not yet in a release (13.10) (status note
of 2026-12-12; operator rulings: "Offline parts now; fetch as a design note", the runner held, then "build both in
parallel"; no rule is changed by it). The bibliography explorer's contract 1.1
(section 10, step 2) is implemented since 2026-11-20. The contract ships in researchteam 1.3.0 (operator ruling, 2026-11-19); the tools are
planned for the minor release after it (operator ruling, 2026-11-23).

**Version 2: text of 2026-12-11; the survey tools implement 13.1 to 13.4, 13.6, 13.8, 13.10 and 13.13 (13.13 not yet in a release); 13.5's refusal is unchanged (status note; no rule changed).** Section 13 records version 2 (operator rulings,
2026-12-11) as changes against the numbered sections of version 1. Sections 1 to 12 are version 1's text and
still govern every study whose `schema_version` is `"1"` or `"0"`. Every point of section 13 is ruled
(2026-12-11); none is marked "PROPOSED" any longer.

A *position survey* answers a question of the form "what did the people in this frame hold about X, and
on what evidence". The toolkit is the reusable part of running one: a study specification, the row
shapes, the checks, the gates and the commands. It knows nothing about any topic. It follows a reference
implementation in a derived repository, whose project-specific parts stay there.

Sections: 1 rules; 2 what the toolkit owns; 3 the study specification; 4 row files; 5 plug-ins; 6 gates
and sign-offs; 7 commands and CI; 8 agents; 9 relation to the bibliography explorer; 10 delivery and
order of work; 11 open points; 12 what the freeze changed; 13 version 2. Bucket tables are 4.8.

## 1. Rules that hold everywhere

1. **The specification is the single source.** Every level, cut, tier, rule and file a stage uses is
   named in the study's `study.json`. No tool carries a topic constant.
2. **Fail closed.** A tool that finds a violation exits non-zero and writes nothing. A stage whose
   blocking gate is not cleared refuses to run (section 6).
3. **Nothing is inferred.** No tool matches names to link identities, guesses whether a statement is in
   a person's own words, or fills a missing code. A tool may list *candidates*; a link, a basis and a
   code are always written by a named agent or person and are checked, not derived.
4. **No self-attestation.** An agent never signs a gate, and no tool writes a sign-off. A gate is cleared
   only by the operator's signature over the hash of a manifest of every covered file. Any later edit to
   a covered file un-clears the gate.
5. **Deterministic.** The same inputs give byte-identical outputs. Outputs carry no timestamp. A log row
   carries the date its author gives it; a tool does not read the clock to fill one in. Two exceptions: a
   fetch receipt (4.4), whose fetch time is a fact about the fetch, and the date in a sign-off request,
   which is a field of `agentteams`. The module that writes receipts, `scripts/survey/survey_fetch.py`, is the
   named exemption for receipts (operator ruling, 2026-12-12). The clock test names two exemptions: it and the
   query-plan runner's launcher, `scripts/survey/survey_plan_launch.py`, which holds a run's wall-clock limit
   (section 7). `survey_fetch.py` is also the only survey module that opens a network connection.
6. **Paths stay in the repository.** A path in the specification is relative to the study's folder, or
   to the repository root when it starts with `repo:`. An absolute path, a `..` segment, or a path that
   resolves outside the repository through a link is an error, in a draft as much as in an active study.
   Two paths are the same file when they resolve to the same place, however each is written.
7. **Standard library only.** The tools import nothing outside the Python standard library. Verifying a
   signature needs `agentteams`, which is optional: without it a gate's state is `UNAVAILABLE`, and a
   blocking gate in that state refuses like an uncleared one.
8. **No project data upstream.** researchteam holds the toolkit, an invented example study and tests on
   invented data. A project's specification, codebooks, tables, plug-ins and rows stay in the project.
9. **What a clean run means.** The study is well-formed, internally consistent and, where gates are
   cleared, unchanged since the operator signed. It does not mean that any quotation is accurate beyond
   the locus it was re-found at, that a code is right, or that the frame is complete. A re-found
   quotation is a string that occurs at its locus, and no more than that (5.4).
10. **Folded text.** Where this contract says text is *folded*, it means: decomposed (NFD) with combining
   marks removed, lower-cased, soft hyphens removed, a hyphen followed by white space removed together
   with that white space, and each remaining run of white space made one space, with none at either end.
   *Folded without spaces* removes the white space altogether.

## 2. What the toolkit owns, and what a project owns

| The toolkit (researchteam) | The project |
|---|---|
| The specification's shape and its checks | `study.json` and every file it names |
| Row shapes and row checks (section 4) | The rows |
| The table bucketer and the period rule (4.8) | Bucket tables; any plug-in bucketer |
| Identity candidates, registry build, override handling | The identity source; every link or merge decision |
| Quote re-finding, fetch receipts | The text store and its layout (declared in the specification) |
| Agreement statistics, fail-closed finalising, rollup, the frame | Codebooks; the two coding passes; adjudication |
| Enumeration log and the stopping rule | Query plans, seeds, the rounds themselves |
| Gate manifests, gate status, stage refusal | What each gate covers; the operator's signatures |
| The plug-in interfaces (section 5) | The plug-ins, including any vantage module and vocabulary rule |
| The frame, its passage list, and the projection to the explorer's tables (4.7, section 9) | The results page |

The analysis engine and the results page are a separate workstream in another repository. The toolkit
ends with finalised codes, a rollup, the frame an analysis reads (4.7) and the explorer's input tables
(section 9); `analysis` in the specification is carried, checked only for shape, and covered by gate S6.

## 3. The study specification (`study.json`, version 1)

One JSON file per study, at `Projects/<project>/study.json` unless the project says otherwise. Unknown
keys are an error at every level. `schema_version` is `"1"` or `"0"`, and the two are checked identically.
`"0"` is what a study written before the freeze carries; accepting it means the freeze alone does not
un-clear that study's signed gates. A manifest carries whichever the specification says. Anything that
writes a new specification writes `"1"`. A study is a draft only by its `status`; a file's name never makes it
one. The validator is researchteam's own, written against the standard
library; it is the authority. A JSON Schema file (2020-12) is published beside it as a description for
editors. A shared set of valid and invalid specifications is kept in the tests so the two can be compared
wherever a JSON Schema library is installed; researchteam's own CI does not install one.

Fields marked `?` are optional. `slug` is `^[a-z0-9][a-z0-9_-]*$`. `path` is a string under rule 1.6.

```
{
  "schema_version": "1",                               // or "0", read identically
  "id": slug, "title": string, "question": string,
  "status": "draft" | "active" | "legacy",
  "vantage"?: { "module": Plugin | null, "guide"?: path, "inclusion"?: string | null },     // 5.2
  "vocabulary"?: { "forbidden": path, "exempt_columns"?: [string] },                        // 5.3
  "corpus"?: { "text": path, "works"?: path },                                              // 5.4
  "identity": { "registry": path, "overrides": path, "stop_words"?: path },                 // 4.4
  "unit": {
    "kind": "passage" | "work" | "author",             // passages and works roll up to their author
    "attribution"?: { "file": path, "statuses": [string], "counted_statuses": [string] },
    "passage_attributes"?: [ LevelSet ],
    "rollup_by"?: [string],
    "rollup_types"?: string,                           // a passage attribute key; 4.2
    "exclude_from_rollup"?: { "<passage attribute key>": [string] },                         // 4.2
    "collective"?: { "kinds": [string], "analysis": "apart" | "with-authors" }
  },
  "enumerations": [ {
    "id": slug, "label": string,
    "window": { "from": int | null, "to": int | null },
    "seeds"?: [string], "query_plan"?: path, "log": path,
    "stopping_rule": {
      "kind": "saturation" | "exhaustive-corpus" | "closed-list" | "legacy-unrecorded",
      "rounds_without_new"?: int,                      // >= 1
      "min_new_share"?: number,                        // 0..1
      "note"?: string }
  } ],
  "evidence": {
    "file": path,
    "format": "survey-evidence-0" | "plugin",          // 4.1; "plugin" reads through 5.1
    "reader"?: Plugin,                                 // required when format is "plugin"
    "tiers": [string],                                 // every tier a row may carry
    "counted_tiers": [string],                         // a subset of tiers
    "not_established_tier": string,                    // one of tiers, not counted
    "receipts"?: path,                                 // folder of fetch receipts, 4.4
    "legacy_exceptions"?: path,                        // legacy studies only; 4.1
    "attribute_kinds"?: [string]
  },
  "outcomes": [ {
    "key": slug, "label": string,
    "source": { "kind": "evidence-attribute", "attribute": string }
            | { "kind": "codes", "codes_file": path, "adjudications": path },
    "codebook"?: path,
    "scale": "nominal" | "ordinal",
    "levels": [ Level ],                               // at least 2
    "na_codes"?: [string],
    "missing"?: string,                                // default "NE"
    "merges"?: { string: string },
    "rollup": "single-code" | "mixed-if-conflict" | "max-order" | "any-present" | "none",
    "present_code"?: string                            // required when rollup is "any-present"
  } ],
  "attributes": [ {
    "key": slug, "label": string,
    "kind": "categorical" | "flags" | "period",
    "source_attributes"?: [string],
    "bucketer": Bucketer,
    "levels"?: [string], "flags"?: [string],
    "missing"?: string                                 // default "NE"
  } ],
  "periods": {
    "basis": [ "work_date" | "life_dates" ],
    "cuts": [int],                                     // ascending
    "labels": [string],                                // one more than cuts
    "strata"?: { "<period number>": string }
  },
  "frame_rules": {
    "exclude": [ { "rule": "institutions" | "not-on-question" | "unit-ids" | "id-contains",
                    "values"?: [string], "reason": string } ],       // may be empty
    "change_log": path,
    "post_steps"?: [path]                              // 4.5
  },
  "analysis"?: object,                                 // carried; shape owned by the analysis engine;
                                                       // it may name files by path (see below)
  "signoffs": {
    "ledger": string,                                  // 6.2
    "gates": { "S0" | "S5" | "S6" | "S8": Gate }
  }
}

Level    = { "code": string, "label": string, "order"?: int }
LevelSet = { "key": slug, "label": string, "levels": [ Level ] }
Bucketer = { "kind": "table", "table": path, "match"?: "first" | "all", "fallback"?: string }
         | { "kind": "period" }
         | { "kind": "plugin", "plugin": Plugin, "fallback"?: string }
Plugin   = { "file": path, "attr": string, "version": string }                              // 5.1
Gate     = { "covers": [path], "enforce": "blocking" | "build-only",
             "mode": "prospective" | "retroactive" }
```

**Bounds.** There is at least one enumeration, outcome, attribute and cut, and at least two period
labels. A level set has at least one level, and each `exclude_from_rollup` list at least one value.
`title`, `question`, every path and a plug-in's `version` are not empty. A plug-in's `attr` matches
`^[A-Za-z_][A-Za-z0-9_]*$`. A bucketer carries only the fields of its own kind.

**Checks beyond shape.** Each is an error:

- a key used twice among the outcomes and attributes together; a level code used twice within an outcome;
- `rollup: "max-order"` without `scale: "ordinal"`, or with a level that has no `order`;
- a merge whose source is not a declared level code or NA code (a target may be a new label);
- `cuts` not strictly ascending, or `labels` not one longer than `cuts`; a `strata` key that is not a period
  number from 1 to the number of labels;
- a passage or work study with no outcome whose source is `codes`;
- `counted_tiers` not a subset of `tiers`; `not_established_tier` not in `tiers`, or counted;
- `rollup: "any-present"` without a `present_code`, or with one that is not a level code of the outcome;
  a `present_code` on any other rollup;
- an `exclude_from_rollup` key that is not a `passage_attributes` key, or a value that is not one of its
  level codes; a level code `mixed` in any outcome;
- `rollup: "any-present"` on an ordinal outcome with a level that has no `order`;
- a `rollup_types`, or a `rollup_by` entry, that is not a `passage_attributes` key;
- more than one attribute of kind `period`; an attribute of kind `period` whose bucketer is not of kind
  `period`, or the reverse;
- two frame columns with the same name (4.7). The frame's columns are generated from the keys, so this is
  for example an attribute or outcome named `unit_id`, `author` or `unit_kind`, an outcome named like the
  period's `<key>_num`, a key equal to a `rollup_by` key, or a flag column `<key>_<flag>` or
  `<key>_<missing>` equal to another column;
- `match: "all"` on a bucketer of an attribute that is not of kind `flags`; `match: "first"` or a
  `fallback` on the bucketer of a flags attribute (4.8);
- within an outcome, a level code, an NA code and the `missing` value that are not all different, or any
  of them equal to `mixed`; an attribute whose `missing` value is one of its levels or flags;
- a `|` in a level code of a `rollup_by` level set (4.7);
- in a passage or work study, a `frame_rules.exclude` rule other than `not-on-question`: version 1 does
  not define the other rules over cells (4.7);
- a passage or work study without `unit.attribution`;
- a `saturation` stopping rule without both `rounds_without_new` and `min_new_share`; a
  `legacy-unrecorded` stopping rule in a study whose `status` is not `legacy`;
- a referenced input file that does not exist, unless `status` is `draft`. These may be absent, because
  a stage writes them or they start empty: `log`, `change_log`, `identity.registry`,
  `identity.overrides`, `evidence.receipts`, an outcome's `adjudications`;
- a plug-in (a reader, a bucketer or the vantage module), a bucket table (4.8), the `vocabulary.forbidden`
  file or the `identity.stop_words` file that is not covered by gate S0 (5.1, 5.3). Coverage is judged on resolved
  paths (rule 1.6). (Status note: in a version 2 study S0 must also cover a declared query plan, 13.8, and the
  `fetch_hosts` allow-list, 13.10);
- evidence that cites a fetch receipt when `evidence.receipts` is not declared;
- `evidence.legacy_exceptions` in a study whose `status` is not `legacy`, or naming a file that no gate
  covers;
- a `post_steps` file that no gate covers (4.5);
- a gate that covers no file, or a `covers` path that does not exist, unless `status` is `draft`.

**Changes from the first version of the reference implementation**, each for the reason given. The
reference has since taken them.

| Field | First reference | Here | Why |
|---|---|---|---|
| `evidence.format` | `author-attributions-v1`, `explorer-evidence-1.0` | `survey-evidence-0`, `plugin` | The first is one project's legacy file, read through a reader plug-in that stays in that project. The second name claimed the explorer's 13 columns for a file that has 18. |
| `bucketer.plugin` | `"module.path:attr"` | `{file, attr, version}` | A file path can be confined to the repository, hashed and covered by a gate; an import path cannot. |
| `vocabulary` | a constant in the tools | a file the specification names | The rule is a project's, not the toolkit's. |
| `corpus` | a fixed layout | declared paths | The text store's layout is a project's. |
| `analysis` | fixed fields | an opaque object | Its shape belongs to the analysis engine, which is proposing to replace it. |
| `signoffs.ledger` | the team's decisions log | a per-study log (6.2) | Operator ruling, 2026-11-19. |
| `vantage.module` | a string | a `Plugin` or null | It must be a file gate S0 can cover. |
| `vocabulary.exempt_columns` | every column checked | declarable, default `["quote"]` | Which columns the rule spares is a project's rule. |
| `evidence.tiers`, `not_established_tier` | constants in the row checker | declared | Rule 1.1. |
| `unit.exclude_from_rollup` | one value hard-coded | declared | Rule 1.1. |
| `unit.aggregate_to` | `"author"`, required for passage and work studies | removed | It had one allowed value. Collective bodies are authors of a declared kind, not another aggregate. |
| `outcomes[].held_out` | required, always `true` | removed | A field with one value says nothing. The rule it stood for is stated below. |
| `outcomes[].present_code` | a word fixed in the tool | declared | Rule 1.1. |
| `evidence.tier_map` | a mapping from a project's own states to tiers | removed | No tool read it; rows carry declared tiers directly. |
| `identity`, `evidence.receipts` | fixed file locations | declared paths | Rule 1.1. |
| `frame_rules.change_log` | optional | required | A frame change, or an exclusion a vantage module causes, must have somewhere to be recorded. |

**Outcomes are never analysis inputs.** An outcome is what the study asks about; an attribute is the
background it is read against. The specification keeps them in separate lists, and an analysis must not
use an outcome to form its groups or distances: a specification's `analysis` that names an outcome key
among its grouping attributes is to be refused by the engine that runs it.

`rollup`, `bucketer` and `frame_rules.exclude` are required, as in the reference, so that no tool supplies
a default silently.

**The analysis-engine pin may live in a file of its own.** Every manifest lists the specification first
(6.1), so anything written in `study.json` is covered by every gate, and a new engine release recorded
there would un-clear S0 and S5 although nothing they clear had changed. A study may therefore keep the
pin (which engine, at which commit and release) in a separate file that `analysis` names by path and
that only S6 covers. A study may also keep it inside `analysis`; then every gate moves with it. The
toolkit reads neither: the pin's fields are the analysis engine's (operator ruling, 2026-11-22).
Because `analysis` is opaque, no toolkit check can confirm that such a file exists or that S6 covers it.
That is checked by whoever prepares S6 and by the operator who signs it: a pin file that S6's `covers`
does not list is not cleared by anything (open point 5).

**The period attribute.** A study has at most one attribute of kind `period`. Its `key` names the frame's
two period columns, `<key>` and `<key>_num` (4.7); a study without one gets `period` and `period_num`.
An analysis that stratifies by period names that column.

## 4. Row files

All are CSV, UTF-8, with exactly the columns listed, in this order. A missing or extra column is an
error. An empty cell means "not given"; a tool never treats it as a value.

### 4.1 Evidence (`survey-evidence-0`)

`id, person_id, attribute_kind, value, tier, source_id, citation, locator, quote, url, access, via,
audit, basis, reporter, unit_id, note, downgraded_from`

The first thirteen columns are the bibliography explorer's required `evidence.csv` columns, with the
same meanings. The last five are the survey's; the explorer's contract 1.1 also carries `basis`,
`reporter` and `note` as optional columns (section 9):

| Column | Meaning |
|---|---|
| `basis` | `own` (the person's own words) or `reported` (someone else's account of them) |
| `reporter` | who reports, when `basis` is `reported` |
| `unit_id` | in a passage or work study, the passage or work the row belongs to; or, for a row about the person and not about one passage (life dates, language, office), the row's own `person_id` |
| `note` | free text; on a not-established row, what was tried |
| `downgraded_from` | the value and tier the row had before an audit downgraded it |

Errors:

- columns that are not exactly the eighteen, in order;
- a row in a counted tier without a `quote`, or with neither `citation` nor `source_id`;
- a row in a counted tier whose `basis` is not `own` or `reported`; `reported` without a `reporter`; a
  `reporter` on an `own` row;
- a row in the not-established tier (`evidence.not_established_tier`) with a `quote`, or without a
  `note`. Not-established is a tier of the row; its `value` is free text and is not an outcome code;
- a `tier` not in `evidence.tiers`; an `attribute_kind` the specification does not declare;
- a `unit_id` in an author study, or none in a passage or work study;
- in a passage or work study, a `unit_id` that is neither a unit of the attribution file nor the row's
  own `person_id`; or a row on an attribution unit whose `person_id` is not that unit's attributed
  author;
- an empty or duplicate `id`; a `person_id` the registry does not hold; a `|` in a `person_id` or a
  `unit_id` (4.7);
- text matching the project's forbidden-vocabulary file in any column not listed in
  `vocabulary.exempt_columns` (5.3).

The row checks apply to the whole evidence file whenever it is checked, not only to rows being added, and
none of them is skipped because an optional declaration or file is absent: an `attribute_kind` is checked
against the outcomes and attributes that use it, and a missing registry is itself an error.

**Person-level rows in a passage or work study.** Such a study needs a `unit_id` on every row, and some
rows are about the person, not about one passage. Those rows carry the person's own id as `unit_id`. It
matches no unit of the attribution file, so a coding packet never contains the row, and the frame reads
it as the person's own attribute (4.7).

**Adding rows.** Rows are written as a batch file with the same columns and merged by the row tool. A
batch is checked in full, together with the file it joins, and nothing is appended unless every row
passes. A legacy exception never covers a batch row. Merging into a `plugin` format is the project's own
write path and is refused. A merge also renews the registry's record, and is refused where it could not
(4.4).

**Rule ids.** Each evidence check has an id, which reports use and the exceptions file below is keyed on:

| Rule id | Breach |
|---|---|
| `columns` | the columns are not exactly the eighteen, in order |
| `id-empty` | an empty `id` |
| `id-duplicate` | a repeated `id` |
| `attribute-kind` | an `attribute_kind` that is not declared |
| `person-unknown` | a `person_id` the registry does not hold |
| `unit-id` | a `unit_id` in an author study, or none in a passage or work study |
| `unit-unknown` | in a passage or work study, a `unit_id` that is neither an attribution unit nor the row's `person_id` |
| `unit-person` | a row on an attribution unit whose `person_id` is not the unit's attributed author |
| `id-separator` | a `\|` in a `person_id` or a `unit_id` |
| `tier-unknown` | a `tier` that is not declared |
| `counted-quote` | a counted row without a `quote` |
| `counted-citation` | a counted row with neither `citation` nor `source_id` |
| `counted-basis` | a counted row whose `basis` is not `own` or `reported` |
| `reported-reporter` | a `reported` row without a `reporter` |
| `own-reporter` | an `own` row that names a `reporter` |
| `ne-quote` | a not-established row with a `quote` |
| `ne-note` | a not-established row without a `note` |
| `vocabulary` | forbidden vocabulary in a column that is not exempt |

**Rows that predate the rules, in a legacy study.** A `legacy` study may name a file of exceptions,
`evidence.legacy_exceptions`, with the columns `id, rule`: one line for each existing row and each rule
that row breaks. Rewriting such rows would change the evidence of a study that is already closed.

- A row that breaks a rule fails the check unless that row and that rule are listed. A listed breach is
  reported, with counts by rule, and does not fail.
- `columns`, `id-empty` and `id-duplicate` cannot be listed: without sound columns and ids no row can be
  named.
- Nothing else is excused. A row that is not listed, and so every row added later, must pass in full; a
  listed row that comes to break a further rule fails on that rule.
- A listed exception that no longer applies, because the row was removed or now passes, is an error:
  the file is corrected, so it never claims more than is true.
- The file is the project's, is covered by a gate, and is allowed only when `status` is `legacy`. The
  tool can write a first version from the current breaches for a person to review; it never adds to an
  existing one.
- Every output that rests on the evidence file records how many exceptions it was read with (4.6).

### 4.2 Codes

`unit_id, person_id, outcome, code, pass, coder, basis, reporter, evidence_ids, level, note`

`pass` is `A`, `B` or `final`. `code` is one of the outcome's level codes, its NA codes, or its `missing`
value. `evidence_ids` is a `;`-separated list of evidence ids.

Errors:

- an outcome the specification does not declare with source `codes`; a code outside the allowed set;
- a code other than `missing` without `evidence_ids` or without a `basis`; `reported` without a
  `reporter`;
- an evidence id that does not exist, or that belongs to another person. In a passage or work study,
  belonging is read through the attribution file: a unit's evidence belongs to the unit's attributed
  author;
- two rows for the same unit, outcome and pass;
- a `final` row for a unit that lacks an `A` or a `B` row, unless it comes from an adjudication whose
  `note` begins `missing pass: A, ` or `missing pass: B, ` followed by the reason the pass could not be
  made.

**Adjudications** are a row file of their own, written by the adjudicator:

`unit_id, outcome, code, coder, basis, reporter, evidence_ids, note`

The file is the one the outcome's `source.adjudications` names. Its rows are checked like codes rows, and
`coder` and `note` are required. An adjudication for a unit and outcome on which passes A and B agree is
an error: an agreed code is not changed. Where a pass is missing, the adjudication's `note` begins
`missing pass: A, ` or `missing pass: B, `, followed by the reason.

**Finalising is fail-closed.** Where passes A and B agree, the final row is theirs. Where they disagree,
or where one pass is missing, the final row is the adjudication's, with the adjudication's own coder,
basis, evidence and note. Without one, no final row is written; the tool lists the units and exits non-zero. A single
pass never becomes final on its own. Agreement is reported as raw agreement, Cohen's κ and Gwet's AC1, per outcome, with the number of
units each rests on.

**Rollup** takes passage or work codes to their author:

- only `final` rows count, and only for units whose attribution status is in `counted_statuses`;
- a unit whose passage-attribute value is listed in `unit.exclude_from_rollup` is left out;
- NA codes and the `missing` value are skipped. An author whose remaining codes are all skipped gets
  `missing`. The frame is stricter here and keeps "not applicable" apart from "not established" (4.7);
- an author all of whose units were left out by status or exclusion is not in the rollup. The tool
  reports how many authors that is;
- an outcome whose source is an evidence attribute does not appear in the rollup;
- `single-code`: the one code all remaining units share; more than one is an error;
- `mixed-if-conflict`: the shared code, or the reserved code `mixed` where units differ;
- `max-order`: the code with the highest `order`;
- `any-present`: the outcome's `present_code` if any remaining unit has it. Otherwise, for an ordinal
  outcome, the remaining code with the lowest `order`; for a nominal one, the remaining code declared
  first in `levels`;
- `none`: the outcome does not appear in the rollup;
- results are split by each key in `unit.rollup_by`;
- where `unit.rollup_types` names a passage attribute, the rollup reports beside each outcome the values
  of that attribute among the units behind it (`<outcome>__types`);
- a collective author keeps its `author_kind`.

### 4.3 Attribution (passage and work studies)

`unit_id, person_id, author_kind, work, locator, status` followed by one column per key in
`unit.passage_attributes`, then `basis, note`.

`status` is one of `unit.attribution.statuses`. Only rows whose status is in `counted_statuses` enter a
rollup. `author_kind` is `person` or one of `unit.collective.kinds`; anything else is an error. The
attribution file is checked like any other row file, header included. Each of these is an error, and
none can be listed as a legacy exception, which covers evidence rows only:

- a `unit_id` that is empty, repeated, or equal to a `person_id` the registry holds: that would make a
  passage indistinguishable from a person-level evidence row (4.1);
- a passage-attribute cell that is empty or is not one of the attribute's level codes;
- one `person_id` with more than one `author_kind`;
- a `|` in a `unit_id` or a `person_id`.

The attribution file is written before any evidence row exists, and the registry takes its persons from
it (4.4).

### 4.4 Logs and working files

**Enumeration log** (`enumerations[].log`; CSV, every cell quoted), one row per round:

`enumeration, round, date, method, queries, candidates, new, new_share, new_ids, note`

`round`, `candidates` and `new` are integers; `new_share` is between 0 and 1, to four decimals; `new_ids`
is a `;`-separated list. Each enumeration writes the file its own `log` names. The stopping rule is
computed from these rows only: a study cannot be declared saturated by assertion. A round with no
candidates is refused and not logged: it found nothing, so it cannot count towards a stopping rule.

| `stopping_rule.kind` | Met when |
|---|---|
| `saturation` | each of the last `rounds_without_new` rounds has a `new_share` no greater than `min_new_share`. Both fields are required; there is no default |
| `exhaustive-corpus` | one round is recorded that ran the whole query plan over the corpus |
| `closed-list` | one round is recorded that went through the whole list |
| `legacy-unrecorded` | always, and it is allowed only in a `legacy` study: it records that no log was kept |

(Status note, 2026-12-12; no rule changed.) The enumeration log is not signed. `survey-enumerate` checks its form
and its arithmetic, refuses a `closed-list` row unless the enumeration declares `seeds`, its `candidates` is the
number of distinct seeds and every id in its `new_ids` is a seed, and refuses any row whose `method` begins
`query-plan` unless it is a round the query-plan runner recorded. A hand edit that keeps that form is not detected: the log is not tamper-evident, and what it records
is only as trustworthy as the repository's history of the file.

(Status note, 2026-12-12, the query-plan runner; design note `docs/design/survey-query-plan-runner.design-note.md`,
ruled that day.) `survey-queryplan` records a round that ran the whole query plan over the corpus. It writes a run
record beside the log, `<log stem>.<enumeration>.r<round>.query-plan.json`, and one row whose `method` is exactly
`query-plan plan-sha256:<hex> corpus-sha256:<hex> record-sha256:<hex>`. A row with that prefix is accepted only
when its `method` matches that pattern in full (64 lower-case hex characters per hash), its record exists at the
path built from the enumeration's slug and the round number, has the named hash, names the enumeration's
`query_plan` as its plan, and agrees with the row's hashes, `candidates` and `new_ids`. `exhaustive-corpus` is met
by such a round whose plan and corpus hashes equal the current plan's and corpus listing's; this is checked for
consistency, not re-run, and is reported so. A record and row forged together by direct file edit pass that check;
`survey-queryplan --verify` re-runs the plan and finds them; CI runs it as `--verify --strict` over every study in
`Projects/` whose enumeration declares a query plan (the `survey sign-off` job of `.github/workflows/tests.yml`). A run with no
candidates is refused as above: no record, no row, its counts printed only (operator ruling, 2026-12-12).

**Frame-change log** (`frame_rules.change_log`; JSON Lines), one entry per change to the frame:

```
{ "id": string, "date": string, "reason": string, "results_seen": bool,
  "frame_sha256": string, "n_units": int,
  "added": [string], "removed": [string], "units": [string] }
```

The log is the file `frame_rules.change_log` names. A frame's units are its `unit_id` values in a passage
or work study and its `person_id` values in an author study. In a passage or work study the frame has
one row per cell and its `unit_id` is the cell's id (4.7), so the log records cells, not passages.
`frame_sha256` is the hash of the frame file as it stands after the last post-step (4.5), computed as a
manifest computes a text file's (6.1). The first entry lists every unit as added.
`id` is what a report cites. `results_seen` records whether any coded result had been seen when the change
was made, and is shown wherever the change is reported. The check fails when the current frame's hash
differs from the last entry's: a frame cannot change without an entry.

**Fetch receipt** (one JSON file per receipt, `<evidence.receipts>/<receipt id>.json`):

`url, quote, fetched_at, quote_fold_sha256, status, final_url, content_type, sha256, found, context,
reason, wayback, receipt_id`

`receipt_id` is the first 24 hex characters of the SHA-256 of the URL, a line feed and the quote folded
without spaces (rule 1.10). `context` is at most about 100 characters each side of the quote, with
whitespace collapsed. `sha256`, `context` and `wayback` are absent when the fetch failed; `context` is
absent for a response that is not text; `wayback` is absent when no archive copy was asked for. The fetched
page itself is cached only in a folder the repository ignores, and is never committed. (Status note, 2026-12-12:
receipts are written by `survey-fetch` (13.10). No cache is kept: the page is held in memory for one fetch and
discarded, and the receipt's `sha256` is the record (operator ruling Q8a); no archive copy is asked for, so `wayback`
is always absent (Q6a). No rule is changed by this note.)

**Identity files:**

- the overrides file (`identity.overrides`): `alias_id, target_id, decision, decided_by, reason`. Every
  column is required in every row. `decision` is one of:

  | `decision` | Means | `target_id` |
  |---|---|---|
  | `link` | the project's person is the identity-source person | an id in the identity source; it may equal `alias_id` |
  | `merge` | two of the project's ids are one person | another id of the project |
  | `distinct` | reviewed, and they are different people | the other id, from either side |

  A `distinct` row settles that one pair and no other: a candidate that appears later for the same alias
  is undecided until it has a row of its own. An `alias_id` may have several `distinct` rows but at most
  one `link` or `merge`; a second is an error, and so is a `distinct` row for a pair that is also linked
  or merged. A `merge` or `distinct` row whose `target_id` equals its `alias_id` is an error, and so is the
  same pair and decision given twice; a pair is the same whichever id is written first. The decision is always written, never read off which side `target_id` belongs to. **The
  registry links and merges only from this file**, and a candidate counts as decided only when a row
  names that pair.
- the registry (`identity.registry`, written by the registry tool): `person_id, display_name, identity_id, merged_from`. `identity_id` is the id in the
  identity source.
  - **Where its persons come from.** The evidence file and, in a passage or work study, the attribution
    file. A study can therefore build its registry before its first evidence row, which it must, because
    a row whose person the registry does not hold is refused (4.1). The attribution file is then one of
    the registry's recorded inputs (4.6).
  - **Names.** `display_name` is, in this order: the `display_name` of the identity the person is linked
    to; a name the evidence reader supplies (a `plugin` format may carry one); the `person_id` itself.
  - **After an evidence merge.** The evidence file is a recorded input of the registry, so appending rows
    would leave the registry "not built" (4.6) although its rows had not changed. A merge therefore also
    renews the registry's record, in this way. It refuses unless the registry is built. Before writing
    anything it works out the merged evidence file and the registry that a build over it would give. If
    that registry's rows differ from the present ones (because the overrides, the attribution file or the
    identity source changed since the last build, whatever the batch holds), it stops, writes nothing,
    and says that the registry must be built first. Otherwise it writes the evidence file and then the
    registry's new provenance record, last, so that an interrupted run leaves the registry not built and
    never wrongly current.
- **Candidates.** The registry tool lists possible matches between the project's persons and the identity
  source, each with its kind: `same-id` (the two ids are equal), `exact` (the folded names are equal) or
  `similar` (the names share tokens). A candidate is never a link, whatever its kind: two sources can
  give the same id to different people. The tool may write proposed override rows to a separate file for
  a person to review; it never writes the overrides file.
- `identity.stop_words` names a text file of words left out when names are compared, one per line. It is
  the project's. Without it no word is left out.

### 4.5 Frame post-steps

`frame_rules.post_steps` lists scripts of the project's, run in the order given after the frame is
written. A post-step adds columns to the frame and does nothing else.

- The frame build runs each step. Every later check and stage treats the frame as it stands after the
  last step.
- A step whose output has different units from its input, puts them in a different order, or changes any
  column that was already there, is refused: the build stops and the frame is not written.
- A step is deterministic and follows the plug-in rules of 5.1 on network and clock.
- Running a step runs the project's code, so each step file must be covered by a gate (S6 in the
  reference implementation). While that gate is blocking and not cleared, the frame build refuses to run
  the step.

What the tool does today, in every version: it does not run post-steps. A study that declares any is refused
and no frame is written (13.5).

### 4.6 What every output records

Several rules above say an output "records" something: a gate's state and mode, a plug-in's version, the
number of legacy exceptions. They are all met in one place. Every file a tool writes for a later stage or
a reader has a **provenance record**:

```
{ "output": path, "tool": string, "study": slug, "schema_version": string,
  "inputs": [ { "path": path, "sha256": string } ],
  "gates": { "<gate>": { "state": string, "mode": string, "enforce": string,
                         "manifest_sha256"?: string } },
  "plugins": [ { "file": path, "attr": string, "version": string, "sha256": string } ],
  "legacy_exceptions": int }
```

- A JSON output carries it as its top-level `provenance` field. Any other output (a CSV, a report) has it
  in a file beside it, named as the output with `.provenance.json` added, written in the same run.
- `inputs` lists the files the tool actually read, the specification among them, each as it was read. A
  plug-in file is listed under `plugins` only.
- The record holds no hash of the output it describes: a record inside a file cannot hash that file.
- An output whose record is missing, or whose `inputs` or `plugins` no longer match the files, is treated
  by the next stage as not built, and the stage refuses. Running the earlier stage again writes a new
  record. In a `draft` study the mismatch is reported and the stage runs.
- `gates` lists each gate the stage depends on. A gate the specification does not declare has the state
  `NOT DECLARED`. `plugins` lists each plug-in that was loaded; `legacy_exceptions` is the number the
  evidence file was read with, 0 when there is none.
- It is written as canonical JSON, like a manifest, and carries no date.
- A message on the screen is not a record. Nothing is added to a CSV's own columns for this.

### 4.7 The frame (passage and work studies)

The frame is the table an analysis reads: one row per cell, with its background attributes and its
outcomes. The frame builder writes it from the final codes, the attribution file, the evidence and the
specification. This section fixes the frame of a passage or work study. An author study's frame is not
part of version 1, and the frame tool refuses to run in one (version 2 defines it: 13.13).

**Cells.** A *cell* is one author (a person or a collective) and one value of each attribute in
`unit.rollup_by`. Its `unit_id` is `<person_id>|<value>|...`, in the order `rollup_by` gives; with no
`rollup_by` it is the `person_id`. No `person_id`, `unit_id` or `rollup_by` level code contains `|`
(section 3, 4.1, 4.3), so a cell id reads one way only.

**Counted passages.** The units behind a cell are the rollup's (4.2): the attribution rows of that
author and those `rollup_by` values that have no value listed in `unit.exclude_from_rollup` and whose
status is in `counted_statuses`. Everything below that speaks of a cell's passages means these.

**Columns**, in this order:

`unit_id, author, <each rollup_by key>, unit_kind, <period key>, <period key>_num, <attribute columns>,
<outcome columns>`

| Column | Value |
|---|---|
| `author` | the cell's `person_id` |
| `unit_kind` | the author's `author_kind` (one per person, 4.3) |
| `<period key>`, `<period key>_num` | the period's label as declared in `periods.labels`, and its number from 1; both the missing value when no year places the cell |
| a categorical attribute | one column, `<key>`: a declared level, or the missing value |
| a flags attribute | one column per flag, `<key>_<flag>`, `1` or `0`, in the order `flags` gives; then `<key>_<missing>`, `1` when no value maps to any flag and `0` otherwise |
| an outcome | one column, `<key>`, for each outcome whose source is `codes` and whose rollup is not `none`, in the order declared |

Attribute columns follow the order of `attributes`. The attribute of kind `period` is not repeated among
them: it is the period column. The missing value of an attribute or of the period is the attribute's
`missing` (default `NE`); a study with no period attribute uses `NE`.

**Outcome cells.** The value is the outcome's declared rollup (4.2) over the final codes of the cell's
passages, with one difference:

| The cell's final codes for the outcome | Frame value |
|---|---|
| none, or NA codes only | empty |
| at least one `missing`, and no level code | the outcome's `missing` value |
| at least one level code | the rollup of 4.2 over them: a level code, or `mixed` for `mixed-if-conflict` |

An empty cell says the question did not arise; `missing` says it arose and was not established. The
rollup of 4.2 writes `missing` for both, because it reports per author what is established. An NA code
never appears in a frame. A final code that is not a level code, an NA code or the `missing` value of
its outcome is an error. A passage with no final code at all counts as "none" (open point 4).

**The period.** A year is sought by each entry of `periods.basis` in turn (4.8 says how a year is read
from a value):

- `work_date`: the evidence rows in counted tiers whose `attribute_kind` is `work_date` and whose
  `unit_id` is one of the cell's passages. Each gives a year or none. If the years found all fall in one
  period, that is the cell's period. If they fall in more than one, or none is found, the next basis is
  tried. A person-level `work_date` row is not used.
- `life_dates`: the person-level rows (4.1) of that `attribute_kind` in counted tiers. If they give a
  year, its period is the cell's.

If no basis places the cell, both period columns hold the missing value.

**Attribute evidence.** An attribute's values are the `value` cells of the author's rows in counted tiers
whose `attribute_kind` is one of its `source_attributes` and whose `unit_id` is either the person's own
id (a person-level row) or one of the cell's passages, in the order of the evidence file. They are
bucketed by the attribute's table (4.8). A categorical attribute with no value at all gets the missing
value. A plug-in bucketer is refused in a frame, and nothing is written (open point 6).

**Cells that are not on the question.** Where `frame_rules.exclude` declares the rule
`not-on-question`, a cell whose outcome columns are all empty is left out of the frame and written to
`<frame>.dropped.csv` (`unit_id, rule, reason`), so that it can still be inspected. Without the rule the
cell stays in the frame. The other exclusion rules are not defined over cells in version 1 (section 3).

**How the files are written.** The frame, the dropped list and the passage list are CSV with every cell
quoted, lines ending in LF, and rows in ascending code-point order of `unit_id`. The passage list is the exception: its rows are in the order of
the evidence file. The frame-change log's `frame_sha256` is taken from the
frame file (4.4).

**Checks.** Every cell is checked before anything is written: each value is one its column allows, each
`unit_id` is unique, and every column is present. On any breach nothing is written and the breaches are
listed. The finalised codes must be current (4.6). The frame's provenance record lists gates S5 and S6.
Post-steps (4.5) run after these checks.

**The passage list.** A second output of the same tool, for a reader who wants to see what stands behind
a cell. One row per evidence row whose `unit_id` is an attribution unit, counted or not:

`unit_id, passage_id, evidence_id, person_id, attribution, counted, not_counted_reason`

`unit_id` is the cell the passage belongs to, or would belong to if it were counted; `passage_id` is the
passage's own unit id; `person_id` is its attributed author; `attribution` is its status; `counted` is
`true` or `false`. A row that is not counted gives the first reason that applies, in this order:

1. `tier-<tier>`: the row's tier is not counted (`tier-blank` for an empty tier);
2. `excluded-<attribute>-<value>`: `unit.exclude_from_rollup`, the first key that applies in the order
   the specification gives;
3. `attribution-<status>`: the passage's status is not counted (`attribution-blank` for an empty one);
4. `not-on-question`: the cell was dropped.

A reason is a label to show, not a field to take apart. Person-level rows are not listed.

### 4.8 Bucket tables and years

**A bucket table** (`bucketer.kind: "table"`) is a CSV with the columns `field, pattern, unless, bucket,
note`, read from the top:

| Column | Meaning |
|---|---|
| `field` | the `attribute_kind` the row looks at, or `*` for any |
| `pattern` | a regular expression searched in the folded value (rule 1.10, spaces kept) |
| `unless` | optional; the row does not fire on a value this also matches |
| `bucket` | the level or flag the row assigns |
| `note` | why the row exists; required |

An empty table, other columns, a row without `pattern`, `bucket` or `note`, and an expression that does
not compile are errors. A table is the project's. It decides values an analysis reads, so it must be
listed in the `covers` of gate S0.

- `match: "first"` (the default, for a categorical attribute): rows are tried in order, and the first row
  that fires on any of the values decides. If none fires, the result is the bucketer's `fallback`, or the
  attribute's missing value when no `fallback` is declared.
- `match: "all"` (for a flags attribute, and only there): every row that fires adds its bucket; the
  result is the set of buckets, and a flag is `1` when it is in the set. There is no fallback: an empty
  set is what `<key>_<missing>` records.

**A year** is read from a value like this, for the period rule:

- From one value: for `work_date`, the first run of three or four digits that is not part of a longer
  number; for `life_dates`, the largest such run. Where a value has no such run, for either basis, a
  stated century ("4th c.") gives its middle year (350). Two-digit and negative years are not read. A
  value that yields no year places nothing.
- From several values: for `work_date`, each value gives its own year, and 4.7 says how a cell's years
  combine. For `life_dates`, the largest year among the values is the person's.
- A year `y` is in period `i`, counted from 1, when `i - 1` of the `cuts` are less than or equal to `y`:
  a year equal to a cut begins the later period.

## 5. Plug-ins

### 5.1 Common rules

A plug-in is a Python file in the project's repository, named in the specification as
`{ "file": path, "attr": string, "version": string }`.

- The toolkit loads the file by path. It does not import by module name and does not search `sys.path`.
- **Every plug-in file must be covered by gate S0.** A specification naming one that is not is invalid.
  Loading a plug-in runs the project's code, so it is cleared the same way the specification is.
- A plug-in's result depends only on its arguments and on the files the specification names. It may
  keep what it has read from those files, but nothing else between calls: a value that varies per call,
  such as a person's year, is passed as an argument. There is no separate initialisation step. It makes
  no network request and writes no file.
- `version` is recorded in every output the plug-in contributes to (4.6).
- No tool calls anything in a plug-in file except the object its `attr` names.

Three kinds exist: an evidence **reader** (`evidence.reader`: yields rows in the 4.1 shape from a
project's own format), a plug-in **bucketer** (`bucketer.kind: "plugin"`: maps a unit's source values to a level)
and a **vantage** module (5.2).

### 5.2 Vantage (optional)

A study may be read from a declared standpoint: a project's own review of who the people in the frame
are, relative to that standpoint. The toolkit takes no position on any such review and holds none. With
`vantage.module` null or absent, identities are the persons the project's own rows name, as the registry records them, the candidate
search of 4.4 compares those persons with one another, and every person
is included.

The vantage plug-in's `attr` names an object with two functions:

```
identities() -> iterable of { "person_id": str, "display_name": str, "aliases": [str] }
included(person_id: str, rule: str) -> (bool, str)     # the specification's vantage.inclusion; a reason
```

`identities()` is the repository-wide identity source. `included()` applies `vantage.inclusion`; the
reason is recorded beside every exclusion it causes, in the frame-change log.

There is no name-lookup or review-status function. Matching a name to an identity is the candidate search
of 4.4, which the toolkit does over `identities()`, and no stage needs a review status.

### 5.3 Forbidden vocabulary

`vocabulary.forbidden` names a text file of regular expressions, one per line, with `#` comments. They
are matched without regard to case against the folded text of a cell (rule 1.10). The row
checks apply them to every column except those in `exempt_columns`, which defaults to `["quote"]`: a
quotation is reported as it stands. A project that wants quotations checked as well declares an empty
list. The file is the project's and must be covered by S0. Without it no vocabulary check runs.
researchteam ships no pattern.

### 5.4 Corpus

`corpus.text` and `corpus.works` name the folders of the project's text store, which the quote re-finder
and the query-plan runner read. The tools read only what is listed here, and a tool that needs the
corpus refuses to run when it is not declared; there is no default location.

- **Text:** one JSON Lines file per work, `<text>/<work slug>.jsonl`. Each line has `locus_id`
  (`<work slug>#p<N>`) and `text`. Other fields are ignored.
- **Works:** one JSON file per work, `<works>/<work slug>.json`, with `author`; `stored_language`
  (ISO 639-3), or `language` when that is absent; and `publication.composition.year` or `.date`, each a
  scalar or `{ "value": ... }`, of which the first integer is taken.
- A `locator` of the form `<work slug>#p<N>` is a text-store locus. The quote re-finder looks for the
  quotation in that line. A row with any other locator is checked against the fetch receipt for its
  `url` and quote.
- A row in a counted tier whose quotation cannot be re-found, at a locus or in a receipt, is an error in
  a `draft` or `active` study. In a `legacy` study it is reported and counted, and is not an error: rows
  that predate receipts cannot be made re-findable.
- **What a re-find proves.** That the string occurs at the locus. It does not prove that the string is
  one author's continuous text. Where a page was set in columns and its stored text interleaves them, a
  span that runs from one column into the other is still a substring of the locus and is re-found. The
  first project found such spans in its first run and repaired each by hand to a single column.
  Whoever writes a quotation reads it at the locus (section 8); the re-finder does not stand in for that.

**The re-finder's wider comparison.** This paragraph adds to 5.4 and changes no
sentence above or in rule 1.10. Rule 1.10's fold stays as it is, because receipt ids and quotation hashes are
computed with it. To decide only whether a quotation occurs at its locus, the re-finder compares with rule 1.10's
fold first and, where that does not match, with a wider fold: rule 1.10's fold, then the long s (U+017F) made `s`
(operator ruling, 2026-12-12: the long s is a separate comparison fold), and, not ruled (the tool's choice), `æ` made `ae`, `œ` made `oe`, and the Latin presentation-form ligatures U+FB00 to U+FB06 made `ff`, `fi`, `fl`, `ffi`,
`ffl`, `st` and `st`. It reports, for each quotation, whether the match needed the wider fold. The wider fold is used
for nothing else, with one exception (amended by operator ruling, 2026-12-12): the query-plan runner searches each
locus in the wider fold as a second reading and counts the hits found only there separately, per query and per
pattern, in its run record. A fetch receipt's `found` stays on rule 1.10's fold. A suspected splice across interleaved columns may be reported beside a quotation that was found;
a quotation that is not a substring of its locus under one of the two folds is never accepted.

## 6. Gates and sign-offs

### 6.1 Gates

| Gate | What it clears | The stage that refuses without it |
|---|---|---|
| S0, study specification | the specification and the files it declares, including every plug-in, the vocabulary file and the stop-words file | enumeration |
| S5, codebooks | the codebooks and shared coding rules | building coding packets |
| S6, analysis plan | the analysis plan or code, and the analysis-engine pin when it is a file of its own (section 3) | analysis (in the analysis engine) |
| S8, publication | the report and the page | building the report and page |

There is no S1 to S4 or S7 gate. This contract requires S0 enforcement before the enumeration tools are
moved, and leaves S6 and S8 to the tools that run those stages.

A **manifest** is one JSON object:

```
{ "kind": "survey-signoff", "gate": string, "project": string, "mode": string,
  "schema_version": string, "files": [ ... ] }
```

- `files` lists the specification first, then the gate's `covers` in the order declared, with repeats
  removed. Each entry is exactly `{ "path": ..., "sha256": ... }`: the repository-relative path as
  declared, with forward slashes, and the lower-case hex SHA-256 of the file's bytes after the next rule.
- It is written as canonical JSON: keys sorted, no whitespace, UTF-8, and one trailing line feed.
- A text file is hashed with each CRLF replaced by LF; any other file is hashed as it is. A file is text
  by its suffix alone, matched case-sensitively: `.json .jsonl .csv .tsv .md .txt .py .R .sh .yaml
  .yml`.
- The gate's identity is the SHA-256 of the manifest file's bytes, the line feed included. Every command
  that shows a gate's hash shows this one.

These are fixed because any difference changes every manifest hash and so un-clears every signed gate.

A gate is in one of three states: `CLEARED` (a valid signature exists for the current manifest hash),
`UNCLEARED`, or `UNAVAILABLE` (signatures cannot be verified here, or the log's folder or a log whose HALTs
bind it cannot be read or is malformed; 6.2). A gate whose files have changed
since a request was made is `UNCLEARED` whether or not signatures can be verified.

A stage whose gate the specification does not declare refuses to run, except in a `legacy` study, where
the stage runs and its output records that the gate is not declared (4.6).

| `enforce` | `CLEARED` | `UNCLEARED` or `UNAVAILABLE` |
|---|---|---|
| `blocking` | the stage runs | the stage refuses, exit non-zero |
| `build-only` | the stage runs | the stage runs, and its output records the gate's state and mode |

`mode: "retroactive"` records that a gate was signed after the work it covers was done. It is written
into the manifest and carried into every output that depends on the gate (4.6), to be shown to the reader.

### 6.2 Sign-offs

- A sign-off is an operator-signed clearance made with `agentteams`, with scope
  `survey-signoff/<gate>/<study id>` and action `<scope>:sha256-<manifest hash>`.
- **It is recorded in a per-study log beside the manifests, not in the team's security decisions log**
  (operator ruling, 2026-11-19). A study gate is a research clearance for one study. Keeping it out of
  the team's log means a repository does not have to migrate that log to signed rows in order to run a
  study. `signoffs.ledger` names the log's folder: `agentteams-clearance:<path>`.
- The toolkit builds the manifest and prints what the operator must sign. It never signs. The operator
  signs from a trusted `agentteams` install outside every agent's write root, with one handoff script.
- Verification uses the team's approver list and verify keys. A signature by a key not on the list does
  not clear a gate.

**The log's folder** (settled 2026-11-24, closing open point 1; section 7 calls it the *ledger*).
`agentteams` 1.3.0 documents and tests this pattern as a *gates-only team dir* (its API reference,
"Workspace privilege scoping", section "Gates-only team dirs for sign-off rows"; its changelog for 1.3.0,
issue #578). The folder that `signoffs.ledger` names holds this, and nothing an agent team would run:

```
<path>/references/
  agent-privilege.json            makes the folder a team dir; may declare "parent_team"
  security-decisions.log.csv      with the signature columns, so every authorizing row must be signed
  authorized-verify-keys/         the operator's <key_id>.pub.pem
  security-approvers.txt
```

- `<path>` is a path under rule 6 of section 1: relative to the study's folder, or to the repository root
  when it starts with `repo:` (`agentteams-clearance:repo:.github/survey-gates`). It lies inside the
  repository the study is in, and no component of it is a symbolic link. A log kept outside the repository
  would not see the team's HALTs (below).
- **A sign-off row is an Ed25519 row.** A row clears a gate only when its `sig_scheme` is `ed25519`, its
  `key_id` names a key file in the folder's `authorized-verify-keys/`, and its author is on the folder's
  approver list. The row judged is the one `agentteams` uses, the latest decision that matches the action;
  an earlier Ed25519 row behind a later row of another kind does not count. `agentteams` also accepts a row signed with a shared secret
  (`AGENTTEAMS_DECISION_SIGNING_KEY`), which needs no operator key; the tools do not count such a row.
- **No waivers.** `agentteams` accepts a matching waiver in place of a valid signed row. A
  `references/security-waivers.log.csv` in the folder is an error, and the gate is `UNAVAILABLE` while it
  is there.
- **Where the keys and the approver list live** (operator ruling, 2026-11-24). They are the team's. Where
  the repository's own team directory has an approver list that names at least one approver, or at least
  one verify key, the folder's list names the same approvers and the folder's keys are the same files, and
  a difference is an error. A team directory with only the comment-only list `agentteams` generates, or
  with no key file, has neither; the folder is then the only place they live.
- **What a sign-off proves, and what it does not.** The folder is inside the repository, so whoever can
  write there can add a key and an approver. A cleared gate proves that the manifest was signed by a key
  that was in the folder when the gate was checked, by an author on the list as it then stood. It does not
  prove who put the key there. A change to the folder's keys or approver list is therefore made only by a
  reviewed pull request, as a change to the team's own trust roots is, and a repository that can protect
  paths from agent writes protects this folder. The tools cannot check that rule: it holds as far as the
  repository's branch protection does. A trust root outside the repository is open point 7.
- The operator signs with `agentteams --sign-decision <spec> --output <path>`, with the decision key file
  that `AGENTTEAMS_DECISION_ED25519_KEYFILE` names, and the tools verify with
  `agentteams --check-clearance <scope> --clearance-file <manifest> --output <path>` (or the function behind
  it), which reads the PASS in this folder. The handoff script never exports
  `AGENTTEAMS_DECISION_SIGNING_KEY`: it applies to a whole process and makes every decisions log that
  process touches signing-active, the team's included.
- "Scope" here is the name a clearance is checked under, not the row's `scope` column. A row is matched by
  the action it reviewed; its `scope` column may be empty, and one that is not empty must list the action.
- A check spends nothing. A sign-off holds for exactly the manifest bytes it names until those bytes
  change, a HALT stands, or a later row for the same action is not a valid PASS (a conditional verdict
  with a condition still pending, or a PASS marked consumed). When the operator's key is replaced and the old key file is removed from the
  folder, every sign-off made with it stops clearing until it is signed again.

**HALT.** The log has no HALT authority of its own. A sign-off does not clear a gate while an unretracted
HALT stands on its scope or its action, or on `survey-signoff` or `survey-signoff/<gate>`, in any of:

- the log itself;
- the decisions log at each generated team location under the repository's root (`.claude/agents`,
  `.github/agents`, `.codex/agents`, `.goose/recipes`, `.grok/agents`), whether or not the folder names
  it. These are fixed places under each directory that encloses the folder and holds a `.git`; the tree
  is not searched, so a checkout of another repository kept below the study's is not read;
- the team directory that the folder's `agent-privilege.json` declares as `parent_team`, a path relative to
  the repository root. A repository whose governing team is not in one of the generated locations declares
  it; without the declaration that team's HALTs would not bind.

A HALT is matched by the action its row reviewed, never by a `scope` column: a HALT on some other action
does not bind a sign-off. `agentteams` matches the
scope and the action; the two shorter names are the tools' own check, because `agentteams` does not let a
shorter name bind a longer one. Each log is read under its own rules: an unsigned HALT binds, and a
retraction counts only where it is valid in its own log. The check fails closed. A log that cannot be read
or parsed, a team directory reached through a symbolic link, or a `parent_team` that is absolute, leaves
the repository, is not a team directory, names the folder itself or declares a parent of its own, leaves
the gate `UNAVAILABLE`, never `CLEARED`.

This behaviour is `agentteams` 1.3.0's. An older `agentteams` reads only the folder it is given, so a
HALT in the team's log would not bind. The sign-off tools therefore require `agentteams` 1.3.0 or later
and report every gate as `UNAVAILABLE` with an older one.

## 7. Commands and CI

Bridge commands, each taking a project:

| Command | Does |
|---|---|
| `survey-validate` | checks the specification, every row file present and the ledger's folder (6.2); writes nothing |
| `survey-status` | prints each gate's manifest hash, state, `enforce` and `mode`. It exits 0 whatever the states are, and non-zero only when a specification, manifest or ledger is malformed; refusing is a stage's job |
| `survey-manifest <gate>` | writes the gate's manifest and prints what the operator signs |
| `survey-registry` | builds the identity registry; lists candidates; applies recorded overrides |
| `survey-rows` | checks a batch of evidence rows and merges it into the evidence file, renewing the registry's record or refusing where it could not (4.1, 4.4) |
| `survey-enumerate` | records an enumeration round; reports the stopping rule (needs S0) |
| `survey-queryplan` | runs an enumeration's query plan over the corpus and records the round (needs S0 to cover and clear the plan); `--verify` re-runs and compares |
| `survey-packets` | builds blind coding packets for passes A and B (needs S5) |
| `survey-agreement` | reports agreement between passes A and B |
| `survey-finalize` | writes final codes, fail-closed (4.2) |
| `survey-rollup` | rolls final codes up to the author |
| `survey-frame` | writes the frame of a passage or work study, and its passage list (4.7). It refuses in a version 1 author study (a version 2 author study's frame: 13.13) |
| `survey-quotecheck` | re-finds each quotation at its locus or against its fetch receipt |
| `survey-fetch` | writes the fetch receipts a row cites and lacks; a dry run without `--network`; needs S0 cleared (13.10) |

A later version may add commands. The explorer projection (section 9) and the query-plan runner
get theirs when those tools are written. (Status, 2026-12-11: the projection is written, as
`survey-explorer`, for explorer contract 1.1. Status, 2026-12-12: the query-plan runner is written, as
`survey-queryplan`, to the design note `docs/design/survey-query-plan-runner.design-note.md` and its rulings of that
day. It requires gate S0 to be declared, to cover the query plan and to be `CLEARED` in every study version
(stricter than other gated stages: a `build-only` S0 and a legacy study's undeclared S0 are refused too), and it
reads the plan's bytes once, checks them against S0's cleared manifest and parses those bytes. Its matching runs in
a child process under a wall-clock limit held by a separate launcher module, one of the two exemptions the clock test names (the other is `survey_fetch.py`, 13.10)
(rule 1.5 is otherwise unchanged); a killed run writes nothing. No rule is changed by these notes beyond 4.4's
status note and 5.4's amendment.)

**CI.** `survey-validate` fails the build on any error. Gate state is *reported* and never fails a pull
request: an unsigned gate is the normal state while work is being prepared. A malformed manifest or
ledger does fail.

## 8. Agents

Seven roles, each with a declared tool grant. They are rendered into a derived repository by
`agentteams` from the project brief; none is written by hand.

| Agent | Writes | Never |
|---|---|---|
| `@study-designer` | the draft specification, codebooks, query plans | signs; edits a file a cleared gate covers without saying the gate will un-clear |
| `@source-enumerator` | enumeration rounds and their log | declares saturation; adds to the frame outside the log |
| `@identity-resolver` | identity overrides, each with a reason | links on a name match alone |
| `@profiler` | evidence rows | codes; writes a quotation it did not read at the locus |
| `@position-coder` A and B | one coding pass each, from a blind packet | sees the other pass, the other coder's notes or the rollup |
| `@adjudicator` | adjudications, for disagreements and for units where a pass is missing | changes a code on which A and B agree |
| `@results-writer` | the report, from finalised codes | states a result that is not in the rollup |

Their grants, and the hook or check that enforces each "never", are fixed when the agents are added, with
`@security` review. That is after the tools, and not in version 1.

## 9. Relation to the bibliography explorer

The explorer displays people, evidence and sources; the toolkit produces them. The join is a projection:

- **Evidence:** the first thirteen columns of 4.1 are the explorer's required `evidence.csv` columns.
  The projection drops
  `unit_id`, writes one explorer row per survey row, and appends a row's `downgraded_from` to its `audit`
  text, labelled as such.
- **`basis`, `reporter`, `note`:** explorer contract **1.1** (2026-11-20) carries them as three optional
  `evidence.csv` columns with these names, shown beside each piece of evidence. The projection copies
  them as they are; they are never folded into `via` or `audit`. A project must take the explorer's
  exporter and component at 1.1 or later before it projects rows that have a `reported` basis: a 1.0
  exporter refuses the columns, and showing a reported statement without saying so would misstate it.
- **Codes:** the explorer's `codes.csv` is one row per person and code key, and, for a study that declares
  `unit.rollup_by`, per split (9.1, rule 7). It is generated from the rollup, never
  written by hand; `established` is false for the outcome's `missing` value.
- **Persons:** display names come from the registry, which is also what writes the explorer's
  `persons.csv`.
- **Passages:** the passage list of 4.7 is what explorer contract 1.2 reads as `passages.csv` to show, under
  each piece of evidence, the passages behind it and why any was not counted. Its columns are fixed here;
  the projection writes it as 9.1, rule 11 says.

The projection is toolkit code: it is written in researchteam with the row tools (section 10, step 5),
not in each project.

### 9.1 Rules of the projection (operator ruling, 2026-12-11)

The points above leave six things unsaid. The operator ruled them on 2026-12-11, as `survey-explorer`
implements them for explorer contract 1.1. They add to this section and change nothing above.

1. **`explorer.json` is the project's file.** The projection does not write it. It reads the file from the
   output folder and lists it among each record's inputs (4.6); a missing file, or one that is not a JSON
   object, is refused.
2. **Tiers must agree.** Each tier the study declares must be in the explorer's `vocab.tiers`, with
   `establishes` equal to whether the study counts that tier. Otherwise the projection refuses
   (`explorer-tier`, `explorer-tier-establishes`): a mismatch would change what the explorer shows as
   established.
3. **Periods are matched by label and years.** A survey period maps to the established explorer period with
   the same label, whose years must equal the survey's cuts (4.8). A person no year places goes to the
   explorer's single unestablished period. No match or more than one match, different years, or, when some
   person is unplaced, no single unestablished period, is refused (`explorer-period`, `explorer-period-years`,
   `explorer-period-unplaced`). A person's period is worked
   out by the frame's rule (4.7).
4. **A merged id's evidence is its person's.** Evidence for an id that the overrides merge is written under
   the person it was merged into, as the rollup and the frame already count it.
5. **`mixed` is established.** A rolled-up `mixed` value is written with `established` true, and its
   `evidence_ids` are the evidence of that person's final rows for the outcome, on counted passages, that
   hold a level code (NA codes and the missing value left out). For any other established value the ids are
   those of the same rows whose code is that value; the missing value has none. `<outcome>__types` has no explorer 1.1 column and is
   not carried.
6. **The records list gate S5**, the gate of the final codes and the rollup. As for the rollup, the gate's
   state is recorded and not enforced.

The operator ruled five more on 2026-12-12, which `survey-explorer` implements for explorer contract 1.2.
They change rule 5's last sentence only in that 1.2's `codes.csv` has `split` and `rollup_rule`.

7. **Split rows (operator ruling, 2026-12-12).** A study that declares `unit.rollup_by` is projected: each
   rollup row gives one code per outcome, with `split` written as `key=value`; several keys are joined with
   `;` in the order `unit.rollup_by` declares them. A study without `rollup_by` writes an empty `split`.
8. **`rollup_rule` (operator ruling, 2026-12-12)** holds the outcome's declared rollup rule name and is
   written on every rolled-up code row of that outcome, not only on `mixed`.
9. **A split row's evidence (operator ruling, 2026-12-12)** is rule 5 restricted to that person's counted
   passages with that split value.
10. **The attribution map (operator ruling, 2026-12-12).** The study's own statuses (4.3 `status`) are mapped
    to the explorer's `secure`, `disputed`, `spurious` by `attribution_map` in the project's `explorer.json`
    (`{ <status>: <one of the three> }`; explorer contract section 3). A stray entry is an error in both tools:
    a value outside the three is refused (`explorer-attribution-map`), and the map must cover the study's
    attribution statuses: a declared status (`unit.attribution.statuses`) or a status a written row would
    carry that the map does not hold is refused (`explorer-attribution-unmapped`), and so is a key that is not
    a declared status (`explorer-attribution-map-key`).
    Not ruled; the tool's choice: the map is required wherever `attribution` is written, and identity is not
    assumed, even for a study whose statuses are already the three values. Not ruled; the tool's choice:
    without the map no `attribution` is written (`evidence.csv` has no `attribution` column and
    `passages.csv` is not written), and if a `passages.csv` or its provenance record from an earlier run is
    in the output folder, the run is refused before any write (`explorer-passages-stale`): the stale file must
    be removed by the user, and the tool never deletes it.
11. **Passages, `counted` and merged ids (operator ruling, 2026-12-12).** With the map, the projection writes
    `passages.csv`: the passage list of 4.7 (its seven columns, as `survey-frame` builds it), with a merged
    `person_id` written as the person it was merged into, as rule 4 does for evidence, and `attribution`
    mapped. `evidence.csv` carries `counted` and `not_counted_reason` from the same passage list
    (`passage_reason`), and `attribution` through the map. The person check is kept, with the projection
    mapping merged ids. Not ruled; the tool's choice: a person-level row, which the passage list does not
    list, leaves the three empty; a passage whose author differs from its evidence row's person is refused
    (`explorer-passage-person`), as the explorer would refuse it; and the frame's refusals (a bucket table
    that cannot be read, a cell that breaks the frame's checks) apply even without a map, since the passage
    list is built with the frame. Not ruled by the operator; the tool's fail-closed choice: a split value
    (rule 7) that contains `;` or `=` is refused before any write (`explorer-split-value`), since the split
    string could not be read back unambiguously.

Among its other refusals (the command's own description lists them all), the projection refuses, and writes
nothing, for a version 1 author study (version 2: 13.13), and for an evidence row that
the explorer would reject (an empty value; neither `source_id` nor `citation`). It also refuses a rollup that
is not current, a registry person with no `author_kind` (`explorer-person-kind`), and an established code
with no evidence (`explorer-code-evidence`).

## 10. Delivery and order of work

The toolkit is part of the scholarly profile and reaches a derived repository through
`researchteam update`, like the term index. It never touches a project's `study.json`, rows, codebooks,
tables or plug-ins.

Order, each step its own reviewed pull request:

1. This contract, checked against the reference implementation, then agreed.
2. Explorer contract 1.1 (section 9).
3. **Wait** for the first project to have S0 and S5 signed and to have run a stage that writes evidence
   rows or codes. A run of enumeration alone does not end the wait, because it exercises none of the
   evidence, codes, rollup or attribution shapes of section 4. Then freeze the specification as
   version 1, with a recorded list of what changed from revision 2 (section 12).
4. The specification validator, the manifest builder and `survey-validate` / `survey-status`, with an
   invented example study and tests. No signing yet.
5. Row checks and the batch merge, the registry, the table bucketer, agreement, finalising, rollup, the
   frame and its passage list, and the explorer projection (section 9).
6. Sign-off verification and stage refusal. The `agentteams` pattern is documented since its 1.3.0 (6.2).
7. Enumeration, packets, quote re-finding and the query-plan runner.
8. The agents, the bridge commands in `CLAUDE.md`'s managed block, and the CI gate.

Steps 1 to 3 are done (step 2 on 2026-11-20, step 3 on 2026-11-23). No tool was written before step 3 (operator rulings: 2026-11-19, the
contract first, the tools and agents after the first project has run a stage; 2026-11-21, that stage
is one that writes evidence rows or codes, so that the freeze follows real rows and a change the first
project forces does not become a version after 1. The cost, accepted with the ruling, is that the tools
start later).

## 11. Open points

Settled by the first check (2026-11-19): a hand-written validator is enough (the published schema uses
only types, required keys, closed objects, enumerations, constants, patterns, bounds, references and
four conditionals); no review-status function is needed; `unit.aggregate_to` is removed; a reader
plug-in is enough for a legacy evidence format, and writing that format stays with the project; the
corpus shapes and the log columns are as given above.

Settled by the second check (2026-11-19): `held_out` is removed and its rule stated in section 3;
`any-present` takes a declared `present_code`; `mixed` is a reserved output code; a manifest's `files`
entries and its text rule are as in 6.1; `window` and `log` stay required on every enumeration. Settled after the consistency audit:
`evidence.tier_map` is removed, and `frame_rules.post_steps` is defined in 4.5.

Settled by the comparison with the reference at its revision of 2026-11-19: a draft is a draft by
`status` only; `identity.overrides` and `change_log` may be absent; a `none` or evidence-attribute outcome
is left out of the rollup; identity candidates may be approximate but are never links, equal ids
included; an unfindable quotation in a counted tier fails except in a legacy study; a stage with an
undeclared gate refuses except in a legacy study.

Added after the reference was aligned (2026-11-19): an override row states its decision, and `distinct`
records a reviewed pair of different people (4.4); a legacy study may list, row by row and rule by rule,
the breaches of rows that predate the rules (4.1); every output has a provenance record (4.6).

Settled on 2026-11-20: explorer contract 1.1 is written (`templates/bibliography-explorer/CONTRACT.md`,
section 7), with `basis`, `reporter` and `note` as optional evidence columns.

Settled at the freeze (2026-11-23): the points of section 12.

Settled on 2026-11-24, after `agentteams` 1.3.0 was released: the per-study log's folder layout, and that a
HALT in the team's log binds it (6.2). This was open point 1; the points below keep their numbers, and
point 7 is new. It fills a point version 1 left open and changes no shape, rule or command that version 1
fixed, so the contract stays version 1 and `schema_version` stays `"1"`. The first project's log was
compared with the text before it merged; its signed gates stay valid.

Still open:

2. **An author study's frame.** Version 1 fixes the frame of a passage or work study only (4.7).
   Taken into version 2 (operator ruling, 2026-12-15; 13.13). It stays open for a version 1 study.
3. **Explorer contract 1.2.** Settled on 2026-12-12: explorer contract 1.2 reads the passage list as
   `passages.csv` (9.1, rules 7 to 11). What remains open here is only what 9.1 marks "not ruled; the
   tool's choice". The passage registry (13.6) stays a separate output and is not an explorer input.
4. **A counted unit with no final code.** The frame writes an empty cell for it, as for "not applicable"
   (4.7). Whether that should stop the build, or be reported apart, is open: a study coded in rounds
   builds frames while some units are not yet coded.
5. **A checkable engine pin.** A pin file is named inside the opaque `analysis` object, so no toolkit
   check sees it (section 3). A declared field would let the validator require that S6 covers it.
   Taken into version 2 (operator ruling S7a, 2026-12-11); the field is `engine_pin` (13.4; operator ruling, 2026-12-11).
   It stays open for a version 1 study.
6. **Frame rules over cells, plug-in bucketers in a frame, and `merges`.** Version 1 defines only
   `not-on-question` for a passage or work frame, refuses a plug-in bucketer there, and
   carries an outcome's `merges` without saying which tool applies them.
7. **A trust root outside the repository.** The verify keys and the approver list that clear a study gate
   live in the repository (6.2), so a sign-off proves no more than the review of changes to them does.
   Whether a later version verifies against keys the operator provisions outside every agent's write root,
   with the in-repository copies required to match, is open (raised by `@security`, 2026-11-24).

## 12. What the freeze changed

The first project ran its first stage that writes evidence on 2026-11-23, with gates S0, S5 and S6
signed. It kept a list of every point at which its reference implementation had moved away from
revision 2 of this contract. Each is taken here.

| # | Change | Sections | Found by |
|---|---|---|---|
| 1 | The frame of a passage or work study is specified: one row per cell, its columns, and an empty outcome cell for "not applicable" where the rollup writes `missing` | 2, 4.2, 4.7 | building the frame for analysis |
| 2 | The passage list, an output for a later explorer contract | 4.7, 9 | the results page |
| 3 | In a passage or work study the frame's unit, and so the frame-change log's, is the cell | 4.4 | building the frame |
| 4 | The registry takes persons from the attribution file as well as the evidence, and an id-only person takes the linked identity's name | 4.3, 4.4 | a new study could not write its first evidence row |
| 5 | A person-level row in a passage or work study carries the `person_id` as its `unit_id` | 4.1 | writing attribute rows |
| 6 | An enumeration round with no candidates is refused | 4.4 | two empty rounds met a saturation rule |
| 7 | The frame's period columns are named after the period attribute, and a study has at most one | 3, 4.7 | the analysis specification |
| 8 | The analysis-engine pin may be a file of its own that only S6 covers | 3, 6.1 | an engine release un-cleared every gate (operator ruling, 2026-11-22) |
| 9 | An evidence merge renews the registry's record, or is refused | 4.1, 4.4, 7 | the first merge left the registry stale |
| 10 | A re-found quotation is a string at its locus, not proof of continuous text | 1, 5.4 | quotations spliced across interleaved columns, in the first run |

Decided by researchteam at the freeze, beyond what the list asked:

- **`schema_version`.** `"1"` and `"0"` are both valid and checked identically (section 3). The evidence
  format keeps its name `survey-evidence-0`: the name stands for the eighteen columns, which did not
  change.
- **Checks that make the frame unambiguous.** New evidence rule ids `unit-unknown`, `unit-person` and
  `id-separator` (4.1); the attribution file's rules on unit ids, passage attributes and one
  `author_kind` per person (4.3); and in section 3 the checks on the period attribute, on frame columns
  with the same name, on distinct level, NA and `missing` codes, on `|` in a `rollup_by` code, and on
  exclusion rules in a passage or work study, and on a bucketer's `match` and `fallback`. Point 5 asked only that the convention be named; without
  the check a mistyped passage id would pass as a person-level row. Every row of the first project's
  first run passes all of them.
- **Point 9 is settled inside the merge**, not as an order for a person to follow: the merge works out
  the result first and writes nothing if the registry's rows would change.
- **What was written down for the first time.** The bucket table and the year rule (4.8), and how the
  frame files are written (4.7). Revision 2 relied on all three without stating them.
- **Commands.** `survey-rows` and `survey-frame` are added to section 7.
- **The explorer projection is toolkit code** (sections 2 and 9), written with the row tools.

**Where the reference implementation differs from version 1.** None of these changes a value in the
first project's data. The first group needs no gate re-signed there, because no gate covers those tools;
the second is in the frame tool, which that project's S6 covers, so it is taken at that project's next
S6 signing and must be taken before any study with another missing value uses the tool.

- In the specification and row checks: accepting `schema_version` `"1"`; the section 3 checks listed
  above, with those on bucket tables (`match`, `fallback`, S0 coverage); `unit-unknown`, `unit-person` and
  `id-separator` (4.1); the attribution rules (4.3).
- In the merge (4.1, 4.4): today it checks the batch but not the file it joins, refuses unless the
  registry is built, appends, and writes nothing else. It does not yet work out the registry first or
  renew its record, which is why the first project's registry went stale after its first merge.
- In the frame tool: it writes `NE` wherever 4.7 says "the missing value" of an attribute or the period,
  and ignores a table bucketer's `fallback`, where version 1 reads the attribute's `missing` and the
  declared `fallback`.

## 13. Version 2

**Status: text of 2026-12-11. The survey tools implement 13.1 to 13.4, 13.6, 13.8 and 13.10, not yet in a release; 13.5's
refusal is unchanged (status note; no rule changed).** Operator rulings of 2026-12-11 (recorded in
`plans/2026-W50/orthodoxllm-survey-toolkit-completion.plan.md`, fourth and fifth progress entries, and in
`docs/design/survey-explorer-contract-1.2.design-note.md`, section "Rulings", C7). Each change below is a
delta against a numbered section of version 1; what this section does not change, version 2 takes from
sections 1 to 12 as written. Every point below is ruled by the operator: points 1 to 3 on 2026-12-11 (the registry's two attribution fields
after the consuming team's comments on the draft), points 4 and 5 on 2026-12-12.

What version 2 changes:

| # | Change | Sections | Ruled |
|---|---|---|---|
| 1 | A passage-registry output, written by `survey-frame` (13.6) | 2, 4.6, 4.7, 7 | 2026-12-11 (C7) |
| 2 | Several outcomes may share one adjudications file, guarded (13.3) | 4.2 | 2026-12-11 (S1a) |
| 3 | A declared, checkable analysis-engine pin, taking up open point 5 (13.4) | 3, 6.1, 11 | 2026-12-11 (S7a) |
| 4 | Gate S0 must cover a declared query plan (13.8) | 3, 6.1 | 2026-12-12 |
| 5 | A `fetch_hosts` allow-list, covered by gate S0, for `survey-fetch` (13.10) | 3, 4.4, 6.1, 7 | 2026-12-12 (fetch note Q2) |
| 6 | An author study's frame, taking up open point 2 (13.13) | 4.2, 4.7, 9 | 2026-12-15 (author-frame note Q1) |

The passage registry is the change that makes this a new version: it is a new survey output, which under
the rule at the head of this document is not an edit to version 1.

Not in version 2:

- **Running post-steps** (4.5). Ruled deferred on 2026-11-26 and again on 2026-12-11. See 13.5.
- **Explorer contracts 1.2 and 1.3.** They are the explorer's own contract and version line (section 9), not
  this one.
- Open points 3, 4, 6 and 7 are unchanged.

### 13.1 Declaring version 2, and versions side by side

**Ruled (operator, 2026-12-11).** A study declares version 2 with `"schema_version": "2"`. The
validator accepts `"0"`, `"1"` and `"2"`. `"0"` and `"1"` are read under sections 1 to 12, exactly as now;
`"2"` is read under sections 1 to 12 with the changes of this section. Anything that writes a new
specification writes `"2"` once the version 2 tools are released; until then it writes `"1"`.

- Every tool reads each study by its own `schema_version`. One repository may hold version 1 and version 2
  studies side by side; one study's version changes nothing in how another is read.
- What version 2 adds is refused in a version 1 study: the key `engine_pin` (13.4) is an unknown key, so an
  error (section 3); the `--registry` flag of `survey-frame` (13.6) is refused with `passage-registry-version` and
  nothing is written; each row of a shared adjudications file that belongs to another outcome is `adjudication-outcome`, as in 4.2
  (13.3).
- A manifest (6.1) and a provenance record (4.6) carry the study's `schema_version`, as now. A record
  written for one version is not current for a study of another: the specification is one of its inputs (4.6), and
  `survey-finalize` and the identity-registry check also compare the record's `schema_version` with the
  specification's (what the tools do today; not part of the ruling).

### 13.2 Moving a signed version 1 study to version 2

**Ruled (operator, 2026-12-11):** a study moves by editing its own `study.json`, `schema_version` from
`"1"` (or `"0"`) to `"2"`, plus any version 2 field it takes up (`engine_pin`). No tool rewrites a
specification. What follows from version 1's own rules, and the operator accepted with the ruling:

- **Every signed gate un-clears.** Every manifest lists the specification first and carries
  `schema_version` (6.1). Changing the specification changes every gate's manifest hash, so every gate is
  `UNCLEARED` until the operator signs the new manifests. This is the effect of any edit to `study.json`
  (compare section 3 on an engine pin kept there).
- **The signed rows are not altered.** A sign-off holds for exactly the manifest bytes it names (6.2). The
  old rows stay in the per-study log as the record of what was cleared under version 1; they do not name the
  new manifests, so they clear nothing after the move. Nothing in this contract requires keeping or removing
  the old manifest files.
- **Every output is not built.** The specification is an input of every output, and each record carries the
  old `schema_version` (4.6). The next stage treats each output as not built and refuses, except in a
  `draft` study, until the earlier stage runs again under version 2.
- **The data do not change.** No row shape changes in version 2, so the evidence, attribution, codes and
  adjudication files carry over byte for byte. A study that wants one shared adjudications file (13.3) makes
  that edit itself, which changes files its gates cover.

What this text cannot tell: whether the operator wants a lighter path, for example a signed statement that
two manifests differ only in `schema_version`. Version 1 has none, and this text proposes none.

### 13.3 A shared adjudications file (change to 4.2)

In a version 2 study several outcomes may name the same adjudications file. Two `source.adjudications`
values name the same file when they resolve to the same place (rule 1.6). For version 2 only, these rules
replace the sentence of 4.2 "The file is the one the outcome's `source.adjudications` names":

- **Each outcome reads only its own rows**, the rows whose `outcome` is that outcome's `key`. Rows for
  another outcome that names the same file are not read by this one and are not errors for it.
- **A row whose `outcome` is not the key of an outcome that names the file is an error**, as the version 1
  tool already reports it: rule id `adjudication-outcome` (the id is the tool's; 4.2 does not name it). A row for an outcome that is declared but names another adjudications file,
  or none, is such a row.
- **Duplicates stay errors**: two rows for the same `unit_id` and `outcome`, rule id
  `adjudication-duplicate`, as the version 1 tool reports it (4.2 does not name the id).
- Every other rule of 4.2 on adjudications applies per outcome, to that outcome's rows.
- **Ruled (operator, 2026-12-11):** the file is checked once, as a whole, against every outcome that
  names it. A file that fails, fails for each of them, so a shared file is never partly accepted.

In a version 1 study 4.2 is unchanged, and so is the tool: the file belongs to the one outcome that names it,
and the tool reports every row whose `outcome` is not that outcome's key as `adjudication-outcome`.

### 13.4 A declared engine pin (change to section 3 and 6.1; closes open point 5 for a version 2 study)

**Ruled (operator, 2026-12-11):** the field and its checks. A new optional top-level key of
`study.json`:

```
  "engine_pin"?: path                                  // version 2 only; the analysis-engine pin file
```

- The file's content is the analysis engine's, as now (section 3, operator ruling 2026-11-22). The toolkit
  does not read or parse it; it checks only where it is and which gate covers it.
- It is optional. A study that keeps its pin inside `analysis` declares no `engine_pin`, and nothing is
  checked, as in version 1. `analysis` may also name the same file; the toolkit does not compare the two.

Each of these is an error (the rule id is what the report shows):

| Rule id | Breach |
|---|---|
| `engine-pin-path` | the path breaks rule 1.6 |
| `engine-pin-missing` | the file does not exist, unless `status` is `draft` |
| `engine-pin-no-s6` | the study declares `engine_pin` but no gate S6 |
| `engine-pin-uncovered` | gate S6's `covers` does not list the file (judged on resolved paths, rule 1.6) |

**Ruled (operator, 2026-12-11):** another gate may cover the file as well; the validator reports that as a note, not an error, because a pin
covered by S0 or S5 un-clears that gate at every engine release, which is what the separate file exists to
avoid (section 3). 6.1's S6 row already names the pin file; version 2 makes that coverage checked.

### 13.5 Post-steps: what the tool does (4.5's definition kept; its "runs each step" not implemented)

Section 4.5 still defines post-steps; version 2 neither removes the definition nor implements it. 4.5's
sentence "The frame build runs each step" describes the deferred design, not any tool: no version runs a step. For a
study that declares `frame_rules.post_steps`, `survey-frame` does this, in version 1 and version 2 alike:

- it checks each step's path (rule 1.6; inside the study's folder; no symbolic link; a regular file) and the
  gates that cover it, and reports `post-step-place`, `post-step-file`, `post-step-uncovered` or `post-step-gate`;
- where all of those pass, it reports `post-steps-unavailable`: running post-steps is not available;
- in every case it exits non-zero and writes no frame, passage list, dropped list or passage registry.

A study that needs a frame therefore declares no post-steps. Should a study ever need them, the operator has
noted that the form to design is a verify-only one. That design is not part of version 2.

### 13.6 The passage registry (new output)

A separate output of `survey-frame`, beside the passage list, read by another team's page build. It has its
own schema id and version (ruled, C7; the values ruled on 2026-12-11):

- schema id `researchteam.passage-registry`, version `1.0`;
- JSON Lines, UTF-8: one object per unit of the attribution file (called a passage below), one per line;
- written only when the command is given `--registry <path>` (the flag's name ruled, 2026-12-11) together with
  `--passages`; refused in a version 1 study (`passage-registry-version`) and in an author study (in version 2, which
  has an author study's frame, the registry and the passage list are refused there, 13.13).

**Which passages.** **Ruled (operator, 2026-12-11):** one object for every unit of the attribution
file (4.3), counted or not, and whether or not any evidence row names it, so that a reader can tell "no such
passage" from "a passage not counted". The passage list (4.7) has one row per evidence row instead; the two
are different outputs and neither replaces the other.

**Where its version is carried.** **Ruled (operator, 2026-12-11):** in every object, as the fields
`schema` and `schema_version`, not in a header record. Reasons: the ruling says one object per passage, and a
header line would be an object that is not a passage; each line can be read, filtered or split on its own
without losing its version; a reader checks one shape, not two. The cost is about sixty bytes a line.

**Fields.** **Ruled (operator, 2026-12-11), and sent to the consuming team for comment before any tool is
built:** the whole list. Every value comes from a file
`survey-frame` already reads; the last column names it. No field is included that has no source.

| Field | Type | Required | Value | Source |
|---|---|---|---|---|
| `schema` | string | yes | `"researchteam.passage-registry"` | constant |
| `schema_version` | string | yes | `"1.0"` | constant |
| `passage_id` | string | yes | the passage's own unit id | attribution file, `unit_id` (4.3) |
| `unit_id` | string | yes | the cell the passage belongs to, or would belong to if counted (4.7) | as the passage list's `unit_id`: the attribution row and `unit.rollup_by`, with the author read through the overrides' merges (as the frame tool does under ruling D; 4.7 does not state it) |
| `person_id` | string | yes | the attributed author | attribution file, `person_id` |
| `author_kind` | string | yes | `person` or a declared collective kind | attribution file, `author_kind` |
| `work` | string | no | as given; absent when the cell is empty | attribution file, `work` |
| `locator` | string | no | as given; absent when empty | attribution file, `locator` |
| `attribution` | string | yes | the study's own status, as given, not mapped to explorer values | attribution file, `status` |
| `passage_attributes` | object | yes | `{ key: level code }`, one entry per `unit.passage_attributes` key; `{}` when none is declared | attribution file, one column per key |
| `counted` | boolean | yes | JSON `true` or `false`: the passage is one of its cell's counted passages (4.7) and the cell is in the frame | attribution status, `unit.exclude_from_rollup`, the dropped list |
| `not_counted_reason` | string | when `counted` is false | the first that applies of reasons 2 to 4 of 4.7 (`excluded-<attribute>-<value>`, `attribution-<status>`, `not-on-question`); absent when `counted` is true | as for the passage list |
| `codes` | object | yes | `{ outcome key: final code }` for each outcome whose source is `codes` and that has a `final` row for the passage, the code as written (level code, NA code or `missing` value); `{}` when there is none | final codes file (4.2), rows whose `unit_id` is the passage |
| `attribution_basis` | string | no | as given; absent when the cell is empty | attribution file, `basis` (4.3) |
| `attribution_note` | string | no | as given; absent when the cell is empty | attribution file, `note` (4.3) |
| `evidence_ids` | array of strings | yes | the ids of the evidence rows whose `unit_id` is the passage, in the order of the evidence file; `[]` when there is none | evidence file, `id` and `unit_id` (4.1) |

Notes on the fields:

- Reason 1 of 4.7 (`tier-<tier>`) is not a passage reason: a tier belongs to an evidence row, and one passage
  may have rows in several tiers. Per-row tiers stay in the passage list.
- `codes` holds final codes only. Passes A and B, adjudications and the rollup are not in the registry.
- **No source, so not included:** `quote`, `lang`, `label`, `value`, `tier`, `basis`, `reporter` and
  `citation` as passage fields. A quote, value, tier, basis, reporter and citation exist only per evidence
  row (4.1), and a passage may have several or none; a reader reaches them through `evidence_ids`. No survey
  file records a language or a label. A field with no source needs a new input first, which is a further
  version.
- `attribution_basis` and `attribution_note` carry the attribution file's own `basis` and `note` columns
  (ruled by the operator on 2026-12-11, after the consuming team asked for them). They are about the
  attribution, not about any evidence row.

**How it is written.** **Ruled (operator, 2026-12-11):** byte-stable under rule 1.5.

- Objects in ascending code-point order of `passage_id`.
- Each object as canonical JSON, as a manifest is (6.1): keys sorted, no whitespace, UTF-8, non-ASCII
  characters written as themselves (what the manifest writer does; 6.1 does not state it); one LF after each object, the last included; no blank line.
  (Note for readers, no rule changed: a value may hold U+2028 or U+2029 as itself. A reader splits on the LF byte, not on Unicode line separators.)
- An optional field with no value is left out, never written as `null` or `""`.
- No timestamp and no hash of the registry itself.

**Provenance** (4.6). The registry is not one JSON document, so its record is a file beside it,
`<registry>.provenance.json`, written in the same run: `tool` `survey-frame`, the study's `schema_version`
(`"2"`), the frame's `inputs` (each as read) and gates S5 and S6, as the frame's record lists (4.7). The
registry's own schema id and version are in its objects, not in the record.

**Checks before writing.** The registry is built and checked with the frame, before anything is written. On
any breach no output of the run is written (frame, passage list, dropped list, registry), and the breaches
are listed. Rule ids (ruled, 2026-12-11):

The ids begin `passage-registry-` because the tools already use `registry-*` ids for the identity registry of 4.4 (`registry-columns`,
`registry-person`).
`--registry` without `--passages` is a usage error, as `--passages` is already required.

| Rule id | Breach |
|---|---|
| `passage-registry-version` | `--registry` given for a study whose `schema_version` is not `"2"` |
| `passage-registry-path` | the registry's path breaks rule 1.6, or is the same file as another output of the run |
| `passage-registry-duplicate` | two objects with the same `passage_id` |
| `passage-registry-field` | an object with a missing required field, an extra field, or a value of the wrong type |
| `passage-registry-reason` | `not_counted_reason` absent when `counted` is false, or present when it is true |
| `passage-registry-code` | a code in `codes` that is not a level code, an NA code or the `missing` value of its outcome |
| `passage-registry-evidence` | an id in `evidence_ids` that the evidence file does not hold |

The tool meets these by construction; the checks exist so that a fault in the tool refuses rather than
writes.

**What a clean registry means.** Rule 1.9 applies: it is well-formed and agrees with the files it was built
from. It does not say that a code is right or that a passage is correctly attributed.

**Section 7.** `survey-frame` gains `--registry <path>`. No other command changes.

### 13.7 Not settled by this text

- Where the status map of explorer contract 1.2 (C1) is declared. That is the explorer's contract.
- Gaps 3 to 7 and 9 of issue #243. None is taken into version 2.
- How the consuming team's page build checks the registry's version (by major number, as the explorer does,
  or exactly). Its contract is its own; this text fixes only what researchteam writes.

### 13.8 A declared query plan is covered by gate S0 (change to section 3 and 6.1)

**Operator ruling, 2026-12-12.** In a version 2 study, gate S0's `covers` must list the file each
`enumerations[].query_plan` names (judged on resolved paths, rule 1.6); where it does not, the validator reports
`not-covered-s0`, the rule section 3 already uses for the other files S0 must cover. 6.1 has S0 clear the files the
specification declares before enumeration runs, and the query plan is that stage's input. Versions 0 and 1 are
unchanged: their query plan is not part of this check.

### 13.9 Step G's offline tools: not ruled; the tool's choices (status note, 2026-12-12; no rule changed)

`survey-enumerate`, `survey-packets` and `survey-quotecheck` make these choices where the contract is silent.
None is an operator ruling; each is listed so that it can be ruled.

- `survey-enumerate`: a `method` beginning `query-plan` is reserved for the runner: refused by hand, and in the log
  accepted only for a round the runner recorded (4.4's status note; the acceptance rule itself is ruled).
- `survey-enumerate`: `new_share` is rounded half up to four decimals.
- `survey-enumerate`: `--date` is free text; it is checked only to be non-empty and one line.
- `survey-enumerate`: the candidates file must lie inside the study's folder (the rule decision D2 sets for
  outputs, applied to this input).
- `survey-enumerate`: the log must be byte for byte in the form the tool writes (every cell quoted, LF, nothing
  else); any other form is refused.
- The validator: version 2's S0 check of a query plan (13.8) reports the existing id `not-covered-s0`.
- `survey-packets`: a packet's file name is a hash of its bytes.
- `survey-packets`: each evidence row in a packet carries every column of 4.1 but `unit_id`, so `note`, `audit` and
  `reporter` are included.
- `survey-packets`: `--out` must name a folder that already exists.
- `survey-packets`: a pass with nothing left to code writes nothing and exits 0.
- `survey-packets`: an author study is refused.
- `survey-quotecheck`: a row in a counted tier with no receipt to read fails the run (`quote-not-found`, exit 1) in
  a `draft` or `active` study (fail closed).
- `survey-quotecheck`: a receipt re-finds a quotation only when its `found` is `true` and the quotation occurs in
  its `context`.
- `survey-quotecheck`: the fetched page cached in an ignored folder is not read.
- `survey-quotecheck`: a splice is flagged only when every match crosses a line break in the stored text.
- `survey-quotecheck`: a locus whose work file is missing counts as not re-found.
- `survey-quotecheck`: evidence in a plug-in format is refused.
- The text store: a blank line and a `locus_id` given twice in one file are errors; a line ending in CR LF is read as
  LF.
- The wider comparison's ligatures: `æ`, `œ` and U+FB00 to U+FB06 (the long s alone is ruled, 2026-12-12).

`survey-queryplan` makes these choices where the design note of 2026-12-12 and its rulings are silent. Each is not
ruled; the tool's choice.

- It is its own command, `survey-queryplan`, not a flag of `survey-enumerate`.
- Two caps the note names without a value: a locus over 1 MiB of UTF-8 is refused, and a run that reads more than
  1 GiB of text and works files in all is refused. A plan file and a works file are read under 16 MiB each.
- The wall-clock limit is 3600 seconds by default, `--time-limit <seconds>` (1 to 604800) to change it. The child is
  started as `python -I -B` with an empty environment.
- A pattern's subset is read strictly where the note's table is open: a top-level `|` is refused (write a group);
  `{m}`, `{,n}` and `{m,}` are refused (write `{m,m}`, `{0,n}`); a group's alternative may be empty; inside a class
  only a character, a backslash and a punctuation character, `\w`, `\d` and `\s` are allowed; `\b` is allowed
  inside a group, but a lookaround inside a group is refused (it is a group, and groups are not nested); any
  quantifier on `\b` is refused; an unescaped `]` or `}` outside a class is refused. A literal equals its own fold
  when folding it between two letters leaves it unchanged.
- A query's `language` is checked as three lower-case letters; a query with no `language` key runs on every work.
- `corpus.works` is read when any query has a language or the candidate is an author, and then for every work that
  has a text file, not only those that matched, so that the corpus listing does not depend on the hits; a works file
  with no text file is not read. A missing works file is refused, not read as a work with no language. A work's
  language is its `stored_language`, else its `language`; an empty or `null` value is read as absent.
- In the text folder only `<slug>.jsonl` files are read; a `.jsonl` file whose stem is not a slug is refused, and any
  other file is not read.
- A locus candidate is checked as `<work slug>#p<N>`; a work or author candidate as a slug. A matched work whose
  author is missing or not a slug refuses the run.
- The wider reading is searched only where it differs from the standard one. The two readings are labelled
  `standard` and `wider` in the record.
- The run record carries, beside the note's fields, `kind` (`survey-query-plan-run`), `version` (`"1"`),
  `enumeration`, `round` and `candidate`, and its `fold` names the readings and the Unicode database version. Counts
  are per query and per pattern: loci matched, works matched, and loci matched only in the wider reading. The plan
  hash is the SHA-256 of the plan's bytes as read (no line-ending change); a file's hash in the listing is the same.
  A record is read back under the toolkit's input cap (64 MiB), as the log is.
- A file already at a round's record path is refused unless its bytes are exactly this run's record (the trace of an
  interrupted run with the same inputs, which the next run completes).
- The new row is checked against the record in memory before anything is written; the record is written before the
  row, in one guarded write whose guards are the specification, the plan, the log, the record path, S0's manifest
  file and every text and works file read.
- A component of S0's manifest path is checked for a symbolic link only where the ledger folder resolves.
- The child reloads the specification and refuses (`query-plan-child`) when its bytes or the plan's differ from what
  the parent checked. Its error output is discarded (it may hold paths); its working folder is the scripts folder.
  The time limit is whole seconds only.
- An enumeration whose stopping rule is `legacy-unrecorded` is refused, as `survey-enumerate` refuses a round for it.
- Gate S0's cover of the plan is reported by the runner as `query-plan-not-covered` in a version 0 or 1 study; in a
  version 2 study the validator's own `not-covered-s0` (13.8) refuses the study first.
- `--verify` writes nothing and does not require S0 to run. Where S0 is `CLEARED`, a record's `s0` must equal S0's
  current cleared manifest hash, or be an earlier S0 manifest that verifies now from the archive (13.12, ruled
  2026-12-13), and S0's current manifest must list the plan's current bytes, else the round fails; where S0's
  state is anything else (agentteams absent, for example), the output says "S0 not checked" and a matching round is
  reported with that caveat, never as a plain match. It exits 0 when the log has no query-plan round. It re-runs only
  when some round names the current plan; a round naming an earlier plan or corpus is reported as not re-run and
  does not fail it. The Unicode version recorded is kept in the comparison and reported when it differs. It is to be
  run in CI before any freeze.
- `--verify --strict` (plan row S2qv) also fails (exit 1) when S0 is not checked and when any query-plan round is
  not re-run because it names an earlier plan or corpus; a log with no query-plan round still exits 0. A round
  verified under an earlier S0 (13.12) counts as verified under `--strict`, with its own label. CI runs it,
  in the `survey sign-off` job where agentteams is installed, for every enumeration with a `query_plan` in every
  `Projects/*/study.json`; an unreadable specification fails the job.
- `exhaustive-corpus`, when the current plan or corpus cannot be read or does not load, is reported not met with the
  reason.
- The counting harness in the tests bounds the steps from one start by the branch product times one more than the
  pattern's width (atoms and zero-width elements along the longest path).

### 13.10 Fetch receipts and the `fetch_hosts` allow-list (change to section 3, 4.4, 6.1 and 7)

**Operator rulings, 2026-12-12** (`docs/design/survey-fetch-receipts.design-note.md`, section "Rulings", Q1 to Q8,
the wider fold and the clock; @security's conditions SN-1 to SN-14, binding by Q7a). The note governs where this
summary is shorter.

- **The field.** A version 2 study may declare `"fetch_hosts": path`, the operator's host allow-list. It is a version
  2 key: in a study of another version it is an unknown key, an error (13.1). Gate S0 must cover it (judged on
  resolved paths, rule 1.6); where it does not, the validator reports `not-covered-s0`. It must exist unless `status`
  is `draft`.
- **The file.** One JSON object, `{"hosts": [{"host": string, "terms_of_use": string}]}`, no other key. Each host is
  written lower-case and IDNA-encoded, with no wildcard, port or trailing dot, and is not an IP literal; it is matched
  exactly, never by suffix. `terms_of_use` records the operator's judgement on the site's terms of use (SN-14).
- **The command.** `survey-fetch <project>` writes the receipts of 4.4. It fetches only with `--network`; without it
  it is a dry run that writes nothing. It runs only when gate S0 is `CLEARED`: an S0 whose `enforce` is `build-only`
  does not let it run uncleared, and a `legacy` study with S0 undeclared does not run either (stricter than 6.1).
- **What it fetches.** Only the `url` of an evidence row whose quotation cites a receipt (5.4) that is not in
  `evidence.receipts`. It never writes a `locator`, a quotation, a URL or any evidence cell (rule 1.3); a row with no
  locator cites nothing and is not fetched (Q1a).
- **The receipt.** `found` uses rule 1.10's fold, not 5.4's wider fold. A receipt is never overwritten (Q4a); no gate
  covers receipts, and the validator notes a gate whose `covers` lists a file in the receipts folder
  (`receipts-covered`, Q5a). No archive copy (Q6a) and no cache (Q8a).
- **Rule 1.5.** `survey_fetch.py` is a named exemption (with the runner's launcher, section 7): it reads the clock, for
  `fetched_at` and its deadlines.
- **Hidden HTML text (operator ruling, 2026-12-12; the design note's open point).** Besides the content of `script`,
  `style` and `template`, the text of HTML a reader obviously does not see is dropped before the quotation is looked
  for: `noscript`, an element with the `hidden` attribute, with `aria-hidden="true"`, or with an inline `style` holding
  `display:none` or `visibility:hidden` (white space and case ignored), and everything inside such an element. No CSS
  file is read. **The limit that remains:** text hidden by a CSS class or rule, by off-screen positioning, by
  clipping, by a zero size or by a colour is still read, so a quotation may be `found` in text no reader sees.
  (Implementation, @security's confirming read of 2026-12-12: each removed stretch is replaced by a separator,
  U+FFFC, and the quotation is looked for in each stretch between separators, so it is never found across removed
  text; a child's own `visibility:visible` shows it again, as in CSS; a start tag that closes an open `p` in HTML
  closes it here too, but only when no element between that `p` and the tag is skipped, hidden by its own attributes,
  a formatting element (`a`, `b`, `big`, `code`, `em`, `font`, `i`, `nobr`, `s`, `small`, `strike`, `strong`, `tt`,
  `u`) or an HTML scope element (`applet`, `button`, `caption`, `html`, `marquee`, `object`, `table`, `td`, `th`,
  `template`; SVG and MathML are not modelled); otherwise the `p` stays open, erring toward hiding; `display:none` and `visibility` are matched as whole declarations only.)
  (Follow-up S2fl, @security's advisories on PR #329, 2026-12-13; the tool's reading of HTML's rules, not a new
  ruling.) **Elements whose text is not rendered** are dropped too: `iframe`, `noembed` and `noframes` (raw text
  elements a browser never shows: an iframe shows its `src` document, the other two are fallbacks for features every
  browser has, and HTML's rendering rules give them `display: none`) and `title` wherever it is (the head's title,
  `display: none`; a `title` start tag in the body is a head element to HTML's parser). `xmp` is kept: it is a raw
  text element that is rendered, as preformatted text, and a tag inside it is kept as text. No tag inside a raw text
  or RCDATA element (`script`, `style`, `noscript`, `iframe`, `noembed`, `noframes`, `xmp`, `title`, `textarea`) is
  read as markup, whatever Python's version. **SVG:** inside `svg` (not inside its `foreignObject`), `desc`,
  `title`, `script` and `style` are dropped, and the presentation attributes `display="none"` and `visibility="hidden"` (or `collapse`)
  hide as their inline-style forms do; an inline `visibility` overrides the attribute, as in CSS. Outside `svg` those
  attributes and a `desc` mean nothing. An HTML start tag that HTML's foreign-content rules break out of `svg` (`b`,
  `div`, `p`, `span`, `table` and the rest of that list; `font` with `color`, `face` or `size`) closes the open SVG
  elements first, as a browser does, so text a browser shows after a hidden `svg` is kept; inside `foreignObject`,
  `desc` and `title` nothing breaks out. **Mis-nested tags:** formatting elements (the list above) are kept on HTML's
  list of active formatting elements; one that another element's end tag closed is re-created before the next text
  with its own attributes, so a hidden one stays hidden and the end of a hidden region takes no visible text with it;
  a mis-nested end tag of one runs one pass of HTML's adoption agency, in which a clone of the formatting element,
  with its attributes, is put inside the furthest block, so the text after the end tag stays hidden; an end tag stops where HTML's does (at a special
  element, or at the edge of its scope), so a stray end tag cannot end a hidden region early. Where the model is
  simplified it errs toward hiding. **Bounds:** past 10,000 open elements, or once scanning the open elements has
  cost 20 million steps, the rest of the page is treated as hidden, so a hostile page parses in linear time and the
  bound errs toward hiding.
- **The deadline (SN-7).** The 30 s deadline is enforced at the socket: before every receive and send, the time left
  is checked and the wait is at most 10 s or the time left, so the status line, headers, 1xx responses, chunk framing
  and trailers are all inside it.

### 13.11 `survey-fetch`: not ruled; the tool's choices (status note, 2026-12-12; no rule changed)

`survey-fetch` makes these choices where the design note and its rulings are silent, or where the note only
proposes. None is an operator ruling; each is listed so that it can be ruled.

- **Proposed numbers and words.** The row limit's default 50 and maximum 500, and the words of the closed `reason`
  list (`ok`, `not-found`, `http-error`, `too-large`, `not-text`, `encoding-refused`, `host-refused`,
  `address-refused`, `redirect-refused`, `timeout`, `tls-error`, `robots-refused`), are the design note's proposals
  (section 2), not rulings. SN-7 requires a default and a maximum, and SN-12 a closed list. The tool adds one word,
  `parse-error`: a text page whose decoding, HTML parsing or context extraction raised; its receipt keeps `status`,
  `content_type` and `sha256`, with `found` false and no `context`, and no error text is kept or printed. Any other
  failure inside the tool for one row is a `fetch-error` finding (exit 1), no receipt is written, and the run goes on
  to the scan.
- A stored or shown URL (`final_url`, a refused redirect target) is empty when its host is not a host name the
  allow-list rules accept (control characters, DEL, C1 characters, spaces, an IP literal) or the result is not
  printable ASCII.
- Hidden text: the start tags that close an open `p` are those of the HTML parsing rule for `p` (address, article,
  aside, blockquote, details, dialog, div, dl, fieldset, figcaption, figure, footer, form, h1 to h6, header, hgroup,
  hr, main, menu, nav, ol, p, pre, section, table, ul), applied to the nearest open `p`; no other implied end tag is
  modelled. `visibility:collapse` counts as hidden. The separator is U+FFFC. The adoption agency is simplified (one
  pass of its outer loop: the formatting element's clone stays open inside the furthest block until that block
  closes, where a browser's second pass closes it at once, so text after the end tag inside the furthest block is
  hidden; HTML's bookmark is not modelled), the end tags `</p>` and `</br>` do not break out of `svg`, and an SVG
  `display="none"` hides even where an inline style gives another `display`; each simplification errs toward
  hiding. The depth and work bounds (10,000 and 20 million) are the tool's choice. At most three alike entries are kept on the list of active formatting elements (HTML's rule), and
  table cells, captions, `applet`, `object`, `marquee` and `template` mark it as HTML does.
- **The temporary file.** A receipt is written to `.<receipt id>.<16 hex>.tmp` first; it is removed on every path
  out, a failed write or link and an interruption included. When it cannot be removed, the run prints its name and
  says to delete it (S-4); it is never a receipt and nothing reads it. Only a process killed outright leaves one
  unreported.
- The allow-list's form (13.10's "The file") and its field name `terms_of_use`; the allow-list's shape is checked by
  `survey-fetch`, not by `survey-validate`. It is read with the toolkit's strict JSON reader (no duplicate key, no
  `NaN` or `Infinity`, no nesting too deep to read).
- Host names are normalised with Python's IDNA 2003 codec; a label with an underscore, a trailing dot or a wildcard is
  refused.
- The field is a version 2 key (a new specification field is a new contract version; the note names no version).
- The receipts folder must already exist; the tool does not create it.
- A missing evidence file is read as no rows.
- Rows that share a receipt id (the same URL and folded quotation) are fetched once; the others are reported as
  sharing it.
- A row whose URL is refused before any network act (not `https`, not port 443, userinfo, an IP literal, a host not
  on the allow-list, a URL that is not printable ASCII or cannot be parsed) gets no receipt: the line gives a fixed
  word, never the URL, and nothing is written. Every refusal after a network act (a DNS answer, robots.txt, the page)
  is written as a receipt.
- **A temporary failure is permanent.** A `timeout`, `tls-error`, `http-error` (a 5xx included), `address-refused` or
  `robots-refused` receipt is never overwritten (Q4a): to fetch that row again, a person deletes the receipt (S-4).
- A host is resolved once per run, and every request of the run to it, robots.txt and redirect hops included, goes
  to that checked address; every address returned must be global unicast, and the first is used. A failed lookup is
  `address-refused`.
- A relative `Location` is resolved against the URL that returned it; a `Location` that cannot be parsed, or a
  redirect past the fifth, is `redirect-refused`. For `redirect-refused`, `status` is the 3xx that was refused and
  `final_url` the stripped refused target. A 3xx with no `Location` is `http-error` with that status.
- `https://<host>/robots.txt` is the one URL the tool makes. It is parsed as UTF-8 whatever its content type. A
  robots.txt redirect to another host or one that cannot be parsed, a `Content-Encoding` on it, a failure, or any
  status but 200 and 4xx refuses the host for the run.
- `--limit` counts rows fetched and robots.txt fetches; redirect hops count with their row. A row recorded
  `address-refused` or `robots-refused` uses up one unit too.
- Only status 200 is read; any other is `http-error` with its status.
- **Status `0`** is written for a transport failure with no response (`timeout`, `tls-error`, `http-error`), for
  `address-refused` and for `robots-refused`.
- **`content_type` `not-text`** is written for any type outside the list, for every failure with no response, and
  also after a 200 whose body was not taken: `too-large`, `encoding-refused`, `timeout` while reading.
- A `not-text` response's body is not read, so its receipt has no `sha256`.
- **`context` is absent** when the fetch failed, when the type is not text, when the quotation is not found
  (`not-found`), and when it is found but the matched span cannot be mapped back to the text (a lower-cased final
  sigma: `found` stays true). Otherwise it is the matched span and 100 characters each side, white space collapsed.
- The body is decoded with the `Content-Type` charset when it names a text encoding a page can be in; a bytes or
  str codec (`zlib`, `base64`, `hex`, `rot13`), `idna`, `punycode`, `unicode_escape`, `raw_unicode_escape`, an
  unknown name, or a decoding error (the `undefined` codec raises on any input) falls back to UTF-8. The charset is never sniffed from the page.
- HTML text: every tag but common inline ones is a word boundary; an element left open hides or shows to the end of
  the page as it was opened.
- Headers sent: the fixed `User-Agent` `survey-fetch/1` (robots.txt is matched against `survey-fetch`), `Accept:
  text/html, text/plain`, `Accept-Encoding: identity` and `Connection: close`.
- A stored URL is capped at 2048 characters, a URL taken from a row at 8192, a path shown on standard output at 200.
- `fetched_at` of a failed fetch is the time the attempt ended.
- A receipt is written to a temporary file `.<receipt id>.<16 hex>.tmp` of the tool's own, then hard-linked to its
  name (which fails if the name exists) and the temporary name removed. A run killed between the two leaves the
  temporary file behind; nothing reads it, and a person may delete it.
- The scan before commit (SN-10) runs after every fetch and on its own with `--scan`. It reports the pattern class,
  never the text, and exits 1; the receipt stays written for a person to review. It reads the fetched fields,
  `context` and `final_url`. Its patterns are a short fixed list for S-1 (private keys, common token forms, an
  assigned secret), S-8 (home paths, RFC 1918 addresses, hardware addresses, this machine's home path and host name)
  and S-5 (the phrases Rule S-5 lists; "act as", on that list, is common in prose and may give false positives).
  `--scan` reads only files named `<24 hex>.json`; one that cannot be read, is not a regular file, is over the receipt
  size cap, or is not a JSON object is a finding. Files are opened without following a link or blocking on a FIFO.
- **Exit codes.** A dry run exits 0, or 1 when the study, the receipts folder, the allow-list or the evidence file
  cannot be used; an uncleared S0 is reported in a dry run, not refused. A `--network` run exits 0 when every row was
  handled, whatever the fetches' reasons, and 1 on a refusal, a write failure or a scan finding. `--scan` exits 1 on
  any finding. A usage error exits 2.

### 13.12 The S0 manifest archive, and verifying a round under an earlier S0 (change to 6.2 and 13.9)

**Operator rulings, 2026-12-13** (`docs/design/survey-s0-manifest-archive.design-note.md`: Q1 adopt, Q2 counts under
`--strict` with its own label, Q3 inside the ledger folder, Q4 no backfill; @security's six conditions in its
section 3a are binding). The note governs where this summary is shorter.

- **The archive.** `survey-manifest <project> S0` also writes the manifest's exact bytes to
  `<ledger folder>/manifests/S0/sha256-<hash>.json`, where `<hash>` is the SHA-256 of those bytes. The file is
  created exclusively (`O_EXCL`, no symbolic link followed, the two folders created as plain directories). A file
  already there with the same bytes is left as it is; one with other bytes, or a symbolic link on the way, refuses
  the command before anything is written. The archive copy is written before the request file is replaced, so a
  failure leaves the old request intact. The command never rewrites or deletes an archive file. Only gate S0 is
  archived. Manifests signed before this change are not archived (Q4).
- **Append-only in git.** `scripts/survey/check_manifest_archive.py` (CI, the `survey sign-off` job) fails when a
  tracked file under any `manifests/S0/` folder is modified, deleted, renamed or has its type changed relative to
  `HEAD^1` (a pull request's base, or the previous `main`), and when an added file there is not named
  `sha256-<64 lower-case hex>.json` or does not hash to its name. A change to that check, or a pull request that
  deletes an archive file, needs a `@security` PASS naming those paths.
- **Verifying an earlier S0.** Where S0 is `CLEARED` for its current manifest and that manifest lists the plan's
  current bytes, `survey-queryplan --verify` accepts a round whose record's `s0` is not the current hash only when
  all of these hold now: `s0` is 64 lower-case hex digits (checked before any path is built); the archive file is
  read through no symbolic link, under the manifest cap, hashes to `s0`, is a well-formed manifest of gate S0 of
  this project, lists the specification first, and lists the plan with the hash a manifest gives the bytes the round
  ran; no family HALT binds gate S0 (else `UNAVAILABLE`, as for the current manifest) and no HALT row in the ledger
  log names exactly `survey-signoff/S0/<study id>`, any action under that scope, or the archived action (a HALT on a
  longer study id does not bind; a retraction is not counted; the tool's choice); and the sign-off of
  `survey-signoff/S0/<study id>:sha256-<s0>` verifies by `verify_signoff` with the archive file as the request: the
  tools' own rules on the deciding row (a retired or unknown key, an author off the list, a HALT or a non-PASS
  fails) and agentteams' check, the file in both snapshots. The re-run must then give the stored record byte for
  byte.
- **Output.** Such a round prints `re-run; the record matches (verified under earlier S0 sha256-<s0>)`, always with
  that label, under `--strict` too, where it counts as verified (Q2). A check that cannot be made (`UNAVAILABLE`,
  agentteams absent for example) prints `S0 not checked for earlier S0 sha256-<s0>` and is never reported as a
  match; `--strict` fails on it. Any other failure fails the round, as a record whose `s0` is not the current hash
  failed before.

### 13.13 An author study's frame (change to 4.2 and 4.7; takes up open point 2 for a version 2 study)

**Operator ruling, 2026-12-15** (`docs/design/survey-author-study-frame.design-note.md`, Q1 Option B; `author_kind`
is `person`). It applies only to a study whose `schema_version` is `"2"` and whose `unit.kind` is `"author"`. In a
version 1 or `"0"` author study, `survey-rollup`, `survey-frame` and `survey-explorer` refuse as before, and open
point 2 stays open there.

In an author study the unit is the person: a codes row's `unit_id` is its `person_id` (4.2), and there is no
attribution file. The specification therefore declares none of `unit.attribution`, `unit.passage_attributes`,
`unit.rollup_by`, `unit.rollup_types` or `unit.exclude_from_rollup`; each is defined over attribution units, and
the validator refuses it in an author study.

- **Rollup (4.2).** One row per person and outcome whose source is `codes` and whose rollup is not `none`, from
  that person's single `final` row. `counted_statuses` and `exclude_from_rollup` do not apply. An NA code or the
  `missing` value gives `missing`, as 4.2 skips them. A person with no `final` row for any outcome is not in the
  rollup, and the tool reports how many registry persons that is. The output has 4.2's columns; `author_kind` is
  `person`.
- **Cells (4.7).** One cell per registry person. Its `unit_id` and `author` are the `person_id`; there are no
  `rollup_by` columns. `unit_kind` is `person`: this version has no author-metadata file, so a collective author
  cannot be declared in an author study.
- **Outcome cells (4.7).** 4.7's table, read over the person's own `final` code for the outcome: none or an NA
  code gives an empty cell, the `missing` value gives `missing`, a level code gives itself.
- **The period (4.7).** `work_date`: the person's evidence rows in counted tiers whose `attribute_kind` is
  `work_date`. In an author study every row is the person's, so 4.7's "a person-level `work_date` row is not
  used" does not apply. Then `life_dates`, as 4.7. A person no basis places gets the missing value.
- **Attribute evidence (4.7).** The person's evidence rows in counted tiers whose `attribute_kind` is one of the
  attribute's `source_attributes`, in the order of the evidence file, bucketed as 4.7 says.
- **Not on the question, writing and checks (4.7).** Unchanged: `not-on-question` drops a cell whose outcome
  columns are all empty into `<frame>.dropped.csv`; the frame is written and checked as 4.7 says; its
  provenance record lists gates S5 and S6.
- **No passage list and no passage registry.** There are no attribution units, so `survey-frame` refuses
  `--passages` and `--registry` (13.6) in an author study and writes neither.
- **Explorer (section 9).** `persons.csv` gives every registry person the kind `person` (its `kind` column); `codes.csv` comes
  from the rollup above; `evidence.csv` is the person's rows, as for any study. `passages.csv` is not written,
  even where `explorer.json` declares `attribution_map`.

### 13.14 An author study's frame: not ruled; the tool's choices (status note, 2026-12-15; no rule changed)

Where 13.13, 4.2 and 4.7 leave a point open, the tools choose as follows. Each can be changed by a ruling.

- **Exclusion rules.** `survey-frame` refuses a `frame_rules.exclude` rule other than `not-on-question` in an author
  study (`frame-exclude-rule`), as no other rule is defined over cells (4.7).
- **Merged identities.** Evidence rows filed under an id merged into another person count for that person, as in
  a passage or work study's frame.
- **Rollup codes.** A `final` code that is not a level code, an NA code or the outcome's `missing` value is refused
  (`rollup-code`).
- **An outcome a person lacks.** Where a person in the rollup has a `final` row for some outcomes but not another,
  the rollup writes that outcome's `missing` value for it, as 4.2 does for an author whose codes are all skipped.
- **Explorer.** `attribution_map` is not read in an author study, so `evidence.csv` has no attribution value and
  its `counted` and `not_counted_reason` cells are empty. A leftover `passages.csv` in `--out` is refused
  (`explorer-passages-stale`). A person's period in `persons.csv` follows 13.13's period rule.
- **Coverage.** `survey-finalize` already refuses unless every registry person has a final code for every outcome,
  so the rollup command does not meet a person with no `final` row through that path. The rule of 13.13 is kept
  in the rollup itself, which reports the count.
