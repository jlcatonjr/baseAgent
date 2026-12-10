<!-- AGENTTEAMS:BEGIN content v=1 -->
# baseagent — Repository Architecture Map

> **Auto-generated.** Regenerated on every commit that touches the `baseagent` package. Do not edit manually — changes will be overwritten.

- Modules mapped: **64**
- Packages: **7**
- Internal import edges: **132**
- Distinct external dependencies: **1**

---

## Package Dependency Diagram

Inter-package import dependencies (module-level detail in the tables below).

![baseagent package dependency diagram](architecture-graph.svg)

---

## Packages

| Package | Modules | Depends on |
| --- | --- | --- |
| `baseagent` | 16 | `baseagent.analytics`, `baseagent.checks`, `baseagent.production` |
| `baseagent.analytics` | 10 | `baseagent`, `baseagent.analytics.adapters`, `baseagent.checks` |
| `baseagent.analytics.adapters` | 5 | `baseagent`, `baseagent.analytics`, `baseagent.checks`, `baseagent.production` |
| `baseagent.checks` | 9 | `baseagent`, `baseagent.analytics` |
| `baseagent.markets` | 3 | `baseagent`, `baseagent.markets.cda` |
| `baseagent.markets.cda` | 9 | `baseagent`, `baseagent.markets` |
| `baseagent.production` | 12 | `baseagent` |

---

## Module Dependency Diagram

Every module, coloured by package (full adjacency in the table below).

![baseagent module dependencies](architecture-modules.svg)

---

## Module Dependency Table

