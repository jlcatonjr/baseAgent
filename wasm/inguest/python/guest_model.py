"""wasm/inguest/python/guest_model.py — the Python IN-GUEST model component (world model-guest,
wit-model/baseagent-model.wit; pairs python-schelling, python-sugarscape, python-zi).

Reader: the operator and the agents certifying the in-guest pairs (tmp/by-week/2026-W40/wasm-inguest-python.plan.md).

What is inside: the SAME Python model code as the python-askline native entry (models/ask_entry.py over
models/*.py, augment/ask_line.py, baseagent/), embedded with this module by componentize-py into one component
(wasm/scripts/build-inguest-python.sh). No source tree is preopened at run time: the modules are imported here,
at componentize-py's build-time pre-initialisation, so the snapshot already holds them.

What changes vs native: ONLY the transport. augment/ask_line.py still forms the native ASK line; instead of the
stdio write/readline, AskLine's transport hook (selected here, at build time) converts the line into the typed
request — a mirror of experiments/battery/native_augmented_host.mjs askLineToTyped — and calls decider.ask on
the asking agent's handle. run(args) returns the END line instead of printing it.

Agent ids (WIT get-decider(agent: u32)): the model's own agent id, Agent.aid (schelling: grid-fill index;
sugarscape: initial index, children from the model's monotonic _next_aid; zi: trader index). One handle per
agent, minted lazily on that agent's first ask, cached for the run, and dropped when run() returns.

No current agent (uniform rule, operator default; the same in the C, C++, Python and Rust in-guest components): an
ask that carries NO agent id (AskLine passes agent=None) is answered by the rule (-1) WITHOUT a host call; it is
never billed to some other agent (e.g. 0). Each one is counted (noAgentAsks) and reported: run() writes
"guest: N unattributed ask(s) (noAgentAsks: no current agent) answered by the rule" to stderr (diagnostic only; the
END line is unchanged). None of the battery seams asks without an id, so the count is 0 in every gate run.

SINGLE-USE: one run() per instance (as wasm/inguest/common/decider_transport.c). The model modules hold
module-level state a second run could inherit, so a second call returns err "single-use instance" without running;
the host instantiates a fresh component per run (inguest_cell.mjs runInGuestCell does). The --sys-version
diagnostic is not a model run and does not consume the instance.

Arming: the seam is armed unless args carry --no-ask (or --plain), as inguest_cell.mjs expects; "--augmented" is
accepted and ignored. A get-decider error (handle-cap / revoked) makes that decision fall back to the rule
WITHOUT a host call (no native counterpart; the comparison requires refusedMints == 0).

Diagnostic: run(["--sys-version"]) returns "SYSVERSION <sys.version> | platform=<sys.platform> | ..." (not an END
line, so inguest_cell.mjs scores it code 1; it is for reading the embedded CPython, never a model run).

Enforcement (W1): reach = the component's import surface (decide + componentize-py's full WASI set, incl.
sockets/filesystem; denial of those is the host's WASI shim, Layer 5, not the surface). One instance holds every
agent: no per-agent confinement (plan §6). Accuracy is guest-reported.
"""
import sys

import wit_world
from wit_world.imports import decide
from componentize_py_types import Err

# Eager imports: everything the three seams import lazily at run time (measured natively: augment.harness,
# augment.llm_choice, models.*, _sha2 for str-seeded random.Random, _colorize for argparse), so no import
# reaches the (absent) filesystem at run time.
import _sha2  # noqa: F401
import _colorize  # noqa: F401
import argparse  # noqa: F401
import augment  # noqa: F401
import augment.harness  # noqa: F401
import augment.llm_choice  # noqa: F401
import augment.manager  # noqa: F401
import models.schelling  # noqa: F401
import models.sugarscape  # noqa: F401
import models.sugarscape_agents  # noqa: F401
import models.sugarscape_genetics  # noqa: F401
import models.sugarscape_control  # noqa: F401
import models.zi_traders  # noqa: F401
import models.ask_entry as entry
from augment.ask_line import AskLine

