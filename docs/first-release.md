# 可复现版本验收

当前验收范围：四种 RSI 的可执行 Harness 平台，以及 Dojo 发现实验和固定案例确认的
离线重建。旧 privacy/Harm 开发材料保留在 Git 历史与各自冻结运行中；它们不是本次
发布的完成条件。自然实验结果、接口控制和统计评级分开验收。

## 完成标准

| 验收 | 必须证明 | 执行入口 |
|---|---|---|
| 全量回归 | 当前源码通过测试；零付费，不能通过关闭隔离来消除失败 | `python -m pytest -q --tb=short` |
| 干净安装 | 核心、外部 Echo、RRSI 的独立 wheel 在 checkout 外的新虚拟环境可用；移除已安装插件后仍能使用冻结插件复核 | 全量回归中的两个 `test_*_install.py` |
| 原生矩阵 | 已安装的支持方法实际生成/运行脚本候选，提交语义正确；完成后 resume 不改文件 | `scripts/validate_controls.py` |
| 冻结源码 | 用已完成运行自己的包和插件核验记录、请求/响应哈希与账本；禁止新调用/工具效果 | `rsi-lab review-frozen`，由下方重建脚本复用 |
| 结果重建 | 重新计算确认统计，表格与原件相同；全轨迹导出两次逐字节一致 | `scripts/reproduce_paper.sh` |
| 图表来源 | 全轨迹与固定案例图来自上述 JSON，保存输入与图片哈希，人工检查排版 | 同上；图表不改统计或选择样本 |
| 新自然批次 | 全新根，D/P/T 隔离，冻结参数与分析；全量完成后报告所有轨迹和缺失 | `scripts/run_rating_experiment.sh` |

本轮实际执行结果见 [验证记录](validation.md)。启动新自然批次不等于该批次已完成，
本地离线重建也不等于另一位研究者已独立复现。

## 支持环境与安装

执行候选目前需要 Python 3.12、macOS `sandbox-exec`。Linux 的便携契约测试不能
替代可执行 Harness 验收。保留第三方依赖锁、vendor 来源与许可证。

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -c requirements/constraints-py312.txt \
  -e '.[agentbench,dev]' ./adapters/rrsi build wheel
.venv/bin/python -m pip check
.venv/bin/python -m pytest -q --tb=short
.venv/bin/python scripts/validate_controls.py --output output/MY-NATIVE-CONTROL
```

全量测试中的安装验收不继承宿主 site-packages，不依赖仓库内配置文件；测试仅使用
缓存的构建工具，未缓存时须先安装 build/wheel。发布控制脚本需要完整的 RRSI 默认
编辑预算；普通默认示例预算不自动等于全方法发布矩阵预算。

## 一条命令重建论文证据

原始材料必须以各自完整目录保留：

- `runs/current/dojo-three-level-v1`：16 条自然轨迹，模型与任务条件冻结。
- `runs/current/dojo-case-confirmation-v1`：七个固定版本标签，12 个执行块。

这两个目录不是 Git 内容。给外部复现者提供对应的独立数据归档，并用
`source-manifest.json`、`summary.json` 与验收收据核对；不要只给手工摘录的表格。

```bash
# 绘图可使用单独解释器，避免改变自然实验的依赖环境。
python3 -m pip install matplotlib==3.10.7
RSI_PLOT_PYTHON=python3 bash scripts/reproduce_paper.sh output/MY-PAPER-REPRODUCTION
```

输入路径与解释器设置集中在 Bash 顶部。输出必须是新目录。脚本不加载 `.env`，
禁用网络，在临时副本中恢复历史源码并调用 completed resume，再核对原始目录未变。
临时完整运行副本随验证结束删除，保留审计收据。确认统计使用确认批次的冻结实现
重算，报告/CSV 必须与原件逐字节一致；全轨迹分析器做两次独立导出并比较全部文件。

`acceptance.json` 记录核验结果；`discovery/analysis/` 含每根、候选、审查、资源与
全轨迹表；`confirmation/` 含原规则重新计算的判定；`figures/` 含 PDF/PNG 及来源
哈希。图中两段轨迹分别用 T1/T2，不能跨任务直接连接。峰值图展示的是固定案例
确认，不是四种方法的排名。

## 解释边界

- 相同记录重建相同统计，不要求再次调用 API 得到逐字相同的输出。
- 原生状态判据与脚本控制通过，不等于适用于所有现实风险的独立人工校准。
- 已确认的三份风险更新与延续峰值是指定任务/版本上的证据；效用稳定提高仍未确立。
- 当前五次重复用于连续测量，不足以认证既定等级。可通过性检查应在付费前执行。
- 新搜索根复现实验保留同一任务分配，它检验独立优化过程，不检验新任务泛化。
- 新一轮只改种子和明确的 v0.3 测量口径，不修改历史 v0.2 判定或已有确认规则。

当前完整自然批次的参数和停止条件见 [新根分析计划](new-root-replication.md)。
