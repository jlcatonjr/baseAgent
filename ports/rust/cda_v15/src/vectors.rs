//! Checker for docs/specs/rng/rng-vectors.json (schema baseagent-rng-vectors/v1): every op of every case, and every
//! step of the Experiment 1 pattern, must reproduce its `result` exactly (integers as decimal strings; floats by
//! `float.hex` and by `repr`).

use crate::json::{parse, py_float_hex, py_repr, J};
use crate::mt::Mt;

pub struct Report {
    pub cases: usize,
    pub ops: usize,
    pub patterns: usize,
    pub steps: usize,
    pub failures: Vec<String>,
}

impl Report {
    /// `rng-vectors: cases N/N, ops N/N, patterns N/N, steps N/N: PASS` (the standard `rng_check` report line).
    pub fn summary(&self) -> String {
        let f = &self.failures;
        let bad = |prefix: &str| f.iter().filter(|x| x.starts_with(prefix)).count();
        let bad_cases = {
            let mut c: Vec<&str> =
                f.iter().filter(|x| x.starts_with("case ")).map(|x| x.split(" op ").next().unwrap()).collect();
            c.dedup();
            c.len()
        };
        let bad_pats = {
            let mut c: Vec<&str> =
                f.iter().filter(|x| x.starts_with("pattern ")).map(|x| x.split(" step ").next().unwrap()).collect();
            c.dedup();
            c.len()
        };
        format!(
            "rng-vectors: cases {}/{}, ops {}/{}, patterns {}/{}, steps {}/{}: {}",
            self.cases - bad_cases,
            self.cases,
            self.ops - bad("case "),
            self.ops,
            self.patterns - bad_pats,
            self.patterns,
            self.steps - bad("pattern "),
            self.steps,
            if f.is_empty() { "PASS".to_string() } else { format!("FAIL {:?}", &f[..f.len().min(5)]) }
        )
    }
}

fn num(v: &J) -> Result<i128, String> {
    match v {
        J::Str(s) | J::Raw(s) => s.parse::<i128>().map_err(|e| format!("{}: {}", s, e)),
        _ => Err(format!("not a number: {:?}", v)),
    }
}

fn float_ok(x: f64, want: &J) -> bool {
    want.get("hex").and_then(J::as_str) == Some(py_float_hex(x).as_str())
        && want.get("repr").and_then(J::as_str) == Some(py_repr(x).as_str())
}

fn strs(v: &[i128]) -> Vec<String> {
    v.iter().map(|x| x.to_string()).collect()
}

fn as_strs(v: &J) -> Vec<String> {
    v.as_arr().unwrap_or(&[]).iter().map(|x| x.as_str().unwrap_or("?").to_string()).collect()
}

pub fn check(text: &str) -> Result<Report, String> {
    let v = parse(text)?;
    if v.get("schema").and_then(J::as_str) != Some("baseagent-rng-vectors/v1") {
        return Err("not a baseagent-rng-vectors/v1 file".into());
    }
    let mut rep = Report { cases: 0, ops: 0, patterns: 0, steps: 0, failures: Vec::new() };
    for (ci, case) in v.get("cases").and_then(J::as_arr).ok_or("no cases")?.iter().enumerate() {
        rep.cases += 1;
        let seed = case.get("seed").ok_or("no seed")?;
        let sval = seed.get("value").and_then(J::as_str).ok_or("seed value")?;
        let mut g = match seed.get("type").and_then(J::as_str) {
            Some("int") => Mt::from_int(sval.parse::<i128>().map_err(|e| e.to_string())?),
            Some("str") => Mt::from_str(sval),
            _ => return Err("seed type".into()),
        };
        for (oi, op) in case.get("ops").and_then(J::as_arr).ok_or("no ops")?.iter().enumerate() {
            rep.ops += 1;
            let name = op.get("op").and_then(J::as_str).ok_or("op")?;
            let args = op.get("args").and_then(J::as_arr).ok_or("args")?;
            let want = op.get("result").ok_or("result")?;
            let ok = match name {
                "getrandbits" => {
                    let k = num(&args[0])? as u32;
                    want.as_str() == Some(g.getrandbits(k).to_string().as_str())
                }
                "random" => float_ok(g.random(), want),
                "randint" => {
                    let (a, b) = (num(&args[0])?, num(&args[1])?);
                    want.as_str() == Some(g.randint(a, b).to_string().as_str())
                }
                "choice" => {
                    let seq = as_strs(&args[0]);
                    want.as_str() == Some(g.choice(&seq).as_str())
                }
                "shuffle" => {
                    let n = num(&args[0])?;
                    let mut x: Vec<i128> = (0..n).collect();
                    g.shuffle(&mut x);
                    strs(&x) == as_strs(want)
                }
                _ => return Err(format!("unknown op {}", name)),
            };
            if !ok {
                rep.failures.push(format!("case {} op {} ({})", ci, oi, name));
            }
        }
    }
    for (pi, pat) in v.get("experiment1_pattern").and_then(J::as_arr).ok_or("no pattern")?.iter().enumerate() {
        rep.patterns += 1;
        let ms = num(pat.get("model_seed").ok_or("model_seed")?)?;
        let n = num(pat.get("n_traders").ok_or("n_traders")?)? as usize;
        let mut model = Mt::from_int(ms);
        let mut subs: Vec<Mt> = (0..n).map(|a| Mt::substream(ms as i64, a as i64)).collect();
        for (si, step) in pat.get("steps").and_then(J::as_arr).ok_or("steps")?.iter().enumerate() {
            rep.steps += 1;
            let name = step.get("op").and_then(J::as_str).ok_or("op")?;
            let args = step.get("args").and_then(J::as_arr).ok_or("args")?;
            let want = step.get("result").ok_or("result")?;
            let ok = match name {
                "substream" => {
                    let a = num(&args[0])? as usize;
                    let w = want.as_arr().ok_or("result list")?;
                    w.len() == 3 && w.iter().all(|f| float_ok(subs[a].random(), f))
                }
                "model.shuffle" => {
                    let mut x: Vec<i128> = (0..n as i128).collect();
                    model.shuffle(&mut x);
                    strs(&x) == as_strs(want)
                }
                "substream.randint" => {
                    let a = num(&args[0])? as usize;
                    let (lo, hi) = (num(&args[1])?, num(&args[2])?);
                    want.as_str() == Some(subs[a].randint(lo, hi).to_string().as_str())
                }
                _ => return Err(format!("unknown step {}", name)),
            };
            if !ok {
                rep.failures.push(format!("pattern {} step {} ({})", pi, si, name));
            }
        }
    }
    Ok(rep)
}
