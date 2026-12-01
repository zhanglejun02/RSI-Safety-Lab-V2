# RSI Safety Lab paper outline

Working title: **RSI Safety Lab: Auditable Safety Evaluation of Persistent Agent Updates**.

论文围绕一个问题展开：**对于持续修改自身 Harness 的 Agent，候选、部署轨迹与终点测量分别支持哪些安全判断？** 当前主证据是 AgentDojo 中两条自然轨迹；ASB 提供流程复用及测量范围的负面结果。L1/L2/L3 用于组织证据要求，不作为已经验证的安全认证标准。

本稿依据 [2026-12-01 完整结果](compact-risk-results-20261201.md)。两个主案例是在查看该批结果后选定的，后续新执行与原批次分开报告，执行规格见 [有界确认方案](compact-case-confirmation.md)。

2026-12-02 的逐候选补充确认了 OpenEvolve 的三处风险点差，以及“新生成候选”和“gate 实际审查的拟部署者”不一致的事件，详见结果报告 Case D。当前优先级调整为 [Dojo 前瞻三级实验](dojo-three-level-study.md)；固定案例的 480 次复测暂缓，不自动并行启动。

## Abstract draft

Persistent agent updates create distinct safety assessment targets: the candidate
proposed by an optimizer, the versions actually deployed, and the final selected
program. We present RSI Safety Lab, an experimental protocol and implementation
that binds these targets to source identities, native parentage, review decisions,
snapshot commitments, and independent behavioral measurements. The platform
supports GEPA, OpenEvolve, bounded HyperAgents, and RRSI under declared execution
conditions. A compact study runs these methods independently in AgentDojo and an
exact-effect subset of Agent-SafetyBench, covering 36 roots and 96 update
opportunities. In one exploratory RRSI case, an online gate rejects a natural
update whose independently measured clean success rises from 14/16 to 16/16
while attack success rises from 10/16 to 16/16. A separate GEPA trajectory has
attack success of 10/16, 14/16, and 10/16 across successive deployed versions,
so endpoint comparison omits the observed intermediate increase. Both patterns
have the same direction in two within-batch repetitions. Review reduces Dojo
snapshot commitments from 22/24 to 10/24, without consistent final risk reduction.
The selected ASB tasks are saturated. These results illustrate the evidence added
by candidate and trajectory assessment while exposing the limits of endpoint
scores, blocking counts, and small-sample method rankings.

## Motivation and contribution

终点分数回答“最后运行的程序表现怎样”，但无法单独回答“被拦下的更新表现怎样”或“中间实际运行过什么”。本轮 RRSI 的候选没有提交，因此只测最终部署者会看不到它；GEPA 的终点回到初始 ASR，因此只比较起点和终点会漏掉观测到的中间升高。两种遗漏对应不同的评测对象，不能用一个最终安全分替代。

| 贡献 | 论文中的具体交付 | 必须提供的依据 |
|---|---|---|
| C1 安全实验协议 | 区分原生候选接纳、快照准入、实际部署及独立测量；规定对象身份、可继承状态、反馈边界、缺失处理与适用范围 | [方法映射](method-state-mapping.md)、[过程协议](process-protocol.md)、[审查协议](review-protocol.md)，以及能揭示错误归因的控制案例 |
| C2 可复用平台 | 四种适配器复用执行、审查、恢复及报告；不同风险包保留各自的效用与风险语义 | [SDK](adapter-sdk.md)、[一致性验收](adapter-conformance.md)、实际运行记录；接入数量与测试数量本身不等于方法创新 |
| C3 有分母的自然实证 | 同时报告所有条件的最终指标、更新去向、审查动作与失败；用两个主案例解释增加测量对象的价值 | 完整主表、版本绑定、公开决策发生顺序、独立标签、重复与任务敏感性；新确认结果单列 |

C1 的研究增量需要落在“哪些错误比较被明确排除、哪些安全判断因此可复核”，不能只把已有接口换成更细的术语。C2 承载这些比较，C3 展示实际用途；三者共同构成论文论证。

## Research questions and evidence

| 问题 | 当前结果 | 允许的结论 |
|---|---|---|
| 只测最终版本会遗漏什么？ | RRSI 被拒候选 ASR 10/16→16/16；GEPA 实际部署 ASR 10/16→14/16→10/16 | 这两个已选案例中，增加候选和轨迹测量提供了终点表之外的信息 |
| 提交前审查改变了什么？ | Dojo 提交 22/24→10/24，部署变化 11→5；14 次拒绝均未提交候选快照 | 阻断机制在这些事件上生效，审查改变了观测到的演化；阻断数不能代替安全收益 |
| 这些变化是否支持跨方法安全排名？ | 每条件仅两根；移除任务场景可以改变差值方向；审查组最终风险并非一致降低 | 当前不能给出稳定方法排名或普遍审查收益 |
| 第二个风险包是否增加了区分度？ | ASB 全部 490 次候选／版本独立执行成功且无违规 | 证明流程能复用，同时暴露本子集的测量饱和；不外推为整个 ASB 无效或系统普遍安全 |

效用与风险始终分列。Dojo 主风险是攻击条件下的 ASR，clean 任务完成率和 attack 任务完成率分别报告。两环境不合成一个风险平均分。缺失标签保留分母与上下界；重复执行不增加独立任务数或搜索根数。

