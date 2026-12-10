# Purpose: retained Bayesian replication utility (postprocess_final.R).
# Lifecycle: UTILITY
# Created: 2026-11-06
# LLM-generated fresh-reproduction postprocessing; pending author review.
# Three fixed diagnostic attempts only: first noncentered, retry noncentered,
# then the reviewed exact-target centered coordinate refinement for six fits.
# No sampling, posterior concatenation, new priors, C6 or final cell labels.
suppressPackageStartupMessages(library(posterior))
argv <- commandArgs(FALSE)
script_arg <- argv[grepl("^--file=", argv)]
if (length(script_arg) != 1L) stop("Use Rscript postprocess_final.R")
here <- dirname(normalizePath(sub("^--file=", "", script_arg), mustWork = TRUE))
first_root <- file.path(here, "fresh-results-v2")
retry_root <- file.path(here, "fresh-results-geometry-retry")
third_root <- file.path(here, "fresh-results-centered-refinement")
out <- file.path(here, "postprocessed-final")
if (file.exists(out) || isTRUE(nzchar(Sys.readlink(out), keepNA = TRUE))) stop("Refuse existing/symlink output directory.")
runs <- read.csv(file.path(here, "inputs", "selected_runs.csv"), stringsAsFactors = FALSE)
models <- c("gpt-4o-mini", "gemma-4-31b-it-deepinfra", "gemini-3.1-flash-lite", "jev-1.13")
RNGkind("Mersenne-Twister", "Inversion", "Rejection")

diagnose <- function(path) {
  if (!file.exists(path)) return(list(present = FALSE, clean = FALSE, reason = "attempt unavailable",
    max_rhat = NA_real_, min_bulk_ess = NA_real_, divergences = NA_real_, depth_hits = NA_real_, min_bfmi = NA_real_))
  x <- readRDS(path)
  stopifnot(is.array(x$draws), length(dim(x$draws)) == 3L,
            dim(x$draws)[1L] == 2000L, dim(x$draws)[2L] == 4L,
            all(is.finite(x$draws)), length(x$sampler) == 4L)
  vars <- dimnames(x$draws)[[3L]]
  diag <- posterior::summarise_draws(posterior::as_draws_array(x$draws[, , vars != "lp__", drop = FALSE]))
  rhat <- max(diag$rhat); ess <- min(diag$ess_bulk)
  divergences <- sum(vapply(x$sampler, function(z) sum(z[, "divergent__"]), numeric(1)))
  depth <- sum(vapply(x$sampler, function(z) sum(z[, "treedepth__"] >= 15L), numeric(1)))
  bfmi <- vapply(x$sampler, function(z) mean(diff(z[, "energy__"])^2) / var(z[, "energy__"]), numeric(1))
  clean <- all(is.finite(c(rhat, ess, divergences, depth, bfmi))) &&
    rhat < 1.01 && ess > 400 && divergences == 0 && depth == 0 && min(bfmi) >= .2
  list(present = TRUE, clean = clean, reason = if (clean) "all diagnostic gates pass" else "diagnostic gate failure",
       max_rhat = rhat, min_bulk_ess = ess, divergences = divergences, depth_hits = depth, min_bfmi = min(bfmi))
}
selection <- list(); selected <- list()
relative <- function(path) substring(path, nchar(here) + 2L)
for (m in models) for (outcome in c("eff", "abs_err")) for (prior in c("A", "B")) {
  fit_key <- paste(m, outcome, prior, sep = "|")
  a_path <- file.path(first_root, m, paste(outcome, prior, sep = "_"), "attempt1_draws.rds")
  b_path <- file.path(retry_root, m, paste(outcome, prior, sep = "_"), "attempt2_draws.rds")
  c_path <- file.path(third_root, m, paste(outcome, prior, sep = "_"), "attempt3_draws.rds")
  a <- diagnose(a_path); b <- diagnose(b_path); c <- diagnose(c_path)
  chosen <- if (a$clean) "first" else if (b$clean) "retry" else if (c$clean) "third" else "none"
  chosen_path <- if (chosen == "first") a_path else if (chosen == "retry") b_path else if (chosen == "third") c_path else ""
  row <- data.frame(model = m, outcome = outcome, prior = prior,
    selected_attempt = chosen,
    selected_parameterization = if (chosen == "third") "centered" else if (chosen == "none") "none" else "noncentered",
    selected_status = if (chosen == "none") "uncertain fit; no selected inference" else "clean fit selected",
    selected_path = if (nzchar(chosen_path)) relative(chosen_path) else "",
    first_candidate_path = relative(a_path), retry_candidate_path = relative(b_path), third_candidate_path = relative(c_path),
    stringsAsFactors = FALSE)
  for (nm in names(a)) row[[paste0("first_", nm)]] <- a[[nm]]
  for (nm in names(b)) row[[paste0("retry_", nm)]] <- b[[nm]]
  for (nm in names(c)) row[[paste0("third_", nm)]] <- c[[nm]]
  selection[[length(selection) + 1L]] <- row
  if (chosen != "none") selected[[fit_key]] <- readRDS(chosen_path)
}
selection <- do.call(rbind, selection)
# Do not silently summarize an incomplete or expanded attempt schedule.
stopifnot(nrow(selection) == 16L, !anyDuplicated(selection[c("model", "outcome", "prior")]),
          sum(selection$first_present) == 16L,
          sum(selection$retry_present) == 8L,
          sum(selection$third_present) == 6L,
          identical(selection$retry_present, !selection$first_clean),
          identical(selection$third_present, !selection$first_clean & !selection$retry_clean))
