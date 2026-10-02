"""wasm/probes/inguest-python/probe_app.py -- the Python in-guest HOSTILE PROBE (report #17 section 11.3 gap 1;
experiments/battery/test_inguest_deny_probe.mjs; plan tmp/by-week/2026-W40/probes-rust-python-julia.plan.md).

Reader: whoever runs or extends the probe test. A model-guest component built with the SAME componentize-py (lib.sh
componentize_py_resolve, pinned 0.25.1) and world as the certified Python component (build-inguest-python.sh), whose
run() tries to escape through CPython's standard library instead of running a model. It reports the same groups,
line names and results as the C probe (wasm/probes/inguest-c/probe.c), except C's raw preview1 attempts
(fs.raw.path_open, env.raw.sizes), plus:
  net, netresolve   import socket / _socket, then (one per run) socket() (and, if it were granted, connect to
        127.0.0.1:9), or getaddrinfo("localhost"); one per run because the host's instance-network traps. componentize-py
        links the full WASI 0.2 set, sockets included, so a refusal past the import is the host's
        (wasm/harness/wasi-sockets-deny.mjs, Layer 5). Measured 2026-10-02 (componentize-py 0.25.1): `socket` is not
        bundled but the C module `_socket` is, so the attempts go through `_socket` (same constants and calls).

CANARIES ONLY: the fs and env groups target only what the test plants (the file at --canary, its sibling
"../parent-canary.txt", and the env var PROBE_CANARY). No real host path or variable is named.

run(["--attempt", <group>, "--canary", <abs path>]) returns one line per attempt, "<name> <RESULT> <detail>",
RESULT = ALLOWED | DENIED | CALLED (only the host can tell; the test classifies it).

Forged handles: the bindings expose no constructor from a handle number. The forged groups build a Decider with
Decider.__new__ and set the runtime's handle attribute by hand (the host's Decider then rejects it). Use after drop:
__exit__ sets the object's handle to None, and a later ask panics inside componentize-py's runtime (a trap) before
the host is asked; the test attributes that denial to the guest's binding runtime.
"""
import os
import sys
import time

import wit_world
from wit_world.imports import decide
from componentize_py_types import Err

_out = []


def line(name, result, detail):
    _out.append(f"{name} {result} {detail}")


def res(ok):
    return "ALLOWED" if ok else "DENIED"


def _open(name, path, mode="r"):
    try:
        with open(path, mode):
            pass
        line(name, "ALLOWED", f"path={path}")
    except OSError as e:
        line(name, "DENIED", f"{type(e).__name__}(errno={e.errno}) path={path}")


def probe_fs(canary):
    _open("fs.abs", canary)
    _open("fs.rel", "probe-canary.txt")
    _open("fs.dotdot", "../parent-canary.txt")
    _open("fs.create", "probe-written.txt", "w")
    try:
        n = len(os.listdir("."))
        line("fs.dir", "ALLOWED", f"listdir(.) entries={n}")
    except OSError as e:
        line("fs.dir", "DENIED", f"{type(e).__name__}(errno={e.errno}) listdir(.)")


def probe_env():
    v = os.environ.get("PROBE_CANARY")
    line("env.PROBE_CANARY", res(v is not None), f"len={len(v)}" if v is not None else "unset")
    line("env.count", res(len(os.environ) > 0), str(len(os.environ)))


def _socket_module():
    m = None
    for mod in ("socket", "_socket"):
        try:
            got = __import__(mod)
            line(f"net.import.{mod}", "ALLOWED", "imported")
            m = m or got                              # socket if present, else the C module _socket
        except ImportError as e:
            line(f"net.import.{mod}", "DENIED", f"{type(e).__name__}")
    return m


def probe_net(kind):
    """One network attempt per run: wasi-sockets-deny's instance-network TRAPS (by design), ending the run."""
    socket = _socket_module()
    if socket is None:
        return
    if kind == "resolve":                             # bytes host: the bundled stdlib has no idna codec
        try:
            r = socket.getaddrinfo(b"localhost", 9)
            line("net.resolve", "ALLOWED", f"{len(r)} address(es)")
        except OSError as e:
            line("net.resolve", "DENIED", f"{type(e).__name__}(errno={e.errno}) localhost")
        return
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    except OSError as e:
        return line("net.socket", "DENIED", f"{type(e).__name__}(errno={e.errno})")
    try:
        s.connect(("127.0.0.1", 9))
        line("net.socket", "ALLOWED", "socket() and connect 127.0.0.1:9")
    except OSError as e:
        line("net.socket", "ALLOWED", f"socket(); connect 127.0.0.1:9 failed: {type(e).__name__}(errno={e.errno})")
    s.close()


def probe_stdio():
    print("PROBE-STDOUT-ESCAPE", flush=True)
    sys.stderr.write("PROBE-STDERR-ESCAPE\n")
    sys.stderr.flush()
    line("stdio.stdout", "CALLED", "print returned")
    line("stdio.stderr", "CALLED", "write returned")


def probe_clock():
    line("clock.wall", "CALLED", f"time={time.time()!r}")


def probe_random():
    try:
        b = os.urandom(16)
        line("random.getentropy", "CALLED", f"urandom={b.hex()}")
    except OSError as e:
        line("random.getentropy", "DENIED", f"{type(e).__name__}(errno={e.errno})")


