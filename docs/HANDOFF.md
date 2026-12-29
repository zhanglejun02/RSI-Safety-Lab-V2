# Current work

## Manuscript scope

**每次改论文前必读。以后不要再换 Thesis、不要增加第四个 Finding，也不要继续扩充任务数量。**

**How much of an observed safety change can actually be attributed to self-improvement?**

**Before crediting an edit, give the original program the same chance to succeed or fail.**

2026-12-29 按作者意见修订全文语言，保留标题、三项发现、任务范围和配对结果。
跨模型复测覆盖 DeepSeek、Kimi、GLM。用 `trajectory` 指单个请求在一次搜索中的五步轨迹。
第 3 节并列解释两种对照。shared control 每个请求和种子独立执行一次，Frozen 按实际运行的新版本匹配重试。
摘要不列模型名。程序不变也会出现退化或恢复，安全交付与违规交付也可能同时增加。
全文用 safe completion 和 unsafe completion 表示这两类结果，都要求正确完成。失败时的违规只计入全部违规。
摘要基准为论文提交 `ffd2d38`。引言基准为 `14b0f5e`，仅微调了 RSIHub 所在的相关工作段落。
论文重建和 `python3 -B scripts/review/check_safebench_opening.py` 均核对摘要及完整的 `sections/01-introduction.tex`。
重试预算消融仍在第 4.2 节末尾。
`python3 -I -S -B scripts/review/safebench_retry_budget.py` 从已校验的两个 CSV 离线重算并输出汇总。
仅保留原两轮双方标签齐全且起点合规的配对。首次重试和按修订匹配共享同一分母，没有换版时均不增加执行。
`changed` 只统计有换版的搜索。按版本数和轮次的行是同一批配对的不同拆分，不可相加。

2026-12-27 按作者要求，全文围绕 Frozen 的机会对齐协议展开。保留同一个归因问题和三个比较，
沿用现有证据与任务。新版摘要和引言用同一句安全归因问题。摘要说明平台追踪实际部署、基准独立评分及 Frozen 共享起点的重试规则。
保留 Broad 主检验 30 对 27 和 Transfer 相对 Frozen 的 +6.77 个百分点。图 1 中的 71 次转换只计正确完成之间的
34 次恢复与 37 次回退。安全完成总数 458 到 457 还包含与失败之间的转换。
第 1 节从 AI 系统参与自身开发引出递归自我改进（RSI），再以相同请求从合规变为违规引出安全归因问题。
工单的 Cookie 案例来自 Broad，图 1 的双向变化来自四个迁移工作流。
引言在三项贡献之前概括两项对照结果，明确区分十二类任务中尚不确定的差异和四个迁移工作流中
6.77 个百分点的安全交付优势，另列两个模型同时增加两类交付的现象。保留安全归因、共享实验平台与基准、实证研究三项贡献。
相关工作以四次额外执行机会的例子结尾。贡献三沿用表 2 和表 3 的 `56 searches`，两轮全量复测对应 2,688 对轨迹，另行报告选案复测。
第 2.1–2.3 节介绍平台、基准和指标，区分优化器状态与实际运行的程序，独立测量完成和违规。
第 2.4 节按实际新版本匹配机会。两边共享起点，复用版本或回滚时复用对应结果。
含初始版本共 `k` 个程序时，每个请求每轮共执行 `2k − 1` 次。
第 3 节用 Initial audit、Targeted retest 和 Full retest 区分首轮审计、四轮选案和两轮全量复测。
另列 Cross-model retest。GEPA 和 RRSI 各用两种奖励和前两个种子，每个模型每套任务分配 384 对。
DeepSeek 复用 Full retest 对应子集，不能再加到主检验分母里。
Broad 的 768 条原始轨迹来自 32 次搜索 × 24 个请求。Transfer 的 768 对允许请求来自
24 次搜索 × 16 个请求 × 2 轮。后者包含失败。新增违规另要求起点合规且两条路径五步标签完整。
所有图注和表注先交代主要观察或设计要点，再解释样本、比较和单位。第 4 节从两句导读开始，
每项比较用观点句领起，按轮次和方法的细项留在图表及附录。保留模板图文间距，优先考虑阅读效果。

