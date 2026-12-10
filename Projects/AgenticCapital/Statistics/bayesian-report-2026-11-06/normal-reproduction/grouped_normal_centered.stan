// Purpose: retained Bayesian replication utility (grouped_normal_centered.stan).
// Lifecycle: UTILITY
// Created: 2026-11-06
// LLM-generated exact-target centered computational refinement; pending author review.
// Same mu-space target as grouped_normal.stan; z is derived, never assigned a prior.
data {
  int<lower=1> C;
  vector<lower=2>[C] n;
  vector[C] ybar;
  vector<lower=0>[C] sse;
  real nu0;
  real<lower=0> kappa;
  real<lower=0> tau_scale;
  real<lower=0> sigma_scale;
}
parameters {
  vector[C] mu;
  real nu;
  real<lower=0> tau;
  vector<lower=0>[C] sigma;
}
transformed parameters {
  vector[C] z;
  z = (mu - nu) / tau;
}
model {
  nu ~ normal(nu0, kappa);
  tau ~ normal(0, tau_scale);
  sigma ~ normal(0, sigma_scale);
  mu ~ normal(nu, tau);
  for (c in 1:C)
    target += -n[c] * log(sigma[c])
              -(sse[c] + n[c] * square(ybar[c] - mu[c])) / (2 * square(sigma[c]));
}
