# Experiment 2: eight decisions before the battery freeze

**For:** Kevin. **From:** Jim, prepared with Claude, 24 November 2026. **Follows:** my note of 21 November
(`note-to-kevin-2026-11-21-plan2-read-and-x23.md` in this folder). Its five questions are still open.

Kevin,

Since my note of 21 November we've built everything for Experiment 2 that doesn't depend on your answers. It ships in baseAgent v1.3.0. The confirmatory runs can't start until v1.3.0 is released and you and I have signed the final approval. Your answers set what goes into the battery freeze, so they now set the date.

## What's built (merged on 23 November)

- **The confirmatory runner.** It has its own entry point, and a dry run that prints the plan and its hash.
  - A per-run spend cap stops a run when it is reached.
  - Every confirmatory call is checked for the reasoning contract and for who served it.
  - It refuses to start without the approval file, and that file has to be on main.
- **The reasoning-on cells.** Each cell now has its own reasoning setting. The two cells you chose on 20 November are in the configuration: the no-rules choose cards, ZI-C and ZI-U, at effort low. Whatever you decide below changes only configuration values, not code.
- **The reasoning-off check** I mentioned last time now runs on the pilot and the confirmatory runs alike.
- **Approvers.** The configuration names two: you as PI and me as operator.

## The five questions from 21 November

1. **X10.** Freeze the card as it is, which amends X10, or revise it? And the legal-question test: yes or no?
2. **X23.** Make the reasoning-on cells a registered secondary family? With which contrasts: script against rule at low, low against none, or both?
3. **Cells.** The two no-rules choose cards only, or the two rules-stated ones as well?
4. **Setting.** Low, sent explicitly? And measure Luna's default once with the battery: yes or no?
5. **The pilot's ceiling.** May I raise it, rather than split the pilot into several approvals?

The details are in the 21 November note. I've marked my own choices below. A reply such as "1 freeze, no test; 2 yes, both; 3 no-rules only; 4 low, yes; 5 raise" is all I need.

## Three new questions, from our review of the built code

6. **Complete blocks, by family (amends X17).** X17 counts a block only when every arm in it finished. With the reasoning-on cells in every block, a failure in one of them would drop that block from the primary analysis too. That would make the primary estimates depend on the secondary cells.
   - I'd count completeness separately for each family. A block counts for the primary family when the primary cells, their twins and their controls all finished, whatever happened in the reasoning-on cells.
   - The code already does this. The registration needs your amendment.
7. **A reasoning breach in a confirmatory run.** That is a reply that carries reasoning in a cell where reasoning is off.
   - In Experiment 1 we set the run aside and reran it. Our methodology review advises against that here: the runs that survive a rerun aren't a random sample, so the bias can't be measured.
   - What the code does now, and what I'd register:
     - stop on a breach, and never rerun the breached run;
     - drop that block from that cell's family only;
     - report the number of breaches for each cell;
     - if breaches pass a stated threshold (say 1% of a cell's runs), treat the treatment as not delivered and halt until you decide.
   - Your call: this rule, or Experiment 1's set-aside-and-rerun with a sensitivity analysis.
8. **The registration's cells and families.** The draft still lists eight cells and calls the reasoning-on arm exploratory. It will follow your answers to 2, 3, 6 and 7. I'll send you the revised draft to approve before the freeze.

## Not for you to decide, for your information

- **Spend caps.** Each setting gets its own cap per run, at least that setting's worst-case run, so a cap is hit only if something goes wrong, never because of what the run did. The worst cases are about $1 for a reasoning-off run and about $6.60 for a run at low. I'll set the caps at the freeze, and the approval you sign will name them.
- **Your plan 1 and plan 2 files.** My note said I'd check your figures against them. I don't have the summary and calls files from either run yet. Could you send them, or push them to a branch?

## What happens after your answers

The battery freeze, then the planning pilot (at least 10 blocks, including the reasoning-on cells), then the run counts and the final registration. After that comes the release of v1.3.0. Then you and I sign the approval, and the confirmatory runs can start.

## Housekeeping

The signed record that gives you access to the Experiment 1 defaults dataset was re-signed as part of a routine
rotation of the operator's signing keys. What's shared and the terms are unchanged; only the signing key was updated.
No action needed.

Best,
Jim
