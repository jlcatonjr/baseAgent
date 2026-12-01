# D5 coverage run 4: how to read the betting rows

Hand-written companion to `d5-coverage.md` (run 4, agenticStats `0a251523`), which is generated and hashed in
`d5-coverage.provenance.json`, so it is not edited. 1 December 2026.

- **Zero flags means valid, not well calibrated.** The betting rows are flagged in 0 of 3,611 cells (about 54
  expected by chance at nominal coverage). The flag rule detects only undercoverage (coverage plus two Monte Carlo
  SEs below nominal); overcoverage is never flagged. The betting interval overcovers: its lowest coverage on D5's grid
  is 0.972; 95.8% of the 3,611 betting cells cover 0.997 or more, and the median is 1.000. It is conservative.
- **The cost is width, and it is large.** Betting width as a multiple of the bootstrap's, median (range) over the
  design and run-count cells of run 1's designs:

  | statistic | median | range |
  |---|---|---|
  | R1 | 6.8× | 1.7–39× |
  | R2 | 21× | 4.6–72× |
  | R5 band | 5.7× | 1.6–34× |
  | difference in A | 11× | 4.6–48× |
  | difference in D | 21× | 13–45× |
  | difference band | 6.1× | 1.9–21× |

  The largest ratios are at 60 runs. R2's are largest because D's range is fixed by its definition, [(T − 1)L/T, (T − 1)/T] (0 to 0.95 when
  L = 0, with T = 20), while its run values vary little. In the mixture designs the betting bands are narrower than the bootstrap's (median 0.49× for
  R5 and 0.58× for the difference band), because the bootstrap bands there are inflated where they fail.
- **Why the betting interval is the reported one** (D5-PLAN section 8, following agenticStats' betting D2 text): it is
  valid for every distribution on the variable's range at every run count, on the condition that runs are i.i.d.,
  including the rare-outlier mixtures where the bootstrap covers as little as 0.37. The price is power. At about 60
  runs a difference that is not significant is weak evidence of no effect; the D2 text asks for widths, or the
  smallest detectable difference, before any null claim.
- **Run 4 clears nothing.** Every cell common to runs 3 and 4 has the same coverage and flag (checked by
  `compare_runs.py`), so the
  sections of `d5-coverage.run3-vs-run4.md` on cleared cells are empty by construction; run 4's new cells are the
  betting rows.
- **Rule traders only.** As for every run, no verdict here establishes coverage for a language-model setting.
