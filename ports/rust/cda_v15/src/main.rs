//! `cda_v15`: the batch program of conformance/PROTOCOL.md (default), or `cda_v15 --rng-vectors <path>` (checks
//! docs/specs/rng/rng-vectors.json), or `cda_v15 --stream world arm Q seed grid_step` (prints one canonical stream,
//! start.code null, for debugging).
use std::io::{self, BufRead, Write};

use cda_v15::v15;

fn fail(out: &mut impl Write, msg: &str) -> ! {
    let _ = writeln!(out, "ERROR {}", msg);
    let _ = out.flush();
    std::process::exit(1);
}

fn parse_job(line: &str) -> Result<(String, String, Option<i64>, i64, i64), String> {
    let f: Vec<&str> = line.split(' ').collect();
    if f.len() != 5 {
        return Err(format!("expected 5 fields: {:?}", line));
    }
    let q = if f[2] == "none" { None } else { Some(f[2].parse::<i64>().map_err(|e| format!("Q: {}", e))?) };
    let seed = f[3].parse::<i64>().map_err(|e| format!("seed: {}", e))?;
    let g = f[4].parse::<i64>().map_err(|e| format!("grid_step: {}", e))?;
    Ok((f[0].to_string(), f[1].to_string(), q, seed, g))
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let stdout = io::stdout();
    let mut out = stdout.lock();
    if args.len() == 3 && args[1] == "--rng-vectors" {
        let text = std::fs::read_to_string(&args[2]).unwrap_or_else(|e| fail(&mut out, &format!("{}: {}", args[2], e)));
        match cda_v15::vectors::check(&text) {
            Ok(rep) => {
                let _ = writeln!(out, "{}", rep.summary());
                std::process::exit(if rep.failures.is_empty() { 0 } else { 1 });
            }
            Err(e) => fail(&mut out, &e),
        }
    }
    if args.len() == 7 && args[1] == "--stream" {
        let (w, a, q, s, g) = parse_job(&args[2..].join(" ")).unwrap_or_else(|e| fail(&mut out, &e));
        let ev = v15::run(&w, &a, q, s, g).unwrap_or_else(|e| fail(&mut out, &e));
        let _ = writeln!(out, "{}", v15::encode(&ev, None));
        return;
    }
    if args.len() != 1 {
        fail(&mut out, "usage: cda_v15 < jobs | cda_v15 --rng-vectors PATH | cda_v15 --stream WORLD ARM Q SEED GRID");
    }
    let stdin = io::stdin();
    let mut lines = stdin.lock().lines();
    let code = match lines.next() {
        Some(Ok(l)) => l.trim_end_matches('\r').to_string(),
        _ => fail(&mut out, "missing the recorded code identity line"),
    };
    for line in lines {
        let line = line.unwrap_or_else(|e| fail(&mut out, &e.to_string()));
        let line = line.trim_end_matches('\r');
        if line.trim().is_empty() {
            continue;
        }
        let (w, a, q, s, g) = parse_job(line).unwrap_or_else(|e| fail(&mut out, &e));
        let ev = v15::run(&w, &a, q, s, g).unwrap_or_else(|e| fail(&mut out, &e));
        let _ = writeln!(out, "{} {} {}", v15::canonical_sha(&ev), v15::recorded_sha(&ev, &code), ev.len());
        let _ = out.flush();
    }
}
