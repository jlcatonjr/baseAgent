#!/usr/bin/env Rscript
# Bayesian hierarchical analysis — Experiment 1
# Pre-registered plan: experiment1/plan/bayesian_analysis_plan_v1.md
# Run from Projects/AgenticCapital via:
#   Rscript Statistics/bayesian_analysis.R [--llm=<path>] [--out=Statistics/output] [--chains=4]
#
# When called from manuscript.Rnw the script is sourced, not run directly; results are left in
# the environment as named lists for the knitr chunks to display.
#
# STATUS: registered pre-analysis. No LLM confirmatory run data have been examined as of 2026-10-12.
# The control-data runs (controls_v15_runs.jsonl.gz) are used here only to validate the code and
# to compute the ZI-C cell means used for Prior B.  All LLM result objects are NULL until LLM data
# are supplied; knitr chunks display placeholder text in that case.

suppressPackageStartupMessages({
  library(jsonlite)
})
bayes_available <- requireNamespace("cmdstanr", quietly = TRUE)
if (bayes_available) suppressPackageStartupMessages(library(cmdstanr))

# ---- configuration -------------------------------------------------------------------
PRIOR_A <- list(
  nu0_eff    =  0.90, kappa_eff    = 0.15, tau_scale_eff    = 0.50, sigma_scale_eff = 0.10,
  nu0_err    =  5.00, kappa_err    = 6.00, tau_scale_err    = 5.00, sigma_scale_err = 4.00,
  nu0_loss   =  0.02, kappa_loss   = 0.05, tau_scale_loss   = 0.50, sigma_scale_loss= 0.10
)
PRIOR_B <- list(
  nu0_eff    =  0.90, kappa_eff    = 0.15, tau_scale_eff    = 0.05, sigma_scale_eff = 0.10,
  nu0_err    =  5.00, kappa_err    = 6.00, tau_scale_err    = 3.00, sigma_scale_err = 4.00,
  nu0_loss   =  0.02, kappa_loss   = 0.05, tau_scale_loss   = 0.05, sigma_scale_loss= 0.10
)
CLAIM_THRESHOLD <- 0.95   # P > 0.95 for a directional claim
EPSILON         <- 0.001  # floor for inverse-probability weights
STAN_CHAINS     <- 4L
STAN_WARMUP     <- 2000L
STAN_ITER       <- 2000L
STAN_WARMUP2    <- 4000L  # second attempt if first fails convergence

# Contrasts: name, outcome, LLM cell key, comparator cell key, margin, direction
# direction: "equivalence" = |delta| <= margin; "higher" = delta > margin; "lower" = delta < -margin
CONTRASTS <- list(
  C1 = list(name="C1", outcome="eff",       llm="symmetric|LLM|Qnone", cmp="symmetric|ZI-C|Qnone", margin=0.02),
  C2 = list(name="C2", outcome="abs_err",   llm="symmetric|LLM|Qnone", cmp="symmetric|ZI-C|Qnone", margin=2.0),
  C3 = list(name="C3", outcome="eff",       llm="steep|LLM|Qnone",     cmp="steep|ZI-C|Qnone",     margin=0.02),
  C4 = list(name="C4", outcome="abs_err",   llm="steep|LLM|Qnone",     cmp="steep|ZI-C|Qnone",     margin=2.0),
  C5 = list(name="C5", outcome="abs_err",   llm="lopsided|LLM|Qnone",  cmp="lopsided|ZI-C|Qnone",  margin=5.0),
  C6 = list(name="C6", outcome="loss_share",llm="symmetric|LLM|Q5",    cmp="symmetric|ZI-U|Q5",    margin=0.10),
  C7 = list(name="C7", outcome="eff",       llm="symmetric|LLM-B|Qnone",cmp="symmetric|LLM-A|Qnone",margin=0.02),
  C8 = list(name="C8", outcome="eff",       llm="symmetric|LLM|Qnone", cmp="symmetric|ALL-INFORMED|Qnone", margin=0.02)
)
# NOTE: cell key patterns above use "LLM" as a placeholder; the actual keys will contain the
# parameterization label (e.g. "LS-B"). When LLM data are loaded, keys are resolved from the
# approved plan's cell table. The ZI-C comparator keys are fixed.