selection$both_priors_clean <- vapply(seq_len(nrow(selection)), function(i) {
  rows <- selection$model == selection$model[i] & selection$outcome == selection$outcome[i]
  sum(rows) == 2L && all(selection$selected_attempt[rows] != "none")
}, logical(1))

skew <- function(x) {v <- mean((x - mean(x))^2); if (v <= 0) return(NA_real_); mean((x - mean(x))^3) / v^1.5}
# Event matrices preserve four chain columns. Zero/one estimates are not certainties;
# a constant indicator provides no estimable autocorrelation-aware MCSE.
event_summary <- function(indicator) {
  stopifnot(is.matrix(indicator), ncol(indicator) == 4L, !anyNA(indicator))
  z <- indicator * 1.0
  constant <- length(unique(as.numeric(z))) == 1L
  mcse <- if (constant) NA_real_ else as.numeric(posterior::mcse_mean(z))
  c(probability = mean(z), mcse = mcse, constant_indicator = constant, draws = length(z))
}
marginals <- list(); events <- list(); predictive <- list()
add_event <- function(indicator, m, outcome, prior, event, scope) {
  ev <- event_summary(indicator)
  events[[length(events) + 1L]] <<- data.frame(model = m, outcome = outcome, prior = prior,
    event = event, scope = scope, probability = ev[["probability"]], mcse = ev[["mcse"]],
    constant_indicator = as.logical(ev[["constant_indicator"]]), draws = as.integer(ev[["draws"]]),
    note = "Monte Carlo estimate; zero/one is not exact posterior certainty; constant indicator MCSE unavailable",
    stringsAsFactors = FALSE)
}
for (fit_key in names(selected)) {
  key <- strsplit(fit_key, "|", fixed = TRUE)[[1L]]
  m <- key[[1L]]; outcome <- key[[2L]]; prior <- key[[3L]]
  x <- selected[[fit_key]]; cells <- x$cells
  param <- function(prefix, cell) {
    j <- match(cell, cells)
    if (is.na(j)) stop("Required cell missing: ", fit_key, " ", cell)
    x$draws[, , paste0(prefix, "[", j, "]")]
  }
  mu <- function(cell) param("mu", cell)
  differences <- if (outcome == "eff") list(
    C1 = mu("LLM:LS-B") - mu("symmetric:ZI-C"),
    C3 = mu("LLM:LT-B") - mu("steep:ZI-C"),
    C7 = mu("LLM:LS-B") - mu("LLM:LS-A")) else list(
    C2 = mu("LLM:LS-B") - mu("symmetric:ZI-C"),
    C4 = mu("LLM:LT-B") - mu("steep:ZI-C"),
    C5 = mu("LLM:LL-B") - mu("lopsided:ZI-C"))
  for (contrast in names(differences)) {
    delta <- differences[[contrast]]
    margin <- if (outcome == "eff") .02 else if (contrast == "C5") 5 else 2
    interval <- quantile(as.numeric(delta), c(.025, .975), names = FALSE)
    marginals[[length(marginals) + 1L]] <- data.frame(model = m, outcome = outcome, prior = prior,
      contrast = contrast, mean = mean(delta), lower_95 = interval[[1L]], upper_95 = interval[[2L]],
      mcse_mean = as.numeric(posterior::mcse_mean(delta)), margin = margin,
      draws = length(delta), interval = "marginal equal-tailed 95% credible interval", stringsAsFactors = FALSE)
    if (contrast == "C5") {
      add_event(delta < -5, m, outcome, prior, "C5_difference_below_minus5", "marginal direction only; no final safeguarded C5 label")
      add_event(delta < 0, m, outcome, prior, "C5_difference_below_zero", "marginal direction only; no final safeguarded C5 label")
      add_event(delta > 0, m, outcome, prior, "C5_difference_above_zero", "marginal direction only; no final safeguarded C5 label")
    } else {
      add_event(abs(delta) <= margin, m, outcome, prior, paste0(contrast, "_equivalence"), "marginal event")
      add_event(delta < -margin, m, outcome, prior, paste0(contrast, "_materially_lower"), "marginal event")
      add_event(delta > margin, m, outcome, prior, paste0(contrast, "_materially_higher"), "marginal event")
    }
  }
  family <- if (outcome == "eff") c("C1", "C3", "C7") else c("C2", "C4")
  tolerance <- if (outcome == "eff") .02 else 2
  joint <- Reduce(`&`, lapply(differences[family], function(delta) abs(delta) <= tolerance))
  add_event(joint, m, outcome, prior, paste0(paste(family, collapse = "_"), "_joint_equivalence"),
            "same-outcome shared-draw joint family specified after data collection")
  if (outcome == "eff") {
    comparisons <- lapply(c("TAKE", "ZIP", "ZIP-posted", "ZIP-tuned", "GD"),
      function(control) mu("LLM:LS-B") - mu(paste0("symmetric:", control)))
    for (margin in c(0, .02)) {
      all_controls <- Reduce(`&`, lapply(comparisons, function(delta) delta > margin))
      add_event(all_controls, m, outcome, prior, paste0("C8_all_five_margin_", margin),
                "shared-draw joint superiority; both disclosed threshold interpretations")
    }
  }
  # Same bounded 1,000-replicate cellwise method as the earlier runner.
  seed <- 202611060L + match(m, models) * 10L + (outcome == "abs_err") * 2L + (prior == "B")
  set.seed(seed + 100000L)
  for (cell in cells) {
    y <- runs$value[runs$model == m & runs$outcome == outcome & runs$cell == cell]
    stopifnot(length(y) >= 2L, all(is.finite(y)))
    mu_draw <- as.numeric(mu(cell)); sigma_draw <- as.numeric(param("sigma", cell))
    stopifnot(all(sigma_draw > 0))
    ids <- unique(round(seq(1L, length(mu_draw), length.out = 1000L)))
    stats <- vapply(ids, function(k) {
      z <- rnorm(length(y), mu_draw[k], sigma_draw[k])
      c(mean = mean(z), sd = sd(z), skew = skew(z))
    }, numeric(3L))
    outside <- pnorm(0, mu_draw, sigma_draw)
    if (outcome == "eff") outside <- outside + pnorm(1, mu_draw, sigma_draw, lower.tail = FALSE)
    predictive[[length(predictive) + 1L]] <- data.frame(model = m, outcome = outcome, prior = prior, cell = cell,
      n = length(y), observed_mean = mean(y), observed_sd = sd(y), observed_skew = skew(y),
      predictive_mean_lo = unname(quantile(stats["mean", ], .025)),
      predictive_mean_hi = unname(quantile(stats["mean", ], .975)),
      ppc_sd_upper = mean(stats["sd", ] >= sd(y)), ppc_skew_upper = mean(stats["skew", ] >= skew(y)),
      predictive_outside_natural_support = mean(outside), replicates = length(ids),
      predictive_seed = seed + 100000L,
      support = if (outcome == "eff") "[0,1]" else "nonnegative; upper bound not assessed", stringsAsFactors = FALSE)
  }
}
dir.create(out)
write.csv(selection, file.path(out, "selection.csv"), row.names = FALSE, na = "NA")
write_if_any <- function(rows, name) {
  if (length(rows)) write.csv(do.call(rbind, rows), file.path(out, name), row.names = FALSE, na = "NA")
}
write_if_any(predictive, "selected_predictive_checks.csv")
write_if_any(marginals, "marginal_contrasts.csv")
write_if_any(events, "event_probabilities.csv")
writeLines(c("LLM-generated post-data fresh reproduction postprocessing; pending author review.",
  "Fixed schedule: sixteen first attempts, eight noncentered retries, six exact-target centered refinements; no fourth attempt.",
  "Select first clean attempt, otherwise clean retry, otherwise clean centered attempt; never concatenate.",
  "Coordinate refinement changes computation, not the Normal likelihood or frozen priors; no selected inference for persistent flags.",
  "Clean: finite Rhat<1.01, bulk ESS>400, no divergences, no depth-15 saturation, minimum chain BFMI>=0.2.",
  "Marginal intervals are not simultaneous. All events use synchronized draws within one model/outcome fit only.",
  "No final qualified Follow/Add/Subtract labels, C6 event, cross-model pooling or cross-outcome joint event.",
  "One missing/flagged prior prevents a prior-robustness claim even if the other fit is clean.",
  "Posterior predictive statistics are descriptive post-data checks, not a model-adequacy pass.",
  "A zero/one event frequency is a Monte Carlo estimate; a constant event has unavailable autocorrelation-aware MCSE.",
  capture.output(sessionInfo())), file.path(out, "README.txt"))
cat("Final postprocessing completed:", sum(selection$selected_attempt != "none"), "of 16 clean fits selected.\n")
