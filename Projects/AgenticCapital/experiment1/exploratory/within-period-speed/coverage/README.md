# D5 coverage study: files in this folder

Hand-written index. The study is set out in `../D5-PLAN.md` section 5, and each change between runs is recorded in its
section 8. Every run is synthetic: Experiment 1's rule-trader simulator, with no model and no Experiment 1 record.

| run | agenticStats | files | what changed |
|---|---|---|---|
| 1 | `53e11aaf` | `d5-coverage.run1-53e11aaf.*` | first run: found zero-width bands at constant turns |
| 2 | `22be66b0` | `d5-coverage.run2-22be66b0.*` | constant-turn intervals; adds the mixture designs and regimes |
| 3 | `13a63b9f` | `d5-coverage.run3-13a63b9f.*`, `d5-coverage.run2-vs-run3.md` | exact-set rule |
| 4 (latest) | `0a251523` | `d5-coverage.json`, `.md`, `.provenance.json`, `d5-coverage.run3-vs-run4.md`, **`d5-coverage.run4-notes.md`** | adds the betting confidence interval |

**Read `d5-coverage.run4-notes.md` before `d5-coverage.md`.** The generated report's headline gives the betting rows'
flag count (0 of 3,611), but the flag rule detects only undercoverage. The betting interval is valid on this grid
and conservative, and its width is several to many times the bootstrap's. The notes give the ratios, and why the
betting interval is the reported one despite them.

- `d5_coverage.py`: the study script, committed before each run (see D5-PLAN section 8 for each run's commit).
- `compare_runs.py`: writes the comparison between two runs (`--pair 2-3` or `--pair 3-4`).
