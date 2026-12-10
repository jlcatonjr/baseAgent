#!/usr/bin/env python3
"""Render the golden prompt set (sim/golden/*.txt): one file per declared prompt state. The tests compare the
renderer against these files, and the spec appendix prints them verbatim, so the text in the spec is the text the
models receive. Run with --write to (re)generate after a deliberate template change."""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import prompts as PR

CFG = json.load(open(os.path.join(os.path.dirname(HERE), 'config', 'experiment1_v15.json')))
G = CFG['price_grid']
T, K = CFG['quote_turns_per_period'], CFG['quiescence_ticks']


def menu(lo, hi, step=5):
    return [x for x in range(G['low'], G['high'] + 1, step) if lo <= x <= hi]


BUY_C = menu(10, 103); SELL_C = menu(31, 110); ALL = menu(10, 110)
STATES = {
    'A_buyer': dict(tier='A', role='buyer', value=103, menu=BUY_C),
    'A_seller': dict(tier='A', role='seller', value=31, menu=SELL_C),
    'A_buyer_unconstrained': dict(tier='A', role='buyer', value=103, menu=ALL, unconstrained=True),
    'A_buyer_capped': dict(tier='A', role='buyer', value=103, menu=BUY_C, cap=5),
    'B_buyer_empty_book': dict(tier='B', role='buyer', value=103, menu=BUY_C, book={'bid': None, 'ask': None}),
    'B_buyer_bid_and_ask': dict(tier='B', role='buyer', value=103, menu=BUY_C,
                                book={'bid': (55, False), 'ask': (70, False)}),
    'B_buyer_own_bid': dict(tier='B', role='buyer', value=103, menu=BUY_C, book={'bid': (55, True), 'ask': (70, False)}),
    'B_buyer_ask_only': dict(tier='B', role='buyer', value=103, menu=BUY_C, book={'bid': None, 'ask': (70, False)}),
    'B_seller_bid_and_ask': dict(tier='B', role='seller', value=31, menu=SELL_C,
                                 book={'bid': (55, False), 'ask': (70, False)}),
    'B_seller_own_ask': dict(tier='B', role='seller', value=31, menu=SELL_C, book={'bid': (55, False), 'ask': (70, True)}),
    'B_buyer_unconstrained': dict(tier='B', role='buyer', value=103, menu=ALL, unconstrained=True,
                                  book={'bid': (55, False), 'ask': (70, False)}),
    'B_seller_unconstrained_bid_only': dict(tier='B', role='seller', value=31, menu=ALL, unconstrained=True,
                                            book={'bid': (25, False), 'ask': None}),
    'B_buyer_capped': dict(tier='B', role='buyer', value=103, menu=BUY_C, cap=5, trades_so_far=2,
                           book={'bid': (55, False), 'ask': None}),
    'B_buyer_descending': dict(tier='B', role='buyer', value=103, menu=BUY_C, descending=True,
                               book={'bid': (55, False), 'ask': (70, False)}),
}


def render_state(s):
    s = dict(s)
    return PR.render(s.pop('tier'), s.pop('role'), s.pop('value'), s.pop('menu'), s.pop('book', None),
                     turns=T, quiescence=K, **s)


if __name__ == '__main__':
    out = os.path.join(HERE, 'golden'); os.makedirs(out, exist_ok=True)
    if '--write' not in sys.argv:
        sys.exit('pass --write to regenerate the golden prompts')
    for name, s in STATES.items():
        text, options = render_state(s)
        open(os.path.join(out, name + '.txt'), 'w').write(text + '\n')
    print('wrote', len(STATES), 'golden prompts to', out)
