#!/usr/bin/env python3
"""X11: index misreads among price replies (offline; prototype of 19 November 2026; no model calls).

Experiment 2's reply is a price checked against the trader's menu (the PI's decision of 27 October). A model that
meant an index can still give a legal price: on the grid 10..110 step 5 the prices 10, 15 and 20 are also valid
indices of a menu with more than 10, 15 or 20 entries. X11 (the operator's engineering item) reports, per arm, model
and role, the share of usable replies that are a menu price which is also a valid index of that menu.

The PI's note (19 November): 10, 15 and 20 are also the lowest bids a buyer can make, so for buyers the share is an
UPPER BOUND on misreads, not a count. Every buyer row is labelled so (`bound: "upper"`). Seller rows are labelled
`bound: "upper"` too when the seller's menu holds such a price, since a low ask is a legal choice as well; with the
run world's costs (10..108) only the lowest-cost sellers' menus do.

Input: JSONL, one record per decision with `arm`, `model`, `role` ("buyer"/"seller"), `menu` (the card's menu, in the
order shown) and `value` (the usable reply, or null for an unusable one). Output: JSON rows.

Usage:  python experiments/exp2/index_misreads.py DECISIONS.jsonl
"""
from __future__ import annotations

import collections
import json
import sys


def could_be_index(value, menu) -> bool:
    """A usable price that is also a valid index of the menu shown (0 <= value < len(menu))."""
    return isinstance(value, int) and not isinstance(value, bool) and value in menu and 0 <= value < len(menu)


def misread_table(records) -> list[dict]:
    groups = collections.defaultdict(lambda: dict(decisions=0, usable=0, index_like=0, menus_with_index_prices=0))
    for r in records:
        if r.get("role") not in ("buyer", "seller"):
            raise ValueError(f"role must be buyer or seller: {r!r}")
        g = groups[(r["arm"], r["model"], r["role"])]
        g["decisions"] += 1
        menu = list(r["menu"])
        if any(could_be_index(p, menu) for p in menu):
            g["menus_with_index_prices"] += 1
        v = r.get("value")
        if v is None:
            continue
        if v not in menu:
            raise ValueError(f"a usable reply must be a menu price: {r!r}")
        g["usable"] += 1
        g["index_like"] += could_be_index(v, menu)
    rows = []
    for (arm, model, role), g in sorted(groups.items()):
        rows.append(dict(arm=arm, model=model, role=role, **g,
                         index_like_share=(g["index_like"] / g["usable"]) if g["usable"] else None,
                         bound="upper",
                         note=("buyer: 10, 15 and 20 are also the lowest bids, so this bounds misreads from above"
                               if role == "buyer" else
                               "seller: a low ask is a legal choice too, so this bounds misreads from above")))
    return rows


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print(__doc__.split("\n\n")[-1], file=sys.stderr)
        return 2
    with open(argv[0]) as f:
        records = [json.loads(line) for line in f if line.strip()]
    json.dump(misread_table(records), sys.stdout, indent=1)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
