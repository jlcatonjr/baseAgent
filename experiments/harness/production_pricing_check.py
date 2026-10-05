#!/usr/bin/env python3
"""Offline production-pricing check (harness-a12-v4): the production layer's own `llm_runner.pricing_for` per profile.

`manifest_preflight.py` runs this file in a SUBPROCESS (`python -I`, cwd = the repository root, an environment with
no key) and reads one JSON line from it. It exists because the preflight's own worst case (k2's formula) never asked
whether the production recipe accepts a model's pinned tariff: at harness-a12-v3, gemini-2.5-flash-lite passed every
preflight and then stopped in `pricing_for` at Kevin's production screen (5 Oct 2026).

Input (stdin): a JSON list of {"model", "condition", "profile"}. Output (stdout): one JSON object
{"config": <the configuration file read>, "results": [{"model", "condition", "ok", "recipe" | "error"}]}.

Offline by construction: before the production layer is imported, socket connections and new subprocesses are
refused in this process, and the profiles are priced from the frozen endpoint snapshots (`pricing_for` reads the
snapshot and builds the sealed backend; it makes no call).

The production modules read a bound simulation when they are imported (`experiments.agenticcapital_production.
science()`). This process binds a stand-in whose `CFG` is the experiment's real configuration (the file Kevin's
`sim/ac_sim.py` names as CONFIG_PATH), so `backend_for`'s profile-key checks are the production ones; nothing else of
the simulation is used by `pricing_for`. The stand-in exists only in this short-lived child process, which never makes
a call, so no paid or recorded work can run under it.
"""
import json
import os
import pathlib
import re
import socket
import subprocess
import sys
import types

REPO = pathlib.Path(__file__).resolve().parents[2]
SIM = REPO / "Projects" / "AgenticCapital" / "experiment1" / "sim" / "ac_sim.py"
# Depends on the form of ac_sim.py's CONFIG_PATH line (Kevin's file); a reformatted line fails closed (SystemExit), and
# tests/test_manifest_preflight.py holds the line to this pattern.
CONFIG_LINE = re.compile(r"^CONFIG_PATH = os\.path\.join\(ROOT, 'config', '([A-Za-z0-9_.-]+\.json)'\)", re.M)


def _refuse(*_a, **_k):
    raise OSError("production_pricing_check is offline: no network connection or subprocess")


def _offline() -> None:
    socket.socket.connect = _refuse
    socket.socket.connect_ex = _refuse
    socket.create_connection = _refuse
    subprocess.Popen = _refuse
    for name in ("system", "popen", "fork", "forkpty", "posix_spawn", "posix_spawnp", "execv", "execve", "execl",
                 "execle", "execlp", "execlpe", "execvp", "execvpe", "spawnv", "spawnve", "spawnl", "spawnle"):
        if hasattr(os, name):
            setattr(os, name, _refuse)


def config_path() -> pathlib.Path:
    """The configuration the experiment's simulation loads (its CONFIG_PATH line), read from its source."""
    m = CONFIG_LINE.search(SIM.read_text())
    if not m:
        raise SystemExit(f"no CONFIG_PATH line found in {SIM}")
    return SIM.parent.parent / "config" / m.group(1)


def _bind_stand_in(cfg_file: pathlib.Path):
    import experiments.agenticcapital_production as PKG
    S = types.ModuleType("production_pricing_check_stand_in")
    S.__file__ = str(pathlib.Path(__file__).resolve())
    S.CFG = json.loads(cfg_file.read_text())
    S.CODE_ID = {"stand_in": "production_pricing_check"}
    S.RUNTIME = {"stand_in": True}
    S.canon = lambda o: json.dumps(o, sort_keys=True, separators=(",", ":"))
    S.ReplayMismatch = type("ReplayMismatch", (Exception,), {})
    PKG.bind(S)


def price(entries: list) -> dict:
    cfg = config_path()
    _bind_stand_in(cfg)
    from experiments.agenticcapital_production import llm_runner as R
    results = []
    for e in entries:
        row = {"model": e["model"], "condition": e["condition"]}
        try:
            row.update(ok=True, recipe=R.pricing_for(e["profile"]))
        except Exception as exc:                        # noqa: BLE001  (every refusal is reported, never raised)
            row.update(ok=False, error=f"{type(exc).__name__}: {exc}")
        results.append(row)
    return {"config": str(cfg.relative_to(REPO)), "results": results}


def main() -> int:
    _offline()
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    entries = json.loads(sys.stdin.read())
    print(json.dumps(price(entries), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
