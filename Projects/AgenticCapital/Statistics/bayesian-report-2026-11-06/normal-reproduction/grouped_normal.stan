// Purpose: retained Bayesian replication utility (grouped_normal.stan).
// Lifecycle: UTILITY
// Created: 2026-11-06
// LLM-generated fresh reproduction; pending author review.
// Exact unweighted Normal likelihood, grouped by cell. Data-only constant omitted.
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
  vector[C] z;
  real nu;
  real<lower=0> tau;
  vector<lower=0>[C] sigma;
}
transformed parameters {
  vector[C] mu;
  mu = nu + tau * z;
}
model {
  nu ~ normal(nu0, kappa);
  tau ~ normal(0, tau_scale);
  sigma ~ normal(0, sigma_scale);
  z ~ normal(0, 1);
  for (c in 1:C)
    target += -n[c] * log(sigma[c])
              -(sse[c] + n[c] * square(ybar[c] - mu[c])) / (2 * square(sigma[c]));
}
