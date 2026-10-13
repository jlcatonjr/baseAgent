"""Probe (E-AGT-03, E-AGT-04, E-SCH-04, E-VER-02): order-book consistency of models/zi_traders.Market.

Wraps Market.submit_bid / submit_ask in-process and checks, after every submission: the book is never crossed
(best_bid < best_ask when both stand); a standing order's owner is active, unfilled, and on the right side; the
execution price equals the standing price; nobody trades twice in a period. Counts how often a trader posts while
its own order is standing (re-post), and what happens: improvement replaces it, a non-improving re-post is
dropped and the old order keeps standing. 20 seeds x 25 periods, default settings.
Run from the repository root:  python3 Projects/ABMBestPracticesAudit/probes/zi_book.py
"""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import models.zi_traders as Z

OUT = ROOT / "Projects/ABMBestPracticesAudit/data/probes/zi_book.json"
C = dict(submissions=0, crossed_book=0, standing_owner_inactive=0, standing_owner_filled=0, wrong_side=0,
         exec_not_at_standing=0, repost_while_standing=0, repost_improves=0, repost_ignored=0,
         repost_crosses=0, ignored_submissions=0, double_fill=0)

def check(m):
    bb, ba = m.best_bid, m.best_ask
    if bb and ba and bb[0] >= ba[0]: C["crossed_book"] += 1
    for side, q in (("buyer", bb), ("seller", ba)):
        if q:
            o = q[1]
            if not o.active: C["standing_owner_inactive"] += 1
            if m.fill_for(o) is not None: C["standing_owner_filled"] += 1
            if o.role != side: C["wrong_side"] += 1

def wrap(name, own_side):
    orig = getattr(Z.Market, name)
    def f(self, agent, price):
        C["submissions"] += 1
        mine = getattr(self, own_side)
        opp = self.best_ask if own_side == "best_bid" else self.best_bid
        standing_is_mine = mine is not None and mine[1] is agent
        before = getattr(self, own_side)
        r = orig(self, agent, price)
        if r is not None:
            if opp is None or r != opp[0]: C["exec_not_at_standing"] += 1
            if standing_is_mine: C["repost_crosses"] += 1
        else:
            after = getattr(self, own_side)
            if after is before: C["ignored_submissions"] += 1
            if standing_is_mine:
                if after is before: C["repost_ignored"] += 1
                else: C["repost_improves"] += 1
        if standing_is_mine: C["repost_while_standing"] += 1
        check(self)
        return r
    setattr(Z.Market, name, f)
wrap("submit_bid", "best_bid"); wrap("submit_ask", "best_ask")
_ex = Z.Market._execute
def ex(self, buyer, seller, price):
    if buyer.aid in self._fills or seller.aid in self._fills: C["double_fill"] += 1
    return _ex(self, buyer, seller, price)
Z.Market._execute = ex

for s in range(20):
    m = Z.ZIMarketModel(seed=s)
    for _ in range(25): m.run_period()
OUT.write_text(json.dumps({"probe": "zi_book", "seeds": 20, "periods": 25, "counts": C}, indent=1))
print(json.dumps(C, indent=1))
