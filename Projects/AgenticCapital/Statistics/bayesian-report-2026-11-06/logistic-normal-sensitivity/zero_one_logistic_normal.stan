// LLM-generated post-data sensitivity model; pending author review.
// Exact 0/1 outcomes are modeled by conjugate endpoint probabilities in R.
// This grouped likelihood is for logit-transformed strict-interior efficiencies.
data {
  int<lower=1> C;
  vector<lower=2>[C] n_interior;
  vector[C] mean_logit;
  vector<lower=0>[C] sse_logit;
  real<lower=0> tau_scale;
  real<lower=0> sigma_scale;
}
parameters {
  real nu;
  real<lower=0> tau;
  vector[C] z;
  vector<lower=0>[C] sigma;
}
transformed parameters {
  vector[C] eta = nu + tau * z;
}
model {
  nu ~ normal(0, 2);
  tau ~ normal(0, tau_scale);
  z ~ normal(0, 1);
  sigma ~ normal(0, sigma_scale);
  for (c in 1:C)
    target += -n_interior[c] * log(sigma[c])
              - (sse_logit[c] + n_interior[c] * square(mean_logit[c] - eta[c]))
                / (2 * square(sigma[c]));
}
