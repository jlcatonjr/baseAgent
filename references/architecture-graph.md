<!-- AGENTTEAMS:BEGIN content v=1 -->
# serve — Repository Architecture Map

> **Auto-generated.** Regenerated on every commit that touches the `serve` package. Do not edit manually — changes will be overwritten.

- Modules mapped: **21**
- Packages: **2**
- Internal import edges: **31**
- Distinct external dependencies: **1**

---

## Package Dependency Diagram

Inter-package import dependencies (module-level detail in the tables below).

![serve package dependency diagram](architecture-graph.svg)

---

## Packages

| Package | Modules | Depends on |
| --- | --- | --- |
| `serve` | 11 | — |
| `serve.deploy` | 10 | `serve` |

---

## Module Dependency Diagram

Every module, coloured by package (full adjacency in the table below).

![serve module dependencies](architecture-modules.svg)

---

## Module Dependency Table

| Module | Imports (internal) | Imported by |
| --- | --- | --- |
| `serve` | `serve.audit`, `serve.egress`, `serve.gateway`, `serve.host`, `serve.limits`, `serve.secrets`, `serve.secrets_providers`, `serve.store`, `serve.telemetry`, `serve.tenancy` | — |
| `serve.audit` | `serve.store` | `serve`, `serve.host` |
| `serve.deploy.acceptance_battery` | `serve.deploy.transcript_signing` | — |
| `serve.deploy.alert_binding` | `serve.telemetry` | — |
| `serve.deploy.egress_gate_runner` | `serve.deploy.egress_proxy`, `serve.egress` | — |
| `serve.deploy.egress_proxy` | `serve.deploy.egress_reference`, `serve.egress` | `serve.deploy.egress_gate_runner` |
| `serve.deploy.egress_reference` | `serve.egress` | `serve.deploy.egress_proxy` |
| `serve.deploy.ledger_sink` | — | `serve.deploy.tel_capture` |
| `serve.deploy.sign_transcript` | `serve.deploy.transcript_signing` | — |
| `serve.deploy.supervisor` | `serve.tenancy` | — |
| `serve.deploy.tel_capture` | `serve.deploy.ledger_sink`, `serve.store`, `serve.telemetry` | — |
| `serve.deploy.transcript_signing` | — | `serve.deploy.acceptance_battery`, `serve.deploy.sign_transcript` |
| `serve.egress` | — | `serve`, `serve.deploy.egress_gate_runner`, `serve.deploy.egress_proxy`, `serve.deploy.egress_reference`, `serve.gateway`, `serve.host` |
| `serve.gateway` | `serve.egress`, `serve.tenancy` | `serve` |
| `serve.host` | `serve.audit`, `serve.egress`, `serve.limits`, `serve.secrets`, `serve.store` | `serve` |
| `serve.limits` | — | `serve`, `serve.host` |
| `serve.secrets` | — | `serve`, `serve.host`, `serve.secrets_providers` |
| `serve.secrets_providers` | `serve.secrets` | `serve` |
| `serve.store` | — | `serve`, `serve.audit`, `serve.deploy.tel_capture`, `serve.host` |
| `serve.telemetry` | — | `serve`, `serve.deploy.alert_binding`, `serve.deploy.tel_capture` |
| `serve.tenancy` | — | `serve`, `serve.deploy.supervisor`, `serve.gateway` |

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
    serve["serve"]
    class serve root
    serve_deploy["serve.deploy"]
    class serve_deploy sub
    serve_deploy --> serve
