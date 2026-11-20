# 20 November 2026: the PI's report on the reasoning pilot (plan B)

**Relayed:** by Jim in session, 20 November 2026. **Recorded in:** `../remaining-items-2026-11-16/decisions.csv` (X22).
The text below is the email as received. Its attachment, `calls-afdd668b2d14.summary.json`, is not in the repository
yet; the figures below are the PI's reading of it.

---

Jim,

Plan B is done: all 1,650 calls, exit 0 at 6:25 pm Eastern. The summary is attached.

Run notes:

My first attempt failed at call 1 because the key was pasted twice. Nothing was recorded.
The run started at 4:08 pm. It stopped twice on transport errors, both in the medium stage (medium/ziu_buyer_33/9 and medium/zic_seller_73/20), and resumed each time with no recorded call repeated.
The ledger shows 1,653 reservations, all settled, and $0.2181 committed against the $5 cap.
The script doesn't print the cause of a stop. My guess is a long reasoning call running past the timeout. I mention it because two stops in 550 medium calls would matter in the larger runs.
What I see in the summary:

Reasoning off: 536 of 550 replies were legal menu prices, no reply carried reasoning, one reply hit the 64-token cap, and a call took about 1 second.
Low and medium: every reply carried reasoning (550 of 550 each), with no cap hits at 4,096 and about 250 and 350 reasoning tokens a call.
On the choose cards Luna stays usable with reasoning on (147 and 146 of 150 against 150 of 150), at about 7 and 10 times the cost per call and 6 to 9 seconds.
Its choices on those cards change, though:
The seller with cost 73 asks 110 in 20 of 50 replies with reasoning off, 31 of 48 on low and 36 of 49 on medium.
The buyer with value 33 bids 30 in 49 of 50 replies with reasoning off. With reasoning on it bids 10 in 18 of 49 replies (low) and 9 of 47 (medium).
The unconstrained buyer picks a losing price in 5 of 50 replies with reasoning off (110 four times, 35 once) and in none of 100 with reasoning on.
On the core and code cards, legal replies fall from 96% and 98% with reasoning off to between 63% and 72% with it on. The summary doesn't say why; the reasons are in the calls file, which I haven't opened.
So reasoning changes what Luna does on the cards we plan to register, which is what I was worried about. I'd like your read before we settle X18.

Best,
Kevin
