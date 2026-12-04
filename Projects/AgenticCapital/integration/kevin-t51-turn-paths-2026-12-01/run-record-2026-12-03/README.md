# T51 turn-path run of 3 December 2026: the run record

The record of Kevin Vallier's run of the T51 turn-path package (`../kevin-t51-turn-paths.zip`, SHA-256
`9848d08701cc50450046849eeeb27d15846638b7f6420810bedad766d7338a43`). The method note's §5.3 asks for a run's console
log and the SHA-256 of each file written to be committed by 10 December. With them committed, baseAgent assesses the run as the
writing of the files, not a counted read: an assessment adopted by James Caton on 4 December and pending the other
authors' and agenticStats' review. The turn-path files themselves are not here: they are LLM-arm outcome data, and stay out of every
repository until a release covers them.

## Files

- `t51-console-output-2026-12-03.txt`: the console output of the one call of the wrapper, as Kevin sent it on 4
  December. Standard error was empty.
- `run_all_five.sh`: the wrapper Kevin's Claude wrote. It calls the package's `run-t51-turn-paths.sh` ten times: first
  `CHECK_ONLY=1` for each of the five models, then once more for each to write its file.

In both files the Mac's home directory is masked as `~` (rule S-8, no home paths in tracked files). Nothing else is
changed. In `run_all_five.sh` the masked line `T="~/Desktop/TSE_Sim"` keeps the `~` inside quotes, which
bash does not expand, so the committed copy is a record, not a runnable script. SHA-256 of the text as received, before masking, as it reached baseAgent's session (attachment bytes not
compared):

- `t51-console-output-2026-12-03.txt`: `9d04fc0733d2cfaae14196ee3f5c180fa7f768968bd49a66780a08388eaf1ab7`
- `run_all_five.sh`: `cc86a668c452fcff74c55a3a31e0c9e80fdde1d883b240e05b8c0e8a914994c8`

## The five files

The hash lines in the log equal those Kevin texted. James Caton stored the five files unopened and verified them by
hashing only, on 3 December (baseAgent's daily summary, `2ec2de02`):

| Model folder | Runs | SHA-256 |
|---|---|---|
| gpt-4o-mini | 770 | `a9fafbcbb3d80aafb36c35e49a4eca2c93a76aab5ac9e4e27b64ff9ecbca7170` |
| jev-1.13 | 940 | `4625ce71a432d18c18dcaed88cf8f7b22ded091ad15025de2321391434d47822` |
| gemma-4-31b-it-deepinfra | 672 | `41a3e4e379c9a3b9375544d94d15a111ff44a809ba998641d0229c59e7e88d24` |
| gemini-3.1-flash-lite | 801 | `68ec5fa869320ca3140763e58d9ce7686e68efd23ca5b5227ed8325564a8fc6b` |
| gpt-6-luna | 740 | `c358b4fe110600633eb464b24f6dab685b89dc59183dee48b9301e9c4c6ea74c` |

The run counts are those the writer printed. They match the published counts, by Kevin's report.

## Kevin Vallier's statement

Self-reported. Written by Kevin's Claude for Kevin, sent 4 December 2026:

- **When.** One run, on 3 December, between 23:29 and 23:35 Central European Time (22:29 to 22:35 UTC). The output
  folder was created at 23:29:46 and the last file was written at 23:34:41. Nothing ran before 3 December, and there
  was no test or earlier attempt: the package was installed on the Mac that afternoon, and the output folder did not
  exist before the run.
- **Where, and who.** On Kevin's Mac, and no one else ran it. Kevin typed the command himself. His Claude installed
  the package, read the script as text and checked the wrapper's syntax, but never ran the script.
- **No failure.** No run failed, and none was repeated.
- **Where the command was typed.** Kevin typed it at the shell prompt inside the Claude desktop app (a `!` line in
  his Claude session), not in the Terminal app. That contradicts the wrapper's own header comment. In that shell
  neither `CLAUDECODE` nor `CLAUDE_CODE_ENTRYPOINT` was set, so the package's guard did not stop it. The console
  text was captured in that session. By Kevin's account, the session saw only what the log shows (the checks, the
  run counts and the hashes), and no session has opened the five files.
- **Copies.** Kevin's copies are kept unopened:
  - the five files on his Mac;
  - the sent email;
  - a read-back of the email's draft, checked by a script that printed only names, sizes and SHA-256.

## Assessment (baseAgent, 4 December 2026; adopted by James Caton, pending review)

- **What the log shows.** Per model, each successful run shows only:
  - the driver identity;
  - "checks passed";
  - the output path;
  - the writer's `{"written", "runs", "kind"}` line;
  - the file's SHA-256;
  - the package's reminder to keep the file out of every repository.

  No statistic and no value of any run appears; the run counts are the published counts. The run therefore meets the
  §5.3 conditions for the writing of the files: the pinned package, unmodified (the wrapper only calls it), every
  run successful, and its console log and hashes committed here by 10 December.
- **Two further facts weighing against the assessment.**
  - The wrapper's last step asked for the hash lines to be pasted into the AI session.
  - Kevin's assistant chose the wrapper's inputs (checkouts, model folders, configurations) from the released
    `results/t51/README.md`, which is outcome knowledge, not a counted read. For two models the checkout and the
    model folder are different worktrees.
- **Going forward.** From 4 December a writer run qualifies only outside any AI-assistant session, or with that
  session's whole transcript committed (James Caton).
- **The guard gap.** The package's agent-session guard does not detect the Claude desktop app's shell. Here a person
  typed the command, and the only output the session saw was the log. The next version of the package should also
  refuse that shell.
- **What the method note quoted.** D2 §5.3's quotation of the writer's output covers `exp1_turn_paths.py` only. The
  package's shell script adds the driver-identity, "checks passed", SHA-256 and reminder lines shown above.
