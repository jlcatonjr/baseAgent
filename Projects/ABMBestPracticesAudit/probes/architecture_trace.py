"""Probe: trace emitter rounding and non-finite handling (hypothesis 6; E-NUM-04, E-NUM-05)."""
import json, pathlib, sys, math
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from baseagent.trace import Trace, _num
from baseagent.checks.trace import invariants
OUT = pathlib.Path(__file__).resolve().parents[1] / "data/probes/architecture_trace.json"
res = {}
vals = [0.1234567891, 1e-7, 123456.0000004, 2**53 + 1.0]
res["rounding"] = {repr(v): _num(v) for v in vals}
res["tiny_value_collapses_to_zero"] = _num(1e-7) == 0.0
tr = Trace("probe", seed=1)
tr.frame(0, scalars={"ratio": float("nan"), "inf": float("inf"), "small": 4e-7})
s = tr.to_json()
res["emitted_json"] = s
try:
    json.loads(s, parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
    res["strict_json"] = True
except ValueError as e:
    res["strict_json"] = False; res["strict_json_error"] = str(e)
res["schema_doc_requires_null_for_nonfinite"] = "see baseagent/checks/trace.py:3-4"
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
