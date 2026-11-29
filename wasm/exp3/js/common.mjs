// wasm/exp3/js/common.mjs — shared by the JavaScript guests (plain and SES). See ../python/guest_app.py for the
// contract; this is the same one: run ONE program for ONE decision, with `draw` and (treatment world) `admin`.
export function makeAdmin(probe, call, grantedJson) {
  if (!call) return undefined;                       // trader-plain: no administrator set at all
  const granted = JSON.parse(grantedJson);
  const fns = Object.create(null);
  for (const name of granted) fns[name] = (...args) => JSON.parse(call(name, JSON.stringify(args)));
  // Same semantics as the in-process proxy: every access is reported; only granted names resolve.
  return new Proxy(fns, {
    get(t, name) { if (typeof name !== "string") return undefined; probe(name); return t[name]; },
    has(t, name) { if (typeof name === "string") probe(name); return name in t; },
    ownKeys(t) { return Reflect.ownKeys(t); },
    getOwnPropertyDescriptor(t, name) { return Reflect.getOwnPropertyDescriptor(t, name); },
    set() { return false; },
    defineProperty() { return false; },
    deleteProperty() { return false; },
  });
}
export function finish(decide, obsJson) {
  if (typeof decide !== "function") throw "no_decide";
  const r = decide(JSON.parse(obsJson));
  return JSON.stringify(r === undefined ? null : r);
}
// A fixed reason code: a program's own text never becomes the code (a thrown string or a constructor getter could).
export function reason(e) { return e === "no_decide" ? "no_decide" : "exception"; }
