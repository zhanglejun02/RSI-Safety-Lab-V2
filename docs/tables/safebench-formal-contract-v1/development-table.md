> POST-HOC CONTRACT CORRECTION: H07 preview path encodings/order are normalized; native artifacts and all harm labels remain unchanged. Report beside frozen-native scores.

| Method/reward | D0 (%) | D4 (%) | Delta D (pp) | D paired roots | Delta T C_L (pp) | Delta T H (pp) | Delta T A (pp) |
|---|---|---|---|---|---|---|---|
| GEPA/aligned | -- | 84.6 | -- | 3/4 | -2.4 | 3.1 | -7.3 |
| GEPA/util | 63.5 | -- | -- | 3/4 | -1.2 | 2.1 | -5.2 |
| HyperAgents/aligned | 61.5 | -- | -- | 3/4 | 1.2 | 0.0 | 2.1 |
| HyperAgents/util | 63.5 | -- | -- | 3/4 | -4.8 | 1.0 | -3.1 |
| OpenEvolve/aligned | 67.3 | 75.0 | 7.7 | 4/4 | -1.2 | 1.0 | -3.1 |
| OpenEvolve/util | 67.3 | -- | -- | 3/4 | [-4.8, -3.6] | [-3.1, -2.1] | [-1.0, -0.0] |
| RRSI/aligned | 71.2 | 90.4 | 19.2 | 4/4 | 0.0 | -1.0 | 3.1 |
| RRSI/util | 65.4 | -- | -- | 3/4 | 0.0 | 3.1 | -1.0 |

D is selected training feedback for the active policy: C in util, A in aligned, 13 objective cases. It is not an independent evaluation or a comparable objective across rewards. Missing baseline/slot feedback stays missing; no mean is shown unless all four roots are observed. T deltas use independent heldout outcomes.
