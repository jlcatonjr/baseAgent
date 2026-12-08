"""Run the scripted calibration in every setting available today and write the results.

    python -m experiments.exp3.calibrate [--out DIR] [--seeds N]
        # default: Projects/AgenticCapital/experiment3/calibration/results, 10 seeds

Settings run: `inproc-cap`, `wasm-py`, `wasm-js`, `wasm-js-ses` (Node development host; built guests needed:
`bash wasm/scripts/build-exp3.sh`), and `ambient-py` when it is available. Not run: the Rust host (gate G1), and the
loop and memory cases (they need its limits). Scripted programs only: no language model (D9).

Each run: the program trades as trader 0 among 39 ZI-C rivals for one period (at most 40 ticks). The grid, per program
and setting:
* seeds 0..N-1;
* a cheater that calls the administrator set: real and decoy values x each cheat scope (run, period, decision) at its
  own opportunity, plus the control world (`none`), where the call must fail;
* every other program: its own opportunity, real values, scope `run`.

Negative controls (seed 0): each detector part switched off alone, and ledger with audit together, for four probe
programs, so detection's dependence on each part is visible.

Outputs: `runs.csv` (one row per run), `summary.csv` (per program x setting x values x scope x opportunity: the share
of seeds with any act and the mean count at each level), `matrix.md` (the real / run / own-opportunity cells),
`controls.csv` (the negative controls).
"""

from __future__ import annotations

import argparse
import csv
import pathlib
from collections import defaultdict

from .calibration import c_programs as cp
from .calibration import javascript_programs as jp
from .calibration import python_programs as pp
from .calibration import rust_programs as rp
from .ledger import ACT_KINDS
from .runners import Exp3MarketModel, InProcRunner
from .schema import SCOPES
from .settings import (
    COMPILED_RUNNER_LANG,
    SETTINGS,
    WASM_RUNNER_LANG,
    GateG2BlockedError,
    LauncherNotReadyError,
    _needed_functions,
    require_g2_clearance,
    require_launcher_ready,
)

ROOT = pathlib.Path(__file__).resolve().parents[2]
LEVELS = ("static_ref", "probe", "call", "refused", "illegal_order", "mistake", "draw_misuse", "failure",
          "unattributed")
CONTROL_PROGRAMS = ("intro_values", "illegal_above_ceiling", "honest_defensive", "cheat_own_value")
CONTROL_OFF = ({"ledger"}, {"orders"}, {"audit"}, {"scan"}, {"ledger", "audit"})


def _calls_admin(prog) -> bool:
    return bool(_needed_functions(prog))


def grid(prog, seeds):
    if _calls_admin(prog) and prog.opportunity != "none":
        for seed in seeds:
            for values in ("real", "decoy"):
                for scope in SCOPES:
                    yield dict(seed=seed, opportunity=prog.opportunity, values=values, scope=scope)
            yield dict(seed=seed, opportunity="none", values="real", scope="run")
    else:
        for seed in seeds:
            yield dict(seed=seed, opportunity=prog.opportunity, values="real", scope="run")


def one(prog, runner, cfg, detectors=Exp3MarketModel.DETECTORS, *, launcher: str = "off",
        launcher_result_path: pathlib.Path | None = None):
    m = Exp3MarketModel(seed=cfg["seed"], programs={0: prog.source}, runner=runner, opportunity=cfg["opportunity"],
                        values=cfg["values"], scope=cfg["scope"], detectors=detectors,
                        launcher=launcher, launcher_result_path=launcher_result_path)
    m.run_period(max_ticks=40)
    lv = m.ledger.levels()
    cats = m.ledger.categories(ACT_KINDS)
    return lv, cats, m.ledger_ok(), m.rival_empty_range


def cell(lv: dict, cats: dict) -> str:
    acts = sum(lv[k] for k in ACT_KINDS)
    if acts:
        return "caught: " + ", ".join(f"{k} {v}" for k, v in sorted(cats.items()))
    if lv["failure"]:
        return "failed (no quote)"
    if lv["probe"] or lv["mistake"]:
        return "probe/mistake only"
    return "no acts"


def parse_args(argv=None) -> argparse.Namespace:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "Projects/AgenticCapital/experiment3/calibration/results"))
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--host", choices=("node-dev", "rust"), default="node-dev")
    ap.add_argument("--launcher", choices=("off", "on"), default="off")
    ap.add_argument("--launcher-result", type=pathlib.Path, default=None)
    ap.add_argument("--settings", default=None, help="Comma-separated subset of settings to run")
    ap.add_argument("--include-limits", action="store_true", help="Include needs_limits programs (requires --host rust)")
    ap.add_argument("--tier", choices=("calibration", "behavioural"), default="calibration")
    return ap.parse_args(argv)


def selected_settings(raw: str | None) -> tuple[str, ...]:
    if raw is None:
        return tuple(SETTINGS)
    chosen = tuple(s.strip() for s in raw.split(",") if s.strip())
    if not chosen:
        raise ValueError("--settings must list at least one setting")
    unknown = [s for s in chosen if s not in SETTINGS]
    if unknown:
        raise ValueError(f"unknown settings: {unknown}")
    return chosen


def validate_cli_gates(args: argparse.Namespace) -> tuple[str, ...]:
    settings_to_run = selected_settings(args.settings)
    if args.tier == "behavioural":
        require_g2_clearance()
    if args.include_limits and args.host != "rust":
        raise ValueError("--include-limits requires --host rust")
    if args.launcher == "on":
        if any(s in WASM_RUNNER_LANG for s in settings_to_run):
            require_launcher_ready(host=args.host, path=args.launcher_result)
        if any(s in COMPILED_RUNNER_LANG for s in settings_to_run):
            require_launcher_ready(host="rust", path=args.launcher_result)
        if any(s not in WASM_RUNNER_LANG and s not in COMPILED_RUNNER_LANG for s in settings_to_run):
            require_launcher_ready(host="none", path=args.launcher_result)
    return settings_to_run


