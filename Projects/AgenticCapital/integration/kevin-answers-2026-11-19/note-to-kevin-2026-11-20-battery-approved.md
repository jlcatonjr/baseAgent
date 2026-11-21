# The battery's first pass is approved: how to run it

**For:** Kevin. **From:** Jim, prepared with Claude, 20 November 2026. **Answers:** your email of 20 November with the
new hashes (`email-2026-11-20-new-hashes-d26.md` in this folder).

Kevin,

Thanks. Your hashes match ours. Both runs are approved and `@security` has passed both.

## What's filed

- **Plan 1, the full battery at `none`** (`9dc27467…`, 1,056 calls, worst case $0.2191). The approval
  `Projects/AgenticCapital/experiment2/approvals/X10-comprehension.json` names it, with the $5 cap of the whole X10
  ledger. It is on `main`, and on `dev/main` since the commit that carries this note.
- **Plan 2, the choose cards at `low`** (`b76524c4…`, 256 calls, worst case $0.5802). Its `@security` row is on
  `main`, but the approval file names one plan at a time. I'll replace the file with plan 2 once you tell me plan 1 is
  done.

## Running plan 1

From `dev/main` at the commit that carries this note, in a terminal:

```
git fetch origin && git checkout origin/dev/main
python experiments/harness/check_snapshot_drift.py --pinned openai/gpt-6-luna      # must exit 0, right before --live
python experiments/exp2/comprehension_pilot.py --setting none                       # dry run: must print 9dc27467...
python experiments/exp2/comprehension_pilot.py --setting none --live
```

If it stops, the same `--live` command resumes it without repeating a call. The stop's cause is printed and logged in
`tmp/exp2-comprehension/failures-9dc274672f53.jsonl`.

**Send back:** `tmp/exp2-comprehension/calls-9dc274672f53.summary.json` and the calls file beside it, and tell me it
finished.

## Then plan 2

Once plan 1 is finished (or you decide to abandon it), I replace the approval file with plan 2 on `main` and sync it to
`dev/main`. After that, plan 1 can't be resumed. Then run the same steps with `--setting low --seam cda.zi.choose`; its
dry run must print `b76524c4…`. Please don't start plan 2 while plan 1 is running or paused.

Both plans share the X10 ledger's $5 cap with the rerun after the wording revision. Together they can spend at most
$0.80, so the rerun keeps at least $4.20.

## X23

I'm writing the design now, with the two questions (a pilot block for the `low` cells, and the spend ceiling).

Best,
Jim
