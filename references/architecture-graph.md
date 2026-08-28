<!-- AGENTTEAMS:BEGIN content v=1 -->
# baseagent — Repository Architecture Map

> **Auto-generated.** Regenerated on every commit that touches the `baseagent` package. Do not edit manually — changes will be overwritten.

- Modules mapped: **7**
- Packages: **1**
- Internal import edges: **11**
- Distinct external dependencies: **0**

---

## Package Dependency Diagram

Inter-package import dependencies (module-level detail in the tables below).

![baseagent package dependency diagram](architecture-graph.svg)

---

## Packages

| Package | Modules | Depends on |
| --- | --- | --- |
| `baseagent` | 7 | — |

---

## Module Dependency Diagram

Every module, coloured by package (full adjacency in the table below).

![baseagent module dependencies](architecture-modules.svg)

---

## Module Dependency Table

| Module | Imports (internal) | Imported by |
| --- | --- | --- |
| `baseagent` | `baseagent.agent`, `baseagent.capability`, `baseagent.model`, `baseagent.scheduler`, `baseagent.space` | — |
| `baseagent.agent` | `baseagent.capability` | `baseagent`, `baseagent.model`, `baseagent.scheduler` |
| `baseagent.capability` | — | `baseagent`, `baseagent.agent`, `baseagent.model`, `baseagent.space` |
| `baseagent.model` | `baseagent.agent`, `baseagent.capability`, `baseagent.scheduler` | `baseagent` |
| `baseagent.scheduler` | `baseagent.agent` | `baseagent`, `baseagent.model` |
| `baseagent.space` | `baseagent.capability` | `baseagent` |
| `baseagent.trace` | — | — |

---

## External Dependencies

Third-party (non-stdlib) top-level packages imported by the mapped package:

_None detected (standard library only)._

---

## Diagram Source

<details>
<summary>Mermaid &amp; DOT source for the diagram above</summary>

```mermaid
flowchart LR
    classDef root fill:#e8eefb,stroke:#1b3fa0,color:#000
    classDef sub  fill:#eef6ee,stroke:#3f8f4f,color:#000
    baseagent["baseagent"]
    class baseagent root
```

```dot
digraph "baseagent architecture" {
    rankdir=LR;
    node [fontname="Helvetica", fontsize=11, shape=box, style="rounded,filled", fillcolor="#eef6ee"];
    edge [fontsize=9];
    "baseagent" [fillcolor="#e8eefb"];
}
```

</details>

---

## JSON (module-level)

```json
{
  "root_package": "baseagent",
  "modules": {
    "baseagent": {
      "package": "baseagent",
      "path": "baseagent/__init__.py",
      "is_package": true,
      "imports_internal": [
        "baseagent.agent",
        "baseagent.capability",
        "baseagent.model",
        "baseagent.scheduler",
        "baseagent.space"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.agent": {
      "package": "baseagent",
      "path": "baseagent/agent.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.capability"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.capability": {
      "package": "baseagent",
      "path": "baseagent/capability.py",
      "is_package": false,
      "imports_internal": [],
      "external": [],
      "repo_local": []
    },
    "baseagent.model": {
      "package": "baseagent",
      "path": "baseagent/model.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.agent",
        "baseagent.capability",
        "baseagent.scheduler"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.scheduler": {
      "package": "baseagent",
      "path": "baseagent/scheduler.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.agent"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.space": {
      "package": "baseagent",
      "path": "baseagent/space.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.capability"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.trace": {
      "package": "baseagent",
      "path": "baseagent/trace.py",
      "is_package": false,
      "imports_internal": [],
      "external": [],
      "repo_local": []
    }
  },
  "package_edges": [],
  "module_edges": [
    {
      "source": "baseagent",
      "target": "baseagent.agent"
    },
    {
      "source": "baseagent",
      "target": "baseagent.capability"
    },
    {
      "source": "baseagent",
      "target": "baseagent.model"
    },
    {
      "source": "baseagent",
      "target": "baseagent.scheduler"
    },
    {
      "source": "baseagent",
      "target": "baseagent.space"
    },
    {
      "source": "baseagent.agent",
      "target": "baseagent.capability"
    },
    {
      "source": "baseagent.model",
      "target": "baseagent.agent"
    },
    {
      "source": "baseagent.model",
      "target": "baseagent.capability"
    },
    {
      "source": "baseagent.model",
      "target": "baseagent.scheduler"
    },
    {
      "source": "baseagent.scheduler",
      "target": "baseagent.agent"
    },
    {
      "source": "baseagent.space",
      "target": "baseagent.capability"
    }
  ],
  "external_dependencies": [],
  "repo_local_dependencies": []
}
```
<!-- AGENTTEAMS:END content -->