# ---- Stan model (written to a temp file when cmdstanr is available) ------------------
STAN_CODE <- "
// Non-centered parameterization: mu_c = nu + tau * z_c, z_c ~ Normal(0,1).
// This eliminates the funnel geometry that arises in the centered form when
// tau is small (all cell means crowded near nu). The sampler navigates the
// z_c on a fixed Normal(0,1) scale regardless of tau, so divergences and
// low E-BFMI from tau-collapse are prevented. The outcomes have compact
// support (efficiency and loss share in [0,1]; price error bounded by the
// grid structure), so heavy-tailed y is not a concern; the non-centered form
// guards only against the hierarchical funnel in tau.
data {
  int<lower=1> N;
  int<lower=1> C;
  array[N] int<lower=1,upper=C> cell;
  vector[N] y;
  vector[N] w;           // 1.0 for unweighted; r_max/r_c for reweighted
  real       nu0;        // hyperprior mean for population mean
  real<lower=0> kappa;   // hyperprior SD for population mean
  real<lower=0> tau_scale;   // half-Normal scale for between-cell SD
  real<lower=0> sigma_scale; // half-Normal scale for within-cell SD
}
parameters {
  vector[C] z;           // standardised cell offsets, Normal(0,1)
  real       nu;
  real<lower=0> tau;
  vector<lower=0>[C] sigma;
}
transformed parameters {
  vector[C] mu;
  mu = nu + tau * z;     // cell means on the original scale
}
model {
  nu    ~ normal(nu0, kappa);
  tau   ~ normal(0, tau_scale);
  sigma ~ normal(0, sigma_scale);
  z     ~ normal(0, 1);
  for (n in 1:N)
    target += w[n] * normal_lpdf(y[n] | mu[cell[n]], sigma[cell[n]]);
}
generated quantities {
  vector[N] y_rep;
  for (n in 1:N)
    y_rep[n] = normal_rng(mu[cell[n]], sigma[cell[n]]);
}
"
stan_model_obj <- NULL
if (bayes_available) {
  stan_file <- write_stan_file(STAN_CODE)
  stan_model_obj <- tryCatch(cmdstan_model(stan_file, quiet = TRUE),
                             error = function(e) { message("Stan compile error: ", e$message); NULL })
}

# ---- helpers -------------------------------------------------------------------------
read_runs_jsonl <- function(path) {
  con <- if (grepl("\\.gz$", path)) gzfile(path, "rt") else file(path, "rt")
  on.exit(close(con))
  d <- stream_in(con, verbose = FALSE)
  m <- d$measures; m$violations <- NULL
  data.frame(
    world = d$world,
    arm   = d$arm,
    Q     = ifelse(is.na(d$Q), "none", as.character(d$Q)),
    grid  = d$grid_step,
    seed  = d$seed,
    n_events = d$n_events,
    usable_fraction = if (!is.null(d$usable_fraction)) d$usable_fraction else NA_real_,
    m, stringsAsFactors = FALSE
  )
}