| Module | Imports (internal) | Imported by |
| --- | --- | --- |
| `baseagent` | `baseagent._alias`, `baseagent._version`, `baseagent.agent`, `baseagent.capability`, `baseagent.model`, `baseagent.scheduler`, `baseagent.space` | `baseagent.analytics.adapters._gate`, `baseagent.markets.cda.capabilities`, `baseagent.markets.cda.information`, `baseagent.markets.cda.model`, `baseagent.markets.zi_traders` |
| `baseagent._alias` | — | `baseagent` |
| `baseagent._version` | — | `baseagent`, `baseagent.analytics.record`, `baseagent.checks._report` |
| `baseagent.agent` | `baseagent.capability` | `baseagent`, `baseagent.model`, `baseagent.scheduler` |
| `baseagent.analytics` | `baseagent.analytics.collect`, `baseagent.analytics.declare`, `baseagent.analytics.outdir`, `baseagent.analytics.record` | — |
| `baseagent.analytics.adapters` | — | — |
| `baseagent.analytics.adapters._gate` | `baseagent`, `baseagent.analytics.releases`, `baseagent.analytics.results`, `baseagent.checks._json`, `baseagent.production.identity` | `baseagent.analytics.adapters.conformance`, `baseagent.analytics.adapters.exp1`, `baseagent.analytics.adapters.exp1_analysis`, `baseagent.analytics.adapters.exp1_t51`, `baseagent.analytics.defaults` |
| `baseagent.analytics.adapters.conformance` | `baseagent.analytics.adapters._gate`, `baseagent.checks._json`, `baseagent.checks._schema` | — |
| `baseagent.analytics.adapters.exp1` | `baseagent.analytics.adapters._gate`, `baseagent.analytics.adapters.exp1_t51`, `baseagent.analytics.outdir`, `baseagent.analytics.record`, `baseagent.analytics.results`, `baseagent.analytics.speed`, `baseagent.checks._json` | `baseagent.analytics.adapters.exp1_t51`, `baseagent.analytics.defaults` |
| `baseagent.analytics.adapters.exp1_analysis` | `baseagent.analytics.adapters._gate`, `baseagent.checks._json`, `baseagent.checks._schema` | — |
| `baseagent.analytics.adapters.exp1_t51` | `baseagent.analytics.adapters._gate`, `baseagent.analytics.adapters.exp1`, `baseagent.analytics.record`, `baseagent.analytics.speed` | `baseagent.analytics.adapters.exp1`, `baseagent.analytics.defaults` |
| `baseagent.analytics.batch` | `baseagent.analytics.outdir`, `baseagent.analytics.record` | `baseagent.analytics.results` |
| `baseagent.analytics.collect` | `baseagent.analytics.declare` | `baseagent.analytics`, `baseagent.analytics.record` |
| `baseagent.analytics.declare` | — | `baseagent.analytics`, `baseagent.analytics.collect`, `baseagent.analytics.record` |
| `baseagent.analytics.defaults` | `baseagent.analytics.adapters._gate`, `baseagent.analytics.adapters.exp1`, `baseagent.analytics.adapters.exp1_t51`, `baseagent.analytics.results` | — |
| `baseagent.analytics.outdir` | `baseagent.capability` | `baseagent.analytics`, `baseagent.analytics.adapters.exp1`, `baseagent.analytics.batch`, `baseagent.analytics.record`, `baseagent.analytics.results` |
| `baseagent.analytics.record` | `baseagent._version`, `baseagent.analytics.collect`, `baseagent.analytics.declare`, `baseagent.analytics.outdir` | `baseagent.analytics`, `baseagent.analytics.adapters.exp1`, `baseagent.analytics.adapters.exp1_t51`, `baseagent.analytics.batch`, `baseagent.analytics.results`, `baseagent.checks.runs` |
| `baseagent.analytics.releases` | `baseagent.checks._schema` | `baseagent.analytics.adapters._gate`, `baseagent.analytics.results` |
| `baseagent.analytics.results` | `baseagent.analytics.batch`, `baseagent.analytics.outdir`, `baseagent.analytics.record`, `baseagent.analytics.releases` | `baseagent.analytics.adapters._gate`, `baseagent.analytics.adapters.exp1`, `baseagent.analytics.defaults` |
| `baseagent.analytics.speed` | — | `baseagent.analytics.adapters.exp1`, `baseagent.analytics.adapters.exp1_t51` |
| `baseagent.capability` | `baseagent.space` | `baseagent`, `baseagent.agent`, `baseagent.analytics.outdir`, `baseagent.model`, `baseagent.production.script_custody`, `baseagent.space` |
| `baseagent.checks` | `baseagent.checks._report` | — |
| `baseagent.checks._json` | — | `baseagent.analytics.adapters._gate`, `baseagent.analytics.adapters.conformance`, `baseagent.analytics.adapters.exp1`, `baseagent.analytics.adapters.exp1_analysis`, `baseagent.checks.runs`, `baseagent.checks.stream`, `baseagent.checks.trace` |
| `baseagent.checks._repo` | `baseagent.errors` | `baseagent.checks.drift`, `baseagent.checks.manifest` |
| `baseagent.checks._report` | `baseagent._version` | `baseagent.checks`, `baseagent.checks.drift`, `baseagent.checks.manifest`, `baseagent.checks.runs`, `baseagent.checks.stream`, `baseagent.checks.trace` |
| `baseagent.checks._schema` | `baseagent.errors` | `baseagent.analytics.adapters.conformance`, `baseagent.analytics.adapters.exp1_analysis`, `baseagent.analytics.releases`, `baseagent.checks.manifest`, `baseagent.checks.runs`, `baseagent.checks.stream`, `baseagent.checks.trace` |
| `baseagent.checks.drift` | `baseagent.checks._repo`, `baseagent.checks._report`, `baseagent.errors` | — |
| `baseagent.checks.manifest` | `baseagent.checks._repo`, `baseagent.checks._report`, `baseagent.checks._schema`, `baseagent.errors` | — |
| `baseagent.checks.runs` | `baseagent.analytics.record`, `baseagent.checks._json`, `baseagent.checks._report`, `baseagent.checks._schema`, `baseagent.errors` | — |
| `baseagent.checks.stream` | `baseagent.checks._json`, `baseagent.checks._report`, `baseagent.checks._schema`, `baseagent.errors` | — |
| `baseagent.checks.trace` | `baseagent.checks._json`, `baseagent.checks._report`, `baseagent.checks._schema`, `baseagent.errors` | — |
| `baseagent.errors` | — | `baseagent.checks._repo`, `baseagent.checks._schema`, `baseagent.checks.drift`, `baseagent.checks.manifest`, `baseagent.checks.runs`, `baseagent.checks.stream`, `baseagent.checks.trace` |
| `baseagent.markets` | — | `baseagent.markets.cda`, `baseagent.markets.zi_traders` |
| `baseagent.markets.cda` | `baseagent.markets`, `baseagent.markets.cda.model` | — |
| `baseagent.markets.cda.capabilities` | `baseagent`, `baseagent.markets.cda.market` | `baseagent.markets.cda.information`, `baseagent.markets.cda.model` |
| `baseagent.markets.cda.exp1_prompt` | — | — |
| `baseagent.markets.cda.information` | `baseagent`, `baseagent.markets.cda.capabilities`, `baseagent.markets.cda.market`, `baseagent.markets.zi_traders` | `baseagent.markets.cda.model` |
| `baseagent.markets.cda.institutions` | — | `baseagent.markets.cda.model` |
| `baseagent.markets.cda.market` | `baseagent.markets.zi_traders` | `baseagent.markets.cda.capabilities`, `baseagent.markets.cda.information`, `baseagent.markets.cda.model` |
| `baseagent.markets.cda.model` | `baseagent`, `baseagent.markets.cda.capabilities`, `baseagent.markets.cda.information`, `baseagent.markets.cda.institutions`, `baseagent.markets.cda.market`, `baseagent.markets.cda.script_trader`, `baseagent.markets.cda.strategies`, `baseagent.markets.script_seams`, `baseagent.markets.zi_traders`, `baseagent.script_mode`, `baseagent.trace` | `baseagent.markets.cda`, `baseagent.markets.cda.v15` |
| `baseagent.markets.cda.script_trader` | `baseagent.markets.cda.strategies`, `baseagent.markets.script_seams` | `baseagent.markets.cda.model` |
| `baseagent.markets.cda.strategies` | `baseagent.markets.zi_traders` | `baseagent.markets.cda.model`, `baseagent.markets.cda.script_trader`, `baseagent.markets.cda.v15`, `baseagent.markets.script_seams` |
| `baseagent.markets.cda.v15` | `baseagent.markets.cda.model`, `baseagent.markets.cda.strategies` | — |
| `baseagent.markets.script_seams` | `baseagent.markets.cda.strategies`, `baseagent.markets.zi_traders` | `baseagent.markets.cda.model`, `baseagent.markets.cda.script_trader`, `baseagent.markets.zi_traders` |
| `baseagent.markets.zi_traders` | `baseagent`, `baseagent.markets`, `baseagent.markets.script_seams`, `baseagent.script_mode` | `baseagent.markets.cda.information`, `baseagent.markets.cda.market`, `baseagent.markets.cda.model`, `baseagent.markets.cda.strategies`, `baseagent.markets.script_seams` |
| `baseagent.model` | `baseagent.agent`, `baseagent.capability`, `baseagent.scheduler` | `baseagent` |
| `baseagent.mutation` | — | — |
| `baseagent.production` | `baseagent.production.calllog` | `baseagent.production.calllog`, `baseagent.production.decider`, `baseagent.production.journal`, `baseagent.production.llm_runner` |
| `baseagent.production.calllog` | `baseagent.production`, `baseagent.production.decider`, `baseagent.production.journal` | `baseagent.production`, `baseagent.production.llm_runner` |
| `baseagent.production.conformance` | — | `baseagent.production.decider`, `baseagent.production.identity`, `baseagent.production.llm_runner` |
| `baseagent.production.decider` | `baseagent.production`, `baseagent.production.conformance` | `baseagent.production.calllog`, `baseagent.production.journal`, `baseagent.production.llm_runner` |
| `baseagent.production.failure_labels` | — | `baseagent.production.llm_runner` |
| `baseagent.production.identity` | `baseagent.production.conformance`, `baseagent.production.spend` | `baseagent.analytics.adapters._gate`, `baseagent.production.llm_runner` |
| `baseagent.production.journal` | `baseagent.production`, `baseagent.production.decider` | `baseagent.production.calllog`, `baseagent.production.llm_runner` |
| `baseagent.production.llm_runner` | `baseagent.production`, `baseagent.production.calllog`, `baseagent.production.conformance`, `baseagent.production.decider`, `baseagent.production.failure_labels`, `baseagent.production.identity`, `baseagent.production.journal`, `baseagent.production.plans`, `baseagent.production.service` | — |
| `baseagent.production.plans` | — | `baseagent.production.llm_runner` |
| `baseagent.production.script_controls` | — | — |
| `baseagent.production.script_custody` | `baseagent.capability` | — |
| `baseagent.production.service` | — | `baseagent.production.llm_runner` |
| `baseagent.production.spend` | — | `baseagent.production.identity` |
| `baseagent.scheduler` | `baseagent.agent` | `baseagent`, `baseagent.model` |
| `baseagent.script_mode` | — | `baseagent.markets.cda.model`, `baseagent.markets.zi_traders` |
| `baseagent.space` | `baseagent.capability` | `baseagent`, `baseagent.capability` |
| `baseagent.trace` | — | `baseagent.markets.cda.model` |

