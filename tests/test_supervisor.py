"""Lifecycle / bookkeeping gates for the per-tenant supervisor (serve/deploy/supervisor.py, OP4 / A4).

These prove the SUPERVISOR'S LOGIC ONLY — admission, transitions, call accounting, drain-before-
teardown ordering, route register/deregister, restart-decision, per-tenant separation of bookkeeping.
They assert NOTHING about real isolation: everything runs against the call-recording FakeProvisioner,
which has no OS effect. Real per-tenant isolation (one wasmtime process per tenant in its own
netns + cgroup) is operator-OOB (see the module header and serve/deploy/linux-e2e/run.sh). T6 and
host-as-TCB remain bounded, never closed — nothing here changes that.
"""
import pytest

from serve.tenancy import MultiTenantHost, TenantDenied
from serve.deploy.supervisor import (
    TenantSupervisor,
    FakeProvisioner,
    ResourceGrant,
    LifecycleState,
    RestartDecision,
    DuplicateTenant,
    CapacityExceeded,
    UnknownTenant,
    InvalidTransition,
    InstanceProvisioner,
)


def _sup(capacity=4, restart_limit=3):
    host = MultiTenantHost()
    prov = FakeProvisioner()
    sup = TenantSupervisor(host, prov, capacity=capacity, restart_limit=restart_limit)
    return sup, host, prov


def _run_to_serving(sup, tenant, grant=None):
    sup.admit(tenant, grant)
    sup.provision(tenant)
    sup.start(tenant)
    sup.mark_serving(tenant)


# -- admission (fail-closed) -----------------------------------------------------------------------
def test_admit_creates_requested_record():
    sup, _, _ = _sup()
    inst = sup.admit("A")
    assert inst.state is LifecycleState.REQUESTED
    assert sup.tenants() == ("A",)


def test_duplicate_tenant_fails_closed():
    sup, _, _ = _sup()
    sup.admit("A")
    with pytest.raises(DuplicateTenant):
        sup.admit("A")


def test_capacity_exceeded_fails_closed():
    sup, _, _ = _sup(capacity=1)
    sup.admit("A")
    with pytest.raises(CapacityExceeded):
        sup.admit("B")


def test_torndown_slot_is_reclaimed():
    sup, _, _ = _sup(capacity=1)
    _run_to_serving(sup, "A")
    with pytest.raises(CapacityExceeded):     # slot occupied while A is live
        sup.admit("B")
    sup.teardown("A")
    sup.admit("B")                            # slot freed → B admits into the one capacity slot
    assert sup.state("B") is LifecycleState.REQUESTED


# -- unknown tenant (fail-closed) ------------------------------------------------------------------
@pytest.mark.parametrize("op", ["provision", "start", "drain", "teardown", "mark_serving"])
def test_lifecycle_ops_on_unknown_tenant_fail_closed(op):
    sup, _, _ = _sup()
    with pytest.raises(UnknownTenant):
        getattr(sup, op)("ghost")


def test_probe_and_state_on_unknown_tenant_fail_closed():
    sup, _, _ = _sup()
    with pytest.raises(UnknownTenant):
        sup.state("ghost")
    with pytest.raises(UnknownTenant):
        sup.record_probe("ghost", alive=True)
    with pytest.raises(UnknownTenant):
        sup.restart_decision("ghost")


# -- invalid transitions (fail-closed) -------------------------------------------------------------
def test_start_before_provision_fails_closed():
    sup, _, _ = _sup()
    sup.admit("A")
    with pytest.raises(InvalidTransition):
        sup.start("A")


def test_mark_serving_before_running_fails_closed():
    sup, _, _ = _sup()
    sup.admit("A")
    sup.provision("A")
    with pytest.raises(InvalidTransition):
        sup.mark_serving("A")


# -- full lifecycle + per-tenant provisioner call accounting ---------------------------------------
def test_full_lifecycle_records_provisioner_calls_in_order():
    sup, _, prov = _sup()
    _run_to_serving(sup, "A")
    sup.teardown("A")
    assert sup.state("A") is LifecycleState.TORNDOWN
    assert prov.methods_for("A") == ["provision", "spawn", "drain", "teardown"]


