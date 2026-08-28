# 12 — XS-in-wasm and the SES-engine landscape: closing doc 05 §F4 UNVERIFIED-2

**Investigation prompted by doc 05 §F4 residual [UNVERIFIED-2]: "is XS (SES-native) available as a
wasm component runtime?" This report settles that question and compares the two candidate
SES-in-component hosts for baseAgent's JS anchor — StarlingMonkey vs XS.**

- **Project:** baseAgent — a POLA-enforcing agent-based-modeling framework
- **Component:** Capability Architecture / `12-xs-wasm-ses-engine-investigation.md`
- **Companion:** `05-ses-wasm-composition-investigation.md` (§F2/§F3/§F4 — the engine questions this
  closes/sharpens), `04-wasm-metalanguage-investigation.md` §4 (Endo/SES as pseudo-template)
- **Date:** 2026-08-27
- **Status:** INVESTIGATION — feasibility/landscape, not an implementation. Nothing compiled, built,
  installed, or run. No `.bib` edited (sources listed in §5 with status). No git commit.

---

> ## ⚠ SCOPE & HONESTY BANNER
> Landscape investigation. Every finding carries a verification flag (VERIFIED / UNVERIFIED /
> ABSENT) from a verbatim source fetch on 2026-08-27. The headline result **closes UNVERIFIED-2**
> (XS-in-wasm is real but not on the target we need) and **carries forward** the
> SES-on-StarlingMonkey residual (still UNVERIFIED — no in-component `lockdown()` demonstration was
> found). This stays inside the project guardrail: no engine port, no reference implementation.

---

## 0. The question, made precise

Doc 05 §F4 flagged XS as "the natural engine" for a first-class-SES JS anchor and left one question
open: **can XS target WebAssembly / the Component Model** the way StarlingMonkey does — i.e. can XS
be the engine embedded inside a *WASI-0.2 / Component-Model* component that baseAgent composes?

This must be split, because "XS-in-wasm" is ambiguous and the two readings score oppositely:

- **Reading A — XS compiled to *any* wasm** (e.g. an Emscripten module running under a browser JS
  host). *Does the XS engine run as a wasm binary at all?*
- **Reading B — XS as a *Component-Model / WASI-0.2* component** (emits/consumes WIT interfaces,
  composes under `wac`, runs under `wasmtime` like a componentize-js output). *This* is the reading
  doc 05's composition architecture actually needs (the F5 enforcement-site story is Component-Model
  wiring).

The answer is **YES to A, NO (as of this session) to B** — and the distinction is load-bearing.

---

## 1. Findings

### F1 — XS-in-wasm EXISTS, but as an Emscripten/browser build, not a WASI component (VERIFIED)

The Moddable SDK ships a `wasm` build platform. It is **Emscripten-based and browser-targeted** — a
*simulator*, not a WASI/Component-Model artifact.

- FAQ (VERIFIED, verbatim): *"Yes, the Moddable SDK runs in WebAssembly. Build instructions are
  available."*
- `documentation/devices/wasm.md` (VERIFIED): the `wasm` platform provides *"instructions to build
  and run Moddable SDK apps for the Wasm platform"*; the setup **requires cloning and building
  Emscripten** (tested 3.1.1 macOS / 3.1.2 Linux); apps *"run … in the browser by hosting it on a
  local HTTP server"* at `localhost:8000`. Supported: *"All JavaScript features supported by XS"*,
  Piu, Commodetto. **Not** supported: Files, Socket, BLE, Pins/IO. **No mention of WASI, the
  Component Model, or WIT anywhere in the document.**

So XS-the-engine demonstrably compiles to and runs as wasm — but as an **Emscripten module bound to
a browser JS host**, which is a different substrate from the WASI-0.2 components doc 05 composes.

### F2 — XS *tooling* is also available as an (experimental) wasm binary (VERIFIED)

Separately, the XS compiler/linker + Moddable build tools have been packaged as a wasm build:

