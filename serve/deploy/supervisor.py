"""serve/deploy/supervisor.py — per-tenant instance supervisor (Plan A / A4), reference.

⚠ REFERENCE, NOT A RUNTIME BOUNDARY. This is the *lifecycle + bookkeeping logic* a real per-tenant
process manager would run: admit a tenant, provision its instance, start it, register its route,
drain it, tear it down — with fail-closed admission and idempotent transitions. It **isolates
nothing**. Real per-tenant isolation is one sandboxed wasmtime process per tenant, each in its own
netns + cgroup, stood up by the `linux-e2e` recipe (`systemd-run --scope -p MemoryMax` + `unshare -rn`
+ `component-host`) on a real Linux host with root — that is the `SystemdWasmtimeProvisioner`, and it
is **operator-OOB**. Every method of the `InstanceProvisioner` seam below that would touch a kernel,
a process, or a network namespace is a clearly-marked operator-OOB seam; in-session we ship only the
`FakeProvisioner` (call-recording, no OS effect), so the supervisor's own logic is testable without a
kernel.

Standing up per-tenant instances *adds* host wiring the host must get right — so host-as-TCB is
re-affirmed permanent here, never reduced, and T6 (exfiltration through the sanctioned LLM endpoint)
is unchanged by anything in this file. Both stay ⛔ bounded, never closed
(`scripts/check_no_closed_residual.py`). This file composes `serve.tenancy.MultiTenantHost` (the
routing/structuring layer) — it does not replace or fork it; the supervisor is the layer that sits a
real OS-isolated instance behind each route that class already exposes.

Design notes:
  * `TenantSupervisor` is pure Python. The OS/wasmtime calls live ONLY behind the
    `InstanceProvisioner` seam. Nothing here spawns a process or configures a namespace.
  * The lifecycle is REQUESTED → PROVISIONED → RUNNING → SERVING → DRAINING → TORNDOWN, with a
    fail-closed transition table and idempotent teardown.
  * Admission is fail-closed: unknown tenant, duplicate tenant, and capacity-exceeded all raise.
  * The restart policy emits a *decision* (RESTART / GIVE_UP); it never performs the restart. Acting
    on the decision against a real process is operator-OOB.
"""
from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Protocol, runtime_checkable

from serve.tenancy import MultiTenantHost


# ---------------------------------------------------------------------------
# Fail-closed admission / transition errors (supervisor-local; distinct from
# tenancy.TenantDenied, which is MultiTenantHost's unknown-route guard).
# ---------------------------------------------------------------------------
class SupervisorError(Exception):
    """Base class for supervisor admission / lifecycle failures."""


class DuplicateTenant(SupervisorError):
    """admit() named a tenant that already has an instance record (fail-closed)."""


class CapacityExceeded(SupervisorError):
    """admit() would exceed the supervisor's instance-count ceiling (fail-closed)."""


class UnknownTenant(SupervisorError):
    """A lifecycle op named a tenant with no instance record (fail-closed)."""


class InvalidTransition(SupervisorError):
    """A lifecycle op was requested from a state that does not permit it (fail-closed)."""


# ---------------------------------------------------------------------------
# Lifecycle states + the fail-closed transition table.
# ---------------------------------------------------------------------------
class LifecycleState(str, Enum):
    REQUESTED = "REQUESTED"
    PROVISIONED = "PROVISIONED"
    RUNNING = "RUNNING"
    SERVING = "SERVING"
    DRAINING = "DRAINING"
    TORNDOWN = "TORNDOWN"


# state -> set of states reachable by an explicit lifecycle call. Teardown is handled specially
# (it may auto-drain), so DRAINING->TORNDOWN is the only teardown edge listed here.
_ALLOWED: dict[LifecycleState, frozenset[LifecycleState]] = {
    LifecycleState.REQUESTED: frozenset({LifecycleState.PROVISIONED}),
    LifecycleState.PROVISIONED: frozenset({LifecycleState.RUNNING}),
    LifecycleState.RUNNING: frozenset({LifecycleState.SERVING, LifecycleState.DRAINING}),
    LifecycleState.SERVING: frozenset({LifecycleState.DRAINING}),
    LifecycleState.DRAINING: frozenset({LifecycleState.TORNDOWN}),
    LifecycleState.TORNDOWN: frozenset(),
}


