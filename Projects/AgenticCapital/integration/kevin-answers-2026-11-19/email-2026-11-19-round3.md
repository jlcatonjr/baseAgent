# Round 3, 19 November 2026: the PI's reply to the letter on the state of the model

**Relayed:** by Jim in session, 19 November 2026. **Recorded in:** `../remaining-items-2026-11-16/decisions.csv`.
The text below is the email as received.

---

Jim,

Thanks. Two answers and two notes.

1. Yes, your reading is right: the code card is a pilot comparison, not registered cells.
2. Yes, please extend the pilot with the three cda.zi.code fixtures. D26: I approve the larger plan: the 1,200 calls as approved plus the three cda.zi.code fixtures at the same three settings and caps, 450 more calls, worst case about $2.46 in all, within the $5 cap.

The drift check. The dry run printed the right plan_sha256 (ffe50a38...), but check_snapshot_drift.py exits 1 for Luna: three blocking drifts, the Amazon Bedrock us-east-1 and the Azure eu and us endpoints went from served to absent (they are now listed as amazon-bedrock/global and azure), and one advisory, the openai endpoint's status went from 0 to -5. When I checked, that endpoint showed 23% uptime over the last 30 minutes. Our calls go to OpenAI only, so the first three shouldn't touch them, but it's your gate: do you want to re-freeze the snapshot, or hold?

The release. Your note says v1.2.0 goes out today and the battery can start after it; the letter says the release waits on the production driver, the frozen wording and the counts. Which should I plan on?

Best,
Kevin
