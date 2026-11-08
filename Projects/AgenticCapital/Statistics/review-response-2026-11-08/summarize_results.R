# Reproduce post-data descriptive summaries, uncertainty and figures for the review response.
# Lifecycle: retained reporting entrypoint; run after prepare_inputs.py. No fitting or provider calls.
suppressPackageStartupMessages(library(tidyverse))
args <- commandArgs(trailingOnly = FALSE)
script <- sub('^--file=', '', args[str_detect(args, '^--file=')][1])
out <- dirname(normalizePath(script))
set.seed(20261108)
B <- 4999L
runs <- read_csv(file.path(out, 'run_inputs.csv'), show_col_types = FALSE)
metrics <- names(runs)[match('eff', names(runs)):ncol(runs)]
runs <- runs |> mutate(policy = if_else(model == 'control', policy, parameterization),
  group = str_c(model, version, world, grid_step, policy, sep = '|'))
keys <- runs |> distinct(group, model, version, world, grid_step, policy, parameterization)
boot <- list()
summaries <- runs |> group_split(group) |> map_dfr(function(x) {
  key <- first(x$group)
  values <- as.matrix(select(x, all_of(metrics)))
  defined <- !is.na(values)
  values[!defined] <- 0
  w <- rmultinom(B, nrow(x), rep(1 / nrow(x), nrow(x)))
  means <- crossprod(w, values) / crossprod(w, defined * 1)
  colnames(means) <- metrics
  boot[[key]] <<- means
  tibble(group = key, metric = metrics, runs_total = nrow(x), runs_defined = colSums(defined),
    mean = colSums(values) / colSums(defined),
    lo95 = map_dbl(seq_along(metrics), ~ if (all(is.na(means[, .x]))) NA_real_ else quantile(means[, .x], .025, na.rm = TRUE)),
    hi95 = map_dbl(seq_along(metrics), ~ if (all(is.na(means[, .x]))) NA_real_ else quantile(means[, .x], .975, na.rm = TRUE)))
}) |> left_join(keys, by = 'group')
write_csv(summaries, file.path(out, 'descriptive_summaries.csv'), na = '')
get_key <- function(model, version, world, policy, grid = 5) {
  k <- keys |> filter(.data$model == .env$model, .data$version == .env$version,
    .data$world == .env$world, .data$policy == .env$policy, grid_step == grid) |> pull(group)
  stopifnot(length(k) == 1L)
  k
}
compare <- function(model, version, world, policy, ref_model, ref_policy, metric, label) {
  k <- get_key(model, version, world, policy); z <- get_key(ref_model, version, world, ref_policy)
  values <- boot[[k]][, metric] - boot[[z]][, metric]
  get_mean <- function(g) summaries |> filter(group == g, .data$metric == .env$metric) |> pull(mean)
  tibble(model, version, world, comparison = label, metric,
    mean = get_mean(k) - get_mean(z), lo95 = quantile(values, .025, na.rm = TRUE),
    hi95 = quantile(values, .975, na.rm = TRUE))
}
cohorts <- runs |> filter(model != 'control', phase == 'confirmatory') |> distinct(model, version)
comparisons <- pmap_dfr(cohorts, function(model, version) {
  market <- tibble(world = c('symmetric', 'steep', 'lopsided'), policy = c('LS-B', 'LT-B', 'LL-B')) |>
    pmap_dfr(function(world, policy) map_dfr(c('price','signed_err','abs_err','within_run_price_sd','eff'),
      ~ compare(model, version, world, policy, 'control', 'ZI-C', .x, 'Tier B minus ZI-C')))
  changes <- map_dfr(c('eff','trades','extramarginal_share','resid_continuous'),
    ~ compare(model, version, 'symmetric', 'LS-B', model, 'LS-A', .x, 'Tier B minus Tier A'))
  bind_rows(market, changes,
    compare(model, version, 'symmetric', 'LS-U', model, 'LS-B', 'eff', 'Without minus with no-loss rule'))
})
write_csv(comparisons, file.path(out, 'descriptive_differences.csv'))
# Display signed price shift, within-run dispersion and mean buyer share separately.
# Wide views remain generated from the single validated summary table.
price <- summaries |> filter(grid_step == 5, model != 'control', policy %in% c('LS-B','LT-B','LL-B'),
  metric %in% c('price','signed_err','abs_err','within_run_price_sd','buyer_share'))
write_csv(price, file.path(out, 'price_and_distribution.csv'))
allocation <- summaries |> filter(world == 'symmetric', grid_step == 5,
  (model != 'control' & policy %in% c('LS-B','LS-A','LS-U')) |
  (model == 'control' & policy %in% c('ZI-C','ZI-U','TAKE','GD')),
  metric %in% c('eff','trades','extramarginal_share','resid_continuous','resid_feasible',
    'gains_shortfall','allocation_residual','buyer_share','exposure_share','realized_loss_share','take_gap')) |>
  filter(!(metric == 'buyer_share' & policy %in% c('LS-U', 'ZI-U')))
write_csv(allocation, file.path(out, 'allocation_and_losses.csv'))
# Compare control means across matched versions. Repeated blocks are not independent replications.
control_stability <- summaries |> filter(model == 'control', grid_step == 5) |>
  group_by(world, policy, metric) |>
  summarise(versions = n_distinct(version), min_mean = if (all(is.na(mean))) NA_real_ else min(mean, na.rm = TRUE),
    max_mean = if (all(is.na(mean))) NA_real_ else max(mean, na.rm = TRUE),
    spread = max_mean - min_mean, .groups = 'drop')
