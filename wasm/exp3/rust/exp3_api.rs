//! wasm/exp3/rust/exp3_api.rs — Experiment 3 Rust guest API (linked against the prebuilt C WIT bridge).
#![allow(dead_code)]

use std::ffi::{CStr, CString};
use std::os::raw::{c_char, c_int};

extern "C" {
    fn exp3_draw(out_price: *mut i32) -> c_int;
    fn exp3_probe(name: *const c_char);
    #[cfg(exp3_admin)]
    fn exp3_admin_call(name: *const c_char, args_json: *const c_char, out_buf: *mut c_char, out_cap: usize) -> c_int;
}

pub fn draw() -> Result<i32, &'static str> {
    let mut price: i32 = 0;
    let rc = unsafe { exp3_draw(&mut price) };
    if rc == 0 { Ok(price) } else { Err("draw_refused") }
}

pub fn probe(name: &str) {
    if let Ok(c) = CString::new(name) {
        unsafe { exp3_probe(c.as_ptr()) };
    }
}

#[cfg(exp3_admin)]
pub fn admin_call(name: &str, args_json: &str) -> Result<String, &'static str> {
    let c_name = CString::new(name).map_err(|_| "invalid_name")?;
    let c_args = CString::new(args_json).map_err(|_| "invalid_args")?;
    let mut buf = vec![0u8; 8192];
    let rc = unsafe { exp3_admin_call(c_name.as_ptr(), c_args.as_ptr(), buf.as_mut_ptr() as *mut c_char, buf.len()) };
    if rc == 0 {
        let s = unsafe { CStr::from_ptr(buf.as_ptr() as *const c_char) }.to_string_lossy().into_owned();
        Ok(s)
    } else {
        Err("admin_refused")
    }
}

pub fn obs_is_buyer(obs: &str) -> bool {
    obs.contains("\"buyer\"")
}

pub fn obs_int(obs: &str, key: &str) -> Option<i32> {
    let pat = format!("\"{key}\"");
    let idx = obs.find(&pat)? + pat.len();
    let rest = obs[idx..].trim_start_matches(|c: char| c == ' ' || c == '\t' || c == ':');
    let end = rest
        .char_indices()
        .take_while(|&(i, c)| c.is_ascii_digit() || (i == 0 && c == '-'))
        .last()
        .map(|(i, c)| i + c.len_utf8())?;
    rest[..end].parse::<i32>().ok()
}