class RestartDecision(str, Enum):
    """A *decision*, emitted by the supervisor. Acting on it (respawn / give up on a real process)
    is operator-OOB — the supervisor never performs the restart itself."""

    RESTART = "RESTART"
    GIVE_UP = "GIVE_UP"


@dataclass
class ResourceGrant:
    """Per-tenant resource ceiling — BOOKKEEPING ONLY. On a real host these become the
    `systemd-run --scope -p MemoryMax=…` cgroup cap and the wasmtime fuel / `StoreLimits` (see
    `serve/deploy/wt-limits/`). Here they are inert numbers the FakeProvisioner records."""

    memory_max_mb: int = 512
    wasmtime_fuel: int = 0  # 0 == unset in this reference; the real cap lives in wt-limits/
    label: str = ""


@dataclass
class TenantInstance:
    """One tenant's instance record: lifecycle state + bookkeeping. Holds NO real process handle;
    `handle` is whatever the provisioner's spawn() returned (a FakeProvisioner hands back an inert
    stand-in; the real provisioner would hand back a cross-process transport — operator-OOB)."""

    tenant: str
    grant: ResourceGrant
    state: LifecycleState = LifecycleState.REQUESTED
    handle: Optional[object] = None
    drained: bool = False
    failure_count: int = 0
    last_probe_alive: Optional[bool] = None
    history: list[LifecycleState] = field(default_factory=list)


# ---------------------------------------------------------------------------
# The provisioner seam. THIS INTERFACE IS THE OPERATOR-OOB BOUNDARY.
# ---------------------------------------------------------------------------
@runtime_checkable
class InstanceProvisioner(Protocol):
    """The seam between the supervisor's pure lifecycle logic and the real world.

    ⛔ OPERATOR-OOB CONTRACT. A production implementation — `SystemdWasmtimeProvisioner`, NOT shipped
    in-session — runs the proven `serve/deploy/linux-e2e/run.sh` recipe *per tenant* on a real Linux
    host with root. Each method below is an operator-OOB seam:

      * provision(tenant, grant) — ⛔ OOB: `ip netns add <tenant>`; create the tenant's cgroup slice;
        stage `component.wasm` + WIT world; apply the netns sole-egress nftables ruleset
        (`egress-netns-wiring.sh` parameterized by tenant). No kernel effect in-session.
      * spawn(tenant) -> handle — ⛔ OOB: `systemd-run --scope -p MemoryMax=<grant> -- unshare -rn
        ./component-host` bound to this tenant's WIT world; return a cross-process transport handle.
        In-session the FakeProvisioner returns an inert stand-in that only records that it was made.
      * drain(tenant) — ⛔ OOB: stop admitting new work to the tenant's live wasmtime process and let
        in-flight requests finish before teardown.
      * teardown(tenant) — ⛔ OOB: kill the wasmtime process, delete the cgroup slice and netns,
        release the resource grant.

    The supervisor calls these; it never itself touches a kernel. Swapping FakeProvisioner for the
    real one is the ONLY place real isolation enters — and that swap is a destructive, on-target,
    C-5-gated operator step, not an in-session capability.
    """

    def provision(self, tenant: str, grant: ResourceGrant) -> None: ...

    def spawn(self, tenant: str) -> object: ...

    def drain(self, tenant: str) -> None: ...

    def teardown(self, tenant: str) -> None: ...


class _FakeInstanceHandle:
    """Inert stand-in for a per-tenant instance handle. Exposes `serve(agent_id, prompt)` so it can
    be registered into a MultiTenantHost route, but performs NO work and crosses NO process boundary.
    A real handle would wrap a transport to the tenant's isolated wasmtime process (operator-OOB)."""

    def __init__(self, tenant: str) -> None:
        self.tenant = tenant
        self.served: list[tuple[object, str]] = []

    def serve(self, agent_id: object, prompt: str) -> str:
        self.served.append((agent_id, prompt))
        # Reference only — echoes back; no real model, no real isolation.
        return f"fake-instance[{self.tenant}]:{prompt}"


