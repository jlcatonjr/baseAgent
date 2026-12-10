# Tests for "is failure independent of X?"

| Question | Unit | Test | Report |
|---|---|---|---|
| Failure rate differs by a factor (model, provider, substrate, block, seed) | calls (k of n per group) | Pearson χ² on the k/(n−k) table; exact/Monte-Carlo when expected < 5 | χ², df, p, Cramér's V; per-group rate with Wilson 95% CI |
| Same, controlling for time | calls within time windows | Cochran–Mantel–Haenszel, or χ² within each window, or a permutation test that shuffles labels within windows | stratified p; whether the effect survives |
| Failures cluster in time | failures per time bin | index of dispersion (variance/mean) vs Poisson, with a χ² test (df = bins−1); runs/burst lengths | VMR, p; top bins |
| Per-cell failure counts overdispersed | cells | compare with a binomial at the pooled rate | share of cells with ≥1 failure vs expected |
| Unusable output depends on prompt | calls with prompt features | χ² by seam / n options / mode; logistic regression if many features | rates and CIs |
| Multiple factors scanned | — | Holm–Bonferroni across the family | adjusted p |

Interpretation guards:
- A model effect and a time effect are confounded when models ran at different times. Report the stratified
  result before the pooled one.
- In the battery, model and served provider are nested (each model routes to its own providers). A "model"
  effect for infrastructure failures is a model-endpoint effect; it says nothing about the model's weights.
- Huge n makes tiny differences significant: lead with effect sizes.
