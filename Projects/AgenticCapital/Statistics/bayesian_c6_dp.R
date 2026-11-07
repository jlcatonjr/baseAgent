#!/usr/bin/env Rscript
# Post-data Bayesian C6 sensitivity fit. The registered Bayesian analysis is
# left untouched. Run from the repository root with Rscript.

suppressPackageStartupMessages(library(jsonlite))
suppressPackageStartupMessages(library(digest))

ROOT <- normalizePath(".")
OUT <- file.path(ROOT, "Projects/AgenticCapital/Statistics/bayesian-c6-dp-2026-11-07")
N_DRAWS <- 100000L
CHUNK <- 500L
TAIL_TOL <- 1e-12
MODELS <- c("gpt-4o-mini", "gemma-4-31b-it-deepinfra", "gemini-3.1-flash-lite", "jev-1.13", "gpt-6-luna")
DISPLAY <- c("GPT-4o-mini", "Gemma 4 31B", "Gemini 3.1 Flash Lite", "Jev 1.13", "GPT-6-luna")
PRIORS <- data.frame(
  prior = sprintf("C6-DP-%02d", 1:6),
  alpha = c(.5, 1, 4, 1, 1, 1),
  h00 = c(1/3, 1/3, 1/3, .05, 1/3, 1/3),
  h10 = c(1/3, 1/3, 1/3, .05, 1/3, 1/3),
  h11 = c(1/3, 1/3, 1/3, .90, 1/3, 1/3),
  eps = c(.10, .10, .10, .10, .05, .20),
  stringsAsFactors = FALSE
)

fail <- function(...) stop(paste0(...), call. = FALSE)
sha256 <- function(path) digest(file = path, algo = "sha256", serialize = FALSE)
json_file <- function(path) fromJSON(path, simplifyVector = FALSE)
as_num <- function(x, what) {
  y <- suppressWarnings(as.numeric(unlist(x)))
  if (length(y) != 1L || !is.finite(y)) fail("Invalid numeric field: ", what)
  y
}
read_jsonl_gz <- function(path) {
  con <- gzfile(path, open = "rt"); on.exit(close(con))
  lines <- readLines(con, warn = FALSE)
  lapply(lines[nzchar(lines)], fromJSON, simplifyVector = FALSE)
}
rate_field <- function(row, field) {
  measures <- row$measures
  if (is.null(measures[[field]]) || length(measures[[field]]) != 1L ||
      !is.finite(measures[[field]])) fail("Missing/non-finite ", field, " in seed ", row$seed)
  as.numeric(measures[[field]])
}

