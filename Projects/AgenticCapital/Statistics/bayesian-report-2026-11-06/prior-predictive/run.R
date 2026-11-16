# Purpose: retained Bayesian replication utility (run.R).
# Lifecycle: UTILITY
# Created: 2026-11-06
# LLM-generated analysis implementation; pending author review.
# Base-R prior prediction only: no observed data and no posterior fits.
# Execute from any directory with Rscript <absolute-or-relative-path-to-this-file>.
args <- commandArgs(trailingOnly = FALSE)
script_arg <- args[grepl("^--file=", args)]
if (length(script_arg) != 1L) stop("Run this file with Rscript.")
out_dir <- dirname(normalizePath(sub("^--file=", "", script_arg), mustWork = TRUE))
n <- 100000L
RNGkind("Mersenne-Twister", "Inversion", "Rejection")

# Values transcribed from frozen Bayesian plan sections 3.3-3.4.
priors <- data.frame(
  outcome = rep(c("eff", "abs_err", "loss_share"), each = 2L),
  prior = rep(c("A", "B"), 3L),
  nu0 = rep(c(0.90, 5.0, 0.02), each = 2L),
  kappa = rep(c(0.15, 6.0, 0.05), each = 2L),
  tau_scale = c(0.50, 0.05, 5.0, 3.0, 0.50, 0.05),
  sigma_scale = rep(c(0.10, 4.0, 0.10), each = 2L),
  seed = 2026110601L + seq_len(6L) - 1L,
  stringsAsFactors = FALSE
)
pdf_names <- paste0(priors$outcome, "_prior_", priors$prior, ".pdf")
outputs <- file.path(out_dir, c(pdf_names, "prior_predictive_summary.csv", "sessionInfo.txt"))
if (any(file.exists(outputs))) stop("Refusing to overwrite prior-predictive outputs.")

summaries <- list()
for (i in seq_len(nrow(priors))) {
  p <- priors[i, ]
  set.seed(p$seed)
  # Each independent draw is a new hierarchy, one new cell, one new run.
  # The resulting marginal prediction does not assume independence of cells
  # sharing a hierarchy and is not a joint family/event simulation.
  nu <- rnorm(n, p$nu0, p$kappa)
  tau <- abs(rnorm(n, 0, p$tau_scale))
  z <- rnorm(n)
  mu <- nu + tau * z
  sigma <- abs(rnorm(n, 0, p$sigma_scale))
  y <- rnorm(n, mu, sigma)
  stopifnot(all(is.finite(mu)), all(is.finite(y)), all(tau >= 0), all(sigma >= 0))
  bounded <- p$outcome != "abs_err"
  below <- mean(y < 0)
  above <- if (bounded) mean(y > 1) else NA_real_
  outside <- if (bounded) mean(y < 0 | y > 1) else below
  qs <- quantile(y, c(0.005, 0.025, 0.5, 0.975, 0.995), names = FALSE)
  summaries[[i]] <- data.frame(
    p, draws = n, support_check = if (bounded) "[0,1]" else "nonnegative only; upper bound not assessed",
    predictive_mean = mean(y), predictive_sd = sd(y),
    q005 = qs[1L], q025 = qs[2L], median = qs[3L], q975 = qs[4L], q995 = qs[5L],
    below_zero = below, above_one = above, outside_checked_support = outside,
    outside_mcse = sqrt(outside * (1 - outside) / n),
    cell_mean_below_zero = mean(mu < 0),
    cell_mean_above_one = if (bounded) mean(mu > 1) else NA_real_,
    stringsAsFactors = FALSE
  )
  pdf(file.path(out_dir, pdf_names[i]), width = 9, height = 7, onefile = TRUE)
  par(mfrow = c(2, 1), mar = c(4.2, 4.2, 3.0, 1.0), oma = c(3.0, 0, 2.2, 0))
  for (which_plot in c("mu", "y")) {
    values <- if (which_plot == "mu") mu else y
    display <- quantile(values, c(0.005, 0.995), names = FALSE)
    hist(values, breaks = 150L, freq = FALSE, xlim = display,
         main = if (which_plot == "mu") "Prior new-cell mean" else "Prior new-run outcome",
         xlab = if (which_plot == "mu") "mu" else "y", col = "grey85", border = "white")
    abline(v = if (bounded) c(0, 1) else 0, col = "firebrick", lty = 2L, lwd = 1.8)
  }
  mtext(paste("LLM-generated; pending author review:", p$outcome, "Prior", p$prior),
        outer = TRUE, side = 3, line = 0.5, font = 2)
  mtext("100,000 independent prior draws; x-axes show central 99%; all draws enter summaries.",
        outer = TRUE, side = 1, line = 0.7, cex = 0.8)
  mtext(if (bounded) "Dashed lines: natural support [0,1]. Untruncated Normal model."
        else "Dashed line: lower support bound 0. Upper support not assessed. Untruncated Normal model.",
        outer = TRUE, side = 1, line = 1.8, cex = 0.8)
  dev.off()
}
summary <- do.call(rbind, summaries)
stopifnot(nrow(summary) == 6L,
          all(summary$outside_checked_support >= 0 & summary$outside_checked_support <= 1))
write.csv(summary, file.path(out_dir, "prior_predictive_summary.csv"), row.names = FALSE, na = "NA")
writeLines(c("LLM-generated implementation; pending author review.",
             "Prior predictive simulation only; no posterior fitting or observed data used.",
             capture.output(sessionInfo())), file.path(out_dir, "sessionInfo.txt"))
cat("Prior-predictive checks complete: six PDFs and six summary rows.\n")
