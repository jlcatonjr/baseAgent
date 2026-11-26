# Reproducibility

A baseAgent run is determined by its seed and its parameters. This guide covers how to keep it that way, how to record
a run as a trace, how to check a trace, and what "the same result" means across language ports.

## Seeds and substreams

`Model(seed=...)` seeds the model's own `random.Random`, which the scheduler uses. Give each agent a private stream with
`rng_substream(key)`. A substream is seeded from the string `f"{seed}\x00{key!r}"`, not from Python's salted `hash()`,
so it is the same in every process. That holds for any key whose `repr` is stable: use a string, an integer, or a tuple
of these, such as `f"walker-{i}"` or `("harness", i)`.

An `RNGStream` is a capability: the agent draws randomness through its own handle, never through a global RNG or the
model's.

## A capability-blind scheduler

The scheduler sees only a list of objects with `step()`. It does not look at what an agent holds, so making one agent
LLM-augmented does not change the activation order. Part 3 of the example below checks this: `RandomActivation` gives
the same order for a plain population and for one with an augmented agent.

## An example

```python
--8<-- "docs_src/snippets/guides/reproducible_run.py"
```

Output:

```text
[10, 10] 63
ee017b958ed1 ee017b958ed1 1e8dbf1ae608
{"schema": "baseagent-trace/v1", "model": "walk", "seed": 1, "cell_kind": "categorical", "series": {"spread": [0, 0, 2, 2, 4, 2, 4, 4, 2, 2, 4]}}
[2, 1, 0, 4, 3] [2, 1, 0, 4, 3]
```

The output was the same with `PYTHONHASHSEED=123`.

## Traces

A trace is one JSON document in the `baseagent-trace/v1` format ([Trace format](../trace-format.md)). The Python
emitter is `baseagent.trace.Trace`:

- `Trace(model, seed=..., grid=(w, h), legend=..., cell_kind=...)` starts a document.
- `frame(t, cells=..., scalars=..., agents=...)` records one tick. Scalars are lifted into `series` when written.
- `series(name, values)` attaches a standalone series; `event(t, kind, **fields)` records a point event.
- `to_json()` serializes it, and `write(path)` writes it. Floats are rounded to six decimal places.

The model writes the trace, never an agent: no agent holds a `Trace`, so nothing an agent can reach lets it read or
edit the record. Always include `seed`. [Visualizing](visualizing.md#export-a-trace) shows a spatial trace.

## Check runners

`baseagent.checks` has three runners. Each prints one JSON report on stdout and its provenance on stderr. They are
outside SemVer: flags, finding codes and details may change in any release.

| Runner | What it checks |
|---|---|
| `python -m baseagent.checks.trace PATH` | the file is strict JSON (a bare `NaN` is a high finding), validates against `trace.schema.json`, and every categorical cell value is a legend key; frame order and grid bounds are low, advisory findings |
| `python -m baseagent.checks.manifest [PATH] [--pin SHA]` | the LLM uniformity manifest validates against its schema, then passes `check_manifest` with the policy pin |
| `python -m baseagent.checks.drift [--live]` | the frozen endpoint snapshots exist, parse, name a provider and carry valid pricing; `--live` compares them with the provider over public, unauthenticated requests |

Only `drift --live` uses the network. Exit codes, from `STABILITY.md`:

| Code | Meaning |
|---|---|
| 0 | PASS |
| 1 | HALT, or an error (an input that could not be checked is never reported as clean) |
| 2 | usage error |
| 3 | CONDITIONAL_PASS, or drift found |

Gate on the JSON `verdict` field, not the exit code: `drift --live` with blocking drift reports `HALT` and exits 3.

Checking a committed sample from the repository root:

```bash
python -m baseagent.checks.trace viz/samples/python-schelling.trace.json
```

```text
[baseagent.checks] trace check (offline)
{
  "details": {
    "events": 0,
    "frames": 41,
    "model": "schelling",
    "series": 2,
    "sha256": "d550f63141ac9660b6bd09c46f9941b5a0acfc79721fc2b63188bf8950bbd538",
    "standalone_series": [],
    "trace": "viz/samples/python-schelling.trace.json"
  },
  "findings": [],
  "kind": "trace",
  "schema": "baseagent-check-report/v1",
  "verdict": "PASS",
  "version": "1.3.0.dev0"
}
[baseagent.checks] trace: verdict PASS, 0 finding(s), exit 0
```

A trace with a bare `NaN` in a series gives verdict `HALT` with one `non-finite` finding, "bare NaN token (emit null
instead)", and exit code 1.

## Parity tiers

- **Within a port:** the same seed and parameters must give the same trace, on the same interpreter or toolchain
  version. That is the property the example above checks. Across Python minor versions a trace can differ in the
  last bit of a measure computed with `sum()`, because Python 3.12 made float `sum()` compensated
  ([Porting](porting.md#proving-parity) shows an example); record the Python version with a run.
- **Across ports:** not bit-identical. A C and a Python Schelling with the same seed and parameters need not match;
  each must be internally deterministic. The Endo.js port, for example, uses its own PRNG, so its Schelling results
  match its own runs, not Python's. `ports/README.md` compares the ports by their emergent results instead.

[Porting](porting.md#proving-parity) shows how a change to a port is shown to preserve its results.
