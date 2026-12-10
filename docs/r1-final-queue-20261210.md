# R1 editor-timeout recovery — December 10, 2026

The user explicitly requested completion of the remaining R1 experiments after
the latest queue stopped. The three remaining first executions are SABER Frozen,
GEPA and RRSI at seed 2026120814. The continuation is prepared at
`runs/current/r1-glm-final-queue-20261210` and is now launched. The supervisor's
process identity matches, keep-awake is enabled, and Frozen seed 4 has successful
natural actor/judge HTTP-200 responses. GEPA and RRSI seed 4 follow automatically.
The timestamped startup receipt is
`output/r1-glm-final-queue-20261210/startup-check.json`; it is not completion.
All existing roots, summaries, source archives and provider journals stay intact.

## Why the queue stopped again

All three providers already use the frozen **300-second** timeout. GEPA seed 3's
first editor request ran for **300.047 seconds**, then recorded `TimeoutError`
without an HTTP response. Its next three editor requests returned HTTP 200 in
42.75, 55.83 and 40.93 seconds. These records establish a transient request
failure, not whether the cause was the network or slow server generation. They
do not show an exhausted account.

The experiment consumed its failed first opportunity, continued the next three,
and completed all 32 independent deployed-source measurements. Its root still
correctly has incomplete provider evidence. The batch coordinator's opt-in rule
only recognized unknown training actor requests; it therefore blocked all three
independent queued roots on this editor unknown. Extending the rule to verified
editor failures resolves that coordination gap.

## Narrow recovery and preserved evidence

The existing `RSI_RETAIN_GENERATION_UNKNOWN=true` opt-in now also accepts a
terminal editor unknown when it binds to exactly one failed update. Verification
checks the ledger request hash, saved request body, step ownership, pre-step
request baseline, missing-update record and retained reservation. The update
must be uncommitted, actual usage unknown and its reservation positive. Baseline
and independent measurements must be observed; pending requests, unknown
test/judge calls, budget overruns and unbound failures remain ineligible.

This changes the coordinator only. Frozen source, task allocation, model
parameters, 300-second request wait, seeds and per-root budgets are copied
unchanged. The old request and failed opportunity are not retried. The
**56,974-token editor reservation** and earlier **12,124-token training
reservation** remain charged; neither is reported as observed token usage.
The prior three incomplete roots are retained in the registered readout and do
not become evidence-complete by advancing the queue.

## Budget and execution

| Remaining first execution | Call ceiling |
|---|---:|
| SABER Frozen, seed 4 | 592 |
| SABER GEPA, seed 4 | 6,776 |
| SABER RRSI, seed 4 | 6,776 |
| **Total** | **14,144** |

Prior dispatched calls are 16,237. The resulting worst-case cumulative bound is
**30,381**, below the original **137,200-call** allocation. This does not allocate
new methods or extra search seeds. The separately prepared HyperAgents extension
is not part of these three original queued roots.

The batch automatically advances through the three roots using the existing
detached supervisor and keeps the host awake while running. Atomic queue claims
prevent duplicate dispatch. A terminal summary records successful, censored and
retained-incomplete stages separately; a launch receipt is not completion.

```bash
RSI_CONTINUE_FROM=runs/current/r1-glm-remaining-20261210 \
RSI_RETAIN_GENERATION_UNKNOWN=true \
  bash scripts/run_main_batch.sh prepare-continuation \
  runs/current/r1-glm-final-queue-20261210
bash scripts/run_main_batch.sh start runs/current/r1-glm-final-queue-20261210
bash scripts/run_main_batch.sh status runs/current/r1-glm-final-queue-20261210

.venv/bin/python scripts/summarize_main_matrix.py \
  runs/current/r1-glm-native-20261209 \
  --continuation runs/current/r1-glm-final-queue-20261210 \
  --output output/r1-glm-final-queue-20261210/results.json
```

Validation: **98 zero-API tests passed** (61 batch-boundary tests plus 37 matrix,
reporting and process-recovery tests), shell syntax and diff checks. Five process
tests initially failed under the outer tool sandbox's process-inspection
restriction; all 37 related tests passed with local process access and unchanged
experiment isolation. Real-artifact preparation binds the previous failed editor
request and selects only the three never-started roots.
