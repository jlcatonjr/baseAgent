// experiments/battery/env_safety.mjs — one definition of the battery's environment-name hygiene and numeric-flag
// parsing (battery-wave-launch hygiene H4). Used by launch_wave.mjs, paid_schelling.mjs and native_augmented_host.mjs.
// A library: no CLI, no side effects. Only variable NAMES are inspected; no value is ever read.
//
//   KEY_NAME_RE     names that may carry the provider key: refused in a stub pool (paid_schelling) and by the wave's G4
//                   gate. The stricter of the two regexes previously used (launch_wave: openrouter|api[_-]?key;
//                   paid_schelling: openrouter).
//   SECRET_NAME_RE  KEY_NAME_RE plus secret|token|password: stripped from every child environment (pools, cells, native
//                   ports). Wider than KEY_NAME_RE on purpose: stripping is harmless, refusing a GH_TOKEN in the shell is not.
export const KEY_NAME_RE = /(openrouter|api[_-]?key)/i;
export const SECRET_NAME_RE = /(openrouter|api[_-]?key|secret|token|password)/i;
const OPENROUTER_RE = /openrouter/i;

export const keyNamedVars = (env = process.env) => Object.keys(env).filter((k) => KEY_NAME_RE.test(k));

// A copy of env with every SECRET_NAME_RE variable removed. allowOpenRouter (paid_schelling with BATTERY_ALLOW_ENV_KEY=1,
// the documented opt-in for an env-held key) keeps the OpenRouter-named ones only.
export function scrubEnv(env = process.env, { allowOpenRouter = false } = {}) {
  return Object.fromEntries(Object.entries(env).filter(([k]) => !SECRET_NAME_RE.test(k) || (allowOpenRouter && OPENROUTER_RE.test(k))));
}

// posNum(flag, refuse) -> (k, default, integer) => a finite number > 0 (integer when asked), else refuse(msg). A missing,
// empty or non-numeric value is refused (a NaN cap would never halt a pool).
export function makePosNum(flag, refuse) {
  return (k, d, integer) => {
    const v = flag(k, d), x = typeof v === "string" && v.trim() !== "" ? Number(v) : (typeof v === "number" ? v : NaN);
    if (!(Number.isFinite(x) && x > 0 && (!integer || Number.isInteger(x))))
      refuse(`--${k} must be a ${integer ? "positive integer" : "finite number > 0"} (got ${JSON.stringify(v)})`);
    return x;
  };
}
