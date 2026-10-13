"""Probe: augment/ mediation accounting with stub backends only (no network, no LLM).
E-VER-05, E-LLM-01, E-LLM-03, E-LLM-07, E-LLM-02."""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from augment.manager import CapabilityManager, AskError
from augment.llm_choice import request_choice, request_value, tally_decisions, Choice
from augment.validity import fallback_share
from augment.caveat import max_prompt_len
from augment.backends.reply import Reply
OUT = pathlib.Path(__file__).resolve().parents[1] / "data/probes/architecture_augment.json"
res = {}

class Boom:
    def __init__(self): self.reached = 0
    def answer(self, prompt, *, sampling=None):
        self.reached += 1; raise TimeoutError("provider timeout")
class Echo:
    def __init__(self, text): self.text = text; self.prompts = []
    def answer(self, prompt, *, sampling=None):
        self.prompts.append(prompt); return self.text

# 1. budget vs billed failures: a failing backend is reached on every call, budget never decremented
b = Boom(); mgr = CapabilityManager(b); cap = mgr.grant("a1", budget=3)
for _ in range(10): cap.ask("x")
res["budget_vs_backend_failure"] = {"budget_granted": 3, "calls_attempted": 10, "backend_reached": b.reached,
    "remaining_budget": mgr.remaining_budget("a1"), "denials_by_kind": mgr.denials_by_kind("a1"),
    "calls_by": mgr.calls_by("a1")}

# 2. failure labels in llm_choice
def label(text, fn):
    mgr = CapabilityManager(Echo(text)); cap = mgr.grant("z")
    ch = fn(cap); return {"decided_by": ch.decided_by, "reason": ch.reason, "value": ch.value}
labels = {}
labels["request_value_unparseable_prose"] = label("I would bid high", lambda c: request_value(c, 1, 10, default=lambda: 5))
labels["request_value_out_of_range_int"] = label("42", lambda c: request_value(c, 1, 10, default=lambda: 5))
labels["request_value_empty"] = label("", lambda c: request_value(c, 1, 10, default=lambda: 5))
labels["request_choice_unparseable"] = label("the second one", lambda c: request_choice(c, ["a","b","c"], str, default=lambda: "a"))
labels["request_choice_out_of_range"] = label("7", lambda c: request_choice(c, ["a","b","c"], str, default=lambda: "a"))
labels["request_value_clamp_rescue_from_prose"] = label("Step 1: price 999", lambda c: request_value(c, 1, 10, default=lambda: 5, clamp=True))
# backend failure through request_value
mgr = CapabilityManager(Boom()); cap = mgr.grant("q")
ch = request_value(cap, 1, 10, default=lambda: 5); labels["request_value_backend_exception"] = {"decided_by": ch.decided_by, "reason": ch.reason}
# budget exhausted
mgr = CapabilityManager(Echo("3")); cap = mgr.grant("r", budget=0)
ch = request_value(cap, 1, 10, default=lambda: 5); labels["request_value_budget_exhausted"] = {"decided_by": ch.decided_by, "reason": ch.reason}
# caveat refusal
cap2 = CapabilityManager(Echo("3")).grant("s").attenuate(max_prompt_len(5))
ch = request_value(cap2, 1, 10, default=lambda: 5); labels["request_value_caveat_refused"] = {"decided_by": ch.decided_by, "reason": ch.reason}
res["failure_labels"] = labels

# 3. clamp-rescued counted as LLM by tally_decisions
class Ag: decided_by = None
ags = [Ag(), Ag()]
ags[0].decided_by = "llm"   # reason ok
ags[1].decided_by = "llm"   # reason clamped
res["tally_counts_clamped_as_llm"] = {"tally": tally_decisions(ags), "note": "tally_decisions reads only decided_by; reason is discarded"}

# 4. metadata propagation: Reply.meta reaches Ask.meta but not Choice
class MetaBackend:
    def answer(self, prompt, *, sampling=None):
        return Reply("2", {"model": "vendor/model-x", "provider": "p", "temperature": 0.7})
mgr = CapabilityManager(MetaBackend()); cap = mgr.grant("m", sampling={"temperature": 0.7})
a = cap.ask("hi"); ch = request_value(cap, 1, 10, default=lambda: 5)
res["metadata"] = {"ask_meta": a.meta, "choice_fields": list(Choice.__dataclass_fields__),
                   "choice_carries_meta": hasattr(ch, "meta"),
                   "manager_keeps_per_call_log": any(s in CapabilityManager.__slots__ for s in ("_log", "_records", "_call_log")),
                   "manager_slots": list(CapabilityManager.__slots__)}
mgr = CapabilityManager(Boom()); a = mgr.grant("m2").ask("hi")
res["metadata"]["meta_on_backend_failure"] = a.meta
res["metadata"]["error_reason_on_backend_failure"] = a.error.reason

# 5. fallback_share lumps kinds
res["fallback_share_lumps"] = {"fallback_share(decided=90, fell_back=10)": fallback_share(90, 10),
    "note": "single count; kinds not separable from inputs (docstring admits; genuine_failure_share exists but is not in augment.__all__)"}
import augment
res["genuine_failure_share_exported"] = "genuine_failure_share" in augment.__all__

# 6. prompt seam information limiting: encode_choices is data-only, but request_value's `context` and
# request_choice's `prompt=` are free text supplied by the model; no check of content against an information set.
e = Echo("1"); cap = CapabilityManager(e).grant("i")
request_value(cap, 1, 10, default=lambda: 5, context="Other trader B's reservation value is 7.")
res["prompt_seam"] = {"free_context_passed_verbatim": "reservation value is 7" in e.prompts[-1],
                      "rendered_prompt": e.prompts[-1]}
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(res, indent=1, default=repr))
print(json.dumps(res, indent=1, default=repr))
