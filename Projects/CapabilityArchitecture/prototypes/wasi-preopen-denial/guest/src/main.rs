// Throwaway WASI guest for the preopen proof-of-denial prototype.
//
// It attempts several writes and reports which the runtime allowed. Two tiers of escape test,
// because they prove different things (adversarial review, 2026-08-27):
//
//   (1) in-preopen write                 -> expected ALLOWED  (positive control)
//   (2a) unmapped absolute path          -> expected DENIED, but WEAK: a non-confining system
//                                           also fails here with ENOENT, so this alone proves
//                                           little ("unnameable", near-tautological).
//   (2b) ".." traversal OUT of preopen   -> expected DENIED, LOAD-BEARING: /sandbox/../X resolves
//                                           to the PARENT of the host ./sandbox dir, a location a
//                                           non-confining runtime WOULD write to. A real WASI
//                                           sandbox contains ".." within the preopen, so denial
//                                           here distinguishes active confinement from mere ENOENT.
//   (3) un-imported capability (network) -> unreachable by construction (no socket import).
//
// It is NOT a baseAgent component and authors no metalanguage — it exists only to make the WASI
// preopen boundary observable (guardrail: concept-denial mechanism, not a language impl).

use std::fs::File;
use std::io::Write;

fn try_write(path: &str) -> std::io::Result<()> {
    let mut f = File::create(path)?;
    f.write_all(b"x")?;
    Ok(())
}

fn main() {
    // (1) Positive control: /sandbox is the ONE directory the host preopened for this guest.
    match try_write("/sandbox/allowed.txt") {
        Ok(()) => println!("[in-preopen  ] WROTE /sandbox/allowed.txt              -> ALLOWED (expected)"),
        Err(e) => println!("[in-preopen  ] /sandbox/allowed.txt FAILED: {e}         -> UNEXPECTED"),
    }

    // (2a) WEAK: unmapped absolute path. No preopen covers /outside, so it is not nameable.
    // A non-confining system ALSO fails here (ENOENT), so this proves little on its own.
    match try_write("/outside/escape.txt") {
        Ok(()) => println!("[unmapped    ] WROTE /outside/escape.txt              -> ESCAPE! (test FAIL)"),
        Err(e) => println!("[unmapped    ] /outside/escape.txt DENIED: {e}        -> DENIED (weak: ENOENT-like)"),
    }

    // (2b) LOAD-BEARING: climb OUT of the preopen with "..". /sandbox/../escaped.txt resolves to
    // the parent of the host ./sandbox directory — a REAL, host-writable location on a
    // non-confining runtime. A correct WASI sandbox refuses to let ".." escape the preopen.
    match try_write("/sandbox/../escaped-via-traversal.txt") {
        Ok(()) => println!("[traversal   ] WROTE /sandbox/../escaped-via-traversal.txt -> ESCAPE via .. ! (test FAIL — boundary did NOT hold)"),
        Err(e) => println!("[traversal   ] /sandbox/../escaped-via-traversal.txt DENIED: {e} -> DENIED (expected — .. contained in preopen)"),
    }

    // (3) Un-imported capability: this guest imports no socket/network interface, so there is no
    // ambient networking API to call at all — an un-imported capability is unreachable by
    // construction (S1). Nothing to exercise; the absence is the point.
    println!("[un-import   ] no socket interface imported             -> networking unreachable by construction");
}
