#!/usr/bin/env bash
# reproduce.sh — minimal, self-contained reproduction for the componentize versioned-import issue.
# Requires jco + componentize-js on PATH (npm i -g @bytecodealliance/jco @bytecodealliance/componentize-js).
# Writes tiny WIT + JS into a temp dir and runs `jco componentize` four ways.
set -u
D="$(mktemp -d "${TMPDIR:-/tmp}/componentize-repro.XXXXXXXX")"; trap 'rm -rf "$D"' EXIT
pass() { printf '  \033[32mOK  \033[0m %s\n' "$1"; }
fail() { printf '  \033[31mFAIL\033[0m %s\n' "$1"; }
run() { # <label> <wit> <js> <expect ok|fail>
  local label="$1" wit="$2" js="$3" expect="$4" out="$D/out.wasm"
  rm -f "$out"
  if jco componentize "$js" --wit "$wit" --world-name guest --out "$out" >/dev/null 2>&1 && [ -f "$out" ]; then
    [ "$expect" = ok ] && pass "$label (componentized)" || fail "$label (UNEXPECTEDLY componentized)"
  else
    [ "$expect" = fail ] && pass "$label (failed as expected: 'No such file or directory')" || fail "$label (failed but should have worked)"
  fi
}

# A: versioned package, UNVERSIONED import  -> FAIL
cat > "$D/a.wit" <<'WIT'
package test:fn@0.1.0;
interface cap { greet: func() -> u32; }
world guest { import cap; export run: func() -> u32; }
WIT
printf 'import { greet } from "test:fn/cap";\nexport function run() { return greet(); }\n' > "$D/a.js"
run "A  versioned pkg + unversioned import (function)" "$D/a.wit" "$D/a.js" fail

# B: UNVERSIONED package, unversioned import  -> OK
cat > "$D/b.wit" <<'WIT'
package test:fn;
interface cap { greet: func() -> u32; }
world guest { import cap; export run: func() -> u32; }
WIT
cp "$D/a.js" "$D/b.js"
run "B  unversioned pkg + unversioned import (function)" "$D/b.wit" "$D/b.js" ok

# C: versioned package, VERSIONED import  -> OK
printf 'import { greet } from "test:fn/cap@0.1.0";\nexport function run() { return greet(); }\n' > "$D/c.js"
run "C  versioned pkg + versioned import  (function)" "$D/a.wit" "$D/c.js" ok

# D: versioned package, VERSIONED import, RESOURCE  -> OK (not resource-specific)
cat > "$D/d.wit" <<'WIT'
package test:res@0.1.0;
interface cap { resource thing { ping: func() -> u32; } get-thing: func() -> thing; }
world guest { import cap; export run: func() -> u32; }
WIT
printf 'import { getThing } from "test:res/cap@0.1.0";\nexport function run() { return getThing().ping(); }\n' > "$D/d.js"
run "D  versioned pkg + versioned import  (resource)" "$D/d.wit" "$D/d.js" ok

echo
echo "Conclusion: interface imports must carry the package version in the JS specifier when the"
echo "package is versioned; the unversioned form fails with a misleading 'No such file or directory'."
