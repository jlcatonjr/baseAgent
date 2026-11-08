#!/usr/bin/env python3
"""Private post-data analysis. Lifecycle: retain with journal-decision-analysis plan.

Streams supplied archives without extracting raw journals. Never calls providers.
Run from repository root; optional --model limits validation to one model.
"""
import argparse
import collections
import csv
import hashlib
import importlib.util
import json
import math
from pathlib import Path, PurePosixPath
import random
import sys
import tarfile

ROOT = next(p for p in Path(__file__).resolve().parents
            if (p/'pyproject.toml').is_file() and (p/'baseagent').is_dir())
sys.path.insert(0, str(ROOT))
from augment.llm_choice import classify_reply
from baseagent.production.journal import journal_state

EXP = ROOT / 'Projects/AgenticCapital/experiment1'
DATA = ROOT.parent / 'agtData'
OUT = ROOT / 'Projects/AgenticCapital/Statistics/decision-level-2026-11-07'
MODELS = {'gpt-4o-mini': (1, 16), 'gemma-4-31b-it-deepinfra': (1, 19),
          'gemini-3.1-flash-lite': (3, 20), 'jev-1.13': (1, 16), 'gpt-6-luna': (2, 22)}
spec = importlib.util.spec_from_file_location('exp1_prompts', EXP / 'sim/prompts.py')
PROMPTS = importlib.util.module_from_spec(spec)
spec.loader.exec_module(PROMPTS)