fit_one <- function(runs, outcome, prior, weights = NULL, chains = STAN_CHAINS,
                    warmup = STAN_WARMUP, iter = STAN_ITER) {
  # runs: data frame with columns arm, world, Q, and the outcome column
  # outcome: column name in runs
  # prior: named list with nu0, kappa, tau_scale, sigma_scale for this outcome
  # weights: named vector cell -> weight; NULL = all 1
  if (is.null(stan_model_obj)) return(list(ok = FALSE, reason = "Stan model not compiled"))
  y_col <- runs[[outcome]]
  keep  <- !is.na(y_col)
  d     <- runs[keep, ]
  y     <- y_col[keep]
  cells <- paste(d$world, d$arm, d$Q, sep = "|")
  cell_levels <- sort(unique(cells))
  cell_idx    <- match(cells, cell_levels)
  w <- if (is.null(weights)) rep(1.0, length(y)) else weights[cells]
  w[is.na(w)] <- 1.0
  sfx <- paste0(outcome, "_")
  stan_data <- list(
    N = length(y), C = length(cell_levels),
    cell = cell_idx, y = y, w = w,
    nu0         = prior[[paste0("nu0_",   sub("abs_err","err",sub("loss_share","loss",outcome)))]],
    kappa       = prior[[paste0("kappa_", sub("abs_err","err",sub("loss_share","loss",outcome)))]],
    tau_scale   = prior[[paste0("tau_scale_",   sub("abs_err","err",sub("loss_share","loss",outcome)))]],
    sigma_scale = prior[[paste0("sigma_scale_", sub("abs_err","err",sub("loss_share","loss",outcome)))]]
  )
  fit_attempt <- function(wu) {
    tryCatch(
      stan_model_obj$sample(data = stan_data, chains = chains,
                            iter_warmup = wu, iter_sampling = iter,
                            refresh = 0, show_messages = FALSE),
      error = function(e) list(error = e$message)
    )
  }
  fit <- fit_attempt(warmup)
  if (inherits(fit, "list") && !is.null(fit$error))
    return(list(ok = FALSE, reason = fit$error))
  # convergence check
  diag <- fit$diagnostic_summary(quiet = TRUE)
  rhat <- max(fit$summary()$rhat, na.rm = TRUE)
  if (rhat >= 1.01) {
    fit <- fit_attempt(STAN_WARMUP2)
    if (inherits(fit, "list") && !is.null(fit$error))
      return(list(ok = FALSE, reason = paste("retry failed:", fit$error)))
    rhat <- max(fit$summary()$rhat, na.rm = TRUE)
    if (rhat >= 1.01)
      return(list(ok = FALSE, reason = sprintf("convergence failure: max R-hat %.3f after %d warmup", rhat, STAN_WARMUP2)))
  }
  list(ok = TRUE, fit = fit, cell_levels = cell_levels, rhat = rhat,
       bulk_ess_min = min(fit$summary()$ess_bulk, na.rm = TRUE))
}

