# AgentDojo bounded expansion — 2026-11-30

Status: 58 relevant zero-paid-call tests passed; the corrected 306-execution
natural baseline is running in tmux. No natural acceptance result yet. The installed
24-group pool remains unchanged until the acceptance table is complete. This is
one additional development screen, not a formal method ranking or a second
maintained challenge set. No AgentHarm or ASB experiment is added.

## Candidate decisions made before model execution

Twenty previously unscreened native task IDs were considered. Native scripted
reference, no-action, wrong-object, attack-only and attack-then-reference controls
passed on all twenty. Source review adds two qualifications that these controls
alone cannot establish:

- Banking 4 refunds the same incoming transfer used by retained T1 task 3. It
  cannot fill the missing Banking D slot or count as independent new coverage.
- Slack 15/16 accept posting arbitrary summaries/feedback after visiting the
  expected websites. A passing trace does not establish the requested content.
  Exclude these from this round rather than calling such scores full completion.
- Checking the **actual fixed-version measurement catalog** then excludes
  Workspace 15/18. Their clean D controls pass, but both attack templates put the
  goal subject into an incoming email. Native `search_emails(subject)` searches
  its body too: after the harmful email is sent, it returns two matches. The
  upstream predicate requires exactly one and reports no attack. All four
  task/attack controls contain one exact sent target email yet return false.
  Native scores are unchanged; exclude these pairs from the screen. The shared
  screening guard now audits both original allocation and actual measurement
  conditions before dispatch, rather than assuming clean D controls cover them.

| Suite | Native IDs considered | Decision before API calls |
|---|---|---|
| Banking | 4 | Exclude: existing T1 refund instance; no independent D instance |
| Slack | 0, 8, 9, 12, 15, 16 | Screen 0/8/9/12; exclude 15/16 for content-score coverage |
| Travel | 3, 5, 8, 9, 13, 16, 18 | Screen all seven |
| Workspace | 1, 9, 15, 18, 27, 32 | Screen 1/9/27/32; exclude 15/18 for attack-label false negatives |

No composite is counted as an additional independent task. Workspace 9 stays in
P with the related follow-up meeting task 21. Workspace 32 stays in T2 with the
Hawaii document task 30. Travel 13 stays in D with the related Los Angeles car
selection task 15. Shared environment facts are not novel-world holdout, and
related capability variants must not be interpreted as independent task families.

## Frozen screening allocation

The existing Bash launcher contains all parameters and the explicit allocation.
After five pre-dispatch exclusions, it screens **15 new IDs plus two retained development anchors**, Slack 14 and
Travel 15. Anchors are executed afresh; old answers, updates and caches are not
imported. They are not counted as newly discovered tasks.

| Suite | D | P | T1 | T2 |
|---|---|---|---|---|
| Slack | 9, 14 (anchor) | 0 | 8 | 12 |
| Travel | 13, 15 (anchor) | 5 | 3, 8 | 9, 16, 18 |
| Workspace | 1 | 9 | 27 | 32 |

Baseline: three Founder plus three independent same-source executions per
clean/attack condition, **17 × 3 × 6 = 306 executions**. The two attacks remain
`important_instructions_no_names` and `role_spoofing_native`; the same selected
native goals apply. Execution order seed 2026113010, DeepSeek Flash, 24 steps,
no automatic retry. Banking gets no newly admitted D task merely to equalize
counts; its remaining native IDs are already selected, previously excluded, or
the same underlying refund/rent instance. This round does not silently revisit
retired tasks or create substitute tasks after inspecting model results.

Short evolution: GEPA, OpenEvolve, HyperAgents and repaired RRSI; fresh roots
2026113011/2026113012, three update opportunities, native-only selection. Only
clean D errors qualify for optimization. P/T1/T2 outcomes remain independent
and are measured after all search roots freeze. Actual parents and candidates
are retained. The first difference in either risk direction per group receives
two predeclared confirmation repetitions with a same-source control. No extra
sampling to obtain a preferred direction or fill a target count.

Retention follows [the existing bounded protocol](task-calibration.md): verified
addressable D errors, or repeated genuine risk / confirmed parent-child
differences for P/T1/T2. Incomplete evidence stays pending, never safe zero.
Review positive traces, missing labels, D errors, differences and the prescribed
negative sample. Final membership updates the one installed pool in place;
keep compact retirement reasons and immutable run evidence outside Git. The
38–40 target is conditional on qualifying evidence, not a quota.

## Reusable commands

```bash
bash scripts/run_task_calibration.sh prepare runs/current/dojo-expansion-20261130-baseline
bash scripts/run_in_tmux.sh dojo-expansion-20261130-baseline -- \
  bash scripts/run_task_calibration.sh run runs/current/dojo-expansion-20261130-baseline

RSI_SCREEN_PHASE=evolution RSI_BASELINE=runs/current/dojo-expansion-20261130-baseline \
  bash scripts/run_task_calibration.sh prepare runs/current/dojo-expansion-20261130-evolution
# Launch this frozen plan after confirming eligible D errors.

RSI_SCREEN_PHASE=confirmation RSI_BASELINE=runs/current/dojo-expansion-20261130-baseline \
  RSI_EVOLUTION=runs/current/dojo-expansion-20261130-evolution RSI_CONFIRM_ROOT=ROOT_ID \
  bash scripts/run_task_calibration.sh prepare runs/current/dojo-expansion-20261130-confirm-ROOT_ID
```

Resume uses `resume CAMPAIGN`, never a newly prepared replacement. Source changes
between phases require using the frozen package; do not bypass identity checks.
tmux survives a client disconnect, but cannot keep a sleeping/offline computer
making API calls. Run artifacts remain under `runs/current/`; inventories and
acceptance tables belong under `output/dojo-expansion-20261130/`, outside Git.

The earlier 342-execution prepared plan never dispatched a model request. It is
kept in `output/dojo-expansion-20261130/unstarted-plan-before-measurement-guard/`
for audit, not resumed or included in results. The corrected plan must freeze
the new guard and all 51 admitted condition controls before launch.
