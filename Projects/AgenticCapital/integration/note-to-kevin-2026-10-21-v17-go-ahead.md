# Note to Kevin, 21 October 2026: go ahead with gemini-3.1-flash-lite (v17), start to finish

Hi Kevin,

v17 is on `main` (PR #189, merged as `46dae22`), and baseAgent 0.2.4 is released. I've approved your remaining work in
advance, so you can carry it through to execution without waiting for me. My words, 21 October:

> "i approve kevin's work ahead of time. Just let him carry out the remainder and begin execution"

The security review gave the execution verdict for v17 (scope `exp1-t51-v17-step12-execution`). It is a **conditional
pass**: no further review is needed as long as every value below matches, and the stop rules hold.

## The sequence

1. **Build the second environment:** `scripts/kevin-setup-v17-environment.sh`, as in my earlier note, with your run
   checkout's absolute path. First check the script itself: `shasum -a 256` must give
   `cbb239dfca92fcc7b56b347f28e164d3ccdc3a6478d1327b049ec369bd6bbfd2`. The script checks that tag `v0.2.4` carries a good
   signature by the release key (`SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM`) and stops if it doesn't. It must
   end with these four values, exactly:

   | | |
   |---|---|
   | config_sha256 | `9a929f75e780f7985687b26f84744b34d1811657a200123fd479925bc30344f0` |
   | simulation_code | `37ed873c55307d8f8bf553ec1ef852048c53367a844dbf0bd0aeb489445ad3e3` |
   | framework commit | `8ebf49aaa537e5647b744afbd959275fc2e20166` (tag `v0.2.4`) |
   | wheel sha256 | `360fb93e702690f721a3ce9d675ccf181d944f0b11ad832cebe21368c44d6d62` |

2. **Write the approval file,** in the v17 worktree, at
   `Projects/AgenticCapital/experiment1/plan/T5-1-APPROVED-v17.json`. Use exactly this content, with your date (both
   places marked `<YYYY-MM-DD>`) and your own basis wording if you prefer:

   ```json
   {
     "item": "T5-1",
     "config_sha256": "9a929f75e780f7985687b26f84744b34d1811657a200123fd479925bc30344f0",
     "framework_commit": "8ebf49aaa537e5647b744afbd959275fc2e20166",
     "wheel_sha256": "360fb93e702690f721a3ce9d675ccf181d944f0b11ad832cebe21368c44d6d62",
     "simulation_code": "37ed873c55307d8f8bf553ec1ef852048c53367a844dbf0bd0aeb489445ad3e3",
     "date": "<YYYY-MM-DD>",
     "approvers": [
       {
         "name": "Kevin Vallier",
         "date": "<YYYY-MM-DD>",
         "basis": "confirmed the four values printed by kevin-setup-v17-environment.sh in his second environment (v17, baseAgent 0.2.4)"
       },
       {
         "name": "James Caton",
         "date": "2026-10-21",
         "basis": "confirmed the four values with t51_preflight.py on the installed v0.2.4 wheel (a Python 3.11.15 rehearsal environment); approved Kevin Vallier's remaining work in advance (a recorded departure), in his words of 2026-10-21: \"i approve kevin's work ahead of time. Just let him carry out the remainder and begin execution\""
       }
     ]
   }
   ```

3. **Give it provenance:** commit it, stage by explicit path, run `python -m agentteams.scan` first, open a PR to `main`,
   and merge it yourself, as you do the accounting PRs. Only this one file goes in that PR.
4. **The bound preflight,** in the v17 worktree, must exit 0:

   ```bash
   EXP1_CONFIG=experiment1_v17.json EXP1_FRAMEWORK=installed .venv-exp1-v17/bin/python -I \
     experiments/harness/t51_preflight.py --require-approval \
     --expect-simulation-code 37ed873c55307d8f8bf553ec1ef852048c53367a844dbf0bd0aeb489445ad3e3 \
     --expect-config-sha256 9a929f75e780f7985687b26f84744b34d1811657a200123fd479925bc30344f0
   ```

5. **Run gemini-3.1-flash-lite in Part B's order, in the v17 worktree,** with `EXP1_CONFIG=experiment1_v17.json`,
   `EXP1_FRAMEWORK=installed` and `.venv-exp1-v17/bin/python -I`, and `--model gemini-3.1-flash-lite`. Its folder is
   `results/t51/gemini-3.1-flash-lite/`, with an allocation of **$200**, moved from gemini-2.5-flash-lite. The order:
   1. a new cohort;
   2. both screens (core and t0), from scratch;
   3. the pilot;
   4. the plan;
   5. `approve`;
   6. the confirmatory runs, then the rest of Part B.
6. **Before its `analyze`:** run v17's final comparator block, `run_controls02.py --final` under v17. The setup script
   offers it as its step 6.

Your v16 operating rules carry over unchanged, now with the 0.2.4 wheel:
- your own key and account;
- your Claude's read limits;
- staging by explicit path, with the scan before each commit;
- full records to `exp1/t51-results`;
- accounting only to `main`;
- the README index kept current, with gemini-2.5-flash-lite's row marked withdrawn at 13 of 50 pilot runs, $1.07.

Your run checkout still doesn't pull `main` until gpt-4o-mini finishes.

## Stop, and tell me, on any of these

- a value that differs from the four above, or any refusal from the setup script, the preflight or the runner;
- a reasoning-token count above 0, or none reported (Gemini 3.x thinks by default; reasoning off held at 0 on all
  1,159 calls of my probe);
- infrastructure failures at or above 5% (Part A, item 22);
- spend above $200 or above the Part C cap;
- a high finding from the scanner;
- any sign the key was exposed;
- any change to code, configuration, wheel or roster.

Best,
Jim
