"""augment.script: the script harness (experimental since 1.2; see STABILITY.md and docs/specs/script-card.spec.md).

An LLM-augmented agent is handed the script its plain counterpart runs, that script's inputs and the output expected
of it, all taken from the model's code and the agent's state at decision time:

* a model declares each decision seam once, as a `ScriptSpec` naming the rule function the plain agent runs;
* `render(spec, agent)` builds the `Card`: the rule's source (extracted by `ast` under declared, asserted
  transformations), the payoff code where defined, the inputs read through the agent's own capabilities, the legal set
  and the reply format, with a manifest of hashes;
* `decide(model_cap, card)` asks once through the agent's `ModelAccess` and classifies the reply strictly; an unusable
  reply is no decision (nothing substituted);
* optional tools are the agent's own `rng` methods, accepted only with the rule's own arguments, once;
* `pins` (experimental since P02): a registered experiment's per-arm card-template pins, recomputed and checked.

Plain agents never import this package. `python -m augment.script` lists, renders and checks seams.
"""
from .card import RENDERER_VERSION, BindingError, Card, ProbeRNG, RecordingRNG, ScriptSpec, Source, render, template_sha256
from .contract import OneOf, one_of
from .decide import RunHalt, ScriptChoice, ask_card, check_style, configure_agent, decide, decide_via_seam
from .extract import StaleSourceError, TransformError
from .pins import PinMismatch, TemplatePin, pin_for, require_pin, require_pins
from .registry import register
from .tools import ToolCallError, ToolDecl, rng_choice, rng_randint

__all__ = ["RENDERER_VERSION", "BindingError", "StaleSourceError", "Card", "ProbeRNG", "RecordingRNG", "ScriptSpec", "Source", "render", "template_sha256",
           "OneOf", "one_of", "ScriptChoice", "RunHalt", "decide_via_seam", "ask_card", "check_style", "configure_agent", "decide", "TransformError",
           "register", "ToolCallError", "ToolDecl", "rng_choice", "rng_randint",
           "PinMismatch", "TemplatePin", "pin_for", "require_pin", "require_pins"]
