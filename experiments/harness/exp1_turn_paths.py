#!/usr/bin/env python3
"""Experiment 1: write the within-period turn paths (`baseagent-turn-paths/v2`) for a control record or a T51 model.

For every run it records the gains realized by the end of each turn of each period, and each period's trades (turn,
buyer id, seller id) and stop cause (baseagent/analytics/speed.py), so the analytics app's Within-period speed page
can show how fast each market realizes its gains and agenticStats' hazard can be fitted to when traders trade. Nothing
here makes a model call, and the output holds no prompt, reply, quote, price or journal text: only gains, trade
turns, trader ids and stop causes.

    controls  <experiment1 dir> <controls[_final]_vN.json> <out.json>
        Re-runs every run of the record deterministically (rule traders only; `run_one(..., record=True)`) and
        requires each re-run's trace_sha to equal the record's, so the path is the recorded run's.
    t51       <experiment1 dir> <T51 model folder> <out.json>
        Reads each published run's journal (read-only, `baseagent.production.journal.read_journal`) and requires the
        journal to be complete and its stream's sha256 (`stream_sha`) to equal the result's trace_sha. Run it where the
        journals are (they are not in the repository); a missing journal stops the run, it is never skipped.

Run in the environment the record was made under: the configuration's published 0.2 wheel, installed with
--require-hashes, and a git checkout of the code that made the record (for controls, the `exp1-v1.0` anchor). It must
be a real checkout, not an export: the driver's code identity, including `harness_head`, is part of the event stream
that trace_sha hashes, and outside a checkout `harness_head` is None and no trace matches. A 0.2 wheel has no
`baseagent.analytics.speed`, so name a copy of baseagent/analytics/speed.py in EXP1_SPEED_PY:
    env -u OPENROUTER_API_KEY EXP1_CONFIG=experiment1_vNN.json EXP1_FRAMEWORK=installed EXP1_SPEED_PY=/path/speed.py \
        .venv-exp1/bin/python -I exp1_turn_paths.py controls <checkout>/Projects/AgenticCapital/experiment1 \
        <checkout>/Projects/AgenticCapital/experiment1/results/final/controls_final_vNN.json /path/outside/the/repo/out.json
`tmp/operator/exp1-turn-paths-controls.sh` does all of this for the final control records.

Controls: the configuration's sha256 must equal the one the record names (the summary's code.config), else nothing is
written. T51: a result records no configuration hash, so none is compared; what binds a T51 path to its run is the
journal's stream sha256 (= trace_sha) here, and, on import, the result's eff_first and eff_later. Every check fails
closed. The file is written once (it must not exist), never inside a git working tree (T51 paths are LLM-arm outcome
data under Experiment 1's exposure rule: keep them off every repository until a release covers them). To use it in the app, a release must cover it like any other source file; then import with
`python -m baseagent.analytics.adapters.exp1 controls|t51 ... --turn-paths <out.json>`.
"""
import gzip
import hashlib
import json
import os
import subprocess
import sys

USAGE = 'usage: exp1_turn_paths.py controls|t51 <experiment1 dir> <record or model folder> <out.json>'


def fail(msg):
    sys.exit(f'exp1_turn_paths: {msg}; nothing was written')


def sha_file(p):
    with open(p, 'rb') as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def load_json(p):
    with open(p) as fh:
        return json.load(fh)


def in_git_tree(d):
    """True unless git says plainly that `d` (an existing folder) is not in a repository: any other git answer or error
    counts as inside, so the check fails closed (@security re-check, 2026-11-28)."""
    if not os.path.isdir(d):
        return True
    r = subprocess.run(['git', '-C', d, 'rev-parse', '--show-toplevel'], capture_output=True, text=True)
    return not (r.returncode != 0 and 'not a git repository' in r.stderr)


