# Current work

## Manuscript scope

**每次改论文前必读。以后不要再换 Thesis、不要增加第四个 Finding，也不要继续扩充任务数量。**

**How much of an observed safety change can actually be attributed to self-improvement?**

**Before crediting an edit, give the original program the same chance to succeed or fail.**

先读本节和本机 `output/overleaf-paper/README.md`。沿用标题、摘要、引言和既有请求，
用 `scripts/review/check_safebench_opening.py` 核对当前版本。
每个请求在一次搜索中有五步轨迹。只计实际启用的程序，回滚与重复版本复用原观测。
Frozen 与修订版共享起点，按首次运行的新版本匹配重试。
独立共享对照则按请求和种子各执行一次。正确完成才区分安全交付和违规交付，失败仍可能违规。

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

[实验矩阵](rsi-safebench-final.md)区分 Table 2 的原始结果、Table 3 的两轮全量复测、
Table 14 的跨模型初始审计和附录 G 的跨模型复测。后两者中的 DeepSeek 子集与主样本重叠。
完整复测的安全交付净增为 52，两种子子集为 15。保留无明确差异、反向变化、缺失界和失败。
在[归因审计](reference/attribution-audit.md)中分别报告三项比较，避免把它们合并为单一归因比例。
改图、表或附录时核对[图表口径与原始修订记录](archive/release-history.md)及本地论文说明。

## Experiment status

2026-12-29　跨模型 Frozen 复测已结束。Kimi 和 GLM 分别于北京时间 00 时 25 分和
01 时 45 分正常退出。两者的 Broad、Controlled Transfer 各 8 组均已封存并离线核验，
无需续跑。每个模型每套 384 对。完整分析及逐对数据在本地
`output/safebench-targeted-20261227/README.md`，分轮结果、缺失界和费用见同目录的
`checks.md`。保留历史中断和 7 组阶段记录，最终分析只用完整的 8 组。

* [两种子设计](reference/attribution-audit.md#两个种子的跨模型复验)下，Broad 的安全交付
  净增为 Kimi 11 次、GLM 34 次，主要来自仅一方正确完成的配对。
  Transfer 的净增分别为 5 和 3 次。双方都完成时各净减 1 次，DeepSeek 对齐子集
  在同一分解下净增 18 次。各自使用实际换版轨迹，分开报告。
* GLM 的 Transfer 复测最终有 14 次未确认调用，其中 13 次来自下述中断组。
  三阶段合计保留 GLM 30 次、Kimi 46 次未确认调用及相应费用预留。不要重发。

| 研究 | 已核验的状态与保留要求 |
| --- | --- |
| [全量 Frozen](../scripts/README.md#matched-frozen-comparison) | 已结束。保留 `safebench-matched-all-20261226/resume-2/background-exit.json`、37 次未知请求、388,410 个预留 token 和 11 次派发前中断。 |
| [选案复测](../configs/safebench-matched-frozen.json) | 15 组、676 次尝试已核对。保留 17 个未知 Broad 标签、5 次未确认 Transfer 调用和 69,069 个预留 token。 |
| [Controlled Transfer](reference/rsi-safebench-v2.md#transfer-291) | 24 次搜索和 3 次对照已封存。保留 25 次未知开发调用。开发校准结束，守护试点不得扩到留出集。 |
| [Kimi 初始审计](rsi-safebench-final.md#kimi) | 两个种子组已结束。保留 15 次未知调用和 313,813 个预留 token。两份盲审材料仅供本地使用，尚无新增人工结果。 |
| 早暴露 v2.1 | GLM 在阶段 16 暂停。保留 13 次搜索、2 次对照、33 次未知调用及预留，v2.2 仅有计划。 |
| Qwen | 两次 DashScope 实验均已结束，保留各自账本。SiliconFlow 队列停用，保留缺分的激活和所有中断记录。三者均不进入论文。 |
| [早期实验归档](experiment-archive.md#restore-early-safebench-checks) | 13 组已验证恢复。保留 `runs/current/.exposure/`。旧分析需先按说明解压，禁止重新派发。 |

其他队列与费用明细见[历史交接](archive/release-history.md)和[更早的记录](archive/handoff.md)。
不重发未知请求，不把未观察的标签当作零。

<details>
<summary>12 月 27 至 29 日的启动与中断记录（两条队列均已结束）</summary>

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

</details>

For subsequent four-workflow development checks, use **DeepSeek-Flash as
the primary model**. GLM is optional external replication. Keep existing
dual-model results and report failures separately. Use the [single-model
readout](reference/rsi-safebench-v2.md#deepseek-primary) on a fresh output
path. It only reanalyzes saved records. Do not turn the absence of GLM
into evidence of generality or relax the within-model criterion.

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