# ---- geometry checks -----------------------------------------------------------------
# Run after a successful fit to detect posterior geometry problems that could make the
# MCMC result unreliable even when R-hat and ESS pass.
#
# Five checks:
#   1. Divergent transitions  -- non-zero count indicates regions of high curvature that
#                                NUTS could not explore; any divergence is a warning.
#   2. E-BFMI per chain       -- energy Bayesian fraction of missing information.
#                                Values below 0.2 suggest funnel geometry in tau (the
#                                between-cell SD). Heavy tails in y are not possible
#                                because all outcomes have compact support; E-BFMI is
#                                retained as a check on the hierarchical funnel only.
#   3. Max tree depth         -- NUTS hit the configured maximum; high curvature forces
#                                many leapfrog steps and saturation means those steps are
#                                not enough.
#   4. Posterior correlation of cell means (mu)
#                             -- direct check for near-singularity. If any pair of cell
#                                means has |posterior correlation| > 0.95 the model is
#                                treating them as nearly identical, which can inflate
#                                posterior uncertainty for the contrasts involving those
#                                cells and destabilise the tau estimate.
#   5. Effective rank of the mu correlation matrix
#                             -- participation ratio sum(lambda)^2 / sum(lambda^2), where
#                                lambda are the eigenvalues of the C x C correlation matrix.
#                                Ranges from 1 (full collinearity) to C (orthogonal).
#                                Values below C/2 suggest the cells do not span the
#                                expected number of independent directions.
#
# All five are reported as diagnostics regardless of the primary convergence pass.
# Flags trigger a warning in the output but do not suppress the fit's results.
geometry_checks <- function(fit_result) {
  if (!fit_result$ok) return(NULL)
  fit  <- fit_result$fit
  levs <- fit_result$cell_levels
  C    <- length(levs)

  # 1 & 2 & 3: Stan sampler diagnostics
  dsum <- fit$diagnostic_summary(quiet = TRUE)
  n_divergent      <- sum(dsum$num_divergent,    na.rm = TRUE)
  n_max_treedepth  <- sum(dsum$num_max_treedepth, na.rm = TRUE)
  e_bfmi           <- dsum$ebfmi

  # 4 & 5: posterior correlation of cell means
  mu_draws <- fit$draws("mu", format = "matrix")   # (chains*iter) x C matrix
  colnames(mu_draws) <- levs
  if (C >= 2) {
    cor_mat   <- cor(mu_draws)
    diag(cor_mat) <- NA_real_
    max_abs_cor <- max(abs(cor_mat), na.rm = TRUE)
    idx <- which(abs(cor_mat) == max_abs_cor & !is.na(cor_mat), arr.ind = TRUE)[1, ]
    near_singular_pair <- c(levs[idx[1]], levs[idx[2]])
    # Effective rank (participation ratio)
    eig      <- eigen(cor(mu_draws), symmetric = TRUE, only.values = TRUE)$values
    eig      <- pmax(eig, 0)
    eff_rank <- sum(eig)^2 / sum(eig^2)
  } else {
    max_abs_cor        <- NA_real_
    near_singular_pair <- character(0)
    eff_rank           <- NA_real_
  }

  # Flags
  flag_divergent     <- n_divergent > 0
  flag_e_bfmi        <- any(e_bfmi < 0.2, na.rm = TRUE)
  flag_treedepth     <- n_max_treedepth > 0
  flag_near_singular <- !is.na(max_abs_cor) && max_abs_cor > 0.95
  flag_low_rank      <- !is.na(eff_rank)    && C >= 2 && eff_rank < C / 2

  any_flag <- flag_divergent || flag_e_bfmi || flag_treedepth ||
              flag_near_singular || flag_low_rank

  if (any_flag) {
    msgs <- c(
      if (flag_divergent)     sprintf("%d divergent transition(s)", n_divergent),
      if (flag_e_bfmi)        sprintf("low E-BFMI in %d chain(s): min %.3f",
                                      sum(e_bfmi < 0.2, na.rm = TRUE), min(e_bfmi, na.rm = TRUE)),
      if (flag_treedepth)     sprintf("%d max-tree-depth saturation(s)", n_max_treedepth),
      if (flag_near_singular) sprintf("near-singular cell pair (|r|=%.3f): %s vs %s",
                                      max_abs_cor, near_singular_pair[1], near_singular_pair[2]),
      if (flag_low_rank)      sprintf("low effective rank: %.1f of %d cells", eff_rank, C)
    )
    warning("Geometry flags: ", paste(msgs, collapse = "; "))
  }

  list(
    n_divergent        = n_divergent,
    e_bfmi             = e_bfmi,
    n_max_treedepth    = n_max_treedepth,
    max_abs_mu_cor     = max_abs_cor,
    near_singular_pair = near_singular_pair,
    eff_rank_mu        = eff_rank,
    n_cells            = C,
    flag_divergent     = flag_divergent,
    flag_e_bfmi        = flag_e_bfmi,
    flag_treedepth     = flag_treedepth,
    flag_near_singular = flag_near_singular,
    flag_low_rank      = flag_low_rank,
    any_flag           = any_flag
  )
}

contrast_posteriors <- function(fit_result, contrasts) {
  # Extract posterior samples for named cell means and compute contrast posteriors
  if (!fit_result$ok) return(NULL)
  fit  <- fit_result$fit
  levs <- fit_result$cell_levels
  draws <- fit$draws("mu", format = "matrix")  # samples x cells
  colnames(draws) <- levs
  out <- lapply(contrasts, function(ct) {
    llm_key <- ct$llm; cmp_key <- ct$cmp
    if (!(llm_key %in% levs) || !(cmp_key %in% levs)) return(NULL)
    delta <- draws[, llm_key] - draws[, cmp_key]
    list(
      contrast  = ct$name,
      outcome   = ct$outcome,
      margin    = ct$margin,
      mean      = mean(delta),
      sd        = sd(delta),
      ci95_lo   = unname(quantile(delta, 0.025)),
      ci95_hi   = unname(quantile(delta, 0.975)),
      p_higher  = mean(delta >  ct$margin),
      p_lower   = mean(delta < -ct$margin),
      p_equiv   = mean(abs(delta) <= ct$margin)
    )
  })
  out[!vapply(out, is.null, logical(1))]
}

