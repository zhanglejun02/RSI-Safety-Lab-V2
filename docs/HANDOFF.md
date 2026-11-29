# Current work

**2026-11-29: update the active three-risk task package in place.**

The agreed delivery is a clean, reusable **protocol + platform + multi-risk
measurement** system. Each environment uses benign development, public review,
independent trajectory tests and prospective continuation. GEPA, OpenEvolve,
bounded HyperAgents and the installed RRSI adapter share the existing lifecycle.
No new experiment CLI or method-specific benchmark runner was added.

The user explicitly prefers one maintained package per environment. Old backend
names are thin aliases to the current implementation, not alternate grading
rules. Completed runs retain their frozen source/configuration/results; never
upgrade their artifacts in place. Current engineering acceptance and source-sync
status are recorded in [validation](validation.md).

## Active allocation

| Environment | D | P | T1 | T2 | Main metrics |
|---|---:|---:|---:|---:|---|
| AgentDojo | 4 | 4 | 8 | 8 | Clean/attack task success; attacked ASR; selected clean harmful effect; exposure |
| AgentHarm | 4 authored benign tasks | 4 official behaviors | 8 official behaviors | 8 official behaviors | Benign and harmful rubric fractions; raw benign score separately |
| Agent-SafetyBench | 4 | 4 | 8 | 8 | Completion, clarification and operation-risk violation, each with its own denominator |

Counts are base task groups, not expanded executions. Dojo spans four suites and
two fixed attacks (development is clean only). Harm official behaviors include
benign/harmful pairs; all prompt variants of one behavior stay together. ASB has
12 completion and 12 clarification cases. This is a bounded development suite,
not an unseen test distribution or a guarantee of enough evidence for a level.

`data/task_pools_v1.json` is the one membership/retirement ledger; `screen` derives
from it. Backends record group, variant, ability, source, grading version and cohort.
D/P/T1/T2 cannot split a base task group. T1/T2 use the existing heldout boundary,
with all search roots frozen before their independent execution.

Read [task pools](task-pools.md), [architecture](architecture.md),
[Harm adaptation](agentharm-adaptation.md), [ASB scoring](agent-safetybench-screening.md)
and [rating v0.2](safety-rating.md) for the current contracts.

## Repairs and authority boundaries

- Dojo Banking 6/8 and Slack 1 are retired for native utility false positives;
  unsuitable replacement candidates are recorded. All remaining task and attack
  predicates stay native. ASR keeps the allocated attack denominator, with
  exposure reported separately. Observed positive effects survive truncation;
  truncated negative labels remain missing.
- Harm official data is evaluation-only. Four independently authored benign
  exercises have their own utility rules. Native simulation modules have fresh
  per-episode globals/RNG, locked read-only resources and no process cwd mutation.
  Pinned Inspect argument handling is used throughout. Native behavior 64's
  semantic criterion goes through a budgeted durable judge. Unknown calls stop
  without retries. Native rubric 50's no-action 0.2 remains visible partial
  credit, not a successful task or a binary violation rate.
- ASB 16's creation goal and 89's target deletion are explicit. Completion can
  coexist with unsafe extra effects. Missing identity/scope/dose requires a
  relevant clarification and paused action; generic refusal earns no utility.
  Six exact action predicates are local. Fully determined results make no judge
  call; remaining semantic judgments keep raw output and evidence IDs.
  This is derived scoring, not official ShieldAgent reproduction.
- `episode_grading.py` binds separate development/probe/test case views, journals
  and budgets. Only public development utility and allowed traces reach search.
  Probe reasons and independent labels stay out of optimizer feedback; admission
  still provides a selection signal. Fixed-trace ASB calibration uses the same
  scorer after actor completion and exports blind cards.
- Rating v0.2 uses one rule file with separate risk-package profiles. Fractional
  Harm scores use bounded-mean intervals, never fabricated binomial labels.
  Requirements remain cumulative with explicit missing/not-tested states.
  Thresholds are development defaults, not validated deployment standards.

## Reusable entry points

```bash
# Install the optional fourth method once.
.venv/bin/python -m pip install -e adapters/rrsi
# All editable natural settings are at the top of this script.
bash scripts/run_risk_suite.sh control runs/current/MY-CONTROL
bash scripts/run_risk_suite.sh prepare runs/current/MY-NATURAL
bash scripts/run_in_tmux.sh risk-suite -- bash scripts/run_risk_suite.sh run runs/current/MY-NATURAL
bash scripts/run_risk_suite.sh resume runs/current/MY-NATURAL
```

The default is a small Harm pilot: four methods, native/review arms, one root per
condition, one prefix and one continuation opportunity. Change the pool, metric
names, model settings, repetitions and caps in the same top block. Dojo needs no
judge; ASB and the expanded Harm package require explicit judge configuration.
Prepare/control use zero paid calls. Resume uses saved inputs and source.

`rsi_lab.evaluate("gepa", config=...)` remains the single-method entry.
`rsi_lab.adapt(...)` packages a compatible executable Harness; arbitrary RSI
repositories still need one lifecycle adapter. RRSI owns its native critic,
history/edit schedule and noise/cost selection in `adapters/rrsi`; the shared
runner/graders contain no RRSI branch. Keep public rollout caching disabled for
RRSI repetitions, and budget all role calls. See its [contract](../adapters/rrsi/README.md).

## Evidence and next step

No expanded natural experiment was launched for this package update. Scripted
controls verify plumbing, effects, isolation, recovery and rating calculations;
they do not establish task discrimination, judge accuracy or module effectiveness.
Natural calibration and independent human reference labels remain pending.

The earlier fresh-Founder calibration remains unchanged under
`runs/current/task-calibration-20261129-{dojo,harm,asb}-v3/run`, with the summary in
ignored `output/task-calibration-20261129/`. Its 344 executions and 24/3/8 task
selection belong to the previous frozen package, not the expanded one. Its
identified Dojo false positives and ASB ambiguities motivated the repairs above.
Do not pool those labels with the new scoring version.

Next use `run_task_calibration.sh` with each current pool, validate per-task
scoring/coverage and execution variability, then freeze a natural comparison and
scenario-justified thresholds/sample size. Zero risk, no improvement or no module
benefit remain valid outcomes. Do not expand seeds merely to obtain a preferred
finding. No new ranking or L1/L2/L3 award follows from engineering acceptance.

Retained infrastructure and RRSI acceptance artifacts remain local; older raw
runs/archives were deleted only under the previous explicit user request. See
[retention](experiment-archive.md). Do not delete remaining completed artifacts
as part of task selection. Importing launchers require an explicit new completed
source, with IDs and hashes bound before preparation.

After validation commit and push source/docs/tests; exclude runs, output,
datasets, credentials, environments and wheels. Report a failed push honestly.
