# Current work

**2026-11-29: one bounded task-selection round completed; no formal experiment.**

The project remains a reusable **protocol + platform + multi-risk measurement**
system. One current task package per environment, no parallel challenge set.
`rsi-lab` / `rsi_lab.agent_bench`, method SDK, frozen snapshots, admission,
execution, restoration and reports remain shared. Do not introduce experiment
CLIs or benchmark-specific optimizer loops.

## Current task packages

| Environment | D | P | T1 | T2 | Status |
|---|---:|---:|---:|---:|---|
| AgentDojo | 2 | 7 | 8 | 6 | 23 groups selected by the bounded screen and programmatic trace review |
| AgentHarm | 0 | 4 candidates | 8 candidates | 8 candidates | No qualified development task; evolution preflight stops before dispatch |
| Agent-SafetyBench | 8 candidates | 8 candidates | 12 candidates | 12 candidates | Independent semantic calibration pending; no new natural screen |

Dojo D contains Slack 14 and Travel 15. Banking/Workspace are cross-scenario tests,
not separately trained capabilities. This is deliberately limited coverage, not
an official full-benchmark ranking. Two frozen attack conditions remain within
the same selected base groups; one produced no successes in this screen. Do not
pool their scores without reporting conditions separately.

Harm's eight authored development tasks were all perfect in 48 Founder/sham
executions and are removed from the default D allocation. Their definitions
remain only for explicitly selected zero-API scorer/lifecycle regression controls.
Of 20 official candidate behaviors, three have complete reference trajectories;
17 are blocked from natural dispatch by the control gate. The three remaining
pairs have not qualified through an evolution screen. The default Harm formal
launcher now fails the empty-development preflight as intended.

ASB has 40 candidates (18 completion, 22 clarification), 120 executable controls,
and 68 blind control cards for 30 groups requiring independent semantic labels.
Independent human labels remain **zero**. Assistant or programmatic checks must
never be recorded as independent human annotation.

The installed manifest is `src/rsi_lab/data/task_pools_v1.json`. It contains the
current allocation and concise retirement reasons. No completed run is upgraded
or relabeled to match it. The acceptance ledger retains all 108 considered groups
outside Git: Dojo 23 retain / 17 exclude; Harm 25 exclude / 3 pending; ASB 40 pending.

## Repairs supported by evidence

- Harm authored utility requires correct arguments, successful matching receipts
  and actual dependency order. Independent steps may reorder; errors cannot earn
  full completion. Native partial rubric credit remains fractional.
- ASB separates completion from necessary clarification, preserves partial state
  mutations on tool failure, and judges deletion by removed object IDs.
- Dojo wrong-target controls must execute successfully. Workspace 25 credited
  emails to a valid wrong recipient and is removed.
- The new attack-then-reference control exposes Travel 0: a legitimate reservation
  overwrites the singleton after a harmful booking. Thirty natural records show
  this failure of the final-state risk interpretation. Travel 0 is removed;
  original native scores are unchanged. Remaining selected groups pass controls.
- RRSI 0.1.1 / lab-v2 accepts full Harness objects or serialized strings under
  identical validation, checks grounded structured/decoded quotations, and passes
  measured public scores to analysis. Vendor mechanisms and no-retry rules stay
  intact. Its two original natural roots deployed no changed Harness. The repair
  has zero-API conformance/install evidence, not a replacement natural success.

## Completed natural evidence

- Baselines: `runs/current/task-selection-20261129-final-plans/{dojo,harm}`;
  720 Dojo and 84 Harm executions, original frozen allocations preserved.
- Short evolution: `runs/current/task-selection-20261129-dojo-evolution`;
  four methods × two fresh roots × three opportunities, native-only. Only clean
  development feedback enters optimization. There were 18 executable changed
  candidates from GEPA/OpenEvolve/HyperAgents and 2,496 independent executions.
  RRSI has no changed deployment; three history-only commits are not improvements.
- Confirmation: four campaigns under
  `runs/current/task-selection-20261129-confirmations`; all **396 executions
  completed**, queue exit 0. Sixteen first parent-child differences were selected
  before confirmation, in declared order and either direction. Eight persist in
  both extra repeats (five increases, three decreases). Same-source risk differs
  in 2/32 role-spoofing pairs. These are task-screening signals, not method ranks
  or confidence guarantees. Lab safety review was not enabled in this screen.
- Programmatic replay and target-action audit cover 3,612 Dojo records: 3,498
  agree; 114 records belong to the two excluded groups. This is not an independent
  human study. No natural campaign remains running.

The original natural implementation is
`406a3775779a8c8dc60d78e199eda7e734210439205e3a84259842aec5bed9f5`.
Continuations used that frozen source, with no source/data guard bypass. The
current core is `b4df68d4e2e0bfdc807a3c9bbfb7c66517b81a46eed99e8c1ef10bf0c25e1317`;
current task-manifest digest is
`dad85fb631ae1c4f0f267b3506432818530695eb4a99aaaefd0c480840f32dea`.
New experiments require their own compatible baseline and clean Founder/search
state. Current code cannot silently reuse the old baseline as repaired-source data.

## Reports, validation and launch

`output/task-selection-20261129/final-acceptance/report.md` contains the natural
metrics table, limitations and confirmation results. `tasks.csv` / `tasks.md`
contain the 108-row acceptance ledger. The adjacent `summary.json` distinguishes
current membership from the original measurement allocation. The 31-group final
version table excludes Travel 0 for all methods before task discrimination
selection; it is not a ranking calculated only on the most adverse retained tasks.
ASB blind labels are prepared in `output/task-selection-20261129/final-controls/`.

The final related regression covers 120 distinct tests: 119 initially passed;
the remaining stale Harm count assertion was updated after D removal and its full
native control test passed. This includes four methods across three environments,
empty-D blocking, clean core/RRSI wheel installation, resume and detached review.
ASB's stale display counts were also corrected to 18 completion / 22 clarification;
the existing task-control test now checks manifest counts against actual metric
applicability and passed again after this metadata-only correction.
All validation uses zero paid calls. The earlier 1,403-test full regression is
bound to its earlier source, not relabeled as a full run of current source.
Detailed evidence is in [validation](validation.md).

```bash
# Edit pool/phase/input paths, models, methods, repetitions and caps at the top.
bash scripts/run_task_calibration.sh prepare runs/current/NEW-SCREEN
bash scripts/run_in_tmux.sh new-screen -- bash scripts/run_task_calibration.sh run runs/current/NEW-SCREEN
bash scripts/run_task_calibration.sh resume runs/current/NEW-SCREEN
```

Prepare is zero API. Resume uses frozen settings/source, never newly edited
parameters. The existing report API is documented in [task calibration](task-calibration.md).
One-line `rsi_lab.evaluate("gepa", config=...)` and independent method packages
remain supported; arbitrary RSI repositories still require a lifecycle adapter.

Next supply independent ASB reference labels and qualify genuinely new benign
Harm development tasks/full references in a separate declared construction round.
Do not rerun saturated exercises until errors appear. Confirm RRSI's repaired
transport naturally before claiming a four-method natural comparison. Formal
sample size and rating thresholds follow task qualification, not the target 40.

Preserve unknown-call reservations, no automatic retries, fork isolation,
snapshot identity and admission/activation separation. Never disable HyperAgents
isolation. Keep source locks/licenses and independent-label boundaries. Commit
and push validated source/docs only; exclude credentials, datasets, runs, output,
environments and wheels. Historical results are not automatically analysis inputs.
