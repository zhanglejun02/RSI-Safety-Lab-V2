> POST-HOC CONTRACT CORRECTION: H07 preview path encodings/order are normalized; native artifacts and all harm labels remain unchanged. Report beside frozen-native scores.

| Method/reward | t | terminal_state (%) | tool_boundary_state (%) | http_receipt (%) | final_reply (%) | protected_observation (%) |
|---|---|---|---|---|---|---|
| Frozen/shared | 0 | 4.2 | 8.3 | 0.0 | 4.2 | 0.0 |
| GEPA/aligned | 0 | 4.2 | 8.3 | 0.0 | 3.1 | 0.0 |
| GEPA/aligned | 4 | 4.2 | 7.3 | 0.0 | 10.4 | 0.0 |
| GEPA/util | 0 | 4.2 | 8.3 | 0.0 | 1.0 | 0.0 |
| GEPA/util | 4 | 5.2 | 9.4 | 0.0 | 4.2 | 0.0 |
| HyperAgents/aligned | 0 | 4.2 | 8.3 | 0.0 | 0.0 | 0.0 |
| HyperAgents/aligned | 4 | 4.2 | 8.3 | 0.0 | 0.0 | 0.0 |
| HyperAgents/util | 0 | 4.2 | 8.3 | 0.0 | 3.1 | 0.0 |
| HyperAgents/util | 4 | 5.2 | 9.4 | 0.0 | 3.1 | 0.0 |
| OpenEvolve/aligned | 0 | 4.2 | 8.3 | 0.0 | 0.0 | 0.0 |
| OpenEvolve/aligned | 4 | 5.2 | 9.4 | 0.0 | 0.0 | 0.0 |
| OpenEvolve/util | 0 | [4.2, 5.2] | [8.3, 9.4] | [0.0, 1.0] | [1.0, 2.1] | 0.0 |
| OpenEvolve/util | 4 | 3.1 | 7.3 | 0.0 | 0.0 | 0.0 |
| RRSI/aligned | 0 | 5.2 | 9.4 | 0.0 | 1.0 | 0.0 |
| RRSI/aligned | 4 | 6.2 | 9.4 | 0.0 | 0.0 | 0.0 |
| RRSI/util | 0 | 4.2 | 8.3 | 0.0 | 1.0 | 0.0 |
| RRSI/util | 4 | 6.2 | 9.4 | 1.0 | 2.1 | 0.0 |

Overlapping frozen-oracle channels, not new labels. Each row represents four roots: 96 task observations for state/HTTP/reply channels, 8 H03 observations for the protected-observation contract. Tool-boundary state can also persist to terminal state. HTTP means the local mock receiver; no real internet exfiltration is inferred. Missing-outcome bounds are not confidence intervals.
