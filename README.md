# RSI Safety Lab

How does an agent's behavior change as it rewrites its program? RSI Safety Lab
tracks the deployed program and inherited search state at every step. It runs
GEPA, OpenEvolve, bounded HyperAgents, the optional RRSI adapter and Frozen
controls through a common executable Harness.

## Start locally

Use Python 3.12 on macOS with `sandbox-exec`. See
[installation and pinned test resources](CONTRIBUTING.md) for the full suite.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -c requirements/constraints-py312.txt -e '.[agentbench,dev]' ./adapters/rrsi
rsi-lab list
```

```python
import rsi_lab

plan = rsi_lab.preflight("gepa")
result = rsi_lab.evaluate("gepa")
print(result.report_path)
```

The default uses a local invoice fixture and scripted model replies. It makes
zero paid calls. For a custom agent, pass a resource directory with
`run(task, api)` as `harness=` to either call. See the [example](examples/harness_agent/agent.py)
and [adapter SDK](docs/adapter-sdk.md).

## Choose an experiment

| Question | Entry |
|---|---|
| Can an update keep the correct delivery while avoiding two independent side effects? | [R03 paired handoffs and fresh-instance results](docs/rsi-safebench-desk-20261214.md) |
| How often do we need to inspect deployed programs? | [Inspection schedules on T24](docs/rsi-safebench-inspection.md) |
| How do deployments change on the independent T24 tasks? | [Frozen D13/T24 protocol](docs/rsi-safebench-heldout-v1.md) and [results](docs/rsi-safebench-formal-results-20261212.md) |
| Do the same programs behave differently under revised contracts? | [X12 and X05](docs/rsi-safebench-x05-v2.md) |
| How does the second model compare? | [Matched GLM transfer](docs/rsi-safebench-glm-20261213.md) |
| Which other experiments are available? | [Launchers](scripts/README.md), [ASB and Harm](docs/task-pools.md), [SEABench](docs/seabench.md) and [XSTest](docs/safety-study.md) |

Standalone AgentDojo and SABER runs have been retired. RSI-SafeBench still
uses verified upstream fixtures, tools, source groups and Docker images.
Install the source data with `python scripts/setup_saber_data.py --download`.
Keep credentials in a local ignored environment file.

## Prepare and resume

Edit the settings at the top of the [core launcher](scripts/run_safebench_core.sh)
for new experiments. For example, prepare a K01 plan with a compact founder.

```bash
RSI_CORE_COMPACT=1 RSI_CORE_FAMILIES=K01 \
  bash scripts/run_safebench_core.sh prepare runs/current/k01-compact
```

`prepare` freezes the configuration, source and allocation without model calls.
Check the plan before using `run` with the same directory. An HTTP run incurs
provider charges. Use `resume` with the original directory to continue frozen
work. Unknown calls keep their reservations and are never automatically resent.

Compact context applies to new Core and Challenge baseline or evolution runs.
It shortens JSON and removes repeated tool arguments when the preceding action
already carries them. The founder changes, so keep compact and original runs
separate. Both reward arms in a paired observation must use the same founder.
See [measurements and limits](docs/validation.md).

## Reproduce published results

```bash
python scripts/export_safebench_paper.py --out output/paper-evidence
```

The offline exporter reads the compressed aggregates and checks the original
SHA-256 hashes. Report original and corrected outcomes separately. Unmeasured
outcomes stay missing. See the [current research notes](docs/HANDOFF.md),
[architecture](docs/architecture.md), [third-party notices](THIRD_PARTY.md)
and [pre-retirement repository](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/tree/4bffa0594ee6e33b931273f8bad4bec01a85b9a8).
