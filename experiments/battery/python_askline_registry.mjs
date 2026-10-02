// experiments/battery/python_askline_registry.mjs — the python-askline substrate entries (P0-PY-ASK, P0-NAMES).
//
// This is a STAGING registry. It has the same shape as NATIVE_AUGMENTED in native_augmented_host.mjs
// ({ cmd, pre, args } per seam). That file is owned by another session, so this entry is NOT merged there
// yet: the orchestrator folds `PYTHON_ASKLINE_AUGMENTED["python-askline"]` into NATIVE_AUGMENTED later, as
// one key, with no other change. Until then, drivers that want python-askline import it from here.
//
// The substrate is `python-askline` (CPython running models/ask_entry.py over the stdio ASK protocol). It is
// distinct from `python-native` (run_inloop.py, manifest :15-24), which mediates in-process and
// builds its own prompts. dga is absent: it is BLOCKED on P0-PY-DGA-SEAM and DEFERRED by the operator.
// Sugarscape runs `--config ports` (n=400, 50x50; the driver passes --steps 40 per the D7 pin), the canonical
// cross-language config. Certification against run_inloop.py uses `--config inloop` instead (see
// experiments/battery/test_python_askline.mjs).
//
// `cmd` is the host "python3" on PATH (its exact version is recorded per run, from sys.version, in the comparison
// report's provenance.python3). The in-guest leg embeds CPython 3.14.0 (componentize-py 0.25.1;
// wasm/python/BUILD.md §1; read back from the component as provenance.embeddedSysVersion). Exact equality of the two
// legs is the evidence that any patch-version difference did not matter for the compared runs.
export const PYTHON_ASKLINE_AUGMENTED = {
  "python-askline": {
    schelling:  { cmd: "python3", pre: ["models/ask_entry.py"], args: ["--seam", "schelling"] },
    sugarscape: { cmd: "python3", pre: ["models/ask_entry.py"], args: ["--seam", "sugarscape", "--config", "ports"] },
    zi:         { cmd: "python3", pre: ["models/ask_entry.py"], args: ["--seam", "zi"] },
  },
};
