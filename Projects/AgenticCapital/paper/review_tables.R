# Manuscript presentation of the dated review-response outputs. No resampling or refitting.
suppressPackageStartupMessages(library(tidyverse))
review_dir <- file.path(repo_root, 'Projects', 'AgenticCapital', 'Statistics', 'review-response-2026-11-08')
review_read <- function(name) read_csv(file.path(review_dir, name), show_col_types = FALSE, na = c('', 'NA', 'NaN'))
review_summary <- review_read('descriptive_summaries.csv')
review_diff <- review_read('descriptive_differences.csv')
review_coverage <- review_read('coverage.csv')
review_c6 <- review_read('c6_rates_and_bounds.csv')
review_c8 <- review_read('primary_c8.csv')
review_reversed <- review_read('reversed_menu.csv')
review_interaction <- review_read('saved_interactions.csv')
review_ambiguity <- review_read('index_ambiguity_counts.csv')
review_roles <- review_read('role_summaries.csv')
review_role_counts <- review_read('role_pooled_counts.csv')
review_conditions <- review_read('ambiguity_by_condition.csv')
review_accounting <- review_read('allocation_accounting.csv')
review_plans <- review_read('plan_provenance.csv')
review_screens <- review_read('screen_inventory.csv')
review_names <- c('gpt-4o-mini'='GPT-4o-mini','gemma-4-31b-it-deepinfra'='Gemma 4 31B',
  'gemini-3.1-flash-lite'='Gemini 3.1 Flash Lite','jev-1.13'='Jev 1.13','gpt-6-luna'='GPT-6-luna')
stopifnot(sum(review_coverage$n) == 2983L, nrow(review_coverage) == 25L,
  nrow(review_c6) == 10L, nrow(review_c8) == 25L, nrow(review_reversed) == 10L,
  nrow(review_diff) == 100L,
  all(review_read('saved_effect_parity.csv')$absolute_difference < 1e-10))
review_fmt <- function(mean, lo95, hi95, scale = 1, digits = 2) {
  if (!is.finite(mean)) return('undefined')
  sprintf(paste0('%.',digits,'f [%.',digits,'f, %.',digits,'f]'), mean*scale,lo95*scale,hi95*scale)
}
review_value <- function(model, policy, metric, scale = 1, digits = 2) {
  x <- review_summary |> filter(.data$model == .env$model, .data$policy == .env$policy,
    .data$metric == .env$metric, grid_step == 5)
  stopifnot(nrow(x) == 1L)
  review_fmt(x$mean,x$lo95,x$hi95,scale,digits)
}
review_control <- function(policy, metric, scale = 1, digits = 2, version = 'v16') {
  x <- review_summary |> filter(model == 'control', .data$policy == .env$policy,
    .data$metric == .env$metric, world == 'symmetric', grid_step == 5, .data$version == .env$version)
  stopifnot(nrow(x) == 1L)
  review_fmt(x$mean,x$lo95,x$hi95,scale,digits)
}
review_ids <- names(review_names)
review_n <- function(id, parameterization) {
  x <- review_coverage |> filter(model == id, .data$parameterization == .env$parameterization) |> pull(n)
  stopifnot(length(x) == 1L); x
}
# Add sample sizes to the existing effect table without altering any estimate or interval.
effect_table <- effect_table |> mutate(`Runs (first / reference)` = map2_chr(Model, Contrast, function(name, code) {
  id <- names(effect_model_names)[match(name, effect_model_names)]
  target <- if (code %in% c('C3','C4')) 'LT-B' else if (code == 'C5') 'LL-B' else 'LS-B'
  str_c(review_n(id,target), ' / ', if (code == 'C7') review_n(id,'LS-A') else 1000L)
})) |> select(Model, Contrast, `Runs (first / reference)`, everything())
no_loss_table <- map_dfr(review_ids, function(id) tibble(Model = review_names[[id]],
  `No-loss efficiency (%)` = review_value(id,'LS-B','eff',100),
  `Unconstrained efficiency (%)` = review_value(id,'LS-U','eff',100),
  `Unconstrained realized-loss share (%)` = review_value(id,'LS-U','realized_loss_share',100),
  `Primary C6 label` = review_c6 |> filter(model == id) |> slice(1) |> pull(classification)))
no_loss_table <- bind_rows(no_loss_table, tibble(Model='ZI-C / ZI-U',
  `No-loss efficiency (%)`=review_control('ZI-C','eff',100),
  `Unconstrained efficiency (%)`=review_control('ZI-U','eff',100),
  `Unconstrained realized-loss share (%)`=review_control('ZI-U','realized_loss_share',100),
  `Primary C6 label`='Comparator')) |> rename(Policy=Model)
