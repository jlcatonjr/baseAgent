# LLM-generated post-data posterior summaries; pending author review.
suppressPackageStartupMessages({library(rstan);library(posterior);library(jsonlite);library(statmod);library(digest)})
argv<-commandArgs(FALSE)
here<-dirname(normalizePath(sub("^--file=","",argv[grepl("^--file=",argv)]),mustWork=TRUE))
out<-file.path(here,"fresh-results")
if(!dir.exists(out)||!file.exists(file.path(out,"diagnostics.csv"))) stop("No completed sensitivity runs.")
manifest<-fromJSON(file.path(out,"run_manifest.json"),simplifyVector=FALSE)
datafile<-Sys.getenv("BAYESIAN_SENSITIVITY_INPUT",unset="")
if(!nzchar(datafile)){
  candidates<-c(file.path(here,"inputs","selected_runs.csv"),file.path(dirname(here),"bayesian-normal-reproduction-2026-11-06","inputs","selected_runs.csv"))
  available<-candidates[file.exists(candidates)]
  if(!length(available)) stop("Prepare inputs/selected_runs.csv or set BAYESIAN_SENSITIVITY_INPUT.")
  datafile<-available[[1L]]
}
if(digest(file=datafile,algo="sha256")!=manifest$input_sha256) stop("Input hash differs from fitted manifest.")
runs<-read.csv(datafile,stringsAsFactors=FALSE); runs<-runs[runs$outcome=="eff",]
diag<-read.csv(file.path(out,"diagnostics.csv"),stringsAsFactors=FALSE)
if(nrow(diag)!=72L) stop("Expected 72 diagnostics rows.")
if(any(!diag$selected_clean)) warning("Some fits failed sampler gates; excluding them from summaries.")
gh<-statmod::gauss.quad.prob(24L,dist="normal")
alphas<-list(D05_weak=c(.5,9,.5),D05_tighter=c(1,18,1))
cellrows<-list(); contrastrows<-list(); drawsout<-list(); ic<-0L; ix<-0L
summ<-function(x) c(mean=mean(x),median=median(x),q025=unname(quantile(x,.025)),q975=unname(quantile(x,.975)))
eventmcse<-function(xmat,ind){a<-array(as.numeric(ind),dim=c(dim(xmat),1L),dimnames=list(NULL,NULL,"event")); da<-posterior::as_draws_array(a); c(p=mean(ind),mcse=as.numeric(posterior::mcse_mean(da)))}
mods<-unique(diag$model)
for(ii in seq_len(nrow(diag))){
  d<-diag[ii,]; if(!d$selected_clean) next
  tag<-paste0(sprintf("%02d",match(d$model,mods)),"_",d$endpoint_prior,"_tau",d$tau_scale,"_sigma",d$sigma_scale)
  folder<-file.path(out,tag); if(!file.exists(file.path(folder,"selected_fit.rds"))) stop("Missing fit: ",tag)
  fit<-readRDS(file.path(folder,"selected_fit.rds")); end<-readRDS(file.path(folder,paste0("attempt",d$attempts,"_fit.rds")))
  cells<-end$cells; ec<-end$endpoint_counts; da<-rstan::extract(fit,permuted=FALSE,inc_warmup=FALSE)
  dm<-dim(da); if(length(dm)!=3L) stop("Unexpected RStan array.")
  it<-dm[1]; ch<-dm[2]; set.seed(as.integer(d$seed)+100000L); alpha<-alphas[[d$endpoint_prior]]
  mat<-array(NA_real_,dim=c(it,ch,length(cells)),dimnames=list(NULL,NULL,cells))
  for(j in seq_along(cells)){
    eta<-matrix(da[,,paste0("eta[",j,"]")],it,ch); sig<-matrix(da[,,paste0("sigma[",j,"]")],it,ch)
    n0<-ec$zero[j]; ni<-ec$interior[j]; n1<-ec$one[j]
    g0<-matrix(rgamma(it*ch,n0+alpha[1]),it,ch); gi<-matrix(rgamma(it*ch,ni+alpha[2]),it,ch); g1<-matrix(rgamma(it*ch,n1+alpha[3]),it,ch)
    total<-g0+gi+g1; p0<-g0/total; pi<-gi/total; p1<-g1/total
    ei<-matrix(0,it,ch)
    for(k in seq_along(gh$nodes)) ei<-ei+gh$weights[k]*plogis(eta+sig*gh$nodes[k])
    mat[,,j]<-p1+pi*ei; ss<-summ(as.numeric(mat[,,j])); ix<-ix+1L
    cellrows[[ix]]<-data.frame(model=d$model,cell=cells[j],endpoint_prior=d$endpoint_prior,tau_scale=d$tau_scale,sigma_scale=d$sigma_scale,n0=n0,n_interior=ni,n1=n1,posterior_mean=ss["mean"],posterior_median=ss["median"],q025=ss["q025"],q975=ss["q975"])
  }
  getcell<-function(nm) mat[,,match(nm,cells)]
  ctr<-list(C1=getcell("LLM:LS-B")-getcell("symmetric:ZI-C"),C3=getcell("LLM:LT-B")-getcell("steep:ZI-C"),C7=getcell("LLM:LS-B")-getcell("LLM:LS-A"))
  for(nm in names(ctr)){
    cm<-ctr[[nm]]; s<-summ(as.numeric(cm)); lo<-eventmcse(cm,cm < -0.02); eq<-eventmcse(cm,abs(cm)<.02); hi<-eventmcse(cm,cm > 0.02); ic<-ic+1L
    contrastrows[[ic]]<-data.frame(model=d$model,contrast=nm,endpoint_prior=d$endpoint_prior,tau_scale=d$tau_scale,sigma_scale=d$sigma_scale,mean=s["mean"],median=s["median"],q025=s["q025"],q975=s["q975"],p_below_minus_002=lo["p"],mcse_below=lo["mcse"],p_abs_below_002=eq["p"],mcse_equiv=eq["mcse"],p_above_plus_002=hi["p"],mcse_above=hi["mcse"])
  }
  drawsout[[tag]]<-list(cells=cells,cell_means=mat,contrasts=ctr)
}
cell<-do.call(rbind,cellrows); ctr<-do.call(rbind,contrastrows)
write.csv(cell,file.path(out,"cell_efficiency_summaries.csv"),row.names=FALSE)
write.csv(ctr,file.path(out,"contrast_summaries.csv"),row.names=FALSE)
saveRDS(drawsout,file.path(out,"derived_posterior_draws.rds"),compress="xz")
rr<-list(); ir<-0L
for(m in unique(ctr$model)) for(nm in unique(ctr$contrast)){
  z<-ctr[ctr$model==m&ctr$contrast==nm,]; ir<-ir+1L
  rr[[ir]]<-data.frame(model=m,contrast=nm,fit_settings=nrow(z),mean_min=min(z$mean),mean_max=max(z$mean),q025_min=min(z$q025),q025_max=max(z$q025),q975_min=min(z$q975),q975_max=max(z$q975),equivalence_probability_min=min(z$p_abs_below_002),equivalence_probability_max=max(z$p_abs_below_002),p_below_minus_002_min=min(z$p_below_minus_002),p_below_minus_002_max=max(z$p_below_minus_002),p_above_plus_002_min=min(z$p_above_plus_002),p_above_plus_002_max=max(z$p_above_plus_002))
}
write.csv(do.call(rbind,rr),file.path(out,"prior_sensitivity_ranges.csv"),row.names=FALSE)
cat("Summarized",nrow(cell),"cell means and",nrow(ctr),"contrasts from",length(drawsout),"clean fits.\n")