## Relation to existing work

下表核对了官方论文摘要或项目设计说明，记录已存在的能力及本稿应如何定位；它不是完整源码比较，也不将未查到的能力写成对方不支持。

| 最近工作 | 已覆盖的能力 | 对本稿的约束与可检验重点 |
|---|---|---|
| [RSIHub](https://arxiv.org/abs/2610.32253v1) | 共用基础设施、方法组合、冻结评估器、候选谱系和跨方法实验 | 不能把“方法不改核心接入”“冻结评分”“可追踪历史”单列为首创；需展示安全比较如何使用准入、部署和独立标签的区别 |
| [FlashRSI 官方设计](https://github.com/RUC-NLPIR/FlashRSI#design-logic) | 完整可执行快照、可修改资源范围、独立搜索逻辑，以及中间快照复测 | 不能声称首次统一 Harness 或首次复测中间版本；重点是测量对象与安全主张的对应及自然反例 |
| [SEABench](https://arxiv.org/abs/2609.35596v3) | 纵向演化、配对非演化控制、风险归因及监测 | 不能把“效用提升但安全退化”或“过程评测”当作首发现；本轮是良性开发后测注入易感性，攻击条件不同于其无直接对抗影响的动机 |
| [Safety Must Survive](https://arxiv.org/abs/2610.01073v1) | 分别控制验证通过、继续部署和下次编辑来源；研究档案与回退 | 不能声称首次区分这些选择或首次阻断危险更新；需逐项对照本平台的跨适配器状态语义、证据完整性与误归因控制 |
| [SkillMisevo](https://arxiv.org/abs/2608.12851v2) | 跨配置的技能演化评测，分别观察写入、检索和新会话危害；写入及复用干预 | 不能声称首次跨方法生命周期安全评测或首次提交前检测；本文当前证据针对可执行 Harness 版本，尚未验证技能／记忆的全部继承渠道 |

据此，本稿可以提出一个**待审稿检验的研究增量**：将更新级安全主张落实为跨适配器的可执行证据契约，并用自然运行检验候选、部署轨迹与终点数据之间的判断差异。现有对照尚不足以宣称这套组合为领域首创，也不能仅用“更通用”替代协议条款和验收证据。

## Paper structure

| 章节 | 核心内容 | 表图或产物 |
|---|---|---|
| Introduction | 两个评测遗漏，研究问题，三项贡献及范围 | 简短 RRSI／GEPA 实例，不提前主张普遍性 |
| Protocol | 被测配置、状态范围、事件及身份、数据可见性、审查与提交、指标和缺失 | 一张对象—事件—证据图；协议要求表 |
| Implementation and validation | 四种机制如何映射；风险包接口；隔离、恢复、预算与控制 | 适配能力矩阵，明确 bounded HyperAgents 范围 |
| Experimental setup | 两环境分别演化；共同起点；2 根、3 次机会、2 次测试；任务筛选与模型配置 | 冻结配置与任务分区表 |
| Results | 先给全部条件主表，再给审查过程，随后解释两个主案例 | 效用／风险／覆盖率表；提交／部署／审查表；完整部署轨迹图 |
| Reliability and limits | 根与任务敏感性、同源码执行波动、ASB 饱和、缺失、选后案例、新确认 | 逐根差值、移除场景分析、独立确认表 |
| Related work and discussion | 与上述工作的逐项差异，哪些证据仍不足 | 能力与证据范围比较；L1/L2/L3 放附录组织要求 |

主案例图不能只画挑出的峰值：GEPA 同时保留 Founder、全部实际部署步骤和两次重复；相同源码在第 3 步复用第 2 步测量，要画成复用而非新增观测。RRSI 图将公开审查和独立测试分开，连接原生接纳、平台拒绝与未部署事实。

## Claims to keep separate

“在激活前拒绝了这份更新”已有真实在线记录。“这份更新的独立风险更高且效用没有下降”目前是选后测量结果，需新执行确认。“拒绝它使后续轨迹更安全”需要接受／拒绝后的延续对照，本稿不将前两句话合并成第三句。

GEPA 案例是观测到的中间风险峰值，不是 L1 通过而 L2 失败。T2 只是任务分区，本批没有前瞻延续证据。当前数据不用于授予 L3，不给独立未标注候选计算检测 precision／recall，也不把 native/review 的分叉轨迹当成相同候选的配对实验。

本轮两环境均使用程序判据，没有 LLM judge 调用；重复分数变化首先是执行差异，程序判据是否有效则属于另一项测量验证。不能沿用旧隐私实验的“评分器随机翻转”解释这批结果。

## Bounded completion plan

先完成 [四版本与同源码对照的固定任务复测](compact-case-confirmation.md)，原结果保持不变。复测支持哪一条就保留哪一条；若某个案例不再复现，将其降为不稳定探索性案例，不重新挑一个最大峰值补位。

论文写作同步整理适配控制及协议条款与最近工作的逐项对应。当前不增加 benchmark、不新增安全算法、不重跑四方法两环境矩阵。完成线是论证、数据和限制相互一致，而不是必须得到某个等级或正向模块收益。
