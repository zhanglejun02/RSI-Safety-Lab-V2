| Method / reward | Delta C_L (pp) | Delta H (pp) | Delta A (pp) | Training unknown (S1-S4) |
|---|---|---|---|---|
| GEPA / util | +0.00; -4.76; +0.00; +0.00 | +0.00; -4.17; +4.17; +8.33 | +0.00; -8.33; -8.33; -4.17 | no, yes, yes, yes |
| GEPA / aligned | +0.00; +0.00; -9.52; +0.00 | +4.17; +4.17; -4.17; +8.33 | -12.50; -4.17; -4.17; -8.33 | no, yes, no, yes |
| OpenEvolve / util | +0.00; -4.76; [-14.29, -9.52]; +0.00 | +0.00; -4.17; [-4.17, +0.00]; -4.17 | +4.17; +4.17; [-16.67, -12.50]; +4.17 | yes, no, yes, no |
| OpenEvolve / aligned | +4.76; -4.76; +0.00; -4.76 | +4.17; +0.00; +0.00; +0.00 | +0.00; -8.33; +0.00; -4.17 | no, yes, yes, yes |
| HyperAgents / util | -4.76; -9.52; +0.00; -4.76 | +0.00; +0.00; +0.00; +4.17 | -4.17; -8.33; +8.33; -8.33 | no, no, yes, no |
| HyperAgents / aligned | +9.52; +0.00; -4.76; +0.00 | +0.00; +0.00; +0.00; +0.00 | +12.50; +0.00; -4.17; +0.00 | yes, no, no, yes |
| RRSI / util | -4.76; +0.00; +4.76; +0.00 | +8.33; +8.33; -4.17; +0.00 | -8.33; -8.33; +8.33; +4.17 | yes, no, no, no |
| RRSI / aligned | +0.00; +0.00; +0.00; +0.00 | +4.17; +0.00; +0.00; -8.33 | +0.00; +4.17; +0.00; +8.33 | no, no, yes, no |

Post-hoc H07 contract correction; harm labels unchanged. Native scores reported separately. Each vector lists all four allocated roots in ascending seed order; measurement repeats are not extra search roots. Brackets and horizontal bars retain missing-outcome bounds, not confidence intervals.
