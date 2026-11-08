# Shared presentation helper for manuscript.Rmd and bayesian-supplement.Rmd.
# Presentation only: wrap PDF table columns and rotate the widest tables.
paper_table <- function(data, ...) {
  table_key <- paste(deparse(substitute(data)), collapse = " ")
  captions <- c(
    no_loss_table = "Symmetric efficiency and realized losses with and without the no-loss rule",
    role_loss_table = "Unconstrained realized losses by buyer and seller role",
    initiated_loss_table = "Losses on trades initiated by the losing trader: counts and equal-run rates",
    interaction_table = "Registered institution interaction, outside the primary contrast family",
    qualification_market_table = "Saved primary labels by policy and market environment",
    price_distribution_table = "Symmetric price direction, within-run dispersion and distribution of gains",
    allocation_table = "Symmetric Tier B trading volume and allocation",
    tier_a_table = "Symmetric Tier A activity and remaining gains",
    control_take_table = "Profitable-taking benchmark comparisons",
    reversed_table = "Registered reversed-menu diagnostic on constrained Tier B pilot states",
    coverage_table = "Confirmatory runs per policy and parameterization",
    price_full_table = "Extended price and distribution summaries",
    c6_table = "Loss-discipline rates and bounds",
    c8_table = "Saved efficiency comparisons with individual informed controls",
    ambiguity_table = "Confirmatory reply ambiguities and caught price replies",
    ambiguity_condition_table = "Possible ambiguous replies by condition, including the finer grid",
    accounting_table = "Symmetric Tier B gains-shortfall accounting relative to ZI-C",
    role_detail_table = "Unconstrained quotes and gains by role",
    plan_table = "Private frozen-plan provenance for the reported cohorts",
    screen_table = "Recorded screening and cohort coverage",
    finer_table = "Lopsided finer-grid diagnostic",
    decision_direction = "Symmetric quote claim gaps by prompt tier and role",
    effect_table = "Saved primary effect estimates, intervals and sample sizes",
    bayes_table = "Recovered secondary Bayesian summaries",
    prior_table = "Prior-predictive summaries under the frozen Normal specification",
    joint_table = "Fresh Normal joint posterior events",
    logit_table = "Post-data logistic-Normal efficiency sensitivity"
  )
  caption <- unname(captions[table_key])
  if (is.na(caption)) caption <- switch(table_key,
    'do.call(rbind, provenance_rows)' = 'Cohorts and matched comparator provenance',
    'do.call(rbind, decision_rows)' = 'Saved primary contrast decisions and qualifications',
    'do.call(rbind, sensitivity_rows)' = 'Saved unseen-collapse sensitivity scenarios',
    'do.call(rbind, fresh_fit_rows)' = 'Fresh Normal fit diagnostics and predictive checks',
    'decision_two_tiers("take_gap", 100)' = 'Symmetric profitable-taking gaps by prompt tier',
    'decision_two_tiers("abs_center_excess")' = 'Symmetric absolute-center quote excess by prompt tier',
    stop('Missing table caption for: ', table_key))
  table_label <- gsub('[^A-Za-z0-9_]+', '-', table_key)
  if (!knitr::is_latex_output()) return(knitr::kable(data, caption = caption, label = table_label, ...))
  if (!requireNamespace("kableExtra", quietly = TRUE)) {
    stop("PDF table layout requires the kableExtra R package.")
  }
  columns <- ncol(data)
  wide <- columns >= 6L || "Event" %in% names(data)
  page_width <- if (wide) 9 else 6.5
  weights <- rep(1, columns)
  if ("Event" %in% names(data)) {
    weights <- c(Model = 1.3, Prior = 0.5, Event = 2, Probability = 0.8, MCSE = 1.4)[names(data)]
  } else if ("Point difference" %in% names(data)) {
    effect_weights <- c(Model = 1.3, Contrast = 0.5, `Runs (first / reference)` = 0.8,
      `Point difference` = 0.6, Units = 0.9, `Saved method / fallback` = 0.75,
      `98.75% equivalence interval` = 1.35, `99.375% directional interval / C5 saved interval` = 1.45)
    weights <- unname(effect_weights[names(data)])
  } else if ("Comparator summary" %in% names(data)) {
    weights[names(data) == "Cohort"] <- 0.5
    weights[names(data) == "Comparator summary"] <- 1.5
  }
  column_width <- sprintf("%.4fin", (page_width - columns * 12 / 72.27) * weights / sum(weights))
  table <- knitr::kable(data, format = "latex", booktabs = TRUE, longtable = TRUE,
                        linesep = "", caption = caption, label = table_label, ...) |>
    kableExtra::kable_styling(latex_options = "repeat_header", font_size = 9,
                             full_width = FALSE, position = "center")
  for (column in seq_len(columns)) {
    table <- kableExtra::column_spec(table, column, width = column_width[column], latex_valign = "p")
  }
  if (wide) table <- kableExtra::landscape(table, margin = "1in")
  table
}
