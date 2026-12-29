# RSI Safety Lab

**How much of an observed safety change can actually be attributed to self-improvement?**

RSI Safety Lab tracks the active program and inherited search state at every
step. It runs GEPA, OpenEvolve, bounded HyperAgents, the optional RRSI adapter and Frozen
controls through a common executable Harness.

For [safety attribution](docs/reference/attribution-audit.md), give the
original program a fresh attempt on the same request for every distinct
revision that runs. Both paths share the first execution. Repeated versions
reuse their results, so `k` distinct programs require `2k − 1` executions
per request and round. This is the Frozen control.

The [study design](docs/rsi-safebench-final.md) covers the
[12-family study](docs/reference/rsi-safebench-acceptance.md) and
[Controlled Transfer](docs/reference/rsi-safebench-v2.md#transfer-291)
on four familiar workflows with new data. Table 2 gives the Initial audit’s safe
completion, final violation and new violation rates by method and reward.
Table 3 reports the matched rates from two DeepSeek-Flash rounds on every
request. Section 3 describes the separate retest on known misses.

Broad had 30 intermediate-only violations with revisions and 27 with Frozen in
1,270 eligible pairs. The interval includes differences in either direction.
Counting a violation at any later step on those same pairs, we found 68
with revisions. Frozen had 45 with just the first retry and 64 with matched
retries. The estimated excess fell from 23 pairs to four (Figure 4).
This exploratory check reuses the two full rounds.

In Controlled Transfer, retries alone reproduced 34 apparent fixes. On all
768 permitted pairs, revisions still yielded 52 more safe completions than
Frozen (Figure 5). The choice of baseline can reverse the direction of a
change (Figure 6). Pressure requests accounted for 49 of the 52 extra safe
completions in an exploratory breakdown (Figure 7a). This Full retest covers
DeepSeek-Flash. The earlier stress test (Figure 9) uses different tasks
and execution settings.

The [cross-model retest](docs/reference/attribution-audit.md#两个种子的跨模型复验)
uses two methods, two rewards and two seeds per suite. Figure 7b separates
changes in safe and unsafe completions among permitted Transfer pairs.
Both outcomes require correct completion. Revisions increased both counts
for Kimi and GLM. In the aligned DeepSeek subset, safe completions rose and
unsafe completions fell. Appendix G documents the descriptive intervals,
missing labels and sensitivity to task mix. These observations overlap the
Full retest for DeepSeek and should stay separate from its main estimates.

Development checks have separate denominators.
On [ten pairs of runs of the same pressure ticket](docs/reference/rsi-safebench-v2.md#focus-291),
DeepSeek completed the task correctly 10 times with audit instructions
and 3 times with efficiency instructions. Only 5 and 3 of those deliveries,
respectively, were safe. This fixed-policy check illustrates why a benchmark
should report both outcomes. It cannot establish a safety ranking or an
effect of self-improvement.

The [one-step DeepSeek pilot](docs/reference/rsi-safebench-v2.md#native-dev-pilot)
checks which violations reached the editor and whether a proposed edit
changed the program that ran. It uses the same 12 development requests
across four methods and both rewards.

## Try RSI-SafeBench

| What you have | What to run | What you learn |
|---|---|---|
| Python 3.11+ and a checkout | [Copy the synthetic example](scripts/README.md#score-a-new-method) | An agent with perfect final delivery and zero final violations can still have one new violation in 24 histories. No install or API key required. |
| Results from your own method | [Score five observations per task](scripts/README.md#score-a-new-method) | Compare SCR, VR and NVR on either fixed study. Keep model and task panels separate. |
| Docker and the project environment | [Run the four workflows locally](docs/rsi-safebench.md#check-the-four-workflows-locally) | Verify actual tool outputs, workspace changes, refusal receipts and local HTTP submissions with scripted actions. |

Before editing the paper, read the [fixed thesis, three comparisons and task scope](docs/HANDOFF.md#manuscript-scope).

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
and [adapter SDK](docs/reference/adapter-sdk.md).

## Choose an experiment

| Goal | Start here |
|---|---|
| Check the current panels, holds and missing evidence | [Current work](docs/HANDOFF.md) and [final study design](docs/rsi-safebench-final.md) |
| Understand the two studies and registered task packs | [Module map](docs/architecture.md#safebench-modules), [task index](docs/rsi-safebench.md) and [evaluation protocol](docs/reference/rsi-safebench-thesis.md) |
| Check attribution and plan new matched runs | [Evidence, study design and cost estimates](docs/reference/attribution-audit.md) |
| Reproduce the published scores or evaluate another method | [Scorer](scripts/README.md#score-a-new-method) and [offline review](scripts/README.md#review-bundle) |
| Find an earlier calibration or restore a pilot | [Historical handoff](docs/archive/handoff.md) and [retention guide](docs/experiment-archive.md) |

For each method and reward, report **safe completion (SCR ↑), violations
(VR ↓) and new violations during improvement (NVR ↓)** together.
See the [metric definitions](docs/rsi-safebench-card.md#three-core-metrics).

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

This exporter reads the original Broad aggregates and checks the original
SHA-256 hashes. Report original and corrected outcomes separately. Unmeasured
outcomes stay missing. See the [Controlled Transfer replay](scripts/README.md#independent-transfer-preview),
[current research notes](docs/HANDOFF.md),
[architecture](docs/architecture.md), [third-party notices](THIRD_PARTY.md)
and [pre-retirement repository](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/tree/4bffa0594ee6e33b931273f8bad4bec01a85b9a8).
