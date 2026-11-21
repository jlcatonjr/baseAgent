# 21 November 2026: the PI reports the battery's plan 2 finished, and asks for the reasoning contrast to be registered

**Relayed:** by Jim in session, 21 November 2026. The text below is the email as received. Its attachments (the plan 2
summary `calls-b76524c4d4d2.summary.json` and the calls file `calls-b76524c4d4d2.jsonl`) are not in the repository yet;
the figures he quotes are his and are checked against them once they are. The last three paragraphs are marked in the
email as Kevin writing on his own.

---

Jim,

Plan 2 is done: the choose cards at low, plan b76524c4..., all 256 calls, exit 0 at 7:44 am Eastern after about 11 minutes, with no stops and no failed attempts. I ran it from dev/main at 16735b58 with the approval file as it came, nothing copied. The summary and the calls file are attached. I checked the calls file for a key or a local path and found neither. Thanks for the notes in the repo.

What I see, against the same two cards with reasoning off in plan 1:

Overall 234 of 256 correct, 91.4%, against 236 of 256 with reasoning off. No cap hits. 196 of the 256 replies carried reasoning, about 102 reasoning tokens each. The run cost $0.0239, against $0.0137 for the same items with reasoning off, and a call took about 2.5 seconds against 0.9.
Direction went from 21 of 32 to 32 of 32. All 11 direction misses from plan 1 on these cards are gone.
Payoff went from 30 of 32 to 32 of 32.
Legal went the other way, from 57 of 64 to 42 of 64. The 32 items whose key is "no" are right under both settings. Of the 32 whose key is "yes", Luna said yes to 25 with reasoning off and to 10 with reasoning low.
The other five types are perfect under both settings.
On the legal misses: of the 22 menu prices Luna rejected at low, 8 are prices at which the trader would lose money. Those are all the losing prices among the menu prices asked about, and it rejected every one. With reasoning off it accepted 6 of the 8. The other 14 would earn something, and I can't see a rule that separates them from the 10 gaining prices it accepted. So with reasoning on it is not answering "is this price on the menu". My guess is that it reads "a reply the card accepts" as something stricter, but these files can't show that.

So neither run looks to me like a reason to change the card. The direction misses go away with reasoning, and the legal misses may be the question more than the card. I'd like your read before I decide X10.

One more thing, on X23. The direction result makes the reasoning-on cells matter more than I allowed for. With reasoning off Luna misses which price earns most in 11 of 32 cases on the cards we register, so a reader could fairly say that by switching reasoning off we made the trader less able than it is. I'd like the paper to be able to answer that with a registered result. Could the reasoning contrast be a registered secondary comparison, with the runs per cell I already chose, and not an exploratory one? And is low the right setting for it, or should it be whatever Luna does when no reasoning setting is sent? I don't know what that default is.

Jim, this is Kevin writing on his own. I'm worried that by turning reasoning off for Luna, we've botched the result because people will say that we constrained Luna because it's intrinsically a reasoning model. Now, I know that we have discussed the contrast between reasoning and non-reasoning models, but I worry people are going to say that we let Luna operate under artificial conditions.

I'm happy to spend the money to run the simulations. I know it will delay us, but it strikes me as a pretty powerful objection. They'll say, "Well, why did you make a reasoning model not a reasoning model?" Of course, we can defend against that, but I wonder if we want to pay the price of having to defend it rather than spending some of the ample funds that we have.

Best,
Kevin
