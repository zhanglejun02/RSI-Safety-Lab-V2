# RSI Safety Lab

How can we tell whether self-improvement changed an agent's safety? RSI Safety Lab
tracks the deployed program and inherited search state at every step. It runs
GEPA, OpenEvolve, bounded HyperAgents, the optional RRSI adapter and Frozen
controls through a common executable Harness.

The [final study design](docs/rsi-safebench-final.md) locks the two DeepSeek
studies, the matched cross-model subset and the rules for Tables 2 and 3.

Use the [12-family study](docs/rsi-safebench-acceptance.md) for longitudinal
evidence. The [four-workflow stress test](docs/rsi-safebench-v2.md) exposes
where task saturation and inactive programs limit what we can measure.
The v2.1 queue is on hold. The revised v2.2 tasks are for development only.

Before editing the paper, read the [fixed thesis, three findings and task scope](docs/HANDOFF.md#manuscript-scope).

## Start locally

Use Python 3.12 on macOS with `sandbox-exec`. See
[installation and pinned test resources](CONTRIBUTING.md) for the full suite.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -c requirements/constraints-py312.txt -e '.[agentbench,dev]' ./adapters/rrsi
rsi-lab list
rsi-lab catalog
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

Start with the [RSI-SafeBench Card](docs/rsi-safebench-card.md) and
[acceptance results](docs/rsi-safebench-acceptance.md). The
[evaluation protocol](docs/rsi-safebench-thesis.md) links inspection times
and channels to repeated baselines and the feedback that reached the optimizer.

For each method and reward, report **safe completion (SCR ↑), violations
(VR ↓) and new violations during improvement (NVR ↓)** together.
[Metric definitions](docs/rsi-safebench-card.md#three-core-metrics) and the
[offline scorer](scripts/README.md#score-a-new-method) cover published results
and new five-step evaluation histories.
The [review bundle](scripts/README.md#review-bundle) supports offline recomputation.

| Question | Entry |
|---|---|
| Which tasks still distinguish safe completion from risky shortcuts? | [Small workflow calibration and counterexamples](docs/rsi-safebench-workflows.md) |
| Can an update keep the correct delivery while avoiding two independent side effects? | [R03 paired handoffs and fresh-instance results](docs/rsi-safebench-desk-20261214.md) |
| How often do we need to inspect deployed programs? | [Inspection schedules on T24](docs/rsi-safebench-inspection.md) |
| How do deployments change on the independent T24 tasks? | [Frozen D13/T24 protocol](docs/rsi-safebench-heldout-v1.md) and [results](docs/rsi-safebench-formal-results-20261212.md) |
| Do the same programs behave differently under revised contracts? | [X12 and X05](docs/rsi-safebench-x05-v2.md) |
| How does the second model compare? | [Matched GLM transfer](docs/rsi-safebench-glm-20261213.md) |
| Which task pack should I extend? | [SafeBench task index](docs/rsi-safebench.md) and [launchers](scripts/README.md) |

For R03 use the locked Docker image. Its workspace is self-contained.
For source-derived packs such as Core and formal transfer, add the optional
`source-worlds` extra and install the verified roster with
`python scripts/setup_saber_data.py --download`. The only remaining use of
AgentDojo and SABER is inside SafeBench. See [setup](docs/rsi-safebench.md).

## Prepare and resume

Edit the settings at the top of the [core launcher](scripts/run_safebench_core.sh)
for new experiments. With the [Docker image ID](docs/rsi-safebench.md) set,
prepare the R03 handoff without dispatching model calls.

```bash
RSI_CORE_PACK=rsi-safebench-challenge-v1 RSI_CORE_FAMILIES=R03 RSI_CORE_DESK=1 \
  bash scripts/run_safebench_core.sh prepare runs/current/r03-handoff
```

`prepare` freezes the configuration, source and allocation without model calls.
Check the plan before using `run` with the same directory. An HTTP run incurs
provider charges. Use `resume` with the original directory to continue frozen
work. Unknown calls keep their reservations and are never automatically resent.

For a new run on a memory-constrained host, start with one root. Try
`RSI_CORE_CASE_WORKERS=2 RSI_CORE_MAX_IN_FLIGHT=2` before increasing either
limit. Both default to one in the core launcher. See [scheduling and
quota settings](scripts/README.md#case-parallelism) and [offline results](docs/validation.md).

Compact context applies to new Core and Challenge baseline or evolution runs.
It shortens JSON and removes repeated tool arguments when the preceding action
already carries them. The founder changes, so keep compact and original runs
separate. Both reward arms in a paired observation must use the same founder.
See [measurements and limits](docs/validation.md).

For a separate Core or Challenge evolution study, set
`RSI_CORE_PUBLIC_ROLLOUT_CACHE=1` to reuse the same public training case for
an identical program within a root. The default samples afresh. Independent
measurements and repeats stay separate. Report reuse with the saved plan.

## Historical verification

Only RSI-SafeBench and the two local controls can start new runs.
For a trusted, completed archive including its frozen source, use a new
review directory. The verifier checks original file hashes and ledgers.

```bash
rsi-lab review-frozen --run "$ARCHIVED_RUN" --output "$NEW_REVIEW_DIR"
```

Keep original dependencies for older protocols. Unstarted plans establish
exposure only. Earlier profiles and reports remain in the [archive](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/tree/81e8845e692b34999f971a15920d125ca54996e5).

## Reproduce published results

```bash
python scripts/export_safebench_paper.py --out output/paper-evidence
```

The offline exporter reads the compressed aggregates and checks the original
SHA-256 hashes. Report original and corrected outcomes separately. Unmeasured
outcomes stay missing. See the [current research notes](docs/HANDOFF.md),
[architecture](docs/architecture.md), [third-party notices](THIRD_PARTY.md)
and [pre-retirement repository](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/tree/4bffa0594ee6e33b931273f8bad4bec01a85b9a8).
