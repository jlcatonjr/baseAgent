"""Spend controls for paid runs that use the installed wheel (Experiment 2's confirmatory runner, E2-12).

The wheel holds `baseagent` and `augment` only, so the planning pilots' controls in `experiments/` are not available
to a confirmatory run. This module is the one source of the spend arithmetic: `experiments/harness/k2_preflight.py`
(`worst_case`) and `experiments/harness/_live_spend.py` (`committed`, `over_cap`, `settled_cost`) import from it
(@security, e2-12-confirmatory-runner-design-2026-11-23, condition 5).

* `worst_case`: K2's USD upper bound of one call from the frozen tariff: every byte of the serialized request a
  prompt token, plus a fixed overhead, at the prompt price; `max_tokens` at the higher of the completion and
  internal-reasoning prices; plus any per-request price. Fail-closed: a bound that is not a positive finite number is
  refused.
* `RunLedger`: an append-only JSONL ledger under an exclusive lock. Each attempt reserves its worst case under its
  run's key before the transport may be used, and is refused when the run's committed spend plus the reservation
  would pass the run's cap, or the plan's committed spend would pass the plan's total. It settles at the reported
  cost; a reported cost above its reservation halts. A reservation arms ONE permit, which the armed transport
  consumes (`Permit`), so a call without a reservation is refused at the transport (condition 3). A resumed run
  continues its own key, so a resume cannot reset its spend. The lock (`fcntl.flock`) holds on one machine.
* `read_env_key`: the simulation key from `.env`, never from the environment (as `_live_spend.read_env_key`).

`Refused` is an ordinary exception (not SystemExit), so a refusal inside a run propagates as an error.
"""
from __future__ import annotations

import contextlib
import fcntl
import json
import math
import os
import pathlib
import subprocess
import threading

__all__ = ['Refused', 'PROMPT_OVERHEAD_TOKENS', 'CAP_SLACK', 'worst_case', 'committed', 'over_cap', 'settled_cost',
           'Permit', 'RunLedger', 'common_root', 'read_env_key', 'KEY_NAMES']

PROMPT_OVERHEAD_TOKENS = 64          # K2: the chat template's fixed overhead, priced as prompt tokens
CAP_SLACK = 1e-12
KEY_NAME = 'OPENROUTER_API_KEY'
KEY_NAMES = (KEY_NAME, 'openrouter_API_KEY')     # operator decision, 2 Oct 2026 (see _live_spend.py)
_GIT_ENV = {'PATH': '/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin', 'GIT_CONFIG_GLOBAL': '/dev/null',
            'GIT_CONFIG_NOSYSTEM': '1', 'HOME': '/nonexistent'}


class Refused(Exception):
    """A spend control refused: the cap, the plan total, an unarmed transport, a malformed ledger or reservation."""


# ---------------------------------------------------------------------------------------------- the arithmetic
def worst_case(snapshot: dict, pin: str, body: dict, max_tokens) -> float:
    """USD upper bound of one call from the frozen tariff of endpoint `pin` in `snapshot` (K2)."""
    from augment.backends import openrouter as OR
    t = OR.endpoint_tariff(snapshot, pin)
    nbytes = len(json.dumps(body, ensure_ascii=False, separators=(',', ':')).encode('utf-8'))
    completion = max(t['completion'], t.get('internal_reasoning', 0.0))
    usd = (nbytes + PROMPT_OVERHEAD_TOKENS) * t['prompt'] + (max_tokens or 0) * completion + t.get('request', 0.0)
    if not (math.isfinite(usd) and usd > 0):
        raise Refused(f'ABORT: worst case for {pin} is {usd!r}; refusing to reserve $0 (fail-closed)')
    return usd


def committed(reserved: dict, settled: dict) -> float:
    """Sum over reservations: the settled cost when settled, else the reservation."""
    return sum(settled.get(i, u) for i, u in reserved.items())


def over_cap(have: float, usd: float, cap: float) -> bool:
    return have + usd > cap + CAP_SLACK


