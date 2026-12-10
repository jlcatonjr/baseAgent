# Purpose: retained Bayesian replication utility (run.R).
# Lifecycle: UTILITY
# Created: 2026-11-06
# LLM-generated fresh reproduction and posterior predictive checks; pending author review.
# Does not run the frozen script, apply failure weights, fit loss shares, or define C6.
suppressPackageStartupMessages({library(rstan); library(posterior); library(jsonlite)})
argv <- commandArgs(FALSE)
here <- dirname(normalizePath(sub("^--file=", "", argv[grepl("^--file=", argv)]), mustWork=TRUE))
args <- commandArgs(TRUE)
only_model <- if (length(args)) args[[1L]] else NULL
input_file <- file.path(here, "inputs", "selected_runs.csv")
if (!file.exists(input_file)) stop("Run prepare_inputs.py first.")
runs <- read.csv(input_file, stringsAsFactors=FALSE)
models <- c("gpt-4o-mini", "gemma-4-31b-it-deepinfra", "gemini-3.1-flash-lite", "jev-1.13")
if (!is.null(only_model)) {
  stopifnot(only_model %in% models)
  models <- only_model
}
out <- file.path(here, "fresh-results-v2")
dir.create(out, showWarnings=FALSE)
if (isTRUE(nzchar(Sys.readlink(out), keepNA=TRUE))) stop("Refuse symlink output directory.")
for (m in models) if (file.exists(file.path(out, m))) stop("Refuse existing model output: ", m)
options(mc.cores=4L)
rstan_options(auto_write=FALSE)
RNGkind("Mersenne-Twister", "Inversion", "Rejection")
writeLines(c("LLM-generated fresh reproduction; pending author review.",
             "RStan interface departure from original CmdStanR; frozen priors/Normal target retained.",
             capture.output(sessionInfo())), file.path(out, paste0("session-", if (is.null(only_model)) "all" else only_model, ".txt")))

