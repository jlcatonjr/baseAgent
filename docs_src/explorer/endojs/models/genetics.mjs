// genetics.mjs — the distributed-GA operator library, a VERBATIM (semantics-exact) port of
// models/sugarscape_genetics.py.
//
// Pure and deterministic given an injected `rng` handle (an RNG stream substream from core/rng.mjs) —
// no model back-reference, no ambient randomness. Following Johnson, Caton, Miljkovic & Rayamajhee,
// *The Market Algorithm as Distributed Genetic Algorithm*, these implement the GA's MUTATION operator
// (selection is market exit; crossover is herding, applied by the model). Mutation of a continuous
// trait is gated by a per-agent rate `r` and, when it fires, is a symmetric-in-log multiplicative step
// so up and down moves are reciprocal (E[Δ ln value] = 0).
//
// NOTE (source fidelity, carried from the Python module): the extracted text of the paper's eq. (4)
// is OCR-corrupted; the clean symmetric form here matches the paper's STATED intent and should be
// reconciled against the authors' reference implementation before any quantitative claim.
//
// The `rng` handle must expose `random()` (uniform [0,1)) and `randint(a,b)` (INCLUSIVE) — exactly
// the surface makeRNGStream mints. These match Python's `rng.random()` / `rng.randint(a, b)`.

/**
 * Mutate a positive continuous trait at rate `r`. With probability `r` the value is multiplied by
 * `(1 + r)` or divided by it (each direction p = 0.5) — symmetric in log-space, bounded, a no-op when
 * it does not fire. Verbatim from sugarscape_genetics.mutate_continuous.
 */
export function mutateContinuous(value, r, rng) {
  if (r <= 0.0 || value <= 0.0) return value;
  if (rng.random() < r) {
    const phi = rng.random() < 0.5 ? 1.0 : -1.0;
    value = value * (1.0 + r) ** phi;
  }
  return value;
}

/**
 * Mutate a Boolean trait: flip with probability `r`. A no-op when it does not fire. Verbatim from
 * sugarscape_genetics.mutate_boolean.
 */
export function mutateBoolean(value, r, rng) {
  if (r <= 0.0) return value;
  return rng.random() < r ? !value : value;
}

/**
 * Draw a per-agent mutation rate `r = 1/u`, `u ~ U(2, 50)` (INCLUSIVE, so u ∈ {2,…,50}). Verbatim
 * from sugarscape_genetics.draw_mut_rate.
 */
export function drawMutRate(rng) {
  const u = rng.randint(2, 50);
  return 1.0 / u;
}

export const THETA_MIN = 1.25; // reproduction ratio bounds (ln theta ~ U(ln 5/4, ln 5))
export const THETA_MAX = 5.0;

/** ln(theta) ~ U(ln(5/4), ln 5). Verbatim from sugarscape_genetics.draw_theta. */
export function drawTheta(rng) {
  return Math.exp(rng.random() * (Math.log(THETA_MAX) - Math.log(THETA_MIN)) + Math.log(THETA_MIN));
}

/** ln(gamma) ~ U(ln 0.5, ln 2). Verbatim from sugarscape_genetics.draw_gamma. */
export function drawGamma(rng) {
  return Math.exp(rng.random() * (Math.log(2.0) - Math.log(0.5)) + Math.log(0.5));
}

/** ln(delta) ~ U(ln 0.5, ln 2). Verbatim from sugarscape_genetics.draw_delta. */
export function drawDelta(rng) {
  return Math.exp(rng.random() * (Math.log(2.0) - Math.log(0.5)) + Math.log(0.5));
}

/**
 * A child inherits the parent's `theta` and mutates it at the CHILD's own rate `child_r`. Verbatim
 * from sugarscape_genetics.inherit_theta.
 */
export function inheritTheta(parentTheta, childR, rng) {
  return mutateContinuous(parentTheta, childR, rng);
}

// ---- Stage S2 bounded-DSL weight-genome helpers (ported verbatim for completeness; the Basic-breed
//      canonical config does not exercise these, but the operator library mirrors the Python module). --
export const POLICY_FEATURES = ["sugar", "spice", "distance"];
export const WEIGHT_BOUND = 3.0;

/** Initial policy genome: one weight per POLICY_FEATURE, each ~ U(-1, 1). */
export function drawWeights(rng) {
  return POLICY_FEATURES.map(() => rng.random() * 2.0 - 1.0);
}

/** Signed additive mutation of ONE weight at rate r, symmetric ±step, clamped to [-BOUND, BOUND]. */
export function mutateWeight(w, r, rng, step = 0.3) {
  if (r <= 0.0) return w;
  if (rng.random() < r) {
    w = w + (rng.random() < 0.5 ? step : -step);
  }
  return Math.max(-WEIGHT_BOUND, Math.min(WEIGHT_BOUND, w));
}

/** The bounded-DSL decision score: a pure dot product of the weight genome with the feature vector. */
export function scoreCandidate(weights, sugar, spice, distance) {
  return weights[0] * sugar + weights[1] * spice + weights[2] * distance;
}
