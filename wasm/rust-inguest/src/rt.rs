//! The wit-bindgen runtime items the generated bindings (src/bindings.rs, `--runtime-path crate::rt`) call.
//!
//! wit-bindgen-rust 0.61.1 inlines most of its runtime into the generated file; it reaches outside for exactly
//! `run_ctors_once` and `maybe_link_cabi_realloc`. A component that receives a list/string (run's `args`) must
//! also export `cabi_realloc` (Component Model canonical ABI, "Canonical ABI" `realloc` option). These follow
//! the `wit-bindgen` crate's `rt` module (guest-rust; Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT),
//! written out here because that crate is not in the offline cargo cache.

/// Run the module's static constructors once, before the first export body (a cdylib reactor has no
/// `_start` to do it).
pub fn run_ctors_once() {
    static mut RAN: bool = false;
    // SAFETY: wasm32 core modules here are single-threaded; the flag is only touched on the export path.
    unsafe {
        if !RAN {
            #[cfg(target_arch = "wasm32")]
            {
                extern "C" {
                    fn __wasm_call_ctors();
                }
                __wasm_call_ctors();
            }
            RAN = true;
        }
    }
}

/// The generated code calls this to force `cabi_realloc` to be linked; ours is a `#[no_mangle]` export in this
/// crate, so it is always present and there is nothing to do.
pub fn maybe_link_cabi_realloc() {}

/// The canonical-ABI allocator the host uses to pass `list<string>` into `run`.
///
/// # Safety
/// Called only by the component runtime with a (ptr, len, align) it obtained from this function.
#[no_mangle]
pub unsafe extern "C" fn cabi_realloc(old_ptr: *mut u8, old_len: usize, align: usize, new_len: usize) -> *mut u8 {
    use std::alloc::{self, Layout};
    let ptr = if old_len == 0 {
        if new_len == 0 {
            return align as *mut u8;
        }
        alloc::alloc(Layout::from_size_align_unchecked(new_len, align))
    } else {
        alloc::realloc(old_ptr, Layout::from_size_align_unchecked(old_len, align), new_len)
    };
    if ptr.is_null() {
        #[cfg(target_arch = "wasm32")]
        core::arch::wasm32::unreachable();
        #[cfg(not(target_arch = "wasm32"))]
        std::process::abort();
    }
    ptr
}
