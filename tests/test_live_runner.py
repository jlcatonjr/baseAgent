"""Self-test for experiments/live/run_live.py at ZERO spend (stub backend).

Guards the operator-OOB live runner so a live run is never the first time it executes: verifies the
runner wires each tier's injected backend through the model-owned mediated seam, actually reaches the
LLM tier (H4 decisions > 0 at adequate scale), keeps the S1 two-control scaffold honest (paired,
can-reach-SUPPORTED, hollow-control aware), caps spend per-tier (budget split across seeds), refuses to
spend on the goose path without --confirm/--budget, and gates S2 on a proper decisions-row check. It
never touches the network — the stub's `.answer` returns a constant.
"""
import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

_spec = importlib.util.spec_from_file_location("run_live", ROOT / "experiments" / "live" / "run_live.py")
R = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(R)


def test_stub_backend_is_zero_spend_and_shaped():
    b = R.stub_backend_factory()()
    assert b.answer("anything") == "2"          # constant → deterministic, no network


def test_budget_is_per_tier_split_across_seeds():
    # a per-tier cap must NOT hand each seed the full budget (that was the seed-multiplier spend bug)
    assert R._per_seed_budget(200, [1, 2, 3, 4]) == 50
    assert R._per_seed_budget(200, [1, 2, 3, 4, 5, 6]) == 33
    assert R._per_seed_budget(1, [1, 2, 3]) == 1          # floor of 1, never 0


def test_s3_and_s2_reach_the_llm_tier_at_adequate_scale():
    bf = R.stub_backend_factory()
    r3 = R.run_s3(bf, [1, 2], 150, 30, 100)
    r2 = R.run_s2(bf, [1, 2], 150, 30, 100)
    # H4: the tier actually ran (decisions > 0) — not a silent all-fallback run mistaken for live.
    assert all(v["decisions"] > 0 for v in r3["per_seed"].values())
    assert all(v["decisions"] > 0 for v in r2["per_seed"].values())
    assert r3["report"] and r2["report"]        # every tier carries an S4 verdict string


def test_s1_two_control_is_paired_and_honest():
    bf = R.stub_backend_factory()
    r = R.run_s1(bf, [1, 2, 3], 120, 25, 90)
    # the scaffold must expose paired win fractions + the MOVED gate, not just means
    for key in ("win_fraction_vs_random", "win_fraction_vs_elitist", "moved_beyond_noise",
                "elitist_distinct_from_random", "beats_random", "beats_informed"):
        assert key in r
    # never claim SUPPORTED on a hollow control or without moving beyond noise
    if not r["elitist_distinct_from_random"]:
        assert "INCONCLUSIVE" in r["report"]
    if r["report"].startswith("SUPPORTED"):
        assert r["elitist_distinct_from_random"] and r["moved_beyond_noise"]
        assert r["beats_random"] and r["beats_informed"]


def test_goose_path_refuses_to_spend_without_confirm_and_budget():
    assert R.main(["--backend", "goose", "--tiers", "s10"]) == 2            # no --confirm
    assert R.main(["--backend", "goose", "--confirm", "--tiers", "s10"]) == 2  # no --budget


def test_h4_failure_detection_flags_a_silent_fallback():
    good = {"tier": "S10", "report": "INCONCLUSIVE-necessary-gates-pending"}
    bad = {"tier": "S3", "report": "FAIL-did-not-run (H4)"}
    assert R._h4_failures([good, bad]) == ["S3"]
    assert R._h4_failures([good]) == []


def test_s2_row_gate_closed_when_no_matching_row(tmp_path):
    empty = tmp_path / "log.csv"
    empty.write_text("timestamp,requesting_agent,action_reviewed,verdict,conditions,conditions_verified,signature\n")
    ok, reason = R.s2_row_cleared(empty, require_signature=False)
    assert not ok and "no S2" in reason
    # a REJECT row must not open the gate
    empty.write_text(
        "timestamp,requesting_agent,action_reviewed,verdict,conditions,conditions_verified,signature\n"
        "t,security,S2 policy breed,REJECT,x,yes,deadbeef\n")
    ok, reason = R.s2_row_cleared(empty, require_signature=False)
    assert not ok


def test_s2_row_gate_opens_on_pass_family_verified_row(tmp_path):
    log = tmp_path / "log.csv"
    log.write_text(
        "timestamp,requesting_agent,action_reviewed,verdict,conditions,conditions_verified,signature\n"
        "t,security,S2 policy breed bounded-DSL,CONDITIONAL PASS,I1-I9,yes,deadbeef\n")
    ok, reason = R.s2_row_cleared(log, require_signature=False)   # semantic check (no signing key in test)
    assert ok and "cleared" in reason
    # signature required but key absent → fail-closed
    ok2, reason2 = R.s2_row_cleared(log, require_signature=True)
    assert not ok2 and "signature" in reason2.lower()


def test_run_writes_json_and_summary(tmp_path):
    bf = R.stub_backend_factory()
    out = tmp_path / "live"
    results = R.run(["s10", "s3"], bf, [1], 100, 15, 50, out_dir=out)
    assert (out / "SUMMARY.md").exists()
    assert (out / "S10.json").exists() and (out / "S3.json").exists()
    assert {r["tier"] for r in results} == {"S10", "S3"}
