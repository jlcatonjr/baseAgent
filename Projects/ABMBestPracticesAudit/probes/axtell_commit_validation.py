"""Probe: does FirmView.commit validate its argument? (E-SPC-03 analogue, E-AGT-02/03)

Calls the one write a plain agent holds with (a) a firm id outside its candidate set, (b) an effort
outside [0,1], (c) a forged startup that reuses an existing firm id; and checks whether the registry
refuses. Also checks whether the view's private registry is reachable by attribute access.
"""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from models.axtell_firms import AxtellModel, ModelParams, FirmCandidate
OUT = ROOT / "Projects/ABMBestPracticesAudit/data/probes/axtell_commit_validation.json"

def attempt(fn):
    try:
        fn(); return "accepted"
    except Exception as e:  # noqa: BLE001
        return f"refused: {type(e).__name__}"

if __name__ == "__main__":
    res = {}
    m = AxtellModel(seed=0, params=ModelParams(n_max=20)); v = m.agents[0].cap("firm")
    cands = {c.firm_id for c in v.candidate_firms()}
    far = next(f for f in range(1, 21) if f not in cands)
    res["commit_non_candidate_firm"] = attempt(lambda: v.commit(FirmCandidate(far, False), 0.3))
    res["after_non_candidate_firm_id"] = m.registry.record(m.agents[0].aid).firm_id == far
    m = AxtellModel(seed=0, params=ModelParams(n_max=20)); v = m.agents[0].cap("firm")
    res["commit_effort_2.0"] = attempt(lambda: v.commit(v.candidate_firms()[0], 2.0))
    res["after_effort"] = m.registry.record(m.agents[0].aid).effort
    m = AxtellModel(seed=0, params=ModelParams(n_max=20)); v = m.agents[0].cap("firm")
    res["commit_forged_startup_reusing_id_5"] = attempt(lambda: v.commit(FirmCandidate(5, True), 0.3))
    res["next_firm_id_after_forged_startup"] = m.registry.peek_next_firm_id()
    res["registry_reachable_via_view__registry"] = hasattr(v, "_registry")
    out = {"probe": "axtell_commit_validation", "results": res,
           "note": "Plain agents are trusted modeler code (documented Python ceiling, axtell_firms.py:42-44). "
                   "LLMFirmAgent only commits a host-enumerated alternative (request_choice returns a member)."}
    OUT.write_text(json.dumps(out, indent=2)); print(json.dumps(out, indent=1))
