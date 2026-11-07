# Purpose: retained Bayesian replication utility (centered_refinement.R).
# Lifecycle: UTILITY
# Created: 2026-11-06
# LLM-generated post-data computational refinement; pending author review.
# Exactly six persistent geometry jobs, ONE centered attempt3 each. No fourth
# attempt, target/prior change, outcome-based selection, or chain concatenation.
# Do not execute without separate security clearance and technical review.
suppressPackageStartupMessages({library(rstan);library(posterior);library(jsonlite);library(digest)})
argv<-commandArgs(FALSE)
here<-dirname(normalizePath(sub("^--file=","",argv[grepl("^--file=",argv)]),mustWork=TRUE))
out<-file.path(here,"fresh-results-centered-refinement")
if(file.exists(out)||isTRUE(nzchar(Sys.readlink(out),keepNA=TRUE)))stop("Refuse existing/symlink centered output directory.")
sha256<-function(path)digest::digest(file=path,algo="sha256",serialize=FALSE)
input_file<-file.path(here,"inputs","selected_runs.csv")
input_manifest<-read_json(file.path(here,"inputs","input_manifest.json"),simplifyVector=TRUE)
stopifnot(sha256(input_file)==input_manifest$selected_runs_sha256)
runs<-read.csv(input_file,stringsAsFactors=FALSE)
previous_selection_file<-file.path(here,"fresh-results-geometry-retry","selection.csv")
previous_selection<-read.csv(previous_selection_file,stringsAsFactors=FALSE)
stopifnot(nrow(previous_selection)==16L)
selected_jobs<-previous_selection[previous_selection$selection=="none_geometry_clean",]
key_of<-function(d)paste(d$model,d$outcome,d$prior,sep="/")
expected_keys<-c("gpt-4o-mini/eff/A","gpt-4o-mini/eff/B","gpt-4o-mini/abs_err/A",
                 "gemma-4-31b-it-deepinfra/eff/B","jev-1.13/eff/A","jev-1.13/abs_err/A")
stopifnot(nrow(selected_jobs)==6L,setequal(key_of(selected_jobs),expected_keys))
clean<-function(x){
  isTRUE(x$registered_parameter_gate_pass)&&is.finite(x$max_rhat)&&x$max_rhat<1.01&&
    is.finite(x$min_bulk_ess)&&x$min_bulk_ess>400&&x$divergences==0&&x$tree_depth_hits==0&&
    length(x$ebfmi)==4L&&all(is.finite(x$ebfmi))&&all(x$ebfmi>=.2)
}
priors<-function(outcome,prior){
  if(outcome=="eff")list(nu0=.90,kappa=.15,tau_scale=if(prior=="A").50 else .05,sigma_scale=.10) else
    list(nu0=5,kappa=6,tau_scale=if(prior=="A")5 else 3,sigma_scale=4)
}
jobs<-list();previous_metadata<-list();source_hashes<-list()
for(i in seq_len(nrow(selected_jobs))){
  row<-selected_jobs[i,];key<-key_of(row)
  first_folder<-file.path(here,"fresh-results-v2",row$model,paste(row$outcome,row$prior,sep="_"))
  second_folder<-file.path(here,"fresh-results-geometry-retry",row$model,paste(row$outcome,row$prior,sep="_"))
  first_path<-file.path(first_folder,"attempt1_metadata.json")
  second_path<-file.path(second_folder,"attempt2_metadata.json")
  stopifnot(file.exists(first_path),file.exists(second_path),
            file.exists(file.path(first_folder,"attempt1_draws.rds")),
            file.exists(file.path(second_folder,"attempt2_draws.rds")))
  first<-read_json(first_path,simplifyVector=TRUE);second<-read_json(second_path,simplifyVector=TRUE)
  stopifnot(first$model==row$model,second$model==row$model,first$outcome==row$outcome,
            second$outcome==row$outcome,first$prior==row$prior,second$prior==row$prior,
            second$attempt==2L,!clean(first),!clean(second),
            isTRUE(all.equal(priors(row$outcome,row$prior),second$prior_parameters,check.attributes=FALSE)))
  for(folder in c(first_folder,second_folder)){
    if(file.exists(file.path(folder,"attempt3_metadata.json")))stop("An attempt3 already exists for ",key)
  }
  jobs[[key]]<-list(model=row$model,outcome=row$outcome,prior=row$prior,attempt=3L,
                    seed=as.integer(first$seed)+2L,chains=4L,warmup=4000L,retained_per_chain=2000L,
                    metric="dense_e",adapt_delta=.99,max_treedepth=15L,parameterization="centered_mu",
                    previous_divergences=c(first$divergences,second$divergences))
  previous_metadata[[key]]<-list(first=first,second=second)
  source_hashes[[key]]<-list(attempt1_metadata_sha256=sha256(first_path),
                            attempt1_draws_sha256=sha256(file.path(first_folder,"attempt1_draws.rds")),
                            attempt2_metadata_sha256=sha256(second_path),
                            attempt2_draws_sha256=sha256(file.path(second_folder,"attempt2_draws.rds")))
}
dir.create(out)
# Freeze the complete numerical refinement specification before checks/compilation/fitting.
write_json(list(status="LLM-generated exact-target centered refinement, pending author review",
                jobs=jobs,source_hashes=source_hashes,input_sha256=sha256(input_file),
                previous_selection_sha256=sha256(previous_selection_file),
                centered_model_sha256=sha256(file.path(here,"grouped_normal_centered.stan")),
                noncentered_model_sha256=sha256(file.path(here,"grouped_normal.stan")),
                script_sha256=sha256(file.path(here,"centered_refinement.R")),
                selection_rule="One centered attempt3 per exactly six persistent jobs. Select only a complete chain set with Rhat<1.01, bulkESS>400, zero divergences/depth hits, all chain E-BFMI>=.2. If none clean, retain all attempts and make no sampling-qualified inference. No fourth attempt; no concatenation or posterior-outcome selection.",
                target_relation="centered log density + C*log(tau) equals noncentered log density at mu=nu+tau*z; no manual Jacobian or extra z prior appears in centered Stan target.",
                scope="Post-data computational reparameterization, not an amended statistical likelihood, prior, or original rejection criterion."),
           file.path(out,"refinement_plan.json"),auto_unbox=TRUE,pretty=TRUE,digits=16)