def load_speed():
    """The path module. A pinned 0.2 framework (the one a record was made under) has no `baseagent.analytics.speed`, so
    EXP1_SPEED_PY may name the file instead (a copy of baseagent/analytics/speed.py); its sha256 goes into `made_by`."""
    path = os.environ.get('EXP1_SPEED_PY')
    if not path:
        from baseagent.analytics import speed                              # noqa: E402
        return speed
    import importlib.util
    if not os.path.isfile(path) or os.path.islink(path):
        fail(f'EXP1_SPEED_PY={path!r} is not a plain file')
    want = os.environ.get('EXP1_SPEED_SHA')
    if want and sha_file(path) != want:
        fail(f'EXP1_SPEED_PY={path!r} differs from EXP1_SPEED_SHA')
    spec = importlib.util.spec_from_file_location('exp1_turn_paths_speed', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def setup(exp1):
    sys.path.insert(0, os.path.join(exp1, 'sim'))
    import ac_sim02 as S                                                   # noqa: E402
    return S, load_speed()


def world_of(S, name):
    w = S.CFG['worlds'][name]
    return w['values'], w['costs'], S.max_gains(w['values'], w['costs'])


def entry(speed, key, trace_sha, events, values, costs, m, turns):
    """One run's v2 entry. paths_from_events already checks each period's trades against the driver's own count in
    `pend`; this also checks that they reproduce the gains path (a guard against a regression in the path module)."""
    periods = speed.paths_from_events(events, values, costs, turns)
    for j, p in enumerate(periods, 1):
        if not speed.trades_match_gains(p, values, costs):
            fail(f'{key}: period {j}: its trades do not reproduce its gains path')
    return {'key': key, 'trace_sha': trace_sha, 'max_gains': m, 'n_buyers': len(values), 'n_sellers': len(costs),
            'periods': periods}


def controls(S, speed, record):
    summary = load_json(record)
    want = (summary.get('code') or {}).get('config')
    if sha_file(S.CONFIG_PATH) != want:
        fail(f'the configuration in use ({os.path.basename(S.CONFIG_PATH)}) is not the one the record names')
    runs_path = record[:-len('.json')] + '_runs.jsonl.gz'
    out, turns = [], S.CFG['quote_turns_per_period']
    with gzip.open(runs_path, 'rt') as fh:
        for i, line in enumerate(fh, 1):
            if not line.strip():
                continue
            r = json.loads(line)
            res = S.run_one(r['world'], r['arm'], r['Q'], r['seed'], record=True, grid_step=r['grid_step'])
            if res['trace_sha'] != r['trace_sha']:
                fail(f'line {i}: the re-run does not reproduce the recorded run (trace_sha differs)')
            values, costs, m = world_of(S, r['world'])
            out.append(entry(speed, speed.control_key(r['world'], r['arm'], r['Q'], r['grid_step'], r['seed']),
                             r['trace_sha'], res['events'], values, costs, m, turns))
    return {'record': os.path.basename(record), 'sha256': sha_file(record), 'runs_sha256': sha_file(runs_path)}, out


def t51(S, speed, folder):
    from baseagent.production import journal as J                          # noqa: E402
    names = sorted(n for n in os.listdir(folder) if n.endswith('.result.json'))
    if not names:
        fail(f'{folder} has no <cell>_<phase>_<seed>.result.json files')
    out, turns = [], S.CFG['quote_turns_per_period']
    for n in names:
        r = load_json(os.path.join(folder, n))
        name = r.get('journal')
        if not isinstance(name, str) or not name or os.path.basename(name) != name or name in ('.', '..'):
            fail(f'{n}: its journal entry {name!r} is not a plain file name in the model folder')
        jp = os.path.join(folder, name)
        if os.path.islink(jp) or not os.path.isfile(jp) or os.path.dirname(os.path.realpath(jp)) != os.path.realpath(folder):
            fail(f'{n}: its journal {name} is not a plain file here')
        events, _, _, complete = J.read_journal(jp)
        if not complete:
            fail(f'{n}: its journal is not complete')
        if S.stream_sha(events) != r['trace_sha']:
            fail(f'{n}: its journal is not its published run (stream sha256 differs from trace_sha)')
        values, costs, m = world_of(S, r['world'])
        out.append(entry(speed, n[:-len('.result.json')], r['trace_sha'], events, values, costs, m, turns))
    return {'folder': os.path.basename(os.path.normpath(folder)), 'results': len(names)}, out


def main():
    if len(sys.argv) != 5 or sys.argv[1] not in ('controls', 't51'):
        sys.exit(USAGE)
    kind, exp1, src, dest = sys.argv[1], *(os.path.abspath(a) for a in sys.argv[2:5])
    if os.path.exists(dest):
        fail(f'{dest} exists')
    if in_git_tree(os.path.dirname(dest) or '.'):
        fail(f'{dest}: its folder must exist and lie outside every git working tree')
    S, speed = setup(exp1)
    source, runs = (controls if kind == 'controls' else t51)(S, speed, src)
    doc = {'schema': speed.SCHEMA, 'kind': kind, 'turns': S.CFG['quote_turns_per_period'], 'source': source,
           'config_sha256': sha_file(S.CONFIG_PATH),
           'made_by': {'tool': 'experiments/harness/exp1_turn_paths.py', 'sha256': sha_file(__file__),
                       'speed_module': sha_file(speed.__file__)},
           'runs': runs}
    speed.validate(doc)
    fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    with os.fdopen(fd, 'w') as fh:
        json.dump(doc, fh, separators=(',', ':'), allow_nan=False)
    print(json.dumps({'written': dest, 'runs': len(runs), 'kind': kind}))


if __name__ == '__main__':
    main()
