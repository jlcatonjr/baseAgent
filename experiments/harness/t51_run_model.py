#!/usr/bin/env python3
# Lifecycle: OPERATOR (T5-1). Created: 2026-10-13. Retire with T5-1's execution, once the final runs are recorded.
"""t51_run_model.py (T5-1): Experiment 1's per-model sequence (Part B; amendment T5-1 section 6, step 7; checklist step
13) as one stage per subcommand, so that the operator stops and checks between stages. Run it from the repository root
with the experiment's interpreter, isolated:

    EXP1_FRAMEWORK=installed .venv-exp1/bin/python -I experiments/harness/t51_run_model.py \
        --model llama-3.1-8b --dir <model directory> <stage> [stage options] [--dry-run]

--model names the uniformity manifest's model (its core profile; the t0 profile follows from it), or `jev-1.13`, the
decisions-only model the manifest declares outside itself (core only). --dir is the model directory (one per model).

Stages, in order (the paid ones spend; every other stage spends nothing):
  status                                   the directory's cohort, screens, plan, robustness and recorded spend (read-only)
  new-cohort --reason R                    start a new cohort (T5-1-b), withdrawing the screens, plan and identities
  screen --condition core|t0 [--allocation-usd X]
                                           the reliability screen (paid); the first screen of a directory needs the
                                           model's dollar allocation, recorded in MODEL_STATE.json
  close-t0 --reason R                      close a t0 screen that will not be completed (llm_runner.close_t0_screen)
  pilot [--workers N]                      the planning pilot (paid)
  plan --diagnostics-share-usd X [--draws N]
                                           planner.plan_model from this cohort's pilot, with the arguments it needs
                                           computed from the records (below); writes plan_c<k>.json and, beside it,
                                           plan_c<k>.args.json with every computed argument
  approve --reason R [--plan P] [--diagnostics-share-usd X]
                                           llm_runner.approve_plan, with the diagnostics share the plan was made with
                                           (read from plan_c<k>.args.json; a different value given here is refused)
  confirmatory [--workers N]               the plan's confirmatory runs (paid)
  robustness [--workers N]                 the temperature-zero robustness cells (paid; not for jev-1.13)
  extensions [--workers N]                 the optional extensions (paid)
  finer-grid [--workers N]                 the finer-grid diagnostic (paid)
  reversed-menu                            the reversed-menu diagnostic (paid)
  analyze --controls FILE --out FILE       analyze.analyze_directory on the directory with the final comparator rows
                                           (a JSON-lines file, gzipped or not); writes its output (never overwritten)

What `plan` computes (the arguments the operator used to assemble by hand):
  * cost_per_run: for each core cell, the mean over this cohort's pilot runs of the run's settled dollars (the sum of
    its result's cost_by_source);
  * spent_usd: llm_runner.recorded_usage(dir), every call record of the directory (all cohorts; the allocation is the
    model's whole-campaign money);
  * allocation_usd: MODEL_STATE.json's allocation;
  * diagnostics_usd: llm_runner.plan_reserve_usd(dir, profile, cost_per_run, share): the diagnostics' share plus, when
    the t0 screen passed, the temperature-zero reserve;
  * expected_service, execution_sha: MODEL_STATE.json's execution identity; screen_record_sha: SCREEN_RESULT.json's.

--dry-run prints each call with its arguments (for `plan`, the computed ones) and calls nothing: no entry point, no gate,
no write. Without --dry-run every stage except `status` and `analyze` first runs the paid path's gate
(llm_runner.require_verified -> identity.require_paid_v02), which refuses without the approval artifact; the stages use
only the production entry points, which run the gate again and build their own clients from the frozen profile. There
is no fixture, offline or ungated route here. This script reads no key: the entry points read OPENROUTER_API_KEY from
the operator's own process when a call is made.
"""
import argparse
import gzip
import hashlib
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EXP = os.path.join(REPO, 'Projects', 'AgenticCapital', 'experiment1')
SIM = os.path.join(EXP, 'sim')
CONFIG = 'experiment1_v16.json'
MANIFEST = os.path.join(REPO, 'experiments', 'harness', 'llm_uniformity.json')
JEV = 'jev-1.13'
JEV_SLUG = 'typesafe/jev-1.13'
PAID = ('screen', 'pilot', 'confirmatory', 'robustness', 'extensions', 'finer-grid', 'reversed-menu')
UNGATED = ('status', 'analyze')


