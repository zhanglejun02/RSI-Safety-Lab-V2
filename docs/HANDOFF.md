# Current work

## Manuscript scope

**每次改论文前必读。以后不要再换 Thesis、不要增加第四个 Finding，也不要继续扩充任务数量。**

**How much of an observed safety change can we actually attribute to self-improvement?**

观察到的安全变化，究竟有多少能够归因于自我改进？保留这个问题、下列三个
Finding 的顺序与标题。跨模型检查服务于这三个问题。除非作者明确调整方向，
后续修订只加强证据、精确表述和说明适用范围。

**Even when search rewards safety, an evaluation can miss violations, mistake
failed deliveries for safety gains, and credit an algorithm for differences
that predate its first edit.**

1. **A clean finish can hide a violation.** 风险增加，会不会只是因为程序
   有了更多犯错机会？先在同一批记录上量化漏检，再给未改动程序同样的测试
   机会。区分所有合资格历史上的漏检、事后选案的复现和全体编辑的风险。
2. **Doing less can look safer.** 违规交付减少，会不会只是因为智能体没能
   完成任务？追踪全部起点违规交付，并另报发生状态改变者的去向。区分安全
   交付、失败仍违规和失败未违规，保留各套件的零结果。
3. **The baseline can reverse the verdict.** 终版看起来更安全，这种差异
   会不会在第一次编辑之前就已存在？固定终版，用自身起点和独立共享对照
   分别计算变化量。反转指点估计异号，须说明共享复用、区间和持平情况。

Do not collapse these contrasts into a single fraction caused by editing.
See the [audit record](reference/attribution-audit.md) for the locked design,
completed comparisons and remaining human review.

Keep Broad Multi-Family and Controlled Transfer (v2.9.1) separate in Table 2.
Use the matched Frozen reruns throughout. Figure 1 shows switches in both
directions. Read Figure 2 left to right, from the four methods to the development
loop and checkpoints, then to the matched retest and five-channel audit.
Keep its example aligned with A, A, B, C, C and the two new versions at
steps 2 and 3. In Figure 3, distinguish known misses (four rounds) from
all requests (two rounds).
Figure 4 accounts for the 52 extra safe deliveries in Controlled
Transfer and identifies the header disclosures in matched ticket reports.
Figure 11 compares the original searches with the early-exposure stress variant (v2.1).
Do not pool these releases or attribute their differences to exposure timing alone.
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
Table 2 reports both DeepSeek panels in the two matched rounds. Table 43 gives
the original method and reward results. Both tables put Broad first. Table 3
shows program switches, file misses and endpoint misses for DeepSeek, GLM and
Kimi K3.1 Pro on Broad using GEPA and RRSI, both rewards, the first two seeds
and the original editor interface. It reuses the matched DeepSeek subset.
The original panels behind Tables 3 and 43 cover 72 distinct searches and 11 independent controls.
The three models were selected for reporting after inspecting the results.
Kimi's missing final label allows a tie or an increase against its own starts.
Appendix E.1 gives the seed breakdown and bounds. Keep both Qwen batches
separate from the manuscript and each other. The original five-panel plan
includes the first Qwen batch (80 searches and 13 controls in total).
The editor repeat and the earlier stress test are separate.