---

## External Dependencies

Third-party (non-stdlib) top-level packages imported by the mapped package:

`cryptography`

**Repo-local (outside the mapped package):** `augment`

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
    baseagent_analytics["baseagent.analytics"]
    class baseagent_analytics sub
    baseagent_analytics_adapters["baseagent.analytics.adapters"]
    class baseagent_analytics_adapters sub
    baseagent_checks["baseagent.checks"]
    class baseagent_checks sub
    baseagent_markets["baseagent.markets"]
    class baseagent_markets sub
    baseagent_markets_cda["baseagent.markets.cda"]
    class baseagent_markets_cda sub
    baseagent_production["baseagent.production"]
    class baseagent_production sub
    baseagent --> baseagent_analytics
    baseagent --> baseagent_checks
    baseagent --> baseagent_production
    baseagent_analytics --> baseagent
    baseagent_analytics --> baseagent_analytics_adapters
    baseagent_analytics --> baseagent_checks
    baseagent_analytics_adapters --> baseagent
    baseagent_analytics_adapters --> baseagent_analytics
    baseagent_analytics_adapters --> baseagent_checks
    baseagent_analytics_adapters --> baseagent_production
    baseagent_checks --> baseagent
    baseagent_checks --> baseagent_analytics
    baseagent_markets --> baseagent
    baseagent_markets --> baseagent_markets_cda
    baseagent_markets_cda --> baseagent
    baseagent_markets_cda --> baseagent_markets
    baseagent_production --> baseagent