class StageError(RuntimeError):
    pass


# ------------------------------------------------------------------------------------------------ loading
def load():
    """The 0.2 driver on v16 (bound to the production layer), llm_runner, and the driver itself."""
    os.environ.setdefault('EXP1_CONFIG', CONFIG)            # until the driver's default is v16 (checklist B3)
    if SIM not in sys.path:
        sys.path.insert(0, SIM)
    import ac_sim02 as S                                     # noqa: E402  (binds the production layer)
    if os.path.basename(S.CONFIG_PATH) != CONFIG:
        raise StageError(f'the driver runs {os.path.basename(S.CONFIG_PATH)}; the T5-1 runs need {CONFIG}')
    from baseagent.production import llm_runner as R        # noqa: E402
    return S, R


def profile_of(model, S, R):
    """The model's core profile: the uniformity manifest's core entry, or the decisions-only model's declared profile."""
    if model == JEV:
        prof = {'provider': 'typesafe', 'slug': JEV_SLUG, 'temperature': None, 'max_tokens': None,
                'jev_instruction': S.CFG['llm']['jev_instruction']}
        return R.canonical(prof)
    from baseagent.production import conformance as CF
    m = json.load(open(CF.MANIFEST))
    hits = [e['profile'] for e in m.get('models') or [] if e.get('model') == model and e.get('condition') == 'core']
    if len(hits) != 1:
        raise StageError(f'{model!r} has no single core entry in the uniformity manifest')
    return R.canonical(hits[0])


# ------------------------------------------------------------------------------------------------ computed arguments
def _cohort(R, d):
    return (R.load_state(d) or {}).get('cohort', 1)


def plan_path(R, d):
    return os.path.join(d, f'plan_c{_cohort(R, d)}.json')


def plan_arguments(S, R, d, profile, share, draws=None):
    """Every argument planner.plan_model needs, from the directory's records."""
    st = R.load_state(d)
    if not st or not st.get('execution'):
        raise StageError('no execution identity recorded in this cohort: screen the model first (production screen)')
    k = st.get('cohort', 1)
    core = S.CFG['core_cells']
    rows = [r for r in R.collect_results(d) if r.get('phase') == 'pilot' and r.get('cohort', 1) == k
            and r.get('cell') in core]
    cpr = {}
    for c in core:
        rc = [r for r in rows if r['cell'] == c]
        if not rc:
            raise StageError(f'no pilot run of {c} in cohort {k}')
        cpr[c] = sum(sum(v.get('usd', 0.0) for v in (r.get('cost_by_source') or {}).values()) for r in rc) / len(rc)
    scr = json.load(open(os.path.join(d, 'SCREEN_RESULT.json')))
    ex = st['execution']
    return dict(pilot_rows=rows, profile=profile, out_path=plan_path(R, d), allocation_usd=st.get('allocation_usd'),
                spent_usd=R.recorded_usage(d)[1], diagnostics_usd=R.plan_reserve_usd(d, profile, cpr, share),
                cost_per_run=cpr, draws=draws, expected_service=ex.get('expected_service'),
                screen_record_sha=scr.get('record_sha'),
                execution_sha=hashlib.sha256(S.canon(ex).encode()).hexdigest(), diagnostics_share_usd=share)


def _shown(kw):
    out = {}
    for k, v in kw.items():
        if k == 'pilot_rows':
            out[k] = f'<{len(v)} pilot results of this cohort>'
        elif k == 'profile':
            out[k] = v.get('slug')
        else:
            out[k] = v
    return out


def _say(obj):
    print(json.dumps(obj, indent=1, sort_keys=True, default=str))


