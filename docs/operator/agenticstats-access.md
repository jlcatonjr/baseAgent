# Accessing agenticStats from baseAgent

**agenticStats** (`github.com/jlcatonjr/agenticStats`, **private**) is the shared home for the project's statistical
methods. It holds no project data. It contains:
- a catalogue of methods, each with its sources, the conventions to report and its validation status;
- a tested Python package, `agenticstats`;
- practice standards for reproducibility, reporting and inference;
- templates, including replication packages, analysis plans and D3 figures for categorical clustering.

**Using it is optional.** Nothing in baseAgent requires it: the base install, CI and Experiment 1 don't depend on it.
Use it when it saves you work, and ignore it otherwise.

## 1. Get access

The repository is private, so you need to be a collaborator first.

1. **Accept the GitHub invitation.** John Schuler and Kevin Vallier have been invited with Write access. Anyone else
   asks Jim.
2. **Register an SSH key with GitHub,** if you haven't already. Check that it works:

   ```bash
   ssh -T git@github.com     # should greet you by your GitHub username
   ```

## 2. Read it

You don't have to install anything to read the methods.

- **On GitHub:** open `https://github.com/jlcatonjr/agenticStats` while signed in. Start with `GUIDE.md`, which maps
  the repository.
- **Locally:**

  ```bash
  git clone git@github.com:jlcatonjr/agenticStats.git
  ```

  Clone it beside your baseAgent checkout, not inside it.

### Where things are

| You want | Look in |
|---|---|
| A map of the repository | `GUIDE.md` |
| A method's definition, sources, conventions and pitfalls | `methods/<family>/<slug>/method.md` |
| Methods by property (family, data structure, assumptions, validation status, …) | `catalog/indexes/by-facet/<facet>/<value>.md` |
| The whole catalogue as data | `catalog/indexes/catalog.json` |
| Reporting and reproducibility standards | `practice/` (start with `practice/README.md`) |
| Templates | `templates/` |
| How to contribute | `CONTRIBUTING.md` |

**Validation status** tells you how far to trust a method. It runs from `proposed` (an entry only) and `documented` (sources only)
up through `implemented`, `unit-tested` and `cross-implemented` to `replicated` (reproduces a certified or published
value). `deprecated` marks a superseded method.
agenticStats' own rule is to rely on a method in a deliverable only at `unit-tested` or above.

## 3. Install the package (optional)

baseAgent pins agenticstats to one commit, through the `stats` extra in `pyproject.toml`, so the methods can't change
under you. From your baseAgent checkout, in your usual `.venv`:

```bash
pip install -c Projects/AgenticCapital/Statistics/stats-constraints.txt -e ".[stats]"
pip check                # should report no broken requirements
```

- **Always use the constraints file.** It holds each dependency at a version vetted under baseAgent's 14-day cooldown
  rule (S-10). Without it, pip takes releases that are days old, and on Python 3.13+ a pre-release of `wrapt`.
- **The pin and its vetting** are recorded in `references/pin-evidence/2026-11-19-agenticstats-0.2.0b1.md`. The pin is
  agenticStats `v0.2.0-beta.1`, a pre-release.
- **A newer version** comes only by moving the pin in a reviewed baseAgent pull request, with the constraints
  re-vetted.
- **A test that imports agenticstats** should start with `pytest.importorskip("agenticstats")`, since CI doesn't
  install the extra.

## 4. Cite what you use

If a deliverable relies on agenticStats:
- cite the method's catalogue entry and the agenticStats commit you used, as well as the method's primary sources;
- report the conventions that the entry lists.

If you copy a file from agenticStats into baseAgent, such as a template:
- copy it unchanged;
- add a `PROVENANCE.md` beside it that names the commit;
- make any change in agenticStats, then copy the file again.

## 5. Contribute (optional)

See agenticStats' `CONTRIBUTING.md`. In short:
- work on a branch and open a pull request;
- each pull request needs one approving review from a human collaborator other than its author (agents never approve);
- `bash tools/check.sh` must pass.

Never put project data, Experiment 1 records or unpublished results into agenticStats. Its tests use synthetic data
only.

## Related

- `Projects/AgenticCapital/Statistics/AGENTICSTATS.md`: for John and Kevin, covering what agenticStats took from
  their work and how it is credited.
- `.github/agents/references/adjacent-repos.md`: agenticStats' entry in the adjacent-repository registry.
