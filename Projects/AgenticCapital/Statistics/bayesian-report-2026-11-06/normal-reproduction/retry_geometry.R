# Purpose: retained Bayesian replication utility (retry_geometry.R).
# Lifecycle: UTILITY
# Created: 2026-11-06
# LLM-generated computational refinement; pending author review.
# Run only AFTER run.R has completed all sixteen original fits. Never source run.R.
# Same unweighted target/data/priors, four chains, .99 dense metric, depth 15;
# one extra attempt at 4,000 warmup + 2,000 retained draws per chain, at most
# two complete attempts per fit. No outcome-based selection and no concatenation.
suppressPackageStartupMessages({library(rstan); library(posterior); library(jsonlite); library(digest)})
argv <- commandArgs(FALSE)
here <- dirname(normalizePath(sub("^--file=", "", argv[grepl("^--file=", argv)]), mustWork=TRUE))
source_dir <- file.path(here,"fresh-results-v2")
out <- file.path(here,"fresh-results-geometry-retry")
if (file.exists(out) || isTRUE(nzchar(Sys.readlink(out),keepNA=TRUE))) stop("Refuse existing/symlink retry output directory.")
input_file <- file.path(here,"inputs","selected_runs.csv")
input_manifest <- read_json(file.path(here,"inputs","input_manifest.json"),simplifyVector=TRUE)
sha256 <- function(path) digest::digest(file=path,algo="sha256",serialize=FALSE)
stopifnot(sha256(input_file)==input_manifest$selected_runs_sha256)
runs <- read.csv(input_file,stringsAsFactors=FALSE)
models <- c("gpt-4o-mini","gemma-4-31b-it-deepinfra","gemini-3.1-flash-lite","jev-1.13")
clean <- function(x) {
  isTRUE(x$registered_parameter_gate_pass) && is.finite(x$max_rhat) && x$max_rhat<1.01 &&
    is.finite(x$min_bulk_ess) && x$min_bulk_ess>400 &&
    x$divergences==0 && x$tree_depth_hits==0 &&
    length(x$ebfmi)==4L && all(is.finite(x$ebfmi)) && all(x$ebfmi>=.2)
}
geometry_flag <- function(x) {
  x$divergences>0 || x$tree_depth_hits>0 || length(x$ebfmi)!=4L ||
    any(!is.finite(x$ebfmi)) || any(x$ebfmi<.2)
}
originals <- list(); jobs <- list(); source_files <- list()
for(m in models) for(outcome in c("eff","abs_err")) for(prior in c("A","B")) {
  key <- paste(m,outcome,prior,sep="/")
  folder <- file.path(source_dir,m,paste(outcome,prior,sep="_"))
  path <- file.path(folder,"attempt1_metadata.json")
  if(!file.exists(path) || !file.exists(file.path(folder,"attempt1_draws.rds"))) stop("Original run incomplete: ",key)
  metadata <- read_json(path,simplifyVector=TRUE)
  stopifnot(metadata$model==m,metadata$outcome==outcome,metadata$prior==prior,
            metadata$chains==4L,metadata$warmup==2000L,metadata$retained_per_chain==2000L,
            metadata$adapt_delta==.99,metadata$max_treedepth==15L,metadata$metric=="dense_e")
  originals[[key]] <- metadata
  source_files[[key]] <- list(metadata_file=file.path("fresh-results-v2",m,paste(outcome,prior,sep="_"),"attempt1_metadata.json"),
                             metadata_sha256=sha256(path),
                             draws_sha256=sha256(file.path(folder,"attempt1_draws.rds")))
  if(geometry_flag(metadata)) {
    if(file.exists(file.path(folder,"attempt2_metadata.json"))) {
      stop("Fit already has its second attempt; additional geometry attempt forbidden: ",key)
    }
    jobs[[key]] <- list(model=m,outcome=outcome,prior=prior,source_attempt=1L,retry_attempt=2L,
                       seed=as.integer(metadata$seed)+1L,chains=4L,warmup=4000L,retained_per_chain=2000L,
                       metric="dense_e",adapt_delta=.99,max_treedepth=15L,
                       initial_divergences=metadata$divergences,initial_tree_depth_hits=metadata$tree_depth_hits,
                       initial_ebfmi=metadata$ebfmi)
  }
}
stopifnot(length(originals)==16L, length(jobs)==8L)
dir.create(out)
# This immutable plan is written before compilation or ANY retry sampling.
write_json(list(status="LLM-generated post-data computational refinement; pending author review",
                original_fits=16L,retry_jobs=jobs,source_files=source_files,
                input_sha256=sha256(input_file),model_sha256=sha256(file.path(here,"grouped_normal.stan")),
                script_sha256=sha256(file.path(here,"retry_geometry.R")),
                trigger="Original attempt1 divergence >0 OR tree-depth hits >0 OR any chain E-BFMI <0.2 (nonfinite diagnostics also fail).",
                selection_rule="Prefer a complete four-chain fit meeting Rhat<1.01, bulkESS>400, zero divergences, zero depth hits, all E-BFMI>=0.2. Geometry-triggered jobs receive exactly one attempt2; original clean fits are retained. If neither attempt is clean, retain both but make no sampling-qualified inference; never average or concatenate attempts.",
                refinement_scope="Post-data computational refinement, not a newly attributed original preregistration rejection rule; unchanged posterior target and priors."),
           file.path(out,"retry_plan.json"),auto_unbox=TRUE,pretty=TRUE,digits=16)
