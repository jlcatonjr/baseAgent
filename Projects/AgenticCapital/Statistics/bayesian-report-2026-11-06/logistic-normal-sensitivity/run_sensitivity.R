# LLM-generated post-data logistic-Normal efficiency sensitivity; pending author review.
# Exact endpoints use conjugate Dirichlet posterior draws in postprocess_sensitivity.R.
suppressPackageStartupMessages({library(rstan); library(posterior); library(jsonlite); library(digest)})
argv <- commandArgs(FALSE)
here <- dirname(normalizePath(sub("^--file=", "", argv[grepl("^--file=", argv)]), mustWork=TRUE))
input <- Sys.getenv("BAYESIAN_SENSITIVITY_INPUT", unset="")
if (!nzchar(input)) {
  candidates <- c(file.path(here,"inputs","selected_runs.csv"),
    file.path(dirname(here),"bayesian-normal-reproduction-2026-11-06","inputs","selected_runs.csv"))
  available <- candidates[file.exists(candidates)]
  if (!length(available)) stop("Prepare inputs/selected_runs.csv or set BAYESIAN_SENSITIVITY_INPUT.")
  input <- available[[1L]]
}
input_manifest <- file.path(dirname(input),"input_manifest.json")
if (!file.exists(input_manifest)) stop("Missing prepared input_manifest.json.")
prepared <- jsonlite::fromJSON(input_manifest,simplifyVector=FALSE)
if (digest(file=input,algo="sha256") != prepared$selected_runs_sha256) stop("Prepared input hash mismatch.")
if (!file.exists(input)) stop("Verified selected efficiency input missing.")
runs <- read.csv(input, stringsAsFactors=FALSE)
runs <- runs[runs$outcome == "eff",]
if (nrow(runs) != 29580L || any(runs$value < 0 | runs$value > 1)) stop("Unexpected efficiency input inventory/domain.")
models <- c("gpt-4o-mini", "gemma-4-31b-it-deepinfra", "gemini-3.1-flash-lite", "jev-1.13")
endpoint_priors <- list(D05_weak=c(.5,9,.5), D05_tighter=c(1,18,1))
scales <- c(.5,1,2)
out <- file.path(here,"fresh-results")
out_link <- Sys.readlink(out)
if (file.exists(out) || isTRUE(!is.na(out_link) && nzchar(out_link))) stop("Refuse existing/symlink output directory: ",out)
dir.create(out)
writeLines(c("LLM-generated post-data sensitivity; pending author review.",capture.output(sessionInfo())),file.path(out,"sessionInfo.txt"))
write_json(list(status="post-data exploratory sensitivity; pending author review",
  input_sha256=digest(file=input,algo="sha256"),input_rows=nrow(runs),models=models,
  endpoint_priors=endpoint_priors,tau_scales=scales,sigma_scales=scales,
  primary_chains=4L,primary_warmup=2000L,retained_per_chain=2000L,
  retry="one longer-warmup run (4000 warmup, 2000 retained) only if primary diagnostics fail",
  seed_base=2026110608L),file.path(out,"run_manifest.json"),auto_unbox=TRUE,pretty=TRUE,digits=16)
