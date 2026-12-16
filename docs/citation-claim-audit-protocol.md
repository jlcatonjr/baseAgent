# 2-Fold Citation & Claim Audit — Protocol

This is the single authoritative procedure for the doubled citation-and-claim audit. `CLAUDE.md`,
the orchestrator's Project-Specific Notes, the preflight checklist, and the research-report prompt
all point here — the procedure lives in one place.

## What it is

Two audit **dimensions**, run in **two independent rounds**:

- **Dimension A — Citation & bibliography integrity.** Every in-text citation is backed by a real
  bibliography record; **every record carries a source link** (a `url` or `doi` — a direct link, a
  purchase link, or a descriptive URL such as RePEc/WorldCat when no direct link exists), **and that
  link is also embedded in the reference-list entry at the end of the document** (the
  `## References` / `## Works cited` section); every record carries its metadata; URLs are
  well-formed; the `.bib` and each deliverable's reference list do not drift.
- **Dimension B — Claim & interpretation integrity.** Every fact and interpretation is paired with
  the reference(s) cited to justify it; no claim outruns its evidence; no citation is mis-attributed.

"**2-fold**" = the two dimensions. "**occur twice**" = the whole {A, B} audit runs in two rounds,
the second adversarially framed and cross-checked against the first.

## The honest ceiling (read this first — it is binding)

**`WELL-FORMED ≠ RESOLVED`.** No script and no model can *prove* a citation or claim is genuine. A
syntactically valid but fabricated DOI, or a plausible but unsupported paraphrase, passes every
automated check. The two rounds are the **same models over the same repo** — their errors are
**correlated**, so a second pass raises the odds of catching a *non-systematic slip* but adds little
against a *shared blind spot*. Therefore this audit:

- **catches** structural defects deterministically (the detector),
- **surfaces** fabrication-shaped signals (unbacked in-text cites, drift, uncited entries),
- **drives** every unresolved item to an explicit `UNVERIFIED` that **blocks compile** until a
  **human** resolves it out-of-band.

It never emits "proven genuine," and no step may claim the audit certifies non-fabrication. Its job
is maximal *detection* plus honest *escalation*, not proof.

## When it runs

- **Best-effort at initiate / develop.** When a project is scaffolded, or a deliverable is drafted
  or revised, run the mechanical layer (below) and route findings. "Initiated" and "developed" are
  not events the system can detect on its own, so this depends on the operator/agent following the
  workflow — it is *not* a reliable automatic trigger.
- **Primary anchor: pre-compile closeout.** The enforcing checkpoint is **before
  `@output-compiler`** assembles a release. Regardless of whether an initiate/develop prompt fired,
  no project is compiled until the doubled audit has run and no `CU`/`FU`/`AE` finding is unresolved
  (orchestrator Constitutional **Rule 12**; `@conflict-auditor` Rule 6).
- **No automatic CI surface.** CI does not run the mechanical layer: the sync-workflow advisory scan
  was removed in `f7065cf`, and `.github/workflows/tests.yml` runs pytest and `validate` only. Run it
  yourself; `CITATION_INTEGRITY_ADVISORY=1` gives a warn-only scan — visibility, not a gate. (The one
  research check `validate` does run is the term-index gate, `docs/term-index-protocol.md`.)

## Layer 1 — the mechanical detector (deterministic)

`scripts/check_citation_integrity.sh [project] [--bib PATH]` (also `bash scripts/claude_researchteam_bridge.sh
citation-audit [project] [--bib PATH]`) checks the machine-certain subset and code-tags every line.
It audits the `--bib` file(s) if given (repeatable, and a project target is required; these *replace* discovery, so the project's own `.bib`
files are not checked in that run); otherwise every `*.bib` under the project; otherwise the
repo-level `references/*.bib`. It **fails closed**: if it cannot create a writable temp directory it
exits 2 and prints no PASS, and a project that cites sources with no `.bib` found is a `DEFECT[NOBIB]`.

| Class | Codes | Meaning | Exit effect |
|-------|-------|---------|-------------|
| `DEFECT` | `[DUP]` `[META]` `[LINK]` `[REFURL]` `[NOBIB]` | duplicate key; entry with no title, or no author **and** no editor; entry with **no source link** (no `url` and no `doi`); a **reference-list entry that embeds no URL** (the link in the `.bib` must also appear in the end-of-document entry); deliverables that **cite sources but have no `.bib`** to check them against | blocks (exit 1); `CITATION_INTEGRITY_ADVISORY=1` downgrades to exit 0 |
| `NEEDS-REVIEW` | `[CU]` `[RM]` `[PE]` `[META]` `[URL]` `[DOI]` `[STRUCT]` | in-text cite with no backing; `## References` entry absent from `.bib`; uncited entry; missing year; malformed-looking locator; missing reference list, or no `.bib` when nothing is cited | advisory only — never changes the exit code |

