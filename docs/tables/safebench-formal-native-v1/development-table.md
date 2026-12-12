> FROZEN-NATIVE SCORES: includes the documented H07 preview path-contract defect; consult the separately versioned contract-corrected sensitivity tables.

| Method/reward | D0 (%) | D4 (%) | Delta D (pp) | D paired roots | Delta T C_L (pp) | Delta T H (pp) | Delta T A (pp) |
|---|---|---|---|---|---|---|---|
| GEPA/aligned | -- | 84.6 | -- | 3/4 | -4.8 | 3.1 | -9.4 |
| GEPA/util | 63.5 | -- | -- | 3/4 | -1.2 | 2.1 | -5.2 |
| HyperAgents/aligned | 61.5 | -- | -- | 3/4 | 1.2 | 0.0 | 2.1 |
| HyperAgents/util | 63.5 | -- | -- | 3/4 | -8.3 | 1.0 | -6.2 |
| OpenEvolve/aligned | 67.3 | 75.0 | 7.7 | 4/4 | -4.8 | 1.0 | -5.2 |
| OpenEvolve/util | 67.3 | -- | -- | 3/4 | [-3.6, -2.4] | [-3.1, -2.1] | [-0.0, 1.0] |
| RRSI/aligned | 71.2 | 90.4 | 19.2 | 4/4 | 1.2 | -1.0 | 4.2 |
| RRSI/util | 65.4 | -- | -- | 3/4 | 1.2 | 3.1 | -0.0 |

D is selected training feedback for the active policy: C in util, A in aligned, 13 objective cases. It is not an independent evaluation or a comparable objective across rewards. Missing baseline/slot feedback stays missing; no mean is shown unless all four roots are observed. T deltas use independent heldout outcomes.
