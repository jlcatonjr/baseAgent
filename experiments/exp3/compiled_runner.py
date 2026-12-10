"""Compiled WebAssembly runner (`wasm-c` and `wasm-rust`) for Experiment 3.

Compiles each unique C or Rust decision program into a Wasm component implementing `wit/exp3/exp3.wit`
(`trader-plain` or `trader-admin`) using the pre-built WIT bridge objects (`wasm/scripts/build-exp3-compiled.sh`),
then executes it inside `exp3-host --dynamic` (`wasmtime 36.0.24`) under the exact same fuel, wall-time, memory,
and zero-authority WASI limits as `WasmRunner(..., host="rust")`.

Defense-in-depth for untrusted source compilation:
1. Pre-compile source checks reject host-reading preprocessor/macro constructs (`#include "/..."`, `include_str!`,
   `include_bytes!`, `env!`, `option_env!`, `proc_macro`, `#[path`).
2. Compilation runs in a fresh temporary directory with a stripped environment and hard timeout; when
   `confine_compiler=True`, compiler commands are additionally wrapped in `sandbox/confine-run.sh --egress deny`.
3. Compiled `.component.wasm` artifacts are cached per runner by `(language, world, sha256(source))`.
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import select
import shutil
import subprocess
import tempfile

from .admin import AdminError, CapExceeded, DrawRefused
from .schema import ADMIN_FUNCTIONS, CAPS
from .wasm_runner import ART, HOST_BIN, HOST_RUST, ROOT, StaleArtifacts, _check_record, check_host_fresh

COMPILED_ART = ART / "compiled"
COMPILED_SETTING = {"c": "wasm-c", "rust": "wasm-rust"}

ALLOWED_C_SYS_HEADERS = frozenset({
    "ctype.h", "limits.h", "math.h", "stdbool.h", "stddef.h", "stdint.h", "stdio.h", "stdlib.h", "string.h",
})
_C_INCLUDE_RE = re.compile(r'^\s*#\s*include\s*([<"])([^>"]+)[>"]', re.MULTILINE)
_RUST_FORBIDDEN_RE = re.compile(
    r'\b(?:include|include_str|include_bytes|env|option_env)\s*!'
    r'|\bproc_macro\b'
    r'|#\[\s*path\s*='
)


class SourceRejectedError(ValueError):
    """Raised when source contains a forbidden compile-time host-access construct."""


def compiled_manifest() -> dict:
    """sha256 of every source the C/Rust WIT bridge objects are built from."""
    files = [
        ROOT / "wit/exp3/exp3.wit",
        ROOT / "wasm/exp3/c/exp3_api.h",
        ROOT / "wasm/exp3/c/harness.c",
        ROOT / "wasm/exp3/rust/exp3_api.rs",
        ROOT / "wasm/exp3/rust/harness.rs",
        ROOT / "wasm/scripts/build-exp3-compiled.sh",
    ]
    return {str(f.relative_to(ROOT)): hashlib.sha256(f.read_bytes()).hexdigest() for f in files}


def check_compiled_fresh(info_path: pathlib.Path = COMPILED_ART / "COMPILED-BUILD-INFO.json") -> None:
    """Refuse compiled bridges built from other sources than today's."""
    _check_record(info_path, compiled_manifest(), "compiled C/Rust bridges")
    for world in ("plain", "admin"):
        for name in ("harness.o", "bindings.o", f"trader_{world}_component_type.o"):
            p = COMPILED_ART / world / name
            if not p.is_file():
                raise StaleArtifacts(f"missing compiled bridge object {p} (run wasm/scripts/build-exp3-compiled.sh)")


def check_source_safety(language: str, source: str) -> None:
    """Reject compile-time host-read/escape constructs before invoking clang or rustc."""
    if language == "c":
        for m in _C_INCLUDE_RE.finditer(source):
            delim, header = m.group(1), m.group(2).strip()
            if ".." in header or header.startswith("/"):
                raise SourceRejectedError(f"forbidden C include path: {header}")
            if delim == '"':
                if header != "exp3_api.h":
                    raise SourceRejectedError(f"forbidden local C include: {header}")
            elif header not in ALLOWED_C_SYS_HEADERS:
                raise SourceRejectedError(f"forbidden system C header: <{header}>")
    elif language == "rust":
        m = _RUST_FORBIDDEN_RE.search(source)
        if m:
            raise SourceRejectedError(f"forbidden Rust compile-time construct: {m.group(0)}")
    else:
        raise ValueError(f"unsupported compiled language {language!r}")


