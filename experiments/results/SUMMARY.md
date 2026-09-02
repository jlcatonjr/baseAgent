# DGA experiments — results summary (full profile)

Reproducible run of the seven experiments in `Projects/DistributedGeneticAlgorithms/03-implementation-and-experiments.md`. MODERATE scale — NOT the paper's 60k-period study; short-run results are labelled as such.

## E1 — baseline/grounding

- config: `{'single_good': True, 'n': 300, 'steps': 120, 'seeds': [1, 2, 3, 4, 5, 6]}`
- observed: population dies off (peak→final); survivor metabolism below initial (selection); surviving wealth skewed (Gini>0)

## E2 — RQ2

- config: `{'exchange': True, 'n': 300, 'steps': 120, 'seeds': [1, 2, 3, 4, 5, 6]}`
- observed: welfare rose in 6/6 seeds; price dispersion narrowed in 6/6

## E3 — RQ2

- config: `{'exchange': True, 'reproduction': True, 'n': 300, 'steps': 120, 'seeds': [1, 2, 3, 4, 5, 6]}`
- observed: SHORT-RUN: optimizer mean welfare 19.05 vs basic 1.17 (die-off-dominated early; NOT the paper's long-run parity — see births/gens)

## E4 — RQ3+RQ4

- config: `{'exchange': True, 'reproduction': True, 'n': 300, 'steps': 120, 'seeds': [1, 2, 3, 4, 5, 6]}`
- observed: theta fell in 6/6 seeds (selection). Basic mean_r declined in 5/6 seeds — self-regulation is DIRECTIONAL, not asserted at this short horizon. capital-vs-log(period) is descriptive only (few generations; not the Kauffman-Levin log-generations law).

## E5 — RQ3

- config: `{'exchange': True, 'reproduction': True, 'breeds': 0.5, 'n': 300, 'steps': 120, 'seeds': [1, 2, 3, 4, 5, 6]}`
- observed: herding reduced theta dispersion in 3/6 seeds (noisy at short horizon — reported as a distribution, not a signature)

## E6 — RQ2

- config: `{'exchange': True, 'reproduction': True, 'breed_mutation': True, 'n': 300, 'steps': 120, 'seeds': [1, 2, 3, 4, 5, 6]}`
- observed: with breed itself mutable, composition drifts; reported with births/gens — early window is die-off-dominated, so this is mortality-influenced, not pure selection, at 120 ticks

## E7 — RQ1

- config: `{'reference': {'exchange': True, 'reproduction': True, 'breeds': 0.5, 'herding': True, 'breed_mutation': True}, 'n': 300, 'steps': 120, 'seeds': [1, 2, 3, 4, 5, 6]}`
- observed: operator importance by mean wealth-distribution distance vs full model (noise floor 1.236): herding_off=2.1264, reproduction_off=1.701, breed_mutation_off=1.3238 — distance conflates shape with population size (see per-arm N/births); a coarse sensitivity ranking, not a shape-only result

