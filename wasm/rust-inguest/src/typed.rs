//! Native ASK line -> typed request: the guest-side mirror of `askLineToTyped` (and the `parseAskLine` checks it
//! relies on) in experiments/battery/native_augmented_host.mjs. Pure and target-independent, so it is unit-tested
//! natively.
//!
//! The port (ports/rust/src/augmented.rs) renders the line; this module only reads it back:
//!   "ASK <n> <v0> ... <v_{n-1}> rule <k>"              -> Ctx(v), Some(k)    v parsed from the %.4f text
//!   "ASK <n> sugdesc|dgadesc <f...> rule <k>"          -> Desc(tag, f), Some(k)
//!   "ASK <n> zi <role> <lo> <hi> <bid> <ask> <ceiling>" -> Zi(..), None
//! A ctx value is the double nearest its `%.4f` text (Rust `str::parse::<f64>` is correctly rounded, as JS
//! `Number` is), which is exactly the pre-rounding the WIT contract asks of a guest (wit-model header).
//! Anything the host's parser would reject, and the bare "ASK <n>" form (no typed form), yields `None`.

pub const ASK_MAX_N: u64 = 4096; // native_augmented_host.mjs ASK_MAX_N
pub const ASK_MAX_LINE: usize = 65536; // native_augmented_host.mjs ASK_MAX_LINE

#[derive(Debug, Clone, PartialEq)]
pub enum Typed {
    Ctx(Vec<f64>),
    Sugdesc(Vec<f64>),
    Dgadesc(Vec<f64>),
    /// role (true = buyer), lo, hi, bid, ask, ceiling
    Zi { buyer: bool, lo: i32, hi: i32, bid: i32, ask: i32, ceiling: i32 },
}

/// INT_TOK = /^-?\d+$/
fn int_tok(t: &str) -> bool {
    let d = t.strip_prefix('-').unwrap_or(t);
    !d.is_empty() && d.bytes().all(|b| b.is_ascii_digit())
}

/// NUM_TOK = /^-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?$/
fn num_tok(t: &str) -> bool {
    let s = t.strip_prefix('-').unwrap_or(t).as_bytes();
    let mut i = 0;
    let digits = |i: &mut usize| {
        let st = *i;
        while *i < s.len() && s[*i].is_ascii_digit() {
            *i += 1;
        }
        *i - st
    };
    if digits(&mut i) > 0 {
        if i < s.len() && s[i] == b'.' {
            i += 1;
            digits(&mut i);
        }
    } else if i < s.len() && s[i] == b'.' {
        i += 1;
        if digits(&mut i) == 0 {
            return false;
        }
    } else {
        return false;
    }
    if i < s.len() && (s[i] == b'e' || s[i] == b'E') {
        i += 1;
        if i < s.len() && (s[i] == b'+' || s[i] == b'-') {
            i += 1;
        }
        if digits(&mut i) == 0 {
            return false;
        }
    }
    i == s.len()
}

fn s32(t: &str) -> Option<i32> {
    t.parse::<i64>().ok().and_then(|v| i32::try_from(v).ok())
}

