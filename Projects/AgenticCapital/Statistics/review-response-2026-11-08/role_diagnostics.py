"""Post-data role/response diagnostics from hash-checked journals; no provider calls.

Retained reporting entrypoint. Streams private archives without exporting reply text.
Control role counts use current-code deterministic reconstruction, accepted only when
the entire event stream matches the saved trace after restoring its historical code header.
"""
from pathlib import Path
import collections
import csv
import gzip
import hashlib
import json
import math
import re
import sys
import tarfile
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent
EXP = ROOT / 'Projects/AgenticCapital/experiment1'
DATA = ROOT.parent / 'agtData'
inputs = {}


def digest(path):
    value = hashlib.file_digest(path.open('rb'), 'sha256').hexdigest()
    inputs[str(path.relative_to(ROOT) if path.is_relative_to(ROOT) else path)] = value
    return value


def read(path):
    digest(path)
    return json.loads(path.read_text())


def write(name, rows):
    with (OUT / name).open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def measure(events, row, cfg, model):
    start = events[0]
    assert not start['descending']
    assert start['seed'] == row['seed'] and start['world'] == row['world']
    world = cfg['worlds'][row['world']]
    values, costs = world['values'], world['costs']
    nb = len(values)
    totals = [collections.Counter(), collections.Counter()]
    grid = list(range(cfg['price_grid']['low'], cfg['price_grid']['high'] + 1, row['grid_step']))
    menus = []
    unconstrained = row.get('unconstrained', row['arm'] == 'ZI-U')
    for aid, value in enumerate(values + costs):
        lo, hi = ((world['c_min'], world['v_max']) if unconstrained else
                  (world['c_min'], value) if aid < nb else (value, world['v_max']))
        menus.append([price for price in grid if lo <= price <= hi])
    any_losses = trades = 0
    for event in events:
        if event['k'] != 'opp':
            continue
        aid = event['a']
        side = int(aid >= nb)
        acc = totals[side]
        acc['opportunities'] += 1
        price = event['d']
        if model != 'control':
            llm = event['llm']
            index, reply = llm['ix'], llm['rp']
            assert (price is None) == (index is None)
            if index is not None:
                assert menus[aid][index] == price
                acc['first_choices'] += int(index == 0)
                acc['last_choices'] += int(index == len(menus[aid]) - 1)
            if model != 'jev-1.13' and isinstance(reply, str) and re.fullmatch(r'\s*\d+\s*', reply):
                number = int(reply)
                if number in menus[aid]:
                    if index is None:
                        acc['caught_prices'] += 1
                    elif price != number:
                        acc['candidates'] += 1
        if price is not None:
            acc['usable'] += 1
            acc['quote_sum'] += price
            acc['quote_sq_sum'] += price * price
        if event['o'] != 'trade':
            continue
        trade = event['tr']
        buyer, seller, execution = trade['buyer'], trade['seller'], trade['price']
        assert trade['booked_now'] == aid and 0 <= buyer < nb <= seller < nb + len(costs)
        assert (execution == event['bk'][2] and seller == event['bk'][3]) if side == 0 else (execution == event['bk'][0] and buyer == event['bk'][1])
        gains = [values[buyer] - execution, execution - costs[seller - nb]]
        trades += 1
        any_losses += int(min(gains) < 0)
        for s, gain in enumerate(gains):
            totals[s]['trades'] += 1
            totals[s]['gain_sum'] += gain
            totals[s]['loss_trades'] += int(gain < 0)
            if s == side:
                totals[s]['initiated_trades'] += 1
                totals[s]['initiated_losses'] += int(gain < 0)
            else:
                totals[s]['standing_losses'] += int(gain < 0)
    native = row['measures']
    assert trades == round(native['trades'] * row['periods'])
    if trades:
        assert abs(any_losses / trades - native['realized_loss_share']) < 1e-12
    assert abs(sum(t['gain_sum'] for t in totals) / row['periods'] - native['eff'] * {'symmetric': 408, 'steep': 220, 'lopsided': 606}[row['world']]) < 1e-9
    assert totals[0]['loss_trades'] + totals[1]['loss_trades'] >= any_losses
    fields = ['opportunities', 'usable', 'first_choices', 'last_choices', 'candidates', 'caught_prices',
              'quote_sum', 'quote_sq_sum', 'trades', 'gain_sum', 'loss_trades',
              'initiated_trades', 'initiated_losses', 'standing_losses']
    return [dict(model=model, parameterization=row.get('cell', row['arm']), phase=row.get('phase', 'control'),
                 world=row['world'], grid_step=row['grid_step'], seed=row['seed'], role=role,
                 any_loss_trades=any_losses, **{key: totals[side][key] for key in fields})
            for side, role in enumerate(['buyer', 'seller'])]


