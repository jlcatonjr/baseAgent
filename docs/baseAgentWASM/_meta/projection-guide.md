# Projection Guide — the skeleton-first edit workflow (WASM handbook)

> **Cardinal rule.** The skeleton is the single source of structure and facts. **Every change starts at
> `SKELETON.md`, then is projected into each edition.** Never add a fact, drop a section, or reorder the
> spine in an edition alone. `check-skeleton.py` enforces the structural half; the fact half is on the
> author and the verification pass.

## The pieces

| File | Role |
|---|---|
| `../SKELETON.md` | the map: stable `W…` IDs + canonical facts + sources + per-edition dials |
| `../audience-profiles.md` | how deep / in what Diátaxis mode each edition renders a section + graph plan |
| `../SOURCES.md` | provenance: each canonical claim → the repo file it comes from |
| `scaffold.py` | reads the skeleton, emits/refreshes an edition's heading tree with `W…` markers |
| `check-skeleton.py` | fails if any edition is missing a required section or carries an unknown ID |
| `../reference/`, `../for-developers/`, `../for-researchers/`, `../for-everyone/` | the four editions |

## How an edition "imports" the skeleton

An edition does not duplicate the map; it **mirrors its IDs**. Every rendered section heading carries
its skeleton ID as a marker, so the map and the book cross-check:

```markdown
## How POLA is expressed in the WASM architecture {#W4}
<!-- dial: D=Full -->  render W4's canonical facts at this edition's depth/mode …
```

`scaffold.py` writes these headings (with the canonical facts inlined as an author comment) from the
skeleton. Authoring = filling prose (and the section's graphs, per `audience-profiles.md`) under each
marked heading.

## The two kinds of change

### A. A fact changed (or was added / corrected)
1. Edit the **canonical fact** in `SKELETON.md` (and its `Source`; update `../SOURCES.md`).
2. For **each edition** whose dial is not `Skip`, re-project the new fact at the edition's depth/mode.
3. Run `check-skeleton.py` (structure) and re-read the touched sections across editions (facts).
4. A ✅/⚙/🔨/⛔ status change must be updated in **every** edition — e.g. the SES-in-wasm §F3/RB1 status
   (W10, W13); overclaiming a ⛔ permanent residual as closed is the highest-severity fact error and
   is also caught by `scripts/check_no_closed_residual.py`.

### B. The structure changed (add / rename / reorder / split a section)
1. Edit `SKELETON.md`: add the new ID + facts + dials (keep IDs stable where possible).
2. Run `python3 _meta/scaffold.py <edition>` for each edition to insert the new section stub in place.
3. Author the new section in each non-`Skip` edition.
4. Run `check-skeleton.py` → must exit 0 before commit.

## Running the tools

```bash
# from the repo root
python3 docs/baseAgentWASM/_meta/check-skeleton.py        # conformance (CI gate)
python3 docs/baseAgentWASM/_meta/scaffold.py reference    # (re)generate an edition's skeleton
python3 docs/baseAgentWASM/_meta/scaffold.py --all        # all four editions
```

`scaffold.py` is **non-destructive**: it creates missing section stubs and never overwrites authored
prose (`--force` resets a stub). `check-skeleton.py` returns non-zero on drift, so it can gate a commit
or CI.

## Why enforce structure but not facts mechanically

Structure (which IDs appear where) is checkable by a script and so it is. Facts require judgement — kept
honest by the **verification pass** (technical-validator / adversarial / conflict-auditor against the
repo) run on the skeleton **before** editions are authored, and again in the final consistency pass. A
wrong map would propagate into four books, so the map is audited first.

## Cross-handbook consistency

This handbook is the **authority for WASM-specific facts** (D2). When a WASM fact here changes, check
the companion beginners guide's WASM-touching sections (S5, S6.3, S6.4, S7, S13–S15) for contradiction;
they must remain the compatible summary view, never a competing assertion.