/// Returns (n, request, rule) or None (the host would reject the line, or it has no typed form).
pub fn ask_line_to_typed(line: &str) -> Option<(u32, Typed, Option<u32>)> {
    if line.len() > ASK_MAX_LINE {
        return None;
    }
    let mut parts: Vec<&str> = line.split_whitespace().collect();
    if parts.len() < 2 || parts[0] != "ASK" {
        return None;
    }
    if parts[1].is_empty() || !parts[1].bytes().all(|b| b.is_ascii_digit()) {
        return None;
    }
    let n: u64 = parts[1].parse().ok()?;
    if !(1..=ASK_MAX_N).contains(&n) {
        return None;
    }
    let mut rule: Option<u32> = None;
    if parts.len() >= 2 && parts[parts.len() - 2] == "rule" {
        let k = parts[parts.len() - 1];
        if !int_tok(k) {
            return None;
        }
        let kv: i64 = k.parse().ok()?;
        if !(kv >= 0 && (kv as u64) < n) {
            return None;
        }
        rule = Some(kv as u32);
        parts.truncate(parts.len() - 2);
    }
    let n32 = n as u32;
    match parts.get(2).copied() {
        Some("zi") => {
            if rule.is_some() || parts.len() != 9 {
                return None;
            }
            let buyer = match parts[3] {
                "buyer" => true,
                "seller" => false,
                _ => return None,
            };
            if !parts[4..].iter().all(|t| int_tok(t)) {
                return None;
            }
            let (lo, hi, bid, ask, ceiling) =
                (s32(parts[4])?, s32(parts[5])?, s32(parts[6])?, s32(parts[7])?, s32(parts[8])?);
            if !(hi >= lo) || (hi as i64 - lo as i64 + 1) != n as i64 || bid < -1 || ask < -1 || ceiling < 0 {
                return None;
            }
            Some((n32, Typed::Zi { buyer, lo, hi, bid, ask, ceiling }, None))
        }
        Some(tag @ ("sugdesc" | "dgadesc")) => {
            let nf: u64 = if tag == "dgadesc" { 3 } else { 2 };
            if (parts.len() - 3) as u64 != n * nf || !parts[3..].iter().all(|t| int_tok(t)) {
                return None;
            }
            let f: Vec<f64> = parts[3..].iter().map(|t| t.parse::<f64>()).collect::<Result<_, _>>().ok()?;
            Some((n32, if tag == "dgadesc" { Typed::Dgadesc(f) } else { Typed::Sugdesc(f) }, rule))
        }
        None => None, // bare "ASK <n>": no typed form (askLineToTyped returns null)
        Some(_) => {
            if (parts.len() - 2) as u64 != n {
                return None;
            }
            let mut v = Vec::with_capacity(n as usize);
            for t in &parts[2..] {
                if !num_tok(t) {
                    return None;
                }
                let x: f64 = t.parse().ok()?;
                if !x.is_finite() {
                    return None;
                }
                v.push(x);
            }
            Some((n32, Typed::Ctx(v), rule))
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn ctx_line() {
        let (n, t, r) = ask_line_to_typed("ASK 3 0.5000 -0.0000 1.0000 rule 2").unwrap();
        assert_eq!((n, r), (3, Some(2)));
        match t {
            Typed::Ctx(v) => {
                assert_eq!(v[0], 0.5);
                assert!(v[1] == 0.0 && v[1].is_sign_negative());
                assert_eq!(v[2], 1.0);
            }
            _ => panic!(),
        }
        // %.4f round trip: the double nearest the text, as JS Number("0.3333") is.
        let (_, t, _) = ask_line_to_typed("ASK 1 0.3333 rule 0").unwrap();
        assert_eq!(t, Typed::Ctx(vec![0.3333]));
    }

    #[test]
    fn desc_and_zi() {
        assert_eq!(
            ask_line_to_typed("ASK 2 sugdesc 4 1 0 2 rule 1"),
            Some((2, Typed::Sugdesc(vec![4.0, 1.0, 0.0, 2.0]), Some(1)))
        );
        assert_eq!(
            ask_line_to_typed("ASK 3 zi seller 98 100 -1 120 100"),
            Some((3, Typed::Zi { buyer: false, lo: 98, hi: 100, bid: -1, ask: 120, ceiling: 100 }, None))
        );
    }

    #[test]
    fn rejects() {
        for l in [
            "ASK 2",                              // bare: no typed form
            "ASK 0 rule 0",                       // n-range
            "ASK 2 0.1 rule 2",                   // rule-range / arity
            "ASK 2 0.1 inf",                      // ctx-num
            "ASK 2 0.1 1e",                       // ctx-num
            "ASK 3 zi buyer 1 3 -1 -1 5 rule 0",  // zi-rule
            "ASK 3 zi trader 1 3 -1 -1 5",        // zi-role
            "ASK 2 sugdesc 1 2 3 rule 0",         // desc-arity
            "ASK 1 sugdesc 1.5 2 rule 0",         // desc-int
            "ASX 1 0.5",
        ] {
            assert_eq!(ask_line_to_typed(l), None, "{l}");
        }
        assert!(num_tok("1.") && num_tok(".5") && num_tok("-2e-3") && !num_tok(".") && !num_tok("-"));
    }
}
