# Message to Kevin, 3 November 2026: GPT-6 Luna is ready (v21, baseAgent 0.2.8)

**Subject:** GPT-6 Luna is ready for you (v21, baseAgent 0.2.8)

Hi Kevin,

Luna is ready. John agreed, and I've accepted all of your proposals. My own decisions:
- a $150 cap for Luna's whole package;
- Luna runs before version 1.0 of the paper, reported as an added model;
- OpenAI's standard endpoint, the one your probe used.

baseAgent 0.2.8 is tagged and published, and configuration v21 is on `main`. Your temperature caveat is built in: Luna
runs at OpenAI's documented default temperature, recorded as provider-fixed, with no temperature-zero screen or cells.

Everything you need is in one note on `main`:
`Projects/AgenticCapital/integration/note-to-kevin-2026-11-03-v21-luna-handoff.md`

In short:

1. Check the setup script with
   `shasum -a 256 Projects/AgenticCapital/integration/scripts/kevin-setup-v21-environment.sh`. It must print
   `b6ce99bbc433c1197f1c33f57c68b9c1fbfc2aa45dc12cd9a0d006705a0669bb`. Then run it with the absolute path of your run
   checkout. It builds a new `<checkout>-v21` worktree and touches nothing your other runs use.
2. It should end with config sha256 `76476759…`, simulation_code `dae6d452…`, commit `e0d089cd…` (tag v0.2.8) and
   wheel `0facf234…`. Send me what it prints.
3. **Your approval file is needed now:** write `plan/T5-1-APPROVED-v21.json` with those four values, your entry and
   mine (it's in the note). In your entry, accept the amendment draft `spec/AMENDMENT-T5-1-gpt-6-luna-draft.md`, or
   tell me what to change. Then open a PR with only that file, and merge it.
4. Run the bound preflight, then Luna's core screen with `--allocation-usd 150`, and continue in Part B's order. Skip
   `robustness`: Luna has no temperature-zero cells.

The note lists the stop conditions. Please read them before the first paid stage.

Best,
Jim
