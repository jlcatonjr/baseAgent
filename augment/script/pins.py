"""Card-template pins: what a registered experiment fixes for each arm, and the check that the code still renders it.

A pin record is one arm's script options and the template hash they give (Experiment 2, plan P02 section 3 item 3)::

    {"seam": "cda.zi", "tools": false, "extras": [], "draws": "live", "template_sha256": "<64 hex>"}

`tools` and `extras` are the render options that enter the template hash. `draws` is a run parameter recorded in the
pin record, not in `template_sha256` (its value never changes the template); a pin still fixes it, so a run with
another draws mode is another configuration.

`pin_for(spec, options)` computes the pin of a seam under the given options; `require_pin(spec, options, pin)` raises
`PinMismatch` unless the options are the pinned ones and the hash recomputed now equals the pinned one. The template
hash covers every file the card is built from (the extracted code, the wording, the transformations, the tools and,
since P02, the source of each extra's extractor), so a pin checked at the start of a run fixes every card template of
that run: there is no per-decision check. `require_pins(pins, modules=...)` checks a whole configuration's pins.
"""
from __future__ import annotations

from typing import Mapping, NamedTuple

from .card import ScriptSpec, template_sha256

PIN_FIELDS = ("seam", "tools", "extras", "draws", "template_sha256")
DRAWS_MODES = ("live", "aligned")


class PinMismatch(RuntimeError):
    """The card template the code renders now, or the options asked for, differ from the pinned ones: refused."""


class TemplatePin(NamedTuple):
    seam: str
    tools: bool
    extras: tuple
    draws: str
    template_sha256: str

    def record(self) -> dict:
        """The pin as the JSON record a configuration and an approval carry."""
        return {"seam": self.seam, "tools": self.tools, "extras": list(self.extras), "draws": self.draws,
                "template_sha256": self.template_sha256}


def _options(options: Mapping) -> tuple:
    if not isinstance(options, Mapping):
        raise PinMismatch("the script options must be a mapping of tools, extras and draws")
    unknown = sorted(set(options) - {"tools", "extras", "draws"})
    if unknown:
        raise PinMismatch(f"unknown script option(s) {unknown}")
    tools, extras, draws = options.get("tools", False), options.get("extras", ()), options.get("draws", "live")
    if not isinstance(tools, bool):
        raise PinMismatch(f"tools must be true or false, not {tools!r}")
    if isinstance(extras, str) or not all(isinstance(e, str) for e in extras):
        raise PinMismatch(f"extras must be a list of names, not {extras!r}")
    if draws not in DRAWS_MODES:
        raise PinMismatch(f"draws must be one of {list(DRAWS_MODES)}, not {draws!r}")
    return tools, tuple(extras), draws


def pin_for(spec: ScriptSpec, options: Mapping) -> TemplatePin:
    """The pin of `spec` rendered with `options` ({"tools", "extras", "draws"}; absent keys take render's defaults)."""
    tools, extras, draws = _options(options)
    return TemplatePin(spec.seam, tools, extras, draws, template_sha256(spec, tools=tools, extras=extras))


def _pin(pin) -> TemplatePin:
    if isinstance(pin, TemplatePin):
        return pin
    if not isinstance(pin, Mapping) or set(pin) != set(PIN_FIELDS):
        raise PinMismatch(f"a pin record has exactly the fields {list(PIN_FIELDS)}; got {pin!r}")
    tools, extras, draws = _options({k: pin[k] for k in ("tools", "extras", "draws")})
    sha = pin["template_sha256"]
    if not (isinstance(sha, str) and len(sha) == 64 and all(c in "0123456789abcdef" for c in sha)):
        raise PinMismatch(f"template_sha256 must be 64 lowercase hex characters, not {sha!r}")
    if not isinstance(pin["seam"], str):
        raise PinMismatch(f"seam must be a string, not {pin['seam']!r}")
    return TemplatePin(pin["seam"], tools, extras, draws, sha)


def require_pin(spec: ScriptSpec, options: Mapping, pin) -> TemplatePin:
    """Raise PinMismatch unless rendering `spec` with `options` gives `pin` exactly: the seam, the options and the
    template hash recomputed now. Returns the pin."""
    want = _pin(pin)
    got = pin_for(spec, options)
    differ = [f for f in PIN_FIELDS if getattr(got, f) != getattr(want, f)]
    if differ:
        raise PinMismatch(f"seam {spec.seam!r}: the card template differs from the pin ({', '.join(differ)}); "
                          f"pinned {want.template_sha256[:16]}, rendered now {got.template_sha256[:16]}")
    return got


def require_pins(pins: Mapping, *, modules) -> dict:
    """{arm: TemplatePin} for a configuration's `script.pins` ({arm: pin record}), each recomputed now from the seams
    the spec `modules` register (registry.load). An empty mapping, an unknown seam or any difference raises
    PinMismatch."""
    from . import registry
    if not isinstance(pins, Mapping) or not pins:
        raise PinMismatch("no card pins are declared (script.pins is empty)")
    if isinstance(modules, str) or not modules or not all(isinstance(m, str) for m in modules):
        raise PinMismatch(f"script.modules must name the seam modules to load, not {modules!r}")
    registry.load(tuple(modules))
    out = {}
    for arm, rec in sorted(pins.items()):
        want = _pin(rec)
        try:
            spec = registry.get(want.seam)
        except KeyError as e:
            raise PinMismatch(f"arm {arm!r}: {e.args[0]}") from None
        out[arm] = require_pin(spec, {"tools": want.tools, "extras": want.extras, "draws": want.draws}, want)
    return out


__all__ = ["PIN_FIELDS", "PinMismatch", "TemplatePin", "pin_for", "require_pin", "require_pins"]
