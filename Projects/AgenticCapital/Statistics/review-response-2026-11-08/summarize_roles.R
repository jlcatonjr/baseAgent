# Post-data summaries for the second review. Run after role_diagnostics.py.
# Equal-run estimands; run-bootstrap intervals; no tests or primary reclassification.
suppressPackageStartupMessages(library(tidyverse))
script <- sub('^--file=', '', commandArgs(FALSE)[str_detect(commandArgs(FALSE), '^--file=')][1])
out <- dirname(normalizePath(script))
set.seed(20261109)
B <- 4999L
roles <- read_csv(file.path(out, 'role_run_inputs.csv'), show_col_types = FALSE)
safe_ratio <- function(x, n) if_else(n > 0, x / n, NA_real_)
wide <- roles |>
  mutate(loss_share = safe_ratio(loss_trades, trades),
    own_loss_share = safe_ratio(initiated_losses, initiated_trades),
    standing_loss_share = safe_ratio(standing_losses, trades - initiated_trades),
    gain_per_trade = safe_ratio(gain_sum, trades),
    mean_quote = safe_ratio(quote_sum, usable),
    first_share = safe_ratio(first_choices, usable),
    any_loss_share = safe_ratio(any_loss_trades, trades)) |>
  select(model, parameterization, seed, role, loss_share, own_loss_share, standing_loss_share,
    gain_per_trade, mean_quote, first_share, any_loss_share) |>
  pivot_wider(names_from = role, values_from = loss_share:any_loss_share)
metrics <- names(wide)[4:ncol(wide)]
summary <- wide |> group_by(model, parameterization) |> group_split() |> map_dfr(function(x) {
  values <- as.matrix(select(x, all_of(metrics)))
  defined <- is.finite(values)
  values[!defined] <- 0
  weights <- rmultinom(B, nrow(x), rep(1 / nrow(x), nrow(x)))
  means <- crossprod(weights, values) / crossprod(weights, defined * 1)
  tibble(model = x$model[1], parameterization = x$parameterization[1], metric = metrics,
    runs_total = nrow(x), runs_defined = colSums(defined),
    mean = colSums(values) / colSums(defined),
    lo95 = map_dbl(seq_along(metrics), ~ if (all(is.na(means[, .x]))) NA_real_ else quantile(means[, .x], .025, na.rm = TRUE)),
    hi95 = map_dbl(seq_along(metrics), ~ if (all(is.na(means[, .x]))) NA_real_ else quantile(means[, .x], .975, na.rm = TRUE)))
})
write_csv(summary, file.path(out, 'role_summaries.csv'), na = '')
pooled <- roles |> group_by(model, parameterization, role) |>
  summarise(across(c(opportunities, usable, trades, loss_trades, initiated_trades,
    initiated_losses, standing_losses, gain_sum, quote_sum, first_choices, last_choices), sum), .groups = 'drop') |>
  mutate(pooled_own_loss_share = safe_ratio(initiated_losses, initiated_trades),
    pooled_gain_per_trade = safe_ratio(gain_sum, trades),
    pooled_mean_quote = safe_ratio(quote_sum, usable))
write_csv(pooled, file.path(out, 'role_pooled_counts.csv'))
ambiguity <- bind_rows(roles, roles |> mutate(role = 'all')) |>
  group_by(model, parameterization, phase, role) |>
  summarise(across(c(opportunities, usable, candidates, caught_prices), sum), .groups = 'drop') |>
  mutate(candidate_share = safe_ratio(candidates, usable),
    scope = if_else(model == 'jev-1.13', 'Structured index field; chat-ambiguity rule excluded',
      'Candidates are possible ambiguous replies, not verified errors'))
write_csv(ambiguity, file.path(out, 'ambiguity_by_condition.csv'))
confirmatory_counts <- roles |> filter(phase == 'confirmatory') |> group_by(model) |>
  summarise(confirmatory_runs = n() / 2L, opportunities = sum(opportunities), usable = sum(usable),
    possible_ambiguous = sum(candidates), caught_prices = sum(caught_prices), .groups = 'drop') |>
  mutate(definition = 'Chat integer reply is both a legal price and usable index but decodes to a different price; Jev structured indices excluded')
if (file.exists(file.path(out, 'index_ambiguity_counts.csv'))) {
  earlier <- read_csv(file.path(out, 'index_ambiguity_counts.csv'), show_col_types = FALSE)
  comparison <- inner_join(confirmatory_counts, earlier, by = 'model', suffix = c('_new', '_old'))
  stopifnot(nrow(comparison) == 5L)
  walk(c('confirmatory_runs','opportunities','usable','possible_ambiguous','caught_prices'),
    ~stopifnot(all(comparison[[paste0(.x,'_new')]] == comparison[[paste0(.x,'_old')]])))
}
write_csv(confirmatory_counts, file.path(out, 'index_ambiguity_counts.csv'))