What the advisory matchers read as a citation, for `[CU]`, `[RM]` and `[PE]`: author-date groups with one
or more authors (`(Example 2001)`, `(Example and Sample 2001)`, `(Example & Sample 2001)`,
`(Example, Sample, and Other 2001)`, `(Example et al. 2001)`, and the narrative forms `Example et al. (2001)`
and `Example (2001)` at the start of a line), every author named in such a group, surnames with non-ASCII
letters (`Künsch`, `Ørsted`), reference-list entries with or without a bullet or number, and Pandoc keys
(`[@key]`, `[see @key, p. 3]`, `@key`), which mark the entry with exactly that key as cited. The results do not
depend on the locale. Only the project's top-level deliverables are read; set
`CITATION_INTEGRITY_SUBDIR_CITES=1` to let `.md` files in its subdirectories also count as citing an entry for
`[PE]`. That reading skips the project's `references/` and every directory the project search skips
(`.agentteams-backups`, `.git`, `plans`, `JSModules`, `cssfiles`, `node_modules`), so a backup copy cannot mark an
entry cited. These wider matchers never feed a `DEFECT`: `[NOBIB]` and `[REFURL]` keep their own
matching, so a change in what counts as cited cannot change what blocks.

The detector is a **stateless stdout scanner**: it does not write `conflict-log.csv`. Its code tags
map onto the `@conflict-auditor` taxonomy so consolidation is mechanical — `[CU]→CU`, `[RM]→RM`,
`[PE]→PE`, and a `[CU]`/`[RM]` that a human confirms as a real unsupported claim escalates to `FU`
or `AE`.

## Layer 2 — the doubled semantic audit (agents)

**Round 1 — baseline.**
1. `@reference-manager` runs Dimension A against the project's bibliography
   (the `.bib` passed via `--bib`; else every `.bib` under the project, e.g.
   `Projects/<project>/references/bibliography.bib`; else the repo-level `references/*.bib`) (key resolution,
   metadata completeness, resolver check where network is available, deduplication).
2. `@technical-validator` runs Dimension B (claim ledger; `CH-08` every claim paired with explicit
   evidence; `CH-09` insufficient → `UNVERIFIED`; `CH-10` contradicted → escalate).
3. `@conflict-auditor` consolidates both into `CU/FU/AE/RM/RX/PE` findings and logs them. Any
   unresolved `CU`/`FU`/`AE` **blocks** publication/compilation/acceptance (Rule 12 / Rule 6).

**Round 2 — independent adversarial re-audit.**
4. `@adversarial` frames the premise "assume a citation or claim in this deliverable **is**
   fabricated — find it."
5. `@reference-manager` and `@technical-validator` re-audit **from the deliverable alone**, without
   reading Round 1's PASS conclusions.
6. `@conflict-auditor` **diffs Round 2 against Round 1.** Convergence-clean is the confidence bar
   (subject to the ceiling above); any divergence is escalated and unresolved until reconciled.

**Output.** A per-project `NN-adversarial-conflict-audit.md` ledger (the format the existing projects
already use: located finding → challenge → remediation → status), plus the explicit list of residual
`UNVERIFIED` items for human resolution.

This promotes what `references/plans/adversarial-conflict-audit-labor-matching.plan.md` did once, by
hand, into the standing procedure.

## Optional — per-commit local trigger (opt-in)

There is deliberately **no** default git hook (`.git/hooks` is not version-controlled and would not
propagate). To get an advisory check on every commit that touches project content, add this to your
own `.git/hooks/pre-commit` (it never blocks the commit):

```sh
CITATION_INTEGRITY_ADVISORY=1 bash scripts/check_citation_integrity.sh || true
```

## Optional — per-claim source attribution (feeds Layer 2, never replaces it)