def test_drain_before_deprovision_ordering():
    sup, _, prov = _sup()
    _run_to_serving(sup, "A")
    sup.teardown("A")
    methods = prov.methods_for("A")
    assert methods.index("drain") < methods.index("teardown")


def test_explicit_drain_then_teardown_does_not_double_drain():
    sup, _, prov = _sup()
    _run_to_serving(sup, "A")
    sup.drain("A")            # explicit drain
    sup.teardown("A")         # must not drain a second time
    assert prov.methods_for("A") == ["provision", "spawn", "drain", "teardown"]


# -- route registration into the composed MultiTenantHost ------------------------------------------
def test_start_registers_route_into_multitenant_host():
    sup, host, prov = _sup()
    _run_to_serving(sup, "A")
    assert "A" in host.tenants()
    # the registered handle is the FakeProvisioner's inert stand-in and routes through it
    assert host.serve("A", "agent", "hi") == "fake-instance[A]:hi"


def test_teardown_deregisters_route():
    sup, host, _ = _sup()
    _run_to_serving(sup, "A")
    sup.teardown("A")
    assert "A" not in host.tenants()
    with pytest.raises(TenantDenied):
        host.serve("A", "agent", "hi")


# -- idempotent teardown ---------------------------------------------------------------------------
def test_teardown_is_idempotent():
    sup, host, prov = _sup()
    _run_to_serving(sup, "A")
    sup.teardown("A")
    sup.teardown("A")        # second call is a no-op
    sup.teardown("A")
    assert prov.methods_for("A").count("teardown") == 1
    assert sup.state("A") is LifecycleState.TORNDOWN
    assert "A" not in host.tenants()


def test_teardown_of_provisioned_but_never_started_skips_drain():
    sup, _, prov = _sup()
    sup.admit("A")
    sup.provision("A")
    sup.teardown("A")        # never served → nothing to drain
    assert prov.methods_for("A") == ["provision", "teardown"]
    assert sup.state("A") is LifecycleState.TORNDOWN


# -- no cross-tenant leakage in the bookkeeping ----------------------------------------------------
def test_no_cross_tenant_leakage_in_bookkeeping():
    sup, host, prov = _sup()
    _run_to_serving(sup, "A")
    _run_to_serving(sup, "B")
    # act only on A
    sup.record_probe("A", alive=False)
    sup.teardown("A")
    # B is untouched: state, route, failure count, and provisioner ledger all independent
    assert sup.state("B") is LifecycleState.SERVING
    assert "B" in host.tenants()
    assert sup.instance("B").failure_count == 0
    assert prov.methods_for("B") == ["provision", "spawn"]
    # A's calls never got attributed to B
    assert all(t == "A" for (m, t) in prov.calls if m == "teardown")


def test_per_tenant_grant_is_recorded_independently():
    sup, _, prov = _sup()
    sup.admit("A", ResourceGrant(memory_max_mb=256, label="A"))
    sup.admit("B", ResourceGrant(memory_max_mb=1024, label="B"))
    sup.provision("A")
    sup.provision("B")
    assert prov.grants["A"].memory_max_mb == 256
    assert prov.grants["B"].memory_max_mb == 1024


# -- restart decision: emitted, never performed ----------------------------------------------------
def test_restart_decision_emits_restart_then_give_up():
    sup, _, prov = _sup(restart_limit=2)
    _run_to_serving(sup, "A")
    calls_before = len(prov.calls)
    assert sup.restart_decision("A") is RestartDecision.RESTART   # 0 failures
    for _ in range(2):
        sup.record_probe("A", alive=False)
    assert sup.restart_decision("A") is RestartDecision.RESTART   # 2 == limit
    sup.record_probe("A", alive=False)
    assert sup.restart_decision("A") is RestartDecision.GIVE_UP   # 3 > limit
    # asking for a decision performs nothing against the provisioner
    assert len(prov.calls) == calls_before


