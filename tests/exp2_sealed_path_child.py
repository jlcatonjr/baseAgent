"""The Experiment 2 driver through the REAL sealed backend (`llm_runner.client_for`: the pinned snapshot, the profile's
seed_policy, endowment custody), with a scripted transport and a fake key: no network, no key, no spend. Every other
driver test fakes the client, so none of them saw that the driver never bound a run's seed (the X27 probe of 27 Nov
2026: every call refused with ProfileMismatch before the transport). Run in a child process (importing the driver
binds the production layer); prints one JSON object. `EXP2_SEALED_FAIL_AT` (a call number) makes the transport fail
there and on the next two calls (every attempt of one decision), so the run is stopped by the provider and resumed
from its journal."""
import json
import os
import pathlib
import re
import sys
import tempfile

ROOT = pathlib.Path(sys.argv[1])
sys.path.insert(0, str(ROOT))

from experiments.exp2 import throughput_probe as TP                          # noqa: E402

S = TP.driver()
from baseagent.production import decider as DC, journal as J, llm_runner as LR  # noqa: E402

os.fsync = lambda fd: None                                                   # speed: durability is not under test
TMP = pathlib.Path(tempfile.mkdtemp())
TP.PP.ledger_path = lambda d: TMP / "ledger.jsonl"                           # never the machine's fixed ledger
S.resume_pauses = lambda: [0.0, 0.0, 0.0]                                    # a resume at once
DC._sleep = lambda s: None                                                   # no backoff waits
FAIL_AT = int(os.environ.get("EXP2_SEALED_FAIL_AT") or 0)
MENU = re.compile(r"(?:trader\.menu|agent\.options) = \[([0-9, ]+)\]")          # the named and the neutral cards
SENT = {"calls": 0, "seeds": [], "no_seed": 0, "failed": 0}


def transport(url, body, headers, key, timeout):
    """OpenRouter's reply shape, from the pinned provider: the first value of the menu (`trader.menu`, or the
    neutral card's `agent.options`)."""
    SENT["calls"] += 1
    if FAIL_AT and FAIL_AT <= SENT["calls"] < FAIL_AT + 3:
        SENT["failed"] += 1
        raise RuntimeError("curl exit 35: connection reset (scripted)")
    req = json.loads(body)
    if isinstance(req.get("seed"), int):
        SENT["seeds"].append(req["seed"])
    else:
        SENT["no_seed"] += 1
    price = MENU.search(req["messages"][-1]["content"]).group(1).split(",")[0].strip()
    d = dict(id=f"gen-{SENT['calls']}", model="openai/gpt-6-luna",
             choices=[dict(message=dict(content=price), finish_reason="stop")],
             usage=dict(prompt_tokens=900, completion_tokens=2, completion_tokens_details=dict(reasoning_tokens=0),
                        cost=0.00002),
             openrouter_metadata=dict(attempts=[dict(provider="OpenAI", status=200)]))
    return 200, json.dumps(d).encode()


p = TP.plan()
block = p["stages"][0]["slots"]["1"][:1]


def llm_client_for(label):
    prof = S.cell_profile(label)
    assert prof == p["profiles"][p["cell_settings"][label]]
    return LR.client_for(prof, key="sk-test-not-a-key", transport=transport).for_run()


errors, journals = [], {}
with S.probe_scope(p):
    out = S.run_blocks(block, llm_client_for, str(TMP / "j"), namespace="probe", periods=1, retries=1,
                       world=p["world"], gate=None, workers=1, blocks_in_flight=1)
for f in sorted((TMP / "j").glob("block-*/*.jsonl")):
    if f.stem not in p["cell_settings"]:
        continue
    recs = [json.loads(ln) for ln in f.read_text().splitlines() if ln.strip()]
    errs = [r["err"].get("detail") for r in recs if r.get("j") == "recv" and r.get("err")]
    journals[f.stem] = dict(recvs=sum(r.get("j") == "recv" for r in recs), errors=sorted(set(map(str, errs))),
                            resumed=sum(r.get("j") == "session" and r.get("kind") == "resume" for r in recs),
                            complete=J.journal_state(recs, str(f))["complete"])
results = {lab: r is not None for b in out["results"].values() for lab, r in b.items() if lab in p["cell_settings"]}
print(json.dumps(dict(calls=SENT["calls"], seeded=len(SENT["seeds"]), distinct_seeds=len(set(SENT["seeds"])),
                      no_seed=SENT["no_seed"], failed=SENT["failed"], status=out["status"], results=results,
                      journals=journals)))
