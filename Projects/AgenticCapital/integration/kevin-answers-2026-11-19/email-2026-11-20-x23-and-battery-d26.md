# 20 November 2026: the PI's X23 choices and his D26 for the battery's first pass

**Relayed:** by Jim in session, 20 November 2026. **Recorded in:** `../remaining-items-2026-11-16/decisions.csv` (X23,
X10). The text below is the email as received.

**What followed (not part of the email).** Both plan hashes he quotes were reproduced on `dev/main` at `66d35411`.
His second flag was acted on before anything was filed: the comprehension plan now records `gate_sources`, the sha256
of the code that enforces its gate (the planning pilot's plan already did). That changes both hashes, so the two plans
he approved are superseded before any approval names them; he reruns the two dry runs (no key, no spend) and sends the
new hashes with a fresh D26 naming them (@security, 20 Nov 2026). At the same time the shared gate sources were widened
to the spend arithmetic and key reader, the transport and the cause scrubber. On his first flag: every X10 approval carries the $5 cap of the whole X10 ledger, as plan B's did.

---

Jim,

Thanks. X18 and X23 are recorded as I meant them.

My three choices for X23:

Effort: low.
Cells: the two no-rules choose cards, ZI-C and ZI-U.
Runs per cell: the same as the confirmatory cells.
The comprehension battery. From dev/main at 66d35411 the pinned drift check exits 0, with no blocking drift and the same three advisories on endpoints we never call. The dry runs print:

full battery at none: 1,056 calls, worst case $0.2191, plan_sha256 6b6712322fccc6927e31f4a283f4b076b7c5166fdc3cb4e60e8ee22c3bd83ecf
choose cards at low: 256 calls, worst case $0.5802, plan_sha256 c1722f37cec478b4df6737e452a3e95e60b4b6833d6453fd518b580562e541b7
D26: I approve both for the first pass, about $0.80 at worst together, within the $5 cap on the X10 ledger. I'd like the low run on the choose cards because the wording gets one revision, and I want that revision to see both settings.

I see the approval file names one plan at a time, so file them in whichever order suits you. I'll run each when its approval and security row are in.

My Claude read the new runner before I approved, and flagged two things in case they are useful:

The cap in an approval is checked against everything already on the X10 ledger, so a cap sized to one plan alone could stop a later run part-way. I'm assuming each approval will carry the $5 cap, as plan B's did.
The comprehension plan's hash covers the items and the settings but not the gate code. gate_sources is used only by the planning pilot's plan. I mention it in case that isn't intended.
Best,
Kevin
