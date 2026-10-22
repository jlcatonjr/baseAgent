#!/usr/bin/env python3
"""T5-1 (baseAgent 0.2.7): the report of market runs set aside for reasoning, for a model directory.

Kevin Vallier's run-level rule (22 Oct 2026; spec/AMENDMENT-T5-1-reasoning-run-rule-draft.md): a market run in which any
reply reports reasoning is set aside (its journal kept as `<key>.journal.jsonl.reasoning-<k>`, the case recorded in
`REASONING_SET_ASIDE.jsonl`) and rerun on the same seed. This tool reads only those two kinds of file, and prints:

  * the count of set-asides per (cohort, phase, cell), beside nothing else (planned run counts are in the plan);
  * for each set-aside, what the triggering call was: its request id, the decision context the driver recorded with the
    request (period, turn, trader, book type, number of options), the prompt's hash and, with --prompts, its text, and
    the receipt's reported reasoning tokens, completion tokens, finish reason and provider.

It reads no result, no published run and no market outcome, writes nothing, and makes no call. Lifecycle: T5-1.

Exposure (@security, 22 Oct 2026): a set-aside run is rerun on the same seed, so a triggering prompt shows that live
seed's market state. Output made with --prompts stays on the operator's machine: it is never committed, posted in a PR,
issue or chat, or sent on. Only the counts, contexts and hashes (the output without --prompts) travel.

    python experiments/harness/t51_reasoning_set_asides.py <model directory> [--json] [--prompts]
"""
import argparse
import collections
import glob
import json
import os
import sys

LEDGER = "REASONING_SET_ASIDE.jsonl"


def _records(path):
    out = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    break                                  # a torn tail: the records before it stand
    return out


def ledger(model_dir):
    p = os.path.join(model_dir, LEDGER)
    return _records(p) if os.path.exists(p) else []


def _find_journal(model_dir, name, cohort):
    """The set-aside journal named in the ledger: in the directory, or in cohort<k>/ after the cohort rolled over."""
    for cand in (os.path.join(model_dir, name), os.path.join(model_dir, f"cohort{cohort}", name)):
        if os.path.exists(cand):
            return cand
    return None


def trigger(model_dir, row, with_prompt=False):
    """The triggering call of one set-aside: its request (context, prompt hash, optional text) and receipt (meta)."""
    path = _find_journal(model_dir, row.get("journal", ""), row.get("cohort"))
    out = dict(cohort=row.get("cohort"), phase=row.get("phase"), cell=row.get("cell"), seed=row.get("seed"),
               journal=row.get("journal"), rid=row.get("rid"), reason=row.get("reason"), found=path is not None)
    if path is None:
        return out
    recs = _records(path)
    texts = {r["ps"]: r["text"] for r in recs if r.get("j") == "req" and "text" in r}
    req = next((r for r in recs if r.get("j") == "req" and r.get("rid") == row.get("rid")), None)
    recv = next((r for r in recs if r.get("j") == "recv" and r.get("rid") == row.get("rid")), None)
    if req is not None:
        ctx = req.get("ctx") or {}
        out.update(period=ctx.get("p"), turn=ctx.get("t"), trader=ctx.get("a"), book=ctx.get("bk"),
                   options=ctx.get("n"), prompt_sha256=req.get("ps"))
        if with_prompt:
            out["prompt"] = texts.get(req.get("ps"))
    meta = (recv or {}).get("meta") if isinstance((recv or {}).get("meta"), dict) else {}
    out.update(reasoning_tokens=meta.get("reasoning_tokens"), completion_tokens=meta.get("completion_tokens"),
               reasoning_present=meta.get("reasoning_present"), finish_reason=meta.get("finish_reason"),
               provider=meta.get("provider"), model=meta.get("model"), generation_id=meta.get("generation_id"))
    return out


def report(model_dir, with_prompt=False):
    rows = ledger(model_dir)
    counts = collections.Counter((r.get("cohort"), r.get("phase"), r.get("cell")) for r in rows)
    return dict(model_dir=os.path.abspath(model_dir), set_asides=len(rows),
                by_cohort_phase_cell=[dict(cohort=c, phase=p, cell=cell, set_asides=n)
                                      for (c, p, cell), n in sorted(counts.items(), key=lambda kv: tuple(map(str, kv[0])))],
                triggers=[trigger(model_dir, r, with_prompt) for r in rows])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("model_dir")
    ap.add_argument("--json", action="store_true", help="print the report as JSON")
    ap.add_argument("--prompts", action="store_true", help="include each triggering prompt's text")
    a = ap.parse_args(argv)
    if not os.path.isdir(a.model_dir):
        print(f"not a directory: {a.model_dir}", file=sys.stderr)
        return 2
    rep = report(a.model_dir, a.prompts)
    if a.json:
        print(json.dumps(rep, indent=1, sort_keys=True))
        return 0
    print(f"{rep['set_asides']} market run(s) set aside for reasoning in {rep['model_dir']}")
    for x in rep["by_cohort_phase_cell"]:
        print(f"  cohort {x['cohort']}  {x['phase']:<13} {x['cell']:<10} {x['set_asides']}")
    for t in rep["triggers"]:
        print(f"- cohort {t['cohort']} {t['phase']} {t['cell']} seed {t['seed']}, request {t['rid']}: "
              f"period {t.get('period')}, turn {t.get('turn')}, trader {t.get('trader')}, book {t.get('book')!r}, "
              f"{t.get('options')} options; reasoning_tokens {t.get('reasoning_tokens')}, "
              f"finish {t.get('finish_reason')}, provider {t.get('provider')}"
              + ("" if t["found"] else " (journal not found)"))
        if a.prompts and t.get("prompt"):
            print("    " + t["prompt"].replace("\n", "\n    "))
    return 0


if __name__ == "__main__":
    sys.exit(main())