load_inputs <- function() {
  base <- file.path(ROOT, "Projects/AgenticCapital/experiment1")
  out <- vector("list", length(MODELS)); names(out) <- MODELS
  comp_cache <- list()
  for (i in seq_along(MODELS)) {
    slug <- MODELS[[i]]
    model_dir <- file.path(base, "results/t51", slug)
    analysis_path <- file.path(model_dir, "ANALYSIS.json")
    a <- json_file(analysis_path)
    cohort <- as.integer(a$cohort)
    plan_files <- list.files(model_dir, pattern = "^plan_c[0-9]+\\.json$", full.names = TRUE)
    plans <- lapply(plan_files, json_file)
    matched <- which(vapply(plans, function(p) identical(as.character(p$plan_sha), as.character(a$plan_sha)), logical(1)))
    if (length(matched) != 1L) fail("Expected one plan matching ANALYSIS plan_sha for ", slug)
    p <- plans[[matched]]
    if (as.integer(p$cohort) != cohort) fail("Cohort mismatch in plan for ", slug)
    seeds <- sort(as.integer(unlist(p$cells[["LS-U"]]$seeds)))
    if (length(seeds) != as.integer(p$cells[["LS-U"]]$n) || anyDuplicated(seeds)) fail("Invalid LS-U plan seed list for ", slug)
    result_files <- list.files(model_dir, pattern = "^LS-U_confirmatory_[0-9]+\\.result\\.json$", full.names = TRUE)
    rows <- lapply(result_files, json_file)
    eligible <- vapply(rows, function(r) identical(r$cell, "LS-U") && identical(r$world, "symmetric") &&
      as.integer(r$cohort) == cohort && identical(r$phase, "confirmatory") &&
      as.integer(r$grid_step) == 5L && isTRUE(r$unconstrained), logical(1))
    rows <- rows[eligible]
    row_seeds <- vapply(rows, function(r) as.integer(r$seed), integer(1))
    if (anyDuplicated(row_seeds) || !identical(sort(row_seeds), seeds)) fail("LS-U result seed set does not exactly match plan for ", slug)
    E <- vapply(rows, rate_field, numeric(1), field = "exposure_share")
    R <- vapply(rows, rate_field, numeric(1), field = "realized_loss_share")
    if (any(!is.finite(E) | E < 0 | E > 1) || any(!is.finite(R) | R < 0 | R > 1)) fail("Rate outside [0,1] for ", slug)
    # All eligible records need defined quote and trade denominators.
    if (any(vapply(rows, function(r) is.null(r$measures$exposure_share) || is.null(r$measures$realized_loss_share), logical(1)))) fail("Undefined run-level denominator rate for ", slug)

    block <- a$final_comparator_block
    comp_path <- file.path(ROOT, block$runs)
    if (!file.exists(comp_path) || sha256(comp_path) != block$runs_sha256) fail("Final comparator hash mismatch for ", slug)
    comp_key <- basename(comp_path)
    if (is.null(comp_cache[[comp_key]])) {
      cr <- read_jsonl_gz(comp_path)
      bounds <- as.integer(unlist(p$comparator$block))
      if (length(bounds) != 2L || as.integer(block$runs_per_cell) != bounds[[2]]-bounds[[1]]+1L) fail("Invalid planned comparator seed block for ", slug)
      cr <- Filter(function(r) identical(r$world, "symmetric") && identical(r$arm, "ZI-U") &&
        is.null(r$Q) && as.integer(r$grid_step) == 5L && as.integer(r$seed) >= bounds[[1]] &&
        as.integer(r$seed) <= bounds[[2]], cr)
      if (length(cr) != as.integer(block$runs_per_cell)) fail("Comparator eligible run count mismatch for ", slug)
      cseeds <- sort(vapply(cr, function(r) as.integer(r$seed), integer(1)))
      if (anyDuplicated(cseeds) || !identical(cseeds, seq.int(bounds[[1]],bounds[[2]]))) fail("Comparator seed block mismatch for ", slug)
      if (any(vapply(cr, function(r) !identical(as.character(r$code_sha),as.character(p$simulation_code)) ||
          !identical(as.character(r$code_sha),as.character(block$code_sha)) || length(r$violations)>0L ||
          !is.null(r$measures$violations) && as.numeric(r$measures$violations)!=0, logical(1)))) fail("Comparator identity/violation check failed for ", slug)
      CE <- vapply(cr, rate_field, numeric(1), field = "exposure_share")
      CR <- vapply(cr, rate_field, numeric(1), field = "realized_loss_share")
      if (any(!is.finite(CE) | CE < 0 | CE > 1) || any(!is.finite(CR) | CR < 0 | CR > 1)) fail("Comparator rate outside [0,1] for ", slug)
      comp_cache[[comp_key]] <- list(E=CE, R=CR, path=block$runs, sha256=block$runs_sha256,
        n=length(cr), arm="ZI-U", world="symmetric", Q=NULL, grid_step=5L,
        seed_bounds=bounds, simulation_code_sha256=p$simulation_code,
        observed_code_sha256=unique(vapply(cr,function(r) as.character(r$code_sha),character(1))),
        unique_seed_count=length(unique(cseeds)), violation_count=sum(vapply(cr,function(r)
          length(r$violations)>0L || (!is.null(r$measures$violations) && as.numeric(r$measures$violations)!=0),logical(1))))
    }
    out[[slug]] <- list(E=E, R=R, cohort=cohort, n=length(rows), plan_sha=a$plan_sha,
      analysis_sha=sha256(analysis_path), comparator=comp_cache[[comp_key]], comparator_key=comp_key)
  }
  list(models=out, comparator_cache=comp_cache)
}

