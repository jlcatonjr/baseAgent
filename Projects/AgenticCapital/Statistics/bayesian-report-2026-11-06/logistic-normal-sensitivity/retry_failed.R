# LLM-generated bounded diagnostic-only retry; pending author review.
# Target/data/priors unchanged. Uses only a frozen list of failed grid settings.
suppressPackageStartupMessages({library(rstan);library(posterior);library(jsonlite);library(digest)})
argv<-commandArgs(FALSE)
here<-dirname(normalizePath(sub("^--file=","",argv[grepl("^--file=",argv)]),mustWork=TRUE))
out<-file.path(here,"fresh-results")
diagfile<-file.path(out,"diagnostics.csv"); freeze<-file.path(here,"retry3_manifest.csv")
if(!file.exists(diagfile)||!file.exists(freeze)) stop("Missing prior diagnostics or frozen retry manifest.")
manifest<-read.csv(freeze,stringsAsFactors=FALSE)
expected_hash<-readLines(file.path(here,"retry3_manifest.sha256"),warn=FALSE)[1]
if(nrow(manifest)!=19L||digest(file=freeze,algo="sha256")!=expected_hash) stop("Frozen retry manifest hash/count mismatch.")
diag<-read.csv(diagfile,stringsAsFactors=FALSE)
if(nrow(diag)!=72L||!identical(which(!diag$selected_clean),as.integer(manifest$diagnostics_row))) stop("Retry failure set differs from the frozen manifest.")
input<-Sys.getenv("BAYESIAN_SENSITIVITY_INPUT",unset="")
if(!nzchar(input)){
  candidates<-c(file.path(here,"inputs","selected_runs.csv"),file.path(dirname(here),"bayesian-normal-reproduction-2026-11-06","inputs","selected_runs.csv"))
  available<-candidates[file.exists(candidates)]
  if(!length(available)) stop("Prepare inputs/selected_runs.csv or set BAYESIAN_SENSITIVITY_INPUT.")
  input<-available[[1L]]
}
run_manifest<-fromJSON(file.path(out,"run_manifest.json"),simplifyVector=FALSE)
if(digest(file=input,algo="sha256")!=run_manifest$input_sha256) stop("Selected-run input hash differs from fit manifest.")
runs<-read.csv(input,stringsAsFactors=FALSE); runs<-runs[runs$outcome=="eff",]
mod<-rstan::stan_model(file=file.path(here,"zero_one_logistic_normal.stan"),model_name="zero_one_logit_retry")
options(mc.cores=4L); rstan_options(auto_write=FALSE)
gate<-function(fit){
  da<-posterior::as_draws_array(fit); v<-posterior::variables(da); da<-da[,,v!="lp__",drop=FALSE]
  sm<-posterior::summarise_draws(da); sp<-rstan::get_sampler_params(fit,inc_warmup=FALSE)
  data.frame(max_rhat=max(sm$rhat,na.rm=TRUE),min_bulk_ess=min(sm$ess_bulk,na.rm=TRUE),
    divergences=sum(vapply(sp,function(x)sum(x[,"divergent__"]),numeric(1))),
    tree_depth_hits=sum(vapply(sp,function(x)sum(x[,"treedepth__"]>=17L),numeric(1))),
    min_ebfmi=min(vapply(sp,function(x)mean(diff(x[,"energy__"])^2)/var(x[,"energy__"]),numeric(1))))
}
for(i in seq_len(nrow(manifest))){
  f<-manifest[i,]; row<-f$diagnostics_row; old<-diag[row,]
  if(old$model!=f$model||old$endpoint_prior!=f$endpoint_prior||old$tau_scale!=f$tau_scale||old$sigma_scale!=f$sigma_scale) stop("Frozen retry key mismatch at row ",row)
  dm<-runs[runs$model==f$model,]; cells<-sort(unique(dm$cell)); nint<-ybar<-sse<-numeric(length(cells)); n0<-n1<-numeric(length(cells))
  for(j in seq_along(cells)){
    y<-dm$value[dm$cell==cells[j]]; n0[j]<-sum(y==0); n1[j]<-sum(y==1)
    z<-qlogis(y[y>0&y<1]); nint[j]<-length(z); ybar[j]<-mean(z); sse[j]<-sum((z-ybar[j])^2)
  }
  dat<-list(C=length(cells),n_interior=nint,mean_logit=ybar,sse_logit=sse,tau_scale=f$tau_scale,sigma_scale=f$sigma_scale)
  seed<-as.integer(f$retry_seed)
  fit<-rstan::sampling(mod,data=dat,chains=4L,iter=8000L,warmup=6000L,seed=seed,cores=4L,refresh=500L,
    control=list(adapt_delta=.999,max_treedepth=17L,metric="dense_e"))
  gd<-gate(fit); clean<-with(gd,max_rhat<1.01&&min_bulk_ess>400&&divergences==0&&tree_depth_hits==0&&min_ebfmi>=.2)
  folder<-file.path(out,f$fit_tag)
  saveRDS(list(fit=fit,cells=cells,endpoint_counts=data.frame(cell=cells,zero=n0,interior=nint,one=n1)),file.path(folder,"attempt3_fit.rds"),compress="xz")
  diag$attempts[row]<-3L; diag$selected_clean[row]<-clean; diag$seed[row]<-seed
  for(nm in names(gd)) diag[[nm]][row]<-gd[[nm]][1]
  if(clean) saveRDS(fit,file.path(folder,"selected_fit.rds"),compress="xz")
  write_json(list(model=f$model,endpoint_prior=f$endpoint_prior,tau_scale=f$tau_scale,sigma_scale=f$sigma_scale,
    attempt=3L,seed=seed,adapt_delta=.999,max_treedepth=17L,warmup=6000L,retained=2000L,
    selected_clean=clean,diagnostics=as.list(gd)),file.path(folder,"attempt3_metadata.json"),auto_unbox=TRUE,pretty=TRUE,digits=16)
  write.csv(diag,diagfile,row.names=FALSE)
  cat(i,"/19",f$fit_tag,"clean",clean,"Rhat",gd$max_rhat,"bulk",gd$min_bulk_ess,"div",gd$divergences,"\n");flush.console()
}
writeLines(capture.output(sessionInfo()),file.path(out,"sessionInfo-targeted-retry.txt"))
cat("Completed the frozen targeted retry set; no further retries are authorized.\n")
