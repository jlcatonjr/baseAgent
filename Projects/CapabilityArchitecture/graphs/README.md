# Architecture graphs (source + rendered)

Directed graphs for `../14-architecture-graphs-and-integration.md`. **The `.dot` files are the
authoritative source**; the `.svg`/`.png` are rendered outputs.

| Graph | Source | Rendered |
|---|---|---|
| G1 — two confinement planes | `G1-two-planes.dot` | `G1-two-planes.svg` / `.png` |
| G2 — four-layer confinement stack | `G2-layer-stack.dot` | `G2-layer-stack.svg` / `.png` |
| G3 — capability enforcement flow | `G3-capability-flow.dot` | `G3-capability-flow.svg` / `.png` |
| G4 — multi-language ports | `G4-language-ports.dot` | `G4-language-ports.svg` / `.png` |

Doc 14 also embeds the same graphs as inline **mermaid** (renders natively in the IDE/GitHub); the
mermaid and these SVGs encode the same graph.

## Re-render

```bash
cd Projects/CapabilityArchitecture/graphs
for g in G1-two-planes G2-layer-stack G3-capability-flow G4-language-ports; do
  dot -Tsvg "$g.dot" -o "$g.svg"
  dot -Tpng -Gdpi=110 "$g.dot" -o "$g.png"
done
```

## Why Graphviz `dot`, not a browser renderer

These were rendered with Graphviz `dot` (a self-contained binary), **not** mermaid-cli or Playwright.
The live operating-team Seatbelt sandbox (`../../../docs/runbooks/os-enforced-confinement-macos.md`)
blocks headless-browser launch: chromium's mach-port bootstrap is denied, so `mmdc` times out
waiting for its WS endpoint and Playwright chromium cannot start. `dot` needs no browser and renders
under the sandbox. Rendered outputs were validated by reading the PNGs. (Regenerating in an
unconfined session could instead render the mermaid via `mmdc` if identical SVGs are preferred.)
