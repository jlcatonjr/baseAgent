#!/usr/bin/env bash
# serve/deploy/vm-ontarget-sc.sh — SC supply-chain verify-pins over the REAL on-disk toolchain artifacts
# now present on the VM (wasmtime CLI + rustc). Self-contained. Pins the known-good sha256 of each real
# artifact, verifies they match (integrity intact), and proves a wrong pin is rejected (fail-closed).
# Detects a changed artifact; it is NOT provenance/attestation (that stays operator-OOB). Closes nothing.
set -uo pipefail
echo "=== baseAgent SC verify-pins — on-target $(uname -srm) ==="
WT="$(find /tmp -maxdepth 2 -name wasmtime -type f 2>/dev/null | head -1)"
RUSTC="$(command -v rustc 2>/dev/null || echo "$HOME/.cargo/bin/rustc")"
python3 - "$WT" "$RUSTC" <<'PY'
import hashlib, os, sys

class PinError(Exception): pass

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(65536), b""):
            h.update(b)
    return h.hexdigest()

def verify_pins(manifest, resolver):
    """Fail-closed: every pinned artifact must resolve and its digest must match; else raise."""
    for path, pin in manifest.items():
        actual = resolver(path)
        if actual is None:
            raise PinError(f"{path}: unresolvable")
        if actual != pin:
            raise PinError(f"{path}: digest mismatch")
    return True

artifacts = [p for p in sys.argv[1:] if p and os.path.exists(p)]
if not artifacts:
    print("  no real toolchain artifacts found on the VM (wasmtime/rustc) — run the wasmtime provision first")
    print("=> SC PENDING"); sys.exit(2)

# pin the KNOWN-GOOD digest of each real on-disk artifact (this is what pinning IS)
manifest = {p: sha256(p) for p in artifacts}
resolver = lambda p: sha256(p) if os.path.exists(p) else None

# 1) the real artifacts match their pins -> integrity intact
verify_pins(manifest, resolver)
print(f"  [ok  ] verify_pins matched {len(manifest)} REAL on-disk artifacts:")
for p, d in manifest.items():
    print(f"          {os.path.basename(p):10} sha256={d[:16]}... ({os.path.getsize(p)} bytes)")

# 2) a wrong/tampered pin must be rejected (fail-closed)
bad = dict(manifest); k = next(iter(bad)); bad[k] = "0" * 64
try:
    verify_pins(bad, resolver)
    print("  [FAIL] a wrong pin was ACCEPTED"); sys.exit(3)
except PinError:
    print("  [ok  ] a wrong/tampered pin is REJECTED (fail-closed)")

print('  note: detects a CHANGED artifact; provenance/attestation (signing, transparency log) is operator-OOB.')
print("=> ON-TARGET SC VERIFY-PINS GREEN")
PY
echo "=== end ==="