_ROLES = {"buyer": decide.Role.BUYER, "seller": decide.Role.SELLER}


def ask_line_to_typed(line):
    """Mirror of native_augmented_host.mjs askLineToTyped over a line AskLine formed: (n, request, rule).
    ctx values are float(token) of the %.4f text (= JS Number = strtod), i.e. pre-rounded as the WIT requires;
    desc features are integral floats; zi has no rule. Validation is left to the host (rebuildAskLine), which
    counts a bad request as malformed exactly as parseAskLine counts a bad stdio line."""
    parts = line.split()
    n = int(parts[1])
    rule = None
    if len(parts) >= 2 and parts[-2] == "rule":
        rule = int(parts[-1])
        parts = parts[:-2]
    tag = parts[2] if len(parts) > 2 else None
    if tag == "zi":
        lo, hi, bid, ask, ceiling = (int(t) for t in parts[4:9])
        return n, decide.Request_Zi(decide.ZiQuote(_ROLES[parts[3]], lo, hi, bid, ask, ceiling)), None
    if tag == "sugdesc":
        return n, decide.Request_Sugdesc([float(t) for t in parts[3:]]), rule
    if tag == "dgadesc":
        return n, decide.Request_Dgadesc([float(t) for t in parts[3:]]), rule
    return n, decide.Request_Ctx([float(t) for t in parts[2:]]), rule


class DeciderTransport:
    """AskLine transport: one decider handle per agent id; returns the host's s32 (-1 = use the rule)."""

    def __init__(self):
        self.handles = {}
        self.refused = 0
        self.no_agent_asks = 0

    def __call__(self, line, agent):
        if agent is None:                         # no current agent: the rule, no host call, counted (header)
            self.no_agent_asks += 1
            return -1
        aid = int(agent)
        h = self.handles.get(aid)
        if h is None:
            try:
                h = decide.get_decider(aid)
            except Err:
                self.refused += 1
                return None                       # fail closed to the rule; no host call
            self.handles[aid] = h
        n, req, rule = ask_line_to_typed(line)
        return h.ask(n, req, rule)

    def close(self):
        for h in self.handles.values():
            try:
                h.__exit__(None, None, None)      # drop the resource handle
            except Exception:
                pass
        self.handles.clear()


_USED = False                                     # single-use: set by the first model run() (header)


class WitWorld(wit_world.WitWorld):
    def run(self, args):
        global _USED
        args = list(args)
        if args == ["--sys-version"]:
            return (f"SYSVERSION {sys.version} | platform={sys.platform} | "
                    f"sklearn_loaded={'sklearn' in sys.modules} numpy_loaded={'numpy' in sys.modules}")
        if _USED:
            raise Err("guest: single-use instance (run() already called; instantiate a fresh component)")
        _USED = True
        if not sys.argv:                          # argparse derives prog from argv[0]; native prog = "ask_entry.py"
            sys.argv = ["ask_entry.py"]
        try:
            parsed = entry.parse_entry_args(args)
        except SystemExit as e:
            raise Err(f"args: argparse exit {e.code}")
        except Exception as e:                    # never trap on bad args
            raise Err(f"args: {type(e).__name__}: {e}")
        if parsed is None:
            raise Err("args: unsupported seam")
        a, seam, steps, kwargs = parsed
        transport = DeciderTransport()
        ask = AskLine(armed=(not a.no_ask and not a.plain), transport=transport)
        try:
            return entry.run(seam, a.seed, steps, kwargs, mode=("plain" if a.plain else "askline"), ask=ask)
        except Exception as e:                    # a guest-side failure is err, never a trap
            raise Err(f"{type(e).__name__}: {e}")
        finally:
            transport.close()
            if transport.no_agent_asks:
                sys.stderr.write(f"guest: {transport.no_agent_asks} unattributed ask(s) (noAgentAsks: no current agent) "
                                 "answered by the rule\n")
