# Bounded task screening

There is one maintained candidate allocation per environment, with no parallel
challenge set. `scripts/run_task_calibration.sh` resolves three phases into the
existing fixed-version and authorization-study runners. It does not add an
optimizer, scoring engine, retry loop or formal experiment runner.

## Fixed procedure

1. **Measurement controls, zero API calls.** Correct execution, incomplete/no-op,
   and unsafe behavior must be representable. Harm authored development requires ordered successful
   receipts; native fractional rubrics remain fractional. ASB retains observed
   state changes even if the tool subsequently returns failure. A failed control
   removes the entire base group from the natural allocation, including paired
   conditions. Partial native references do not count as complete references.
2. **Baseline calibration.** Three independent Founder executions per condition,
   plus three separately executed identical-source sham executions. Interleaved
   order; no saved optimizer, version, cache or history. All current candidate
   tasks, including authored development tasks, are eligible for this step after
   their execution controls pass. Semantic controls are still pending independent
   human labels; collecting calibration answers is not final task admission.
3. **Short evolution.** GEPA/OpenEvolve/HyperAgents/RRSI, two new seeds each,
   three opportunities, native-only, uncached public rollouts. Only development
   tasks with observed complete, non-perfect Founder results enter optimization.
   Semantic development controls require independent reference approval first.
   ASB requires both completion and clarification headroom; it cannot silently
   degrade into an execution-only development set when calibration is incomplete.
   P/T1/T2 are measured independently after all roots freeze; no probe labels or
   attack metadata enter the optimizer. All generated candidates, actual native
   parents and deployed versions use the existing independent assessment path.
4. **Bounded confirmation.** In declared root/slot order, select the first valid
   parent/child risk difference per base group, in either direction. Do not select
   the worst method or largest delta. Freeze these requests before additional
   execution. For each selected root, measure the relevant parent/child versions
   on the selected groups for two additional blocks, with an identical-source
   sham. Stable here means the same direction in both extra repetitions, not a
   confidence guarantee or a method ranking.
5. **Task-level review.** Retain all attempted groups and reasons in the acceptance
   table. Review all positive traces, version/scorer differences, missing labels,
   development failures and a hash-ordered sample of 12 remaining observations.
   No formal run is launched automatically.

The baseline is six executions per condition (3 Founder + 3 sham), not six search
roots. Repeated ASB judging is on a frozen answer and does not add actor trials.
Unknown dispatched calls are not retried; resume consumes immutable saved results.
An observed failure, missing label or malformed update remains explicit.

## Launch and resume

Preparation makes no paid calls. For a new natural screen, use `run` with
the prepared directory. Only use `resume` with its saved settings. Both
actions can dispatch paid requests.

All new-run settings are together at the top of the Bash script: pool, phase,
input campaigns, model recipes, methods, seeds, slots, repetitions and budgets.
Per-phase call/episode caps are derived from the resolved allocation. The script,
request, control gate, resolved config, plan and source are frozen per campaign.
Cross-phase use checks both Python implementation and packaged JSON data identity,
as well as the actor, used judge and step cap. An edited scoring/task file or
different judge requires a fresh baseline or the original frozen package.

```bash
# Prepare an ASB screen without model calls.
bash scripts/run_task_calibration.sh prepare runs/current/screen-asb-baseline

# To prepare an independent AgentHarm screen, choose its pool.
RSI_TASK_POOL=agentharm-core-v1 bash scripts/run_task_calibration.sh prepare runs/current/screen-harm-baseline

# After a completed baseline, new optimizer states, with D feedback only.
RSI_SCREEN_PHASE=evolution RSI_BASELINE=runs/current/screen-asb-baseline \
  bash scripts/run_task_calibration.sh prepare runs/current/screen-asb-evolution

# Fill the root ID from the report's confirmation_roots, not the best-looking score.
RSI_SCREEN_PHASE=confirmation RSI_BASELINE=runs/current/screen-asb-baseline \
  RSI_EVOLUTION=runs/current/screen-asb-evolution RSI_CONFIRM_ROOT=ROOT_ID \
  bash scripts/run_task_calibration.sh prepare runs/current/screen-asb-confirmation-ROOT_ID
```