draw_base_mean <- function(beta, eps, m, two_rates = FALSE, tol = TAIL_TOL) {
  rem <- rep(1, m); e <- r <- numeric(m); iter <- 0L
  while (any(rem > tol)) {
    iter <- iter + 1L
    if (iter > 2000L) fail("Stick-breaking tail failed to reach tolerance")
    ix <- which(rem > tol)
    v <- rbeta(length(ix), 1, beta)
    w <- rem[ix] * v
    u <- runif(length(ix))
    atom <- numeric(length(ix))
    one <- u >= eps & u < 2*eps
    interior <- u >= 2*eps
    atom[one] <- 1
    atom[interior] <- runif(sum(interior))
    e[ix] <- e[ix] + w * atom
    if (two_rates) {
      u2 <- runif(length(ix)); atom2 <- numeric(length(ix))
      one2 <- u2 >= eps & u2 < 2*eps; interior2 <- u2 >= 2*eps
      atom2[one2] <- 1; atom2[interior2] <- runif(sum(interior2))
      r[ix] <- r[ix] + w * atom2
    }
    rem[ix] <- rem[ix] * (1-v)
  }
  list(e_lo=e, e_hi=e+rem, r_lo=r, r_hi=r+if (two_rates) rem else 0, tail=rem)
}

draw_arm <- function(Eobs, Robs, prior, m, seed) {
  set.seed(seed)
  n <- length(Eobs)
  if (length(Robs) != n) fail("Paired rate vector length mismatch")
  a <- prior$alpha; h00 <- prior$h00; h10 <- prior$h10; h11 <- prior$h11; eps <- prior$eps
  beta10 <- a*h10; beta11 <- a*h11
  e_lo <- e_hi <- r_lo <- r_hi <- numeric(m)
  start <- 1L
  while (start <= m) {
    take <- min(CHUNK, m-start+1L); ix <- start:(start+take-1L)
    # Posterior pattern weights: observed records are all (1,1).
    Gpi <- cbind(rgamma(take, a*h00), rgamma(take, beta10), rgamma(take, beta11+n))
    Gpi <- Gpi / rowSums(Gpi)
    q10 <- draw_base_mean(beta10, eps, take, two_rates=FALSE)
    # Posterior DP within pattern (1,1): one residual base atom mass, n observed atoms.
    g0 <- rgamma(take, beta11)
    Gw <- matrix(rgamma(n*take, 1), nrow=n, ncol=take)
    denom <- g0 + colSums(Gw)
    residual <- draw_base_mean(beta11, eps, take, two_rates=TRUE)
    w0 <- g0/denom
    q11e_lo <- (as.numeric(crossprod(Eobs, Gw)) + g0*residual$e_lo)/denom
    q11e_hi <- (as.numeric(crossprod(Eobs, Gw)) + g0*residual$e_hi)/denom
    q11r_lo <- (as.numeric(crossprod(Robs, Gw)) + g0*residual$r_lo)/denom
    q11r_hi <- (as.numeric(crossprod(Robs, Gw)) + g0*residual$r_hi)/denom
    den <- Gpi[,2] + Gpi[,3]
    e_lo[ix] <- (Gpi[,2]*q10$e_lo + Gpi[,3]*q11e_lo)/den
    e_hi[ix] <- (Gpi[,2]*q10$e_hi + Gpi[,3]*q11e_hi)/den
    r_lo[ix] <- q11r_lo; r_hi[ix] <- q11r_hi
    start <- start + take
  }
  list(e_lo=e_lo,e_hi=e_hi,r_lo=r_lo,r_hi=r_hi,
       max_e_width=max(e_hi-e_lo),max_r_width=max(r_hi-r_lo))
}

summ <- function(x) c(mean=mean(x), q025=unname(quantile(x,.025)), median=unname(quantile(x,.5)), q975=unname(quantile(x,.975)))