class FakeProvisioner:
    """Call-recording InstanceProvisioner with NO OS effect — the in-session double.

    It exists so the supervisor's lifecycle/bookkeeping logic can be exercised deterministically
    without a kernel. It proves the SUPERVISOR is correct; it proves NOTHING about real isolation.
    `calls` is the ordered ledger of (method, tenant) the supervisor drove, so tests can assert
    per-tenant accounting and drain-before-teardown ordering.
    """

    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []
        self.grants: dict[str, ResourceGrant] = {}
        self.handles: dict[str, _FakeInstanceHandle] = {}

    def provision(self, tenant: str, grant: ResourceGrant) -> None:
        self.calls.append(("provision", tenant))
        self.grants[tenant] = grant

    def spawn(self, tenant: str) -> _FakeInstanceHandle:
        self.calls.append(("spawn", tenant))
        handle = _FakeInstanceHandle(tenant)
        self.handles[tenant] = handle
        return handle

    def drain(self, tenant: str) -> None:
        self.calls.append(("drain", tenant))

    def teardown(self, tenant: str) -> None:
        self.calls.append(("teardown", tenant))
        self.handles.pop(tenant, None)

    # -- convenience accessors for tests --------------------------------------------------------
    def methods_for(self, tenant: str) -> list[str]:
        return [m for (m, t) in self.calls if t == tenant]


# ---------------------------------------------------------------------------
# Real-provisioner argv (P3.1) — PURE, unit-tested command construction. These replace the
# commands that previously lived only as docstring prose (free to drift). subprocess EXECUTION needs
# root + systemd + a real Linux host and is OOB — it lives only behind SystemdWasmtimeProvisioner's
# execute=True; the default is a dry-run that records argv.
# ---------------------------------------------------------------------------
def _slug(tenant: str) -> str:
    """A well-formed systemd-unit / netns name from a tenant id. (argv is a list — no shell injection —
    but a unit/netns name must be sane.)"""
    s = re.sub(r"[^A-Za-z0-9_-]", "-", str(tenant)).strip("-")
    return s or "tenant"


def netns_add_argv(tenant: str) -> list[str]:
    """Create the tenant's named network namespace (egress-denied until wired to the proxy)."""
    return ["ip", "netns", "add", _slug(tenant)]


def netns_del_argv(tenant: str) -> list[str]:
    """Delete the tenant's named network namespace at teardown."""
    return ["ip", "netns", "delete", _slug(tenant)]


def systemd_wasmtime_argv(tenant: str, grant: "ResourceGrant", *, component_host: str = "./component-host") -> list[str]:
    """Spawn ONE tenant's isolated wasmtime instance under an OS cgroup cap + no-new-privileges, inside
    the tenant's egress-denied netns. Emits:
        systemd-run --scope --unit baseagent-<slug> -p MemoryMax=<mb>M -p NoNewPrivileges=yes
            -- ip netns exec <slug> <component_host>
    MemoryMax = the OS cgroup cap (LC-DoS gate); NoNewPrivileges (LC-no-new-privs); the netns
    (LC-T5 / EG deny-egress). wasmtime fuel/StoreLimits are enforced INSIDE component_host (wt-limits/)."""
    slug = _slug(tenant)
    return ["systemd-run", "--scope", "--unit", f"baseagent-{slug}",
            "-p", f"MemoryMax={int(grant.memory_max_mb)}M",
            "-p", "NoNewPrivileges=yes",
            "--", "ip", "netns", "exec", slug, component_host]


class _SystemdHandle:
    """Handle for a real per-tenant instance. `serve` would cross a process boundary to the isolated
    wasmtime instance — that transport is operator-OOB, so it raises here (never silently no-ops)."""

    def __init__(self, tenant: str) -> None:
        self.tenant = tenant

    def serve(self, agent_id: object, prompt: str):
        raise NotImplementedError(
            "cross-process transport to the isolated wasmtime instance is operator-OOB (build on target)")