# Validate the grouped expression, including data-only Normal constant, at multiple
# parameter values against the direct run-level likelihood for every actual cell.
split_runs <- split(runs$value, interaction(runs$model, runs$outcome, runs$cell, drop=TRUE))
for (ys in split_runs) {
  n <- length(ys); ym <- mean(ys); sse <- sum((ys-ym)^2)
  if (n < 2L || !is.finite(sse) || sse <= 1e-14) stop("Degenerate cell: no fit authorized.")
  for (offset in c(-0.7,0,0.9)) for (scale in c(0.5,1,2)) {
    sig <- sd(ys)*scale; mu <- ym+offset*sd(ys)
    direct <- sum(dnorm(ys, mu, sig, log=TRUE))
    grouped <- -n*log(sig)-(sse+n*(ym-mu)^2)/(2*sig^2)-n*log(2*pi)/2
    stopifnot(abs(direct-grouped) <= 1e-7*max(1,abs(direct)))
  }
}
cat("Grouped/run-level likelihood equivalence PASS for",length(split_runs),"cells.\n")
model <- stan_model(file=file.path(here,"grouped_normal.stan"), model_name="fresh_grouped_normal")
diagnostic_rows <- list(); predictive_rows <- list()
skew <- function(x) {v <- mean((x-mean(x))^2); if(v<=0) return(NA_real_); mean((x-mean(x))^3)/v^1.5}
for (m in models) for (outcome in c("eff","abs_err")) {
  d <- runs[runs$model==m & runs$outcome==outcome,]
  cells <- sort(unique(d$cell)); ys <- lapply(cells,function(c) d$value[d$cell==c])
  cell_n <- vapply(ys,length,integer(1)); ym <- vapply(ys,mean,numeric(1))
  sse <- vapply(ys,function(y)sum((y-mean(y))^2),numeric(1))
  expected <- if(outcome=="eff") 10L else 6L
  stopifnot(length(cells)==expected,all(cell_n>=2),all(sse>1e-14))
  for (prior in c("A","B")) {
    destination <- file.path(out,m,paste(outcome,prior,sep="_"))
    if(file.exists(destination) || isTRUE(nzchar(Sys.readlink(destination), keepNA=TRUE))) stop("Refuse overwrite/symlink")
    dir.create(destination,recursive=TRUE)
    p <- if(outcome=="eff") list(nu0=.90,kappa=.15,tau_scale=if(prior=="A") .50 else .05,sigma_scale=.10) else
      list(nu0=5,kappa=6,tau_scale=if(prior=="A")5 else 3,sigma_scale=4)
    data <- c(list(C=length(cells),n=as.numeric(cell_n),ybar=ym,sse=sse),p)
    write.csv(data.frame(cell=cells,n=cell_n,mean=ym,sse=sse),file.path(destination,"cell_summaries.csv"),row.names=FALSE)
    seed <- 202611060L + match(m,c("gpt-4o-mini","gemma-4-31b-it-deepinfra","gemini-3.1-flash-lite","jev-1.13"))*10L + (outcome=="abs_err")*2L+(prior=="B")
    success <- FALSE
    for (attempt in 1:2) {
      warmup <- if(attempt==1L)2000L else 4000L
      cat("Fitting",m,outcome,prior,"attempt",attempt,"\n");flush.console()
      fit <- sampling(model,data=data,chains=4L,iter=warmup+2000L,warmup=warmup,seed=seed+attempt-1L,
                      cores=4L,refresh=500L,
                      control=list(adapt_delta=.99,max_treedepth=15L,metric="dense_e"))
      draws <- rstan::extract(fit,permuted=FALSE,inc_warmup=FALSE)
      params <- dimnames(draws)[[3L]]
      monitored <- draws[,,params!="lp__",drop=FALSE]
      diag <- posterior::summarise_draws(posterior::as_draws_array(monitored))
      sampler <- get_sampler_params(fit,inc_warmup=FALSE)
      rhat <- max(diag$rhat); bulk <- min(diag$ess_bulk)
      divergences <- sum(vapply(sampler,function(x)sum(x[,"divergent__"]),numeric(1)))
      depth <- sum(vapply(sampler,function(x)sum(x[,"treedepth__"]>=15L),numeric(1)))
      ebfmi <- vapply(sampler,function(x)mean(diff(x[,"energy__"])^2)/var(x[,"energy__"]),numeric(1))
      success <- is.finite(rhat)&&is.finite(bulk)&&rhat<1.01&&bulk>400
      prefix <- paste0("attempt",attempt)
      saveRDS(list(draws=draws,sampler=sampler,cells=cells,diagnostics=as.data.frame(diag)),file.path(destination,paste0(prefix,"_draws.rds")))
      metadata <- list(status="fresh reproduction; LLM-generated implementation pending author review",
                       interface="RStan",outcome=outcome,model=m,prior=prior,prior_parameters=p,
                       seed=seed+attempt-1L,chains=4L,warmup=warmup,retained_per_chain=2000L,
                       metric="dense_e",adapt_delta=.99,max_treedepth=15L,
                       max_rhat=rhat,min_bulk_ess=bulk,divergences=divergences,tree_depth_hits=depth,
                       ebfmi=ebfmi,registered_parameter_gate_pass=success,
                       note="Sampler flags retained as qualifications; no substantive selection between attempts.")
      write_json(metadata,file.path(destination,paste0(prefix,"_metadata.json")),auto_unbox=TRUE,pretty=TRUE,digits=16)
      diagnostic_rows[[length(diagnostic_rows)+1L]] <- data.frame(model=m,outcome=outcome,prior=prior,attempt=attempt,
          max_rhat=rhat,min_bulk_ess=bulk,divergences=divergences,tree_depth_hits=depth,min_ebfmi=min(ebfmi),gate_pass=success)
      write.csv(do.call(rbind,diagnostic_rows),file.path(out,paste0("diagnostics-",if(is.null(only_model))"all" else only_model,".csv")),row.names=FALSE)
      if(success) break
    }
    if(!success) {warning("Persistent convergence failure; no posterior predictive claim: ",m," ",outcome," ",prior);next}
    # Complete chain sets stay intact. Uniform deterministic thinning across all
    # four chain arrays is used only to bound descriptive predictive computation.
    flatten <- function(parameter) as.numeric(draws[,,parameter])
    mu <- sapply(seq_along(cells),function(j)flatten(paste0("mu[",j,"]")))
    sigma <- sapply(seq_along(cells),function(j)flatten(paste0("sigma[",j,"]")))
    colnames(mu)<-colnames(sigma)<-cells
    saveRDS(list(mu=mu,sigma=sigma,cells=cells,selected_attempt=attempt),file.path(destination,"selected_mu_sigma.rds"))
    replicate_ids <- unique(round(seq(1L,nrow(mu),length.out=1000L)))
    set.seed(seed+100000L)
    for(j in seq_along(cells)) {
      y <- ys[[j]]; observed_sd<-sd(y);observed_skew<-skew(y)
      stats <- vapply(replicate_ids,function(k){z<-rnorm(length(y),mu[k,j],sigma[k,j]);c(mean=mean(z),sd=sd(z),skew=skew(z))},numeric(3))
      outside <- pnorm(0,mu[,j],sigma[,j])
      if(outcome=="eff") outside <- outside+pnorm(1,mu[,j],sigma[,j],lower.tail=FALSE)
      predictive_rows[[length(predictive_rows)+1L]] <- data.frame(model=m,outcome=outcome,prior=prior,cell=cells[j],n=length(y),
          observed_mean=mean(y),observed_sd=observed_sd,observed_skew=observed_skew,
          predictive_mean_lo=unname(quantile(stats["mean",],.025)),predictive_mean_hi=unname(quantile(stats["mean",],.975)),
          ppc_sd_upper=mean(stats["sd",]>=observed_sd),ppc_skew_upper=mean(stats["skew",]>=observed_skew),
          predictive_outside_natural_support=mean(outside),replicates=length(replicate_ids),
          support=if(outcome=="eff")"[0,1]" else "nonnegative; upper bound not assessed")
    }
    write.csv(do.call(rbind,diagnostic_rows),file.path(out,paste0("diagnostics-",if(is.null(only_model))"all" else only_model,".csv")),row.names=FALSE)
    write.csv(do.call(rbind,predictive_rows),file.path(out,paste0("predictive-checks-",if(is.null(only_model))"all" else only_model,".csv")),row.names=FALSE)
  }
}
cat("Fresh normal reproduction and bounded descriptive posterior prediction finished.\n")