self_check <- function() {
  set.seed(440607)
  m <- 30000L; beta <- .7; eps <- .1
  base <- draw_base_mean(beta, eps, m, two_rates=FALSE)
  base_mid <- (base$e_lo+base$e_hi)/2
  base_se <- sd(base_mid)/sqrt(m)
  if (abs(mean(base_mid)-.5) > 5*base_se) fail("Prior DP mean self-check failed")
  obs <- c(0,.2,.8,1); g0 <- rgamma(m,beta)
  Gw <- matrix(rgamma(length(obs)*m,1),nrow=length(obs),ncol=m)
  rem <- draw_base_mean(beta,eps,m,two_rates=FALSE)
  qpost <- (as.numeric(crossprod(obs,Gw))+g0*(rem$e_lo+rem$e_hi)/2)/(g0+colSums(Gw))
  expected <- (sum(obs)+beta*.5)/(length(obs)+beta)
  post_se <- sd(qpost)/sqrt(m)
  if (abs(mean(qpost)-expected) > 5*post_se) fail("Conjugate DP posterior mean self-check failed")
  # Exercise strict joint-draw event logic, including a numerical boundary case.
  eLlo <- c(.01,.11,.05); eLhi <- c(.01,.11,.15)
  rLlo <- c(.02,.02,.02); rLhi <- c(.02,.02,.02)
  eZlo <- c(.2,.2,.2); eZhi <- c(.3,.3,.3)
  rZlo <- c(.2,.2,.2); rZhi <- c(.3,.3,.3)
  truth <- eLhi<.1 & rLhi<.1 & eLhi<eZlo & rLhi<rZlo
  falsity <- eLlo>=.1 | rLlo>=.1 | eLlo>=eZhi | rLlo>=rZhi
  if (!identical(truth,c(TRUE,FALSE,FALSE)) || !identical(falsity,c(FALSE,TRUE,FALSE))) fail("Joint event interval self-check failed")
  data.frame(check=c("prior_mean", "conjugate_posterior_mean", "joint_event_interval_logic"),
    observed=c(mean(base_mid),mean(qpost),NA_real_), expected=c(.5,expected,NA_real_),
    mcse=c(base_se,post_se,NA_real_), result="PASS", stringsAsFactors=FALSE)
}

run_fit <- function(inputs) {
  set.seed(881107)
  control_draws <- list(); rows <- list(); k <- 0L
  comp_names <- names(inputs$comparator_cache)
  for (pi in seq_len(nrow(PRIORS))) {
    prior <- as.list(PRIORS[pi,])
    for (ci in seq_along(comp_names)) {
      ck <- comp_names[[ci]]; comp <- inputs$comparator_cache[[ck]]
      cache_key <- paste(prior$prior, ck, sep="|")
      seed_z <- 710000L + pi*1000L + ci
      control_draws[[cache_key]] <- draw_arm(comp$E, comp$R, prior, N_DRAWS, seed_z)
    }
  }
  for (mi in seq_along(MODELS)) {
    slug <- MODELS[[mi]]; x <- inputs$models[[slug]]
    for (pi in seq_len(nrow(PRIORS))) {
      prior <- as.list(PRIORS[pi,]); ck <- x$comparator_key
      z <- control_draws[[paste(prior$prior, ck, sep="|")]]
      llm_seed <- 510000L + mi*1000L + pi
      l <- draw_arm(x$E, x$R, prior, N_DRAWS, llm_seed)
      true <- l$e_hi < .10 & l$r_hi < .10 & l$e_hi < z$e_lo & l$r_hi < z$r_lo
      false <- l$e_lo >= .10 | l$r_lo >= .10 | l$e_lo >= z$e_hi | l$r_lo >= z$r_hi
      if (any(true & false)) fail("Event interval logic overlap")
      ambiguous <- !(true | false)
      p_lo <- mean(true); p_hi <- mean(true | ambiguous)
      k_lo <- sum(true); k_hi <- sum(true | ambiguous)
      mc95_lo <- if (k_lo==0) 0 else qbeta(.025,k_lo,N_DRAWS-k_lo+1)
      mc95_hi <- if (k_hi==N_DRAWS) 1 else qbeta(.975,k_hi+1,N_DRAWS-k_hi)
      if (max(l$max_e_width,l$max_r_width,z$max_e_width,z$max_r_width) > 2.1e-12) fail("Posterior mean interval exceeds numerical tail bound")
      sl <- list(eL=summ((l$e_lo+l$e_hi)/2), rL=summ((l$r_lo+l$r_hi)/2),
        eZ=summ((z$e_lo+z$e_hi)/2), rZ=summ((z$r_lo+z$r_hi)/2),
        de=summ((l$e_lo+l$e_hi-z$e_lo-z$e_hi)/2), dr=summ((l$r_lo+l$r_hi-z$r_lo-z$r_hi)/2))
      k <- k+1L
      rows[[k]] <- data.frame(model=DISPLAY[[mi]], model_slug=slug, cohort=x$cohort,
        llm_runs=x$n, comparator_runs=x$comparator$n, comparator_file=x$comparator$path,
        comparator_sha256=x$comparator$sha256, prior=prior$prior, alpha=prior$alpha,
        H00=prior$h00,H10=prior$h10,H11=prior$h11,epsilon=prior$eps,
        draws=N_DRAWS,seed_llm=llm_seed,seed_zi=710000L+pi*1000L+match(ck,comp_names),
        eL_mean=sl$eL["mean"],eL_q025=sl$eL["q025"],eL_median=sl$eL["median"],eL_q975=sl$eL["q975"],
        rL_mean=sl$rL["mean"],rL_q025=sl$rL["q025"],rL_median=sl$rL["median"],rL_q975=sl$rL["q975"],
        eZ_mean=sl$eZ["mean"],eZ_q025=sl$eZ["q025"],eZ_median=sl$eZ["median"],eZ_q975=sl$eZ["q975"],
        rZ_mean=sl$rZ["mean"],rZ_q025=sl$rZ["q025"],rZ_median=sl$rZ["median"],rZ_q975=sl$rZ["q975"],
        diff_e_mean=sl$de["mean"],diff_e_q025=sl$de["q025"],diff_e_median=sl$de["median"],diff_e_q975=sl$de["q975"],
        diff_r_mean=sl$dr["mean"],diff_r_q025=sl$dr["q025"],diff_r_median=sl$dr["median"],diff_r_q975=sl$dr["q975"],
        P_D_lower=p_lo,P_D_upper=p_hi,MCSE_lower=sqrt(p_lo*(1-p_lo)/N_DRAWS),
        MCSE_upper=sqrt(p_hi*(1-p_hi)/N_DRAWS),ambiguous_draws=sum(ambiguous),
        MC95_lower=mc95_lo,MC95_upper=mc95_hi,
        max_mean_interval_width=max(l$max_e_width,l$max_r_width,z$max_e_width,z$max_r_width),
        support_D=if (p_lo > .95) "supported" else if (p_hi <= .95) "not_established" else "numerically_unresolved",
        stringsAsFactors=FALSE)
      cat(sprintf("Completed %s %s: P(D) in [%.5f, %.5f]\n", DISPLAY[[mi]], prior$prior, p_lo, p_hi))
    }
  }
  do.call(rbind, rows)
}

