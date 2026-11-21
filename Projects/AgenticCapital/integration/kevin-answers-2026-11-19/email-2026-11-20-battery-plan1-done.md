# 20 November 2026: the PI reports the battery's plan 1 finished

**Relayed:** by Jim in session, 20 November 2026. The text below is the email as received. Its attachments (the plan 1
summary `calls-9dc274672f53.summary.json` and the calls file `calls-9dc274672f53.jsonl`) are not in the repository yet;
the figures he quotes are his and are checked against them once they are.

---

Jim,

The first battery run is done: the full battery with reasoning off, plan 9dc27467..., all 1,056 calls, exit 0 at 9:54 pm Eastern after about 15 minutes, with no stops and no failed attempts. The summary and the calls file are attached. I checked the calls file for a key or a local path and found neither.

One thing about how I ran it. The approval was on main but not yet on dev/main, so I copied main's file into my checkout of dev/main at 4142548f before running. The runner's check against main's copy passed. Tell me if you would rather I wait for the sync next time.

What I see:

Overall 979 of 1,056 correct, 92.7%, against 35.1% for a uniform guess. No cap hits, no reply carried reasoning, and the run cost $0.0455.
Five question types were perfect on every card that asks them: decides, early_end, reset, trade_price and turns. Payoff was 141 of 144 and legal 274 of 288.
The weak type is direction: 84 of 144, 58.3%, against a 7.5% guess. By card: cda.zi 8 of 16, choose 8, choose with rules 13, code 8, code with rules 9, neutral choose 11, neutral code 10, reversed choose 8, reversed code 9.
Most of the direction misses follow one pattern. In 43 of the 60 the reply is the menu price just inside the trader's own value or cost. On the choose card, for example, the constrained buyers with values 58, 64 and 91 answered 55, 60 and 90, the top of their menus, where the key is 10. That matches how Luna bid with reasoning off in the pilot. The other 17 are scattered, 10 of them from the unconstrained sellers.
The 14 legal misses are all "no" where the key is "yes".
I'd like to see the choose cards at low before deciding anything about the wording. I'm ready to run plan 2 when its approval is in.

Best,
Kevin