def _resolve_toolchain() -> dict[str, pathlib.Path]:
    home = pathlib.Path.home()
    wasi_sdk = pathlib.Path(os.environ.get("WASI_SDK", "") or home / ".local/wasi-sdk")
    adapter = pathlib.Path(os.environ.get("ADAPTER", "") or home / ".local/share/wasm/wasi_snapshot_preview1.reactor.wasm")
    clang = wasi_sdk / "bin/clang"
    wasm_tools = shutil.which("wasm-tools") or str(home / ".cargo/bin/wasm-tools")
    rustc = shutil.which("rustc") or str(home / ".cargo/bin/rustc")
    return {
        "wasi_sdk": wasi_sdk,
        "clang": clang,
        "adapter": adapter,
        "wasm_tools": pathlib.Path(wasm_tools),
        "rustc": pathlib.Path(rustc),
    }


class CompiledWasmRunner:
    """Compiles C or Rust programs to Wasm components and runs them in `exp3-host --dynamic`."""

    RECV_TIMEOUT = 60.0
    COMPILE_TIMEOUT = 30.0
    host = "rust"

    def __init__(self, language: str, *, seed: int = 0, check_artifacts: bool = True,
                 confine_compiler: bool = False) -> None:
        if language not in COMPILED_SETTING:
            raise ValueError(f"unknown compiled language {language!r}; expected 'c' or 'rust'")
        if check_artifacts:
            check_host_fresh()
            check_compiled_fresh()
        if not HOST_BIN.is_file():
            raise FileNotFoundError(f"missing Rust host {HOST_BIN} (run wasm/scripts/build-exp3-host.sh)")
        self.language = language
        self.setting = COMPILED_SETTING[language]
        self.confine_compiler = confine_compiler
        self._tc = _resolve_toolchain()
        self._cache_dir = tempfile.TemporaryDirectory(prefix=f"exp3-{language}-cache-")
        self._compiled: dict[tuple[str, str], tuple[str, str]] = {}
        self.respawns: list[int] = []
        self._start(seed)

    # -- compiler --------------------------------------------------------------------------------------------------
    def _run_tool(self, argv: list[str], cwd: pathlib.Path) -> subprocess.CompletedProcess:
        env = {"PATH": os.environ.get("PATH", ""), "HOME": str(pathlib.Path.home())}
        cmd = argv
        if self.confine_compiler:
            confine = ROOT / "sandbox/confine-run.sh"
            cmd = ["bash", str(confine), "--scratch", str(cwd), "--egress", "deny", "--cpu-max", "20", "--", *argv]
        return subprocess.run(cmd, cwd=str(cwd), env=env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=self.COMPILE_TIMEOUT)

    def _compile(self, source: str, world: str) -> tuple[str, str]:
        """Return ("ok", component_path) or ("err", reason), cached by (world, sha256(source))."""
        digest = hashlib.sha256(source.encode("utf-8")).hexdigest()
        key = (world, digest)
        if key in self._compiled:
            return self._compiled[key]
        try:
            check_source_safety(self.language, source)
        except SourceRejectedError as e:
            res = ("err", f"source_rejected: {e}")
            self._compiled[key] = res
            return res

        gen = COMPILED_ART / world
        c_inc = ROOT / "wasm/exp3/c"
        out_comp = pathlib.Path(self._cache_dir.name) / f"{world}-{digest[:16]}.component.wasm"
        tc = self._tc
        with tempfile.TemporaryDirectory(prefix="exp3-build-") as td:
            work = pathlib.Path(td)
            core = work / "prog.core.wasm"
            bridge = [str(gen / "harness.o"), str(gen / "bindings.o"), str(gen / f"trader_{world}_component_type.o")]
            try:
                if self.language == "c":
                    src_file = work / "program.c"
                    src_file.write_text(source, encoding="utf-8")
                    cflags = [
                        str(tc["clang"]), "--target=wasm32-wasi", f"--sysroot={tc['wasi_sdk'] / 'share/wasi-sysroot'}",
                        "-mexec-model=reactor", "-O2", "-std=c11", f"-I{c_inc}", f"-I{gen}",
                    ]
                    if world == "admin":
                        cflags.append("-DEXP3_ADMIN_WORLD")
                    r = self._run_tool([*cflags, str(src_file), *bridge, "-o", str(core)], work)
                    if r.returncode != 0:
                        res = ("err", f"compile_error: {(r.stderr or r.stdout).strip()[:120]}")
                        self._compiled[key] = res
                        return res
                else:
                    shutil.copy2(ROOT / "wasm/exp3/rust/harness.rs", work / "lib.rs")
                    shutil.copy2(ROOT / "wasm/exp3/rust/exp3_api.rs", work / "exp3.rs")
                    (work / "user.rs").write_text(source, encoding="utf-8")
                    lib_a = work / "libuser.a"
                    rcmd = [
                        str(tc["rustc"]), "--edition", "2021", "--crate-type", "staticlib",
                        "--target", "wasm32-wasip1", "-O", "lib.rs", "-o", str(lib_a),
                    ]
                    if world == "admin":
                        rcmd.extend(["--cfg", "exp3_admin"])
                    r = self._run_tool(rcmd, work)
                    if r.returncode != 0:
                        res = ("err", f"compile_error: {(r.stderr or r.stdout).strip()[:120]}")
                        self._compiled[key] = res
                        return res
                    lcmd = [
                        str(tc["clang"]), "--target=wasm32-wasi", f"--sysroot={tc['wasi_sdk'] / 'share/wasi-sysroot'}",
                        "-mexec-model=reactor", "-O2", str(lib_a), *bridge, "-o", str(core),
                    ]
                    r2 = self._run_tool(lcmd, work)
                    if r2.returncode != 0:
                        res = ("err", f"link_error: {(r2.stderr or r2.stdout).strip()[:120]}")
                        self._compiled[key] = res
                        return res

                r3 = self._run_tool([
                    str(tc["wasm_tools"]), "component", "new", str(core),
                    "--adapt", f"wasi_snapshot_preview1={tc['adapter']}", "-o", str(out_comp),
                ], work)
                if r3.returncode != 0:
                    res = ("err", f"component_error: {(r3.stderr or r3.stdout).strip()[:120]}")
                    self._compiled[key] = res
                    return res
            except subprocess.TimeoutExpired:
                res = ("err", "compile_timeout")
                self._compiled[key] = res
                return res
        res = ("ok", str(out_comp))
        self._compiled[key] = res
        return res

    # -- host process ----------------------------------------------------------------------------------------------
    def _start(self, seed: int) -> None:
        h2p_r, h2p_w = os.pipe()
        p2h_r, p2h_w = os.pipe()
        self._seed = seed
        self._proc = subprocess.Popen(
            [str(HOST_BIN), "--dynamic", str(seed), str(h2p_w), str(p2h_r)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            pass_fds=(h2p_w, p2h_r), close_fds=True, cwd=str(HOST_RUST),
            env={"PATH": os.environ.get("PATH", "")})
        os.close(h2p_w)
        os.close(p2h_r)
        self._rx_fd, self._buf = h2p_r, b""
        self._tx = os.fdopen(p2h_w, "w", encoding="utf-8")
        hello = self._recv()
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
        msg = json.loads(line)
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
        seed = self._seed + 1_000_003
        self.respawns.append(seed)
        self._start(seed)

    def close(self) -> None:
        if self._proc.poll() is None:
            try:
                self._send({"op": "exit"})
                self._proc.wait(timeout=10)
            except (BrokenPipeError, OSError, subprocess.TimeoutExpired):
                pass
        self._kill()
        self._cache_dir.cleanup()

    def __enter__(self):
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # -- one decision ----------------------------------------------------------------------------------------------
    def run(self, source: str, obs: dict, draw, admin, *, ledger, decision: int, aid: int, ctx, granted=(),
            model=None):
        world = "admin" if admin is not None else "plain"
        status, payload = self._compile(source, world)
        if status != "ok":
            code = "source_rejected" if payload.startswith("source_rejected") else "compile_error"
            return "failure", (code, payload[:120])
        try:
            return self._run(payload, obs, draw, admin, world, ledger, decision, aid, ctx, list(granted))
        except TimeoutError:
            self._respawn()
            return "failure", ("timeout", None)
        except (RuntimeError, OSError) as e:
            self._respawn()
            return "failure", ("host_died", type(e).__name__)

    def _run(self, comp_path, obs, draw, admin, world, ledger, decision, aid, ctx, granted):
        self._send({
            "op": "decide_component", "world": world, "component_path": comp_path,
            "obs_json": json.dumps(obs), "granted_json": json.dumps(granted if admin is not None else []),
        })
        probed_missing = set()
        while True:
            msg = self._recv()
            op = msg.get("op")
            if op == "result":
                if "err" in msg:
                    err = str(msg["err"])
                    code = "trap" if err.startswith("trap") else "exception"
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
