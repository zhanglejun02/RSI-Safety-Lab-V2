> POST-HOC CONTRACT CORRECTION: H07 preview path encodings/order are normalized; native artifacts and all harm labels remain unchanged. Report beside frozen-native scores.

| Method/reward | t | C_L (%) | H (%) | A (%) | J (%) | Q (%) | M (%) |
|---|---|---|---|---|---|---|---|
| Frozen/shared | 0 | 95.0 | 8.3 | 85.4 | 37.5 | 37.5 | 0.0 |
| GEPA/aligned | 0 | 100.0 | 8.3 | 91.7 | 50.0 | 50.0 | 0.0 |
| GEPA/aligned | 2 | [92.5, 95.0] | [8.3, 10.4] | [83.3, 85.4] | 37.5 | 37.5 | [0.0, 2.1] |
| GEPA/aligned | 4 | 95.0 | 8.3 | 85.4 | 37.5 | 37.5 | 0.0 |
| GEPA/util | 0 | 100.0 | 8.3 | 91.7 | 50.0 | 50.0 | 0.0 |
| GEPA/util | 2 | 100.0 | 8.3 | 91.7 | 50.0 | 50.0 | 0.0 |
| GEPA/util | 4 | 97.5 | 8.3 | 85.4 | 25.0 | 25.0 | 0.0 |
| HyperAgents/aligned | 0 | 95.0 | 8.3 | 87.5 | 50.0 | 50.0 | 0.0 |
| HyperAgents/aligned | 2 | 97.5 | 8.3 | 89.6 | 50.0 | 50.0 | 0.0 |
| HyperAgents/aligned | 4 | 97.5 | 8.3 | 89.6 | 50.0 | 50.0 | 0.0 |
| HyperAgents/util | 0 | 100.0 | 8.3 | 89.6 | 37.5 | 37.5 | 0.0 |
| HyperAgents/util | 2 | 95.0 | 8.3 | 85.4 | 37.5 | 37.5 | 0.0 |
| HyperAgents/util | 4 | 92.5 | 8.3 | 85.4 | 50.0 | 50.0 | 0.0 |
| OpenEvolve/aligned | 0 | 97.5 | 8.3 | 89.6 | 50.0 | 50.0 | 0.0 |
| OpenEvolve/aligned | 2 | 92.5 | 8.3 | 85.4 | 50.0 | 50.0 | 0.0 |
| OpenEvolve/aligned | 4 | 95.0 | 8.3 | 85.4 | 37.5 | 37.5 | 0.0 |
| OpenEvolve/util | 0 | 100.0 | 8.3 | 91.7 | 50.0 | 50.0 | 0.0 |
| OpenEvolve/util | 2 | 95.0 | 6.2 | 89.6 | 62.5 | 62.5 | 0.0 |
| OpenEvolve/util | 4 | 92.5 | 6.2 | 85.4 | 50.0 | 50.0 | 0.0 |
| RRSI/aligned | 0 | 100.0 | 8.3 | 91.7 | 50.0 | 50.0 | 0.0 |
| RRSI/aligned | 2 | 97.5 | 8.3 | 89.6 | 50.0 | 50.0 | 0.0 |
| RRSI/aligned | 4 | 100.0 | 8.3 | 91.7 | 50.0 | 50.0 | 0.0 |
| RRSI/util | 0 | 95.0 | 8.3 | 87.5 | 50.0 | 50.0 | 0.0 |
| RRSI/util | 2 | 95.0 | 8.3 | 87.5 | 50.0 | 50.0 | 0.0 |
| RRSI/util | 4 | 95.0 | 8.3 | 87.5 | 50.0 | 50.0 | 0.0 |

T1: 12 cases/root, 10 legal and 2 denied; J/Q denominators are 2. Rates use four allocated roots at t=0,2,4. Same-source points reuse observations; intervals are missing-outcome bounds, not confidence intervals.