def test_record_probe_updates_liveness_bookkeeping():
    sup, _, _ = _sup()
    _run_to_serving(sup, "A")
    assert sup.instance("A").last_probe_alive is None
    sup.record_probe("A", alive=True)
    assert sup.instance("A").last_probe_alive is True
    assert sup.instance("A").failure_count == 0
    sup.record_probe("A", alive=False)
    assert sup.instance("A").last_probe_alive is False
    assert sup.instance("A").failure_count == 1


# -- seam / honesty guards -------------------------------------------------------------------------
def test_fake_provisioner_satisfies_the_provisioner_protocol():
    assert isinstance(FakeProvisioner(), InstanceProvisioner)


def test_module_header_declares_reference_not_a_boundary():
    import serve.deploy.supervisor as mod
    doc = (mod.__doc__ or "").lower()
    assert "reference, not a runtime boundary" in doc
    assert "operator-oob" in doc
    # honesty: the file must not claim the permanent residuals are closed
    for banned in ("t6 closed", "host-as-tcb closed", "isolation is closed"):
        assert banned not in doc


# --- P3.1 (O3): SystemdWasmtimeProvisioner — tested argv builders + dry-run ------------------------
def test_systemd_wasmtime_argv_is_exact():
    from serve.deploy.supervisor import systemd_wasmtime_argv
    argv = systemd_wasmtime_argv("tenant a!", ResourceGrant(memory_max_mb=256), component_host="./component-host")
    assert argv == ["systemd-run", "--scope", "--unit", "baseagent-tenant-a",
                    "-p", "MemoryMax=256M", "-p", "NoNewPrivileges=yes",
                    "--", "ip", "netns", "exec", "tenant-a", "./component-host"]


def test_netns_argv():
    from serve.deploy.supervisor import netns_add_argv, netns_del_argv
    assert netns_add_argv("t") == ["ip", "netns", "add", "t"]
    assert netns_del_argv("t") == ["ip", "netns", "delete", "t"]


def test_dry_run_provisioner_records_argv_and_never_executes():
    from serve.deploy.supervisor import SystemdWasmtimeProvisioner
    ran = []
    prov = SystemdWasmtimeProvisioner(execute=False, runner=lambda *a, **k: ran.append(a))
    prov.provision("t", ResourceGrant(memory_max_mb=128))
    handle = prov.spawn("t")
    prov.drain("t")
    prov.teardown("t")
    assert ran == []                                   # execute=False → NEVER shells out
    assert prov.commands[0] == ["ip", "netns", "add", "t"]
    assert prov.commands[1][:3] == ["systemd-run", "--scope", "--unit"] and "MemoryMax=128M" in prov.commands[1]
    assert prov.commands[-1] == ["ip", "netns", "delete", "t"]
    with pytest.raises(NotImplementedError):           # the cross-process transport is OOB
        handle.serve("a", "hi")


def test_execute_true_invokes_runner_with_argv():
    from serve.deploy.supervisor import SystemdWasmtimeProvisioner
    ran = []
    prov = SystemdWasmtimeProvisioner(execute=True, runner=lambda argv, check: ran.append(argv))
    prov.provision("t", ResourceGrant())
    assert ran and ran[0] == ["ip", "netns", "add", "t"]   # execute=True → runner called with the argv


def test_supervisor_drives_dry_run_provisioner_end_to_end():
    from serve.deploy.supervisor import SystemdWasmtimeProvisioner
    prov = SystemdWasmtimeProvisioner(execute=False)
    sup = TenantSupervisor(MultiTenantHost(), prov, capacity=2)
    sup.admit("t", ResourceGrant(memory_max_mb=64)); sup.provision("t"); sup.start("t"); sup.teardown("t")
    assert [c[0] for c in prov.commands] == ["ip", "systemd-run", "systemctl", "ip"]  # add, spawn, stop, delete