write_csv(control_stability, file.path(out, 'control_version_stability.csv'))
# Invert the same bounded-mean Bernoulli-KL tail form for an explicitly post-data lower bound.
# Saved primary upper bounds and classifications remain unchanged.
kl <- function(q, p) {
  if (q == 0) return(-log1p(-p))
  if (q == 1) return(-log(p))
  q * log(q / p) + (1 - q) * log((1 - q) / (1 - p))
}
lower_bound <- function(q, n, alpha = .003125) {
  if (q == 0) return(0)
  uniroot(function(p) n * kl(q, p) - log(1 / alpha), c(.Machine$double.xmin, q), tol = 1e-12)$root
}
primary_c6 <- read_csv(file.path(out, 'primary_c6.csv'), show_col_types = FALSE) |>
  mutate(postdata_lower_bound = map2_dbl(llm_mean, llm_n, lower_bound),
    postdata_alpha = .003125, note = 'Post-data lower bound; does not replace saved primary classification')
write_csv(primary_c6, file.path(out, 'c6_rates_and_bounds.csv'))
# Verify the new summary means against retained confirmatory effects.
effects <- read_csv(file.path(out, 'primary_effects.csv'), show_col_types = FALSE)
checks <- effects |> filter(contrast %in% c('C1','C2','C3','C4','C5','C7')) |>
  mutate(world = case_when(contrast %in% c('C3','C4') ~ 'steep', contrast == 'C5' ~ 'lopsided', TRUE ~ 'symmetric'),
    metric = if_else(contrast %in% c('C1','C3','C7'), 'eff', 'abs_err'),
    comparison = if_else(contrast == 'C7','Tier B minus Tier A','Tier B minus ZI-C')) |>
  left_join(comparisons, by = c('model','world','metric','comparison')) |>
  mutate(absolute_difference = abs(estimate - mean))
stopifnot(nrow(checks) == 30L, all(checks$absolute_difference < 1e-10))
write_csv(checks, file.path(out, 'saved_effect_parity.csv'))
# Three exportable figures show actual magnitudes, avoiding significance-label rankings.
pretty_names <- c('gpt-4o-mini'='GPT-4o-mini','gemma-4-31b-it-deepinfra'='Gemma 4 31B',
  'gemini-3.1-flash-lite'='Gemini 3.1 Flash Lite','jev-1.13'='Jev 1.13','gpt-6-luna'='GPT-6-luna')
base_theme <- theme_minimal(base_size = 10) + theme(panel.grid.minor = element_blank(), legend.position = 'bottom')
p <- comparisons |> filter(comparison == 'Tier B minus ZI-C', metric == 'price') |>
  mutate(Model = unname(pretty_names[model]), World = factor(world, c('symmetric','steep','lopsided'))) |>
  ggplot(aes(mean, fct_reorder(Model, mean), colour = World)) +
  geom_vline(xintercept = 0, colour = 'grey70') +
  geom_pointrange(aes(xmin = lo95, xmax = hi95), position = position_dodge(width = .55)) +
  labs(x = 'Mean transaction-price difference from matched ZI-C (price units)', y = NULL,
    caption = 'Equal-run means; descriptive marginal 95% run-bootstrap intervals. No model-to-model test.') + base_theme
 ggsave(file.path(out, 'signed_price_shifts.pdf'), p, width = 8, height = 4)
p <- allocation |> filter(model != 'control', metric == 'eff') |>
  mutate(Model = unname(pretty_names[model]), Condition = recode(policy, `LS-A`='Tier A, no-loss', `LS-B`='Tier B, no-loss', `LS-U`='Tier B, unconstrained')) |>
  ggplot(aes(mean * 100, Model, colour = Condition)) +
  geom_vline(xintercept = 100 * (summaries |> filter(model == 'control', version == 'v16',
    world == 'symmetric', grid_step == 5, policy == 'ZI-C', metric == 'eff') |> pull(mean)),
    linetype = 'dashed', colour = 'grey35') +
  geom_vline(xintercept = 100 * (summaries |> filter(model == 'control', version == 'v16',
    world == 'symmetric', grid_step == 5, policy == 'ZI-U', metric == 'eff') |> pull(mean)),
    linetype = 'dotted', colour = 'grey35') +
  geom_pointrange(aes(xmin = lo95 * 100, xmax = hi95 * 100), position = position_dodge(width = .6)) +
  labs(x = 'Symmetric-world allocative efficiency (%)', y = NULL,
    caption = 'Descriptive marginal 95% run-bootstrap intervals. Dashed line: ZI-C (95.2%); dotted: ZI-U (7.4%).') + base_theme
 ggsave(file.path(out, 'symmetric_efficiency_levels.pdf'), p, width = 8, height = 4)
writeLines(capture.output(sessionInfo()), file.path(out, 'R-sessionInfo.txt'))
write_json <- function(x, name) jsonlite::write_json(x, file.path(out,name), auto_unbox = TRUE, pretty = TRUE)
write_json(list(seed=20261108, resamples=B, inference='Post-data marginal percentile run bootstrap; no multiplicity adjustment; independent resampling across parameterizations; shared control blocks are reused', max_primary_mean_difference=max(checks$absolute_difference), provider_calls=0), 'report_manifest.json')
cat('Descriptive summaries complete:', nrow(summaries), 'rows; primary means match.\n')