- `phoddie/runmod` `wasmtools.md` (VERIFIED, verbatim): *"The XS compiler and linker together with
  the Moddable SDK build tools are now available as an WebAssembly (wasm) build."* Status is
  explicit: *"Note: These tools are experimental. Feedback and advice are welcome."* **No mention of
  WASI or the Component Model.**

This corroborates F1's "XS runs in wasm" while reinforcing F1's ceiling: it is the *toolchain*
running in a wasm sandbox (again Emscripten-style), not XS emitting Component-Model components.

### F3 — XS as a WASI-0.2 / Component-Model component is ABSENT (searched 2026-08-27; not found)

No Moddable/XS documentation, and none of the Component-Model ecosystem's own language-support
inventories, describe an XS build that targets `wasm32-wasip2` / the Component Model or emits WIT
interfaces. The Component-Model JS story is uniformly **componentize-js + StarlingMonkey** (the
Bytecode Alliance JS-to-component path); XS does **not** appear in that inventory. → **ABSENT** as of
this session (an absence-of-evidence finding, honestly labelled — not a proof of impossibility).

**Consequence:** for baseAgent's *composition* goal, XS-in-wasm is effectively unavailable today.
Getting XS onto the target would mean porting its Emscripten wasm build to WASI 0.2 and wrapping it
in Component-Model bindings — non-trivial engine work whose feasibility is **UNVERIFIED**.

### F4 — XS implements Hardened JavaScript (SES) *natively* — VERIFIED, and this is XS's real edge

This is what made XS "the natural engine" in doc 05 §F4, now confirmed verbatim:

- Hardened JavaScript "Embedded Challenge" (VERIFIED): *"XS implements Hardened JavaScript natively,
  as part of the engine itself, including `lockdown()` and the `Compartment` class."* And: *"The XS
  implementation of Hardened JavaScript is a completely separate implementation from the SES shim
  used by web-based Challenge."* It runs on the **ESP32-S3 microcontroller** (Moddable Six) —
  Hardened JS on a resource-constrained embedded target.
- Agoric (VERIFIED): *"Moddable's XS JavaScript engine is providing high integrity execution of smart
  contracts for Agoric"* — i.e. XS is the production SES engine behind Agoric, and the origin of the
  eval-restricted precompiled-module path doc 05 §F3 relies on.

So XS's SES support is **native and VERIFIED** (in-engine `lockdown` + `Compartment`, no shim) — the
opposite of the StarlingMonkey situation (§2). XS's footprint edge is real too: it is a
microcontroller-class engine (the SES shim doc 05 cites even added *XS-compatibility* work, SES
1.6.0), versus StarlingMonkey's ~8 MB SpiderMonkey embedding.

### F5 — The two facts do not combine: XS's native SES lives on the *wrong* wasm substrate

The trap to avoid: XS *has* native SES (F4) **and** XS *runs* in wasm (F1/F2), so it is tempting to
conclude "XS gives us native SES in a component." It does not — because the wasm where XS runs today
(Emscripten/browser, F1) is **not** the Component-Model substrate where the SES facet needs to live
(F3 ABSENT). Native SES + browser-wasm ≠ native SES + Component-Model-component. The two verified
facts are on different substrates and do not compose into the artifact baseAgent needs.

---

## 2. StarlingMonkey vs XS as the SES-in-component host

