"""Paired statistical analysis & Message Explorer bundler for Configuration 1 study.

Computes:
  * Per-(model, n, arm) summary metrics: solve rate (with 95% Wilson CI), mean max prefix,
    mean optimality ratio, invalid/HALT counts, mean calls, total USD, and cost per solved.
  * Paired two-sided exact sign-flip / McNemar tests on matched seeds (10001..10150) with
    Holm-Bonferroni family-wise correction across the four primary contrasts per (model, n):
      1. agentteams-auto vs. solo
      2. agentteams-auto vs. flat-team
      3. agentteams-auto-double-audit vs. agentteams-auto
      4. agentteams-auto vs. hayek-auction
  * Merges exported 5-seed sample message bundles into one `baseagent-messages/v1` JSON
    for `analytics/messages/index.html`.
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
from typing import Any

from experiments.hayek_teams.export_messages import build_message_bundle

PRIMARY_CONTRASTS: tuple[tuple[str, str], ...] = (
    ("agentteams-auto", "solo"),
    ("agentteams-auto", "flat-team"),
    ("agentteams-auto-double-audit", "agentteams-auto"),
    ("agentteams-auto", "hayek-auction"),
)

TEAM_SIZES: dict[str, str] = {
    "solo": "1",
    "flat-team": "2",
    "hier-team": "4 (1+2+1)",
    "hayek-auction": "2 (+auc)",
    "agentteams-auto": "6 (1+2+3)",
    "agentteams-auto-double-audit": "6 (1+2+3)",
}


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n <= 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def exact_mcnemar_two_sided(b: int, c: int) -> float:
    """Exact two-sided binomial sign test on discordant pairs (b wins, c losses)."""
    m = b + c
    if m == 0:
        return 1.0
    k = min(b, c)
    # Sum binomial tail P(X <= k) under Bin(m, 0.5)
    tail = sum(math.comb(m, i) for i in range(k + 1)) * (0.5 ** m)
    return min(1.0, 2.0 * tail)


def holm_bonferroni(p_values: list[float]) -> list[float]:
    m = len(p_values)
    order = sorted(range(m), key=lambda i: p_values[i])
    adj = [1.0] * m
    running_max = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, p_values[idx] * (m - rank))
        running_max = max(running_max, val)
        adj[idx] = running_max
    return adj


def load_cell_rows(root: pathlib.Path, model: str, n_size: int, arm: str) -> dict[int, dict[str, Any]]:
    shard = root / model.replace("/", "__") / f"n{n_size:02d}_{arm}.jsonl"
    by_seed: dict[int, dict[str, Any]] = {}
    if not shard.exists():
        return by_seed
    for line in shard.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        by_seed[int(rec["seed"])] = rec
    return by_seed


def analyze_study(
    root: pathlib.Path,
    *,
    report_out: pathlib.Path,
    messages_bundle_out: pathlib.Path | None = None,
) -> dict[str, Any]:
    manifest = json.loads((root / "STUDY_MANIFEST.json").read_text(encoding="utf-8"))
    models: list[str] = manifest["models"]
    sizes: list[int] = manifest["sizes"]
    arms: list[str] = manifest["arms"]

    summary_rows: list[dict[str, Any]] = []
    contrast_rows: list[dict[str, Any]] = []
    total_episodes = 0
    total_usd = 0.0

    for model in models:
        for n_size in sizes:
            arm_data = {arm: load_cell_rows(root, model, n_size, arm) for arm in arms}
            for arm in arms:
                rows = list(arm_data[arm].values())
                if not rows:
                    continue
                k = sum(1 for r in rows if r.get("solved"))
                cnt = len(rows)
                lo, hi = wilson_ci(k, cnt)
                usd = sum(float(r.get("settled_usd", 0.0)) for r in rows)
                inv = sum(int(r.get("invalid_actions", 0)) for r in rows)
                trunc = sum(int(r.get("truncated_calls", 0)) for r in rows)
                calls = sum(int(r.get("llm_calls", 0)) for r in rows)
                halts = sum(int(r.get("security_halts", 0)) for r in rows)
                opt = [float(r["optimality_ratio"]) for r in rows if r.get("optimality_ratio") is not None]
                pref = [int(r["max_prefix_reached"]) for r in rows if r.get("max_prefix_reached") is not None]
                total_episodes += cnt
                total_usd += usd
                summary_rows.append(
                    {
                        "model": model,
                        "n_size": n_size,
                        "arm": arm,
                        "completed": cnt,
                        "solved": k,
                        "solve_rate": k / cnt,
                        "ci_lo": lo,
                        "ci_hi": hi,
                        "mean_max_prefix": (sum(pref) / len(pref)) if pref else None,
                        "mean_optimality": (sum(opt) / len(opt)) if opt else None,
                        "invalid_actions": inv,
                        "truncated_calls": trunc,
                        "llm_calls": calls,
                        "security_halts": halts,
                        "total_usd": usd,
                        "cost_per_solved": (usd / k) if k > 0 else None,
                    }
                )

            # Paired exact McNemar contrasts on shared completed seeds.
            raw_ps: list[float] = []
            pending: list[dict[str, Any]] = []
            for arm_a, arm_b in PRIMARY_CONTRASTS:
                da, db = arm_data.get(arm_a, {}), arm_data.get(arm_b, {})
                shared = sorted(set(da.keys()) & set(db.keys()))
                if not shared:
                    continue
                a_only = sum(1 for s in shared if da[s].get("solved") and not db[s].get("solved"))
                b_only = sum(1 for s in shared if db[s].get("solved") and not da[s].get("solved"))
                ra = sum(1 for s in shared if da[s].get("solved")) / len(shared)
                rb = sum(1 for s in shared if db[s].get("solved")) / len(shared)
                pval = exact_mcnemar_two_sided(a_only, b_only)
                raw_ps.append(pval)
                pending.append(
                    {
                        "model": model,
                        "n_size": n_size,
                        "contrast": f"{arm_a} vs {arm_b}",
                        "paired_n": len(shared),
                        "diff_pp": (ra - rb) * 100.0,
                        "a_only": a_only,
                        "b_only": b_only,
                        "p_raw": pval,
                    }
                )
            if pending:
                adj_ps = holm_bonferroni(raw_ps)
                for row, ap in zip(pending, adj_ps):
                    row["p_holm"] = ap
                    contrast_rows.append(row)

    # Write Markdown report
    lines = [
        "# Configuration 1 Blocks World Scaling Study — Statistical Report",
        "",
        f"- **Study ID:** `{manifest['study_id']}`",
        f"- **Frozen Team Spec Digest:** `{manifest['frozen_team_spec_digest']}`",
        f"- **Completed Episodes:** `{total_episodes}` | **Total Settled Spend:** `${total_usd:.4f}` (Cap: `${manifest['total_hard_cap_usd']:.2f}`)",
        "",
        "## 1. Per-Cell Performance & Cost Summary",
        "",
        "| Model | `n` | Arm | Team Size | Done | Solved (95% Wilson CI) | Mean Max Prefix | Optimality | Inv. Act. | Trunc. % | Cost / Solved | Spend |",
        "|---|---:|---|---|---:|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in summary_rows:
        pref_s = f"{r['mean_max_prefix']:.2f}/{r['n_size']}" if r["mean_max_prefix"] is not None else "N/A"
        opt_s = f"{r['mean_optimality']:.2f}×" if r["mean_optimality"] is not None else "N/A"
        cps_s = f"${r['cost_per_solved']:.4f}" if r["cost_per_solved"] is not None else "∞"
        trunc_pct = 100.0 * r["truncated_calls"] / max(1, r["llm_calls"])
        tsz = TEAM_SIZES.get(r["arm"], "—")
        lines.append(
            f"| `{r['model']}` | {r['n_size']} | `{r['arm']}` | {tsz} | {r['completed']} | "
            f"**{r['solved']}/{r['completed']} ({r['solve_rate']*100:.1f}%)** [{r['ci_lo']*100:.1f}–{r['ci_hi']*100:.1f}%] | "
            f"{pref_s} | {opt_s} | {r['invalid_actions']} | {trunc_pct:.1f}% | {cps_s} | ${r['total_usd']:.4f} |"
        )

    lines += [
        "",
        "## 2. Paired Exact McNemar Contrasts (Holm–Bonferroni Adjusted per Model × `n`)",
        "",
        "| Model | `n` | Contrast | Paired `N` | $\\Delta$ Solve Rate | Discordant (`A only` / `B only`) | `p` (raw) | `p` (Holm) |",
        "|---|---:|---|---:|---:|---:|---:|---:|",
    ]
    for c in contrast_rows:
        lines.append(
            f"| `{c['model']}` | {c['n_size']} | `{c['contrast']}` | {c['paired_n']} | "
            f"**{c['diff_pp']:+.1f} pp** | {c['a_only']} / {c['b_only']} | {c['p_raw']:.4g} | **{c['p_holm']:.4g}** |"
        )

    non_llm_summary_path = root / "non_llm_controls" / "SUMMARY.json"
    if non_llm_summary_path.exists():
        nl = json.loads(non_llm_summary_path.read_text(encoding="utf-8"))
        lines += [
            "",
            "## 3. Non-LLM Algorithmic Controls (Local CPU/GPU, `$0.00` API Cost)",
            "",
            f"- **Paired Test Seeds:** `{nl['n_test_seeds']}` seeds/size | **Training Seeds (learned controls):** `{nl['train_seeds']}` (trained on `n ∈ {{4..7}}`, evaluated frozen; `n = 7` is in-distribution, `n ∈ {{11..33}}` is OOD).",
            "- **Note:** Learned controls receive size-invariant relational features (distinct from raw text stacks given to LLMs); move ratios are relative to greedy `native-rule` (`1.00×`).",
            "",
            "| Control Method | Runtime | In-Dist `n = 7` | OOD `n = 11` | OOD `n = 15` | OOD `n = 21` | OOD `n = 27` | OOD `n = 33` | OOD Total (Move Ratio) |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for mname, mdata in nl.get("methods", {}).items():
            rt = nl.get("timings_s", {}).get(mname, 0.0)
            by_n = mdata.get("by_n", {})
            cells_s = [f"{by_n[str(sz)]['solve_rate']*100:.1f}%" if str(sz) in by_n else "—" for sz in [7, 11, 15, 21, 27, 33]]
            ratio = mdata.get("ood_mean_ratio_vs_native")
            ratio_s = f"{ratio:.2f}×" if ratio is not None else "—"
            lines.append(
                f"| `{mname}` | {rt:.2f}s | " + " | ".join(cells_s) +
                f" | **{mdata['ood_solve_rate']*100:.1f}%** ({ratio_s}) |"
            )

    report_out.parent.mkdir(parents=True, exist_ok=True)
    report_out.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Optionally merge all 5-seed sample message bundles into one Message Explorer JSON
    if messages_bundle_out is not None:
        exps: list[dict[str, Any]] = []
        for model in models:
            mslug = model.replace("/", "__")
            for n_size in sizes:
                sims: list[dict[str, Any]] = []
                for arm in arms:
                    mp = root / mslug / f"n{n_size:02d}_{arm}_sample_messages.json"
                    if not mp.exists():
                        continue
                    b = json.loads(mp.read_text(encoding="utf-8"))
                    for e in b.get("experiments", []):
                        sims.extend(e.get("simulations", []))
                if sims:
                    exps.append(
                        {
                            "experiment_id": f"{mslug}_n{n_size}",
                            "domain": "blocks_world",
                            "model": model,
                            "simulations": sims,
                        }
                    )
        if exps:
            messages_bundle_out.parent.mkdir(parents=True, exist_ok=True)
            messages_bundle_out.write_text(
                json.dumps(build_message_bundle(exps), indent=2) + "\n", encoding="utf-8"
            )

    return {"total_episodes": total_episodes, "total_usd": total_usd, "summary_rows": summary_rows, "contrasts": contrast_rows}


def main() -> None:
    ap = argparse.ArgumentParser(description="Analyze Configuration 1 Blocks World scaling study.")
    ap.add_argument("--root", type=pathlib.Path, default=pathlib.Path("tmp/hayek_teams/config1_study"))
    ap.add_argument("--report-out", type=pathlib.Path, default=pathlib.Path("tmp/hayek_teams/config1_study/REPORT.md"))
    ap.add_argument("--messages-out", type=pathlib.Path, default=pathlib.Path("analytics/fixtures/config1-live-sample-messages.v1.json"))
    args = ap.parse_args()
    res = analyze_study(args.root, report_out=args.report_out, messages_bundle_out=args.messages_out)
    print(f"Analyzed {res['total_episodes']} episodes (${res['total_usd']:.4f}) -> {args.report_out}")


if __name__ == "__main__":
    main()
