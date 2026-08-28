# Projection Guide — the skeleton-first edit workflow

> **Cardinal rule.** The skeleton is the single source of structure and facts. **Every change starts at
> `SKELETON.md`, then is projected into each edition.** Never add a fact, drop a section, or reorder the
> spine in an edition alone. `check-skeleton.py` enforces the structural half; the fact half is on the
> author and the verification pass.

## The pieces

| File | Role |
|---|---|
| `../SKELETON.md` | the map: stable section IDs + canonical facts + sources + per-edition dials |
| `../audience-profiles.md` | how deep / in what Diátaxis mode each edition renders a section |
| `scaffold.py` | reads the skeleton, emits/refreshes an edition's heading tree with section-ID markers |
| `check-skeleton.py` | fails if any edition is missing a required section or carries an unknown ID |
| `../reference/`, `../for-developers/`, `../for-researchers/`, `../for-everyone/` | the four editions |

## How an edition "imports" the skeleton

An edition does not duplicate the map; it **mirrors its IDs**. Every rendered section heading carries
its skeleton ID as a marker, so the map and the book cross-check:

```markdown
## The base agent {#S2}
<!-- dial: D=Full -->  render S2's canonical facts at this edition's depth/mode …
```

`scaffold.py` writes these headings (with the canonical facts inlined as an author comment) from the
skeleton, so a new edition or a new section starts already aligned. Authoring = filling prose under
each marked heading, per the edition's profile.

## The two kinds of change

### A. A fact changed (or was added / corrected)
1. Edit the **canonical fact** in `SKELETON.md` (and its `Source`; update `../SOURCES.md`).
2. For **each edition** whose dial for that section is not `Skip`, update that section's prose to
   re-project the new fact at the edition's depth/mode.
3. Run `check-skeleton.py` (structure) and re-read the touched sections across editions (facts).
4. If the fact is a ✅/⚙ status change, ensure **every** edition's marker is updated — overclaiming a
   design item as implemented is the highest-severity fact error.

### B. The structure changed (add / rename / reorder / split a section)
1. Edit `SKELETON.md`: add the new ID + its canonical facts + dials (or rename/move — keep IDs stable
   where possible; a rename of *title* is fine, a change of *ID* ripples to every edition marker).
2. Run `python3 _meta/scaffold.py <edition>` for each edition to insert the new section stub in place.
3. Author the new section in each non-`Skip` edition.
4. Run `check-skeleton.py` → must exit 0 before commit.

## Running the tools

```bash
# from the repo root
python3 docs/baseAgentForBeginners/_meta/check-skeleton.py        # conformance (CI gate)
python3 docs/baseAgentForBeginners/_meta/scaffold.py reference    # (re)generate an edition's skeleton
python3 docs/baseAgentForBeginners/_meta/scaffold.py --all        # all four editions
```

`scaffold.py` is **non-destructive**: it creates missing section stubs and never overwrites authored
prose (pass `--force` only to reset a stub). `check-skeleton.py` returns non-zero on drift, so it can
gate a commit or CI.

## Why enforce structure but not facts mechanically

Structure (which IDs appear where) is checkable by a script and so it is. Facts require judgement —
they are kept honest by the **verification pass** (technical-validator / adversarial / conflict-auditor
against the repo) that runs on the skeleton **before** editions are authored, and again in the final
consistency pass. A wrong map would propagate into four books, so the map is audited first.