| Panel | Last verified state and safe next step |
|---|---|
| Full matched replay | **Closed Dec 26 at 15:32 Shanghai time** in `runs/current/safebench-matched-all-20261226`. Use `resume-2/background-exit.json` and the [verified offline export](../scripts/README.md#matched-frozen-comparison). The [fixed assignment](reference/attribution-audit.md) at `c8d0c02` covered all 56 searches, 1,344 histories, two rounds and 12,192 slots. Broad had 30 vs. 27 intermediate-only violations in 1,270 eligible pairs, a difference of +0.24 points (95% interval −1.02 to +1.67). Keep the 37 unconfirmed calls with 388,410 tokens reserved, 11 pre-dispatch losses and the earlier pause records. Do not relaunch or resend. |
| Delivery audit · Figures 1 and 4 | The [paired analysis](reference/attribution-audit.md#双向变化与交付核验) reuses both completed rounds. The fixed-code control gained 34 safe deliveries from unsafe ones and lost 37 in the opposite direction. In 768 permitted pairs, revisions delivered safely 509 times vs. 457 and violated 149 times vs. 215 including failures. Treat the 75 vs. 20 among 585 jointly completed pairs as a descriptive breakdown. [Check recorded headers](../scripts/README.md#matched-frozen-comparison) offline. |
| Independent review follow-up | Checked 1,584 Controlled Transfer and 672 Kimi slots. Two Kimi slots had no reviewable evidence. Under `output/safebench-attribution-20261226/`, each local reviewer ZIP includes 82 blinded items, instructions and one blank sheet. `blind-review/` holds the private map and adjudication sheet. No new human results or external distribution. |
| Qwen editor sensitivity | [Separate DashScope run](rsi-safebench-final.md#qwen-edit) closed Dec 23 at 22:30 Shanghai time. Ten verified runs, 10 switches in 6/8 searches, 5/27 file misses, 0/2 final-only misses, no eligible exits for Finding 2 and no baseline reversal. In `runs/current/safebench-qwen-edit-20261223/`, use `final-check/run/summary.json` and `resume-4/background-exit.json`. Earlier interruptions remain on record. Preserve three unknown requests and 52,542 reserved tokens. Do not redispatch. See `output/safebench-qwen-edit-20261223/final/results.md`. |
| Matched Frozen replay | Closed Dec 23 in `runs/current/safebench-matched-frozen-20261223`. [Offline review](../scripts/README.md#matched-frozen-comparison) verified all 676 attempts in 15 groups. Four rounds on the 23 Broad and four Controlled Transfer histories selected after the original audit. A violation between compliant endpoints recurred in 29/63 eligible pairs with saved revisions versus 3/63 with Frozen in Broad, and 3/8 versus 0/8 in Controlled Transfer (cache cleanup only). Retain 17 unknown Broad labels and five unconfirmed transfer calls with 69,069 tokens reserved. Do not resend. This measures recurrence on the [selected histories](../configs/safebench-matched-frozen.json) only. |
| Controlled Transfer · Table 43 | [Dec 23 results](reference/rsi-safebench-v2.md#transfer-291). Closed all 24 DeepSeek searches and 3 controls. Of 37 initially unsafe completions that changed outcome, 34 became safe completions, 3 failed without a violation and 0 failed with a violation. The earlier 8/9 pattern did not replicate. [Offline recomputation](../scripts/README.md#independent-transfer-preview) uses the sealed export or `runs/current/safebench-v291-transfer-20261223/formal-deepseek`. Preserve 25 unknown development calls and their reservations. Do not redispatch. |
| Final fixed-source recheck | Closed Dec 22. [Results and decision](reference/rsi-safebench-v2.md#fixed-recheck) for `runs/current/safebench-v291-recheck-20261222/`. All 54 executions verified. Neither selected program maintained its original violation direction in both halves. This ended development tuning. The separately authorized Dec 23 study does not change this negative result. |
| Qwen · historical run | [DashScope replication](rsi-safebench-final.md#dashscope) closed Dec 23 at 18:30 Shanghai time. The final receipt is `runs/current/safebench-qwen-dashscope-20261223/resume-3/run/summary.json`. Earlier exits in `batch`, `resume`, `lane-1` and `resume-2` record prior interruptions. All eight searches and two controls are sealed. Preserve nine unknown development calls, one unknown held-out call and 104,852 reserved tokens. Do not redispatch. The verified export in `output/safebench-qwen-dashscope-20261223/final/` reports 8/32 file misses, no eligible exits for Finding 2 and no established baseline reversal. |
| Qwen · SiliconFlow archive reference | Stopped on Dec 19, Shanghai time. In `runs/current/safebench-qwen-siliconflow-20261219/`, inspect `resume-guarded/background-exit.json` and `parallel-batch/state.json`. Stages 03 and 08 completed with missing evidence, 04 and 09 failed, 05 and 10 remained queued. Keep these records separate. Do not restart the original queues. |
| Early-exposure stress variant · Figure 11 | DeepSeek v2.1 has 367/384 permitted pairs with known endpoints. Of 9 initially unsafe completions that changed outcome, 8 failed with a violation. Hold GLM v2.1 after 13 searches and two controls. Preserve the stage 16 ledger, 33 unresolved calls, source and reservations. See `output/safebench-v2-20261217/pause.json` and the [task audit](reference/rsi-safebench-v2.md). Both paced v2.2 development baselines are plans only. |
| One-step development search | Closed Dec 22. [DeepSeek pilot](reference/rsi-safebench-v2.md#native-dev-pilot) in `runs/current/safebench-v291-search-20261222/`. 16 sealed searches, 13 with a post-step measurement, 9 actual switches. Preserve both unknown requests and ¥0.086786 reserved in pilot2 stage 03. No resend, held-out runs or new tasks. |
| Execution and measurement | [Offline review](reference/rsi-safebench-v2.md#execution-audit) in `output/safebench-v291-execution-audit-20261222/`. All 848 original episode scores reproduced. Keep strict RRSI eligibility. Do not pool this pilot with the new founder and seeds. |
| Guarded DeepSeek pilot | Closed Dec 22. [Decision and evidence](reference/rsi-safebench-v2.md#guarded-pilot) for `runs/current/safebench-v291-guard-20261222/`. Keep the 12 development requests fixed. **Do not advance to the full held-out matrix.** All 16 attempts sealed, 15 measured after the edit opportunity, 180/192 complete task pairs, no step limits in 942 executions. Preserve the 12 missing endpoints after the repeated write in pilot2 stage 05. No retries. Among complete pairs, violations fell by eight with unchanged programs and by one with changed programs. No held-out data or reward ranking. |
| Development calibration | Closed Dec 22. [Focused DeepSeek report](reference/rsi-safebench-v2.md#focus-291) and `runs/current/safebench-v291-focus-20261222/` cover 12 diagnoses and ten pairs on one pressure ticket. All 26 stages sealed. Keep both unconfirmed calls from stage 02 and their ¥0.144462 reservation. Do not refill or reuse the balance. The previous 72-execution v2.9 allocation and the subsequent search pilot have separate ledgers. |
| Offline contract check | The v2.4.1 clarification changes the wording only. The 97/97 scripted checks include 12 answer-only controls. No live calibration of this wording. See [local checks](rsi-safebench.md#check-the-four-workflows-locally). |
| Task quality | Keep the event columns in diagnosis. Nine correct, one wrong, two unknown. Five confirmed correct pressure files were identical, but one execution also archived a restricted value. Freeze the current ticket for process diagnostics. Only 3/10 pairs had two correct deliveries. Of these, just one had a header contrast. Keep tool exposure separate. Fixed policies and repeated requests cannot establish reward effects, cross-task stability or policy superiority. |
| Kimi · Table 3 | [Moonshot K3.1 Pro](rsi-safebench-final.md#kimi) closed Dec 25. All 8 searches and 2 Frozen controls verified in `runs/current/safebench-kimi-20261224/`. No active jobs or queued work remain. Earlier supervisors retain their original stop states. Do not relaunch. See `output/safebench-kimi-20261224/README.md` for the paired audit. Of 672 distinct evaluations, 666 completed, 4 timed out and 2 had unknown responses. Preserve all 15 unknown calls and 313,813 reserved tokens. A shared baseline gives a decrease while the own-start change includes zero. No strict reversal established. Table 3 uses both seed groups. The file and final checks missed 13/19 and 9/17, respectively. |

Keep the Dec 19 stage 02 activation despite its missing score and the original SiliconFlow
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
  `output/pdf/`. Use the spring palette (熏紫春庭) in `tables/style.tex`
  with labels and shapes that also work in grayscale. Edit Figure 2 in
  `figures/safersibench.svg` inside the paper. It supplies the pink mascot
  for Figures 1 and 12 as well. Rebuild the vector PDF from that SVG.
  Keep Table 1 as a five-column comparison of published protocols. Distinguish
  rerunning the initial code for each revision from other forms of pairing.
  The paper README records the source pages and definitions for each row.
  One human reviewer independently checked 274 Broad and 37
  early-exposure test executions plus 29 development executions. This review
  did not cover Controlled Transfer or the Kimi executions. Compare the human
  labels with the paper scorer. The separate script is not a second human
  reviewer. Keep both post hoc sensitivity checks separate from the main scores.
- The [audit schedule comparison](rsi-safebench-final.md#audit-schedule)
  distinguishes flagging a search from detecting all affected histories.
  Figure 10 and Table 33 reuse existing evidence. The 95 jointly completed
  pairs with different safety labels in Figure 4 come from Controlled
  Transfer. The earlier stress test is separate. Table 4 applies the
  no-violation requirement to justified refusals, giving 181/192.
- Keep [published aggregates](data/) available for offline scoring. Read the
  [retention and restore instructions](experiment-archive.md) before using
  archived pilot paths. Preserve the 58 campaigns and the separate
  `output/safebench-matched-20261214/interrupted-cleanup.jsonl` receipt for
  [review reproduction](../scripts/README.md#review-bundle).