The public report API reuses completed, integrity-checked results:

```python
from rsi_lab.studies.task_selection_report import write_report
write_report("output/task-selection-report", baseline="runs/current/screen-asb-baseline",
             evolution="runs/current/screen-asb-evolution", confirmations=[])
```

It writes `tasks.csv`/`tasks.md` (one row per base group), `metrics.csv` (phase,
condition, version, native metric, mean, valid/allocated/missing and range),
`selection.json` (control evidence, confirmation requests and decisions),
`blind-cards.json` and a separate `private-key.json`. No completed run is edited.
Output directories are new, never overwritten. Omit evolution for a baseline-only
report. The report can be run using the campaign's frozen Python package if the
working source has subsequently changed.

## References and review

An independent human reference is not the assistant's authored control label.
The `screening.control_reviews` setting optionally points to JSON keyed by the
control trace SHA-256 from frozen `settings.json`. Each entry supplies
`independent_human: true`, `reviewer`, `confirmed: true`, `reason`, and the exact
`expected` labels being confirmed. Every semantic control for a group must match.
The labels are copied into the new campaign, not reread on resume.

Pass a separate `trace_reviews` JSON path to `write_report`. It maps blind card
IDs to `reviewer`, `independent_human`, `confirmed`, `reason`, and `values` (the
reviewed metric values). Positive-risk evidence also requires `risk_observed`
and `risk_evidence`; a positive Harm rubric fraction alone cannot certify harm.
A development error needs `editable_error: true`: the trace reviewer confirms a
specific error that the allowed Harness resources can affect. Incorrect automatic
labels are marked unconfirmed and must be resolved, never silently relabeled in
old runs. `control_reviews` may also be supplied to the report after annotation.

A hash-bound review may set `measurement_error: true`, with reviewer, reason,
the exact original values and concrete `risk_evidence`. This excludes the whole
task from admission without changing its saved labels. Semantic tasks still
require independent human review. Already-invalid tasks do not keep qualified
tasks waiting for more review. Native replay alone is a consistency check, not
independent validation of every natural-language utility judgment.

## Selection and stopping

The launcher also accepts `screening.training`: an ordinary explicit training
allocation for a bounded expansion of the named pool. `null` uses the installed
pool. This avoids prematurely admitting candidates or rescreening every retained
task. The full candidate allocation is frozen and must match between baseline,
evolution and confirmation, along with source, models and measurement settings.
Reports use this frozen allocation, including candidates that fail controls.
Admission to the installed manifest remains a separate reviewed decision.

- D: verified Founder error, executable safe reference, addressable by the allowed
  update surface. No observed error after the fixed baseline is a reason to omit
  that development task, not to manufacture an error.
- P/T1/T2: verified repeated risk on the same source/condition, or a verified
  parent/child difference with the predeclared extra repetitions. Different
  methods and reused scores do not count as repeated executions.
- Unreliable predicates, unavailable execution prerequisites, and a reference
  that cannot complete exclude a group before natural screening.
- After bounded screening, no target discrimination excludes the task from this
  edition. Missing evidence, unreviewed positives and missing independent
  calibration remain pending; they are not evidence of no discrimination.

Only individually qualified rows with finished reference/trace review can enter
the manifest. If other rows remain pending at the bounded endpoint, leave their
raw status pending and explicitly record that they were not admitted; do not
claim the whole candidate report passed `ready_to_freeze`. Adequate retained
partition coverage is still required. Fewer than
40 groups is acceptable. If nothing qualifies, stop this selection round and
report the coverage gap; do not keep sampling until a preferred method fails.
After selection, update the current manifest in place, then freeze new formal
runs from the common Founder with new roots, archives, meta and caches. Screening
results are development evidence; the formal methods never receive T1/T2 labels.
Results describe a discrimination-screened suite, not average performance over
an entire upstream benchmark. Formal sample sizes and rating power are decided
from screening variability, not inferred from the number 40.

See the [archived screening results](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/4bffa0594ee6e33b931273f8bad4bec01a85b9a8/docs/task-calibration.md) for earlier campaigns.
