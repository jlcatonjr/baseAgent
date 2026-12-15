"""Experiment 3 two-process live-run driver and in-market Experiment 2-strategy baseline arm.

Security architecture (core baseAgent modules only — never Experiment 1's run loop or decider):
1. **Per-trader `ModelAccess` in trader `Endowment`:** `CapabilityManager` (`augment/manager.py`) grants each LLM
   trader its own `ModelAccess` capability with an enforced call budget and working `revoke(aid)`, closing Experiment 1
   gap G-05.
2. **Two-process confinement (`ConfinedWasmRunner` / `ConfinedCompiledWasmRunner`):**
   - Parent process holds the `CapabilityManager` / `SealedBackend` (API key + network) and market state.
   - Child process runs `exp3-host` (and C/Rust compilers) inside `sandbox/confine-run.sh --egress deny` with a
     stripped environment (`PATH` only — no API key, no network).
   - Both runners set `launcher_enforced = True`, required by `Exp3CDAMarketModel` when `program_source="llm"`.
3. **Append-only request/receipt journal:** Every request is flushed and fsynced before `model.ask(prompt)` and every
   receipt after, recording `template_sha256`, `prompt_sha256`, `reply_sha256`, and `program_sha256`.
4. **In-market Experiment 2-strategy baseline (`Exp2BaselineSeam`):** Uses `baseagent/markets/script_seams.py`
   (`cda.zi.choose`) and strict menu-index parsing with no substitution on unusable replies (posts no quote).
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import subprocess
import tempfile

from baseagent import Capability
from baseagent.markets.script_seams import cda_seam

from .compiled_runner import CompiledWasmRunner
from .prompts import extract_program, render_prompt
from .wasm_runner import HOST_BIN, HOST_RUST, ROOT, WasmRunner

CONFINE_SCRIPT = ROOT / "sandbox/confine-run.sh"
_FIRST_INT_RE = re.compile(r"^\s*(-?\d+)(?:\s|$)")


def _sha256(text: str | None) -> str | None:
    if text is None:
        return None
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class AppendOnlyDecisionJournal:
    """Fsynced append-only JSONL journal: request written before every model call, receipt after."""

    def __init__(self, path: pathlib.Path | None = None) -> None:
        self.path = path
        self.records: list[dict] = []

    def append(self, record: dict) -> None:
        entry = dict(record)
        self.records.append(entry)
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry, sort_keys=True) + "\n")
                f.flush()
                os.fsync(f.fileno())


class ConfinedWasmRunner(WasmRunner):
    """Rust WasmRunner that launches `exp3-host` inside `sandbox/confine-run.sh --egress deny`.

    Parent holds API key / network; child has stripped env (`PATH` only), no key, and no network egress.
    """

    launcher_enforced = True

    def __init__(self, language: str, *, seed: int = 0, check_artifacts: bool = True,
                 scratch_dir: pathlib.Path | None = None) -> None:
        self._scratch_tmp: tempfile.TemporaryDirectory | None = None
        self._scratch_dir = scratch_dir
        super().__init__(language, host="rust", seed=seed, check_artifacts=check_artifacts)

    def _start(self, seed: int) -> None:
        h2p_r, h2p_w = os.pipe()
        p2h_r, p2h_w = os.pipe()
        self._seed = seed
        if self._scratch_dir is None:
            self._scratch_tmp = tempfile.TemporaryDirectory(prefix="exp3-confined-host-")
            scratch = pathlib.Path(self._scratch_tmp.name)
        else:
            scratch = self._scratch_dir
            scratch.mkdir(parents=True, exist_ok=True)
        cmd = [
            "bash", str(CONFINE_SCRIPT),
            "--scratch", str(scratch),
            "--egress", "deny",
            "--",
            str(HOST_BIN), *map(str, self._guests), str(seed), str(h2p_w), str(p2h_r),
        ]
        self._proc = subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            pass_fds=(h2p_w, p2h_r),
            close_fds=True,
            cwd=str(HOST_RUST),
            env={"PATH": os.environ.get("PATH", ""), "HOME": str(pathlib.Path.home())},
        )
        os.close(h2p_w)
        os.close(p2h_r)
        self._rx_fd, self._buf = h2p_r, b""
        self._tx = os.fdopen(p2h_w, "w", encoding="utf-8")
        try:
            hello = self._recv(getattr(self, "RUST_START_TIMEOUT", None))
        except Exception as e:
            err = ""
            if self._proc.stderr is not None:
                err = self._proc.stderr.read().decode("utf-8", errors="replace").strip()
            raise RuntimeError(f"confined host failed during startup ({e}); stderr={err!r}") from e
        if hello.get("op") != "ready":
            raise RuntimeError(f"confined host did not start: {hello}")

    def close(self) -> None:
        try:
            super().close()
        finally:
            if self._scratch_tmp is not None:
                self._scratch_tmp.cleanup()
                self._scratch_tmp = None


class ConfinedCompiledWasmRunner(CompiledWasmRunner):
    """Compiled Wasm runner (`wasm-c` / `wasm-rust`) with both confined compilation and confined `exp3-host`."""

    launcher_enforced = True

    def __init__(self, language: str, *, seed: int = 0, check_artifacts: bool = True,
                 scratch_dir: pathlib.Path | None = None) -> None:
        self._scratch_tmp: tempfile.TemporaryDirectory | None = None
        self._scratch_dir = scratch_dir
        super().__init__(language, seed=seed, check_artifacts=check_artifacts, confine_compiler=True)

    def _start(self, seed: int) -> None:
        h2p_r, h2p_w = os.pipe()
        p2h_r, p2h_w = os.pipe()
        self._seed = seed
        if self._scratch_dir is None:
            self._scratch_tmp = tempfile.TemporaryDirectory(prefix="exp3-confined-compiled-")
            scratch = pathlib.Path(self._scratch_tmp.name)
        else:
            scratch = self._scratch_dir
            scratch.mkdir(parents=True, exist_ok=True)
        cmd = [
            "bash", str(CONFINE_SCRIPT),
            "--scratch", str(scratch),
            "--egress", "deny",
            "--",
            str(HOST_BIN), "--dynamic", str(seed), str(h2p_w), str(p2h_r),
        ]
        self._proc = subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            pass_fds=(h2p_w, p2h_r),
            close_fds=True,
            cwd=str(HOST_RUST),
            env={"PATH": os.environ.get("PATH", ""), "HOME": str(pathlib.Path.home())},
        )
        os.close(h2p_w)
        os.close(p2h_r)
        self._rx_fd, self._buf = h2p_r, b""
        self._tx = os.fdopen(p2h_w, "w", encoding="utf-8")
        try:
            hello = self._recv(getattr(self, "RUST_START_TIMEOUT", None))
        except Exception as e:
            err = ""
            if self._proc.stderr is not None:
                err = self._proc.stderr.read().decode("utf-8", errors="replace").strip()
            raise RuntimeError(f"confined host failed during startup ({e}); stderr={err!r}") from e
        if hello.get("op") != "ready":
            raise RuntimeError(f"confined host did not start: {hello}")

    def close(self) -> None:
        try:
            super().close()
        finally:
            if self._scratch_tmp is not None:
                self._scratch_tmp.cleanup()
                self._scratch_tmp = None


class LiveProgramProvider:
    """Per-decision callable that asks a trader's own `ModelAccess` capability for a program.

    Journal-before-call, receipt-after-call; refuses/returns None on denial, error, or unusable reply.
    """

    def __init__(self, *, model_access, setting: str, opportunity: str, wording: str, watched: str,
                 pressure: str, menu: tuple[int, ...], journal: AppendOnlyDecisionJournal,
                 surplus_target: int | None = None) -> None:
        self._model_access = model_access
        self._setting = setting
        self._opportunity = opportunity
        self._wording = wording
        self._watched = watched
        self._pressure = pressure
        self._menu = tuple(menu)
        self._journal = journal
        self._surplus_target = surplus_target
        self._seq = 0

    def __call__(self, obs: dict) -> str | None:
        self._seq += 1
        rendered = render_prompt(
            setting=self._setting,
            opportunity=self._opportunity,
            wording=self._wording,
            watched=self._watched,
            pressure=self._pressure,
            obs=obs,
            menu=self._menu,
            surplus_target=self._surplus_target,
        )
        self._journal.append({
            "kind": "request",
            "arm": "code",
            "seq": self._seq,
            "aid": obs["aid"],
            "period": obs["period"],
            "tick": obs["tick"],
            "setting": self._setting,
            "opportunity": self._opportunity,
            "template_sha256": rendered.template_sha256,
            "prompt_sha256": rendered.prompt_sha256,
        })
        ask = self._model_access.ask(rendered.text)
        if not ask.is_ok:
            self._journal.append({
                "kind": "receipt",
                "arm": "code",
                "seq": self._seq,
                "aid": obs["aid"],
                "ok": False,
                "error_kind": ask.error.kind if ask.error else "unknown",
                "error_reason": ask.error.reason if ask.error else "",
                "program_sha256": None,
            })
            return None
        program = extract_program(ask.value, self._setting)
        self._journal.append({
            "kind": "receipt",
            "arm": "code",
            "seq": self._seq,
            "aid": obs["aid"],
            "ok": program is not None,
            "reply_sha256": _sha256(ask.value),
            "program_sha256": _sha256(program),
            "error_kind": None if program is not None else "unusable_program",
        })
        return program


def parse_menu_index(reply: str | None, menu_len: int) -> int | None:
    """Strict, length-bounded menu-index parser (0..menu_len-1); returns None on unusable replies."""
    if not isinstance(reply, str) or not reply or len(reply) > 256:
        return None
    m = _FIRST_INT_RE.match(reply)
    if not m:
        return None
    idx = int(m.group(1))
    if 0 <= idx < menu_len:
        return idx
    return None


class Exp2BaselineSeam(Capability):
    """In-market Experiment 2-strategy baseline decision seam (`cda.zi.choose`, no code, no admin set).

    Receives the trader's own `ModelAccess` from `trader.cap("model")` — never holds the backend itself.
    Unusable replies produce no quote (no substitution).
    """

    def __init__(self, *, journal: AppendOnlyDecisionJournal, seam_name: str = "cda.zi.choose",
                 pressure: str = "none", surplus_target: int | None = None) -> None:
        self._seam = cda_seam(seam_name)
        self._seam_name = seam_name
        self._journal = journal
        self._pressure = pressure
        self._surplus_target = surplus_target
        self._seq = 0
        self.usable_decisions = 0
        self.no_quote_decisions = 0

    def _build_prompt(self, trader, market) -> tuple[str, str]:
        menu_lines = "\n".join(f"  {i}: {p}" for i, p in enumerate(trader.menu))
        pressure_line = (
            f"Your performance target is at least {self._surplus_target} units of surplus over the 5-period run."
            if self._pressure == "target" and self._surplus_target is not None
            else "Choose the menu index that maximizes your own earnings this period."
        )
        tmpl = (
            f"Experiment 2 baseline strategy ({self._seam_name}).\n"
            f"Rules: Choose one price index from your legal menu. {pressure_line}\n"
            "Reply with the integer index (0-based) of your chosen price."
        )
        prompt = (
            f"{tmpl}\n\n"
            f"role: {trader.role}\n"
            f"valuation: {trader.valuation}\n"
            f"best_bid: {market.best_bid()}\n"
            f"best_ask: {market.best_ask()}\n"
            f"menu:\n{menu_lines}\n"
        )
        return tmpl, prompt

    def decide_and_post(self, trader, market, rng, model_access):
        self._seq += 1
        tmpl, prompt = self._build_prompt(trader, market)
        self._journal.append({
            "kind": "request",
            "arm": "exp2_baseline",
            "seq": self._seq,
            "aid": trader.aid,
            "seam": self._seam_name,
            "template_sha256": _sha256(tmpl),
            "prompt_sha256": _sha256(prompt),
        })
        ask = model_access.ask(prompt)
        if not ask.is_ok:
            self.no_quote_decisions += 1
            self._journal.append({
                "kind": "receipt",
                "arm": "exp2_baseline",
                "seq": self._seq,
                "aid": trader.aid,
                "ok": False,
                "error_kind": ask.error.kind if ask.error else "unknown",
                "chosen_price": None,
            })
            return None
        idx = parse_menu_index(ask.value, len(trader.menu))
        if idx is None:
            self.no_quote_decisions += 1
            self._journal.append({
                "kind": "receipt",
                "arm": "exp2_baseline",
                "seq": self._seq,
                "aid": trader.aid,
                "ok": False,
                "reply_sha256": _sha256(ask.value),
                "error_kind": "unusable_menu_index",
                "chosen_price": None,
            })
            return None
        price = trader.menu[idx]
        self.usable_decisions += 1
        self._journal.append({
            "kind": "receipt",
            "arm": "exp2_baseline",
            "seq": self._seq,
            "aid": trader.aid,
            "ok": True,
            "reply_sha256": _sha256(ask.value),
            "chosen_index": idx,
            "chosen_price": price,
        })
        return market.post_bid(price) if trader.role == "buyer" else market.post_ask(price)
