//! wasm/exp3/rust/harness.rs — bridges C WIT harness `decide(...)` to user Rust `user::decide(&str)`.
pub mod exp3;
mod user;

use std::ffi::CStr;
use std::os::raw::{c_char, c_int};

#[no_mangle]
pub extern "C" fn decide(obs_json: *const c_char, out_buf: *mut c_char, out_cap: usize) -> c_int {
    if obs_json.is_null() || out_buf.is_null() || out_cap == 0 {
        return 1;
    }
    let obs = unsafe { CStr::from_ptr(obs_json) }.to_string_lossy();
    let write_out = |s: &str| {
        let bytes = s.as_bytes();
        let n = bytes.len().min(out_cap - 1);
        unsafe {
            std::ptr::copy_nonoverlapping(bytes.as_ptr(), out_buf as *mut u8, n);
            *out_buf.add(n) = 0;
        }
    };
    match user::decide(&obs) {
        Ok(json_str) => {
            write_out(&json_str);
            0
        }
        Err(err_str) => {
            write_out(&err_str);
            1
        }
    }
}
