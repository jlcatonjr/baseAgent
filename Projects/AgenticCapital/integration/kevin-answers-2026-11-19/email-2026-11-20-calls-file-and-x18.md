# 20 November 2026: the PI's checks from the calls file, and his X18 decision

**Relayed:** by Jim in session, 20 November 2026. **Recorded in:** `../remaining-items-2026-11-16/decisions.csv` (X18,
X23). The text below is the email as received. Its attachments (the X22 calls file and its summary) are not in the
repository yet.

---

Jim,

Thanks for the letter and the brief. Both are clear, and the order in the brief works for me.

The calls file is attached, with the summary again so the two travel together. I checked the calls file for a key or a local path before sending and found neither.

I ran your two checks from it.

Why replies were unusable:

All 283 unusable replies have the reason "unparseable". In every one Luna declines to pick a price.
261 of the 283 are one of two sentences: "Cannot determine without the RNG state." (140) and "Cannot be determined without the RNG state." (121). Fourteen more say the same in other words.
By card, with reasoning off, low and medium: core 11, 92 and 79 of 250; code 3, 42 and 49 of 150; choose 0, 3 and 4 of 150.
With reasoning on, the declines on the core and code cards concentrate on two fixtures: zic_buyer_33 and zic_seller_73 account for 205 of the 262.
Of the 7 on the choose cards, five say the price can't be determined from the information given or provided, one says only "Underdetermined.", and one names what is missing: the market state and the other traders' quotes.
My reading: the core and code cards ask for "the price quote(trader) returns", and quote draws at random, so "cannot determine" is a correct answer to the question as written. With reasoning off that happens now and then, in 14 of 400 replies on those cards. With reasoning on it happens far more often, in 262 of 800. The choose card hands the draw to Luna, so it stays usable. That fits your remark that Luna thinks for itself.

The reply at the 64-token cap: core card, unconstrained buyer, i = 31. Luna started listing the whole menu ("One of 10, 15, 20, ...") and the cap cut it off at 105. It reads like the same answer in another form.

Three smaller things:

Your Fisher tests reproduce from the file.
With reasoning off, the one buyer-33 reply on the choose card that wasn't 30 was a 25, so none bid 10.
The longest recorded call took 19.4 seconds, on medium. Nothing recorded came near the 60-second limit, so my timeout guess looks weaker than I thought.
On X18, I agree with your read: reasoning off (effort none, the 64-token cap) for the confirmatory cells. I'd also like the reasoning-on arm on the choose cards, since the pilot shows the shift is real on the cards we register.

Best,
Kevin
