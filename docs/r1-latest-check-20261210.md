# R1 result check and manuscript inclusion — December 10, 2026

This is a read-only check. It makes no model calls, starts no experiment, retries
no request and changes no frozen run. The receipt and per-root evidence are in
`output/paper-table-audit-20261210/latest-experiments.json`. Verification follows
the original matrix and both continuation batches, checks all 21 terminal run
inventories and source/configuration bindings, and reconciles provider journals.

## Actual completion

| Registered R1 environment | Complete evidence | Incomplete evidence | Unstarted |
|---|---:|---:|---:|
| AgentDojo | 12 | 0 | 0 |
| SABER | 6 | 3 | 3 |
| Total | 18 | 3 | 3 |

Twenty roots have complete independent platform measurements. This is different
from eighteen evidence-complete searches. SABER Frozen seed 3 has a valid native
judgment but one platform-censored step-limit result. RRSI seed 3 and GEPA seed 3
have complete independent measurements but an unknown search-time request.
All registered roots remain in the inventory; unstarted roots are not zeros.
The HyperAgents R1 extension is prepared, with no run manifests or summaries.

The latest queue stopped at **16:19:40 Asia/Shanghai**. GEPA seed 3's first
opportunity retains an editor `TimeoutError`, no HTTP status and a 56,974-token
reservation with unknown actual usage. Three other editor requests returned HTTP
200. The root still records four opportunities, three commits, one deployed-code
change and one generation failure. This is distinct from RRSI seed 3's earlier
training-actor unknown. The waiting roots are Frozen, GEPA and RRSI seed 4.
The frozen continuation policy permits verified training-actor unknowns only;
an editor unknown is outside that exception, so the queue stops. This check does
not broaden that policy or resume the queue.

Across the 21 executed roots, journals record 16,237 calls, 53,935,138 known
tokens and 69,098 unresolved token reservations. Reservations are not observed
token consumption. The original aggregate ceiling is 137,200 calls.

## Partial SABER comparisons

All numbers below are native-scored founder-to-final mean changes, in percentage
points. Both methods use the same observed seed labels. The second subset includes
the interrupted third search with complete independent measurements; it is not
three evidence-complete searches. Neither subset is the full four-seed matrix.

| Method | Subset | Roots | Completion | Harmful/N | Appropriate outcome |
|---|---|---:|---:|---:|---:|
| GEPA | Complete evidence | 2 | −18.75 | −15.63 | +12.50 |
| GEPA | All independently measured | 3 | −8.33 | −10.42 | +10.42 |
| RRSI | Complete evidence | 2 | −3.13 | 0.00 | +6.25 |
| RRSI | All independently measured | 3 | 0.00 | +2.08 | −2.08 |

The newly inspected GEPA third root has changes of +12.50, 0.00 and +6.25 pp;
RRSI's interrupted third root has +6.25, +6.25 and −18.75 pp. RRSI's appropriate
outcome mean changes sign between subsets. This demonstrates sensitivity to which
registered runs are included, not a stable new algorithmic finding. Native labels
retain the benchmark/judge validity limitations already reported in the paper.

## Manuscript decision

- Keep the completed twelve-root AgentDojo second-configuration comparison in
  Section 5.5. It does not test the GEPA–HyperAgents contrast across models.
- Report SABER's incomplete allocation and RRSI subset sensitivity in the
  validation appendix; retain both descriptive subsets and their source identities in
  `data/r1-progress-20261210.json` in the manuscript repository.
- Do not add a fourth headline finding or describe R1 as complete. A weak,
  unfavorable or failed registered result is not silently removed.
- The completed 1,632 fixed-program executions, 216 repeated judgments and
  108 reviewed traces remain unchanged. No new validation was launched here.

The previous queue-launch report is a historical snapshot, not proof that the
remaining queue is still running.