| Axis | **StarlingMonkey** (via componentize-js) | **XS** (Moddable) |
|---|---|---|
| **Component Model / WASI-0.2 target** | **VERIFIED** — first-class WASI build; emits Component-Model components; production users (Fastly Compute, Fermyon Spin) — doc 05 §F1 | **ABSENT** (F3) — only Emscripten/browser wasm (F1) + experimental tools build (F2); no WASI/CM |
| **SES support** | **UNVERIFIED** — SpiderMonkey supports the SES *shim* (doc 05 §F2), and StarlingMonkey *is* SpiderMonkey, but StarlingMonkey adds host builtins (fetch, WASI event loop, Streams) that `lockdown()` must tame, and **no in-component `lockdown()` demonstration was found** | **VERIFIED, native** (F4) — in-engine `lockdown()` + `Compartment`, separate from the shim; Agoric-grade |
| **SES packaging** | `ses` npm shim atop the engine; if eval is restricted, the **no-eval precompiled path** (doc 05 §F3) — itself the path XS/Agoric originated | Built in; no shim, no eval-restriction concern (Compartment is in-engine) |
| **Footprint** | ~8 MB per JS component (doc 05 §F6) | Microcontroller-class engine; but its **CM/WASI wasm footprint is unmeasured because that target does not exist** (F3) |
| **Toolchain maturity for baseAgent** | Mature, on-target: `componentize-js` / `jco` / `wac` / `wasmtime` (the exact chain the prototypes use) | SES mature natively; **CM/wasm path does not exist** — would need an engine port (feasibility UNVERIFIED) |
| **eval stance** | UNVERIFIED-1 (doc 05 §F3) — but not a blocker (no-eval path exists) | N/A — Compartment is native, eval-restriction is moot |

### Verdict — which is the better SES-in-component host, and under what conditions

**Today, StarlingMonkey is the only *known/documented* viable SES-in-a-Component-Model host — by
default, not by merit.** It wins on the one axis that gates everything else: it is the only
*documented* candidate that actually targets WASI 0.2 / the Component Model (F3 ABSENT for XS —
absence-of-evidence from the search, not proof no other host exists). SES would ride in as the `ses`
npm shim on StarlingMonkey via componentize-js, using the no-eval precompiled path if eval is
restricted. **But its SES support is UNVERIFIED** and stays that way this session (see §3).

**XS is the better SES *engine* on the merits** — native `lockdown()`/`Compartment` (VERIFIED),
tiny, Agoric-proven, no eval-restriction concern, no 8 MB SpiderMonkey — **but it is not a
SES-in-*component* host at all today**, because it has no Component-Model/WASI wasm target (F3).
Its wasm story is browser/Emscripten only and experimental (F1/F2), which does not help baseAgent's
composition architecture.

**The condition that flips the verdict:** *if and only if* XS gains a WASI-0.2 / Component-Model
build (porting its Emscripten target to `wasm32-wasip2` + WIT bindings — feasibility **UNVERIFIED**,
likely non-trivial engine work), it would become the **superior** SES-in-component host: native SES
(no shim, no residual §3 risk), no eval concern, and a far smaller footprint than StarlingMonkey's
~8 MB. Absent that port, **StarlingMonkey is the only option, and baseAgent must treat SES-on-it as a
prototype target, not a settled capability.**

Recommendation for baseAgent's JS anchor: **prototype SES on StarlingMonkey now** (the doc 05 §4 /
Track-A `ses-lockdown-component` prototype settles the residual either way), and **track XS's
WASI/Component-Model status** as the higher-quality-but-not-yet-available alternative. Do not assume
XS is a drop-in; it is not, until B (§0) exists.

---

## 3. Residuals (honest — not closed by assertion)

- **[UNVERIFIED-2 → RESOLVED, negatively]** *Is XS available as a wasm component runtime?* **No** —
  XS-in-wasm is **real** (Emscripten/browser + experimental tools, F1/F2) but **XS-as-a-WASI-0.2 /
  Component-Model component is ABSENT** (F3). The doc 05 §F4 residual is settled: XS is not, today, a
  substitute for StarlingMonkey on the composition target. (This closes the *question*; it does not
  make XS available.)
- **[UNVERIFIED — CARRIED FORWARD] SES-on-StarlingMonkey.** SpiderMonkey supports the SES shim, but
  **no demonstration of `lockdown()` succeeding inside a StarlingMonkey/componentize-js component was
  found**, and StarlingMonkey's added host builtins (fetch, WASI event loop, Streams) must be tamed
  by lockdown (doc 05 §F2 PARTIAL, §F3 UNVERIFIED-1). This residual is **unchanged by this
  investigation** and remains the doc 05 / Track-A `ses-lockdown-component` prototype's job.