def require(ok, what):
    if not ok:
        raise ValueError(what)


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def canon(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'))


def transition(buyer, price, aid, pre):
    bid, bo, ask, ao = pre
    if buyer:
        if ask is not None and price >= ask:
            return 'trade', ask, ao, [None]*4
        if bid is None or price > bid:
            return 'stand', None, None, [price, aid, ask, ao]
    else:
        if bid is not None and price <= bid:
            return 'trade', bid, bo, [None]*4
        if ask is None or price < ask:
            return 'stand', None, None, [bid, bo, price, aid]
    return 'ignore', None, None, pre[:]


def validate_and_measure(raw, row, cfg, model):
    records = [json.loads(line) for line in raw.splitlines()]
    state = journal_state(records, path=row['journal'])
    require(state['complete'] and state['pending'] is None, 'incomplete journal')
    events = state['events']
    require(len(events) == row['n_events'], 'event count mismatch')
    require(hashlib.sha256(canon(events).encode()).hexdigest() == row['trace_sha'], 'trace SHA mismatch')
    start = events[0]
    require(hashlib.sha256(canon(start['code']).encode()).hexdigest() == row['code_sha'], 'code SHA mismatch')
    for field in ('world', 'Q', 'seed', 'grid_step'):
        require(start[field] == row[field], 'start/result mismatch: '+field)
    require(start['arm']['label'] == row['arm'], 'start/result arm mismatch')
    require(start['run'] == {k: row[k] for k in ('cell', 'cohort', 'phase')}, 'run identity mismatch')
    require(start['arm']['policy'] == 'llm' and not start['descending'], 'unexpected arm or menu order')
    require(row['harness_verified'] and row['replay'] == 'ok' and not row['violations'], 'saved validation failed')
    require(state['raw_accounting'] == row['call_accounting'], 'call accounting mismatch')
    world = cfg['worlds'][start['world']]
    values, costs = world['values'], world['costs']
    nb, na = len(values), len(values)+len(costs)
    valuations = values+costs
    grid = list(range(cfg['price_grid']['low'], cfg['price_grid']['high']+1, start['grid_step']))
    unconstrained = start['arm']['unconstrained']
    menus = []
    for a, value in enumerate(valuations):
        lo, hi = ((world['c_min'], world['v_max']) if unconstrained else
                  (world['c_min'], value) if a < nb else (value, world['v_max']))
        menus.append([x for x in grid if lo <= x <= hi])
    menu_stats = []
    for menu in menus:
        mu = sum(menu)/len(menu)
        menu_stats.append((mu, sum(abs(x-mu) for x in menu)/len(menu),
                           sum(abs(x-y) for x in menu for y in menu)/len(menu)**2))
    book, qbook = [None]*4, [None, None]
    wealth = [cfg['initial_wealth']]*na
    active, pending = set(), {}
    rng = random.Random(start['seed'])
    period, turn, trades, nq, oid = -1, -1, 0, 0, 0
    global_trades, period_trades, used_slots = 0, 0, set()
    order, last_slot = [], -1
    aggregate = collections.defaultdict(float)
    role_aggregate = {'buyer': collections.defaultdict(float), 'seller': collections.defaultdict(float)}
    prompt_cache = set()
    for event in events[1:]:
        kind = event['k']
        if kind == 'pstart':
            require(not pending, 'unbooked fills at period boundary')
            require(event['p'] == period+1, 'period sequence')
            period += 1
            active = set(range(na)); book = [None]*4; qbook = [None, None]
            trades = 0; turn = -1; used_slots = set()
        elif kind == 'turn':
            require(event['p'] == period and event['t'] == turn+1, 'turn sequence')
            turn += 1
            order = list(range(na)); rng.shuffle(order)
            require(event['order'] == order, 'activation RNG mismatch')
            require(turn < cfg['quote_turns_per_period'], 'turn limit')
            last_slot = -1; used_slots = set()
        elif kind == 'book':
            a = event['a']; price = event['price']
            require(a in pending and pending.pop(a) == price, 'fill booking mismatch')
            if event['when'] == 'turn':
                require(event['t'] == turn and event['s'] > last_slot and order[event['s']] == a, 'book slot')
                last_slot = event['s']; used_slots.add(a)
            else:
                require(event['when'] == 'end', 'booking time')
        elif kind == 'opp':
            oid += 1
            a, price = event['a'], event['d']
            require(event['oid'] == oid and event['p'] == period and event['t'] == turn, 'opportunity sequence')
            require(event['s'] > last_slot and order[event['s']] == a, 'opportunity slot')
            require(a in active and a not in pending and a not in used_slots, 'inactive or repeated trader')
            last_slot = event['s']; used_slots.add(a)
            require(event['bk'] == book and event['n'] == trades, 'book/trade-state mismatch')
            buyer, value, menu = a < nb, valuations[a], menus[a]
            role = 'buyer' if buyer else 'seller'
            llm = event['llm']
            ix, reason = classify_reply(llm['rp'], len(menu))
            require(llm['ix'] == ix and event['r'] == reason, 'reply classification mismatch')
            require(price == (None if ix is None else menu[ix]), 'reply/price mismatch')
            # Re-render each distinct prompt from validated state; raw text is never exported.
            if llm['ps'] not in prompt_cache:
                pb = {'bid': None if book[0] is None else (book[0], book[1] == a),
                      'ask': None if book[2] is None else (book[2], book[3] == a)}
                text, options = PROMPTS.render(start['arm']['tier'], role, value, menu, pb,
                    unconstrained=unconstrained, cap=start['Q'], trades_so_far=trades,
                    turns=cfg['quote_turns_per_period'], quiescence=cfg['quiescence_ticks'])
                require(options == menu and hashlib.sha256(text.encode()).hexdigest() == llm['ps'], 'prompt re-render mismatch')
                prompt_cache.add(llm['ps'])
            mu, uniform_abs, uniform_pair = menu_stats[a]
            opp = book[2] if buyer else book[0]
            profitable = opp is not None and (opp < value if buyer else opp > value)
            for acc in (aggregate, role_aggregate[role]):
                acc['opportunities'] += 1
                if profitable:
                    acc['take_opps'] += 1
                    acc['take_null_sum'] += sum(x >= opp if buyer else x <= opp for x in menu)/len(menu)
                    acc['takes'] += int(price is not None and (price >= opp if buyer else price <= opp))
                if price is None:
                    acc['unusable'] += 1
                    continue
                acc['usable'] += 1
                directional = (mu-price) if buyer else (price-mu)
                acc['claim_sum'] += directional
                acc['abs_center_sum'] += abs(price-mu)
                acc['abs_center_excess_sum'] += abs(price-mu)-uniform_abs
                pair = sum(abs(price-x) for x in menu)/len(menu)
                acc['pair_distance_sum'] += pair
                acc['pair_excess_sum'] += pair-uniform_pair
                acc['demanding'] += int(directional > 0)
                acc['conceding'] += int(directional < 0)
                acc['midpoint'] += int(directional == 0)
                span = menu[-1]-menu[0]
                if span:
                    acc['nontrivial_usable'] += 1
                    acc['normalized_claim_sum'] += directional/span
                    acc['normalized_abs_excess_sum'] += (abs(price-mu)-uniform_abs)/span
            if price is None:
                require(event['o'] is None and event['q'] is None, 'unusable quote submitted')
                continue
            require(event['q'] == nq, 'quote sequence'); nq += 1
            outcome, xp, cp, post = transition(buyer, price, a, book)
            require(event['o'] == outcome, 'transition mismatch')
            if outcome == 'trade':
                tr = event['tr']; b, s = (a, cp) if buyer else (cp, a)
                require(cp in active and cp != a, 'inactive counterparty')
                require((tr['buyer'],tr['seller'],tr['price'],tr['tid']) == (b,s,xp,global_trades), 'trade mismatch')
                require(tr['sq'] == qbook[1 if buyer else 0] and tr['cl'] == qbook[0 if buyer else 1], 'quote mirror mismatch')
                require(tr['booked_now'] == a, 'immediate fill booking mismatch')
                wealth[b] += values[b]-xp; wealth[s] += xp-costs[s-nb]
                active.remove(a); active.remove(cp); pending[cp] = xp
                qbook = [None, None]; trades += 1; global_trades += 1
            elif outcome == 'stand':
                side = 0 if buyer else 1
                require(event['x'] == qbook[side], 'displaced quote mismatch')
                qbook[side] = event['q']
            book = post
        elif kind == 'pend':
            require(event['p'] == period and event['trades'] == trades and event['bk'] == book, 'period close mismatch')
            require(not pending, 'unsettled end-period fills')
            require(event['expired'] == [q for q in qbook if q is not None], 'expiry mismatch')
            period_trades += trades
        elif kind == 'end':
            require(event['wealth'] == wealth == row['wealth'], 'wealth mismatch')
        else:
            raise ValueError('unknown event kind')
    require(period+1 == start['periods'], 'period coverage')
    require(aggregate['opportunities'] == row['opportunities'] and aggregate['usable'] == row['usable']
            and aggregate['unusable'] == row['no_quote'], 'opportunity totals mismatch')
    native = row['measures']
    gap = aggregate['claim_sum']/aggregate['usable'] if aggregate['usable'] else None
    take = aggregate['takes']/aggregate['take_opps'] if aggregate['take_opps'] else None
    null = aggregate['take_null_sum']/aggregate['take_opps'] if aggregate['take_opps'] else None
    for key, actual in [('claim_gap',gap), ('take_rate',take), ('take_null',null)]:
        expected = native[key]
        require((actual is None and expected is None) or (actual is not None and expected is not None
                and abs(actual-expected) < 1e-10), 'native measure mismatch: '+key)
    output = []
    for role, acc in [('all',aggregate), *role_aggregate.items()]:
        n, nn, nt = acc['usable'], acc['nontrivial_usable'], acc['take_opps']
        r = dict(model=model, cohort=row['cohort'], cell=row['cell'], seed=row['seed'], role=role,
                 world=row['world'], unconstrained=unconstrained,
                 baseline='ZI-U' if unconstrained else 'ZI-C')
        r.update({k:int(acc[k]) for k in ['opportunities','usable','unusable','nontrivial_usable','take_opps','takes']})
        for name, numerator, den in [
            ('unusable_rate',acc['unusable'],acc['opportunities']), ('claim_gap',acc['claim_sum'],n),
            ('abs_center',acc['abs_center_sum'],n), ('abs_center_excess',acc['abs_center_excess_sum'],n),
            ('pair_distance',acc['pair_distance_sum'],n), ('pair_excess',acc['pair_excess_sum'],n),
            ('normalized_claim',acc['normalized_claim_sum'],nn),
            ('normalized_abs_excess',acc['normalized_abs_excess_sum'],nn),
            ('demanding_share',acc['demanding'],n), ('conceding_share',acc['conceding'],n),
            ('midpoint_share',acc['midpoint'],n), ('take_rate',acc['takes'],nt),
            ('take_null',acc['take_null_sum'],nt), ('take_gap',acc['takes']-acc['take_null_sum'],nt)]:
            r[name] = numerator/den if den else None
        output.append(r)
    return output


def run(model):
    cohort, version = MODELS[model]
    folder = EXP/'results/t51'/model
    rows = [json.loads(s) for s in (folder/'runs.jsonl').open()]
    selected = [r for r in rows if r['cohort'] == cohort and r['phase'] == 'confirmatory']
    analysis_path = folder/'ANALYSIS.json'
    analysis = json.loads(analysis_path.read_text())
    plan_path = folder/f'plan_c{cohort}.json'
    plan = json.loads(plan_path.read_text())
    require(plan['plan_sha'] == analysis['plan_sha'] and plan['cohort'] == cohort, 'analysis/plan mismatch')
    require(hashlib.sha256(canon({k:v for k,v in plan.items() if k != 'plan_sha'}).encode()).hexdigest()
            == plan['plan_sha'], 'plan digest mismatch')
    require(not analysis['exploratory'] and not analysis['incomplete_cells'], 'incomplete analysis')
    require(all(plan['simulation_code'] == r['code_sha'] and plan['model'] == r['model'] for r in selected),
            'plan simulation or model profile mismatch')
    expected = {(cell, seed) for cell, rec in plan['cells'].items() for seed in rec['seeds']}
    require(len(selected) == len(expected) and {(r['cell'],r['seed']) for r in selected} == expected, 'plan seed coverage mismatch')
    wanted = {model+'/'+Path(r['journal']).name:r for r in selected}
    require(len(wanted) == len(selected), 'duplicate run/journal')
    config_path = EXP/f'config/experiment1_v{version}.json'
    cfg = json.loads(config_path.read_text())
    manifest = next(m for m in json.loads((DATA/'MANIFEST.json').read_text()) if m['model'] == model)
    archive = DATA/manifest['archive']
    checksums = {name: digest for digest,name in (s.split() for s in (DATA/'SHA256SUMS.txt').read_text().splitlines())}
    require(archive.stat().st_size == manifest['archive_bytes'] and sha(archive) == manifest['archive_sha256']
            == checksums[archive.name], 'archive mismatch')
    indexed = {f['path']:f for f in manifest['files']}
    require(len(indexed) == manifest['journals'] and set(wanted) <= set(indexed), 'manifest coverage mismatch')
    seen, found, results = set(), set(), []
    with tarfile.open(archive, 'r|gz') as tf:
        for member in tf:
            path = PurePosixPath(member.name)
            require(member.isfile() and not path.is_absolute() and '..' not in path.parts, 'unsafe archive member')
            require(member.name in indexed and member.name not in seen, 'unexpected/duplicate archive member')
            seen.add(member.name)
            meta = indexed[member.name]
            require(member.size == meta['bytes'], 'member size mismatch')
            stream = tf.extractfile(member)
            if member.name in wanted:
                raw = stream.read()
                digest = hashlib.sha256(raw).hexdigest()
                row = wanted[member.name]
                require(digest == meta['sha256'] == row['journal_sha'], 'journal hash mismatch')
                try:
                    results.extend(validate_and_measure(raw, row, cfg, model))
                except Exception as exc:
                    raise ValueError(f'{model} {row["cell"]} {row["seed"]}: {exc}') from None
                found.add(member.name)
                if len(found)%100 == 0:
                    print(model, 'validated',len(found),'/',len(wanted),flush=True)
            else:
                require(hashlib.file_digest(stream,'sha256').hexdigest() == meta['sha256'], 'unselected journal hash mismatch')
    require(seen == set(indexed) and found == set(wanted), 'archive run coverage mismatch')
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT/f'{model}.runs.csv').open('w',newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0])); writer.writeheader(); writer.writerows(results)
    report = dict(model=model, cohort=cohort, configuration=version, archive_sha256=sha(archive),
                  extractor_sha256=sha(Path(__file__)), prompt_renderer_sha256=sha(EXP/'sim/prompts.py'),
                  journal_validator_sha256=sha(ROOT/'baseagent/production/journal.py'),
                  reply_parser_sha256=sha(ROOT/'augment/llm_choice.py'),
                  manifest_journals=len(seen), validated_confirmatory_runs=len(found),
                  cells=dict(collections.Counter(r['cell'] for r in selected)),
                  runs_sha256=sha(folder/'runs.jsonl'), analysis_sha256=sha(analysis_path),
                  plan_sha256=sha(plan_path), configuration_sha256=sha(config_path),
                  checks='archive/member/journal/trace/code hashes; exact planned seeds; request/receipt integrity; prompt re-render; reply parse; activation RNG; quote/book/trade/wealth replay; saved native measure reconciliation',
                  historical_code_replay=False, independent_agent_review=False)
    (OUT/f'{model}.validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report),flush=True)


if __name__ == '__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('--model',choices=MODELS,required=True)
    run(ap.parse_args().model)