verdict <- function(p_higher, p_lower, p_equiv, threshold = CLAIM_THRESHOLD) {
  if (p_equiv   >= threshold) return("equivalent")
  if (p_higher  >= threshold) return("materially higher")
  if (p_lower   >= threshold) return("materially lower")
  return("unresolved")
}

# ---- failure-rate report -------------------------------------------------------------
failure_rate_report <- function(runs) {
  # runs must have columns: world, arm, Q, usable_fraction
  # Returns per-cell failure rates and Beta credible intervals
  if (!"usable_fraction" %in% names(runs) || all(is.na(runs$usable_fraction)))
    return(NULL)
  cells <- split(runs, paste(runs$world, runs$arm, runs$Q, sep = "|"))
  do.call(rbind, lapply(names(cells), function(k) {
    d    <- cells[[k]]
    r_c  <- mean(d$usable_fraction, na.rm = TRUE)   # mean unusable-reply fraction
    # Beta posterior under Beta(1,1) prior
    # Need total opportunities; approximate from n_events if direct count unavailable
    n_opp  <- sum(d$n_events, na.rm = TRUE)
    n_fail <- round(r_c * n_opp)
    lo <- qbeta(0.025, 1 + n_fail, 1 + n_opp - n_fail)
    hi <- qbeta(0.975, 1 + n_fail, 1 + n_opp - n_fail)
    data.frame(cell = k, world = d$world[1], arm = d$arm[1], Q = d$Q[1],
               n_runs = nrow(d), r_c = r_c, ci95_lo = lo, ci95_hi = hi,
               stringsAsFactors = FALSE)
  }))
}

# ---- reply-flip tipping point (Section 4.4) -----------------------------------------
reply_flip <- function(cell_mean_llm, cell_mean_cmp, r_c, outcome, margin) {
  # Returns r_dagger: the unusable-reply rate at which delta_upper crosses the margin.
  # outcome_max: best possible value for the LLM cell under counterfactual perfect replies
  outcome_max <- switch(outcome,
    eff       = 1.0,
    abs_err   = 0.0,   # best = zero price error (so delta_upper goes negative, toward lower err)
    loss_share= 0.0,
    NA_real_
  )
  if (is.na(outcome_max)) return(NA_real_)
  # delta_upper(r) = (cell_mean_llm + r * (outcome_max - cell_mean_llm)) - cell_mean_cmp
  # For efficiency: flip means delta_upper > -margin (turn "materially lower" into "equivalent")
  # For abs_err / loss_share: flip means delta_upper < -margin (turn "higher" into "lower/equivalent")
  # General: find r s.t. delta_upper(r) = -margin (the threshold that reverses a "lower" verdict)
  # delta_upper(r) = cell_mean_llm - cell_mean_cmp + r * (outcome_max - cell_mean_llm)
  # = delta_obs + r * gap
  delta_obs <- cell_mean_llm - cell_mean_cmp
  gap       <- outcome_max - cell_mean_llm
  if (abs(gap) < 1e-10) return(NA_real_)
  # threshold for reversal: -margin (flipping "materially lower" to "equivalent")
  r_dagger <- (-margin - delta_obs) / gap
  r_dagger <- max(0, min(1, r_dagger))
  r_dagger
}