```

```dot
digraph "baseagent architecture" {
    rankdir=LR;
    node [fontname="Helvetica", fontsize=11, shape=box, style="rounded,filled", fillcolor="#eef6ee"];
    edge [fontsize=9];
    "baseagent" [fillcolor="#e8eefb"];
    "baseagent.analytics" [fillcolor="#eef6ee"];
    "baseagent.analytics.adapters" [fillcolor="#eef6ee"];
    "baseagent.checks" [fillcolor="#eef6ee"];
    "baseagent.markets" [fillcolor="#eef6ee"];
    "baseagent.markets.cda" [fillcolor="#eef6ee"];
    "baseagent.production" [fillcolor="#eef6ee"];
    "baseagent" -> "baseagent.analytics";
    "baseagent" -> "baseagent.checks";
    "baseagent" -> "baseagent.production";
    "baseagent.analytics" -> "baseagent";
    "baseagent.analytics" -> "baseagent.analytics.adapters";
    "baseagent.analytics" -> "baseagent.checks";
    "baseagent.analytics.adapters" -> "baseagent";
    "baseagent.analytics.adapters" -> "baseagent.analytics";
    "baseagent.analytics.adapters" -> "baseagent.checks";
    "baseagent.analytics.adapters" -> "baseagent.production";
    "baseagent.checks" -> "baseagent";
    "baseagent.checks" -> "baseagent.analytics";
    "baseagent.markets" -> "baseagent";
    "baseagent.markets" -> "baseagent.markets.cda";
    "baseagent.markets.cda" -> "baseagent";
    "baseagent.markets.cda" -> "baseagent.markets";
    "baseagent.production" -> "baseagent";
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
        "baseagent._alias",
        "baseagent._version",
        "baseagent.agent",
        "baseagent.capability",
        "baseagent.model",
        "baseagent.scheduler",
        "baseagent.space"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent._alias": {
      "package": "baseagent",
      "path": "baseagent/_alias.py",
      "is_package": false,
      "imports_internal": [],
      "external": [],
      "repo_local": []
    },
    "baseagent._version": {
      "package": "baseagent",
      "path": "baseagent/_version.py",
      "is_package": false,
      "imports_internal": [],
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
    "baseagent.analytics": {
      "package": "baseagent",
      "path": "baseagent/analytics/__init__.py",
      "is_package": true,
      "imports_internal": [
        "baseagent.analytics.collect",
        "baseagent.analytics.declare",
        "baseagent.analytics.outdir",
        "baseagent.analytics.record"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.analytics.adapters": {
      "package": "baseagent.analytics",
      "path": "baseagent/analytics/adapters/__init__.py",
      "is_package": true,
      "imports_internal": [],
      "external": [],
      "repo_local": []
    },
    "baseagent.analytics.adapters._gate": {
      "package": "baseagent.analytics.adapters",
      "path": "baseagent/analytics/adapters/_gate.py",
      "is_package": false,
      "imports_internal": [
        "baseagent",
        "baseagent.analytics.releases",
        "baseagent.analytics.results",
        "baseagent.checks._json",
        "baseagent.production.identity"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.analytics.adapters.conformance": {
      "package": "baseagent.analytics.adapters",
      "path": "baseagent/analytics/adapters/conformance.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.analytics.adapters._gate",
        "baseagent.checks._json",
        "baseagent.checks._schema"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.analytics.adapters.exp1": {
      "package": "baseagent.analytics.adapters",
      "path": "baseagent/analytics/adapters/exp1.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.analytics.adapters._gate",
        "baseagent.analytics.adapters.exp1_t51",
        "baseagent.analytics.outdir",
        "baseagent.analytics.record",
        "baseagent.analytics.results",
        "baseagent.analytics.speed",
        "baseagent.checks._json"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.analytics.adapters.exp1_analysis": {
      "package": "baseagent.analytics.adapters",
      "path": "baseagent/analytics/adapters/exp1_analysis.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.analytics.adapters._gate",
        "baseagent.checks._json",
        "baseagent.checks._schema"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.analytics.adapters.exp1_t51": {
      "package": "baseagent.analytics.adapters",
      "path": "baseagent/analytics/adapters/exp1_t51.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.analytics.adapters._gate",
        "baseagent.analytics.adapters.exp1",
        "baseagent.analytics.record",
        "baseagent.analytics.speed"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.analytics.batch": {
      "package": "baseagent.analytics",
      "path": "baseagent/analytics/batch.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.analytics.outdir",
        "baseagent.analytics.record"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.analytics.collect": {
      "package": "baseagent.analytics",
      "path": "baseagent/analytics/collect.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.analytics.declare"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.analytics.declare": {
      "package": "baseagent.analytics",
      "path": "baseagent/analytics/declare.py",
      "is_package": false,
      "imports_internal": [],
      "external": [],
      "repo_local": []
    },
    "baseagent.analytics.defaults": {
      "package": "baseagent.analytics",
      "path": "baseagent/analytics/defaults.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.analytics.adapters._gate",
        "baseagent.analytics.adapters.exp1",
        "baseagent.analytics.adapters.exp1_t51",
        "baseagent.analytics.results"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.analytics.outdir": {
      "package": "baseagent.analytics",
      "path": "baseagent/analytics/outdir.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.capability"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.analytics.record": {
      "package": "baseagent.analytics",
      "path": "baseagent/analytics/record.py",
      "is_package": false,
      "imports_internal": [
        "baseagent._version",
        "baseagent.analytics.collect",
        "baseagent.analytics.declare",
        "baseagent.analytics.outdir"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.analytics.releases": {
      "package": "baseagent.analytics",
      "path": "baseagent/analytics/releases.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.checks._schema"
      ],
      "external": [
        "cryptography"
      ],
      "repo_local": []
    },
    "baseagent.analytics.results": {
      "package": "baseagent.analytics",
      "path": "baseagent/analytics/results.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.analytics.batch",
        "baseagent.analytics.outdir",
        "baseagent.analytics.record",
        "baseagent.analytics.releases"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.analytics.speed": {
      "package": "baseagent.analytics",
      "path": "baseagent/analytics/speed.py",
      "is_package": false,
      "imports_internal": [],
      "external": [],
      "repo_local": []
    },
    "baseagent.capability": {
      "package": "baseagent",
      "path": "baseagent/capability.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.space"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.checks": {
      "package": "baseagent",
      "path": "baseagent/checks/__init__.py",
      "is_package": true,
      "imports_internal": [
        "baseagent.checks._report"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.checks._json": {
      "package": "baseagent.checks",
      "path": "baseagent/checks/_json.py",
      "is_package": false,
      "imports_internal": [],
      "external": [],
      "repo_local": []
    },
    "baseagent.checks._repo": {
      "package": "baseagent.checks",
      "path": "baseagent/checks/_repo.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.errors"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.checks._report": {
      "package": "baseagent.checks",
      "path": "baseagent/checks/_report.py",
      "is_package": false,
      "imports_internal": [
        "baseagent._version"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.checks._schema": {
      "package": "baseagent.checks",
      "path": "baseagent/checks/_schema.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.errors"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.checks.drift": {
      "package": "baseagent.checks",
      "path": "baseagent/checks/drift.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.checks._repo",
        "baseagent.checks._report",
        "baseagent.errors"
      ],
      "external": [],
      "repo_local": [
        "augment"
      ]
    },
    "baseagent.checks.manifest": {
      "package": "baseagent.checks",
      "path": "baseagent/checks/manifest.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.checks._repo",
        "baseagent.checks._report",
        "baseagent.checks._schema",
        "baseagent.errors"
      ],
      "external": [],
      "repo_local": [
        "augment"
      ]
    },
    "baseagent.checks.runs": {
      "package": "baseagent.checks",
      "path": "baseagent/checks/runs.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.analytics.record",
        "baseagent.checks._json",
        "baseagent.checks._report",
        "baseagent.checks._schema",
        "baseagent.errors"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.checks.stream": {
      "package": "baseagent.checks",
      "path": "baseagent/checks/stream.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.checks._json",
        "baseagent.checks._report",
        "baseagent.checks._schema",
        "baseagent.errors"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.checks.trace": {
      "package": "baseagent.checks",
      "path": "baseagent/checks/trace.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.checks._json",
        "baseagent.checks._report",
        "baseagent.checks._schema",
        "baseagent.errors"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.errors": {
      "package": "baseagent",
      "path": "baseagent/errors.py",
      "is_package": false,
      "imports_internal": [],
      "external": [],
      "repo_local": []
    },
    "baseagent.markets": {
      "package": "baseagent",
      "path": "baseagent/markets/__init__.py",
      "is_package": true,
      "imports_internal": [],
      "external": [],
      "repo_local": []
    },
    "baseagent.markets.cda": {
      "package": "baseagent.markets",
      "path": "baseagent/markets/cda/__init__.py",
      "is_package": true,
      "imports_internal": [
        "baseagent.markets",
        "baseagent.markets.cda.model"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.markets.cda.capabilities": {
      "package": "baseagent.markets.cda",
      "path": "baseagent/markets/cda/capabilities.py",
      "is_package": false,
      "imports_internal": [
        "baseagent",
        "baseagent.markets.cda.market"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.markets.cda.exp1_prompt": {
      "package": "baseagent.markets.cda",
      "path": "baseagent/markets/cda/exp1_prompt.py",
      "is_package": false,
      "imports_internal": [],
      "external": [],
      "repo_local": []
    },
    "baseagent.markets.cda.information": {
      "package": "baseagent.markets.cda",
      "path": "baseagent/markets/cda/information.py",
      "is_package": false,
      "imports_internal": [
        "baseagent",
        "baseagent.markets.cda.capabilities",
        "baseagent.markets.cda.market",
        "baseagent.markets.zi_traders"
      ],
      "external": [],
      "repo_local": [
        "augment"
      ]
    },
    "baseagent.markets.cda.institutions": {
      "package": "baseagent.markets.cda",
      "path": "baseagent/markets/cda/institutions.py",
      "is_package": false,
      "imports_internal": [],
      "external": [],
      "repo_local": []
    },
    "baseagent.markets.cda.market": {
      "package": "baseagent.markets.cda",
      "path": "baseagent/markets/cda/market.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.markets.zi_traders"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.markets.cda.model": {
      "package": "baseagent.markets.cda",
      "path": "baseagent/markets/cda/model.py",
      "is_package": false,
      "imports_internal": [
        "baseagent",
        "baseagent.markets.cda.capabilities",
        "baseagent.markets.cda.information",
        "baseagent.markets.cda.institutions",
        "baseagent.markets.cda.market",
        "baseagent.markets.cda.script_trader",
        "baseagent.markets.cda.strategies",
        "baseagent.markets.script_seams",
        "baseagent.markets.zi_traders",
        "baseagent.script_mode",
        "baseagent.trace"
      ],
      "external": [],
      "repo_local": [
        "augment"
      ]
    },
    "baseagent.markets.cda.script_trader": {
      "package": "baseagent.markets.cda",
      "path": "baseagent/markets/cda/script_trader.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.markets.cda.strategies",
        "baseagent.markets.script_seams"
      ],
      "external": [],
      "repo_local": [
        "augment"
      ]
    },
    "baseagent.markets.cda.strategies": {
      "package": "baseagent.markets.cda",
      "path": "baseagent/markets/cda/strategies.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.markets.zi_traders"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.markets.cda.v15": {
      "package": "baseagent.markets.cda",
      "path": "baseagent/markets/cda/v15.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.markets.cda.model",
        "baseagent.markets.cda.strategies"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.markets.script_seams": {
      "package": "baseagent.markets",
      "path": "baseagent/markets/script_seams.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.markets.cda.strategies",
        "baseagent.markets.zi_traders"
      ],
      "external": [],
      "repo_local": [
        "augment"
      ]
    },
    "baseagent.markets.zi_traders": {
      "package": "baseagent.markets",
      "path": "baseagent/markets/zi_traders.py",
      "is_package": false,
      "imports_internal": [
        "baseagent",
        "baseagent.markets",
        "baseagent.markets.script_seams",
        "baseagent.script_mode"
      ],
      "external": [],
      "repo_local": [
        "augment"
      ]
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
    "baseagent.mutation": {
      "package": "baseagent",
      "path": "baseagent/mutation.py",
      "is_package": false,
      "imports_internal": [],
      "external": [],
      "repo_local": []
    },
    "baseagent.production": {
      "package": "baseagent",
      "path": "baseagent/production/__init__.py",
      "is_package": true,
      "imports_internal": [
        "baseagent.production.calllog"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.production.calllog": {
      "package": "baseagent.production",
      "path": "baseagent/production/calllog.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.production",
        "baseagent.production.decider",
        "baseagent.production.journal"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.production.conformance": {
      "package": "baseagent.production",
      "path": "baseagent/production/conformance.py",
      "is_package": false,
      "imports_internal": [],
      "external": [],
      "repo_local": [
        "augment"
      ]
    },
    "baseagent.production.decider": {
      "package": "baseagent.production",
      "path": "baseagent/production/decider.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.production",
        "baseagent.production.conformance"
      ],
      "external": [],
      "repo_local": [
        "augment"
      ]
    },
    "baseagent.production.failure_labels": {
      "package": "baseagent.production",
      "path": "baseagent/production/failure_labels.py",
      "is_package": false,
      "imports_internal": [],
      "external": [],
      "repo_local": [
        "augment"
      ]
    },
    "baseagent.production.identity": {
      "package": "baseagent.production",
      "path": "baseagent/production/identity.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.production.conformance",
        "baseagent.production.spend"
      ],
      "external": [
        "cryptography"
      ],
      "repo_local": [
        "augment"
      ]
    },
    "baseagent.production.journal": {
      "package": "baseagent.production",
      "path": "baseagent/production/journal.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.production",
        "baseagent.production.decider"
      ],
      "external": [],
      "repo_local": []
    },
    "baseagent.production.llm_runner": {
      "package": "baseagent.production",
      "path": "baseagent/production/llm_runner.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.production",
        "baseagent.production.calllog",
        "baseagent.production.conformance",
        "baseagent.production.decider",
        "baseagent.production.failure_labels",
        "baseagent.production.identity",
        "baseagent.production.journal",
        "baseagent.production.plans",
        "baseagent.production.service"
      ],
      "external": [],
      "repo_local": [
        "augment"
      ]
    },
    "baseagent.production.plans": {
      "package": "baseagent.production",
      "path": "baseagent/production/plans.py",
      "is_package": false,
      "imports_internal": [],
      "external": [],
      "repo_local": []
    },
    "baseagent.production.script_controls": {
      "package": "baseagent.production",
      "path": "baseagent/production/script_controls.py",
      "is_package": false,
      "imports_internal": [],
      "external": [],
      "repo_local": []
    },
    "baseagent.production.script_custody": {
      "package": "baseagent.production",
      "path": "baseagent/production/script_custody.py",
      "is_package": false,
      "imports_internal": [
        "baseagent.capability"
      ],
      "external": [],
      "repo_local": [
        "augment"
      ]
    },
    "baseagent.production.service": {
      "package": "baseagent.production",
      "path": "baseagent/production/service.py",
      "is_package": false,
      "imports_internal": [],
      "external": [],
      "repo_local": []
    },
    "baseagent.production.spend": {
      "package": "baseagent.production",
      "path": "baseagent/production/spend.py",
      "is_package": false,
      "imports_internal": [],
      "external": [],
      "repo_local": [
        "augment"
      ]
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
    "baseagent.script_mode": {
      "package": "baseagent",
      "path": "baseagent/script_mode.py",
      "is_package": false,
      "imports_internal": [],
      "external": [],
      "repo_local": [
        "augment"
      ]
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
  "package_edges": [
    {
      "source": "baseagent",
      "target": "baseagent.analytics"
    },
    {
      "source": "baseagent",
      "target": "baseagent.checks"
    },
    {
      "source": "baseagent",
      "target": "baseagent.production"
    },
    {
      "source": "baseagent.analytics",
      "target": "baseagent"
    },
    {
      "source": "baseagent.analytics",
      "target": "baseagent.analytics.adapters"
    },
    {
      "source": "baseagent.analytics",
      "target": "baseagent.checks"
    },
    {
      "source": "baseagent.analytics.adapters",
      "target": "baseagent"
    },
    {
      "source": "baseagent.analytics.adapters",
      "target": "baseagent.analytics"
    },
    {
      "source": "baseagent.analytics.adapters",
      "target": "baseagent.checks"
    },
    {
      "source": "baseagent.analytics.adapters",
      "target": "baseagent.production"
    },
    {
      "source": "baseagent.checks",
      "target": "baseagent"
    },
    {
      "source": "baseagent.checks",
      "target": "baseagent.analytics"
    },
    {
      "source": "baseagent.markets",
      "target": "baseagent"
    },
    {
      "source": "baseagent.markets",
      "target": "baseagent.markets.cda"
    },
    {
      "source": "baseagent.markets.cda",
      "target": "baseagent"
    },
    {
      "source": "baseagent.markets.cda",
      "target": "baseagent.markets"
    },
    {
      "source": "baseagent.production",
      "target": "baseagent"
    }
  ],
  "module_edges": [
    {
      "source": "baseagent",
      "target": "baseagent._alias"
    },
    {
      "source": "baseagent",
      "target": "baseagent._version"
    },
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
      "source": "baseagent.analytics",
      "target": "baseagent.analytics.collect"
    },
    {
      "source": "baseagent.analytics",
      "target": "baseagent.analytics.declare"
    },
    {
      "source": "baseagent.analytics",
      "target": "baseagent.analytics.outdir"
    },
    {
      "source": "baseagent.analytics",
      "target": "baseagent.analytics.record"
    },
    {
      "source": "baseagent.analytics.adapters._gate",
      "target": "baseagent"
    },
    {
      "source": "baseagent.analytics.adapters._gate",
      "target": "baseagent.analytics.releases"
    },
    {
      "source": "baseagent.analytics.adapters._gate",
      "target": "baseagent.analytics.results"
    },
    {
      "source": "baseagent.analytics.adapters._gate",
      "target": "baseagent.checks._json"
    },
    {
      "source": "baseagent.analytics.adapters._gate",
      "target": "baseagent.production.identity"
    },
    {
      "source": "baseagent.analytics.adapters.conformance",
      "target": "baseagent.analytics.adapters._gate"
    },
    {
      "source": "baseagent.analytics.adapters.conformance",
      "target": "baseagent.checks._json"
    },
    {
      "source": "baseagent.analytics.adapters.conformance",
      "target": "baseagent.checks._schema"
    },
    {
      "source": "baseagent.analytics.adapters.exp1",
      "target": "baseagent.analytics.adapters._gate"
    },
    {
      "source": "baseagent.analytics.adapters.exp1",
      "target": "baseagent.analytics.adapters.exp1_t51"
    },
    {
      "source": "baseagent.analytics.adapters.exp1",
      "target": "baseagent.analytics.outdir"
    },
    {
      "source": "baseagent.analytics.adapters.exp1",
      "target": "baseagent.analytics.record"
    },
    {
      "source": "baseagent.analytics.adapters.exp1",
      "target": "baseagent.analytics.results"
    },
    {
      "source": "baseagent.analytics.adapters.exp1",
      "target": "baseagent.analytics.speed"
    },
    {
      "source": "baseagent.analytics.adapters.exp1",
      "target": "baseagent.checks._json"
    },
    {
      "source": "baseagent.analytics.adapters.exp1_analysis",
      "target": "baseagent.analytics.adapters._gate"
    },
    {
      "source": "baseagent.analytics.adapters.exp1_analysis",
      "target": "baseagent.checks._json"
    },
    {
      "source": "baseagent.analytics.adapters.exp1_analysis",
      "target": "baseagent.checks._schema"
    },
    {
      "source": "baseagent.analytics.adapters.exp1_t51",
      "target": "baseagent.analytics.adapters._gate"
    },
    {
      "source": "baseagent.analytics.adapters.exp1_t51",
      "target": "baseagent.analytics.adapters.exp1"
    },
    {
      "source": "baseagent.analytics.adapters.exp1_t51",
      "target": "baseagent.analytics.record"
    },
    {
      "source": "baseagent.analytics.adapters.exp1_t51",
      "target": "baseagent.analytics.speed"
    },
    {
      "source": "baseagent.analytics.batch",
      "target": "baseagent.analytics.outdir"
    },
    {
      "source": "baseagent.analytics.batch",
      "target": "baseagent.analytics.record"
    },
    {
      "source": "baseagent.analytics.collect",
      "target": "baseagent.analytics.declare"
    },
    {
      "source": "baseagent.analytics.defaults",
      "target": "baseagent.analytics.adapters._gate"
    },
    {
      "source": "baseagent.analytics.defaults",
      "target": "baseagent.analytics.adapters.exp1"
    },
    {
      "source": "baseagent.analytics.defaults",
      "target": "baseagent.analytics.adapters.exp1_t51"
    },
    {
      "source": "baseagent.analytics.defaults",
      "target": "baseagent.analytics.results"
    },
    {
      "source": "baseagent.analytics.outdir",
      "target": "baseagent.capability"
    },
    {
      "source": "baseagent.analytics.record",
      "target": "baseagent._version"
    },
    {
      "source": "baseagent.analytics.record",
      "target": "baseagent.analytics.collect"
    },
    {
      "source": "baseagent.analytics.record",
      "target": "baseagent.analytics.declare"
    },
    {
      "source": "baseagent.analytics.record",
      "target": "baseagent.analytics.outdir"
    },
    {
      "source": "baseagent.analytics.releases",
      "target": "baseagent.checks._schema"
    },
    {
      "source": "baseagent.analytics.results",
      "target": "baseagent.analytics.batch"
    },
    {
      "source": "baseagent.analytics.results",
      "target": "baseagent.analytics.outdir"
    },
    {
      "source": "baseagent.analytics.results",
      "target": "baseagent.analytics.record"
    },
    {
      "source": "baseagent.analytics.results",
      "target": "baseagent.analytics.releases"
    },
    {
      "source": "baseagent.capability",
      "target": "baseagent.space"
    },
    {
      "source": "baseagent.checks",
      "target": "baseagent.checks._report"
    },
    {
      "source": "baseagent.checks._repo",
      "target": "baseagent.errors"
    },
    {
      "source": "baseagent.checks._report",
      "target": "baseagent._version"
    },
    {
      "source": "baseagent.checks._schema",
      "target": "baseagent.errors"
    },
    {
      "source": "baseagent.checks.drift",
      "target": "baseagent.checks._repo"
    },
    {
      "source": "baseagent.checks.drift",
      "target": "baseagent.checks._report"
    },
    {
      "source": "baseagent.checks.drift",
      "target": "baseagent.errors"
    },
    {
      "source": "baseagent.checks.manifest",
      "target": "baseagent.checks._repo"
    },
    {
      "source": "baseagent.checks.manifest",
      "target": "baseagent.checks._report"
    },
    {
      "source": "baseagent.checks.manifest",
      "target": "baseagent.checks._schema"
    },
    {
      "source": "baseagent.checks.manifest",
      "target": "baseagent.errors"
    },
    {
      "source": "baseagent.checks.runs",
      "target": "baseagent.analytics.record"
    },
    {
      "source": "baseagent.checks.runs",
      "target": "baseagent.checks._json"
    },
    {
      "source": "baseagent.checks.runs",
      "target": "baseagent.checks._report"
    },
    {
      "source": "baseagent.checks.runs",
      "target": "baseagent.checks._schema"
    },
    {
      "source": "baseagent.checks.runs",
      "target": "baseagent.errors"
    },
    {
      "source": "baseagent.checks.stream",
      "target": "baseagent.checks._json"
    },
    {
      "source": "baseagent.checks.stream",
      "target": "baseagent.checks._report"
    },
    {
      "source": "baseagent.checks.stream",
      "target": "baseagent.checks._schema"
    },
    {
      "source": "baseagent.checks.stream",
      "target": "baseagent.errors"
    },
    {
      "source": "baseagent.checks.trace",
      "target": "baseagent.checks._json"
    },
    {
      "source": "baseagent.checks.trace",
      "target": "baseagent.checks._report"
    },
    {
      "source": "baseagent.checks.trace",
      "target": "baseagent.checks._schema"
    },
    {
      "source": "baseagent.checks.trace",
      "target": "baseagent.errors"
    },
    {
      "source": "baseagent.markets.cda",
      "target": "baseagent.markets"
    },
    {
      "source": "baseagent.markets.cda",
      "target": "baseagent.markets.cda.model"
    },
    {
      "source": "baseagent.markets.cda.capabilities",
      "target": "baseagent"
    },
    {
      "source": "baseagent.markets.cda.capabilities",
      "target": "baseagent.markets.cda.market"
    },
    {
      "source": "baseagent.markets.cda.information",
      "target": "baseagent"
    },
    {
      "source": "baseagent.markets.cda.information",
      "target": "baseagent.markets.cda.capabilities"
    },
    {
      "source": "baseagent.markets.cda.information",
      "target": "baseagent.markets.cda.market"
    },
    {
      "source": "baseagent.markets.cda.information",
      "target": "baseagent.markets.zi_traders"
    },
    {
      "source": "baseagent.markets.cda.market",
      "target": "baseagent.markets.zi_traders"
    },
    {
      "source": "baseagent.markets.cda.model",
      "target": "baseagent"
    },
    {
      "source": "baseagent.markets.cda.model",
      "target": "baseagent.markets.cda.capabilities"
    },
    {
      "source": "baseagent.markets.cda.model",
      "target": "baseagent.markets.cda.information"
    },
    {
      "source": "baseagent.markets.cda.model",
      "target": "baseagent.markets.cda.institutions"
    },
    {
      "source": "baseagent.markets.cda.model",
      "target": "baseagent.markets.cda.market"
    },
    {
      "source": "baseagent.markets.cda.model",
      "target": "baseagent.markets.cda.script_trader"
    },
    {
      "source": "baseagent.markets.cda.model",
      "target": "baseagent.markets.cda.strategies"
    },
    {
      "source": "baseagent.markets.cda.model",
      "target": "baseagent.markets.script_seams"
    },
    {
      "source": "baseagent.markets.cda.model",
      "target": "baseagent.markets.zi_traders"
    },
    {
      "source": "baseagent.markets.cda.model",
      "target": "baseagent.script_mode"
    },
    {
      "source": "baseagent.markets.cda.model",
      "target": "baseagent.trace"
    },
    {
      "source": "baseagent.markets.cda.script_trader",
      "target": "baseagent.markets.cda.strategies"
    },
    {
      "source": "baseagent.markets.cda.script_trader",
      "target": "baseagent.markets.script_seams"
    },
    {
      "source": "baseagent.markets.cda.strategies",
      "target": "baseagent.markets.zi_traders"
    },
    {
      "source": "baseagent.markets.cda.v15",
      "target": "baseagent.markets.cda.model"
    },
    {
      "source": "baseagent.markets.cda.v15",
      "target": "baseagent.markets.cda.strategies"
    },
    {
      "source": "baseagent.markets.script_seams",
      "target": "baseagent.markets.cda.strategies"
    },
    {
      "source": "baseagent.markets.script_seams",
      "target": "baseagent.markets.zi_traders"
    },
    {
      "source": "baseagent.markets.zi_traders",
      "target": "baseagent"
    },
    {
      "source": "baseagent.markets.zi_traders",
      "target": "baseagent.markets"
    },
    {
      "source": "baseagent.markets.zi_traders",
      "target": "baseagent.markets.script_seams"
    },
    {
      "source": "baseagent.markets.zi_traders",
      "target": "baseagent.script_mode"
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
      "source": "baseagent.production",
      "target": "baseagent.production.calllog"
    },
    {
      "source": "baseagent.production.calllog",
      "target": "baseagent.production"
    },
    {
      "source": "baseagent.production.calllog",
      "target": "baseagent.production.decider"
    },
    {
      "source": "baseagent.production.calllog",
      "target": "baseagent.production.journal"
    },
    {
      "source": "baseagent.production.decider",
      "target": "baseagent.production"
    },
    {
      "source": "baseagent.production.decider",
      "target": "baseagent.production.conformance"
    },
    {
      "source": "baseagent.production.identity",
      "target": "baseagent.production.conformance"
    },
    {
      "source": "baseagent.production.identity",
      "target": "baseagent.production.spend"
    },
    {
      "source": "baseagent.production.journal",
      "target": "baseagent.production"
    },
    {
      "source": "baseagent.production.journal",
      "target": "baseagent.production.decider"
    },
    {
      "source": "baseagent.production.llm_runner",
      "target": "baseagent.production"
    },
    {
      "source": "baseagent.production.llm_runner",
      "target": "baseagent.production.calllog"
    },
    {
      "source": "baseagent.production.llm_runner",
      "target": "baseagent.production.conformance"
    },
    {
      "source": "baseagent.production.llm_runner",
      "target": "baseagent.production.decider"
    },
    {
      "source": "baseagent.production.llm_runner",
      "target": "baseagent.production.failure_labels"
    },
    {
      "source": "baseagent.production.llm_runner",
      "target": "baseagent.production.identity"
    },
    {
      "source": "baseagent.production.llm_runner",
      "target": "baseagent.production.journal"
    },
    {
      "source": "baseagent.production.llm_runner",
      "target": "baseagent.production.plans"
    },
    {
      "source": "baseagent.production.llm_runner",
      "target": "baseagent.production.service"
    },
    {
      "source": "baseagent.production.script_custody",
      "target": "baseagent.capability"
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
  "external_dependencies": [
    "cryptography"
  ],
  "repo_local_dependencies": [
    "augment"
  ]
}
```
<!-- AGENTTEAMS:END content -->
