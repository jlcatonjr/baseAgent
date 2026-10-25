# API explorer

[Open the explorer :material-arrow-right:](explorer/index.html){ .md-button .md-button--primary }

The explorer is a single page that runs entirely in your browser. It has three parts.

**API browser.** Every public name, searchable and filterable by package and kind, with its signature, docstring and
source. It reads `explorer/api.json`, which the same generator that writes the [API reference](api-reference/index.md)
produces, and both are rebuilt in the same build.

**Endowment playground.** Build an agent's endowment from a menu of capabilities, then reach for one. A capability that
was not granted throws `CapabilityError`, with the message the core produces. Augment the endowment and see that the
original is unchanged.

**Schelling model.** Run Schelling's segregation model on the Endo.js core. Set the threshold, density, number of
groups and seed; step or play; see how segregation changes from its starting value under random placement. Click an
agent to see exactly what it was granted, and see its reach for the grid refused.

Both playgrounds call the real Endo.js port (`ports/endojs/core/` and `ports/endojs/models/schelling.mjs`), not a
re-implementation. The one exception is the endowment playground's `model` capability: the Endo.js port has no
`CapabilityManager`, so that handle is a stand-in the page makes, and is labelled so.

!!! info "Limits"
    The explorer runs without SES `lockdown()`, so it shows closure-captured capabilities, not the hardened realm. It
    runs only the Endo.js port; the Python reference is documented in the API browser but not executed. Schelling's
    results here use the Endo.js PRNG, so they match the port's own runs, not Python's bit for bit.