allocation_table <- map_dfr(c(review_ids, 'ZI-C','TAKE','GD'), function(id) {
  v <- function(metric,scale=1,digits=2) if (id %in% review_ids) review_value(id,'LS-B',metric,scale,digits) else review_control(id,metric,scale,digits)
  tibble(Policy = if (id %in% review_ids) review_names[[id]] else id,
    `Efficiency (%)`=v('eff',100), `Trades per period`=v('trades'),
    `Extramarginal trades (%)`=v('extramarginal_share',100), `Remaining gains per period`=v('resid_continuous'))
})
tier_a_table <- map_dfr(review_ids, function(id) tibble(Model=review_names[[id]],
  `Tier A efficiency (%)`=review_value(id,'LS-A','eff',100),
  `Trades per period`=review_value(id,'LS-A','trades'),
  `Remaining gains per period`=review_value(id,'LS-A','resid_continuous')))
price_distribution_table <- map_dfr(c(review_ids,'ZI-C','TAKE','GD'), function(id) {
  v <- function(metric,scale=1) if (id %in% review_ids) review_value(id,'LS-B',metric,scale) else review_control(id,metric,scale)
  tibble(Policy=if (id %in% review_ids) review_names[[id]] else id,
    `Signed price bias`=v('signed_err'), `Within-run price SD`=v('within_run_price_sd'),
    `Buyers' share of gains (%)`=v('buyer_share',100))
})
control_take_table <- map_dfr(c('ZI-C','GD','TAKE'), function(id) tibble(Control=id,
  `Take gap (pp)`=review_control(id,'take_gap',100), `Efficiency (%)`=review_control(id,'eff',100)))
interaction_table <- review_interaction |> transmute(Model=unname(review_names[model]),
  `Institution interaction (pp), mean [95% interval]`=pmap_chr(list(estimate,lo95,hi95), ~review_fmt(..1,..2,..3,100)))
reversed_table <- review_reversed |> mutate(flag = as.logical(flag)) |>
  select(model,metric,usable_states,same_order,reversed_order,flag) |>
  pivot_wider(names_from=metric, values_from=c(usable_states,same_order,reversed_order,flag)) |>
  transmute(Model=unname(review_names[model]), `Usable states / 50`=usable_states_price,
    `Price agreement, same / reversed (%)`=sprintf('%.1f / %.1f',100*same_order_price,100*reversed_order_price),
    `Price position flag`=if_else(flag_price,'yes','no'),
    `Consequence position flag`=if_else(flag_consequence,'yes','no'))
coverage_table <- review_coverage |> mutate(Model=unname(review_names[model])) |>
  select(Model, parameterization,n) |> pivot_wider(names_from=parameterization,values_from=n)
c6_table <- review_c6 |> transmute(Model=unname(review_names[model]), Rate=recode(metric,
  exposure_share='Exposure',realized_loss_share='Realized loss'), `Defined runs`=llm_n,
  `LLM mean (%)`=sprintf('%.2f',100*llm_mean),`Primary upper bound (%)`=sprintf('%.2f',100*llm_ucb),
  `ZI-U mean (%)`=sprintf('%.2f',100*ziu_mean),`ZI-U primary lower bound (%)`=sprintf('%.2f',100*ziu_lcb),
  `Post-data LLM lower bound (%)`=sprintf('%.2f',100*postdata_lower_bound))
c8_table <- review_c8 |> transmute(Model=unname(review_names[model]),Control=control,
  `LLM / control runs`=map_chr(model,~str_c(review_n(.x,'LS-B'),' / 1000')),
  `Efficiency difference (pp)`=sprintf('%.3f',100*diff), `Saved lower bound (pp)`=sprintf('%.3f',100*lower))
price_full_table <- review_summary |> filter(model != 'control', grid_step==5, policy %in% c('LS-B','LT-B','LL-B'),
  metric %in% c('signed_err','abs_err','within_run_price_sd','buyer_share')) |>
  mutate(Model=unname(review_names[model]),Value=pmap_chr(list(mean,lo95,hi95,metric),
    ~review_fmt(..1,..2,..3,if (..4=='buyer_share') 100 else 1))) |>
  select(Model,World=world,`Defined runs`=runs_defined,metric,Value) |>
  pivot_wider(names_from=metric, values_from=Value) |>
  rename(`Signed price bias`=signed_err,`Absolute mean-price error`=abs_err,
    `Within-run price SD`=within_run_price_sd,`Buyers' share (%)`=buyer_share)
