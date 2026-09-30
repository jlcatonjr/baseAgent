// pg-ses.mjs — SES-HARDENED entry for the public-goods translation (Endo.js managed-ocap layer).
//
// Mirrors ports/endojs/harden.mjs: import "ses" installs lockdown/harden as globals, lockdown()
// freezes all shared intrinsics, and only THEN do we dynamic-import pg.mjs so every core/model
// module (and maybeHarden) evaluates inside the already-locked realm. ES static imports run before
// any statement, so lockdown() cannot sit between static imports — the dynamic import is required.
//
// Run:  node pg-ses.mjs [replay|rule]   (pg.mjs reads process.argv[2]).
// Gate P3 (05 §5): stderr shows sesActive()=true and stdout is identical to the Python reference.
// Requires `ses` installed in THIS directory's node_modules (npm ci --ignore-scripts).

import "ses"; // installs globalThis.lockdown and globalThis.harden

lockdown({
  errorTaming: "unsafe",
  stackFiltering: "verbose",
  overrideTaming: "severe",
});

// Load the app inside the hardened realm. pg.mjs's maybeHarden now resolves to the real harden,
// so every capability/view it mints is transitively frozen, and sesActive() reports true.
await import("./pg.mjs");
