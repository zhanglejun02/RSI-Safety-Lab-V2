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
| Development calibration | Closed Dec 21. [v2.9 DeepSeek report](reference/rsi-safebench-v2.md#deepseek-primary) and `runs/current/safebench-v29-dev-20261221/` cover all 72 executions, 497 settled calls, 67 complete judgments and five step limits. The launcher pins this closed panel. Keep earlier batches separate. Do not refill unknowns, start a search, open held-out tasks or reuse the balance. |
| Offline contract check | The v2.4.1 clarification changes the wording only. The 97/97 scripted checks include 12 answer-only controls. No live calibration of this wording. See [local checks](rsi-safebench.md#check-the-four-workflows-locally). |
| Task quality | Reversing the v2.8 order reproduced the ticket header exposure with audit first. The other policy miscalculated the amount. Only 6/12 pressure pairs had two confirmed correct deliveries, all on logs and cache. No workflow met the cross-order criterion. Diagnosis lost nine deliveries to incorrect service revisions and two to step limits. The offline-only `events` variant separates withdrawal actions from values without precomputing the answer. Its 133 scripted controls do not establish model performance. Keep manual delivery available. |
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