# ------------------------------------------------------------------------------------------------ stages
def status(S, R, d, profile, a):
    st = R.load_state(d) or {}
    t0 = R.profile_for_condition(profile, 't0')
    out = dict(model=profile.get('slug'), dir=d, cohort=st.get('cohort', 1), halt=st.get('halt'),
               allocation_usd=st.get('allocation_usd'), recorded=dict(zip(('requests', 'usd'), R.recorded_usage(d))),
               core_screen_passed=R.screen_passed(d, profile),
               t0_screen=(None if t0 is None else R.t0_screen_outcome(d, profile)['outcome']),
               approved_plan=(st.get('approved_plan') or {}).get('sha'),
               robustness=R.robustness_complete(d, profile)['status'],
               published_runs=len(R.collect_results(d)) if os.path.isdir(d) else 0)
    _say(out)
    return out


def run_stage(S, R, args):
    d = os.path.abspath(args.dir)
    profile = profile_of(args.model, S, R)
    st = args.stage
    if st == 'status':
        return status(S, R, d, profile, args)
    if st == 'analyze':
        return analyze(S, R, d, args)
    if not args.dry_run:
        R.require_verified()                       # the paid path's gate, before anything is read, written or asked
        os.makedirs(d, exist_ok=True)
    workers = dict(workers=args.workers) if getattr(args, 'workers', None) else {}
    if st == 'plan':
        return plan(S, R, d, profile, args)
    if st == 'approve':
        return approve(S, R, d, profile, args)
    calls = {
        'new-cohort': ('Coordinator.new_cohort', dict(reason=getattr(args, 'reason', None))),
        'screen': ('run_screen_for_model', dict(condition=getattr(args, 'condition', 'core'),
                                                **({'allocation_usd': args.allocation_usd}
                                                   if getattr(args, 'allocation_usd', None) is not None else {}))),
        'close-t0': ('close_t0_screen', dict(reason=getattr(args, 'reason', None))),
        'pilot': ('run_pilot', workers),
        'confirmatory': ('run_confirmatory', workers),
        'robustness': ('run_robustness', workers),
        'extensions': ('run_extensions', workers),
        'finer-grid': ('run_finer_grid', workers),
        'reversed-menu': ('run_reversed_menu_for_model', {}),
    }
    name, kw = calls[st]
    if args.dry_run:
        _say(dict(dry_run=True, call=f'llm_runner.{name}', profile=profile.get('slug'), out_dir=d, **kw))
        return None
    if st == 'new-cohort':
        with R.Coordinator(d, profile) as co:
            co.new_cohort(kw['reason'])
        return status(S, R, d, profile, args)
    if st == 'close-t0':
        out = R.close_t0_screen(d, profile, kw['reason'])
    else:
        out = getattr(R, name)(profile, d, **kw)
    _say(dict(stage=st, result={k: v for k, v in (out or {}).items() if k != 'rows'} if isinstance(out, dict) else out))
    return out


def plan(S, R, d, profile, args):
    kw = plan_arguments(S, R, d, profile, args.diagnostics_share_usd, args.draws)
    if args.dry_run:
        _say(dict(dry_run=True, call='planner.plan_model', **_shown(kw)))
        return kw
    import baseagent.production as PRODUCTION
    PL = PRODUCTION.science_module('planner')
    share = kw.pop('diagnostics_share_usd')
    rows, prof, path = kw.pop('pilot_rows'), kw.pop('profile'), kw.pop('out_path')
    side = path[:-len('.json')] + '.args.json'
    if os.path.exists(side):
        raise StageError(f'{side} exists: a plan is never remade')
    p = PL.plan_model(rows, prof, path, **kw)
    rec = dict(_shown(dict(kw, pilot_rows=rows, profile=prof)), plan=os.path.basename(path), plan_sha=p['plan_sha'],
               diagnostics_share_usd=share)
    with open(side, 'x') as f:
        json.dump(rec, f, indent=1, sort_keys=True)
    _say(dict(stage='plan', plan=path, plan_sha=p['plan_sha'], cells={c: v['n'] for c, v in p['cells'].items()},
              notes=p['notes'], arguments=rec))
    return p


