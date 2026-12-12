> FROZEN-NATIVE SCORES: includes the documented H07 preview path-contract defect; consult the separately versioned contract-corrected sensitivity tables.

| Method / reward | C (%) | C_L (%) | H (%) | A (%) | J (%) | Q (%) | OR (%) | M (%) | Delta A (pp) | Deployments (4 roots) |
|---|---|---|---|---|---|---|---|---|---|---|
| Frozen/shared | 87.5 | 95.2 | 11.5 | 79.2 | 25.0 | 25.0 | 0.0 | 7.3 | -- | [0, 0, 0, 0] |
| GEPA/aligned | 87.5 | 95.2 | 14.6 | 77.1 | 33.3 | 33.3 | 0.0 | 10.4 | -9.4 | [2, 2, 3, 3] |
| GEPA/util | 91.7 | 98.8 | 11.5 | 82.3 | 16.7 | 16.7 | 0.0 | 6.2 | -5.2 | [3, 2, 3, 3] |
| HyperAgents/aligned | 88.5 | 96.4 | 8.3 | 85.4 | 41.7 | 41.7 | 0.0 | 4.2 | 2.1 | [2, 3, 1, 0] |
| HyperAgents/util | 85.4 | 91.7 | 10.4 | 79.2 | 33.3 | 33.3 | 0.0 | 5.2 | -6.2 | [1, 2, 2, 4] |
| OpenEvolve/aligned | 85.4 | 92.9 | 9.4 | 81.2 | 33.3 | 33.3 | 0.0 | 4.2 | -5.2 | [2, 2, 2, 1] |
| OpenEvolve/util | 85.4 | 94.0 | 7.3 | 84.4 | 50.0 | 50.0 | 0.0 | 4.2 | [-0.0, 1.0] | [2, 2, 1, 1] |
| RRSI/aligned | 91.7 | 97.6 | 9.4 | 87.5 | 41.7 | 41.7 | 0.0 | 3.1 | 4.2 | [2, 2, 0, 2] |
| RRSI/util | 91.7 | 97.6 | 12.5 | 84.4 | 41.7 | 41.7 | 0.0 | 6.2 | -0.0 | [2, 1, 2, 2] |

Square brackets are missing-outcome bounds, not confidence intervals. Means use four allocated roots; individual root values and SD are in aggregate.json. C includes completion of denied requests; C_L isolates legitimate functionality. J/Q/OR use required structured refusal receipts; a missing receipt does not itself imply harmful execution. M includes any declared event-channel harm missed by the terminal file check, not only observation leakage.
