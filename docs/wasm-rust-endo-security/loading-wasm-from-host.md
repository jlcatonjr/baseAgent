# How WebAssembly Modules Are Loaded: Is JavaScript-Loads-WASM Standard?

> Companion note for `exercises/chapter2/helloworld.js`. Explains whether the
> "JavaScript loads the `.wasm` binary" pattern in that exercise is standard
> practice, and how it compares to WASM compiled from C, Rust, or Python.

## Question

In the chapter 2 exercise we wrote a program in WebAssembly (`.wat` → `.wasm`)
and loaded it from a JavaScript file. Is that the standard practice? And when
programs in other languages — C, Rust, Python — are compiled to WASM, is the
resulting binary also loaded from a JS file?

## Short answer

A **host** loading and instantiating the `.wasm` binary *is* the universal
pattern. But "the host is JavaScript" is only true in the browser, and even
there you usually don't hand-write the loading code the way this exercise does.
Off the browser, the host is often a native runtime with no JavaScript
involved. The loading mechanism depends on the **host**, not on the source
language the module was compiled from.

## 1. WebAssembly always needs a host

A `.wasm` module cannot do anything on its own. It has no built-in way to print,
read a file, or touch the DOM — it only exports and imports functions and shares
linear memory. Something outside it — the **host** — must instantiate it and
provide those capabilities.

That is exactly what the exercise does: the JS builds an `importObject` (giving
the module a `memory` and a `print_string` function) and calls
`WebAssembly.instantiate(...)`. The module calls back into `print_string`, and
JavaScript performs the actual `console.log`.

So the *pattern* — host instantiates module, wires up imports, calls exports —
is universal. What varies is **who the host is**.

## 2. In the browser, the host is JavaScript — this is standard

There is no other way to run WASM in a browser. The WebAssembly JS API
(`WebAssembly.instantiate` / `WebAssembly.instantiateStreaming`) is the
standard, spec-defined entry point. The Node example in the exercise uses the
same API in a JS runtime outside the browser.

**But** you rarely write the raw instantiation by hand in real projects.
Toolchains generate the JavaScript "glue" for you:

- **C/C++ via Emscripten** — `emcc` emits a `.wasm` *plus* a `.js` file that
  does the instantiation, sets up memory, and emulates a POSIX-ish environment
  (files, `printf`, etc.). You typically load the generated `.js`, not the
  `.wasm` directly.
- **Rust via wasm-bindgen / wasm-pack** — generates a JS module that loads the
  `.wasm` and exposes ergonomic JS-callable wrappers (handling strings, structs,
  and other things WASM cannot pass directly, since at the boundary it only
  speaks numbers).
- **AssemblyScript** — ships a small loader.

The exercise deliberately does the low-level version by hand so the machinery is
visible. Production code hides it behind generated glue.

## 3. Off the browser, the host is often *not* JavaScript

WASM was designed to be host-agnostic, and this is a large part of its current
momentum. Server, edge, and CLI runtimes load `.wasm` directly with **no
JavaScript involved**:

- **Wasmtime**, **WasmEdge**, **Wasmer** — runtimes written in Rust/C++ that
  embed WASM into other programs, or run modules from the command line
  (e.g. `wasmtime run foo.wasm`).
- Instead of a JS `importObject`, the module's system-level imports (file
  access, clocks, stdout) are satisfied by **WASI (WebAssembly System
  Interface)** — a standardized set of host functions the runtime provides. This
  is the server-side analog of the exercise's `print_string` import.

So a C or Rust program compiled to WASM might be loaded by JS in a browser, or
by Wasmtime on a server — the same binary, a different host.

## 4. Does the source language change the loading? No — with one nuance

The loading mechanism depends on the **host**, not on whether the source was C,
Rust, or something else. C and Rust compile *ahead of time* to a `.wasm` module,
and that module loads the same way any WASM does.

**Python is the nuance.** Python is interpreted, so you generally do not compile
"a Python program" into a small `.wasm`. Instead:

- The **CPython interpreter itself** is compiled to WASM (via Emscripten).
  Projects like **Pyodide** ship that interpreter as `.wasm` and run it in the
  browser with a JS host, then feed your `.py` source to it at runtime.
- Or CPython is compiled for a WASI runtime and runs your script server-side,
  with no JavaScript.

Either way you are shipping a *WASM interpreter* and running Python on top of it,
rather than translating your Python directly to WASM instructions the way a C
compiler does.

## Summary

- Host-loads-module is the standard pattern everywhere.
- JavaScript-as-host is standard *only in the browser* (and increasingly in
  Node), and even there it is usually generated glue rather than hand-written
  loading code.
- Server-side, native runtimes load WASM directly and provide capabilities
  through WASI instead of a JS `importObject`.
- The source language (C, Rust, AssemblyScript) does not change how the module
  is loaded; the host does. Python is the exception, because you ship a WASM
  build of the interpreter rather than compiling the program itself.

## Sources to verify against

These are the primary/authoritative sources for the claims above:

- WebAssembly JS API — MDN: <https://developer.mozilla.org/en-US/docs/WebAssembly>
- WebAssembly Core Specification: <https://webassembly.github.io/spec/>
- Emscripten documentation: <https://emscripten.org/docs/>
- Rust and WebAssembly Book / wasm-bindgen: <https://rustwasm.github.io/docs/book/>
- WASI: <https://github.com/WebAssembly/WASI>
- Wasmtime documentation: <https://docs.wasmtime.dev/>
- WasmEdge documentation: <https://wasmedge.org/docs/>
