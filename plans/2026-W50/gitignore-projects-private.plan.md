# Plan: `.gitignore` and Public-Site Exposure Hardening for Local Private Workspaces

- **Date:** 2026-12-11
- **Branch:** `chore/gitignore-projects-private` (off `origin/main`)
- **Scope:** Public-release hygiene only (no code behavior changes, no public documentation changes).

## Changes

1. **`.gitignore`** (derived-repo-owned region below `# <<< researchteam:managed`):
   - Ignore local-only `Projects-private/` directory so an independent local working directory is never tracked in the public repository.
   - Extend correspondence ignore patterns alongside existing `**/letter-to-*` and `**/reply-to-*` with `**/reply-from-*`, `**/note-to-*`, and `**/brief-to-*`.
2. **`tests/test_public_site_exposure.py` & `scripts/build_api_site.py`**:
   - Add `Projects-private/` to `PATTERNS` and `_INTERNAL` so the public documentation build gate and public changelog renderer stay in step and never emit that path.

## Verification

1. Confirm `git ls-tree -r --name-only origin/main` has zero matches for the new ignore patterns.
2. Confirm `git check-ignore -v Projects-private/sample.md` matches `.gitignore`.
3. Run `pytest tests/test_public_site_exposure.py` and confirm all tests pass.