```

```dot
digraph "serve architecture" {
    rankdir=LR;
    node [fontname="Helvetica", fontsize=11, shape=box, style="rounded,filled", fillcolor="#eef6ee"];
    edge [fontsize=9];
    "serve" [fillcolor="#e8eefb"];
    "serve.deploy" [fillcolor="#eef6ee"];
    "serve.deploy" -> "serve";
}
```

</details>

---

## JSON (module-level)

```json
{
  "root_package": "serve",
  "modules": {
    "serve": {
      "package": "serve",
      "path": "serve/__init__.py",
      "is_package": true,
      "imports_internal": [
        "serve.audit",
        "serve.egress",
        "serve.gateway",
        "serve.host",
        "serve.limits",
        "serve.secrets",
        "serve.secrets_providers",
        "serve.store",
        "serve.telemetry",
        "serve.tenancy"
      ],
      "external": [],
      "repo_local": [
        "augment"
      ]
    },
    "serve.audit": {
      "package": "serve",
      "path": "serve/audit.py",
      "is_package": false,
      "imports_internal": [
        "serve.store"
      ],
      "external": [],
      "repo_local": []
    },
    "serve.deploy.acceptance_battery": {
      "package": "serve.deploy",
      "path": "serve/deploy/acceptance_battery.py",
      "is_package": false,
      "imports_internal": [
        "serve.deploy.transcript_signing"
      ],
      "external": [],
      "repo_local": []
    },
    "serve.deploy.alert_binding": {
      "package": "serve.deploy",
      "path": "serve/deploy/alert_binding.py",
      "is_package": false,
      "imports_internal": [
        "serve.telemetry"
      ],
      "external": [],
      "repo_local": []
    },
    "serve.deploy.egress_gate_runner": {
      "package": "serve.deploy",
      "path": "serve/deploy/egress_gate_runner.py",
      "is_package": false,
      "imports_internal": [
        "serve.deploy.egress_proxy",
        "serve.egress"
      ],
      "external": [],
      "repo_local": []
    },
    "serve.deploy.egress_proxy": {
      "package": "serve.deploy",
      "path": "serve/deploy/egress_proxy.py",
      "is_package": false,
      "imports_internal": [
        "serve.deploy.egress_reference",
        "serve.egress"
      ],
      "external": [],
      "repo_local": []
    },
    "serve.deploy.egress_reference": {
      "package": "serve.deploy",
      "path": "serve/deploy/egress_reference.py",
      "is_package": false,
      "imports_internal": [
        "serve.egress"
      ],
      "external": [],
      "repo_local": []
    },
    "serve.deploy.ledger_sink": {
      "package": "serve.deploy",
      "path": "serve/deploy/ledger_sink.py",
      "is_package": false,
      "imports_internal": [],
      "external": [],
      "repo_local": []
    },
    "serve.deploy.sign_transcript": {
      "package": "serve.deploy",
      "path": "serve/deploy/sign_transcript.py",
      "is_package": false,
      "imports_internal": [
        "serve.deploy.transcript_signing"
      ],
      "external": [
        "cryptography"
      ],
      "repo_local": []
    },
    "serve.deploy.supervisor": {
      "package": "serve.deploy",
      "path": "serve/deploy/supervisor.py",
      "is_package": false,
      "imports_internal": [
        "serve.tenancy"
      ],
      "external": [],
      "repo_local": []
    },
    "serve.deploy.tel_capture": {
      "package": "serve.deploy",
      "path": "serve/deploy/tel_capture.py",
      "is_package": false,
      "imports_internal": [
        "serve.deploy.ledger_sink",
        "serve.store",
        "serve.telemetry"
      ],
      "external": [],
      "repo_local": []
    },
    "serve.deploy.transcript_signing": {
      "package": "serve.deploy",
      "path": "serve/deploy/transcript_signing.py",
      "is_package": false,
      "imports_internal": [],
      "external": [
        "cryptography"
      ],
      "repo_local": []
    },
    "serve.egress": {
      "package": "serve",
      "path": "serve/egress.py",
      "is_package": false,
      "imports_internal": [],
      "external": [],
      "repo_local": [
        "augment"
      ]
    },
    "serve.gateway": {
      "package": "serve",
      "path": "serve/gateway.py",
      "is_package": false,
      "imports_internal": [
        "serve.egress",
        "serve.tenancy"
      ],
      "external": [],
      "repo_local": [
        "augment"
      ]
    },
    "serve.host": {
      "package": "serve",
      "path": "serve/host.py",
      "is_package": false,
      "imports_internal": [
        "serve.audit",
        "serve.egress",
        "serve.limits",
        "serve.secrets",
        "serve.store"
      ],
      "external": [],
      "repo_local": [
        "augment"
      ]
    },
    "serve.limits": {
      "package": "serve",
      "path": "serve/limits.py",
      "is_package": false,
      "imports_internal": [],
      "external": [],
      "repo_local": [
        "augment"
      ]
    },
    "serve.secrets": {
      "package": "serve",
      "path": "serve/secrets.py",
      "is_package": false,
      "imports_internal": [],
      "external": [],
      "repo_local": []
    },
    "serve.secrets_providers": {
      "package": "serve",
      "path": "serve/secrets_providers.py",
      "is_package": false,
      "imports_internal": [
        "serve.secrets"
      ],
      "external": [],
      "repo_local": []
    },
    "serve.store": {
      "package": "serve",
      "path": "serve/store.py",
      "is_package": false,
      "imports_internal": [],
      "external": [],
      "repo_local": [
        "augment"
      ]
    },
    "serve.telemetry": {
      "package": "serve",
      "path": "serve/telemetry.py",
      "is_package": false,
      "imports_internal": [],
      "external": [],
      "repo_local": []
    },
    "serve.tenancy": {
      "package": "serve",
      "path": "serve/tenancy.py",
      "is_package": false,
      "imports_internal": [],
      "external": [],
      "repo_local": []
    }
  },
  "package_edges": [
    {
      "source": "serve.deploy",
      "target": "serve"
    }
  ],
  "module_edges": [
    {
      "source": "serve",
      "target": "serve.audit"
    },
    {
      "source": "serve",
      "target": "serve.egress"
    },
    {
      "source": "serve",
      "target": "serve.gateway"
    },
    {
      "source": "serve",
      "target": "serve.host"
    },
    {
      "source": "serve",
      "target": "serve.limits"
    },
    {
      "source": "serve",
      "target": "serve.secrets"
    },
    {
      "source": "serve",
      "target": "serve.secrets_providers"
    },
    {
      "source": "serve",
      "target": "serve.store"
    },
    {
      "source": "serve",
      "target": "serve.telemetry"
    },
    {
      "source": "serve",
      "target": "serve.tenancy"
    },
    {
      "source": "serve.audit",
      "target": "serve.store"
    },
    {
      "source": "serve.deploy.acceptance_battery",
      "target": "serve.deploy.transcript_signing"
    },
    {
      "source": "serve.deploy.alert_binding",
      "target": "serve.telemetry"
    },
    {
      "source": "serve.deploy.egress_gate_runner",
      "target": "serve.deploy.egress_proxy"
    },
    {
      "source": "serve.deploy.egress_gate_runner",
      "target": "serve.egress"
    },
    {
      "source": "serve.deploy.egress_proxy",
      "target": "serve.deploy.egress_reference"
    },
    {
      "source": "serve.deploy.egress_proxy",
      "target": "serve.egress"
    },
    {
      "source": "serve.deploy.egress_reference",
      "target": "serve.egress"
    },
    {
      "source": "serve.deploy.sign_transcript",
      "target": "serve.deploy.transcript_signing"
    },
    {
      "source": "serve.deploy.supervisor",
      "target": "serve.tenancy"
    },
    {
      "source": "serve.deploy.tel_capture",
      "target": "serve.deploy.ledger_sink"
    },
    {
      "source": "serve.deploy.tel_capture",
      "target": "serve.store"
    },
    {
      "source": "serve.deploy.tel_capture",
      "target": "serve.telemetry"
    },
    {
      "source": "serve.gateway",
      "target": "serve.egress"
    },
    {
      "source": "serve.gateway",
      "target": "serve.tenancy"
    },
    {
      "source": "serve.host",
      "target": "serve.audit"
    },
    {
      "source": "serve.host",
      "target": "serve.egress"
    },
    {
      "source": "serve.host",
      "target": "serve.limits"
    },
    {
      "source": "serve.host",
      "target": "serve.secrets"
    },
    {
      "source": "serve.host",
      "target": "serve.store"
    },
    {
      "source": "serve.secrets_providers",
      "target": "serve.secrets"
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
