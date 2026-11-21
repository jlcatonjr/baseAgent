# 20 November 2026: the PI's fresh D26 for the battery's reissued hashes

**Relayed:** by Jim in session, 20 November 2026. **Recorded in:** `../remaining-items-2026-11-16/decisions.csv` (X10).
The text below is the email as received. It answers `note-to-kevin-2026-11-20-new-hashes.md` (on `dev/main`). Both hashes match the
ones in that note, computed on the same commit.

---

Jim,

I saw your note on dev/main about the new hashes, so here they are without waiting for the email. Thanks for taking up both points.

From dev/main at 4142548f, with Python 3.11.15, the pinned drift check exits 0, with no blocking drift and the same three advisories. The dry runs print the same hashes as yours:

full battery at none: 1,056 calls, worst case $0.2191, plan_sha256 9dc274672f53bbc450650fd3ef816a85c4f4301f10af4dc133b0d891d9d114d0
choose cards at low: 256 calls, worst case $0.5802, plan_sha256 b76524c4d4d2dbddfc20d22efbe1b3b95706def5ead7035b98a4f3da99e515a0
D26: I approve both plans as named by these two hashes, about $0.80 at worst together, each approval carrying the $5 cap of the whole X10 ledger.

X23 is recorded as I chose it. I'll wait for the design and its two questions.

Best,
Kevin