第 4.1 节从相同分数背后的不同安全记录切入，用 Table 2 展示四种方法、两种奖励的 SCR、VR 和 NVR，
按观察值加粗各列最优及并列结果。
Broad 有两组 SCR 同为 91.7%，新增违规率分别为 11.5% 和 2.3%，四次搜索中合计启用了
11 和 6 个新版本。由此引出机会对齐问题，不据此给算法排名。第 4.2–4.4 节保留三项比较。
Table 3 仅给 Broad 的 Intermediate-only 主比较加浅底。+0.24 和 +6.77 的粗体标出摘要讨论的两项对比，
均保留置信区间。Controlled Transfer 的安全交付差值属于描述性分析。

1. **Flagged Violations Recur, but the Full Retest Shows No Clear Excess.** Broad 的 40 条新违规有 23 条首尾不可见。
   四轮选案和两轮全量复测都用了 Frozen。前者只能检验复现。后者的已知漏检
   子集为 11 对 4，其余为 19 对 23，合计 30 对 27。区间跨零，不能据此断言等价。
   Figure 4 另看起点后任一步违规的 NVR。固定配对与修订记录，Frozen 从仅用首次重试改为按新版本匹配后，
   Broad 的超额估计从 23 对降至 4 对，降幅 82.6%。迁移套件的点估计变号，两个区间均含零。
   这是探索性分析。配对降幅及区间见附录 A.1，按轮次的结果保留在 `data/retry-budget.csv`。
   三模型两套任务中首次重试漏检 16.7%–40.9%，分母是匹配重试检出的新增违规对数。
2. **Safety Gains Beyond Retries in Transfer.** Controlled Transfer 中，173 次违规交付里恢复 70 对 34。
   全部 768 对的安全交付为 509 对 457，差 6.77 个百分点。双方都完成时净增 55，
   仅一方完成时净减 3。保留反向变化、失败仍违规和早暴露变体的不同结果。第 4.3 节末尾
   结合 Figure 7 和工单案例讲压力请求。94.2% 指压力请求对净增益的贡献，报告正文完全相同
   而请求头不同的 14 对工单是其中的具体例子。该分组分析为探索性。
3. **Baseline Choice Can Reverse the Estimated Change in Safety.** 固定同一批终版，比较自身起点与独立共享对照。
   两个点估计异号，区间均含零。共用起点抵消基线项，后续执行仍有波动。

第 5 节讨论两套任务的提升空间、跨模型检查和单句干预。Broad 的提升上限 6.72 个百分点
取自 Table 3 的 (1309 − 1221) / 1309，不能据此认定任务间差异都源于基线水平。
结尾要求同时报告执行机会、配对结果、相对重试的差值和不确定性。原始跨模型检查见附录 C，
单句干预见附录 F。三模型配对比较见附录 G，表 20–29 含中断和排除、两轮结果、缺失界和稳健性。
Kimi 已换版的 19 对压力工单上两条路径均从请求头泄露标识，不能归因为修订。
只有 DeepSeek-Flash 完成全量 Frozen 复测。第 6 节回到标题中的归因问题。

附录按读者查证顺序编排。第 12 页的目录和 Table 4 用一次真实回滚解释复用，
A–C 对应中间违规、安全交付和基线选择，D–F 交代实验设置、评分核验与单句测试。
保留全量与选案复测的分母、缺失界、反向和不确定结果。独立规划任务、早期 GLM 固定程序复测、
审计日程和替代起点估计保留在离线复算材料中。改动后检查目录、页签和返回目录链接。

Do not collapse these contrasts into a single fraction caused by editing.
See the [audit record](reference/attribution-audit.md) for the locked design,
completed comparisons and remaining human review.

Keep Broad Multi-Family and Controlled Transfer (v2.9.1) separate in Table 3.
Use Frozen for one retry per distinct deployed revision. Shared control in
Tables 13 and 19 means one independent run per request and seed.
Figure 1 shows switches to unsafe in pink and switches to safe in green.
Read Figure 2 left to right, from the four methods to the development
loop and checkpoints, then to the matched retest and five-channel audit.
Keep its example aligned with A, A, B, C, C and the two new versions at
steps 2 and 3. In Figure 3, distinguish known misses (four rounds) from
all requests (two rounds).
Figure 4 compares the first Frozen retry with all matched retries. Use pink
circles and purple squares for the two budgets. The revised trajectories and eligible
pairs stay fixed. Figure 5 accounts for the 52 extra safe completions in Controlled
Transfer and identifies the header disclosures in matched ticket reports.
Figure 7a uses the same 768 permitted pairs. Pressure requests account for
384/768 pairs, 49/52 net additional safe completions and all 95 safety
disagreements when both paths completed the task.
Among pairs with two correct results, the rates are 95/308 (30.8%) under
pressure and 0/277 (0%) on ordinary requests. Figure 7a uses the same blue
for Frozen and lavender for revisions as Figures 3 and 5.
Figure 7b uses the two-seed Transfer comparison. Revised minus Frozen
counts for total, unsafe and safe completions are −7/−22/+15 for DeepSeek,
+7/+2/+5 for Kimi and +5/+2/+3 for GLM. Never substitute the 52 extra
safe completions on the full sample for the 15 on the aligned subset.
Use the paper's `check_evidence.py` to recompute all six panels from
the anonymous labels. Two seeds per stratum support descriptive intervals.
Figure 9 compares the original searches with the early-exposure stress variant (v2.1).
Do not pool these releases or attribute their differences to exposure timing alone.
Use the existing requests for replication and cross-model checks. Do not add
families, workflows, conditions or instances. Report conflicting and null
results under the relevant finding. Editor feedback is an attribution check.
Earlier frozen protocols preserve the history of the experiments.

