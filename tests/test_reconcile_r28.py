"""reconcile_r28: the c2 reconciliation of receipts flagged cost_unreported_r28 (no network: a fake GET)."""
import ast
import glob
import json
import os
import pathlib

import pytest

from experiments.harness import reconcile_r28 as R

PROD = pathlib.Path(__file__).resolve().parents[1] / "experiments" / "agenticcapital_production"


@pytest.fixture
def production():
    """`llm_runner._record_files` and `journal.scan_journal`, taken from source and run alone: the production layer
    refuses to import outside the pinned harness checkout, and these two functions need none of it."""
    ns = {"glob": glob, "os": os, "json": json, "JournalCorrupt": R.JournalCorrupt}
    for f, names in (("llm_runner.py", {"_record_files"}), ("journal.py", {"_parse_record", "scan_journal"})):
        tree = ast.parse((PROD / f).read_text())
        mod = ast.Module(body=[n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names],
                         type_ignores=[])
        exec(compile(mod, f, "exec"), ns)
    return ns["scan_journal"], ns["_record_files"]


def _write(path, recs, torn=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = "".join(json.dumps(r) + "\n" for r in recs)
    if torn:
        data += '{"j": "recv", "rid": 9'
    path.write_text(data)


def _req(rid, reserve):
    return {"j": "req", "rid": rid, "key": f"k{rid}", "reserve": reserve, "pricing_rev": 0}


def _recv(rid, gid, flagged=True, cost=0.0001, src="tokens"):
    r = {"j": "recv", "rid": rid, "key": f"k{rid}", "reply": "3", "meta": {"generation_id": gid},
         "cost": cost, "cost_source": src}
    if flagged:
        r[R.FLAG] = True
    return r


def _get(charges, status=200):
    calls = []

    def get(url, key, timeout):
        calls.append((url, key))
        gid = url.rsplit("=", 1)[1]
        if gid not in charges:
            return 404, b'{"error": {"message": "not found"}}'
        return status, json.dumps({"data": {"total_cost": charges[gid], "provider_name": "Google AI Studio",
                                            "model": "google/gemini-2.5-flash-lite"}}).encode()
    get.calls = calls
    return get


@pytest.fixture
def run_dir(tmp_path):
    d = tmp_path / "gemini"
    _write(d / "r1.journal.jsonl", [_req(1, 0.001), _recv(1, "gen-a"), _req(2, 0.001), _recv(2, "gen-b"),
                                    _req(3, 0.001), _recv(3, "gen-c", flagged=False, src="reported")], torn=True)
    _write(d / "cohort0" / "s.calllog.jsonl", [_req(1, 0.002), _recv(1, "gen-d")])
    _write(d / "x.torn-1.journal.jsonl", [_req(1, 0.001), _recv(1, "gen-z")])        # set-aside bytes: not read
    return d


def test_record_files_and_reader_follow_the_production_rules(run_dir, production):
    scan_journal, record_files = production
    assert R.record_files(run_dir) == record_files(str(run_dir))
    for p in R.record_files(run_dir):
        assert R.scan_records(p) == scan_journal(p)[0]


def test_corruption_is_refused_before_any_key(tmp_path, monkeypatch):
    d = tmp_path / "bad"
    d.mkdir()
    (d / "r.journal.jsonl").write_text('{"j": "req"\n{"j": "recv", "rid": 1}\n')
    monkeypatch.setattr(R.MP, "read_env_key", lambda p: pytest.fail("the key was read"))
    assert R.main([str(d), "--out", str(tmp_path / "r.json")]) == 2


def test_only_flagged_receipts_with_their_own_reservation(run_dir):
    items = R.flagged_receipts(run_dir)
    assert sorted((i["file"], i["rid"], i["reserve"], i["generation_id"]) for i in items) == [
        ("cohort0/s.calllog.jsonl", 1, 0.002, "gen-d"),
        ("r1.journal.jsonl", 1, 0.001, "gen-a"),
        ("r1.journal.jsonl", 2, 0.001, "gen-b")]


def test_verdicts_ok_excess_unreconciled(run_dir):
    get = _get({"gen-a": 0.0009, "gen-d": 0.0025})                  # gen-b has no stats: unreconciled
    rep = R.reconcile(R.flagged_receipts(run_dir), "sk-test", get=get, sleep=lambda s: None)
    v = {r["generation_id"]: r["verdict"] for r in rep["receipts"]}
    assert v == {"gen-a": "ok", "gen-b": "unreconciled", "gen-d": "excess"}
    assert rep["counts"] == {"ok": 1, "excess": 1, "unreconciled": 1}
    assert rep["excess_usd"] == pytest.approx(0.0005)
    assert len([c for c in get.calls if c[0].endswith("gen-b")]) == 1 + len(R.MP.GEN_BACKOFF_S)   # retried


def test_unusable_id_and_missing_charge_are_unreconciled():
    assert R.fetch_charge("***", "k")["error"] == "no usable generation_id"
    got = R.fetch_charge("gen-a", "k", lambda u, k, t: (200, b'{"data": {"model": "m"}}'), sleep=lambda s: None)
    assert not got["ok"] and "no charge field" in got["error"]


def test_auth_errors_are_not_retried():
    n = []
    got = R.fetch_charge("gen-a", "k", lambda u, k, t: (n.append(1), (401, b'{"error": {}}'))[1],
                         sleep=lambda s: None)
    assert not got["ok"] and len(n) == 1


def test_main_reads_no_key_when_nothing_is_flagged(tmp_path, monkeypatch):
    d = tmp_path / "gpt"
    _write(d / "r.journal.jsonl", [_req(1, 0.001), _recv(1, "gen-a", flagged=False, src="reported")])
    monkeypatch.setattr(R.MP, "read_env_key", lambda p: pytest.fail("the key was read"))
    out = tmp_path / "rep.json"
    assert R.main([str(d), "--out", str(out)]) == 0
    assert json.loads(out.read_text())["flagged"] == 0 and out.with_suffix(".md").exists()


def test_main_fails_closed_and_never_overwrites(run_dir, tmp_path, monkeypatch):
    monkeypatch.setattr(R.MP, "read_env_key", lambda p: "sk-test")
    monkeypatch.setattr(R.MP, "_check_env_file", lambda p: None)
    out = tmp_path / "rep.json"
    assert R.main([str(run_dir), "--out", str(out)], get=_get({"gen-a": 0.0001, "gen-b": 0.0001, "gen-d": 0.0001}),
                  sleep=lambda s: None) == 0
    assert "sk-test" not in out.read_text() and "sk-test" not in out.with_suffix(".md").read_text()
    assert R.main([str(run_dir), "--out", str(out)], get=_get({})) == 2           # exists: refused
    out2 = tmp_path / "rep2.json"
    assert R.main([str(run_dir), "--out", str(out2)], get=_get({"gen-a": 0.0001}), sleep=lambda s: None) == 1


def test_refusals_before_any_key(tmp_path, monkeypatch):
    monkeypatch.setattr(R.MP, "read_env_key", lambda p: pytest.fail("the key was read"))
    assert R.main([str(tmp_path / "missing"), "--out", str(tmp_path / "r.json")]) == 2
    assert R.main([str(tmp_path), "--out", str(tmp_path / "r.txt")]) == 2


def test_non_finite_charge_or_reservation_is_unreconciled():
    ok = {"ok": True, "charge": 0.0001}
    assert R.classify({"reserve": 0.001}, ok) == "ok"
    for reserve, charge in ((float("nan"), 0.0001), (0.001, float("nan")), (0.001, float("inf")), (True, 0.0001),
                            (0.001, True), (None, 0.0001)):
        assert R.classify({"reserve": reserve}, {"ok": True, "charge": charge}) == "unreconciled"
    got = R.fetch_charge("gen-a", "k", lambda u, k, t: (200, b'{"data": {"total_cost": NaN}}'), sleep=lambda s: None)
    assert not got["ok"]


def test_out_inside_the_run_dir_is_refused(run_dir, monkeypatch):
    monkeypatch.setattr(R.MP, "read_env_key", lambda p: pytest.fail("the key was read"))
    assert R.main([str(run_dir), "--out", str(run_dir / "rep.json")]) == 2
    assert R.main([str(run_dir), "--out", str(run_dir / "cohort0" / "rep.json")]) == 2


def test_key_echoed_in_journal_strings_never_reaches_the_report(tmp_path, monkeypatch):
    key = "sk-or-v1-secretsecret"
    d = tmp_path / "gemini"
    _write(d / "r.journal.jsonl", [_req(1, 0.001), dict(_recv(1, key + "x"), cost_source=key)])
    monkeypatch.setattr(R.MP, "read_env_key", lambda p: key)
    monkeypatch.setattr(R.MP, "_check_env_file", lambda p: None)
    out = tmp_path / "rep.json"
    assert R.main([str(d), "--out", str(out)], get=_get({}), sleep=lambda s: None) == 1
    for p in (out, out.with_suffix(".md")):
        assert key not in p.read_text()
