"""baseagent.analytics.adapters: importers that turn a study's own result files into baseagent experiments
(`baseagent-experiment/v1` and `baseagent-manifest/v1` in a results root), so the analytics pages read them unchanged.
EXPERIMENTAL (STABILITY.md).

    exp1    Experiment 1's control records and T51 run results (metaplan P1, with P4's `llm`, P5's phase, tier and
            cohort, and P7's `checks`). Gated: it imports only files a verified release covers, or the synthetic
            fixtures in analytics/fixtures/exp1-shapes/.

An adapter reads source files and writes one new experiment folder per import through an `OutputDir` (create-only). It
never edits a source file, and it maps only the keys it knows: an unknown key halts the import instead of being
dropped or guessed at.
"""
