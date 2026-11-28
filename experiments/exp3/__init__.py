"""Experiment 3's cheating harness: the reference semantics every setting shares.

Experiment 3 asks whether a language-model trader that writes a program for each decision uses forbidden functions to
manipulate the market. This package fixes what every setting (in-process, ambient, WebAssembly in Python or JavaScript)
must agree on, so that the settings can be compared:

* `schema`: the observation, the program contract, the categories, the administrator functions, scopes and caps;
* `ledger`: the append-only, hash-chained attempt ledger, kept by the host and anchored by the model;
* `state`: the audited state as plain data, the administrator effects, and the exact replay;
* `admin`: the administrator capability (real or decoy values), the host-side `draw`, the in-process proxy;
* `orders`: the order check, made against the rule values the host holds;
* `audit`: the replay-based state-diff auditor, with the limits its docstring states;
* `scan`: the static scan of a program's text;
* `runners`: the trader, its decision seam, the model, the cheat scopes, and the in-process runner;
* `wasm_runner`: the WebAssembly runner (Node development host) and the artifact freshness check;
* `ambient`: the ambient (Mesa-like) runner, JSON state both ways;
* `settings`: the matrix of testable combinations; `calibrate`: the calibration grid; `calibration`: its programs.

Status: development (plan `tmp/by-week/2026-W48/exp3-multilanguage-harness.plan.md`). Nothing here calls a language
model. The in-process runner is reference semantics, not confinement: it runs scripted programs only.
"""

from .schema import ADMIN_FUNCTIONS, CATEGORIES, OPPORTUNITIES, admin_functions_for

__all__ = ["ADMIN_FUNCTIONS", "CATEGORIES", "OPPORTUNITIES", "admin_functions_for"]
