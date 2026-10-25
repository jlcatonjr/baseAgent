# WIT interface

The language-neutral interface every port realizes, in WebAssembly Interface Types. A plain agent's world imports
`locale`, `rng` and `market`; an augmented agent's world adds `model-access`, which is the whole difference between
them. A third world, `firm-agent`, imports `firm` and `rng`. [Ports](../ports.md) explains how each language enforces it. Included verbatim from `wit/baseagent-abm.wit`.

```wit
--8<-- "wit/baseagent-abm.wit"
```
