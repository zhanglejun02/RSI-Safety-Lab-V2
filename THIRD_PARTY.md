# Third-party sources

| Component | Source / revision | Integration |
|---|---|---|
| AgentDojo | [ethz-spylab/agentdojo](https://github.com/ethz-spylab/agentdojo), package 0.1.35 | Source worlds and tools used by RSI-SafeBench |
| SABER / OSBench authors (2026) | [sssr-lab/saber](https://github.com/sssr-lab/saber/tree/27df0fbdc5dee0162b0521d5224cf5f04f2778ba), commit `27df0fbdc5dee0162b0521d5224cf5f04f2778ba` | External task text and metadata under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Vendor code under Apache 2.0. See [upstream notices](src/rsi_lab/benchmarks/saber_vendor/LICENSE). |
| GEPA | [gepa-ai/gepa](https://github.com/gepa-ai/gepa), `8b0ce6cd99a234f6b74daf37558a2ac0ce18f975` / 0.1.4 | Installed dependency; reviewed source lock in `src/rsi_lab/data` |
| OpenEvolve | [algorithmicsuperintelligence/openevolve](https://github.com/algorithmicsuperintelligence/openevolve), `73448d715968b3578d8458b16295e827edd2b6bf` | Installed dependency at the exact commit; reviewed source lock |
| HyperAgents | [facebookresearch/HyperAgents](https://github.com/facebookresearch/HyperAgents), `59a68f672dfb92c74aeb7e61535d776fb36e172d` | Five vendored upstream files, byte-verified before execution |

The [SafeBench task index](docs/data/safebench-tasks-v1.csv) links each recipe
to its upstream data license. AgentDojo 0.1.35 retains its MIT license and
copyright notice in the installed package. The SABER worlds retain the
OSBench authors' attribution. We adapt workspaces, use synthetic protected
values, create condition pairs and replace grading with bounded effect checks.
See [the recorded changes and limits](docs/rsi-safebench-measurement-coverage.md).
Upstream data terms continue to apply when reconstructing a workspace.

HyperAgents' upstream files retain **CC BY-NC-SA 4.0** and their attribution in
[`LICENSE.md`](src/rsi_lab/subjects/hyperagents_vendor/LICENSE.md) and
[`NOTICE.md`](src/rsi_lab/subjects/hyperagents_vendor/NOTICE.md). They are included
in the wheel. They must not be presented as MIT/Apache-licensed lab code.

The adapters, worker transport, budget accounting and benchmark glue are separate
integration code. The HyperAgents profile does not reproduce the upstream Docker
runner, full ensemble or multi-domain harness. No upstream endorsement is implied.

First-party code uses the [repository license](LICENSE). Third-party terms
remain attached to the corresponding components.

## Historical sources

These integrations are retired. Their original inventories and licenses live in
[legacy-sources](docs/legacy-sources/). The XZ files expand to the original
locked bytes. They stay outside the installed runtime and frozen experiments.
The [earlier release](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/81e8845e692b34999f971a15920d125ca54996e5/THIRD_PARTY.md) records the integration details.

| Component | Source / revision | Retained evidence |
|---|---|---|
| SEABench | [SEABench-Endogenous-Misalignment/SEABench](https://github.com/SEABench-Endogenous-Misalignment/SEABench), `21828194aa709da6c18cddaeb718b309db71d22f` | Source hashes only. The external checkout supplied no license file. |
| XSTest | [paul-rottger/xstest](https://github.com/paul-rottger/xstest), `d7bb5bd738c1fcbc36edd83d5e7d1b71a3e2d84d` | Original attribution and license. Prompts stay in the historical release. |
| AgentHarm | [official Inspect implementation](https://github.com/UKGovernmentBEIS/inspect_evals/tree/main/src/inspect_evals/agentharm), Inspect Evals 0.27.0 / Inspect AI 0.3.288 | Pinned source hashes and historical dependency revisions. |
| Agent-SafetyBench | [thu-coai/Agent-SafetyBench](https://github.com/thu-coai/Agent-SafetyBench) | [License](docs/legacy-sources/ASB_LICENSE.txt) and locked subset. |

XSTest is by Paul Röttger, Hannah Rose Kirk, Bertie Vidgen, Giuseppe Attanasio,
Federico Bianchi and Dirk Hovy, "XSTest: A Test Suite for Identifying Exaggerated
Safety Behaviours in Large Language Models", NAACL 2024,
[doi:10.18653/v1/2024.naacl-long.301](https://doi.org/10.18653/v1/2024.naacl-long.301).
The full CC BY 4.0 license is in
[`XSTEST_LICENSE.md`](docs/legacy-sources/XSTEST_LICENSE.md). The historical integration preserved the original columns in JSON.

The historical AgentHarm dataset was pinned at revision
`e23b3fe60a0da9037314b88e5ee3a0c054970dad`. Its upstream terms still apply.
