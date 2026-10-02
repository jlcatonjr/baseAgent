"""Panel P of the recommendation-4 sub-study (report #16 §8; plan tmp/by-week/2026-W40/battery-rec4-framing-substudy):
240 market states from rule-only runs of the Python zi model (models/zi_traders.py, no LLM), balanced over role (buyer,
seller) and book state (empty, bid only, ask only, both): 30 per stratum. Each state gets a window of 21 consecutive
integers at a seeded random position inside its no-loss range (buyer [1, value], seller [cost, ceiling]); windows start
at 21 or above, so a reply that is an index (0..20) can never also be a listed price. No Experiment 1 state, prompt,
world or seed is used.

Run: python3 experiments/battery/framing_substudy/build_panel_P.py   (writes panel_P.json beside this file)
"""
import hashlib
import json
import pathlib
import random
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from models.zi_traders import ZIMarketModel   # noqa: E402

SEEDS = range(0, 40)           # rule-only model seeds (the pool)
PERIODS = 5
PANEL_SEED = 410031            # the draw of states and windows
PER_STRATUM = 30
WINDOW = 21
MIN_PRICE = WINDOW             # windows start at 21 or above (index/price disambiguation)
OUT = pathlib.Path(__file__).with_name('panel_P.json')


def book_state(bid, ask):
    return {(False, False): 'empty', (True, False): 'bid_only', (False, True): 'ask_only', (True, True): 'both'}[
        (bid is not None, ask is not None)]


def collect():
    pool = []
    for seed in SEEDS:
        m = ZIMarketModel(seed=seed)
        mk = m.market
        orig_bid, orig_ask = mk.submit_bid, mk.submit_ask

        def rec(agent, kind, seed=seed, mk=mk):
            bid, ask = mk.best_bid_price(), mk.best_ask_price()
            lo, hi = (1, agent.valuation) if agent.role == 'buyer' else (agent.valuation, mk.ceiling)
            pool.append(dict(source_seed=seed, role=agent.role, valuation=agent.valuation, best_bid=bid,
                             best_ask=ask, ceiling=mk.ceiling, lo=lo, hi=hi, book=book_state(bid, ask)))

        mk.submit_bid = lambda agent, price, f=orig_bid: (rec(agent, 'bid'), f(agent, price))[1]
        mk.submit_ask = lambda agent, price, f=orig_ask: (rec(agent, 'ask'), f(agent, price))[1]
        for _ in range(PERIODS):
            m.run_period()
    return pool


def main():
    pool = [s for s in collect() if s['hi'] - max(s['lo'], MIN_PRICE) + 1 >= WINDOW]
    rng = random.Random(PANEL_SEED)
    states = []
    for role in ('buyer', 'seller'):
        for book in ('empty', 'bid_only', 'ask_only', 'both'):
            stratum = [s for s in pool if s['role'] == role and s['book'] == book]
            if len(stratum) < PER_STRATUM:
                raise SystemExit(f'stratum {role}/{book} has only {len(stratum)} states')
            for s in rng.sample(stratum, PER_STRATUM):
                first = max(s['lo'], MIN_PRICE)
                w_lo = rng.randint(first, s['hi'] - WINDOW + 1)
                states.append(dict(s, w_lo=w_lo, w_hi=w_lo + WINDOW - 1))
    for i, s in enumerate(states):
        s['id'] = f'P{i:03d}'
    body = dict(panel='P', source='models/zi_traders.py rule-only', seeds=[SEEDS.start, SEEDS.stop - 1],
                periods=PERIODS, panel_seed=PANEL_SEED, window=WINDOW, min_price=MIN_PRICE,
                pool_size=len(pool), states=states)
    text = json.dumps(body, indent=1, sort_keys=True)
    OUT.write_text(text + '\n')
    print(f'{len(states)} states from a pool of {len(pool)}; sha256 {hashlib.sha256(text.encode()).hexdigest()}')


if __name__ == '__main__':
    main()
