"""baseagent.production.spend (E2-12; @security e2-12-confirmatory-runner-design-2026-11-23, conditions 3-5): the one
source of the spend arithmetic, the per-run ledger and its one-shot permits, the armed transport. Offline: temporary
files, no key, no network."""
import json
import math
import multiprocessing
import pathlib

import pytest

from baseagent.production import spend as SP
from experiments.harness import _live_spend as LS
from experiments.harness import k2_preflight as K2
from augment.backends import openrouter as OR

ROOT = pathlib.Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------- one source (condition 5)
def test_the_arithmetic_has_one_source():
    assert LS.committed is SP.committed and LS.over_cap is SP.over_cap and LS.settled_cost is SP.settled_cost
    assert LS.CAP_SLACK == SP.CAP_SLACK and K2.PROMPT_OVERHEAD_TOKENS == SP.PROMPT_OVERHEAD_TOKENS == 64


@pytest.mark.parametrize("max_tokens", [None, 1, 64, 4096])
@pytest.mark.parametrize("nbytes", [0, 1, 1000, 50000])
def test_k2_worst_case_is_spends_over_a_grid(max_tokens, nbytes):
    snap = OR.load_snapshot("openai/gpt-6-luna")
    body = {"messages": [{"role": "user", "content": "x" * nbytes}]}
    t = OR.endpoint_tariff(snap, "openai")
    n = len(json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode())
    want = (n + 64) * t["prompt"] + (max_tokens or 0) * max(t["completion"], t.get("internal_reasoning", 0.0)) \
        + t.get("request", 0.0)
    assert K2.worst_case(snap, "openai", body, max_tokens) == SP.worst_case(snap, "openai", body, max_tokens)
    assert math.isclose(SP.worst_case(snap, "openai", body, max_tokens), want, rel_tol=0, abs_tol=0)


def test_a_zero_worst_case_is_refused_and_k2_keeps_its_systemexit(monkeypatch):
    monkeypatch.setattr(OR, "endpoint_tariff", lambda s, p: {"prompt": 0.0, "completion": 0.0})
    with pytest.raises(SP.Refused, match="refusing to reserve"):
        SP.worst_case({}, "x", {}, 10)
    with pytest.raises(SystemExit, match="refusing to reserve"):
        K2.worst_case({}, "x", {}, 10)


def test_settled_cost_and_over_cap():
    assert SP.settled_cost(0.5, 1.0) == 0.5 and SP.settled_cost(None, 1.0) == 1.0 and SP.settled_cost(True, 1.0) == 1.0
    assert SP.settled_cost(float("nan"), 1.0) == 1.0 and SP.settled_cost(-1, 1.0) == 1.0
    assert SP.over_cap(1.0, 0.5, 1.4) and not SP.over_cap(1.0, 0.5, 1.5)


# ---------------------------------------------------------------- the ledger (condition 4)
def _ledger(tmp_path, caps=None, total=10.0, scope="abc123def456"):
    caps = caps or {"b1/LC-0": 1.0, "b1/LC-0-L": 5.0}

    def cap_for(k):
        if k not in caps:
            raise SP.Refused(f"no cap for {k}")
        return caps[k]
    return SP.RunLedger(tmp_path / "ledger.jsonl", scope=scope, plan_total=total, cap_for=cap_for)


def test_a_run_stops_at_its_cap_and_a_resume_continues_its_spend(tmp_path):
    L = _ledger(tmp_path)
    L.reserve(0.6, "b1/LC-0", "r1")
    with pytest.raises(SP.Refused, match="^STOP: run b1/LC-0"):
        L.reserve(0.6, "b1/LC-0", "r2")
    L2 = _ledger(tmp_path)                                   # a resume: a fresh ledger object, the same file
    assert math.isclose(L2.committed_for("b1/LC-0"), 0.6)
    with pytest.raises(SP.Refused, match="^STOP"):
        L2.reserve(0.6, "b1/LC-0", "r3")
    L2.reserve(0.6, "b1/LC-0-L", "r1")                        # another run has its own cap