options(mc.cores=4L); rstan_options(auto_write=FALSE)
RNGkind("Mersenne-Twister","Inversion","Rejection")
mod <- stan_model(file=file.path(here,"zero_one_logistic_normal.stan"),model_name="zero_one_logit_sensitivity")
diag_rows <- list(); kfit <- 0L
gate <- function(fit) {
  da <- posterior::as_draws_array(fit)
  vv <- posterior::variables(da); da <- da[,,vv!="lp__",drop=FALSE]
  sm <- posterior::summarise_draws(da)
  sp <- rstan::get_sampler_params(fit,inc_warmup=FALSE)
  data.frame(max_rhat=max(sm$rhat,na.rm=TRUE),min_bulk_ess=min(sm$ess_bulk,na.rm=TRUE),
    divergences=sum(vapply(sp,function(x)sum(x[,"divergent__"]),numeric(1))),
    tree_depth_hits=sum(vapply(sp,function(x)sum(x[,"treedepth__"]>=15L),numeric(1))),
    min_ebfmi=min(vapply(sp,function(x)mean(diff(x[,"energy__"])^2)/var(x[,"energy__"]),numeric(1))))
}
for (mi in seq_along(models)) {
  m <- models[mi]; dm <- runs[runs$model==m,]; cells <- sort(unique(dm$cell))
  if (length(cells)!=10L) stop("Expected 10 cells for ",m)
  count0 <- count1 <- nint <- numeric(length(cells)); ybar <- sse <- numeric(length(cells))
  for (j in seq_along(cells)) {
    y <- dm$value[dm$cell==cells[j]]
    count0[j] <- sum(y==0); count1[j] <- sum(y==1)
    yl <- qlogis(y[y>0 & y<1]); nint[j] <- length(yl)
    if (nint[j]<2L) stop("Insufficient interior observations: ",m," ",cells[j])
    ybar[j] <- mean(yl); sse[j] <- sum((yl-ybar[j])^2)
  }
  for (ep in names(endpoint_priors)) for (st in scales) for (ss in scales) {
    kfit <- kfit+1L
    tag <- paste0(sprintf("%02d",mi),"_",ep,"_tau",st,"_sigma",ss)
    dest <- file.path(out,tag); dir.create(dest)
    data <- list(C=length(cells),n_interior=nint,mean_logit=ybar,sse_logit=sse,tau_scale=st,sigma_scale=ss)
    base_seed <- 2026110608L + mi*1000L + match(ep,names(endpoint_priors))*100L + match(st,scales)*10L + match(ss,scales)
    fit <- sampling(mod,data=data,chains=4L,iter=4000L,warmup=2000L,seed=base_seed,
      cores=4L,refresh=500L,control=list(adapt_delta=.99,max_treedepth=15L,metric="dense_e"))
    gd <- gate(fit); attempt <- 1L
    clean <- with(gd,max_rhat<1.01 && min_bulk_ess>400 && divergences==0 && tree_depth_hits==0 && min_ebfmi>=.2)
    saveRDS(list(fit=fit,cells=cells,endpoint_counts=data.frame(cell=cells,zero=count0,interior=nint,one=count1)),file.path(dest,"attempt1_fit.rds"),compress="xz")
    if (!clean) {
      fit2 <- sampling(mod,data=data,chains=4L,iter=6000L,warmup=4000L,seed=base_seed+1L,
        cores=4L,refresh=500L,control=list(adapt_delta=.99,max_treedepth=15L,metric="dense_e"))
      gd2 <- gate(fit2)
      saveRDS(list(fit=fit2,cells=cells,endpoint_counts=data.frame(cell=cells,zero=count0,interior=nint,one=count1)),file.path(dest,"attempt2_fit.rds"),compress="xz")
      fit <- fit2; gd <- gd2; attempt <- 2L
      clean <- with(gd,max_rhat<1.01 && min_bulk_ess>400 && divergences==0 && tree_depth_hits==0 && min_ebfmi>=.2)
    }
    saveRDS(fit,file.path(dest,"selected_fit.rds"),compress="xz")
    diag_rows[[kfit]] <- cbind(data.frame(model=m,endpoint_prior=ep,tau_scale=st,sigma_scale=ss,
      seed=base_seed+attempt-1L,attempts=attempt,selected_clean=clean),gd)
    write.csv(do.call(rbind,diag_rows),file.path(out,"diagnostics.csv"),row.names=FALSE)
    write_json(list(model=m,endpoint_prior=ep,endpoint_alpha=endpoint_priors[[ep]],tau_scale=st,sigma_scale=ss,
      seed=base_seed+attempt-1L,attempts=attempt,selected_clean=clean,diagnostics=as.list(gd)),
      file.path(dest,"metadata.json"),auto_unbox=TRUE,pretty=TRUE,digits=16)
    cat(kfit,"/72",tag,"gate",clean,"Rhat",gd$max_rhat,"bulk",gd$min_bulk_ess,"div",gd$divergences,"\n");flush.console()
  }
}
cat("Completed 72 prior-grid fits. Review diagnostics before interpreting posterior summaries.\n")
