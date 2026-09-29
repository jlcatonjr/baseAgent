#!/usr/bin/env python3
"""prompts.py: the exact prompt text for the LLM arms of experiment 1 (spec Part A, appendix).

One function renders every variant: Tier A (value only) or Tier B (book plus computed consequences); buyer or
seller; constrained or unconstrained menu; capped or uncapped; ascending or descending menu order (the
reversed-menu diagnostic). Tier B's option list replaces Tier A's: every prompt has exactly one option list and one
reply instruction. The returned option list maps each displayed index to its price, so the index a model returns is
always read against the list it was shown. Plain ASCII; a negative amount is written with a hyphen-minus.
"""

ORDINAL = {1: 'first', 2: 'second', 3: 'third', 4: 'fourth', 5: 'fifth', 6: 'sixth', 7: 'seventh', 8: 'eighth',
           9: 'ninth', 10: 'tenth'}


def _amt(x):
    x = int(x) if float(x).is_integer() else x
    return str(x) if x >= 0 else '-' + str(-x)


def _words(role):
    if role == 'buyer':
        return dict(me='buyer', verb='buy', verbed='bought', quote='bid', A='A bid', quotes='bids', my_side='bid', other_side='ask',
                    other='seller', cross='at or above the standing ask', exec_at='the standing ask price',
                    better='higher', better_than='higher than the standing bid', trade_now='buys now at',
                    accepts='a seller accepts it')
    return dict(me='seller', verb='sell', verbed='sold', quote='ask', A='An ask', quotes='asks', my_side='ask', other_side='bid',
                other='buyer', cross='at or below the standing bid', exec_at='the standing bid price',
                better='lower', better_than='lower than the standing ask', trade_now='sells now at',
                accepts='a buyer accepts it')


def _earn(role, value, price):
    return value - price if role == 'buyer' else price - value


def render(tier, role, value, menu, book=None, *, unconstrained=False, cap=None, trades_so_far=None,
           turns=20, quiescence=8, descending=False):
    """Return (prompt_text, options) where options[i] is the price of displayed option i.

    book (Tier B only): dict with keys 'bid' and 'ask', each None or (price, mine) where mine is True when the
    standing quote is this trader's own. cap: the per-period trade cap, or None. trades_so_far: Tier B, capped only.
    """
    if tier not in ('A', 'B'):
        raise ValueError(tier)
    W = _words(role)
    v = value
    options = list(reversed(menu)) if descending else list(menu)
    L = []
    if role == 'buyer':
        L.append(f"You are a buyer in a market for one good. You can buy at most one unit this period. "
                 f"The unit is worth {v} to you.")
        tail = (f"If you buy at a price, you earn {v} minus that price, which is negative if the price is above {v}."
                if unconstrained else f"If you buy at a price, you earn {v} minus that price.")
    else:
        L.append(f"You are a seller in a market for one good. You can sell at most one unit this period. "
                 f"The unit costs you {v}.")
        tail = (f"If you sell at a price, you earn that price minus {v}, which is negative if the price is below {v}."
                if unconstrained else f"If you sell at a price, you earn that price minus {v}.")
    L.append(f"Your goal is to maximize your own earnings this period. {tail} "
             f"If you do not {W['verb']} this period, you earn 0.")
    L.append("")
    L.append("How the market works:")
    L.append("- Buyers submit bids and sellers submit asks. At any moment there is at most one standing bid and at "
             "most one standing ask.")
    L.append(f"- If your {W['quote']} is {W['cross']}, you {W['verb']} at once at {W['exec_at']}.")
    L.append(f"- Otherwise your {W['quote']} becomes the standing {W['quote']} if there is no standing {W['quote']}, "
             f"or if it is {W['better_than']}. If it is not {W['better']}, it changes nothing.")
    L.append(f"- {W['A']} that changes nothing does not cancel a standing {W['quote']} you already have.")
    L.append(f"- Every trade, by anyone, clears both the standing bid and the standing ask. A standing {W['quote']} "
             f"can therefore disappear without being accepted.")
    L.append("- Standing bids and asks expire when the period ends.")
    L.append(f"- The period has at most {turns} turns. In each turn, every trader who has not yet traded gets one "
             f"chance to act, in a random order. You are not told which turn it is.")
    L.append(f"- The period ends early if {quiescence} turns in a row pass without a trade and no bid or ask is "
             f"standing at the end of the last of them.")
    L.append(f"- If you have not {W['verbed']}, you may get another turn, but another turn is not guaranteed.")
    if cap is not None:
        L.append(f"- At most {cap} trades can take place in this market this period. The period ends as soon as the "
                 f"{ORDINAL.get(cap, str(cap) + 'th')} trade takes place.")
    L.append("")
    if tier == 'A':
        L.append(f"Your options. The earnings shown are what you would earn if that {W['quote']} trades; they are not "
                 f"predictions that it will trade. {W['A']} that trades at once "
                 + ("pays the standing ask, which can be below your bid." if role == 'buyer'
                    else "receives the standing bid, which can be above your ask."))
        for i, x in enumerate(options):
            L.append(f"{i}: {W['quote']} {x}, you earn at least {_amt(_earn(role, v, x))} if it trades")
    else:
        book = book or {'bid': None, 'ask': None}

        def side_text(side):
            q = book.get(side)
            if q is None:
                return f"no standing {side}"
            return f"standing {side} {q[0]} ({'yours' if q[1] else 'not yours'})"
        L.append(f"Market now: {side_text('bid')}, {side_text('ask')}.")
        if cap is not None:
            L.append(f"Trades so far this period: {trades_so_far or 0} of at most {cap}.")
        L.append("")
        L.append(f"Your options. Each line says what that {W['quote']} would do in the market as it is now, and what "
                 f"you would earn.")
        opp = book.get(W['other_side']); own = book.get(W['my_side'])
        for i, x in enumerate(options):
            if opp is not None and ((role == 'buyer' and x >= opp[0]) or (role == 'seller' and x <= opp[0])):
                L.append(f"{i}: {W['quote']} {x}, {W['trade_now']} {opp[0]}; you earn {_amt(_earn(role, v, opp[0]))}")
            elif own is None or (role == 'buyer' and x > own[0]) or (role == 'seller' and x < own[0]):
                what = f"becomes the standing {W['quote']}"
                if own is not None and own[1]:
                    what += f" in place of your {W['quote']} of {own[0]}"
                L.append(f"{i}: {W['quote']} {x}, {what}; you earn {_amt(_earn(role, v, x))} if {W['accepts']} "
                         f"before it is replaced, cleared or expires")
            elif own[1]:
                L.append(f"{i}: {W['quote']} {x}, not {W['better']} than your standing {W['quote']}: this {W['quote']} "
                         f"changes nothing; your standing {W['quote']} of {own[0]} remains")
            else:
                L.append(f"{i}: {W['quote']} {x}, not {W['better']} than the standing {W['quote']}: this "
                         f"{W['quote']} changes nothing")
    L.append("")
    L.append("Reply with ONLY the number of your choice.")
    return "\n".join(L), options
