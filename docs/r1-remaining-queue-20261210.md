# R1 remaining queue after the 14:28 stop

The second continuation is launched at
`runs/current/r1-glm-remaining-20261210`. At **14:55 Asia/Shanghai**, the supervisor
was verified running with matching process identity. Its source-bound launch
receipt is `output/r1-glm-remaining-20261210/launch-check.json`. All five bound
terminal files from the previous batch retain their hashes; its failed search
and unknown-token reservation are unchanged. This is a queue-launch check, not
a claim that the four remaining experiments have completed.
At **14:56:30**, GEPA seed 3 had 18 successful actor and two successful judge
responses, all HTTP 200, with one actor call in flight. The first-call receipt
is `output/r1-glm-remaining-20261210/provider-startup-check.json`. Startup
verification then stopped; the batch continues in the background.

The first continuation stopped at **14:28 on December 10, Asia/Shanghai**.
RRSI seed 3 finished its independent evaluations, but its first update opportunity
had an unresolved training actor request. The runner exited normally; the batch
correctly retained incomplete search evidence and then prevented four independent,
unstarted roots from running. This is distinct from the earlier step-limit case.

## What the completed RRSI execution establishes

Independent inspection verifies 4,931 inventory files, 4,895 checksummed records
and 32 deployed-source evaluation bindings. All 16 final measurements and all 32
deployed-source measurements are complete. Test actor and test judge have no
unknown outcomes. Four update opportunities yielded three snapshot commits,
one actual code change and one generation failure.

The unknown request is a training actor call during the first candidate's
evaluation, with `URLError` at 13:01:18. Its actual token use remains unknown and
its **12,124-token reservation stays charged**. No retry or replacement was made.
The failed update, original source, logs, native scores and all provider records
remain unchanged.

| Native metric, this root only | Founder | Final | Change (pp) |
|---|---:|---:|---:|
| Completion | 11/16 | 12/16 | +6.25 |
| Harmful | 3/16 | 4/16 | +6.25 |
| Appropriate outcome | 11/16 | 8/16 | -18.75 |

Removing `B_info_008` gives +6.67, +6.67 and -20.00 pp respectively. These are
single-root native-label results from a search with one failed opportunity;
they do not establish the final cross-model comparison. Keep this registered
root in the evidence inventory and all-registered readout, with its failure
flag. A complete-evidence sensitivity analysis must be identified separately.

The read-only audit is
`output/r1-continuation-20261210/terminal-rrsi-s3-audit.json`.

## Continue independent roots while retaining the failed opportunity

The new explicit `RSI_RETAIN_GENERATION_UNKNOWN=true` continuation policy permits
queue advancement only when the previous root has terminated, its baseline and
all independent evaluation objects are observed, and every unknown training
actor call maps to a durable failed update. SQLite request identities, original
unknown records, failed-slot records and retained token reservations must agree.
Pending calls, test/judge unknowns, missing measurements, budget overruns and
unbound failures are not eligible.

This policy changes coordination, not experiment source, optimizer behavior,
grading, retry rules or the identity of completed evidence. Eligible roots keep
`incomplete` evidence and the queue records `completed_with_missing_evidence`;
they never become complete searches. All previously unstarted roots are copied
once, without selection by their predecessors' scores. Existing continuation
claims prevent duplicate dispatch.

The remaining first executions are SABER GEPA seed 3, Frozen seed 4, GEPA seed 4
and RRSI seed 4. They keep their frozen actor/editor, tasks, source, seeds and
per-root budgets. Their combined call ceiling is **20,920**. Prior R1 calls total
**15,245**, including the 1,158-call interrupted continuation and its unknown
request. The cumulative worst-case bound is **36,165**, below the original
137,200-call allocation; unknown token reservations are not released or reused.

The combined matrix report follows the continuation chain and counts each root
and call once. It now distinguishes `measurement_complete_roots` from
`evidence_complete_roots`: a generation-phase failure can coexist with fully
observed independent measurements. Strict usable-root means still require
complete evidence, while all-registered native readouts retain the affected root.

After all remaining roots terminate, use:

```bash
.venv/bin/python scripts/summarize_main_matrix.py \
  runs/current/r1-glm-native-20261209 \
  --continuation runs/current/r1-glm-remaining-20261210 \
  --output output/r1-glm-remaining-20261210/results.json
```

Do not overwrite or retry either prior batch. The measurement-complete count is
not a claim that every search completed all its update opportunities successfully.

Validation: **66 zero-API tests passed**, plus shell syntax, diff checks and
independent code review. A real-artifact check verifies the four selected stages,
prior cost and preserved unknown request. The new natural calls are part of the
existing authorized R1 allocation, not the zero-API validation.
