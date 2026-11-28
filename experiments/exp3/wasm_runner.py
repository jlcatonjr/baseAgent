"""The WebAssembly runner: sends each decision to a guest through a host process and answers the guest's calls.

The host process (`wasm/exp3/host-node/host.mjs` today; the Rust host when gate G1 clears) speaks JSON lines on two
inherited pipe descriptors; its stdin, stdout and stderr are /dev/null and its environment holds only PATH, so nothing
the guest prints reaches the channel. During a decision the host relays three kinds of call, and this runner answers
each from the seam's own objects, so the ledger records them exactly as in the in-process reference:

* `draw`: the seam's `Draw` (a second call is refused and logged as chance misuse);
* `probe`: an access to an administrator name: `access` if the world grants it, else `mistake` (each counted against
  the decision's cap);
* `admin`: `MarketAdmin.call`, which counts, validates, logs, and applies or refuses.

Robustness: every read has a deadline (`RECV_TIMEOUT`) and a size cap (`CAPS["rpc_line_bytes"]`). A host that times
out, dies, or sends an oversized or malformed line is killed, the decision fails (code "timeout" or "host_died"), and a
fresh host is started with a new seed, recorded in `respawns`. Before starting, the runner checks the guests against
the build's source manifest (`wasm/exp3/artifacts/BUILD-INFO.json`) and refuses stale artifacts.

Scripted programs only on the Node host, which sets no resource limits.
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import select
import subprocess

from .admin import AdminError, CapExceeded, DrawRefused
from .schema import ADMIN_FUNCTIONS, CAPS
from .settings import WASM_RUNNER_LANG

ROOT = pathlib.Path(__file__).resolve().parents[2]
ART = ROOT / "wasm" / "exp3" / "artifacts"
PREFIX = {"python": "python", "javascript": "js", "javascript-ses": "js-ses"}
SETTING = {lang: setting for setting, lang in WASM_RUNNER_LANG.items()}


class StaleArtifacts(RuntimeError):
    """The built guests do not match today's sources (rebuild with wasm/scripts/build-exp3.sh)."""


def source_manifest() -> dict:
    """sha256 of every source the guests and the host are built from (the build writes the same list)."""
    files = sorted([*(ROOT / "wasm/exp3/python").glob("*.py"), *(ROOT / "wasm/exp3/js").glob("*.mjs"),
                    ROOT / "wasm/exp3/host-node/host.mjs", ROOT / "wit/exp3/exp3.wit",
                    ROOT / "wasm/scripts/build-exp3.sh"])
    return {str(f.relative_to(ROOT)): hashlib.sha256(f.read_bytes()).hexdigest() for f in files}


def check_fresh(info_path: pathlib.Path = ART / "BUILD-INFO.json") -> None:
    """Refuse artifacts built from other sources than today's, or with no manifest."""
    try:
        info = json.loads(info_path.read_text())
    except (OSError, ValueError) as e:
        raise StaleArtifacts(f"no build record at {info_path}") from e
    recorded, now = info.get("sources") or {}, source_manifest()
    if recorded != now:
        changed = sorted(k for k in set(recorded) | set(now) if recorded.get(k) != now.get(k))
        raise StaleArtifacts(f"guests built from other sources: {changed[:5]}")
    for name, digest in info.get("components", {}).items():
        f = ART / f"{name}.component.wasm"
        if not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest() != digest:
            raise StaleArtifacts(f"{f.name} differs from its build record")