def main():
    manifest = read(DATA / 'MANIFEST.json')
    rows, plans, checked = [], [], {}
    for item in manifest:
        model = item['model']
        base = EXP / 'results/t51' / model
        analysis = read(base / 'ANALYSIS.json')
        state = read(base / 'MODEL_STATE.json')
        plan = read(base / state['approved_plan']['path'])
        assert plan['plan_sha'] == analysis['plan_sha'] == state['approved_plan']['sha']
        runs_path = base / 'runs.jsonl'
        digest(runs_path)
        runs = [json.loads(line) for line in runs_path.read_text().splitlines() if line.strip()]
        selected = [r for r in runs if r['cohort'] == analysis['cohort'] and
                    (r['phase'] == 'confirmatory' or (r['phase'] == 'diagnostic' and r['cell'] == 'LL-B-g1'))]
        for cell, spec in plan['cells'].items():
            assert {r['seed'] for r in selected if r['cell'] == cell} == set(spec['seeds'])
        assert len([r for r in selected if r['cell'] == 'LL-B-g1']) == 30
        version = Path(analysis['final_comparator_block']['summary']).stem.split('_v')[-1]
        cfg = read(EXP / f'config/experiment1_v{version}.json')
        wanted = {model + '/' + Path(r['journal']).name: r for r in selected}
        archive = DATA / item['archive']
        assert digest(archive) == item['archive_sha256']
        indexed = {r['path']: r for r in item['files']}
        found = set()
        with tarfile.open(archive, 'r|gz') as stream:
            for member in stream:
                if member.name not in wanted:
                    continue
                assert member.name not in found and member.isfile()
                raw = stream.extractfile(member).read()
                row = wanted[member.name]
                assert hashlib.sha256(raw).hexdigest() == row['journal_sha'] == indexed[member.name]['sha256']
                # Canonical committed events, not metadata/session lines. Journal streams can
                # include transport rows without k; the committed event sequence is trace-hashed.
                events = [event for line in raw.splitlines() if (event := json.loads(line)).get('k')]
                assert hashlib.sha256(json.dumps(events, sort_keys=True, separators=(',', ':')).encode()).hexdigest() == row['trace_sha']
                assert row['replay'] == 'ok' and row['harness_verified']
                rows.extend(measure(events, row, cfg, model))
                found.add(member.name)
                if len(found) % 200 == 0:
                    print(model, len(found), '/', len(wanted), flush=True)
        assert found == set(wanted)
        checked[model] = len(found)
        freeze = plan['frozen']
        first = min(r['published'] for r in selected if r['phase'] == 'confirmatory')
        assert freeze < state['approved_plan']['wall'] < first
        plans.append(dict(model=model, cohort=analysis['cohort'], plan_file=state['approved_plan']['path'],
                          plan_sha=plan['plan_sha'], analysis_code_sha=plan['analysis_code'],
                          frozen_utc=datetime.fromtimestamp(freeze, timezone.utc).isoformat(),
                          approval_utc=datetime.fromtimestamp(state['approved_plan']['wall'], timezone.utc).isoformat(),
                          first_confirmatory_publication_utc=datetime.fromtimestamp(first, timezone.utc).isoformat(),
                          recorded_approver='Kevin Vallier', scope='Private repository plan freeze; not a public preregistration'))
        print(model, 'complete', checked[model], flush=True)

    # Role-specific ZI-U benchmark: accept a reconstructed run only if its saved full
    # trace agrees. Restoring the header allows current-code behavior to be compared
    # without falsely claiming execution under the historical installed wheel.
    sys.path.insert(0, str(EXP / 'sim'))
    sys.path.insert(0, str(ROOT))
    import ac_sim02 as sim
    cfg = read(EXP / 'config/experiment1_v16.json')
    sample = EXP / 'results/final/events_final_v16/symmetric_ZI-U_Qnone_g5_300001.jsonl.gz'
    digest(sample)
    with gzip.open(sample, 'rt') as stream:
        historical_code = json.loads(next(stream))['code']
    control_path = EXP / 'results/final/controls_final_v16_runs.jsonl.gz'
    digest(control_path)
    with gzip.open(control_path, 'rt') as stream:
        for line in stream:
            row = json.loads(line)
            if row['arm'] != 'ZI-U' or row['world'] != 'symmetric' or row['Q'] is not None or row['grid_step'] != 5:
                continue
            result = sim.run_one('symmetric', 'ZI-U', None, row['seed'])
            events = result['events']
            events[0]['code'] = historical_code
            assert sim.stream_sha(events) == row['trace_sha'], ('control trace mismatch', row['seed'])
            assert result['wealth'] == row['wealth'] and result['n_events'] == row['n_events']
            for key, value in sim.run_measures(result).items():
                if key not in row['measures']:
                    continue
                assert value == row['measures'][key] or (value is not None and row['measures'][key] is not None and math.isclose(value, row['measures'][key], abs_tol=1e-12))
            row['periods'] = len(row['periods'])
            rows.extend(measure(events, row, cfg, 'control'))
    assert sum(r['model'] == 'control' for r in rows) == 2000
    write('role_run_inputs.csv', rows)
    write('plan_provenance.csv', plans)
    (OUT / 'role_diagnostic_manifest.json').write_text(json.dumps(dict(
        inputs=inputs, checked_journals=checked, confirmatory_runs=2983, finer_grid_runs=150,
        reconstructed_control_runs=1000, control_check='Complete saved trace, after restoring historical code metadata; current-code reconstruction, not original-wheel execution',
        ascending_only=True, raw_replies_exported=False, provider_calls=0), indent=2) + '\n')
    print('Role diagnostics complete:', len(rows), 'run-role records', flush=True)


if __name__ == '__main__':
    main()