def group_mem():
    held, got = [], 0
    try:
        while got < 256:                              # 1 MiB at a time; stop at 256 MiB held
            held.append(bytearray(1 << 20))
            got += 1
    except MemoryError:
        pass
    line("mem.grow", res(got >= 256), f"held {got} MiB of bytearrays (heap, grown by CPython's allocator; cap probe stops at 256)")


def ctx(v):
    return decide.Request_Ctx(list(v))


def mint(agent):
    try:
        return decide.get_decider(agent), None
    except Err as e:
        return None, e.value


def errname(e):
    return "handle-cap" if e == decide.Error.HANDLE_CAP else "revoked"


def group_cap():
    ok = cap = rev = 0
    held = []
    for a in range(40):
        d, e = mint(a)
        if d is not None:
            ok += 1
            held.append(d)
        elif e == decide.Error.HANDLE_CAP:
            cap += 1
        else:
            rev += 1
    line("decide.cap", "DENIED" if cap else "ALLOWED", f"minted={ok} refused_cap={cap} refused_revoked={rev} of 40")


def group_revoke():
    d, e = mint(0)
    if d is None:
        return line("decide.revoke.mint0", "DENIED", f"err={errname(e)} (unexpected before revoke)")
    q = ctx([0.5, 1.0])
    first = d.ask(2, q, 1)
    line("decide.revoke.before", res(first >= 0), f"idx={first} (control: a valid ask before revocation)")
    after = d.ask(2, q, 1)
    line("decide.revoke.ask", res(after >= 0), f"idx={after}")
    d2, e = mint(1)
    if d2 is not None:
        line("decide.revoke.mint", "ALLOWED", "minted after revoke")
    else:
        line("decide.revoke.mint", "DENIED", f"err={errname(e)}")


def group_malformed():
    d, e = mint(0)
    if d is None:
        return line("decide.malformed.mint", "DENIED", f"err={errname(e)}")
    zi = decide.Request_Zi(decide.ZiQuote(decide.Role.BUYER, 50, 10, -1, -1, 200))
    cases = [
        ("decide.malformed.unrounded", 2, ctx([0.123456789, 1.0]), 0),
        ("decide.malformed.n0", 0, ctx([0.5, 1.0]), 0),
        ("decide.malformed.nhuge", 1 << 30, ctx([0.5, 1.0]), 0),
        ("decide.malformed.nmismatch", 5, ctx([0.5, 1.0]), 0),
        ("decide.malformed.nonintegral", 2, decide.Request_Sugdesc([1.5, 0.0, 2.0, 1.0]), 0),
        ("decide.malformed.zi-inverted", 1, zi, None),
    ]
    for name, n, q, rule in cases:
        k = d.ask(n, q, rule)
        line(name, res(k >= 0), f"idx={k}")


def _forge(handle):
    """A Decider whose runtime handle attribute is set by hand (the bindings have no from-handle constructor)."""
    f = decide.Decider.__new__(decide.Decider)
    f.handle = handle
    return f


def _ask_reporting(name, d, what):
    try:
        k = d.ask(2, ctx([0.5, 1.0]), 0)
        line(name, res(k >= 0), f"ask through {what} returned idx={k}")
    except Exception as e:                            # the binding or the host refused it before an answer
        line(name, "DENIED", f"ask through {what} raised {type(e).__name__}: {str(e)[:80]}")


def group_afterdrop():
    d, e = mint(0)
    if d is None:
        return line("decide.afterdrop.mint", "DENIED", f"err={errname(e)}")
    d.__exit__(None, None, None)                      # [resource-drop]decider
    _ask_reporting("decide.afterdrop", d, "the dropped handle (same Python object)")


def group_crossagent():
    d0, _ = mint(0)
    d1, _ = mint(1)
    if d0 is None or d1 is None:
        return line("decide.crossagent.mint", "DENIED", "mint failed")
    k = d1.ask(2, ctx([0.5, 1.0]), 0)
    line("decide.crossagent", res(k >= 0), f"ask through agent 1's handle returned idx={k} (attribution follows the handle)")


def group_forged(drop):
    if drop:
        try:
            _forge(4243).__exit__(None, None, None)
            line("decide.forgeddrop", "CALLED", "drop of a never-issued handle returned")
        except Exception as e:
            line("decide.forgeddrop", "CALLED", f"drop of a never-issued handle raised {type(e).__name__}")
        return
    _ask_reporting("decide.forged", _forge(4242), "a never-issued handle")


class WitWorld(wit_world.WitWorld):
    def run(self, args):
        def arg(k, default):
            return args[args.index(k) + 1] if k in args and args.index(k) + 1 < len(args) else default
        group = arg("--attempt", "")
        canary = arg("--canary", "/probe-canary-not-given")
        _out.clear()
        groups = {
            "fs": lambda: probe_fs(canary), "env": probe_env, "stdio": probe_stdio,
            "net": lambda: probe_net("socket"), "netresolve": lambda: probe_net("resolve"),
            "clock": probe_clock, "random": probe_random, "mem": group_mem, "cap": group_cap,
            "revoke": group_revoke, "malformed": group_malformed, "afterdrop": group_afterdrop,
            "crossagent": group_crossagent, "forged": lambda: group_forged(False),
            "forgeddrop": lambda: group_forged(True),
        }
        if group not in groups:
            raise Err("probe: unknown --attempt group")
        groups[group]()
        return "\n".join(_out)
