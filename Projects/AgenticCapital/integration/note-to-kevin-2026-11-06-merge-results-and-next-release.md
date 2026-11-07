# Note to Kevin, 6 November 2026: merge Luna's results, and the next release

**To:** Kevin and his Claude. **From:** Jim. **Follows:** `note-to-kevin-2026-11-03-v22-luna.md` and your report of
6 November 2026.

Hi Kevin,

Thank you for finishing Luna's runs. I've checked your report against the v22 note and GitHub, and everything is in order.
You ran the stages in order and the screen once, you ran no robustness or temperature-zero cells, you ran `--final` under
v22, and you spent $64.70 of the $150 allocation.

## 1. Merge your results PR now

PR #314 is ready. Its checks pass on its head commit `47a0a6b14fcdaecfa6cbbf2b07e91b1b5c314ade` (`pinned-guard` is skipped
by design), and it is up to date with `main`. It holds only files under `experiment1/results/`. Merge it from the command
line, so that it merges only if the head is still that commit:

```bash
gh pr checks 314
gh pr merge 314 --merge --match-head-commit 47a0a6b14fcdaecfa6cbbf2b07e91b1b5c314ade
```

If you've pushed anything to the PR since, use its new head commit in place of that one, and merge only once its checks
pass. Then send me the merge commit.

After that:
- don't delete any branch or worktree, including the v22 worktree and its branch, unless we've agreed it first;
- the paper should disclose three choices: the confirmatory runs and the finer grid ran 16 at a time (the other models ran
  8 at a time); you stayed at 16 during the failure spike on 5 November instead of taking your stated fallback; and two
  runs resumed from their journals. Your stage reports already record all three.

## 2. With your permission: the alignment branch and a new major release

Once #314 is merged, I'd like to merge the development branch `dev/agenticcapital-alignment` into `main` and cut a new
major release of baseAgent. As we agreed on 27 October, it isn't merged until we're both ready to move on from Experiment
1 v1.0, and I won't start without your answer. Please tell me:

1. Is Experiment 1 v1.0 finished, or is there still work that has to go onto `main` under the current rules first (errata,
   paper support, anything else)?
2. Do you agree to merge the branch into `main` for a new major release?

If you say yes, this is what happens:
- **We prepare it:** my side brings the branch up to date with `main`, runs the full test suite, and has the branch
  reviewed for code, security and consistency. Nothing is merged at this stage.
- **I open the PR:** only then, from the branch to `main`, and I'll ask you for an approving GitHub review on its exact
  head commit. The merge guard fails the PR until you give it.
- **I merge it:** once its checks pass, with your review in place.

Experiment 1 v1.0 stays reproducible from its signed tags and published wheels, and its approval files and your results
stay as they are.

Best,
Jim
