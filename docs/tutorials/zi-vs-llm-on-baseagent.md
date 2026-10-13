# Tutorial: a ZI-versus-LLM double-auction study on baseAgent

Status: 2026-10-12, for baseAgent 0.1 (Route A) and 0.2.0 (Route B; names updated by plan item T2-8). Integration plan item T1-5.
It follows the pathway in the integration review of 2026-10-12, and it will be revised at the 0.2.0 release.

This tutorial has two routes:
- **Route A** reproduces AgenticCapital's Experiment 1 at the code that made its record.
- **Route B** starts a new double-auction study on baseAgent's reusable market, `baseagent.markets.cda`.

Both need Python 3.11 or later, git, and access to this repository (it is private). Route A's pipeline tests and
analysis also need scipy. No route below makes a model call, and none needs an API key.

Every step below was run on 2026-10-12, in a fresh clone with the network blocked, on Python 3.13 with scipy 1.18.1:
the simulation tests passed (57 of 57), the pipeline tests passed (79 of 79), all 20 runs in step 3 reproduced, and
Route B ran.

## Route A: reproduce Experiment 1's control runs

Experiment 1 compares zero-intelligence (ZI) traders with LLM traders in a continuous double auction. Its control arms
are non-LLM traders: ZI-C, ZI-U, TAKE, ZIP and GD. Every control run is recorded with a **trace hash**, the SHA-256 of
its whole event stream. Reproducing a run means re-running it from its seed and getting the same hash.

### 1. Get the code at the commit that made the record

Experiment 1 lives in `Projects/AgenticCapital/experiment1/`, and it imports baseAgent from a nested checkout at
`./baseAgent`, at the commit its configuration pins:

```bash
git clone https://github.com/jlcatonjr/baseAgent.git
cd baseAgent/Projects/AgenticCapital/experiment1
git clone https://github.com/jlcatonjr/baseAgent.git baseAgent
git -C baseAgent checkout --detach v0.1.0          # the same commit as harness-a12-v5 (281a8de)
python3 -c "import json; print(json.load(open('config/experiment1_v15.json'))['harness']['commit'])"
```

The last line prints `281a8def88e91143d6722989c0718cadc51548ed`, the commit `v0.1.0` names. The pinned files must be
unmodified, because their hashes are part of the run's code identity.

### 2. Run the experiment's tests

```bash
python3 sim/test_ac_sim.py          # the simulation: 57 tests
python3 sim/test_pipeline.py        # the production pipeline, on scripted fixtures: 79 tests; needs scipy
```

### 3. Reproduce control runs from their seeds

`results/controls_v15_runs.jsonl.gz` holds one row per control run: its world, arm, capacity `Q`, seed, grid step and
trace hash. The script below re-runs the first 20 rows, which are runs of one cell, and compares each hash:

```bash
python3 - <<'PY'
import gzip, json, sys
sys.path.insert(0, "sim")
import ac_sim as S

rows = gzip.open("results/controls_v15_runs.jsonl.gz", "rt")
same = 0
for _, line in zip(range(20), rows):
    r = json.loads(line)
    res = S.run_one(r["world"], r["arm"], r["Q"], r["seed"], grid_step=r["grid_step"])
    same += res["trace_sha"] == r["trace_sha"]
    cell = (r["world"], r["arm"], r["Q"], r["grid_step"])
print(cell, f"{same} of 20 runs reproduce their recorded trace hash")
PY
```

Every run should reproduce. The hash covers the code identity as well as the trades, so it matches only with the
pinned files unmodified and the nested checkout at `v0.1.0`.

### 4. Check every control run (optional)

baseAgent's replay oracle builds the same code in a scratch directory and checks the whole record: all 44,000 control
runs from their seeds, and the 132 saved event streams by replay. Run it from the repository root, with a work
directory outside the repository. The oracle comes with plan item T0-3 (pull request #89).

```bash
python3 experiments/harness/exp1_replay_oracle.py --workdir /tmp/exp1-oracle --all --replay
```

### What Route A does not cover

- The LLM arms need API keys and paid calls, and run through Experiment 1's production layer under its runbook
  (README, Parts B to D). Until John and Kevin release the results, LLM-arm records are not part of this tutorial.
- Running Experiment 1 on baseAgent 0.2 is integration plan item T3-1. Its final runs move to 0.2.0 (T5-1).

## Route B: a new double-auction study on `baseagent.markets.cda`

`baseagent.markets.cda` is baseAgent's reusable double auction (before 0.2 it was `models/cda`, a path
that still works from a checkout as an alias). It provides a market, three institutions (`harness`,
`kevin_cda` and `call`), the strategies ZI-C, ZI-U, TAKE, ZIP and GD, information treatments granted as
capabilities, and an opt-in LLM tier. It uses only names `STABILITY.md` documents. Run it from the repository root
(or anywhere, with baseAgent installed by `pip install -e .`):

```bash
python3 - <<'PY'
from baseagent.markets.cda import CDAMarketModel

for strategy in ("ZI-C", "ZIP"):
    m = CDAMarketModel(institution="kevin_cda", strategies=strategy, seed=1)
    periods = m.run(periods=5)
    print(strategy, [p["trades"] for p in periods], round(m.efficiency(), 3))
PY
```

`strategies` takes one name for every trader, or one name per trader in population order (buyers first). The
constructor's docstring (`baseagent/markets/cda/model.py`) lists every parameter: the schedule, grid, turns, quiescence, the
capacity `Q`, the information treatment and the LLM tier.

**Caveat: the market's v15 conformance.** Since plan items T2-1 to T2-3, `baseagent.markets.cda.v15.run` produces
Experiment 1's v15 event stream (`docs/specs/cda-v15.spec.md`): the test suite reproduces all 132 saved control streams,
and `experiments/harness/cda_v15_conformance.py` checks control runs at draw level. The full check against the record
(plan item T2-10) reported 0 mismatches: all 44,000 control runs and all 132 saved streams reproduce on `models/cda`
at commit `da59d8f`
(`Projects/AgenticCapital/integration/baseagent-integration-plan-2026-10-12/evidence/T2-10-cda-reproduces-record.json`).
T2-8 then packaged that code as `baseagent.markets.cda` (`models.cda` is now its alias); the test suite's 132 saved
streams re-check it on every run.
A Route B study can therefore use the v15 market as Experiment 1's market. Experiment 1's own runs still follow Route A
until its 0.2 driver is adopted (plan item T5-1).

**Adding LLM traders.** The LLM tier is off by default, and it fails closed: `llm_agents` without an injected backend
is refused. For tests, inject `augment.sealed.ScriptedBackend`; for real calls, follow the sealed-backend recipe in
`augment.sealed` (`freeze_profile`, `sealed_backend`, `check_manifest`, `assert_session`). `augment/README.md` describes the decision protocol, including the choice between substituting a default
for an unusable reply and recording a no-quote, and the two places a model-access handle can be held.

**Making it reproducible.**
- Record the seed and every parameter.
- Pin baseAgent by commit, not by version string (see `docs/glossary.md`).
- Draw randomness only through the model's streams (`Model.rng`, `rng_substream`). Their exact behaviour is specified
  in `docs/specs/rng-cpython-mt19937.spec.md`, so other implementations can reproduce your runs.
