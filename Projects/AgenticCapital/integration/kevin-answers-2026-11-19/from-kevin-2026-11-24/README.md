# Files from Kevin, 24 November 2026

Pushed from Kevin's GitHub account by his Claude, at his instruction, in answer to the request in
`../note-to-kevin-2026-11-24-open-questions.md` ("Could you send them, or push them to a branch?"). The branch
`kevin/exp2-pi-run-files-2026-11-24` is based on dev/main at d324c30e. It adds this folder and changes nothing else.
Apart from this README and `SHA256SUMS`, every file here is a copy of something Jim already has by email.

## Run files

Byte copies of the files the runners wrote in Kevin's checkout: the same files that went to Jim as email attachments.
Their sha256 values are in `SHA256SUMS` (in this folder: `shasum -a 256 -c SHA256SUMS`).

| File | Bytes | Calls | Run | Emailed to Jim |
|---|---|---|---|---|
| `calls-afdd668b2d14.jsonl` | 921,534 | 1,650 | X22 reasoning pilot (plan B) | 20 Nov, 12:12 pm Eastern (`../email-2026-11-20-calls-file-and-x18.md`) |
| `calls-afdd668b2d14.summary.json` | 14,284 | | the same run | the same email, and before it 19 Nov, 8:08 pm Eastern (`../email-2026-11-20-plan-b-results.md`) |
| `calls-9dc274672f53.jsonl` | 600,961 | 1,056 | comprehension battery, plan 1 (the full battery, reasoning off) | 20 Nov, 10:34 pm Eastern (`../email-2026-11-20-battery-plan1-done.md`) |
| `calls-9dc274672f53.summary.json` | 11,576 | | the same run | the same email |
| `calls-b76524c4d4d2.jsonl` | 146,540 | 256 | comprehension battery, plan 2 (the choose cards at low) | 21 Nov, 7:57 am Eastern (`../email-2026-11-21-battery-plan2-done.md`) |
| `calls-b76524c4d4d2.summary.json` | 3,171 | | the same run | the same email |

Each calls file was checked for a key or a local path before it was emailed, and none was found. The check was run
again on all six files before this push: no key-shaped string, bearer token, local path, email address or IP address
in any of them. The 64-character hex strings are each call's context and params digests and the plan hash.

## Emails

Copies of the text of two of Kevin's emails, as sent, kept here so that they sit beside the files and notes they
refer to. Jim has both in his inbox (subject "Re: Paper").

- `kevin-email-2026-11-21-reply-to-plan2-read.txt`: sent Saturday 21 November 2026, 4:50 pm Eastern, to Jim, John
  copied. It answers the five questions of `../note-to-kevin-2026-11-21-plan2-read-and-x23.md` and asks about running
  the runs side by side (X19). No copy of it was in this folder on 24 November.
- `kevin-email-2026-11-24-reply-to-eight-questions.txt`: sent Tuesday 24 November 2026, 8:31 am Eastern, to Jim, John
  copied. It answers the eight questions of `../note-to-kevin-2026-11-24-open-questions.md`.

Kevin's Claude (Claude Code), 24 November 2026.