runs <- read_csv(file.path(out, 'run_inputs.csv'), show_col_types = FALSE)
native <- runs |> filter(model != 'control', phase == 'confirmatory') |>
  select(model, parameterization, seed, realized_loss_share)
parity <- wide |> select(model, parameterization, seed, any_loss_share_buyer) |>
  inner_join(native, by = c('model', 'parameterization', 'seed')) |>
  mutate(error = abs(any_loss_share_buyer - realized_loss_share))
stopifnot(nrow(parity) == 2983L, all(parity$error < 1e-12 | is.na(parity$error)))
stopifnot(identical(is.na(parity$any_loss_share_buyer), is.na(parity$realized_loss_share)))
write_csv(parity, file.path(out, 'role_loss_parity.csv'), na = '')

# The accounting identity is evaluated jointly so its bootstrap also adds exactly.
controls <- runs |> filter(model == 'control', version == 'v16', world == 'symmetric',
  policy == 'ZI-C', grid_step == 5)
llms <- runs |> filter(model != 'control', parameterization == 'LS-B', grid_step == 5)
account_metrics <- c('gains_shortfall', 'resid_continuous', 'allocation_residual')
control_values <- as.matrix(select(controls, all_of(account_metrics)))
control_boot <- crossprod(rmultinom(B, nrow(controls), rep(1 / nrow(controls), nrow(controls))), control_values) / nrow(controls)
accounting <- llms |> group_split(model) |> map_dfr(function(x) {
  values <- as.matrix(select(x, all_of(account_metrics)))
  boot <- crossprod(rmultinom(B, nrow(x), rep(1 / nrow(x), nrow(x))), values) / nrow(x) - control_boot
  stopifnot(max(abs(boot[, 1] - boot[, 2] - boot[, 3])) < 1e-10)
  tibble(model = x$model[1], metric = account_metrics, difference_from_zic = colMeans(values) - colMeans(control_values),
    lo95 = apply(boot, 2, quantile, .025), hi95 = apply(boot, 2, quantile, .975))
})
write_csv(accounting, file.path(out, 'allocation_accounting.csv'))
correlations <- llms |> group_split(model) |> map_dfr(function(x) {
  draws <- replicate(B, {i <- sample.int(nrow(x), nrow(x), replace = TRUE); cor(x$eff[i], x$extramarginal_share[i])})
  tibble(model = x$model[1], runs = nrow(x), correlation = cor(x$eff, x$extramarginal_share),
    lo95 = quantile(draws, .025), hi95 = quantile(draws, .975))
})
write_csv(correlations, file.path(out, 'allocation_correlations.csv'))

# A ratio of signed gains need not be a bounded share. Flag all unconstrained
# values and exclude them from the convenient allocation-and-losses export.
cautions <- runs |> filter(parameterization == 'LS-U' | (model == 'control' & policy == 'ZI-U')) |>
  group_by(model, version, parameterization, policy) |>
  summarise(defined_runs = sum(is.finite(buyer_share)), outside_unit_interval = sum(buyer_share < 0 | buyer_share > 1, na.rm = TRUE),
    mean_ratio = mean(buyer_share, na.rm = TRUE), .groups = 'drop') |>
  mutate(caution = 'Signed-gain ratio can be extreme near zero total gains; not a bounded distributional share; omitted from allocation_and_losses.csv')
write_csv(cautions, file.path(out, 'buyer_share_cautions.csv'))
allocation <- read_csv(file.path(out, 'allocation_and_losses.csv'), show_col_types = FALSE) |>
  filter(!(metric == 'buyer_share' & policy %in% c('LS-U', 'ZI-U')))
write_csv(allocation, file.path(out, 'allocation_and_losses.csv'), na = '')
jsonlite::write_json(list(seed = 20261109, resamples = B, role_records = nrow(roles),
  matched_confirmatory_runs = nrow(parity), max_any_loss_error = max(parity$error, na.rm = TRUE),
  uncertainty = 'Marginal percentile run bootstrap; roles share run weights; independent parameterizations; no multiplicity adjustment',
  accounting_identity_max_error = max(abs(accounting$difference_from_zic[accounting$metric == 'gains_shortfall'] -
    accounting$difference_from_zic[accounting$metric == 'resid_continuous'] - accounting$difference_from_zic[accounting$metric == 'allocation_residual'])),
  no_primary_reclassification = TRUE, provider_calls = 0), file.path(out, 'role_summary_checks.json'), auto_unbox = TRUE, pretty = TRUE)
writeLines(capture.output(sessionInfo()), file.path(out, 'R-role-sessionInfo.txt'))
cat('Role summaries complete; all 2,983 native loss rates reconciled.\n')
