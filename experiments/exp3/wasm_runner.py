"""The WebAssembly runner: sends each decision to a guest through a host process and answers the guest's calls.

The host process (`wasm/exp3/host-node/host.mjs`, host "node-dev", or the Rust host `wasm/exp3/host-rust`, host
"rust") speaks JSON lines on two inherited pipe descriptors; its stdin, stdout and stderr are /dev/null and its environment holds only PATH, so nothing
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

Scripted programs only on the Node host, which sets no resource limits. The Rust host bounds fuel, wall time and
memory per decision (`CAPS`); it is built by `wasm/scripts/build-exp3-host.sh`, whose record (`HOST-BUILD-INFO.json`)
the runner checks against today's host sources, as it checks the guests.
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


HOST_RUST = ROOT / "wasm" / "exp3" / "host-rust"
HOST_BIN = HOST_RUST / "target" / "release" / "exp3-host"


def host_manifest() -> dict:
    """sha256 of every source the Rust host is built from (wasm/scripts/build-exp3-host.sh writes the same list)."""
    files = [HOST_RUST / "Cargo.toml", HOST_RUST / "Cargo.lock", HOST_RUST / "src" / "main.rs",
             ROOT / "wasm/scripts/build-exp3-host.sh"]
    return {str(f.relative_to(ROOT)): hashlib.sha256(f.read_bytes()).hexdigest() for f in files}


def _check_record(info_path: pathlib.Path, manifest: dict, what: str) -> dict:
    """Load a build record and refuse it unless it was built from today's sources; return the record."""
    try:
        info = json.loads(info_path.read_text())
    except (OSError, ValueError) as e:
        raise StaleArtifacts(f"no build record at {info_path}") from e
    recorded = info.get("sources") or {}
    if recorded != manifest:
        changed = sorted(k for k in set(recorded) | set(manifest) if recorded.get(k) != manifest.get(k))
        raise StaleArtifacts(f"{what} built from other sources: {changed[:5]}")
    return info


def _sha256(f: pathlib.Path) -> str | None:
    return hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else None


def check_fresh(info_path: pathlib.Path = ART / "BUILD-INFO.json") -> None:
    """Refuse guests built from other sources than today's, or that differ from their build record."""
    info = _check_record(info_path, source_manifest(), "guests")
    for name, digest in info.get("components", {}).items():
        f = ART / f"{name}.component.wasm"
        if _sha256(f) != digest:
            raise StaleArtifacts(f"{f.name} differs from its build record")


def check_host_fresh(info_path: pathlib.Path = ART / "HOST-BUILD-INFO.json") -> None:
    """Refuse a Rust host built from other sources than today's, or a binary that differs from its record."""
    info = _check_record(info_path, host_manifest(), "the Rust host")
    if _sha256(HOST_BIN) != info.get("binary"):
        raise StaleArtifacts("the Rust host binary differs from its build record")


class WasmRunner:
    """A runner backed by one host process serving one language's two worlds."""

    RECV_TIMEOUT = 60.0
    RUST_START_TIMEOUT = 300.0     # the Rust host compiles both components before it says ready (13-21 s measured)

    def __init__(self, language: str = "python", *, host: str = "node-dev", seed: int = 0,
                 check_artifacts: bool = True) -> None:
        if host not in ("node-dev", "rust"):
            raise ValueError(f"unknown host {host!r}; expected 'node-dev' or 'rust'")
        if check_artifacts:
            check_fresh()
            if host == "rust":
                check_host_fresh()
        self.language = language
        self.host = host
        self.setting = SETTING[language]
        # the two worlds' guests: component files for the Rust host, jco-transpiled folders for the Node host
        if host == "rust":
            self._guests = [ART / f"{PREFIX[language]}-trader-{w}.component.wasm" for w in ("plain", "admin")]
            present = pathlib.Path.is_file
            if not HOST_BIN.is_file():
                raise FileNotFoundError(f"missing Rust host {HOST_BIN} (run wasm/scripts/build-exp3-host.sh)")
        else:
            self._guests = [ART / f"{PREFIX[language]}-trader-{w}-js" for w in ("plain", "admin")]
            present = pathlib.Path.is_dir
        for g in self._guests:
            if not present(g):
                raise FileNotFoundError(f"missing guest {g} (run wasm/scripts/build-exp3.sh)")
        self.respawns: list[int] = []          # the seeds of hosts started after a failure
        self._start(seed)

    # -- the host process ------------------------------------------------------------------------------------------
    def _start(self, seed: int) -> None:
        h2p_r, h2p_w = os.pipe()
        p2h_r, p2h_w = os.pipe()
        self._seed = seed
        if self.host == "rust":
            argv, cwd = [str(HOST_BIN)], HOST_RUST
        else:
            argv, cwd = ["node", str(ROOT / "wasm/exp3/host-node/host.mjs")], ROOT / "wasm/exp3/host-node"
        self._proc = subprocess.Popen(
            [*argv, *map(str, self._guests), str(seed), str(h2p_w), str(p2h_r)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            pass_fds=(h2p_w, p2h_r), close_fds=True, cwd=str(cwd),
            env={"PATH": os.environ.get("PATH", "")})
        os.close(h2p_w)
        os.close(p2h_r)
        self._rx_fd, self._buf = h2p_r, b""
        self._tx = os.fdopen(p2h_w, "w", encoding="utf-8")
        hello = self._recv(self.RUST_START_TIMEOUT if self.host == "rust" else None)
        if hello.get("op") != "ready":
            raise RuntimeError(f"host did not start: {hello}")

    def _recv(self, timeout: float | None = None) -> dict:
        timeout = self.RECV_TIMEOUT if timeout is None else timeout
        while b"\n" not in self._buf:
            if len(self._buf) > CAPS["rpc_line_bytes"]:
                raise RuntimeError("rpc line too long")
            ready, _, _ = select.select([self._rx_fd], [], [], timeout)
            if not ready:
                raise TimeoutError(f"no message from the host in {timeout}s")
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