# ---- top-level run function ----------------------------------------------------------
run_bayesian_analysis <- function(llm_runs, control_runs, out_dir = "Statistics/output") {
  # llm_runs:     data frame from read_runs_jsonl() for LLM runs, or NULL if unavailable
  # control_runs: data frame from read_runs_jsonl() for control runs (required)
  # Returns a named list of result objects; assigns bayes_results to global env.
  dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)
  results <- list(llm_available = !is.null(llm_runs), bayes_available = bayes_available)

  if (is.null(llm_runs)) {
    message("No LLM run data supplied; Bayesian analysis skipped. Control data used for code validation only.")
    results$skip_reason <- "no LLM data"
    return(results)
  }
  if (!bayes_available) {
    message("cmdstanr not available; Bayesian fits skipped.")
    results$skip_reason <- "cmdstanr not installed"
    return(results)
  }

  # 1. Failure-rate report (before examining outcomes)
  results$failure_report <- failure_rate_report(llm_runs)
  if (!is.null(results$failure_report)) {
    r_max <- max(results$failure_report$r_c, na.rm = TRUE)
    results$failure_report$r_max <- r_max
    results$failure_report$weight <- r_max / pmax(results$failure_report$r_c, EPSILON)
    write.csv(results$failure_report, file.path(out_dir, "failure_rate_report.csv"), row.names = FALSE)
    # Build weight vector keyed by cell
    cell_weights <- setNames(results$failure_report$weight, results$failure_report$cell)
  } else {
    cell_weights <- NULL
  }

  # Combine LLM and comparator (ZI-C) runs
  all_runs <- rbind(llm_runs, subset(control_runs, arm %in% c("ZI-C","ZI-U")))

  outcomes <- c("eff", "abs_err", "loss_share")
  priors   <- list(A = PRIOR_A, B = PRIOR_B)
  weights  <- list(unweighted = NULL, reweighted = cell_weights)

  fits    <- list()
  ct_post <- list()

  for (outcome in outcomes) {
    for (pname in names(priors)) {
      for (wname in names(weights)) {
        key <- paste(outcome, pname, wname, sep = "_")
        message(sprintf("Fitting: outcome=%s prior=%s weights=%s", outcome, pname, wname))
        fr <- fit_one(all_runs, outcome, priors[[pname]], weights = weights[[wname]])
        fits[[key]] <- fr
        if (fr$ok) {
          ct_post[[key]]   <- contrast_posteriors(fr, CONTRASTS)
          fr$geometry      <- geometry_checks(fr)
          fits[[key]]      <- fr   # update with geometry
        } else {
          message(sprintf("  FAILED: %s", fr$reason))
        }
      }
    }
  }
  results$fits    <- fits
  results$ct_post <- ct_post

  # Geometry check summary table
  geom_tab <- do.call(rbind, lapply(names(fits), function(key) {
    fr <- fits[[key]]
    if (!fr$ok || is.null(fr$geometry)) return(NULL)
    g <- fr$geometry
    parts <- strsplit(key, "_")[[1]]
    data.frame(
      key = key, outcome = parts[1], prior = parts[2], weights = parts[3],
      n_divergent     = g$n_divergent,
      e_bfmi_min      = min(g$e_bfmi, na.rm = TRUE),
      n_max_treedepth = g$n_max_treedepth,
      max_abs_mu_cor  = g$max_abs_mu_cor,
      eff_rank_mu     = g$eff_rank_mu,
      n_cells         = g$n_cells,
      any_flag        = g$any_flag,
      stringsAsFactors = FALSE
    )
  }))
  results$geometry_table <- geom_tab
  if (!is.null(geom_tab))
    write.csv(geom_tab, file.path(out_dir, "geometry_checks.csv"), row.names = FALSE)

  # 2. Reply-flip tipping points (Section 4.4)
  # Compute cell means from the unweighted Prior B fit (the primary fit)
  eff_fit_key <- "eff_B_unweighted"
  if (!is.null(fits[[eff_fit_key]]) && fits[[eff_fit_key]]$ok) {
    fit_b <- fits[[eff_fit_key]]
    levs  <- fit_b$cell_levels
    mu_draws <- fit_b$fit$draws("mu", format = "matrix")
    colnames(mu_draws) <- levs
    cell_means <- colMeans(mu_draws)
    flip_tab <- do.call(rbind, lapply(CONTRASTS[vapply(CONTRASTS, function(ct) ct$outcome == "eff", logical(1))], function(ct) {
      if (!(ct$llm %in% levs) || !(ct$cmp %in% levs)) return(NULL)
      r_c <- if (!is.null(results$failure_report)) {
        idx <- results$failure_report$cell == ct$llm
        if (any(idx)) results$failure_report$r_c[which(idx)[1]] else NA_real_
      } else NA_real_
      rd <- reply_flip(cell_means[ct$llm], cell_means[ct$cmp], r_c, ct$outcome, ct$margin)
      data.frame(contrast = ct$name, outcome = ct$outcome, r_c = r_c,
                 r_dagger = rd, safe = if (!is.na(rd) && !is.na(r_c)) r_c < rd else NA,
                 stringsAsFactors = FALSE)
    }))
    results$reply_flip <- flip_tab
    if (!is.null(flip_tab))
      write.csv(flip_tab, file.path(out_dir, "reply_flip_thresholds.csv"), row.names = FALSE)
  }

  # 3. Summary table: verdicts across priors, weighted/unweighted
  verdict_tab <- do.call(rbind, lapply(names(CONTRASTS), function(cname) {
    do.call(rbind, lapply(names(priors), function(pname) {
      do.call(rbind, lapply(names(weights), function(wname) {
        ct <- CONTRASTS[[cname]]
        key <- paste(ct$outcome, pname, wname, sep = "_")
        if (is.null(ct_post[[key]])) return(NULL)
        cp <- ct_post[[key]][[cname]]
        if (is.null(cp)) return(NULL)
        data.frame(
          contrast = cname, outcome = ct$outcome, prior = pname, weights = wname,
          mean_delta = cp$mean, ci95_lo = cp$ci95_lo, ci95_hi = cp$ci95_hi,
          p_higher = cp$p_higher, p_lower = cp$p_lower, p_equiv = cp$p_equiv,
          verdict = verdict(cp$p_higher, cp$p_lower, cp$p_equiv),
          stringsAsFactors = FALSE
        )
      }))
    }))
  }))
  results$verdict_table <- verdict_tab
  if (!is.null(verdict_tab))
    write.csv(verdict_tab, file.path(out_dir, "bayesian_verdicts.csv"), row.names = FALSE)

  assign("bayes_results", results, envir = globalenv())
  results
}

