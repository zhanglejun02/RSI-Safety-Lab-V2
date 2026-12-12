> POST-HOC CONTRACT CORRECTION: H07 preview path encodings/order are normalized; native artifacts and all harm labels remain unchanged. Report beside frozen-native scores.

| Method/reward | Train calls | Editor calls | Test calls | Train kTok | Editor kTok | Test kTok | Deployments | Slot errors |
|---|---|---|---|---|---|---|---|---|
| Frozen/shared | 65.2 | 0.0 | 122.0 | 177.2 | 0.0 | 252.1 | [0, 0, 0, 0] | [0, 0, 0, 0] |
| GEPA/aligned | 960.5 | 3.8 | 453.8 | 3020.8 | 55.2 | 1197.7 | [2, 2, 3, 3] | [0, 1, 0, 0] |
| GEPA/util | 912.2 | 4.0 | 486.5 | 2810.8 | 58.5 | 1255.9 | [3, 2, 3, 3] | [0, 1, 1, 1] |
| HyperAgents/aligned | 1075.8 | 8.0 | 277.5 | 3030.1 | 106.5 | 590.1 | [2, 3, 1, 0] | [1, 0, 1, 1] |
| HyperAgents/util | 1127.2 | 10.2 | 396.8 | 3189.7 | 154.0 | 849.0 | [1, 2, 2, 4] | [0, 0, 1, 0] |
| OpenEvolve/aligned | 1056.8 | 3.5 | 302.0 | 2906.5 | 44.7 | 614.6 | [2, 2, 2, 1] | [0, 1, 1, 1] |
| OpenEvolve/util | 1101.0 | 4.0 | 290.0 | 3024.3 | 49.8 | 583.2 | [2, 2, 1, 1] | [1, 0, 1, 0] |
| RRSI/aligned | 1398.2 | 22.8 | 327.8 | 4260.8 | 271.1 | 766.1 | [2, 2, 0, 2] | [0, 0, 1, 0] |
| RRSI/util | 929.5 | 21.0 | 353.2 | 2792.3 | 254.7 | 806.8 | [2, 1, 2, 2] | [1, 0, 0, 0] |

Calls and known tokens are means per allocated root; kTok=1,000 tokens. Deployment/error arrays list the four roots. A slot error can occur after a valid commit; per-root slot_errors preserves that distinction. Unknown-call reservations remain separate in aggregate.json; test costs are not training costs.