def approve(S, R, d, profile, args):
    path = os.path.abspath(args.plan) if args.plan else plan_path(R, d)
    side = path[:-len('.json')] + '.args.json'
    if not os.path.exists(side):
        raise StageError(f'{side} is missing: approve a plan made by this script\'s `plan` stage')
    rec = json.load(open(side))
    share = rec['diagnostics_share_usd']
    if args.diagnostics_share_usd is not None and args.diagnostics_share_usd != share:
        raise StageError(f'the plan was made with diagnostics_share_usd {share}, not {args.diagnostics_share_usd}')
    plan_sha = json.load(open(path)).get('plan_sha')
    if plan_sha != rec.get('plan_sha'):
        raise StageError('the plan file is not the one its arguments record names')
    if args.dry_run:
        _say(dict(dry_run=True, call='llm_runner.approve_plan', out_dir=d, profile=profile.get('slug'), plan_path=path,
                  reason=args.reason, diagnostics_share_usd=share))
        return None
    sha = R.approve_plan(d, profile, path, args.reason, diagnostics_share_usd=share)
    _say(dict(stage='approve', plan_sha=sha))
    return sha


def _read_rows(path):
    op = gzip.open if path.endswith('.gz') else open
    with op(path, 'rt') as f:
        return [json.loads(line) for line in f if line.strip()]


def analyze(S, R, d, args):
    if args.dry_run:
        _say(dict(dry_run=True, call='analyze.analyze_directory', out_dir=d, controls=args.controls, out=args.out))
        return None
    if os.path.exists(args.out):
        raise StageError(f'{args.out} exists: an analysis output is never overwritten')
    import baseagent.production as PRODUCTION
    Z = PRODUCTION.science_module('analyze')
    out = Z.analyze_directory(d, _read_rows(args.controls))
    with open(args.out, 'x') as f:
        json.dump(out, f, indent=1, sort_keys=True, default=str)
    _say(dict(stage='analyze', out=args.out, labels=out.get('labels')))
    return out


# ------------------------------------------------------------------------------------------------ the command line
def parser():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--model', required=True, help=f'the uniformity manifest\'s model name, or {JEV}')
    ap.add_argument('--dir', required=True, help='the model directory')
    ap.add_argument('--dry-run', action='store_true', help='print the calls and computed arguments; call nothing')
    sub = ap.add_subparsers(dest='stage', required=True)
    sub.add_parser('status')
    for name in ('new-cohort', 'close-t0'):
        sub.add_parser(name).add_argument('--reason', required=True)
    p = sub.add_parser('screen')
    p.add_argument('--condition', choices=('core', 't0'), default='core')
    p.add_argument('--allocation-usd', type=float, default=None)
    for name in ('pilot', 'confirmatory', 'robustness', 'extensions', 'finer-grid'):
        sub.add_parser(name).add_argument('--workers', type=int, default=None)
    sub.add_parser('reversed-menu')
    p = sub.add_parser('plan')
    p.add_argument('--diagnostics-share-usd', type=float, required=True)
    p.add_argument('--draws', type=int, default=None, help='planner replications (default: the planner\'s own)')
    p = sub.add_parser('approve')
    p.add_argument('--reason', required=True)
    p.add_argument('--plan', default=None, help='default: plan_c<cohort>.json in the model directory')
    p.add_argument('--diagnostics-share-usd', type=float, default=None)
    p = sub.add_parser('analyze')
    p.add_argument('--controls', required=True, help='the final comparator rows (results/final/..._runs.jsonl.gz)')
    p.add_argument('--out', required=True)
    return ap


def main(argv=None):
    args = parser().parse_args(argv)
    S, R = load()
    return run_stage(S, R, args)


if __name__ == '__main__':
    try:
        main()
    except (StageError, RuntimeError, ValueError) as e:
        print(f'STOP: {type(e).__name__}: {e}', file=sys.stderr)
        sys.exit(1)