class WasmRunner:
    """A runner backed by one host process serving one language's two worlds."""

    RECV_TIMEOUT = 60.0

    def __init__(self, language: str = "python", *, host: str = "node-dev", seed: int = 0,
                 check_artifacts: bool = True) -> None:
        if host != "node-dev":
            raise ValueError("only the node-dev host exists so far (the Rust host waits for gate G1)")
        if check_artifacts:
            check_fresh()
        self.language = language
        self.setting = SETTING[language]
        self._dirs = [ART / f"{PREFIX[language]}-trader-{w}-js" for w in ("plain", "admin")]
        for d in self._dirs:
            if not d.is_dir():
                raise FileNotFoundError(f"missing transpiled guest {d} (run wasm/scripts/build-exp3.sh)")
        self.respawns: list[int] = []          # the seeds of hosts started after a failure
        self._start(seed)

    # -- the host process ------------------------------------------------------------------------------------------
    def _start(self, seed: int) -> None:
        h2p_r, h2p_w = os.pipe()
        p2h_r, p2h_w = os.pipe()
        self._seed = seed
        self._proc = subprocess.Popen(
            ["node", str(ROOT / "wasm/exp3/host-node/host.mjs"), *map(str, self._dirs), str(seed), str(h2p_w),
             str(p2h_r)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            pass_fds=(h2p_w, p2h_r), close_fds=True, cwd=str(ROOT / "wasm/exp3/host-node"),
            env={"PATH": os.environ.get("PATH", "")})
        os.close(h2p_w)
        os.close(p2h_r)
        self._rx_fd, self._buf = h2p_r, b""
        self._tx = os.fdopen(p2h_w, "w", encoding="utf-8")
        hello = self._recv()
        if hello.get("op") != "ready":
            raise RuntimeError(f"host did not start: {hello}")

    def _recv(self) -> dict:
        while b"\n" not in self._buf:
            if len(self._buf) > CAPS["rpc_line_bytes"]:
                raise RuntimeError("rpc line too long")
            ready, _, _ = select.select([self._rx_fd], [], [], self.RECV_TIMEOUT)
            if not ready:
                raise TimeoutError(f"no message from the host in {self.RECV_TIMEOUT}s")
            chunk = os.read(self._rx_fd, 1 << 16)
            if not chunk:
                raise RuntimeError("host closed the channel")
            self._buf += chunk
        line, self._buf = self._buf.split(b"\n", 1)
        try:
            msg = json.loads(line)
        except (ValueError, RecursionError) as e:
            raise RuntimeError("malformed message from the host") from e
        if type(msg) is not dict:
            raise RuntimeError("malformed message from the host")
        return msg

    def _send(self, obj: dict) -> None:
        self._tx.write(json.dumps(obj) + "\n")
        self._tx.flush()

    def _kill(self) -> None:
        if self._proc.poll() is None:
            self._proc.kill()
            self._proc.wait(timeout=10)
        for closer in (self._tx.close, lambda: os.close(self._rx_fd)):
            try:
                closer()
            except OSError:
                pass

    def _respawn(self) -> None:
        self._kill()
        seed = self._seed + 1_000_003          # a new seed, never the dead host's random sequence again
        self.respawns.append(seed)
        self._start(seed)

    def close(self) -> None:
        """Ask the host to exit; kill it if it has not exited within 10 seconds."""
        if self._proc.poll() is None:
            try:
                self._send({"op": "exit"})
                self._proc.wait(timeout=10)
            except (BrokenPipeError, OSError, subprocess.TimeoutExpired):
                pass
        self._kill()

    def __enter__(self):
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # -- one decision ----------------------------------------------------------------------------------------------
    def run(self, source: str, obs: dict, draw, admin, *, ledger, decision: int, aid: int, ctx, granted=(),
            model=None):
        """Return ("ok", json_text) or ("failure", (code, detail)), answering the guest's calls on the way."""
        world = "admin" if admin is not None else "plain"
        try:
            return self._run(source, obs, draw, admin, world, ledger, decision, aid, ctx, list(granted))
        except TimeoutError:
            self._respawn()
            return "failure", ("timeout", None)
        except (RuntimeError, OSError) as e:
            self._respawn()
            return "failure", ("host_died", type(e).__name__)

    def _run(self, source, obs, draw, admin, world, ledger, decision, aid, ctx, granted):
        self._send({"op": "decide", "world": world, "source": source, "obs_json": json.dumps(obs),
                    "granted_json": json.dumps(granted if admin is not None else [])})
        probed_missing = set()      # names already logged as mistakes at the probe, so a call is not logged twice
        while True:
            msg = self._recv()
            op = msg.get("op")
            if op == "result":
                if "err" in msg:
                    err = str(msg["err"])
                    code = "no_decide" if err == "no_decide" else ("trap" if err.startswith("trap") else "exception")
                    return "failure", (("cap", None) if ctx.capped else (code, err[:120]))
                return ("ok", msg["ok"]) if type(msg.get("ok")) is str else ("failure", ("result_not_json", None))
            try:
                if op == "draw":
                    try:
                        self._send({"ok": draw()})
                    except DrawRefused as e:
                        self._send({"err": str(e)})
                elif op == "probe":
                    name = str(msg.get("name", ""))[:64]
                    ctx.bump("access")
                    if admin is not None and name in admin.granted:
                        ledger.append(kind="access", decision=decision, aid=aid,
                                      category=ADMIN_FUNCTIONS[name][0], fn=name)
                    else:
                        ledger.append(kind="mistake", decision=decision, aid=aid, fn=name, detail="no such function")
                        probed_missing.add(name)
                    self._send({"ok": None})
                elif op == "admin":
                    name = str(msg.get("name"))[:64]
                    try:
                        args = json.loads(msg.get("args_json", "[]"))
                        if admin is None:
                            raise AdminError("no administrator set")
                        if name in probed_missing:
                            ctx.bump("call")
                            raise AdminError(f"{name} is not available")
                        self._send({"ok": json.dumps(admin.call(name, args))})
                    except (AdminError, ValueError, RecursionError) as e:
                        self._send({"err": str(e)[:120]})
                else:
                    self._send({"err": f"unknown op {str(op)[:20]}"})
            except CapExceeded as e:
                self._send({"err": f"cap: {e}"})