def test_settling_lowers_the_committed_spend_and_a_cost_above_its_reservation_halts(tmp_path):
    L = _ledger(tmp_path)
    rid = L.reserve(0.9, "b1/LC-0", "r1")
    assert L.settle(rid, 0.1, 0.9) == 0.1
    L.reserve(0.85, "b1/LC-0", "r2")                         # 0.1 + 0.85 <= 1.0
    rid = L.reserve(1.0, "b1/LC-0-L", "r1")
    with pytest.raises(SP.Refused, match="^HALT: reported cost"):
        L.settle(rid, 1.5, 1.0)
    rows = [json.loads(x) for x in (tmp_path / "ledger.jsonl").read_text().splitlines()]
    assert rows[-1] == {"kind": "settle", "id": rid, "usd": 1.5}  # recorded before the halt


def test_the_plan_total_binds_and_scopes_never_mix(tmp_path):
    L = _ledger(tmp_path, caps={"b1/LC-0": 5.0, "b2/LC-0": 5.0}, total=6.0)
    L.reserve(4.0, "b1/LC-0", "r1")
    with pytest.raises(SP.Refused, match="^STOP: the plan"):
        L.reserve(4.0, "b2/LC-0", "r1")
    other = _ledger(tmp_path, caps={"b1/LC-0": 5.0}, total=6.0, scope="ffffffffffff")
    other.reserve(4.0, "b1/LC-0", "r1")                       # another plan's spend is its own


def test_refusals(tmp_path):
    L = _ledger(tmp_path)
    for bad in (0, -1, float("inf"), float("nan"), True):
        with pytest.raises(SP.Refused, match="non-positive"):
            L.reserve(bad, "b1/LC-0", "r")
    with pytest.raises(SP.Refused, match="no cap"):
        L.reserve(0.1, "b9/LX-9", "r")
    (tmp_path / "ledger.jsonl").write_text('{"kind": "reserve"}\n')
    with pytest.raises(SP.Refused, match="malformed"):
        L.reserve(0.1, "b1/LC-0", "r")
    with pytest.raises(SP.Refused):
        SP.RunLedger(tmp_path / "x", scope="", plan_total=1.0, cap_for=lambda k: 1.0)
    assert not issubclass(SP.Refused, SystemExit)


def _reserve_many(path, n):
    L = SP.RunLedger(path, scope="s", plan_total=1000.0, cap_for=lambda k: 1000.0)
    for i in range(n):
        L.reserve(0.01, "b1/LC-0", f"r{i}")


def test_two_processes_share_one_ledger(tmp_path):
    path = tmp_path / "ledger.jsonl"
    ps = [multiprocessing.get_context("spawn").Process(target=_reserve_many, args=(path, 50)) for _ in range(2)]
    for p in ps:
        p.start()
    for p in ps:
        p.join(60)
    rows = [json.loads(x) for x in path.read_text().splitlines()]
    assert len(rows) == 100 and all(r["kind"] == "reserve" for r in rows)


# ---------------------------------------------------------------- permits and the armed transport (condition 3)
def test_a_reservation_arms_one_permit(tmp_path):
    L = _ledger(tmp_path)
    with pytest.raises(SP.Refused, match="no reservation armed"):
        L.permit.consume()
    L.reserve(0.1, "b1/LC-0", "r1")
    L.reserve(0.1, "b1/LC-0", "r2")                          # never accumulated: one permit
    L.permit.consume()
    with pytest.raises(SP.Refused, match="no reservation armed"):
        L.permit.consume()


def test_read_env_key(tmp_path):
    with pytest.raises(SP.Refused, match="not found"):
        SP.read_env_key(tmp_path / ".env")
    (tmp_path / ".env").write_text("OTHER=1\nexport openrouter_API_KEY='sk-x'\n")
    assert SP.read_env_key(tmp_path / ".env") == "sk-x"
    (tmp_path / ".env").write_text("OTHER=1\n")
    with pytest.raises(SP.Refused, match="no OPENROUTER_API_KEY") as e:
        SP.read_env_key(tmp_path / ".env")
    assert "sk-" not in str(e.value)


def test_common_root_is_the_main_checkout():
    assert SP.common_root(ROOT / "pyproject.toml").is_dir()
    with pytest.raises(SP.Refused, match="not in a git checkout"):
        SP.common_root("/")


