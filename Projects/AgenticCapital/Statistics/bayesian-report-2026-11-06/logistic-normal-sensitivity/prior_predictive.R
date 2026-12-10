# LLM-generated post-data prior-predictive diagnostic; pending author review.
# No posterior model is fit here.
suppressPackageStartupMessages({library(statmod);library(jsonlite);library(digest)})
args <- commandArgs(FALSE)
here <- dirname(normalizePath(sub("^--file=", "", args[grepl("^--file=", args)]), mustWork=TRUE))
input <- Sys.getenv("BAYESIAN_SENSITIVITY_INPUT", unset="")
if (!nzchar(input)) {
  candidates <- c(file.path(here,"inputs","selected_runs.csv"),
    file.path(dirname(here),"bayesian-normal-reproduction-2026-11-06","inputs","selected_runs.csv"))
  available <- candidates[file.exists(candidates)]
  if (!length(available)) stop("Prepare inputs/selected_runs.csv or set BAYESIAN_SENSITIVITY_INPUT.")
  input <- available[[1L]]
}
if (!file.exists(input)) stop("Verified selected_runs.csv not found: ", input)
input_manifest <- file.path(dirname(input),"input_manifest.json")
if (!file.exists(input_manifest)) stop("Missing prepared input_manifest.json.")
prepared <- jsonlite::fromJSON(input_manifest,simplifyVector=FALSE)
if (digest(file=input,algo="sha256") != prepared$selected_runs_sha256) stop("Prepared input hash mismatch.")
dat <- read.csv(input, stringsAsFactors=FALSE)
dat <- dat[dat$outcome == "eff",]
stopifnot(nrow(dat) > 0L, all(dat$value >= 0 & dat$value <= 1))
keys <- unique(dat[c("model", "cell")])
keys$n <- vapply(seq_len(nrow(keys)), function(i) sum(dat$model == keys$model[i] & dat$cell == keys$cell[i]), integer(1))
keys$obs_mean <- vapply(seq_len(nrow(keys)), function(i) mean(dat$value[dat$model == keys$model[i] & dat$cell == keys$cell[i]]), numeric(1))
keys$obs_zero <- vapply(seq_len(nrow(keys)), function(i) sum(dat$value[dat$model == keys$model[i] & dat$cell == keys$cell[i]] == 0), integer(1))
keys$obs_one <- vapply(seq_len(nrow(keys)), function(i) sum(dat$value[dat$model == keys$model[i] & dat$cell == keys$cell[i]] == 1), integer(1))
if (any(table(keys$model) != 10L)) stop("Expected 10 selected efficiency cells per model.")
set.seed(2026110607)
B <- 25000L
gh <- statmod::gauss.quad.prob(24L, dist="normal")
endpoint_priors <- list(D05_weak=c(.5,9,.5), D05_tighter=c(1,18,1))
scales <- c(.5,1,2)
out <- list(); row <- 0L
for (m in unique(keys$model)) {
  km <- keys[keys$model == m,]
  for (ep in names(endpoint_priors)) for (st in scales) for (ss in scales) {
    nu <- rnorm(B,0,2); tau <- abs(rnorm(B,0,st))
    eta <- sapply(seq_len(nrow(km)), function(j) nu + tau*rnorm(B))
    sig <- sapply(seq_len(nrow(km)), function(j) abs(rnorm(B,0,ss)))
    a <- endpoint_priors[[ep]]
    for (j in seq_len(nrow(km))) {
      g <- cbind(rgamma(B,a[1]),rgamma(B,a[2]),rgamma(B,a[3]))
      q <- g/rowSums(g)
      mi <- rep(0,B); m2 <- rep(0,B)
      for (k in seq_along(gh$nodes)) {
        y <- plogis(eta[,j]+sig[,j]*gh$nodes[k])
        mi <- mi+gh$weights[k]*y; m2 <- m2+gh$weights[k]*y^2
      }
      pm <- q[,3]+q[,2]*mi
      pv <- pmax(0,q[,3]+q[,2]*m2-pm^2)
      n <- km$n[j]
      n0 <- rbinom(B,n,q[,1])
      n1 <- rbinom(B,n-n0,q[,3]/pmax(1e-15,1-q[,1]))
      sm <- rnorm(B,pm,sqrt(pv/n))
      row <- row+1L
      out[[row]] <- data.frame(model=m,cell=km$cell[j],n=n,endpoint_prior=ep,
        tau_halfnormal_scale=st,sigma_halfnormal_scale=ss,
        prior_mean_efficiency=mean(pm),prior_mean_q025=unname(quantile(pm,.025)),
        prior_mean_q975=unname(quantile(pm,.975)),
        prior_predictive_sample_mean_q025=unname(quantile(sm,.025)),
        prior_predictive_sample_mean_q975=unname(quantile(sm,.975)),
        prior_predictive_zero_count_mean=mean(n0),prior_predictive_zero_count_q975=unname(quantile(n0,.975)),
        prior_predictive_one_count_mean=mean(n1),prior_predictive_one_count_q975=unname(quantile(n1,.975)),
        observed_mean=km$obs_mean[j],observed_zero_count=km$obs_zero[j],observed_one_count=km$obs_one[j])
    }
  }
}
res <- do.call(rbind,out)
write.csv(res,file.path(here,"prior_predictive_cells.csv"),row.names=FALSE)
capture.output(sessionInfo(),file=file.path(here,"sessionInfo-prior-predictive.txt"))
cat("Prior predictive cells:",nrow(res),"; draws per cell:",B,"\n")