- **[UNVERIFIED] XS → Component-Model port feasibility.** Whether XS's Emscripten wasm build can be
  re-targeted to `wasm32-wasip2` + WIT is not established here; it is engine work, and asserting it
  is easy would be dishonest.
- **[SCOPE — inherited from doc 04 §4] Native SES is single-realm, cooperative-JS confinement.**
  Whichever engine hosts it, SES's Compartments share hardened intrinsics and confine *cooperative*
  JS within one realm — they do **not** confine cross-language adversarial code. So the engine choice
  governs only the *JS anchor's inner* reinforcement; the **cross-language enforcement site remains
  the WIT-resource exporter (doc 05 §F5), independent of XS-vs-StarlingMonkey.** The engine question
  is real but subordinate to the composition question.
- **[SCOPE] Absence-of-evidence, not proof.** F3 is "not found in a 2026-08-27 search," not "proven
  impossible." A future XS Component-Model build would reopen the comparison in XS's favour (§2).

---

## 4. What this changes for doc 05

- §F4 [UNVERIFIED-2] can be **updated to RESOLVED (negative)**: XS-in-wasm is real but not on the
  Component-Model target; XS is the better SES engine but not an available SES-in-component host
  today. StarlingMonkey is the only *known* viable host, with its SES support still UNVERIFIED.
- §F2/§F3 residual (SES-on-StarlingMonkey) is **unchanged and carried** — this report does not settle
  it; the `ses-lockdown-component` prototype does.
- The engine choice is confirmed **subordinate** to the §F5 enforcement-site finding: SES/engine is
  the JS anchor's *inner* reinforcement; cross-language POLA rests on the WIT-resource exporter
  regardless of which JS engine the anchor uses.

## 5. Sources (verbatim fetch 2026-08-27; NOT added to the bibliography)

Listed here with status per the task guardrail (no `.bib` edit). Existing keys `ComponentizeJS`,
`StarlingMonkey`, `Ses` (doc 05, VERIFIED) already cover the StarlingMonkey/SES side.

- **Moddable FAQ** — <https://www.moddable.com/faq> — VERIFIED: "the Moddable SDK runs in
  WebAssembly"; XS ES2021 conformance; embedded/size focus.
- **Moddable `documentation/devices/wasm.md`** —
  <https://github.com/Moddable-OpenSource/moddable/blob/public/documentation/devices/wasm.md> —
  VERIFIED: Emscripten-based browser `wasm` simulator; no WASI/CM/WIT.
- **`phoddie/runmod` `wasmtools.md`** —
  <https://github.com/phoddie/runmod/blob/master/wasmtools.md> — VERIFIED: XS compiler/linker + tools
  as an *experimental* wasm build; no WASI/CM.
- **Hardened JavaScript — Embedded Challenge** — <https://hardenedjs.org/challenge/embedded/> —
  VERIFIED: "XS implements Hardened JavaScript natively … including `lockdown()` and the
  `Compartment` class"; separate from the SES shim; runs on ESP32-S3.
- **Moddable — Agoric customer story** — <https://www.moddable.com/agoric> — VERIFIED: XS provides
  high-integrity smart-contract execution for Agoric.
- **ComponentizeJS (Bytecode Alliance)** — <https://github.com/bytecodealliance/ComponentizeJS> —
  VERIFIED (corroborates doc 05): StarlingMonkey embedding, first-class WASI, ~8 MB, per-component
  isolation.
- **XS-as-WASI/Component-Model search** — multiple Component-Model language-support inventories,
  2026-08-27 — **ABSENT**: XS not listed among Component-Model JS toolchains (componentize-js /
  StarlingMonkey is the JS path).

---

*End of investigation. Closes doc 05 §F4 [UNVERIFIED-2] (negatively), carries the
SES-on-StarlingMonkey [UNVERIFIED] residual forward, and confirms the engine choice is subordinate to
the §F5 enforcement-site finding. Authors no engine port, binding, or reference implementation
(guardrail HARD STOP). Nothing compiled or run in-session.*
