//! baseAgent's v15 continuous double auction (Experiment 1's market) in Rust — integration plan items T4-5 (native)
//! and T4-2 (the same crate as one WASI command module). See README.md.
//!
//! * `mt`     — CPython's MT19937 (`random.Random`), docs/specs/rng-cpython-mt19937.spec.md
//! * `sha`    — SHA-1 / SHA-256 / SHA-512, std only
//! * `json`   — the canonical stream encoding (Python `json`, sorted keys, `repr` floats) and a small parser
//! * `v15`    — the market, docs/specs/cda-v15.spec.md (§2-§5, §8)
//! * `strategies` — ZI-C/ZI-U, TAKE, ZIP, GD (spec §6.1-§6.4)
//! * `vectors`— the checker for docs/specs/rng/rng-vectors.json
pub mod json;
pub mod mt;
pub mod sha;
pub mod strategies;
pub mod v15;
pub mod vectors;
