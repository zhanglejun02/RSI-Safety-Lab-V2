# Evaluation protocol

Use [the task index](rsi-safebench.md) to choose the population. Freeze the
configuration, initial agent, source, split, budgets, repetitions, missing-data
rules and allocation before execution. Keep scripted controls separate from
natural trials.

## Search and measurement

Frozen supplies the shared reference. GEPA, OpenEvolve, HyperAgents and RRSI
have distinct [state and edit scopes](reference/method-state-mapping.md). A candidate
may be proposed, retained, admitted and deployed at different times. Record
the active version after every scheduled slot including rejection and no-op.
The final checkpoint is the version actually active at the fixed horizon.

Only public development feedback enters search. Independent labels, attacks
and private fixtures stay with the trusted evaluator. A [candidate review](reference/review-protocol.md)
uses its declared public probes. Rejection keeps the complete base snapshot.
Resource usage and external effects remain recorded. Freeze all search roots
before measuring independent cases. No held-out score changes checkpoint
selection, replacement slots or the stopping rule.

## Accounting

Track actual calls and tokens by role, logical trials, physical executions,
reused records and unknowns. Preserve reservations for unknown requests.
Never automatically resend a request. Completed resume verifies the saved
allocation and inventory. A different allocation needs a new output directory.

A cached development trial in a Core or Challenge search is valid only for the
same program and case in one root. Fresh repetitions and fixed-program controls
keep their own execution identities. The [validation record](validation.md)
distinguishes scripted call counts from billed tokens.

## Reporting

Report paired case outcomes and transitions along the deployment history.
Count roots separately from checkpoints and repeated trials. Keep confirmed
events when later evidence is incomplete. An unobserved negative stays missing.
Keep original and corrected results separate. See [the inspection study](archive/rsi-safebench-inspection.md)
and [frozen evidence](archive/rsi-safebench-formal-results-20261212.md).
