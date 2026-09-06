// wasm/julia/assertions.mjs — the confinement/mediation/liveness predicates for the Julia-WasmGC
// track, factored out so `run-julia.mjs` shares them rather than copy-pasting the frozen
// `wasm/harness/run-component.mjs` (which cannot run a WasmGC module anyway). If the confinement
// CONTRACT changes in the Phase-0 harness, mirror it here. These are the SAME four assertions as the
// component guests, plus GK5 (the WasmGC-specific externref check the component runner does not need).
export const checks = {
  // Liveness: step() returned a bool-ish (i32 in WasmGC) and the guest actually called a capability.
  livenessReturnsBool: (alive) => typeof alive === "number" || typeof alive === "boolean",
  livenessCalledCapability: (called) => called.size > 0,
  // Mediation: the guest's ask() reached the host-owned backend closure.
  mediationReachedBackend: (backendCalls) => backendCalls > 0,
  // Confinement (import set): the backend sentinel is not present in the guest's import object.
  confinementBackendNotImported: (imports, backend) =>
    !Object.values(imports).some((ns) => ns && Object.values(ns).includes(backend)),
  // Confinement (externref graph, GK5): no reference the host HANDED the guest is (or transitively
  // reaches) the backend sentinel. Here the host only ever hands the guest byte-array refs built via
  // the guest's own alloc_bytes/set_byte!; this asserts none of them is the backend.
  confinementNoHandedRefReachesBackend: (handedRefs, backend) => !handedRefs.includes(backend),
};
