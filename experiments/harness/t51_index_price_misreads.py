#!/usr/bin/env python3
"""T5-1: how many LLM replies may have been a menu price read as an option number (Jim's script-prompt proposal of
27 Oct 2026, section 4.4), for one or more model directories.

parse_index accepts any integer in [0, n), so a reply that gives the price 10, 15 or 20 instead of an option number is
read as option 10, 15 or 20 when the menu has more options than that, and decodes to another price without a flag. In
a shorter menu the same reply is out of range and recorded as unusable. For each model directory this tool takes the
published confirmatory runs of the directory's current cohort (each journal verified against the hash its result
records), rebuilds every decision's menu from the configuration's worlds and grid (checked against the recorded
decision), and counts, per cell:

- calls, usable replies, and the usable replies equal to a price that is also on the menu (the upper bound on misreads);
- unusable replies that were a menu price (a price given instead of an option number, caught), split by menu length;
- two rough estimates of the misreads: the short-menu price-reply rate applied to the long-menu calls, and the
  long-menu caught price replies scaled by the short-menu ratio of price replies at 10 to 20 to those at 25 or more.

It reads from each journal only the decision events' option index, reply text and decided price, prints counts as
JSON, and prints no prompt and no market measure. It writes nothing and makes no call. The menus of configurations v16
to v20 are identical (grid 10 to 110 in steps of 5, the same worlds).

    python experiments/harness/t51_index_price_misreads.py <configuration json> <model directory> [...]
"""
import collections
import hashlib
import json
import math
import os
import re
import sys

FIRST_INT = re.compile(r'^\s*(-?\d+)')


def menus(cfg):
    g = cfg['price_grid']

    def grid_menu(lo, hi):
        k0 = math.ceil((lo - g['low']) / g['step'])
        k1 = math.floor((hi - g['low']) / g['step'])
        return [g['low'] + k * g['step'] for k in range(k0, k1 + 1)]

    def options(world, unconstrained, aid):
        w = cfg['worlds'][world]
        nb = len(w['values'])
        role, val = ('buyer', w['values'][aid]) if aid < nb else ('seller', w['costs'][aid - nb])
        if unconstrained:
            return grid_menu(w['c_min'], w['v_max'])
        return grid_menu(w['c_min'], val) if role == 'buyer' else grid_menu(val, w['v_max'])
    return options


def count(d, options):
    cohort = json.load(open(os.path.join(d, 'MODEL_STATE.json'))).get('cohort')
    cells = collections.defaultdict(collections.Counter)
    runs = 0
    for fn in sorted(os.listdir(d)):
        if not fn.endswith('.result.json'):
            continue
        r = json.load(open(os.path.join(d, fn)))
        if r.get('phase') != 'confirmatory' or r.get('cohort') != cohort:
            continue
        data = open(os.path.join(d, os.path.basename(r['journal'])), 'rb').read()
        assert hashlib.sha256(data).hexdigest() == r['journal_sha'], fn
        runs += 1
        c = cells[r['cell']]
        for line in data.decode('utf-8').splitlines():
            e = json.loads(line) if line.strip() else None
            if not isinstance(e, dict) or e.get('k') != 'opp' or 'llm' not in e:
                continue
            opts = options(r['world'], r['unconstrained'], e['a'])
            n, ix = len(opts), e['llm']['ix']
            c['calls'] += 1
            c['long_menu_calls' if n > 10 else 'short_menu_calls'] += 1
            if ix is not None:
                assert opts[ix] == e['d'], (fn, e.get('oid'))
                c['usable'] += 1
                if ix in opts:
                    c['usable_equal_to_a_menu_price'] += 1
                continue
            m = FIRST_INT.match(e['llm'].get('rp') or '')
            if not m:
                c['unusable_not_an_integer'] += 1
            elif int(m.group(1)) not in opts:
                c['unusable_other_integer'] += 1
            elif n > 10:
                c['caught_price_long_menu'] += 1
            else:
                c['caught_price_short_menu_10_to_20' if int(m.group(1)) <= 20 else 'caught_price_short_menu_25_up'] += 1
    tot = collections.Counter()
    for c in cells.values():
        tot.update(c)
    short_prices = tot['caught_price_short_menu_10_to_20'] + tot['caught_price_short_menu_25_up']
    est = {}
    if tot['short_menu_calls']:
        est['rate_based'] = round(short_prices / tot['short_menu_calls'] * tot['long_menu_calls'])
    if tot['caught_price_short_menu_25_up']:
        est['ratio_based'] = round(tot['caught_price_long_menu'] * tot['caught_price_short_menu_10_to_20']
                                   / tot['caught_price_short_menu_25_up'])
    return dict(directory=os.path.basename(os.path.normpath(d)), cohort=cohort, confirmatory_runs=runs,
                total=dict(tot), upper_bound_share_of_usable=(tot['usable_equal_to_a_menu_price'] / tot['usable']
                                                              if tot['usable'] else None),
                estimated_misreads=est, by_cell={k: dict(v) for k, v in sorted(cells.items())})


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    options = menus(json.load(open(argv[1])))
    print(json.dumps(dict(what='T5-1: menu prices read as option numbers (script proposal, section 4.4)',
                          configuration=os.path.basename(argv[1]),
                          models=[count(d, options) for d in argv[2:]]), indent=1))


if __name__ == '__main__':
    main(sys.argv)