ambiguity_table <- review_ambiguity |> transmute(Model=unname(review_names[model]),
  `Usable replies`=usable,`Possible price/index ambiguities`=possible_ambiguous,
  `Possible share of usable (%)`=sprintf('%.2f',100*possible_ambiguous/usable),
  `Caught price replies`=caught_prices) |> arrange(match(Model, review_names))
ambiguity_condition_table <- review_conditions |> filter(role=='all', model!='jev-1.13') |>
  mutate(Model=unname(review_names[model]), `Candidates / usable (%)`=sprintf('%s / %s (%.2f)',candidates,usable,100*candidate_share)) |>
  select(Model,Parameterization=parameterization,`Candidates / usable (%)`,`Caught price replies`=caught_prices) |>
  arrange(match(Model,review_names),Parameterization)
role_value <- function(id, metric, scale=1) {
  x <- review_roles |> filter(model==id, parameterization==if_else(id=='control','ZI-U','LS-U'), .data$metric==.env$metric)
  stopifnot(nrow(x)==1L)
  review_fmt(x$mean,x$lo95,x$hi95,scale)
}
role_ids <- c(review_ids,'control')
role_name <- function(id) if (id=='control') 'ZI-U' else review_names[[id]]
role_loss_table <- map_dfr(role_ids, function(id) tibble(Policy=role_name(id),
  `Any loss (%)`=role_value(id,'any_loss_share_buyer',100),
  `Buyer lost (%)`=role_value(id,'loss_share_buyer',100),
  `Seller lost (%)`=role_value(id,'loss_share_seller',100)))
initiated_loss_table <- map_dfr(role_ids, function(id) {
  counts <- function(side) {
    x <- review_role_counts |> filter(model==id, parameterization==if_else(id=='control','ZI-U','LS-U'),role==side)
    stopifnot(nrow(x)==1L)
    str_c(x$initiated_losses,' / ',x$initiated_trades)
  }
  tibble(Policy=role_name(id),`Seller losses / seller-initiated trades`=counts('seller'),
    `Seller equal-run rate (%)`=role_value(id,'own_loss_share_seller',100),
    `Buyer losses / buyer-initiated trades`=counts('buyer'),
    `Buyer equal-run rate (%)`=role_value(id,'own_loss_share_buyer',100))
})
role_detail_table <- map_dfr(role_ids,function(id) tibble(Policy=role_name(id),
  `Buyer mean quote`=role_value(id,'mean_quote_buyer'),`Seller mean quote`=role_value(id,'mean_quote_seller'),
  `Buyer gain per trade`=role_value(id,'gain_per_trade_buyer'),`Seller gain per trade`=role_value(id,'gain_per_trade_seller')))
accounting_table <- review_accounting |> mutate(Model=unname(review_names[model]),
  Value=pmap_chr(list(difference_from_zic,lo95,hi95),review_fmt)) |>
  select(Model,metric,Value) |> pivot_wider(names_from=metric,values_from=Value) |>
  rename(`Gains shortfall difference`=gains_shortfall,`Remaining gains difference`=resid_continuous,
    `Allocation remainder difference`=allocation_residual)
plan_table <- review_plans |> transmute(Model=unname(review_names[model]),Cohort=cohort,
  `Frozen plan (UTC)`=str_sub(str_replace(frozen_utc,'T',' '),1,16),
  `Approval date (UTC)`=str_sub(approval_utc,1,10), `Plan hash (prefix)`=str_sub(plan_sha,1,12))
screen_table <- review_screens |> group_by(stage,model) |> summarise(
  Results=str_c(condition,': ',status,' (',unusable,'/',prompts,' unusable)',collapse='; '), .groups='drop') |>
  rename(Stage=stage,Model=model)

review_finer <- read_csv(file.path(repo_root,"Projects","AgenticCapital","Statistics",
  "qualified-results-2026-11-07","finer_grid_qualifications.csv"), show_col_types = FALSE)
finer_table <- review_finer |> transmute(Model=unname(review_names[model]),
  `Grid-5 price-error difference`=sprintf("%.3f",spacing_5_difference),
  `Grid-1 price-error difference`=sprintf("%.3f",spacing_1_difference),
  `Point agreement`=if_else(point_agreement,"yes","no"),`Diagnostic runs`=diagnostic_runs)