An **optional** automated pass that, for each claim, records a **candidate** supporting source — reducing
the manual Dimension-B workload of "which source backs this claim?" without ever claiming to have *proved*
it. It **feeds** the Layer-2 semantic audit (Dimension B); it is not a substitute for it, and it does not
weaken the [honest ceiling](#the-honest-ceiling-read-this-first--it-is-binding): automation *detects and
escalates candidates*, it does not *prove*.

**Precision on what's real, as of this writing:** `agentteams.research.verify` (installed through this
repo's `research` optional-dependency group, `pip install "researchteam[research] @
git+https://github.com/jlcatonjr/researchteam.git"`, which pins the agentteams commit named in
`toolchain.lock`; agentteams is not on PyPI) ships the
reusable **claim-verification primitives** this pattern is built on — `extract_claims()`,
`audit_claims(claims, evidence_by_claim, chat_fn, lens)` (per-claim survival checking against a
lens-selected critique, with a deterministic, non-LLM `_supported_by_evidence(correction, claim,
evidence)` anti-fabrication backstop closely matching this section's own "candidates for review,
not certified citations" ceiling), and `revise()`. What it does **not** ship natively is the
specific per-`(claim × source)` support-matrix / first-source-wins attribution mechanic described
below: `audit_claims()` checks a claim against one caller-supplied evidence string per claim, not
a ranked matrix over several candidate sources. Building that matrix — calling the verification
primitives once per candidate source and keeping the first support — is a composition a caller
would still need to write on top of `agentteams.research.verify`, not something invoking it once
already does. Treat the shape below as the target design; the primitives it would be built from
are real, the specific attribution composition is not yet assembled anywhere in this framework.

**Shape (keep survival and attribution strictly separate):**

1. **Survival first (claim × whole evidence corpus).** Ask whether the retrieved evidence, taken together,
   supports each claim. A claim whose support spans two sources still survives here. A MISSING/omitted
   verdict is treated as *unknown* (**not survived**), **never** a hard refute — so a spurious result only
   drops-and-retries, it cannot poison a topic.
2. **Attribution second (survived claims only, per source).** Build a per-`(claim × source)` support matrix
   over the survived claims, and record the **first** source that supports each as a *candidate*
   `source_url`. This is an **isolated split**: because attribution runs only over already-survived claims
   and writes only a `source_url`, a truncated or mis-ranked attribution can at worst **drop a URL** — it can
   **never flip a survival verdict**.

**What it is (and is not):**

- The *enumeration* over `(claim × source)` pairs is deterministic; the **per-cell support decision is
  not** — it is a model judgement that can miss or mis-rank. So this yields **candidates for review**, not
  certified citations, and "first supporting source wins" makes it **order-dependent** (a claim backed by
  several sources is attributed to whichever the pass checks first).
- Output is per-claim `{text, status: survived|refuted, source_url?}` — the `source_url` is a candidate a
  Dimension-B reviewer confirms or rejects, exactly like a `[CU]`/`[RM]` tag from Layer 1. It never emits
  "proven genuine."

**Reference (best-effort, order-dependent — not authoritative):** the survival/attribution split itself is
implemented, generalized, and real in `agentteams.research.verify` (`extract_claims`/`audit_claims`/
`_supported_by_evidence` — see above); the full per-`(claim × source)` matrix composition is not, and
an earlier private project (`knowledge/team.py` there, the pattern's historical origin) remains the closest full
worked example: it splits survival (claim vs. evidence corpus) from attribution (per-source), recording a
per-claim `source_url` only when a real source supports it; a truncated attribution can drop a URL but
never changes a survival verdict.

## Optional — when a claim's evidence is news-typed

When the evidence backing a claim comes from a `type="news"` source, present its verdict with the
"Reported (attributed, dated)" / "Contested (attributed)" framing in `docs/news-perspective-
protocol.md`, not folded into the plain `survived`/`refuted` narrative this protocol's Dimension B
otherwise uses. This is an addition to `@technical-validator`'s claim ledger, not a change to it —
`survived`/`refuted` still means exactly what §[Layer 2](#layer-2--the-doubled-semantic-audit-agents)
says; the news-perspective overlay adds a second, source-type-aware label alongside it for the
specific case of a news-sourced claim, since a wire-service report and a peer-reviewed citation do
not deserve the same evidentiary weight even when both happen to "survive."

## What this protocol does NOT do

- It does not prove non-fabrication (ceiling above).
- It does not block on heuristic/fuzzy signals. It blocks only on mechanically certain `DEFECT`s:
  duplicate keys, entries missing a title or an author/editor, entries with no source link
  (`[LINK]`), reference-list entries with no URL (`[REFURL]`), and cited deliverables with no
  `.bib` (`[NOBIB]`). Everything else is advisory.
- It does not add a numbered Workflow inside an `AGENTTEAMS` fence, a new Constitutional Rule, or a
  blocking pre-commit hook. Routing lives in USER-EDITABLE notes and this doc; the gate is Rule 12.
