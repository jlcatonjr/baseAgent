# The T51 turn paths: request to Kevin (2026-12-02)

For Kevin. From Jim, with Claude. This folder holds what goes with the letter
[`../letter-to-kevin-2026-12-01-t51-turn-paths.md`](../letter-to-kevin-2026-12-01-t51-turn-paths.md), so the
request and its package can be read and checked here as well as in email. The repository is private, so the links
open only when you are signed in to GitHub. The folder is on the `dev/main` branch, and reaches `main` with the next merge of `dev/main` into `main`.

## What is here

| File | What it is |
|---|---|
| [`email-2026-12-02.txt`](email-2026-12-02.txt) | The letter as the email body: the same wording, as plain text, with its table written as a list |
| [`sms-2026-12-02.txt`](sms-2026-12-02.txt) | The text message carrying the zip's SHA-256 |
| `kevin-t51-turn-paths.zip` | The package, attached to the email |
| [`package/`](package/) | The zip's contents: `run-t51-turn-paths.sh`, `exp1_turn_paths.py`, `speed.py`, `README.md` and `SHA256SUMS` |

The zip's SHA-256 is `9848d08701cc50450046849eeeb27d15846638b7f6420810bedad766d7338a43`, the hash the letter and the
text message give. `package/` holds the same five files, byte for byte.

## Running it from the repository

You can unzip the attachment, as the letter says, or run the package from this folder in a checkout of `dev/main` (or of `main`, once it is there). The runner
checks its own files against `package/SHA256SUMS` before it starts, and it writes its output to
`~/exp1-turn-paths/t51/`, which it refuses to place inside any git working tree. So the output never lands in this
repository. The command is the letter's, with the package path pointing here:

```bash
CHECKOUT=/path/to/that/run/checkout \
MODEL_DIR=/path/to/<model> \
CONFIG=experiment1_vNN.json \
PY=/path/to/that/run/checkout/.venv-exp1/bin/python \
CHECK_ONLY=1 /bin/bash -p /path/to/baseAgent/Projects/AgenticCapital/integration/kevin-t51-turn-paths-2026-12-01/package/run-t51-turn-paths.sh
```

Each model's run checkout and `CONFIG` are in the letter's table.

## Sending the files back

The return channel is unchanged by the files being here:
- Send the five `.turn_paths.json` files by email.
- Send their SHA-256 values by text, one line per file, as `<sha256>  <file name>`.
- Never commit them to this or any other repository. They are LLM-arm outcome data, and no Claude session reads them
  until a release covers them (D9).

Jim checks them against your hashes, and they go into a release whose manifest names each file and its hash.