class SystemdWasmtimeProvisioner:
    """Real `InstanceProvisioner` for P3.1 — one cgroup-capped, netns-isolated wasmtime process per
    tenant. ⛔ EXECUTION IS OPERATOR-OOB (root + systemd + a real Linux host). The default
    `execute=False` is a DRY-RUN that records the argv it WOULD run (so the commands are unit-testable
    in-sandbox); `execute=True` actually shells out — only on target. All argv comes from the pure,
    tested builders above; the ONLY OOB code path is `runner(argv)` under `execute=True`."""

    def __init__(self, *, execute: bool = False, component_host: str = "./component-host", runner=None) -> None:
        self.execute = execute
        self._component_host = component_host
        self._runner = runner or subprocess.run
        self._grants: dict[str, ResourceGrant] = {}
        self.commands: list[list[str]] = []  # ledger of argv (dry-run and executed)

    def _do(self, argv: list[str]) -> None:
        self.commands.append(argv)
        if self.execute:
            self._runner(argv, check=True)  # ⛔ OOB: needs root + systemd on target

    def provision(self, tenant: str, grant: ResourceGrant) -> None:
        self._grants[tenant] = grant
        self._do(netns_add_argv(tenant))
        # the deny-all-but-proxy nftables ruleset is applied by egress-netns-wiring.sh on target (OOB)

    def spawn(self, tenant: str) -> _SystemdHandle:
        self._do(systemd_wasmtime_argv(tenant, self._grants.get(tenant, ResourceGrant()),
                                       component_host=self._component_host))
        return _SystemdHandle(tenant)

    def drain(self, tenant: str) -> None:
        self._do(["systemctl", "stop", f"baseagent-{_slug(tenant)}.scope"])

    def teardown(self, tenant: str) -> None:
        self._do(netns_del_argv(tenant))


