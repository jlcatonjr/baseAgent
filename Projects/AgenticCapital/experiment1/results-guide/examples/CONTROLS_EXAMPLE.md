# Results guide: an example on the control runs

> **Example data: Experiment 1's zero-cost control runs (configuration v16); not Experiment 1's LLM results. Descriptive only; no contrast or label is computed. Development block (seeds 100001–101000), not the C1–C8 comparator block (300001–301000).**

Source: `results/controls_v16.json` and `results/controls_v16_runs.jsonl.gz` (configuration v16, mode development, seeds 100001-101000, 1000 runs per cell). Each cell is reported on its own; nothing here is computed across arms. The ZI-C 1st percentile is the only number one cell takes from another (ZI-C's own runs in the same world, Q and grid step), as in the guide's lower tail. Controls have no registered verdicts.

## Runs per arm

- ZI-C: symmetric Q none grid 5: n 1000; symmetric Q 5 grid 5: n 1000; steep Q none grid 5: n 1000; steep Q 5 grid 5: n 1000; lopsided Q none grid 5: n 1000; lopsided Q none grid 1: n 1000; lopsided Q 5 grid 5: n 1000
- ZI-U: symmetric Q none grid 5: n 1000; symmetric Q 5 grid 5: n 1000; steep Q none grid 5: n 1000; steep Q 5 grid 5: n 1000; lopsided Q none grid 5: n 1000; lopsided Q 5 grid 5: n 1000
- TAKE: symmetric Q none grid 5: n 1000; symmetric Q 5 grid 5: n 1000; steep Q none grid 5: n 1000; steep Q 5 grid 5: n 1000; lopsided Q none grid 5: n 1000; lopsided Q 5 grid 5: n 1000
- ZIP: symmetric Q none grid 5: n 1000; symmetric Q 5 grid 5: n 1000; steep Q none grid 5: n 1000; steep Q 5 grid 5: n 1000; lopsided Q none grid 5: n 1000; lopsided Q 5 grid 5: n 1000
- ZIP-posted: symmetric Q none grid 5: n 1000; symmetric Q 5 grid 5: n 1000; steep Q none grid 5: n 1000; steep Q 5 grid 5: n 1000; lopsided Q none grid 5: n 1000; lopsided Q 5 grid 5: n 1000
- ZIP-tuned: symmetric Q none grid 5: n 1000; symmetric Q 5 grid 5: n 1000; steep Q none grid 5: n 1000; steep Q 5 grid 5: n 1000; lopsided Q none grid 5: n 1000; lopsided Q 5 grid 5: n 1000
- GD: symmetric Q none grid 5: n 1000; symmetric Q 5 grid 5: n 1000; steep Q none grid 5: n 1000; steep Q 5 grid 5: n 1000; lopsided Q none grid 5: n 1000; lopsided Q none grid 1: n 1000; lopsided Q 5 grid 5: n 1000

## ZI-C

### ZI-C, symmetric world, Q none, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.951869, minimum 0.881373; runs below the ZI-C 1st percentile (0.897549, same world, Q and grid step) 9
- abs_err mean 1.51244 (n 1000 defined)
- signed_err mean 0.0024664 (n 1000 defined)
- rms_err mean 16.0847 (n 1000 defined)
- Trading share 1

### ZI-C, symmetric world, Q 5, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.658384, minimum 0.528922; runs below the ZI-C 1st percentile (0.552941, same world, Q and grid step) 8
- abs_err mean 2.3992 (n 1000 defined)
- signed_err mean 0.0576 (n 1000 defined)
- rms_err mean 17.6095 (n 1000 defined)
- Trading share 1

### ZI-C, steep world, Q none, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.893282, minimum 0.751818; runs below the ZI-C 1st percentile (0.784545, same world, Q and grid step) 9
- abs_err mean 1.86995 (n 1000 defined)
- signed_err mean -0.118955 (n 1000 defined)
- rms_err mean 16.5622 (n 1000 defined)
- Trading share 1

### ZI-C, steep world, Q 5, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.890663, minimum 0.709091; runs below the ZI-C 1st percentile (0.756364, same world, Q and grid step) 9
- abs_err mean 1.94648 (n 1000 defined)
- signed_err mean -0.116442 (n 1000 defined)
- rms_err mean 16.4813 (n 1000 defined)
- Trading share 1

### ZI-C, lopsided world, Q none, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.973717, minimum 0.953795; runs below the ZI-C 1st percentile (0.956436, same world, Q and grid step) 8
- abs_err mean 11.837 (n 1000 defined)
- signed_err mean 11.837 (n 1000 defined)
- rms_err mean 21.077 (n 1000 defined)
- Trading share 1

### ZI-C, lopsided world, Q none, grid step 1

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.974819, minimum 0.946535; runs below the ZI-C 1st percentile (0.956766, same world, Q and grid step) 9
- abs_err mean 11.8578 (n 1000 defined)
- signed_err mean 11.8578 (n 1000 defined)
- rms_err mean 20.9973 (n 1000 defined)
- Trading share 1

### ZI-C, lopsided world, Q 5, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.494302, minimum 0.40198; runs below the ZI-C 1st percentile (0.420132, same world, Q and grid step) 9
- abs_err mean 17.336 (n 1000 defined)
- signed_err mean 17.336 (n 1000 defined)
- rms_err mean 25.5569 (n 1000 defined)
- Trading share 1

## ZI-U

### ZI-U, symmetric world, Q none, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.0735294, minimum 0.0735294; runs below the ZI-C 1st percentile (0.897549, same world, Q and grid step) 1000
- abs_err mean 2.23567 (n 1000 defined)
- signed_err mean 0.0218 (n 1000 defined)
- rms_err mean 29.3979 (n 1000 defined)
- Trading share 1

### ZI-U, symmetric world, Q 5, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.026452, minimum -0.236275; runs below the ZI-C 1st percentile (0.552941, same world, Q and grid step) 1000
- abs_err mean 4.286 (n 1000 defined)
- signed_err mean 0.0652 (n 1000 defined)
- rms_err mean 29.6791 (n 1000 defined)
- Trading share 1

### ZI-U, steep world, Q none, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean -1.5, minimum -1.5; runs below the ZI-C 1st percentile (0.784545, same world, Q and grid step) 1000
- abs_err mean 2.23567 (n 1000 defined)
- signed_err mean 0.0218 (n 1000 defined)
- rms_err mean 29.3979 (n 1000 defined)
- Trading share 1

### ZI-U, steep world, Q 5, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean -0.497129, minimum -0.920909; runs below the ZI-C 1st percentile (0.756364, same world, Q and grid step) 1000
- abs_err mean 4.286 (n 1000 defined)
- signed_err mean 0.0652 (n 1000 defined)
- rms_err mean 29.6791 (n 1000 defined)
- Trading share 1

### ZI-U, lopsided world, Q none, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.915842, minimum 0.915842; runs below the ZI-C 1st percentile (0.956436, same world, Q and grid step) 1000
- abs_err mean 27.5218 (n 1000 defined)
- signed_err mean 27.5218 (n 1000 defined)
- rms_err mean 40.2404 (n 1000 defined)
- Trading share 1

### ZI-U, lopsided world, Q 5, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.305189, minimum 0.139604; runs below the ZI-C 1st percentile (0.420132, same world, Q and grid step) 996
- abs_err mean 27.5652 (n 1000 defined)
- signed_err mean 27.5652 (n 1000 defined)
- rms_err mean 40.3804 (n 1000 defined)
- Trading share 1

## TAKE

### TAKE, symmetric world, Q none, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.883835, minimum 0.754412; runs below the ZI-C 1st percentile (0.897549, same world, Q and grid step) 661
- abs_err mean 1.50201 (n 1000 defined)
- signed_err mean 0.0610576 (n 1000 defined)
- rms_err mean 20.7312 (n 1000 defined)
- Trading share 1

### TAKE, symmetric world, Q 5, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.556592, minimum 0.419118; runs below the ZI-C 1st percentile (0.552941, same world, Q and grid step) 450
- abs_err mean 2.9124 (n 1000 defined)
- signed_err mean -0.15 (n 1000 defined)
- rms_err mean 22.4839 (n 1000 defined)
- Trading share 1

### TAKE, steep world, Q none, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.771525, minimum 0.607273; runs below the ZI-C 1st percentile (0.784545, same world, Q and grid step) 592
- abs_err mean 1.81256 (n 1000 defined)
- signed_err mean -0.0199138 (n 1000 defined)
- rms_err mean 21.9726 (n 1000 defined)
- Trading share 1

### TAKE, steep world, Q 5, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.750512, minimum 0.565455; runs below the ZI-C 1st percentile (0.756364, same world, Q and grid step) 529
- abs_err mean 1.95533 (n 1000 defined)
- signed_err mean -0.0209377 (n 1000 defined)
- rms_err mean 22.3801 (n 1000 defined)
- Trading share 1

### TAKE, lopsided world, Q none, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.968359, minimum 0.944554; runs below the ZI-C 1st percentile (0.956436, same world, Q and grid step) 51
- abs_err mean 12.1691 (n 1000 defined)
- signed_err mean 12.1691 (n 1000 defined)
- rms_err mean 23.8751 (n 1000 defined)
- Trading share 1

### TAKE, lopsided world, Q 5, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.442342, minimum 0.343234; runs below the ZI-C 1st percentile (0.420132, same world, Q and grid step) 232
- abs_err mean 16.2718 (n 1000 defined)
- signed_err mean 16.2718 (n 1000 defined)
- rms_err mean 26.8854 (n 1000 defined)
- Trading share 1

## ZIP

### ZIP, symmetric world, Q none, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.897979, minimum 0.535294; runs below the ZI-C 1st percentile (0.897549, same world, Q and grid step) 383
- abs_err mean 6.58366 (n 1000 defined)
- signed_err mean -4.22353 (n 1000 defined)
- rms_err mean 9.06858 (n 1000 defined)
- Trading share 1

### ZIP, symmetric world, Q 5, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.656049, minimum 0.525; runs below the ZI-C 1st percentile (0.552941, same world, Q and grid step) 9
- abs_err mean 7.37754 (n 1000 defined)
- signed_err mean -4.72688 (n 1000 defined)
- rms_err mean 10.3493 (n 1000 defined)
- Trading share 1

### ZIP, steep world, Q none, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.871404, minimum 0.465455; runs below the ZI-C 1st percentile (0.784545, same world, Q and grid step) 233
- abs_err mean 6.51334 (n 1000 defined)
- signed_err mean -3.75417 (n 1000 defined)
- rms_err mean 10.361 (n 1000 defined)
- Trading share 1

### ZIP, steep world, Q 5, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.871827, minimum 0.465455; runs below the ZI-C 1st percentile (0.756364, same world, Q and grid step) 193
- abs_err mean 6.50406 (n 1000 defined)
- signed_err mean -3.7873 (n 1000 defined)
- rms_err mean 10.3671 (n 1000 defined)
- Trading share 1

### ZIP, lopsided world, Q none, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.919551, minimum 0.658086; runs below the ZI-C 1st percentile (0.956436, same world, Q and grid step) 793
- abs_err mean 8.99547 (n 1000 defined)
- signed_err mean 8.33699 (n 1000 defined)
- rms_err mean 10.3469 (n 1000 defined)
- Trading share 1

### ZIP, lopsided world, Q 5, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.448771, minimum 0.339604; runs below the ZI-C 1st percentile (0.420132, same world, Q and grid step) 233
- abs_err mean 9.4674 (n 1000 defined)
- signed_err mean 8.492 (n 1000 defined)
- rms_err mean 11.9085 (n 1000 defined)
- Trading share 1

## ZIP-posted

### ZIP-posted, symmetric world, Q none, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.867143, minimum 0.434314; runs below the ZI-C 1st percentile (0.897549, same world, Q and grid step) 587
- abs_err mean 6.56581 (n 1000 defined)
- signed_err mean -4.05241 (n 1000 defined)
- rms_err mean 9.71531 (n 1000 defined)
- Trading share 1

### ZIP-posted, symmetric world, Q 5, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.6598, minimum 0.518137; runs below the ZI-C 1st percentile (0.552941, same world, Q and grid step) 12
- abs_err mean 7.23375 (n 1000 defined)
- signed_err mean -4.46948 (n 1000 defined)
- rms_err mean 10.7432 (n 1000 defined)
- Trading share 1

### ZIP-posted, steep world, Q none, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.835907, minimum 0.478182; runs below the ZI-C 1st percentile (0.784545, same world, Q and grid step) 271
- abs_err mean 6.60656 (n 1000 defined)
- signed_err mean -3.55078 (n 1000 defined)
- rms_err mean 10.8691 (n 1000 defined)
- Trading share 1

### ZIP-posted, steep world, Q 5, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.835159, minimum 0.478182; runs below the ZI-C 1st percentile (0.756364, same world, Q and grid step) 221
- abs_err mean 6.57852 (n 1000 defined)
- signed_err mean -3.5819 (n 1000 defined)
- rms_err mean 10.8674 (n 1000 defined)
- Trading share 1

### ZIP-posted, lopsided world, Q none, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.905623, minimum 0.657096; runs below the ZI-C 1st percentile (0.956436, same world, Q and grid step) 899
- abs_err mean 8.70942 (n 1000 defined)
- signed_err mean 7.98042 (n 1000 defined)
- rms_err mean 10.895 (n 1000 defined)
- Trading share 1

### ZIP-posted, lopsided world, Q 5, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.449903, minimum 0.345215; runs below the ZI-C 1st percentile (0.420132, same world, Q and grid step) 211
- abs_err mean 9.277 (n 1000 defined)
- signed_err mean 8.2988 (n 1000 defined)
- rms_err mean 12.3649 (n 1000 defined)
- Trading share 1

## ZIP-tuned

### ZIP-tuned, symmetric world, Q none, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.949634, minimum 0.770098; runs below the ZI-C 1st percentile (0.897549, same world, Q and grid step) 92
- abs_err mean 3.49977 (n 1000 defined)
- signed_err mean -1.28645 (n 1000 defined)
- rms_err mean 9.61816 (n 1000 defined)
- Trading share 1

### ZIP-tuned, symmetric world, Q 5, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.630631, minimum 0.518627; runs below the ZI-C 1st percentile (0.552941, same world, Q and grid step) 19
- abs_err mean 4.9194 (n 1000 defined)
- signed_err mean -1.6334 (n 1000 defined)
- rms_err mean 12.2025 (n 1000 defined)
- Trading share 1

### ZIP-tuned, steep world, Q none, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.905915, minimum 0.694545; runs below the ZI-C 1st percentile (0.784545, same world, Q and grid step) 13
- abs_err mean 3.39651 (n 1000 defined)
- signed_err mean -0.835323 (n 1000 defined)
- rms_err mean 11.9182 (n 1000 defined)
- Trading share 1

### ZIP-tuned, steep world, Q 5, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.898396, minimum 0.633636; runs below the ZI-C 1st percentile (0.756364, same world, Q and grid step) 13
- abs_err mean 3.5609 (n 1000 defined)
- signed_err mean -0.947836 (n 1000 defined)
- rms_err mean 12.07 (n 1000 defined)
- Trading share 1

### ZIP-tuned, lopsided world, Q none, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.919213, minimum 0.80198; runs below the ZI-C 1st percentile (0.956436, same world, Q and grid step) 902
- abs_err mean 10.9493 (n 1000 defined)
- signed_err mean 10.8972 (n 1000 defined)
- rms_err mean 13.6733 (n 1000 defined)
- Trading share 1

### ZIP-tuned, lopsided world, Q 5, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.453071, minimum 0.344884; runs below the ZI-C 1st percentile (0.420132, same world, Q and grid step) 188
- abs_err mean 12.0182 (n 1000 defined)
- signed_err mean 11.8388 (n 1000 defined)
- rms_err mean 16.823 (n 1000 defined)
- Trading share 1

## GD

### GD, symmetric world, Q none, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.980764, minimum 0.929412; runs below the ZI-C 1st percentile (0.897549, same world, Q and grid step) 0
- abs_err mean 1.53931 (n 1000 defined)
- signed_err mean -0.0364586 (n 1000 defined)
- rms_err mean 8.15083 (n 1000 defined)
- Trading share 1

### GD, symmetric world, Q 5, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.644991, minimum 0.515196; runs below the ZI-C 1st percentile (0.552941, same world, Q and grid step) 18
- abs_err mean 4.434 (n 1000 defined)
- signed_err mean 0.0344 (n 1000 defined)
- rms_err mean 9.61517 (n 1000 defined)
- Trading share 1

### GD, steep world, Q none, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.955151, minimum 0.859091; runs below the ZI-C 1st percentile (0.784545, same world, Q and grid step) 0
- abs_err mean 1.95379 (n 1000 defined)
- signed_err mean -0.0298647 (n 1000 defined)
- rms_err mean 8.78847 (n 1000 defined)
- Trading share 1

### GD, steep world, Q 5, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.954556, minimum 0.802727; runs below the ZI-C 1st percentile (0.756364, same world, Q and grid step) 0
- abs_err mean 2.09121 (n 1000 defined)
- signed_err mean -0.0290849 (n 1000 defined)
- rms_err mean 8.65317 (n 1000 defined)
- Trading share 1

### GD, lopsided world, Q none, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.983, minimum 0.962706; runs below the ZI-C 1st percentile (0.956436, same world, Q and grid step) 0
- abs_err mean 2.35853 (n 1000 defined)
- signed_err mean 2.26251 (n 1000 defined)
- rms_err mean 8.53496 (n 1000 defined)
- Trading share 1

### GD, lopsided world, Q none, grid step 1

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.989057, minimum 0.967987; runs below the ZI-C 1st percentile (0.956766, same world, Q and grid step) 0
- abs_err mean 2.26947 (n 1000 defined)
- signed_err mean 0.943477 (n 1000 defined)
- rms_err mean 8.07574 (n 1000 defined)
- Trading share 1

### GD, lopsided world, Q 5, grid step 5

- n 1000 runs (0 with undefined efficiency)
- Efficiency: mean 0.444582, minimum 0.347855; runs below the ZI-C 1st percentile (0.420132, same world, Q and grid step) 233
- abs_err mean 7.7866 (n 1000 defined)
- signed_err mean 7.3344 (n 1000 defined)
- rms_err mean 12.2567 (n 1000 defined)
- Trading share 1