if (!dir.exists(OUT)) dir.create(OUT, recursive=TRUE)
self_checks <- self_check()
write.csv(self_checks, file.path(OUT,"computation_self_checks.csv"), row.names=FALSE)
inputs <- load_inputs()
write.csv(PRIORS, file.path(OUT,"approved_prior_grid.csv"), row.names=FALSE)
results <- run_fit(inputs)
write.csv(results, file.path(OUT,"posterior_summary.csv"), row.names=FALSE)
input_manifest <- lapply(inputs$models, function(x) list(n=x$n, cohort=x$cohort,
  plan_sha=x$plan_sha, analysis_sha256=x$analysis_sha, comparator_file=x$comparator$path,
  comparator_sha256=x$comparator$sha256, comparator_n=x$comparator$n,
  comparator_arm=x$comparator$arm, comparator_world=x$comparator$world,
  comparator_Q_is_null=is.null(x$comparator$Q), comparator_grid_step=x$comparator$grid_step,
  comparator_seed_bounds=x$comparator$seed_bounds,
  comparator_simulation_code_sha256=x$comparator$simulation_code_sha256,
  comparator_observed_code_sha256=x$comparator$observed_code_sha256,
  comparator_unique_seed_count=x$comparator$unique_seed_count,
  comparator_violation_count=x$comparator$violation_count,
  e_zero=sum(x$E==0),e_one=sum(x$E==1),r_zero=sum(x$R==0),r_one=sum(x$R==1)))
write_json(list(analysis="Bayesian C6 post-data joint DP sensitivity", date=as.character(Sys.Date()),
  event="e_L < 0.10, r_L < 0.10, e_L < e_Z, r_L < r_Z", strict_rule="P(D|data) > 0.95",
  draws=N_DRAWS, chunk=CHUNK, stick_tail_tolerance=TAIL_TOL,
  rng=list(kind=RNGkind(), R=R.version.string), inputs=input_manifest,
  results_file="posterior_summary.csv", source_sha256=sha256(file.path(ROOT,"Projects/AgenticCapital/Statistics/bayesian_c6_dp.R"))),
  file.path(OUT,"run_manifest.json"), pretty=TRUE, auto_unbox=TRUE)
capture.output(sessionInfo(), file=file.path(OUT,"sessionInfo.txt"))
cat("Wrote", file.path(OUT,"posterior_summary.csv"), "\n")
