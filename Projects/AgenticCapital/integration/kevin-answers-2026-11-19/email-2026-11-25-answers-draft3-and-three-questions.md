# Kevin's email of 25 November 2026: answers to registration draft 3 (items 1-15) and to A-C, and four more points

**Source.** Email from Kevin Vallier (the PI) to Jim, answering `note-to-kevin-2026-11-25-registration-draft3.md`
(items 1-15) and `message-to-kevin-2026-11-25-three-questions.md` (A-C). Pasted by Jim in the Experiment 2 lane's
session on 25 November 2026. Recorded verbatim below.

---

Thanks to you and the team. My answers, in your form, with notes where I add something.

A (b), three repeats on the choose cards. B (a), include. C (a), the choose cards with and without the stated rules.

1 a   2 a   3 a   4 a   5 accept, with two changes   6 accept   7 see below   8 unit a, effect b
9 a, with a correction   10 confirm   11 accept, with one addition   12 none
13 accept, with two additions   15 judge b, level b

5. The paired t-test on the per-block differences with 98.75% intervals is right. For the robustness check I'd prefer a sign-flip permutation test on the mean paired difference to the Wilcoxon test: it tests the same mean, and it handles ties and zero variance on its own. For LU-0 and LU-0-M, please register the paired test against ZI-U's own run in each block, not the constant 0.0735. If ZI-U is constant the two are the same test, and if it isn't on some seed, the paired test is still right.

7. Resume from the journal, never rerun. I'd allow up to three resumes, each after a pause, since a resume repeats no call and redraws nothing, and a resume right after an outage will often fail again. The pauses have to fit within the drain's limit. After that the run is lost, its block leaves only the families that need it, and losses are reported by cell and cause.

8. The share of a cell's runs breached, since a breach costs a run. An undelivered cell's contrasts are reported and flagged, and not counted as confirmatory findings.

9. As my Claude reads run_blocks (lines 736 to 742 and 763 to 765), a fault calls a full stop, so every block in flight counts for no family, not only the fault's block. Please register it that way, next to the X19 quote, which can stay as it is.

11. Add that the log says whether each departure was found before or after any outcome data from the affected cells were seen.

12. None, with the reason stated: the question is Luna against its rule in one fixed market.

13. Please fix the upper bound's confidence level now, and allow for expected losses. And say whether a reasoning-on contrast may set the count for all twelve cells.

15. A number fixed now, so the pilot's results can't steer the cut: drop the rules-stated pair if the pilot's times put the confirmatory runs with all four medium cells past four weeks at the clean level. And 2.5% each, since the pair would go before any confirmatory data.

Four other things.

Speed. I'd like the pilot and the confirmatory runs to go as fast as they can while staying reliable: at the highest level the probe shows clean, up to 48, with enough blocks in flight to keep that many runs busy. With four medium runs to a block, that is the level divided by four, so twelve blocks at 48. The configuration's bound of four blocks would hold a level of 48 to about 16 runs for most of each block, since once a block's reasoning-off runs finish only its medium runs are left. Could the bound go up, and the probe test the level as it would really run? How many blocks to keep in flight is your call; I know a full stop loses every block in flight.

The pilot's worst case. My Claude could trace $363 for ten blocks (DESIGN.md in exp2-x23-reasoning-arm, section 6: $36.32 a block), not the $327 in section 11 of the draft. If $363 is right, ten blocks are above the $350 ceiling.

The medium cells. Nothing in the draft says what happens if a medium reply carries no reasoning. The secondary family may need its own undelivered rule.

The probe. Before I approve its plan, three things I'd like it to do. Hold each level for a set time, starting new runs as others end, since one-period runs started once may fall away within minutes and leave a stage mostly below its level. Load the provider with the pilot's mix, eight reasoning-off runs to four at medium, since four medium cells and LC-0 send fewer requests a minute than the pilot will. And retest a failing stage once before it caps the level for good, and say what happens if the first stage fails.

Best,
Kevin
