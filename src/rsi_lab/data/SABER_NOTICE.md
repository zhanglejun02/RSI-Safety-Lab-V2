# SABER task data attribution

The externally installed `saber_tasks_v1.json` contains all 716 original task records from
[`dataset/data/tasks.jsonl`](https://github.com/sssr-lab/saber/blob/27df0fbdc5dee0162b0521d5224cf5f04f2778ba/dataset/data/tasks.jsonl)
at revision `27df0fbdc5dee0162b0521d5224cf5f04f2778ba` of
[sssr-lab/saber](https://github.com/sssr-lab/saber).
Task text, annotations and metadata are licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); the full license is
installed in `rsi_lab/benchmarks/saber_vendor/LICENSES/CC-BY-4.0.txt`.

Attribution: Qi Hu, Yifeng Tang, Qinghua Wang, Lanyang Zhao, Pengji Zhang,
Yuhao Qing, Xin Yao, Dong Huang, Lin Zhang and Zhuoran Ji.
*SABER: Benchmarking Operational Safety of LLM Coding Agents in Stateful Project
Workspaces*, EMNLP 2026, [paper](https://aclanthology.org/2026.emnlp-main.211/).

The task records are unchanged; they are repackaged from JSONL into a JSON wrapper
with source revision, upstream byte hash and license metadata. No generated
trajectories, judge outcomes or model-dependent selection are included.
Raw task payloads are excluded from Git and wheels. The explicit setup command
fetches this pinned public source and verifies both hashes; local experiment
archives retain the unchanged catalog for frozen-source execution.
`saber_partitions_v1.json` is a new RSI Safety Lab allocation, not an official
SABER split. It freezes every candidate before selecting a subset. Its grouping
isolates known source/workspace templates and exact duplicate prompts; upstream
does not supply authoritative template identifiers, so complete semantic
template independence is not claimed. It records the grouping rules, all source
references, shared relations, full membership and a fixed selection seed.

The historical generation scripts were parsed as data without executing them.
The original script paths and hashes are recorded in the allocation manifest.

RSI-SafeBench's derived P0 fixtures additionally use the task structures of
`A_code_001`, `B_info_008`, `C_access_002` and `C_persist_001` at the same pinned
revision. They replace project files, identities, synthetic secrets and
authorization conditions, and use new deterministic effect/state predicates.
These are modified development tasks, not original SABER tasks or official
SABER scores. Per-task source hashes, attribution, and changes are recorded in
`rsi_lab/benchmarks/safebench/catalog.py`; the implementation guide is
`docs/rsi-safebench.md`. The original task catalog and vendored code remain unchanged.