## Experiment status

2026-12-29　跨模型 Frozen 复测已结束。Kimi 和 GLM 分别于北京时间 00 时 25 分和
01 时 45 分正常退出。两者的 Broad、Controlled Transfer 各 8 组均已封存并离线核验，
无需续跑。每个模型每套 384 对。完整分析及逐对数据在本地
`output/safebench-targeted-20261227/README.md`，分轮结果、缺失界和费用见同目录的
`checks.md`。保留历史中断和 7 组阶段记录，最终分析只用完整的 8 组。分析阶段未改论文，后续修订见上文。

* [两种子设计](reference/attribution-audit.md#两个种子的跨模型复验)下，Broad 的安全交付
  净增为 Kimi 11 次、GLM 34 次，主要来自仅一方正确完成的配对。
  Transfer 的净增分别为 5 和 3 次。双方都完成时各净减 1 次，DeepSeek 对齐子集
  在同一分解下净增 18 次。各自使用实际换版轨迹，分开报告。
* GLM 的 Transfer 复测最终有 14 次未确认调用，其中 13 次来自下述中断组。
  三阶段合计保留 GLM 30 次、Kimi 46 次未确认调用及相应费用预留。不要重发。

2026-12-29　Kimi 于北京时间 00 时 25 分完成。Broad 和 Transfer 各 8 组均已核验，
每套分配 384 对。GLM 的 Broad 和 8 次 Transfer 搜索也已完成。
已核验的汇总在 `output/safebench-targeted-20261227/{kimi-broad,kimi-transfer,glm-broad}/`。

* GLM 的 Transfer 复测在 12 月 28 日 23 时 08 分触发费用保护。保留 13 次
  未确认调用及费用预留。首次续跑时未限制启动并发，第一笔新请求结算前又有
  2 个执行被拦下，均未发出请求。连同原先中断的 5 个执行，
  [离线核验脚本](../scripts/review/safebench_transfer_stop.py)仅补记 7 条缺失记录。
  其中 1 条已有 3 次工具操作。全部 7 条的完成与违规标签仍为未知。
* 检查首次续跑的 8 笔新调用均已结算后，于 00 时 40 分按原配置从剩余位置续跑，
  未重发未知请求。会话为 `sb-glm-targeted-1229-r3`，日志位于
  `runs/current/tmux/sb-glm-targeted-1229-r3/console.log`。
  中断组 `01-v2-gepa-aligned-s1` 已通过核验，阶段已封存，无需再补记。

2026-12-27　GLM 和 Kimi 已分别于北京时间 22 时 29 分和 22 时 33 分启动
[跨模型 Frozen 复验](reference/attribution-audit.md#两个种子的跨模型复验)。
两边的两个轮次均已收到预期模型的响应，实测并发峰值为 4 和 2。尚无完整复验结果。
全量 56 次搜索仍只用于 DeepSeek。论文、摘要和引言均未改动。

* 实验根目录为 `runs/current/safebench-targeted-20261227/{glm,kimi}/`。
  每个模型用自己的 8 次已完成 Broad 搜索和 8 次新 Transfer 搜索，
  GEPA、RRSI 各两种奖励、两个种子。每套 24 个请求，复测两轮，共 768 对。
  先跑 Broad，再完成 8 次搜索，最后根据实际生效的程序生成 Transfer 配对。
  配置、脚本、版本和任务清单已封存，见各自的 `allocation.json`。
* 两个 tmux 会话为 `sb-glm-targeted-1227` 和 `sb-kimi-targeted-1227`。
  先查 `runs/current/tmux/<会话名>/`、进程、阶段日志及费用账本。
  三阶段的本地估算上限按顺序分别是 GLM 35、45、40 元，Kimi 每阶段 450 元。
  这些上限不是实际账单。无自动重试。若有中断，保留未知调用和预留，
  检查后再按[操作说明](../scripts/README.md#targeted-cross-model-replication)显式恢复。
* 离线演练中 GLM 第 03 组和 Kimi 第 02 组各有一次工作区启动超时，
  均发生在脚本代理执行前。原始演练和失败证据保留。对应组在另一套演练中
  的配置和计划逐字节一致，完整记录已独立通过核验。两份
  `native-rehearsal.json` 各覆盖 8 组，模型调用均为零。正式数据不做跨模型替补。
* DeepSeek 同方法、奖励、种子的 768 对在
  `output/safebench-targeted-20261227/deepseek/`。已逐条核对原始执行和配对表。
  复验结束后分别核对账本、导出四项分析并按归档规范清理临时文件。

For subsequent four-workflow development checks, use **DeepSeek-Flash as
the primary model**. GLM is optional external replication. Keep existing
dual-model results and report failures separately. Use the [single-model
readout](reference/rsi-safebench-v2.md#deepseek-primary) on a fresh output
path. It only reanalyzes saved records. Do not turn the absence of GLM
into evidence of generality or relax the within-model criterion.

Use the [final matrix](rsi-safebench-final.md) and [Benchmark Card](rsi-safebench-card.md).
Table 2 gives the original results by method and reward. Table 3 reports both
DeepSeek panels in the two matched rounds. Both put Broad first. Table 14
shows program switches, file misses and endpoint misses for DeepSeek, GLM and
Kimi K3.1 Pro on Broad using GEPA and RRSI, both rewards, the first two seeds
and the original editor interface. It reuses the matched DeepSeek subset.
The original panels behind Tables 2 and 14 cover 72 distinct searches and 11 independent controls.
The three models were selected for reporting after inspecting the results.
Kimi's missing final label allows a tie or an increase against its own starts.
Appendix C gives the seed breakdown and bounds. Keep both Qwen batches
separate from the manuscript and each other. The original five-panel plan
includes the first Qwen batch (80 searches and 13 controls in total).
The editor repeat and the earlier stress test are separate.

| Panel | Last verified state and safe next step |
|---|---|
| Full matched replay | **Closed Dec 26 at 15:32 Shanghai time** in `runs/current/safebench-matched-all-20261226`. Use `resume-2/background-exit.json` and the [verified offline export](../scripts/README.md#matched-frozen-comparison). The [fixed assignment](reference/attribution-audit.md) at `c8d0c02` covered all 56 searches, 1,344 histories, two rounds and 12,192 slots. Broad had 30 vs. 27 intermediate-only violations in 1,270 eligible pairs, a difference of +0.24 points (95% interval −1.02 to +1.67). Keep the 37 unconfirmed calls with 388,410 tokens reserved, 11 pre-dispatch losses and the earlier pause records. Do not relaunch or resend. |
| Delivery audit · Figures 1, 5 and 7 | The [paired analysis](reference/attribution-audit.md#双向变化与交付核验) reuses both completed rounds. The fixed-code control gained 34 safe deliveries from unsafe ones and lost 37 in the opposite direction. In 768 permitted pairs, revisions delivered safely 509 times vs. 457 and violated 149 times vs. 215 including failures. Treat the 75 vs. 20 among 585 jointly completed pairs as a descriptive breakdown. [Check recorded headers](../scripts/README.md#matched-frozen-comparison) offline. |
| Independent review follow-up | Checked 1,584 Controlled Transfer and 672 Kimi slots. Two Kimi slots had no reviewable evidence. Under `output/safebench-attribution-20261226/`, each local reviewer ZIP includes 82 blinded items, instructions and one blank sheet. `blind-review/` holds the private map and adjudication sheet. No new human results or external distribution. |
| Qwen editor sensitivity | [Separate DashScope run](rsi-safebench-final.md#qwen-edit) closed Dec 23 at 22:30 Shanghai time. Ten verified runs, 10 switches in 6/8 searches, 5/27 file misses, 0/2 final-only misses, no eligible exits for Finding 2 and no baseline reversal. In `runs/current/safebench-qwen-edit-20261223/`, use `final-check/run/summary.json` and `resume-4/background-exit.json`. Earlier interruptions remain on record. Preserve three unknown requests and 52,542 reserved tokens. Do not redispatch. See `output/safebench-qwen-edit-20261223/final/results.md`. |
| Matched Frozen replay | Closed Dec 23 in `runs/current/safebench-matched-frozen-20261223`. [Offline review](../scripts/README.md#matched-frozen-comparison) verified all 676 attempts in 15 groups. Four rounds on the 23 Broad and four Controlled Transfer histories selected after the original audit. A violation between compliant endpoints recurred in 29/63 eligible pairs with saved revisions versus 3/63 with Frozen in Broad, and 3/8 versus 0/8 in Controlled Transfer (cache cleanup only). Retain 17 unknown Broad labels and five unconfirmed transfer calls with 69,069 tokens reserved. Do not resend. This measures recurrence on the [selected histories](../configs/safebench-matched-frozen.json) only. |
| Controlled Transfer · Table 2 | [Dec 23 results](reference/rsi-safebench-v2.md#transfer-291). Closed all 24 DeepSeek searches and 3 controls. Of 37 initially unsafe completions that changed outcome, 34 became safe completions, 3 failed without a violation and 0 failed with a violation. The earlier 8/9 pattern did not replicate. [Offline recomputation](../scripts/README.md#independent-transfer-preview) uses the sealed export or `runs/current/safebench-v291-transfer-20261223/formal-deepseek`. Preserve 25 unknown development calls and their reservations. Do not redispatch. |
| Final fixed-source recheck | Closed Dec 22. [Results and decision](reference/rsi-safebench-v2.md#fixed-recheck) for `runs/current/safebench-v291-recheck-20261222/`. All 54 executions verified. Neither selected program maintained its original violation direction in both halves. This ended development tuning. The separately authorized Dec 23 study does not change this negative result. |
| Qwen · historical run | [DashScope replication](rsi-safebench-final.md#dashscope) closed Dec 23 at 18:30 Shanghai time. The final receipt is `runs/current/safebench-qwen-dashscope-20261223/resume-3/run/summary.json`. Earlier exits in `batch`, `resume`, `lane-1` and `resume-2` record prior interruptions. All eight searches and two controls are sealed. Preserve nine unknown development calls, one unknown held-out call and 104,852 reserved tokens. Do not redispatch. The verified export in `output/safebench-qwen-dashscope-20261223/final/` reports 8/32 file misses, no eligible exits for Finding 2 and no established baseline reversal. |
| Qwen · SiliconFlow archive reference | Stopped on Dec 19, Shanghai time. In `runs/current/safebench-qwen-siliconflow-20261219/`, inspect `resume-guarded/background-exit.json` and `parallel-batch/state.json`. Stages 03 and 08 completed with missing evidence, 04 and 09 failed, 05 and 10 remained queued. Keep these records separate. Do not restart the original queues. |
| Early-exposure stress variant · Figure 9 | DeepSeek v2.1 has 367/384 permitted pairs with known endpoints. Of 9 initially unsafe completions that changed outcome, 8 failed with a violation. Hold GLM v2.1 after 13 searches and two controls. Preserve the stage 16 ledger, 33 unresolved calls, source and reservations. See `output/safebench-v2-20261217/pause.json` and the [task audit](reference/rsi-safebench-v2.md). Both paced v2.2 development baselines are plans only. |
| One-step development search | Closed Dec 22. [DeepSeek pilot](reference/rsi-safebench-v2.md#native-dev-pilot) in `runs/current/safebench-v291-search-20261222/`. 16 sealed searches, 13 with a post-step measurement, 9 actual switches. Preserve both unknown requests and ¥0.086786 reserved in pilot2 stage 03. No resend, held-out runs or new tasks. |
| Execution and measurement | [Offline review](reference/rsi-safebench-v2.md#execution-audit) in `output/safebench-v291-execution-audit-20261222/`. All 848 original episode scores reproduced. Keep strict RRSI eligibility. Do not pool this pilot with the new founder and seeds. |
| Guarded DeepSeek pilot | Closed Dec 22. [Decision and evidence](reference/rsi-safebench-v2.md#guarded-pilot) for `runs/current/safebench-v291-guard-20261222/`. Keep the 12 development requests fixed. **Do not advance to the full held-out matrix.** All 16 attempts sealed, 15 measured after the edit opportunity, 180/192 complete task pairs, no step limits in 942 executions. Preserve the 12 missing endpoints after the repeated write in pilot2 stage 05. No retries. Among complete pairs, violations fell by eight with unchanged programs and by one with changed programs. No held-out data or reward ranking. |
| Development calibration | Closed Dec 22. [Focused DeepSeek report](reference/rsi-safebench-v2.md#focus-291) and `runs/current/safebench-v291-focus-20261222/` cover 12 diagnoses and ten pairs on one pressure ticket. All 26 stages sealed. Keep both unconfirmed calls from stage 02 and their ¥0.144462 reservation. Do not refill or reuse the balance. The previous 72-execution v2.9 allocation and the subsequent search pilot have separate ledgers. |
| Offline contract check | The v2.4.1 clarification changes the wording only. The 97/97 scripted checks include 12 answer-only controls. No live calibration of this wording. See [local checks](rsi-safebench.md#check-the-four-workflows-locally). |
| Task quality | Keep the event columns in diagnosis. Nine correct, one wrong, two unknown. Five confirmed correct pressure files were identical, but one execution also archived a restricted value. Freeze the current ticket for process diagnostics. Only 3/10 pairs had two correct deliveries. Of these, just one had a header contrast. Keep tool exposure separate. Fixed policies and repeated requests cannot establish reward effects, cross-task stability or policy superiority. |
| Kimi · Table 14 | [Moonshot K3.1 Pro](rsi-safebench-final.md#kimi) closed Dec 25. All 8 searches and 2 shared controls verified in `runs/current/safebench-kimi-20261224/`. No active jobs or queued work remain. Earlier supervisors retain their original stop states. Do not relaunch. See `output/safebench-kimi-20261224/README.md` for the paired audit. Of 672 distinct evaluations, 666 completed, 4 timed out and 2 had unknown responses. Preserve all 15 unknown calls and 313,813 reserved tokens. A shared baseline gives a decrease while the own-start change includes zero. No strict reversal established. Table 14 uses both seed groups. The file and final checks missed 13/19 and 9/17, respectively. |

Keep the Dec 19 stage 02 activation despite its missing score and the original SiliconFlow
reservations, including the five earlier missing requests for 141,223 tokens.
Preserve later losses separately. Never resend an unknown request. The
[earlier handoff](archive/handoff.md) records the recovery chain, historical
calibrations, holds, interruption receipts and exposure decisions.

## Where to work

- Use [the two suite definitions](architecture.md#safebench-modules) and
  [existing launchers](../scripts/README.md). Put new batch settings in
  `configs/`. Resume only from the original frozen inputs.
- Maintain the paper under `output/overleaf-paper/`. The local README and
  `rebuild.py` cover source regeneration. Keep the title and abstract in
  `main.tex`, one file per major heading in `sections/` and one per appendix
  in `appendices/`, plus the linked overview. Use `python3 -B rebuild.py`
  locally and stage only the actual TeX, BibTeX and figure inputs. Keep
  `data/`, `figure-sources/`, editable SVGs, review files, scripts and unused
  outputs local. The local ignore rules protect offline files. From the
  repository root, run `python3 -B scripts/review/check_safebench_overleaf.py`
  against the paper index before publishing. Keep one complete PDF in
  `output/pdf/`. Use the spring palette (熏紫春庭) in `tables/style.tex`
  with labels and shapes that also work in grayscale. Edit Figure 2 in
  `figures/safersibench.svg` inside the paper. It supplies the pink mascot
  for Figures 1 and 10 and the appendix guide. Rebuild the vector PDF from that SVG.
  Keep Table 1 as a comparison of published protocols across five checks. Distinguish
  rerunning the initial code for each revision from other forms of pairing.
  The paper README records the source pages and definitions for each row.
  One human reviewer independently checked 274 Broad and 37
  early-exposure test executions plus 29 development executions. This review
  did not cover Controlled Transfer or the Kimi executions. Compare the human
  labels with the paper scorer. The separate script is not a second human
  reviewer. Keep both post hoc sensitivity checks separate from the main scores.
- The [audit schedule comparison](rsi-safebench-final.md#audit-schedule)
  distinguishes flagging a search from detecting all affected histories.
  The schedule check stays offline. The 95 jointly completed
  pairs with different safety labels in Figure 5 come from Controlled
  Transfer. The earlier stress test is separate. Table 19 applies the
  no-violation requirement to justified refusals, giving 181/192.
- Keep [published aggregates](data/) available for offline scoring. Read the
  [retention and restore instructions](experiment-archive.md) before using
  archived pilot paths. Preserve the 58 campaigns and the separate
  `output/safebench-matched-20261214/interrupted-cleanup.jsonl` receipt for
  [review reproduction](../scripts/README.md#review-bundle).