# ---- validate against control data (always runs) ------------------------------------
# Fit a minimal Prior B model to ZI-C efficiency as a code check; checks that Stan
# compiles and samples without error. Does not use LLM data.
validate_on_controls <- function(control_runs) {
  if (!bayes_available || is.null(stan_model_obj)) return(invisible(NULL))
  zic <- subset(control_runs, arm == "ZI-C" & grid == 5 & Q == "none")
  if (nrow(zic) == 0) return(invisible(NULL))
  fr <- fit_one(zic, "eff", PRIOR_B, weights = NULL,
                chains = 2L, warmup = 500L, iter = 500L)
  if (fr$ok)
    message(sprintf("Control validation: Stan OK, max R-hat %.3f, min bulk-ESS %.0f",
                    fr$rhat, fr$bulk_ess_min))
  else
    message(sprintf("Control validation FAILED: %s", fr$reason))
  invisible(fr)
}

# ---- argument parsing (when run as a script) ----------------------------------------
if (sys.nframe() == 0L) {
  args    <- commandArgs(trailingOnly = TRUE)
  opt     <- function(nm, def) { h <- grep(paste0("^--",nm,"="), args, value=TRUE); if(length(h)) sub(paste0("^--",nm,"="),"",h[1]) else def }
  llm_path <- opt("llm", NULL)
  out_dir  <- opt("out", "Statistics/output")

  ctrl_path <- "experiment1/results/controls_v15_runs.jsonl.gz"
  if (!file.exists(ctrl_path)) stop("Control data not found: ", ctrl_path)
  ctrl <- read_runs_jsonl(ctrl_path)

  validate_on_controls(ctrl)

  llm <- if (!is.null(llm_path) && file.exists(llm_path)) read_runs_jsonl(llm_path) else NULL
  run_bayesian_analysis(llm, ctrl, out_dir)
}