writeLines(c("LLM-generated exact-target centered refinement; pending author review.",capture.output(sessionInfo())),
           file.path(out,"sessionInfo.txt"))

# Fixed-parameter target checks include hierarchy priors and grouped likelihood.
# Half-Normal constants cancel between targets; both densities below use the same
# positive tau and sigma. The only coordinate Jacobian is tau^C.
check_rows<-list()
for(key in names(jobs)){
  job<-jobs[[key]];p<-priors(job$outcome,job$prior)
  d<-runs[runs$model==job$model & runs$outcome==job$outcome,]
  cells<-sort(unique(d$cell));ys<-lapply(cells,function(c)d$value[d$cell==c])
  ns<-vapply(ys,length,integer(1));ym<-vapply(ys,mean,numeric(1));sse<-vapply(ys,function(y)sum((y-mean(y))^2),numeric(1))
  C<-length(cells);sig<-sqrt(sse/ns)+p$sigma_scale*.1
  stopifnot(C==if(job$outcome=="eff")10L else 6L,all(sse>1e-14))
  for(tau in c(1e-6,1e-4,.001,.01,.05,.5,3,10))for(nu_offset in c(-.5,0,.75)){
    nu<-p$nu0+nu_offset*p$kappa;z<-seq(-1.5,1.5,length.out=C);mu<-nu+tau*z
    common_prior<-dnorm(nu,p$nu0,p$kappa,log=TRUE)+dnorm(tau,0,p$tau_scale,log=TRUE)+sum(dnorm(sig,0,p$sigma_scale,log=TRUE))
    likelihood<-sum(-ns*log(sig)-(sse+ns*(ym-mu)^2)/(2*sig^2))
    lp_noncentered<-common_prior+sum(dnorm(z,0,1,log=TRUE))+likelihood
    lp_centered<-common_prior+sum(dnorm(mu,nu,tau,log=TRUE))+likelihood
    prior_error<-abs(sum(dnorm(mu,nu,tau,log=TRUE))+C*log(tau)-sum(dnorm(z,0,1,log=TRUE)))
    full_error<-abs(lp_centered+C*log(tau)-lp_noncentered)
    stopifnot(prior_error<1e-6,full_error<1e-8*max(1,abs(lp_noncentered)))
    check_rows[[length(check_rows)+1L]]<-data.frame(model=job$model,outcome=job$outcome,prior=job$prior,
             tau=tau,nu_offset=nu_offset,prior_jacobian_error=prior_error,full_target_error=full_error)
  }
}
write.csv(do.call(rbind,check_rows),file.path(out,"fixed_parameter_target_checks.csv"),row.names=FALSE)
cat("Centered/noncentered fixed-parameter checks PASS:",length(check_rows),"states.\n")
options(mc.cores=4L);rstan_options(auto_write=FALSE)
RNGkind("Mersenne-Twister","Inversion","Rejection")
model<-stan_model(file=file.path(here,"grouped_normal_centered.stan"),model_name="exact_target_centered_refinement")
metadata3<-list();diagnostic_rows<-list()
for(key in names(jobs)){
  job<-jobs[[key]];m<-job$model;outcome<-job$outcome;prior<-job$prior
  destination<-file.path(out,m,paste(outcome,prior,sep="_"))
  if(file.exists(destination)||isTRUE(nzchar(Sys.readlink(destination),keepNA=TRUE)))stop("Refuse overwrite/symlink")
  dir.create(destination,recursive=TRUE)
  d<-runs[runs$model==m & runs$outcome==outcome,]
  cells<-sort(unique(d$cell));ys<-lapply(cells,function(c)d$value[d$cell==c])
  ns<-vapply(ys,length,integer(1));ym<-vapply(ys,mean,numeric(1));sse<-vapply(ys,function(y)sum((y-mean(y))^2),numeric(1))
  p<-priors(outcome,prior)
  data<-c(list(C=length(cells),n=as.numeric(ns),ybar=ym,sse=sse),p)
  write.csv(data.frame(cell=cells,n=ns,mean=ym,sse=sse),file.path(destination,"cell_summaries.csv"),row.names=FALSE)
  cat("Centered exact-target refinement",key,"attempt3 seed",job$seed,"\n");flush.console()
  fit<-sampling(model,data=data,chains=4L,iter=6000L,warmup=4000L,seed=job$seed,cores=4L,refresh=500L,
                control=list(adapt_delta=.99,max_treedepth=15L,metric="dense_e"))
  draws<-rstan::extract(fit,permuted=FALSE,inc_warmup=FALSE);params<-dimnames(draws)[[3L]]
  diagnostic<-posterior::summarise_draws(posterior::as_draws_array(draws[,,params!="lp__",drop=FALSE]))
  sampler<-get_sampler_params(fit,inc_warmup=FALSE)
  rhat<-max(diagnostic$rhat);bulk<-min(diagnostic$ess_bulk)
  div<-sum(vapply(sampler,function(x)sum(x[,"divergent__"]),numeric(1)))
  depth<-sum(vapply(sampler,function(x)sum(x[,"treedepth__"]>=15L),numeric(1)))
  ebfmi<-vapply(sampler,function(x)mean(diff(x[,"energy__"])^2)/var(x[,"energy__"]),numeric(1))
  pass<-is.finite(rhat)&&is.finite(bulk)&&rhat<1.01&&bulk>400
  meta<-list(status="fresh exact-target centered refinement; LLM-generated pending author review",
             interface="RStan",model=m,outcome=outcome,prior=prior,prior_parameters=p,attempt=3L,seed=job$seed,
             chains=4L,warmup=4000L,retained_per_chain=2000L,metric="dense_e",adapt_delta=.99,max_treedepth=15L,
             parameterization="centered_mu; z derived",max_rhat=rhat,min_bulk_ess=bulk,
             divergences=div,tree_depth_hits=depth,ebfmi=ebfmi,registered_parameter_gate_pass=pass,
             note="Post-data numerical reparameterization only; same mu-space posterior target/priors; no fourth attempt.")
  meta$geometry_clean<-clean(meta)
  saveRDS(list(draws=draws,sampler=sampler,cells=cells,diagnostics=as.data.frame(diagnostic)),file.path(destination,"attempt3_draws.rds"))
  write_json(meta,file.path(destination,"attempt3_metadata.json"),auto_unbox=TRUE,pretty=TRUE,digits=16)
  if(clean(meta)){
    flatten<-function(parameter)as.numeric(draws[,,parameter])
    mu<-sapply(seq_along(cells),function(j)flatten(paste0("mu[",j,"]")))
    sigma<-sapply(seq_along(cells),function(j)flatten(paste0("sigma[",j,"]")))
    colnames(mu)<-colnames(sigma)<-cells
    saveRDS(list(mu=mu,sigma=sigma,cells=cells,selected_attempt=3L),file.path(destination,"selected_mu_sigma.rds"))
  }
  metadata3[[key]]<-meta
  diagnostic_rows[[length(diagnostic_rows)+1L]]<-data.frame(model=m,outcome=outcome,prior=prior,attempt=3L,
          max_rhat=rhat,min_bulk_ess=bulk,divergences=div,tree_depth_hits=depth,min_ebfmi=min(ebfmi),sampling_gate_pass=clean(meta))
  write.csv(do.call(rbind,diagnostic_rows),file.path(out,"diagnostics-attempt3.csv"),row.names=FALSE)
}
selection<-lapply(names(jobs),function(key){
  old<-previous_metadata[[key]];new<-metadata3[[key]]
  chosen<-if(clean(new))"centered_attempt3" else "none_geometry_clean"
  data.frame(model=new$model,outcome=new$outcome,prior=new$prior,
             attempt1_divergences=old$first$divergences,attempt2_divergences=old$second$divergences,
             attempt3_divergences=new$divergences,attempt3_tree_depth_hits=new$tree_depth_hits,
             attempt3_min_ebfmi=min(new$ebfmi),attempt3_max_rhat=new$max_rhat,attempt3_min_bulk_ess=new$min_bulk_ess,
             selection=chosen,sampling_gate_pass=clean(new))
})
write.csv(do.call(rbind,selection),file.path(out,"selection.csv"),row.names=FALSE)
cat("Centered exact-target refinement complete. No fourth attempt; retain failed attempts without sampling-qualified inference.\n")