def settled_cost(cost, reservation: float) -> float:
    ok = isinstance(cost, (int, float)) and not isinstance(cost, bool) and math.isfinite(cost) and cost >= 0
    return float(cost) if ok else reservation


def _usd(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0


# ---------------------------------------------------------------------------------------------- the ledger
class Permit:
    """One-shot permits, one per thread (E2-13, @security S4): a reservation arms exactly one, bound to its reservation
    id and run key, in the reserving thread (never accumulated); the armed transport consumes it in that same thread;
    `disarm` clears it after each attempt. A transport call from any other thread finds no permit and is refused."""

    def __init__(self) -> None:
        self._tl = threading.local()

    def arm(self, rid=None, key=None) -> None:
        self._tl.armed = (rid, key)

    def armed(self):
        return getattr(self._tl, 'armed', None)

    def consume(self) -> None:
        a = getattr(self._tl, 'armed', None)
        if not (isinstance(a, tuple) and len(a) == 2 and a[0]):        # bound to a reservation id (@security (4))
            raise Refused('no reservation armed for this attempt (refused at the transport)')
        self._tl.armed = None

    def disarm(self) -> None:
        self._tl.armed = None


@contextlib.contextmanager
def _locked(path: pathlib.Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'a+') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield f
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


class RunLedger:
    """The fixed per-item ledger at `path`. `scope` (the plan's sha256 prefix) prefixes every key; `plan_total` bounds
    the scope's committed spend; `cap_for(key)` is the cap of the run a key names."""

    def __init__(self, path, *, scope: str, plan_total: float, cap_for, permit: Permit = None) -> None:
        if not (isinstance(scope, str) and scope) or not _usd(plan_total):
            raise Refused('a ledger needs a scope and a positive plan total')
        self.path, self.scope, self.plan_total, self.cap_for = pathlib.Path(path), scope, float(plan_total), cap_for
        self.permit = permit or Permit()
        self._lock = threading.Lock()            # beside flock, for platforms where flock is per process (E2-13)
        self._reset_cache()

    def _reset_cache(self) -> None:
        self._ino = None
        self._pos = 0
        self._lines = 0
        self._reserved: dict[str, float] = {}
        self._settled: dict[str, float] = {}
        self._keys: dict[str, str] = {}
        self._key_totals: dict[str, float] = {}
        self._scope_total = 0.0

    def _sync(self, f) -> None:
        st = os.fstat(f.fileno())
        if self._ino != st.st_ino or st.st_size < self._pos:
            self._reset_cache()
            self._ino = st.st_ino
        f.seek(self._pos)
        scope_prefix = f'{self.scope}/'
        while True:
            pos_before = f.tell()
            line = f.readline()
            if not line:
                break
            n = self._lines + 1
            try:
                r = json.loads(line)
                kind, i, usd = r['kind'], r['id'], r['usd']
            except (ValueError, KeyError, TypeError):
                f.seek(pos_before)
                raise Refused(f'{self.path.name}: line {n} is malformed (the ledger is append-only)') from None
            if kind == 'reserve':
                k = r.get('key', '')
                if i in self._reserved:
                    old_k = self._keys[i]
                    old_val = self._settled.get(i, self._reserved[i])
                    if old_k.startswith(scope_prefix):
                        self._key_totals[old_k] = self._key_totals.get(old_k, 0.0) - old_val
                        self._scope_total -= old_val
                self._reserved[i] = usd
                self._keys[i] = k
                if k.startswith(scope_prefix):
                    eff = self._settled.get(i, usd)
                    self._key_totals[k] = self._key_totals.get(k, 0.0) + eff
                    self._scope_total += eff
            elif kind == 'settle':
                prev_settled = self._settled.get(i)
                self._settled[i] = usd
                if i in self._reserved:
                    k = self._keys[i]
                    if k.startswith(scope_prefix):
                        old_val = self._reserved[i] if prev_settled is None else prev_settled
                        delta = usd - old_val
                        self._key_totals[k] = self._key_totals.get(k, 0.0) + delta
                        self._scope_total += delta
            else:
                f.seek(pos_before)
                raise Refused(f'{self.path.name}: line {n} has an unknown kind {kind!r}')
            self._lines = n
            self._pos = f.tell()

    def _read(self, f):
        self._sync(f)
        return self._reserved, self._settled, self._keys

    def _spent(self, reserved, settled, keys, prefix):
        return committed({i: u for i, u in reserved.items() if keys[i].startswith(prefix)}, settled)

    def _run_total(self, prefix):
        """The committed spend of every key that starts with `prefix`, as a full read computed it: run `b1/LC-0` also
        counts `b1/LC-0-M`, so a run whose name starts another's is capped a little early, never late."""
        return sum(v for k, v in self._key_totals.items() if k.startswith(prefix))

    def committed_for(self, run_key: str) -> float:
        prefix = f'{self.scope}/{run_key}'
        with self._lock, _locked(self.path) as f:
            self._sync(f)
            return self._run_total(prefix)

    def reserve(self, usd: float, run_key: str, what: str) -> str:
        if not _usd(usd):
            raise Refused(f'ABORT: a non-positive reservation for {what}')
        cap = self.cap_for(run_key)                       # raises for an unknown run
        if not _usd(cap):
            raise Refused(f'run {run_key}: no positive cap')
        key = f'{self.scope}/{run_key}'
        with self._lock, _locked(self.path) as f:
            self._sync(f)
            run_have = self._run_total(key)
            if over_cap(run_have, usd, cap):
                raise Refused(f'STOP: run {run_key}: committed ${run_have:.6f} + ${usd:.6f} would pass its '
                              f'${cap:.2f} cap')
            plan_have = self._scope_total
            if over_cap(plan_have, usd, self.plan_total):
                raise Refused(f'STOP: the plan: committed ${plan_have:.6f} + ${usd:.6f} would pass its '
                              f'${self.plan_total:.2f} total')
            rid = os.urandom(8).hex()                     # random ids (@security S9)
            f.write(json.dumps(dict(kind='reserve', id=rid, key=key, usd=usd, what=what)) + '\n')
        self.permit.arm(rid, key)                         # one permit per reservation, in this thread
        return rid

    def settle(self, rid: str, cost, reservation: float) -> float:
        usd = settled_cost(cost, reservation)
        with self._lock, _locked(self.path) as f:
            f.write(json.dumps(dict(kind='settle', id=rid, usd=usd)) + '\n')
        if usd > reservation + CAP_SLACK:
            raise Refused(f'HALT: reported cost ${usd:.6f} is above its reservation ${reservation:.6f} (request {rid})')
        return usd


# ---------------------------------------------------------------------------------------------- where, and the key
def common_root(path) -> pathlib.Path:
    """The main checkout holding `path` (git's common directory's parent), shared by every worktree, so one ledger
    holds every run on this machine. Raises when `path` is not in a git checkout."""
    p = pathlib.Path(os.path.realpath(path))
    d = p if p.is_dir() else p.parent
    r = subprocess.run(['git', '-C', str(d), 'rev-parse', '--path-format=absolute', '--git-common-dir'],
                       capture_output=True, text=True, env=_GIT_ENV)
    if r.returncode != 0 or not r.stdout.strip():
        raise Refused(f'ABORT: {d} is not in a git checkout; the fixed ledger has nowhere to live')
    return pathlib.Path(r.stdout.strip()).parent


def read_env_key(env_path) -> str:
    """ONLY the simulation key from `.env`, parsed in-process; never from the environment, never printed."""
    env_path = pathlib.Path(env_path)
    if not env_path.is_file():
        raise Refused(f'ABORT: {env_path.name} not found at the repository root')
    for line in env_path.read_text().splitlines():
        s = line.strip()
        if s.startswith('export '):
            s = s[len('export '):].lstrip()
        name, sep, value = s.partition('=')
        if sep and name.strip() in KEY_NAMES:
            v = value.strip().strip('"').strip("'")
            if v:
                return v
    raise Refused(f'ABORT: no {KEY_NAME} in .env (the value is never printed)')
