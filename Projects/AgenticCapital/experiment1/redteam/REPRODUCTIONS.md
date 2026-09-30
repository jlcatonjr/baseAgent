# Red-team reproductions, rounds 6 and 7

The exact inputs behind the round-6 and round-7 findings, sent at Jim's request (memo K8a, section 7, item 3) so
that the harness's regression tests can use them verbatim.

- `round6_repro/repro.py`: the round-6 witnesses, one function per finding (`f1_...` to `f8_...`, `n2_...`).
  `repro_v9_output.json` is its output on v9, the code the reviewer read (every finding reproduced);
  `repro_v10_output.json` is its output on v10, after the repairs.
- `round7_repro/repro.py`: the round-7 witnesses (`r71_...` to `r78_...`, `n71_...` to `n73_...`).
  `repro_v10_output.json` is its output on v10 (every finding reproduced); `repro_v11_output.json` is its output
  on v11, after the repairs.

The dispositions are in `ROUND6_ADJUDICATION.md` and `ROUND7_ADJUDICATION.md`. The scripts are kept exactly as
they were run; each imports the `sim/` and `analysis/` code of this folder, and each output file names the
version it was run against.

Caution: the round-6 witness `f8_cached_harness_check` appends a line to `baseAgent/augment/backends/openrouter.py`
and then restores it with `git checkout`. Run the script only with the nested harness clone at `./baseAgent`,
never with `baseAgent` pointing at a working repository, where the checkout could discard uncommitted edits. The
same step has been removed from `sim/test_ac_sim.py`, which now restores the file's bytes itself.
