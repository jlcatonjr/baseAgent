# componentize: interface import from a **versioned** package fails with a misleading "No such file or directory" (needs the version in the JS specifier; inconsistent with `jco transpile`)

**Tools:** `jco` 1.32.1, `@bytecodealliance/componentize-js` 0.22.0, Node v23.7.0, macOS arm64.

## Summary

When a WIT package is **versioned** (e.g. `package foo:bar@0.1.0;`), a JS guest that imports one of its
interfaces with the **unversioned** specifier (`import { f } from "foo:bar/iface"`) fails at Wizer
top-level evaluation with:

```
ReferenceError: Error loading module "foo:bar/iface" (resolved path "foo:bar/iface"): No such file or directory
```

The import only resolves if the JS specifier includes the version: `"foo:bar/iface@0.1.0"`. Two
problems:

1. **The error is misleading.** "No such file or directory" reads like a filesystem/bundler problem;
   the actual cause is that the import module name does not match the (versioned) world import name.
2. **It is inconsistent with `jco transpile`.** `jco transpile` emits **unversioned** import keys
   (`imports['foo:bar/iface']`), so a JS guest written to match a transpiled component's import surface
   uses the unversioned form — which then fails under `jco componentize`. A guest cannot use the same
   specifier form for both directions.

This is not resource-specific: a plain-function import fails the same way when unversioned, and a
resource import succeeds once the specifier is versioned (see `reproduce.sh`, cases A–D).

## Reproduce

`bash reproduce.sh` (self-contained; writes tiny WIT + JS into a temp dir). Expected output:

| Case | WIT package | JS import specifier | Interface | Result |
|---|---|---|---|---|
| A | `test:fn@0.1.0` | `test:fn/cap` (unversioned) | function | **FAIL** — "No such file or directory" |
| B | `test:fn` (unversioned) | `test:fn/cap` | function | OK |
| C | `test:fn@0.1.0` | `test:fn/cap@0.1.0` (versioned) | function | OK |
| D | `test:res@0.1.0` | `test:res/cap@0.1.0` (versioned) | **resource** | OK |

## Expected

Either (a) an unversioned import specifier resolves to the single matching versioned world import
(as `jco transpile` treats it), or (b) a clear diagnostic naming the mismatch, e.g.
`import "test:fn/cap" does not match world import "test:fn/cap@0.1.0" — add the version to the
specifier`.

## Actual

`Error loading module "…": No such file or directory` at Wizer init, with no hint that the version is
the issue.

## Workaround

Add the package version to every WIT-interface import specifier in the guest
(`import { f } from "foo:bar/iface@0.1.0"`).

## Real-world context

Found while packaging a POLA capability agent (`baseAgent`) whose WIT world imports four versioned
capability interfaces (`baseagent:abm/{locale,rng,market,model-access}@0.1.0`). The same guest source
runs against a `jco transpile`d component (unversioned import keys) but failed under `jco componentize`
until every specifier was versioned. With that one change the SES-hardened guest componentizes and runs
correctly — so the underlying support is fine; this is purely a specifier-matching / diagnostics gap.
