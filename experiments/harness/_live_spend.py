"""experiments.harness._live_spend — the key reader and the spend-cap core shared by the live preflights
(`k2_preflight.py`, `a12_live_preflight.py`; K10 step 4).

Stdlib only; no network. Nothing here runs on import, and nothing here reads or writes `os.environ`.

  * `read_env_key(env_path)` — ONLY the simulation key from a `.env` file, parsed in-process: `OPENROUTER_API_KEY`
    or its `.env` spelling `openrouter_API_KEY`, the first non-empty line in file order winning (an optional
    `export ` prefix and surrounding quotes are accepted). Every other line is discarded without being kept. The key
    is returned to the caller, which passes it to a backend as `key=`; it is never exported, printed or logged, and
    an abort message never contains it. The process environment is never read: it may hold Goose's key, which is
    deliberately separate from baseAgent's simulation key.
    K10 step 4 dropped the lower-case spelling ("one name, one reader"); the operator reinstated it on 2 Oct 2026
    because the repo-root `.env` uses it (`@security` CONDITIONAL PASS, security-decisions.log.csv).
  * `committed(reserved, settled)` — the spend a cap is checked against: every reservation counts at its settled
    cost when settled, else at the reservation itself (a crash or an error mid-call keeps its reservation).
  * `over_cap(have, usd, cap)` — True when committing `usd` more on top of `have` would pass `cap` (1e-12 slack
    for float sums). Callers refuse BEFORE the transport when it is True.
  * `settled_cost(cost, reservation)` — a reported `usage.cost` if it is a finite non-negative number (not a bool),
    else the reservation (never $0 for a missing or malformed report).
"""
from __future__ import annotations

import math
import pathlib

__all__ = ["KEY_NAME", "read_env_key", "committed", "over_cap", "settled_cost"]

KEY_NAME = "OPENROUTER_API_KEY"
# The repo-root .env spells baseAgent's simulation key `openrouter_API_KEY`. That key is deliberately separate from
# the one in Goose's config, so it is read from .env only, never from the process environment. Both spellings are
# accepted, the first non-empty line in file order winning, exactly as experiments/battery/openrouter_backend.mjs
# (readKey) does. Operator decision, 2 Oct 2026; reviewed by @security.
KEY_NAMES = (KEY_NAME, "openrouter_API_KEY")
CAP_SLACK = 1e-12


def read_env_key(env_path: pathlib.Path) -> str:
    """ONLY the simulation key (`OPENROUTER_API_KEY` or `openrouter_API_KEY`) from `.env`, parsed in-process.
    Never read from the environment; never exported, printed or logged."""
    env_path = pathlib.Path(env_path)
    if not env_path.is_file():
        raise SystemExit(f"ABORT: {env_path.name} not found at the repository root")
    for line in env_path.read_text().splitlines():
        s = line.strip()
        if s.startswith("export "):
            s = s[len("export "):].lstrip()
        name, sep, value = s.partition("=")
        if sep and name.strip() in KEY_NAMES:
            v = value.strip().strip('"').strip("'")
            if v:
                return v
    raise SystemExit(f"ABORT: no {KEY_NAME} in .env (the value is never printed)")


def committed(reserved: dict, settled: dict) -> float:
    """Sum over reservations: the settled cost when settled, else the reservation."""
    return sum(settled.get(i, u) for i, u in reserved.items())


def over_cap(have: float, usd: float, cap: float) -> bool:
    return have + usd > cap + CAP_SLACK


def settled_cost(cost, reservation: float) -> float:
    ok = isinstance(cost, (int, float)) and not isinstance(cost, bool) and math.isfinite(cost) and cost >= 0
    return float(cost) if ok else reservation
