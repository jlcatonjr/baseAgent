"""baseagent.analytics: F1 collection, F2 run records, F3 batches and the scoped writer (report 06 §6.1)."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import time
from types import MappingProxyType

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from baseagent import Agent, Model  # noqa: E402
from baseagent.analytics import (Collector, Declaration, DeclarationError, OutputDir, OutputDirError,  # noqa: E402
                                 Reporter, code_identity, freeze, run_one)
from baseagent.analytics import batch  # noqa: E402
from baseagent.checks import _schema  # noqa: E402
from baseagent.checks import runs as runs_check  # noqa: E402
from models.analytics_specs import SCHELLING, Spec  # noqa: E402


# -- a tiny plain model ---------------------------------------------------------------------------------------------
class Counter(Agent):
    __slots__ = ("n",)

    def __init__(self, aid):
        super().__init__(aid)
        self.n = 0

    def step(self):
        self.n += 1


class Toy(Model):
    def __init__(self, seed=0, agents=3, fail_at=None, sleep=0.0):
        super().__init__(seed=seed)
        for i in range(agents):
            self.add(Counter(i))
        self.fail_at, self.sleep = fail_at, sleep

    def step(self):
        if self.fail_at is not None and self.ticks + 1 == self.fail_at:
            raise RuntimeError("boom\nsecond line is dropped")
        time.sleep(self.sleep)
        super().step()

    def total(self):
        return sum(a.n for a in self.agents) + self.rng.random() * 0   # draws, so the seed matters to the stream


def toy_decl(**kw):
    seen = kw.pop("seen", None)

    def mf(m):
        return {"total": m.total(), "draw": m.rng.random()}

    def af(m, a):
        return {"n": a.n}

    def twice(f):
        if seen is not None:
            seen.append(f)
        return f["n"] * 2

    return Declaration(model="toy", reporters=(Reporter("total", "model"), Reporter("draw", "model"),
                                               Reporter("n", "agent"), Reporter("n2", "agent", fn=twice)),
                       model_facet=mf, agent_facet=af, **kw)


TOY = Spec(lambda p, s: Toy(seed=s, **p), toy_decl())


# -- F6/F1: facets are frozen scalars --------------------------------------------------------------------------------
def test_freeze_refuses_objects_and_is_read_only():
    with pytest.raises(DeclarationError, match="facets carry scalars only"):
        freeze({"agent": Counter(0)}, where="t")
    f = freeze({"x": 1, "y": float("nan")}, where="t")
    assert isinstance(f, MappingProxyType) and f["y"] is None
    with pytest.raises(TypeError):
        f["x"] = 2


def test_agent_reporters_receive_only_the_frozen_facet():
    seen = []
    m = Toy()
    c = Collector(toy_decl(seen=seen))
    c.drive(m, 2)
    assert seen and all(isinstance(f, MappingProxyType) and set(f) == {"n"} for f in seen)


def test_a_reporter_returning_an_object_is_refused():
    d = Declaration("toy", (Reporter("bad", "model", fn=lambda f: object()),), model_facet=lambda m: {})
    with pytest.raises(DeclarationError, match="reporters return scalars"):
        Collector(d).drive(Toy(), 1)


@pytest.mark.parametrize("kw, msg", [
    (dict(reporters=(Reporter("a"), Reporter("a")), model_facet=lambda m: {}), "duplicate"),
    (dict(reporters=(Reporter("a", "cell"),), model_facet=lambda m: {}), "level must be"),
    (dict(reporters=(Reporter("a"),)), "need a model_facet"),
    (dict(reporters=(Reporter("a", "agent"),)), "need an agent_facet"),
    (dict(reporters=(Reporter("t"),), model_facet=lambda m: {}), "reserved"),
    (dict(stop=lambda f: True), "stop condition"),
    (dict(trace_start=lambda m: None), "trace_start and trace_frame"),
    (dict(reporters=(Reporter("a", "agent", cumulative=True),), agent_facet=lambda m, a: {}), "only a model-level"),
    (dict(reporters=(Reporter("a", cumulative="yes"),), model_facet=lambda m: {}), "cumulative is True or False"),
])
def test_bad_declarations(kw, msg):
    with pytest.raises(DeclarationError, match=msg):
        Declaration("toy", **kw)


# -- a cumulative reporter (a count per tick whose running total the analytics app offers as a clock) ----------------
def test_cumulative_reporter_round_trips_and_validates(tmp_path):
    d = Declaration("toy", reporters=(Reporter("trades", "model", "units", "count per tick", cumulative=True),
                                      Reporter("price", "model")), model_facet=lambda m: {})
    reps = d.to_dict()["reporters"]
    assert reps[0] == {"name": "trades", "level": "model", "unit": "units", "description": "count per tick",
                       "cumulative": True}
    assert "cumulative" not in reps[1]            # written only when set: older declarations read as before
    m = batch.run_batch(TOY, {"steps": 2, "seeds": {"base": 1, "replications": 1}}, OutputDir(tmp_path / "b"))
    schema = _schema.load_schema("manifest")
    good = json.loads(json.dumps(m))
    good["declaration"]["reporters"][0]["cumulative"] = True          # "total" is model level
    agent = json.loads(json.dumps(good))
    agent["declaration"]["reporters"][0]["level"] = "agent"
    not_bool = json.loads(json.dumps(m))
    not_bool["declaration"]["reporters"][0]["cumulative"] = "yes"
    off_agent = json.loads(json.dumps(agent))
    off_agent["declaration"]["reporters"][0]["cumulative"] = False     # false is allowed at any level
    cases = [(m, True), (good, True), (agent, False), (not_bool, False), (off_agent, True)]
    for doc, valid in cases:
        assert (not list(_schema.iter_errors(doc, schema))) == valid
    jsonschema = pytest.importorskip("jsonschema")
    v = jsonschema.Draft202012Validator(schema)
    for doc, valid in cases:
        assert v.is_valid(doc) == valid


# -- F1: when samples are taken ------------------------------------------------------------------------------------
def test_sampling_points_and_every():
    c = Collector(toy_decl(), every=3)
    out = c.drive(Toy(), 7)
    tab = c.tables["model"].to_dict()
    assert [r[0] for r in tab["rows"]] == [0, 3, 6, 7]           # t=0 before the first step; the last tick always
    assert tab["point"] == "after_step" and tab["every"] == 3
    assert out == {"status": "completed", "reason": "ran the 7 requested steps", "steps_done": 7}
    agent = c.tables["agent"].to_dict()
    assert [c["name"] for c in agent["columns"]] == ["t", "agent", "n", "n2"]
    assert agent["rows"][-1] == [7, 2, 7, 14]


def test_same_seed_same_tables_and_different_seed_differs():
    def tables(seed):
        c = Collector(toy_decl())
        c.drive(Toy(seed=seed), 4)
        return c.tables["model"].to_json()
    assert tables(5) == tables(5) != tables(6)


def test_stop_condition_completes_and_step_limit_censors():
    d = toy_decl(stop=lambda f: f["total"] >= 9)
    assert Collector(d).drive(Toy(), 10)["status"] == "completed"          # 3 agents: total 9 at t=3
    c = Collector(d, every=5)
    assert c.drive(Toy(), 2)["status"] == "censored"
    assert [r[0] for r in c.tables["model"].rows] == [0, 2]


# -- F2: run records, failed and censored runs kept ----------------------------------------------------------------
def test_failed_run_is_recorded_with_its_partial_samples(tmp_path):
    out = OutputDir(tmp_path / "o")
    rec = run_one(lambda p, s: Toy(fail_at=3), toy_decl(), params={}, seed=1, steps=5, out=out, run_id="r1")
    assert rec["status"] == "failed" and rec["steps_done"] == 2
    assert rec["error"] == {"type": "RuntimeError", "message": "boom", "where": rec["error"]["where"]}
    assert rec["error"]["where"].startswith("test_analytics_core.py:")
    rows = json.loads((tmp_path / "o" / "model.table.json").read_text())["rows"]
    assert [r[0] for r in rows] == [0, 1, 2]
    assert not list(_schema.iter_errors(rec, _schema.load_schema("run")))


def test_a_factory_failure_is_a_failed_run():
    def factory(p, s):
        raise ValueError("bad parameter")
    rec = run_one(factory, toy_decl(), params={}, seed=0, steps=3)
    assert rec["status"] == "failed" and rec["reason"] == "ValueError raised while building the model"


def test_time_limit_censors():
    rec = run_one(lambda p, s: Toy(sleep=0.02), toy_decl(), params={}, seed=0, steps=1000, max_wall_s=0.05)
    assert rec["status"] == "censored" and 0 < rec["steps_done"] < 1000
    assert "time limit" in rec["reason"]


def test_code_identity_matches_git():
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("not a git checkout")
    ident = code_identity()
    assert ident["commit"] == head and ident["dirty"] is None


# -- F3's scoped grant ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("rel", ["../x", "/etc/x", "a/../b", "a//b", "./a", "a\\b", ""])
def test_outdir_refuses_paths_outside(tmp_path, rel):
    with pytest.raises(OutputDirError):
        OutputDir(tmp_path / "o").write_text(rel, "x")


def test_outdir_refuses_links_overwrites_and_old_dirs(tmp_path):
    out = OutputDir(tmp_path / "o")
    out.write_text("a.txt", "1")
    with pytest.raises(OutputDirError, match="overwrite"):
        out.write_text("a.txt", "2")
    os.symlink(tmp_path, tmp_path / "o" / "link")
    with pytest.raises(OutputDirError, match="plain directory"):
        out.write_text("link/escape.txt", "x")
    os.symlink(tmp_path / "elsewhere.txt", tmp_path / "o" / "dangling")
    with pytest.raises(OutputDirError):
        out.write_text("dangling", "x")
    assert not (tmp_path / "elsewhere.txt").exists() and not (tmp_path / "escape.txt").exists()
    with pytest.raises(OutputDirError, match="not empty"):
        OutputDir(tmp_path / "o")
    sub = out.sub("runs/r1")
    sub.write_text("f.txt", "x")
    assert (tmp_path / "o" / "runs" / "r1" / "f.txt").read_text() == "x"
    with pytest.raises(OutputDirError):
        sub.write_text("../../b.txt", "x")
    # a directory swapped for a link after the handle was made is refused, not followed
    (tmp_path / "o" / "runs" / "r1").rename(tmp_path / "moved")
    os.symlink(tmp_path, tmp_path / "o" / "runs" / "r1")
    with pytest.raises(OutputDirError, match="plain directory"):
        sub.write_text("g.txt", "x")
    assert not (tmp_path / "g.txt").exists()


def test_records_carry_no_paths_or_machine_name(tmp_path):
    import platform

    def factory(p, s):
        open(tmp_path / "secret-dir" / "missing.txt")
    rec = run_one(factory, toy_decl(), params={}, seed=0, steps=1)
    assert rec["error"]["type"] == "FileNotFoundError"
    assert str(tmp_path) not in json.dumps(rec) and ".../missing.txt" in rec["error"]["message"]
    assert platform.node() not in json.dumps(rec["host"])


# -- F3: designs and batches ---------------------------------------------------------------------------------------
def test_factorial_lhs_and_rows():
    d = {"params": {"base": {"agents": 2}, "factorial": {"a": [1, 2], "b": [0.1, 0.2, 0.3]}}}
    assert len(batch.configurations(d)) == 6
    pts = batch.lhs(10, {"x": [0.0, 1.0], "k": [1, 10]}, seed=3)
    assert sorted(int(p["x"] * 10) for p in pts) == list(range(10))     # each stratum exactly once
    assert all(isinstance(p["k"], int) for p in pts)
    assert pts == batch.lhs(10, {"x": [0.0, 1.0], "k": [1, 10]}, seed=3)
    rows = batch.read_rows_csv("a,b\n1,0.5\n2,x\n")
    assert rows == [{"a": 1, "b": 0.5}, {"a": 2, "b": "x"}]
    with pytest.raises(batch.DesignError, match="both fixed"):
        batch.configurations({"params": {"base": {"a": 1}, "rows": [{"a": 2}]}})
    with pytest.raises(batch.DesignError, match="one of"):
        batch.configurations({"params": {"factorial": {"a": [1]}, "rows": [{"a": 2}]}})
    with pytest.raises(batch.DesignError, match="duplicate"):
        batch.seeds_of({"seeds": {"list": [1, 1]}})


def test_augmented_designs_are_refused_with_or_without_a_budget(tmp_path):
    spec = Spec(TOY.factory, toy_decl(augmented=True))
    for design in ({"steps": 1}, {"steps": 1, "budget_usd": 5}):
        with pytest.raises(batch.DesignError, match="augmented"):
            batch.run_batch(spec, design, OutputDir(tmp_path / f"o{len(design)}"))
    assert not any((tmp_path / "o1").iterdir())


def test_batch_writes_a_valid_manifest_with_every_status(tmp_path, capsys):
    def factory(p, s):
        return Toy(seed=s, fail_at=2 if p["mode"] == "fail" else None)
    spec = Spec(factory, toy_decl())
    design = {"steps": 4, "seeds": {"base": 10, "replications": 2}, "params": {"factorial": {"mode": ["ok", "fail"]}}}
    m = batch.run_batch(spec, design, OutputDir(tmp_path / "b"))
    assert m["counts"] == {"completed": 2, "censored": 0, "failed": 2}
    assert [r["seed"] for r in m["runs"]] == [10, 11, 10, 11]                 # common random numbers
    assert len({r["config_id"] for r in m["runs"]}) == 2
    assert runs_check.run(str(tmp_path / "b")) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["verdict"] == "PASS", rep["findings"]


def test_runs_check_catches_tampering(tmp_path, capsys):
    batch.run_batch(TOY, {"steps": 2, "seeds": {"base": 1, "replications": 2}}, OutputDir(tmp_path / "b"))
    man_path = tmp_path / "b" / "manifest.json"
    man = json.loads(man_path.read_text())
    man["counts"]["failed"] = 1
    man["runs"][1]["files"]["model_table_json"]["path"] = "runs/r9/model.table.json"      # missing
    (tmp_path / "outside.csv").write_text("x")
    os.symlink(tmp_path / "outside.csv", tmp_path / "b" / "runs" / "r2" / "link.csv")
    man["runs"][1]["files"]["model_table_csv"]["path"] = "runs/r2/link.csv"              # a planted link
    man_path.write_text(json.dumps(man))
    (tmp_path / "b" / "runs" / "r1" / "run.json").write_text("{}")
    runs_check.run(str(tmp_path / "b"))
    found = json.loads(capsys.readouterr().out)["findings"]
    assert {f["code"] for f in found} == {"counts", "file", "run-record"}
    msgs = " ".join(f["message"] for f in found if f["code"] == "file")
    assert "is missing" in msgs and "passes through a link" in msgs


def test_runs_check_refuses_a_linked_manifest_and_a_fifo(tmp_path, capsys):
    batch.run_batch(TOY, {"steps": 1}, OutputDir(tmp_path / "b"))
    man = json.loads((tmp_path / "b" / "manifest.json").read_text())
    os.mkfifo(tmp_path / "b" / "runs" / "r1" / "pipe")
    man["runs"][0]["files"]["model_table_csv"]["path"] = "runs/r1/pipe"
    (tmp_path / "b" / "manifest.json").write_text(json.dumps(man))
    runs_check.run(str(tmp_path / "b"))                    # returns instead of blocking on the FIFO
    assert "not a regular file" in json.dumps(json.loads(capsys.readouterr().out)["findings"])
    (tmp_path / "real.json").write_text(json.dumps(man))
    (tmp_path / "c").mkdir()
    os.symlink(tmp_path / "real.json", tmp_path / "c" / "manifest.json")
    assert runs_check.main([str(tmp_path / "c")]) == 1
    assert "link or not a regular file" in capsys.readouterr().out


def test_runs_check_schema_refuses_a_path_with_dotdot(tmp_path, capsys):
    batch.run_batch(TOY, {"steps": 1}, OutputDir(tmp_path / "b"))
    man_path = tmp_path / "b" / "manifest.json"
    man = json.loads(man_path.read_text())
    man["runs"][0]["files"]["model_table_json"]["path"] = "../outside.json"
    man_path.write_text(json.dumps(man))
    assert runs_check.run(str(tmp_path / "b")) == 1
    assert {f["code"] for f in json.loads(capsys.readouterr().out)["findings"]} == {"schema"}


def test_cli_schelling_batch(tmp_path):
    design = tmp_path / "d.json"
    design.write_text(json.dumps({"steps": 8, "seeds": {"base": 1, "replications": 2},
                                  "params": {"base": {"width": 12, "height": 12}}}))
    rows = tmp_path / "rows.csv"
    rows.write_text("threshold\n0.3\n0.6\n")
    r = subprocess.run([sys.executable, "-m", "baseagent.analytics.batch", "--spec", "models.analytics_specs:SCHELLING",
                        "--design", str(design), "--rows-csv", str(rows), "--out", str(tmp_path / "o")], cwd=ROOT,
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    man = json.loads((tmp_path / "o" / "manifest.json").read_text())
    assert man["design"]["kind"] == "rows-csv" and len(man["configs"]) == 2 and len(man["runs"]) == 4
    assert all("trace" in run["files"] for run in man["runs"])
    r2 = subprocess.run([sys.executable, "-m", "baseagent.analytics.batch", "--spec", "models.analytics_specs:SCHELLING",
                         "--design", str(design), "--out", str(tmp_path / "o")], cwd=ROOT, capture_output=True,
                        text=True, timeout=60)
    assert r2.returncode == 1 and "not empty" in r2.stderr


def test_schelling_spec_refuses_llm_parameters():
    with pytest.raises(ValueError, match="unknown Schelling parameters"):
        SCHELLING.factory({"llm_agents": True}, 0)


# -- schemas -------------------------------------------------------------------------------------------------------
def test_manifest_schema_copies_the_run_schema():
    run, man = _schema.load_schema("run"), _schema.load_schema("manifest")
    for k in ("run", "code", "host", "file"):
        assert man["$defs"][k] == run["$defs"][k], k


def test_schemas_agree_with_jsonschema(tmp_path):
    jsonschema = pytest.importorskip("jsonschema")
    m = batch.run_batch(TOY, {"steps": 3, "seeds": {"base": 1, "replications": 2}}, OutputDir(tmp_path / "b"))
    table = json.loads((tmp_path / "b" / "runs" / "r1" / "agent.table.json").read_text())
    bad_run = dict(m["runs"][0], status="lost")
    bad_table = dict(table, point="whenever")
    for name, docs in (("manifest", [m, dict(m, counts={})]), ("run", [m["runs"][0], bad_run]),
                       ("table", [table, bad_table])):
        schema = _schema.load_schema(name)
        v = jsonschema.Draft202012Validator(schema)
        jsonschema.Draft202012Validator.check_schema(schema)
        for doc in docs:
            doc = {k: val for k, val in doc.items() if not (name == "run" and k == "config_index")} \
                if name == "run" else doc
            assert (not list(_schema.iter_errors(doc, schema))) == v.is_valid(doc), name


def test_duplicate_configurations_are_refused(tmp_path):
    with pytest.raises(batch.DesignError, match="repeat another"):
        batch.run_batch(TOY, {"steps": 1, "params": {"rows": [{"agents": 2}, {"agents": 2}]}}, OutputDir(tmp_path / "o"))
    with pytest.raises(batch.DesignError, match="repeat another"):     # an integer hypercube that rounds together
        batch.run_batch(TOY, {"steps": 1, "params": {"lhs": {"n": 5, "ranges": {"agents": [1, 2]}}}},
                        OutputDir(tmp_path / "p"))


def test_a_declaration_error_is_not_blamed_on_the_model():
    d = Declaration("toy", (Reporter("x"),), model_facet=lambda m: {"x": [1]})
    rec = run_one(lambda p, s: Toy(), d, params={}, seed=0, steps=2)
    assert rec["status"] == "failed" and rec["reason"].startswith("declaration error")


def test_collecting_does_not_change_the_run():
    """Sampling every tick (facets, reporters, trace hooks) leaves a Schelling run exactly as it is without them."""
    from models.schelling import SchellingModel

    def positions(m):
        return [(a.aid, m.grid.position_of(a)) for a in m.agents]
    plain = SchellingModel(width=12, height=12, seed=5, threshold=0.7)       # 0.7 does not settle within 6 steps
    for _ in range(6):
        plain.step()
    observed = SCHELLING.factory({"width": 12, "height": 12, "threshold": 0.7}, 5)
    c = Collector(SCHELLING.declaration)
    assert c.drive(observed, 6)["steps_done"] == 6
    assert positions(observed) == positions(plain) and c.trace is not None


def test_the_committed_fixture_batch_passes_the_runs_check(capsys):
    assert runs_check.run(str(ROOT / "analytics" / "fixtures" / "schelling-sweep")) == 0
    assert json.loads(capsys.readouterr().out)["verdict"] == "PASS"