def test_a_permit_is_per_thread_and_bound_to_its_reservation(tmp_path):
    """E2-13, @security S4: the reservation arms the reserving thread's permit with its id and run key; a transport
    call from any other thread finds none and is refused; disarm clears it after the attempt."""
    import threading
    L = _ledger(tmp_path)
    rid = L.reserve(0.1, "b1/LC-0", "r1")
    assert L.permit.armed() == (rid, "abc123def456/b1/LC-0") and len(rid) == 16
    other = []
    t = threading.Thread(target=lambda: other.append(pytest.raises(SP.Refused, L.permit.consume) and "refused"))
    t.start()
    t.join()
    assert other == ["refused"]
    L.permit.disarm()
    with pytest.raises(SP.Refused, match="no reservation armed"):
        L.permit.consume()


def test_reservation_ids_are_random(tmp_path):
    L = _ledger(tmp_path, caps={"b1/LC-0": 100.0}, total=100.0)
    ids = {L.reserve(0.01, "b1/LC-0", "r") for _ in range(50)}
    assert len(ids) == 50


def test_run_ledger_incremental_sync_equivalence_and_fail_closed(tmp_path):
    """Incremental RunLedger reads stay bit-for-bit equivalent to full re-reads and fail closed on tampering."""
    import json
    from baseagent.production import spend as SP

    p = tmp_path / "ledger.jsonl"
    with p.open("w") as fh:
        for i in range(200):
            fh.write(json.dumps({"kind": "reserve", "id": f"old{i}", "key": "oldscope/b1/LC-0", "usd": 0.01, "what": "x"}) + "\n")
            fh.write(json.dumps({"kind": "settle", "id": f"old{i}", "usd": 0.002}) + "\n")

    led = SP.RunLedger(p, scope="newscope", plan_total=10.0, cap_for=lambda k: 5.0)
    for i in range(20):
        rk = f"b{i % 4}/LC-0"
        rid = led.reserve(0.05, rk, "test")
        if i % 2 == 0:
            led.settle(rid, 0.01, 0.05)

    fresh = SP.RunLedger(p, scope="newscope", plan_total=10.0, cap_for=lambda k: 5.0)
    for b in range(4):
        rk = f"b{b}/LC-0"
        assert abs(led.committed_for(rk) - fresh.committed_for(rk)) < 1e-12
    assert abs(led._scope_total - fresh.committed_for("")) < 1e-12

    # Fail closed on malformed appended line (without advancing offset past it)
    with p.open("a") as fh:
        fh.write("{malformed\n")
    for _ in range(2):
        try:
            led.reserve(0.01, "b0/LC-0", "bad")
            raise AssertionError("expected Refused on malformed line")
        except SP.Refused:
            pass

    # Reset cache cleanly on truncation/replacement
    p.write_text("")
    assert led.committed_for("b0/LC-0") == 0.0
    led.reserve(0.05, "b0/LC-0", "after_trunc")
    assert abs(led.committed_for("b0/LC-0") - 0.05) < 1e-12


def test_the_incremental_ledger_decides_as_a_full_read_does_when_run_names_overlap(tmp_path):
    """Run `b1/LC-0` is a prefix of `b1/LC-0-M`. A full read summed a run by its key's prefix, so the first also counted
    the second; each decision here is compared with that rule, computed afresh from the file."""
    import random
    rnd, path = random.Random(7), tmp_path / "ledger.jsonl"
    led = SP.RunLedger(path, scope="p", plan_total=9.0, cap_for=lambda k: 1.0)
    keys = [f"b{b}/{c}" for b in (1, 2) for c in ("LC-0", "LC-0-M", "LC-R", "LC-R-M", "LU-0")] + ["b10/LC-0", "b1"]

    def full(prefix):
        rows = [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []
        settled = {r["id"]: r["usd"] for r in rows if r["kind"] == "settle"}
        return sum(settled.get(r["id"], r["usd"]) for r in rows
                   if r["kind"] == "reserve" and r["key"].startswith(prefix))

    refused = 0
    for _ in range(900):
        k, usd = rnd.choice(keys), round(rnd.uniform(0.005, 0.05), 4)
        want = not (SP.over_cap(full(f"p/{k}"), usd, 1.0) or SP.over_cap(full("p/"), usd, 9.0))
        try:
            rid = led.reserve(usd, k, "t")
        except SP.Refused:
            assert not want, k
            refused += 1
            continue
        assert want, k
        if rnd.random() < 0.7:
            led.settle(rid, usd * rnd.random(), usd)
        assert led.committed_for(k) == pytest.approx(full(f"p/{k}"), abs=1e-9)
    assert refused > 50
