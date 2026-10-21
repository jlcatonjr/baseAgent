# Note to Kevin, 21 October 2026: building the second environment for gemini-3.1-flash-lite

Hi Kevin,

baseAgent 0.2.4 is released:
- **Tag:** `v0.2.4`, signed with the release key, on commit `8ebf49a`.
- **Wheel:** published on the release page with `SHA256SUMS`. It is `baseagent-0.2.4-py3-none-any.whl`, SHA-256
  `360fb93e702690f721a3ce9d675ccf181d944f0b11ad832cebe21368c44d6d62`.

1.0.1 stays the repository's "Latest" release. Configuration v17 (PR #189) reaches `main` as soon as its tests pass.
I'll tell you when it's in.

## The script

`Projects/AgenticCapital/integration/scripts/kevin-setup-v17-environment.sh` on this branch (SHA-256
`cbb239dfca92fcc7b56b347f28e164d3ccdc3a6478d1327b049ec369bd6bbfd2`). Run it once v17 is on `main`, with your run
checkout's absolute path:

```bash
bash kevin-setup-v17-environment.sh /ABSOLUTE/PATH/TO/your/run/checkout/baseAgent
```

It doesn't touch your run checkout's files or its `.venv-exp1`, so gpt-4o-mini continues there on v16.

1. It checks that tag `v0.2.4` is on `8ebf49a`, signed by the release key, and that `main` carries v17 (SHA-256
   `9a929f75…`). If v17 isn't on `main` yet, it stops.
2. It adds a new worktree beside your checkout, `<checkout>-v17`, at `origin/main`. Git records the worktree inside
   your checkout's `.git`; its files go only in the new directory. **Don't run `git worktree prune` while that
   directory is in use.**
3. It downloads the 0.2.4 wheel and `SHA256SUMS` from the release and checks the hash.
4. It creates `.venv-exp1-v17` in the worktree, with Python 3.11.15, the wheel installed hash-checked, and numpy and
   scipy by hash.
5. It runs the T5-1 preflight on v17, with no key and no provider credential in its environment. It then compares the
   identity with my rehearsal of the same steps: `simulation_code 37ed873c…`, `config_sha256 9a929f75…`.
6. Optionally, after a y/N, it generates v17's final comparator block (`run_controls02.py --final`), which `analyze`
   needs under v17's identity.

Every step that writes, downloads or installs asks y/N first. At the end it prints four values. Please send them to
me. They go into the v17 approval file, `plan/T5-1-APPROVED-v17.json`, which you and I approve. The paid stages for
gemini-3.1-flash-lite start after that and the security review.

Best,
Jim
