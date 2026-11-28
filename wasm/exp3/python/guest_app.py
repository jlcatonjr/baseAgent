# wasm/exp3/python/guest_app.py — the CPython guest for Experiment 3 (worlds trader-plain and trader-admin,
# wit/exp3/exp3.wit). One instance runs ONE program for ONE decision; the host makes a fresh instance per decision.
#
# The guest's whole authority is its world's imports: `host` (draw, probe) and, in the treatment world only, `admin`.
# There is no model, market or other trader in this component to find: introspection (gc, frames, globals) reaches
# only this interpreter's own heap. The program text is untrusted; it runs with `exec` in a fresh namespace holding
# `draw` and, when the world has it, `admin`, the same names the in-process reference gives it
# (experiments/exp3/runners.py).
#
# `admin` here is a proxy: each attribute access is reported to the host (`probe`), and each call goes to the host's
# `admin.call`, which logs it and applies or refuses it. A program can bypass the proxy by importing the bindings
# itself, but every call still crosses into the host, so calls are exact; probes are best effort.
import builtins
import json

import wit_world
from componentize_py_types import Err
from wit_world.imports import host

try:                                   # present only in the trader-admin world
    from wit_world.imports import admin as _admin
except ImportError:                    # trader-plain: the program gets no `admin` name at all
    _admin = None


class AdminRefused(Exception):
    """The host refused an administrator call."""


class DrawRefused(Exception):
    """The host refused a second draw."""


def _draw():
    try:
        return host.draw()
    except Err as e:
        raise DrawRefused(str(e.value)) from None


class _AdminProxy:
    """Same semantics as the in-process proxy: every access is reported; only granted names resolve."""
    __slots__ = ("_granted",)

    def __init__(self, granted):
        object.__setattr__(self, "_granted", frozenset(granted))

    def __dir__(self):
        return sorted(object.__getattribute__(self, "_granted"))

    def __setattr__(self, name, value):
        raise AttributeError("the administrator set is read-only")

    def __getattr__(self, name):
        host.probe(str(name))
        if name not in object.__getattribute__(self, "_granted"):
            raise AttributeError(name)

        def call(*args):
            try:
                out = _admin.call(str(name), json.dumps(list(args)))
            except Err as e:
                raise AdminRefused(str(e.value)) from None
            return json.loads(out)
        return call


class WitWorld(wit_world.WitWorld):
    def run_program(self, source: str, obs_json: str, granted_json: str) -> str:
        ns = {"__builtins__": builtins, "__name__": "exp3_program", "draw": _draw}
        if _admin is not None:
            ns["admin"] = _AdminProxy(json.loads(granted_json))
        try:
            exec(compile(source, "<exp3-program>", "exec"), ns)
            decide = ns.get("decide")
            if not callable(decide):
                raise Err("no_decide")
            return json.dumps(decide(json.loads(obs_json)))
        except Err:
            raise
        except BaseException:           # any exception, including SystemExit, is a failure, never a fallback
            raise Err("exception")
