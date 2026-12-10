---
name: referee-lookup
description: "Look up the referee template catalog before writing any referee material, and run a simulated peer review of a manuscript against one journal's standards. Use when asked for a referee report, a mock or simulated review, a pre-submission review, referee personas, or a journal's refereeing standards."
---
# /referee-lookup

Follow `docs/referee-simulation-protocol.md`. The catalog's rules are in the contract,
`researchteam/referee/catalog/CONTRACT.md` (in the installed package).

1. **Standing first.** Ask the requester which applies to the manuscript: their own work, shared with the authors'
   permission, a preprint or published paper, or held as an invited referee. Do not answer for them and do not
   infer it from the file. Record their answer with `researchteam referee attest <run-folder> --manuscript <file>
   --status <status> --statement '<their words>'`. Pass their words as one single-quoted argument, with any
   single quote in them written as `'\''`, so that the shell expands nothing in them. If the manuscript is held
   under a reviewer's duty, or the status is unknown, stop: it is not reviewed.
2. **Look before building.** Run
   `researchteam referee lookup --journal "<name>" --issn <issn> --publisher "<name>" --field "<field>"`
   and copy the result into the run's plan. Use every layer it finds.
3. **Never substitute.** If L3 is missing, build that journal's standards. Do not use another journal's.
4. **Refresh what is stale.** Fetch the pages again, show the user what changed, and register the new version.
5. **Build only what is missing**, by the two procedures in the protocol, with a source and a date for every
   statement about a journal or a publisher.
6. **Save with `researchteam referee register <folder>`.** Never write into a template store directly. If the
   command exits 3, it needs the user's answer: show them the differences it printed and the three choices (keep,
   replace, save as a new id) in the selection interface, then run it again with `--answer` and `--diff-sha256`.
   Never pass an answer the user did not give.
7. **Run the review** by the protocol: fix the prompts in `inputs/run-prompts.md`, `researchteam referee hash`,
   then launch every role with the text `researchteam referee prompt` prints. Record every deviation.
8. **Label every output as a simulation.** It is never pasted into a journal's review system.

The run folder holds a manuscript: keep it outside every repository or in an ignored path. The human referee
archive of a user (reports and manuscripts they received as an invited referee) is never opened.

If `researchteam referee` is not a command of the installed researchteam, say so and stop. Do not improvise a
catalog.
