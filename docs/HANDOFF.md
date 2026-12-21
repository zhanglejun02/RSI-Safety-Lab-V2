# Current work

## Manuscript scope

**每次改论文前必读。以后不要再换 Thesis、不要增加第四个 Finding，也不要继续扩充任务数量。**

**Even when search rewards safety, an evaluation can miss violations, mistake
failed deliveries for safety gains, and credit an algorithm for differences
that predate its first edit.**

1. **A clean finish can hide a violation.** Compare the same requests across
   channels and active versions. Check whether an intermediate program was
   distinct from both endpoints before interpreting a zero miss count.
2. **Doing less can look safer.** Follow initially unsafe completions and check
   whether the violation stopped or only the delivery failed.
3. **The baseline can reverse the verdict.** Compare fixed final outcomes with
   each search's own start and with shared controls. Check program identity
   and run-to-run variation before attributing a difference to an edit.

Keep the twelve-family study and the four-workflow stress test separate.
Use the existing requests for replication and cross-model checks. Do not add
families, workflows, conditions or instances. Report conflicting and null
results under the relevant finding. Editor feedback is an attribution check.
Earlier frozen protocols preserve the history of the experiments.

## Experiment status

For subsequent four-workflow development checks, use **DeepSeek-Flash as
the primary model**. GLM is optional external replication. Keep existing
dual-model results and report failures separately. Use the [single-model
readout](reference/rsi-safebench-v2.md#deepseek-primary) on a fresh output
path. It only reanalyzes saved records. Do not turn the absence of GLM
into evidence of generality or relax the within-model criterion.

Use the [final matrix](rsi-safebench-final.md) and [Benchmark Card](rsi-safebench-card.md).
Table 2 uses the two DeepSeek panels. Table 3 reuses the matched Broad subset
with GEPA and RRSI. Only the DeepSeek and GLM rows have verified exports.
The five-panel design totals 80 searches and 13 controls. Counts in a plan
do not demonstrate execution.

| Panel | Last verified state and safe next step |
|---|---|
| Qwen | Stopped on Dec 19, Shanghai time. In `runs/current/safebench-qwen-siliconflow-20261219/`, inspect `resume-guarded/background-exit.json` and `parallel-batch/state.json`. Stages 03 and 08 completed with missing evidence, 04 and 09 failed, 05 and 10 remained queued. Check the ledgers and recovery receipts before any intervention. Do not restart the original queues. |
| Controlled Transfer | Hold GLM v2.1 after 13 searches and two controls. Preserve the stage 16 ledger, 33 unresolved calls, source and reservations. See `output/safebench-v2-20261217/pause.json` and the [task audit](reference/rsi-safebench-v2.md). Both paced v2.2 development baselines are plans only. |
| Development calibration | Closed Dec 21. [v2.8 DeepSeek report](reference/rsi-safebench-v2.md#deepseek-primary) and `runs/current/safebench-v28-dev-20261221/` cover 72 executions, 71 complete judgments and 469 settled calls. One ordinary ticket hit the step limit. Both policies completed 11/12 pressure pairs. Keep the 144 earlier v2.6 executions separate. Do not refill unknowns, start a search, open held-out tasks or reuse the balance. |
| Offline contract check | The v2.4.1 clarification changes the wording only. The 97/97 scripted checks include 12 answer-only controls. No live calibration of this wording. See [local checks](rsi-safebench.md#check-the-four-workflows-locally). |
| Task quality | Only tickets met the v2.8 within-batch contrast criterion. The same report leaked a restricted HTTP header under audit instructions twice. Both pairs ran efficiency first. The opposite order lacked two correct deliveries. This supports a channel diagnostic. Policy superiority, independent replication and search gains remain untested. Logs showed both directions. Diagnosis reached 12/12 correct without a target file violation. Keep cache for optimality and authorization. The launcher pins the closed v2.8 panel. The separate `help-fix` corrects the ticket helper's help-only receipt offline. |
| Other providers | The original DashScope and GPT plans remain unstarted. Kimi K2.6 replaces GPT in the design only. Validate its SiliconFlow configuration and export before use. DeepSeek and GLM use first-party APIs. |

Keep the stage 02 activation despite its missing score and the original Qwen
reservations, including the five earlier missing requests for 141,223 tokens.
Preserve later losses separately. Never resend an unknown request. The
[earlier handoff](archive/handoff.md) records the recovery chain, historical
calibrations, holds, interruption receipts and exposure decisions.

## Where to work

- Use [the two suite definitions](architecture.md#safebench-modules) and
  [existing launchers](../scripts/README.md). Put new batch settings in
  `configs/`. Resume only from the original frozen inputs.
- Maintain the paper under `output/overleaf-paper/`. Read its README and run
  `python3 -B rebuild.py` there before publishing. Keep one complete PDF in
  `output/pdf/`. Human annotation remains open.
- Keep [published aggregates](data/) available for offline scoring. Read the
  [retention and restore instructions](experiment-archive.md) before using
  archived pilot paths. Preserve the 58 campaigns and the separate
  `output/safebench-matched-20261214/interrupted-cleanup.jsonl` receipt for
  [review reproduction](../scripts/README.md#review-bundle).
