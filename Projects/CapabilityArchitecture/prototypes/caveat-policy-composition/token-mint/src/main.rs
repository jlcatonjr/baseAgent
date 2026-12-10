// Throwaway OFFLINE-AUTHORITY + HOLDER helper for the caveat-policy-composition CONCEPT DEMO
// (06 Candidate 1). Run OPERATOR-OOB by run.sh, NATIVELY (not wasm), BEFORE the components build.
//
// It demonstrates two things with the EXISTING biscuit-auth library and NO code of our own that
// interprets, checks, or narrows anything (guardrail HARD STOP — biscuit-auth does all of it):
//
//   (A) MONOTONIC ATTENUATION. From a base authority token granting right("ask"), a HOLDER appends a
//       narrowing block `check if call_count($n), $n < 3` (at most 3 asks). Biscuit guarantees offline
//       attenuation is NARROW-ONLY: an appended block can only ADD checks, never remove authority or
//       widen it — this is a CRYPTOGRAPHIC property of the append/signature chain (Biscuit), which we
//       CITE and RELY ON; we do NOT reimplement or "enforce" monotonicity ourselves. The holder needs
//       only the token bytes (NOT the root private key) to attenuate — biscuit's offline-attenuation point.
//
//   (B) REVOCATION IDENTIFIERS. Biscuit derives one revocation identifier per block (its signature
//       bytes). We print them so the operator can paste the attenuated token's identifier into the
//       manager's revocation set for the call-time revocation demo. We only READ them from the library.
//
// The API names/idioms are ILLUSTRATIVE and VERSION-SPECIFIC (biscuit-auth releases evolve — 06 §4).
// Nothing runs in-session (Seatbelt), so none of this is verified here — flag. NOT a baseAgent tool.
//
// Grounding: Biscuit (offline narrow-only attenuation, Datalog checks, revocation ids),
//            Birgisson2014 (caveat/macaroon lineage), Miller2006 (revoked-set the manager checks).

use biscuit_auth::macros::{biscuit, block};
use biscuit_auth::KeyPair;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    // --- offline root authority -------------------------------------------------------------------
    // The root keypair. The PRIVATE key stays with the authority (here, this process); the manager
    // only ever sees the PUBLIC key. Illustrative: a real system provisions/rotates these securely.
    let root = KeyPair::new();

    // BASE AUTHORITY TOKEN: authority block grants right("ask"). This is what the manager's baseline
    // `allow if right("ask")` policy will match — so an UN-attenuated base token is ALLOWED. The
    // builder + signing are entirely biscuit-auth's; we write no token format.
    let base = biscuit!(r#"right("ask");"#).build(&root)?;
    let base_b64 = base.to_base64()?;

    // ATTENUATED TOKEN: a HOLDER (no private key needed) appends a NARROWING check. `append` returns a
    // new, strictly-weaker token — biscuit's offline attenuation. The `< 3` check means the manager's
    // injected `call_count($n)` fact must satisfy n < 3, i.e. AT MOST the first 3 asks pass; the 3rd
    // ask (call_count = 3) fails the check → biscuit DENIES. We rely on biscuit's guarantee that this
    // block can ONLY narrow; we do not verify monotonicity ourselves (it is cryptographic — Biscuit).
    let attenuated = base
        .append(block!(r#"check if call_count($n), $n < 3;"#))?;
    let attenuated_b64 = attenuated.to_base64()?;

    // --- emit the DATA the operator pastes into manager + consumers -------------------------------
    println!("# ---- caveat-policy-composition token-mint (biscuit-auth) ----");
    println!("# Paste ROOT_PUBLIC_KEY_HEX into manager/src/lib.rs:");
    println!("ROOT_PUBLIC_KEY_HEX = ed25519/{}", hex::encode(root.public().to_bytes()));
    println!();
    println!("# BASE authority token (grants right(\"ask\"); manager ALLOWS unbounded asks):");
    println!("BASE_TOKEN_B64 = {base_b64}");
    println!();
    println!("# ATTENUATED token (base + `check if call_count($n), $n < 3`; manager denies the 3rd ask):");
    println!("ATTENUATED_TOKEN_B64 = {attenuated_b64}");
    println!();
    println!("# REVOCATION IDENTIFIERS for the ATTENUATED token (one per block; biscuit-derived).");
    println!("# Paste the LAST id (the appended block's) into the revocation demo to deny future asks:");
    for (i, id) in attenuated.revocation_identifiers().into_iter().enumerate() {
        println!("REVOCATION_ID[{i}] = {}", hex::encode(id));
    }

    // Operator then: (1) updates manager ROOT_PUBLIC_KEY_HEX; (2) hands BASE_TOKEN_B64 /
    // ATTENUATED_TOKEN_B64 to the consumer (decoded to bytes for `mint`); (3) for the revocation demo,
    // calls the manager's `revoke(<REVOCATION_ID bytes>)` then re-asks. All ILLUSTRATIVE; nothing runs here.
    Ok(())
}