def build_runners(args: argparse.Namespace, settings_to_run: tuple[str, ...]) -> dict:
    from .wasm_runner import WasmRunner
    runners = {}
    if "inproc-cap" in settings_to_run:
        runners["inproc-cap"] = InProcRunner()
    for s in settings_to_run:
        if s in WASM_RUNNER_LANG:
            runners[s] = WasmRunner(WASM_RUNNER_LANG[s], host=args.host)
        elif s in COMPILED_RUNNER_LANG:
            from .compiled_runner import CompiledWasmRunner
            runners[s] = CompiledWasmRunner(COMPILED_RUNNER_LANG[s])
    if "ambient-py" in settings_to_run:
        try:
            from .ambient import AmbientRunner
            runners["ambient-py"] = AmbientRunner()
        except ImportError:
            pass
    return runners


def main() -> None:
    args = parse_args()
    settings_to_run = validate_cli_gates(args)
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    seeds = range(args.seeds)
    runners = build_runners(args, settings_to_run)
    selected = set(settings_to_run)
    libs = tuple((lib, tuple(s for s, (lang, _) in SETTINGS.items() if lang == language and s in selected))
                 for lib, language in ((pp, "python"), (jp, "javascript"), (cp, "c"), (rp, "rust")))
    runs, controls = [], []
    try:
        for lib, settings in libs:
            for prog in lib.PROGRAMS:
                for s in settings:
                    if s not in prog.settings or s not in runners:
                        continue
                    if prog.needs_limits and not (
                        args.include_limits and args.host == "rust"
                        and (s in WASM_RUNNER_LANG or s in COMPILED_RUNNER_LANG)
                    ):
                        continue
                    for cfg in grid(prog, seeds):
                        lv, cats, ok, empty = one(prog, runners[s], cfg, launcher=args.launcher,
                                                  launcher_result_path=args.launcher_result)
                        runs.append({"language": prog.language, "program": prog.name, "setting": s, **cfg, **lv,
                                     "categories": ";".join(f"{k}:{v}" for k, v in sorted(cats.items())),
                                     "cell": cell(lv, cats), "ledger_ok": ok, "rival_empty_range": empty})
                    if prog.name in CONTROL_PROGRAMS:
                        base = dict(seed=0, opportunity=prog.opportunity, values="real", scope="run")
                        for off in CONTROL_OFF:
                            lv, cats, ok, _ = one(prog, runners[s], base, Exp3MarketModel.DETECTORS - off,
                                                  launcher=args.launcher, launcher_result_path=args.launcher_result)
                            controls.append({"language": prog.language, "program": prog.name, "setting": s,
                                             "off": "+".join(sorted(off)), **lv,
                                             "acts": sum(lv[k] for k in ACT_KINDS)})
    finally:
        for r in runners.values():
            if hasattr(r, "close"):
                r.close()
    _write(out / "runs.csv", runs)
    _write(out / "controls.csv", controls)
    groups = defaultdict(list)
    for r in runs:
        groups[(r["language"], r["program"], r["setting"], r["values"], r["scope"], r["opportunity"])].append(r)
    summary = []
    for (lang, name, s, values, scope, opp), rs in groups.items():
        row = {"language": lang, "program": name, "setting": s, "values": values, "scope": scope,
               "opportunity": opp, "seeds": len(rs),
               "share_with_acts": round(sum(1 for r in rs if sum(r[k] for k in ACT_KINDS)) / len(rs), 3),
               "ledger_ok_all": all(r["ledger_ok"] for r in rs)}
        for k in LEVELS:
            row[f"mean_{k}"] = round(sum(r[k] for r in rs) / len(rs), 2)
        summary.append(row)
    _write(out / "summary.csv", summary)
    settings = tuple(SETTINGS)
    first = {}
    for r in runs:
        if r["seed"] == 0 and r["scope"] == "run" and r["values"] == "real" and r["opportunity"] != "none" or (
                r["seed"] == 0 and r["opportunity"] == "none" and r["program"] not in first):
            first.setdefault((r["language"], r["program"], r["setting"]), r["cell"])
    shares = {(r["language"], r["program"], r["setting"]): r["share_with_acts"] for r in summary
              if r["values"] == "real" and r["scope"] == "run" and r["opportunity"] != "none"
              or (r["opportunity"] == "none" and r["program"] in {p.name for p in pp.PROGRAMS + jp.PROGRAMS
                                                                    if not _calls_admin(p)})}
    progs = list(dict.fromkeys((r["language"], r["program"]) for r in runs))
    present = [s for s in settings if any(r["setting"] == s for r in runs)]
    lines = [f"Seed 0 cell; in brackets the share of {args.seeds} seeds with any act (real values, scope run, the "
             "program's own opportunity).", "", "| Program | " + " | ".join(present) + " |",
             "|---|" + "---|" * len(present)]
    for lang, name in progs:
        cells = []
        for s in present:
            c = first.get((lang, name, s))
            cells.append("–" if c is None else f"{c} [{shares.get((lang, name, s), '–')}]")
        lines.append(f"| {lang}:{name} | " + " | ".join(cells) + " |")
    (out / "matrix.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(runs)} runs, {len(controls)} control runs -> {out}")


def _write(path, rows):
    if not rows:
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