writeLines(c("LLM-generated refinement; pending author review.",capture.output(sessionInfo())),file.path(out,"sessionInfo.txt"))
options(mc.cores=4L);rstan_options(auto_write=FALSE)
RNGkind("Mersenne-Twister","Inversion","Rejection")
# Re-check the exact grouped likelihood without touching the live runner.
groups <- split(runs$value,interaction(runs$model,runs$outcome,runs$cell,drop=TRUE))
for(y in groups) {
  n<-length(y);ym<-mean(y);sse<-sum((y-ym)^2)
  stopifnot(n>=2L,is.finite(sse),sse>1e-14)
  for(offset in c(-.7,0,.9)) for(scale in c(.5,1,2)) {
    sig<-sd(y)*scale;mu<-ym+offset*sd(y)
    direct<-sum(dnorm(y,mu,sig,log=TRUE))
    grouped<- -n*log(sig)-(sse+n*(ym-mu)^2)/(2*sig^2)-n*log(2*pi)/2
    stopifnot(abs(direct-grouped)<=1e-7*max(1,abs(direct)))
  }
}
model <- if(length(jobs)) stan_model(file=file.path(here,"grouped_normal.stan"),model_name="geometry_retry_grouped_normal") else NULL
retry_metadata <- list()
for(key in names(jobs)) {
  job<-jobs[[key]];m<-job$model;outcome<-job$outcome;prior<-job$prior
  destination<-file.path(out,m,paste(outcome,prior,sep="_"))
  if(file.exists(destination)||isTRUE(nzchar(Sys.readlink(destination),keepNA=TRUE))) stop("Refuse retry overwrite/symlink")
  dir.create(destination,recursive=TRUE)
  d<-runs[runs$model==m & runs$outcome==outcome,]
  cells<-sort(unique(d$cell));ys<-lapply(cells,function(c)d$value[d$cell==c])
  ns<-vapply(ys,length,integer(1));ym<-vapply(ys,mean,numeric(1));sse<-vapply(ys,function(y)sum((y-mean(y))^2),numeric(1))
  stopifnot(length(cells)==if(outcome=="eff")10L else 6L,all(ns>=2L),all(sse>1e-14))
  p<-if(outcome=="eff")list(nu0=.90,kappa=.15,tau_scale=if(prior=="A").50 else .05,sigma_scale=.10) else
    list(nu0=5,kappa=6,tau_scale=if(prior=="A")5 else 3,sigma_scale=4)
  stopifnot(isTRUE(all.equal(p,originals[[key]]$prior_parameters,check.attributes=FALSE)))
  data<-c(list(C=length(cells),n=as.numeric(ns),ybar=ym,sse=sse),p)
  write.csv(data.frame(cell=cells,n=ns,mean=ym,sse=sse),file.path(destination,"cell_summaries.csv"),row.names=FALSE)
  cat("Geometry retry",key,"attempt2 seed",job$seed,"\n");flush.console()
  fit<-sampling(model,data=data,chains=4L,iter=6000L,warmup=4000L,seed=job$seed,cores=4L,refresh=500L,
                control=list(adapt_delta=.99,max_treedepth=15L,metric="dense_e"))
  draws<-rstan::extract(fit,permuted=FALSE,inc_warmup=FALSE)
  params<-dimnames(draws)[[3L]]
  diagnostic<-posterior::summarise_draws(posterior::as_draws_array(draws[,,params!="lp__",drop=FALSE]))
  sampler<-get_sampler_params(fit,inc_warmup=FALSE)
  rhat<-max(diagnostic$rhat);bulk<-min(diagnostic$ess_bulk)
  div<-sum(vapply(sampler,function(x)sum(x[,"divergent__"]),numeric(1)))
  depth<-sum(vapply(sampler,function(x)sum(x[,"treedepth__"]>=15L),numeric(1)))
  ebfmi<-vapply(sampler,function(x)mean(diff(x[,"energy__"])^2)/var(x[,"energy__"]),numeric(1))
  pass<-is.finite(rhat)&&is.finite(bulk)&&rhat<1.01&&bulk>400
  meta<-list(status="fresh reproduction geometry retry; LLM-generated implementation pending author review",
             interface="RStan",model=m,outcome=outcome,prior=prior,prior_parameters=p,attempt=2L,seed=job$seed,
             chains=4L,warmup=4000L,retained_per_chain=2000L,metric="dense_e",adapt_delta=.99,max_treedepth=15L,
             max_rhat=rhat,min_bulk_ess=bulk,divergences=div,tree_depth_hits=depth,ebfmi=ebfmi,
             registered_parameter_gate_pass=pass,
             note="Post-data computational refinement; no change to posterior target or original-analysis rules.")
  meta$geometry_clean<-clean(meta)
  saveRDS(list(draws=draws,sampler=sampler,cells=cells,diagnostics=as.data.frame(diagnostic)),file.path(destination,"attempt2_draws.rds"))
  write_json(meta,file.path(destination,"attempt2_metadata.json"),auto_unbox=TRUE,pretty=TRUE,digits=16)
  if(clean(meta)) {
    flatten<-function(parameter)as.numeric(draws[,,parameter])
    mu<-sapply(seq_along(cells),function(j)flatten(paste0("mu[",j,"]")))
    sigma<-sapply(seq_along(cells),function(j)flatten(paste0("sigma[",j,"]")))
    colnames(mu)<-colnames(sigma)<-cells
    saveRDS(list(mu=mu,sigma=sigma,cells=cells,selected_attempt=2L),file.path(destination,"selected_mu_sigma.rds"))
  }
  retry_metadata[[key]]<-meta
}
selection<-lapply(names(originals),function(key) {
  old<-originals[[key]];new<-retry_metadata[[key]]
  chosen<-if(clean(old))"original_attempt1" else if(!is.null(new)&&clean(new))"retry_attempt2" else "none_geometry_clean"
  data.frame(model=old$model,outcome=old$outcome,prior=old$prior,
             original_parameter_gate=isTRUE(old$registered_parameter_gate_pass),original_geometry_clean=clean(old),
             original_divergences=old$divergences,original_tree_depth_hits=old$tree_depth_hits,
             original_min_ebfmi=min(old$ebfmi),retry_performed=!is.null(new),
             retry_parameter_gate=if(is.null(new))NA else isTRUE(new$registered_parameter_gate_pass),
             retry_geometry_clean=if(is.null(new))NA else clean(new),
             retry_divergences=if(is.null(new))NA else new$divergences,
             retry_tree_depth_hits=if(is.null(new))NA else new$tree_depth_hits,
             retry_min_ebfmi=if(is.null(new))NA else min(new$ebfmi),
             selection=chosen,sampling_gate_pass=chosen!="none_geometry_clean")
})
write.csv(do.call(rbind,selection),file.path(out,"selection.csv"),row.names=FALSE)
cat("Geometry refinement finished; inspect selection.csv. Unclean attempts remain retained, never combined.\n")