# ---------------------------------------------------------------------------
# The supervisor.
# ---------------------------------------------------------------------------
class TenantSupervisor:
    """Owns per-tenant `TenantInstance` records and drives their lifecycle through an
    `InstanceProvisioner` seam, registering each running instance's handle into a composed
    `MultiTenantHost`.

    Pure Python: all OS/wasmtime effect is delegated to the provisioner. Fail-closed on unknown /
    duplicate / capacity-exceeded admission and on invalid state transitions. Idempotent teardown.
    This is bookkeeping + ordering discipline — NOT a runtime boundary.
    """

    def __init__(
        self,
        host: MultiTenantHost,
        provisioner: InstanceProvisioner,
        capacity: int,
        restart_limit: int = 3,
    ) -> None:
        if capacity < 0:
            raise ValueError("capacity must be >= 0")
        self._host = host
        self._provisioner = provisioner
        self._capacity = capacity
        self._restart_limit = restart_limit
        self._instances: dict[str, TenantInstance] = {}

    # -- introspection --------------------------------------------------------------------------
    def tenants(self) -> tuple[str, ...]:
        return tuple(sorted(self._instances))

    def instance(self, tenant: str) -> TenantInstance:
        try:
            return self._instances[tenant]
        except KeyError:
            raise UnknownTenant(f"no instance record for tenant {tenant!r}") from None

    def state(self, tenant: str) -> LifecycleState:
        return self.instance(tenant).state

    def live_count(self) -> int:
        """Instances occupying a capacity slot (everything not yet torn down)."""
        return sum(1 for i in self._instances.values() if i.state is not LifecycleState.TORNDOWN)

    # -- internal transition helper (fail-closed) ----------------------------------------------
    def _transition(self, inst: TenantInstance, target: LifecycleState) -> None:
        if target not in _ALLOWED[inst.state]:
            raise InvalidTransition(
                f"tenant {inst.tenant!r}: {inst.state.value} -> {target.value} not permitted"
            )
        inst.history.append(inst.state)
        inst.state = target

    # -- admission ------------------------------------------------------------------------------
    def admit(self, tenant: str, grant: Optional[ResourceGrant] = None) -> TenantInstance:
        """Create a REQUESTED record for `tenant`. Fail-closed on duplicate and on capacity."""
        if tenant in self._instances and self._instances[tenant].state is not LifecycleState.TORNDOWN:
            raise DuplicateTenant(f"tenant {tenant!r} already has a live instance")
        if self.live_count() >= self._capacity:
            raise CapacityExceeded(
                f"capacity {self._capacity} reached; cannot admit tenant {tenant!r}"
            )
        inst = TenantInstance(tenant=tenant, grant=grant or ResourceGrant())
        self._instances[tenant] = inst
        return inst

    # -- lifecycle ------------------------------------------------------------------------------
    def provision(self, tenant: str) -> None:
        """REQUESTED -> PROVISIONED. Delegates to the provisioner's OOB provision seam."""
        inst = self.instance(tenant)
        self._transition(inst, LifecycleState.PROVISIONED)
        self._provisioner.provision(tenant, inst.grant)

    def start(self, tenant: str) -> None:
        """PROVISIONED -> RUNNING. Spawns the instance (OOB seam) and registers its handle as this
        tenant's route in the composed MultiTenantHost."""
        inst = self.instance(tenant)
        self._transition(inst, LifecycleState.RUNNING)
        inst.handle = self._provisioner.spawn(tenant)
        self._host.register(tenant, inst.handle)

    def mark_serving(self, tenant: str) -> None:
        """RUNNING -> SERVING (the instance is now taking traffic; bookkeeping only)."""
        self._transition(self.instance(tenant), LifecycleState.SERVING)

    def drain(self, tenant: str) -> None:
        """RUNNING/SERVING -> DRAINING. Delegates to the provisioner's OOB drain seam. Idempotent
        once DRAINING."""
        inst = self.instance(tenant)
        if inst.state is LifecycleState.DRAINING:
            return
        self._transition(inst, LifecycleState.DRAINING)
        self._provisioner.drain(tenant)
        inst.drained = True

    def teardown(self, tenant: str) -> None:
        """Drive the instance to TORNDOWN, ENFORCING drain-before-deprovision ordering. Idempotent:
        a second call on a torn-down instance is a no-op. Deregisters the tenant's route."""
        inst = self.instance(tenant)
        if inst.state is LifecycleState.TORNDOWN:
            return  # idempotent
        # Drain-before-deprovision: anything that reached RUNNING/SERVING must drain first, so the
        # provisioner call ledger always shows drain before teardown for a served instance.
        if inst.state in (LifecycleState.RUNNING, LifecycleState.SERVING):
            self.drain(tenant)
        if inst.state is LifecycleState.DRAINING:
            self._transition(inst, LifecycleState.TORNDOWN)
            self._provisioner.teardown(tenant)
        else:
            # REQUESTED / PROVISIONED: never served, nothing to drain. Release any provisioned
            # resources and mark torn down without a spurious drain.
            inst.history.append(inst.state)
            inst.state = LifecycleState.TORNDOWN
            self._provisioner.teardown(tenant)
        self._deregister_from_host(tenant)
        inst.handle = None

    def _deregister_from_host(self, tenant: str) -> None:
        """Remove the tenant's route via `MultiTenantHost.deregister` (the public, idempotent method
        added for OP4). No longer reaches into the host's private `_hosts` dict."""
        deregister = getattr(self._host, "deregister", None)
        if callable(deregister):
            deregister(tenant)

    # -- health / restart-decision (emits a decision; never performs it) -----------------------
    def record_probe(self, tenant: str, alive: bool) -> None:
        """Record a liveness probe result. A dead probe increments the failure count; this is pure
        bookkeeping — the real probe reading a live wasmtime process is operator-OOB."""
        inst = self.instance(tenant)
        inst.last_probe_alive = alive
        if not alive:
            inst.failure_count += 1

    def restart_decision(self, tenant: str) -> RestartDecision:
        """Return RESTART while the tenant's failure count is within the restart limit, else GIVE_UP.
        PURE: emits a decision, mutates nothing, spawns nothing. Acting on it is operator-OOB."""
        inst = self.instance(tenant)
        if inst.failure_count > self._restart_limit:
            return RestartDecision.GIVE_UP
        return RestartDecision.RESTART
