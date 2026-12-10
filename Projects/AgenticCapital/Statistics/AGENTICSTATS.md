# Using agenticStats for AgenticCapital statistics

For John Schuler and Kevin Vallier. Checked against agenticStats `v0.2.0-beta.1` (commit `7a4dc22c`, 2026-11-19; first written for `58071879`).

## What it is

[agenticStats](https://github.com/jlcatonjr/agenticStats) (private) is the project's stable home for statistical
methods. It holds:
- a catalogue of methods, each with a stated validation status;
- a tested Python package, `agenticstats`;
- practice standards;
- a verified canon of sources.

It holds no project data. You are invited as collaborators with Write access.

**Using it is optional.** You don't need agenticStats for any baseAgent work, and your existing R and Python code in
this folder stays as it is. It's there if it saves you effort.

**Getting access, browsing it and finding a method:** see `docs/operator/agenticstats-access.md`.

## Install, pinned

1. Accept the GitHub invitation, and make sure your SSH key is registered with GitHub.
2. In your baseAgent checkout, with your usual `.venv`:

   ```bash
   pip install -c Projects/AgenticCapital/Statistics/stats-constraints.txt -e ".[stats]"
   ```

   This installs agenticstats at the commit pinned in `pyproject.toml`.
   - **Use the constraints file.** It holds every dependency at a version vetted under baseAgent's Rule S-10.
     Without it, pip would take releases that are days old, and on Python 3.13+ a pre-release of `wrapt`.
   - **Check:** `pip check` should report no broken requirements.
3. **To take a newer agenticStats,** move the pin in a baseAgent pull request, re-vet the constraints, and rerun your
   checks.

The extra isn't part of baseAgent's base install or its CI.

## What came from your work

Credited in agenticStats' `NOTICE`, under Apache-2.0.

### The bounded-mean KL bound

- **Functions** (`agenticstats.inference.bounded_mean`):
  - `kl_upper_bound(mean, n, alpha)`;
  - `kl_lower_bound(mean, n, alpha)`;
  - `bounded_mean_bound(x, alpha=0.05, side="upper")`, where `x` is data in [0, 1].
- **Catalogue entry:** `methods/nonparametric-semiparametric/bounded-mean-kl-bound` (`ast:0009`, status
  `unit-tested`).
- **Sources:**
  - John's lower-bound inversion in
    `Projects/AgenticCapital/Statistics/review-response-2026-11-08/summarize_results.R`;
  - Kevin's primary upper bound in `Projects/AgenticCapital/experiment1/analysis/analysis.py`.
- **Levels.** `alpha` is the one-sided level of each bound.
  - Under Bonferroni over m contrasts, pass a/m for a single one-sided bound, or a/(2m) per side for a two-sided
    interval.
  - The primary C6 analysis uses one-sided bounds at a/2 with a = 0.05/8, which is 0.003125 (`analysis.py`, its
    docstring).
- **Switching the C6 code to it.** First check inside baseAgent that it reproduces your saved bounds exactly. Never
  commit Experiment 1 data or results to agenticStats.

### Standards

- `practice/bayesian-reporting.md`: prior and posterior predictive checks, sampler gates, the escalation ladder,
  seeds, joint events, MCSE, and pre- and post-data labels.
- `practice/reproducibility.md` items 7–9: hashing the executed sources, refusing to overwrite outputs, and guarding
  retries.
- `practice/estimation-reporting.md` item 8: disclosing a preregistration ambiguity.

## Consent

These were adapted before you had answered. If you'd rather a piece not be used, say so. Each one is its own commit
and can be reverted, or rewritten from the primary sources alone.

## Contributing methods

Read agenticStats' `CONTRIBUTING.md`. In short:
- Work on a branch and open a pull request. It needs one approving review from a collaborator other than its author.
- `bash tools/check.sh` must pass. The CI that runs it isn't on yet.
- `main` is protected by convention: no direct pushes, no force-pushes.
- Each method needs a catalogue entry with verified sources. Its tests use synthetic fixtures only.
- Status rises only on agenticStats' own tests.

Candidates from the review:
- the conjugate Dirichlet-process posterior with the tail bracket;
- the run-level cluster bootstrap;
- the hierarchical Normal and zero/one-inflated logistic-Normal Stan models. These wait on a Stan extra that is still
  being reviewed.

## R

agenticStats is Python. An R implementation can join as a reference cross-check, skipped when R is absent. The
bounded-mean method already has an optional R cross-check, in its `validation/test_bounded_mean.py`.
