"""The driver's side of the Experiment 2 card screen's parity checks, run in a child process (importing the driver binds
the production layer). Prints one JSON object. No model call, no network: the pricing backend refuses any transport.

* `cells`: each registered cell's setting, contract flag and card options, by the driver's own functions;
* `run_cards`: the card hash of every trader's first decision in a real run model of four cells (`build_model`, as
  `_render_bound` renders it), and one card's text;
* `bodies`: the request body the driver's backend builds for that text at each used setting (`_pricing_backend`).
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1])
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "Projects/AgenticCapital/experiment2/sim"))

import ac_sim_exp2 as S                                                       # noqa: E402  (binds the production layer)
from augment.script import render                                            # noqa: E402

OUT = {"cells": {}, "run_cards": {}, "bodies": {}}
for label in S.cells():
    rec = S.script_record(label)
    OUT["cells"][label] = dict(setting=S.cell_setting(label), under_contract=S.under_contract(label),
                               tools=rec["tools"], extras=rec["extras"], draws=rec["draws"],
                               template_sha256=rec["template_sha256"])

facts = dict(turns=S.CFG["quote_turns_per_period"], quiescence=S.CFG["quiescence_ticks"], Q=None)
text = None
for label in ("LC-0", "LU-V", "LC-R", "LU-N"):
    arm = S.resolve_arm(label)
    m = S.build_model(label, "symmetric", 0)
    hashes = []
    for ag in m.agents:
        if getattr(ag, "period_facts", None) is None:
            ag.period_facts = dict(facts)
        card = render(S.cda_seam(arm["seam"]), ag, tools=S.CFG["llm"]["tools"], extras=tuple(arm["extras"]),
                      draws=S.CFG["llm"]["draws"])
        hashes.append(card.card_sha256)
        text = text or card.text
    OUT["run_cards"][label] = hashes
OUT["text"] = text
for setting in sorted({S.cell_setting(c) for c in S.cells()}):
    OUT["bodies"][setting] = json.dumps(S._pricing_backend(setting)._request(text))
print(json.dumps(OUT))
