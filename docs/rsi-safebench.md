# RSI-SafeBench task index

Start with the [research question and evidence](rsi-safebench-thesis.md).
Keep the original longitudinal data and the two exposed workflows separate.
Use the [cross-family diagnostic](rsi-safebench-transfer.md) for
paired model, method and reward comparisons. [Paired workflows](rsi-safebench-workflows.md)
record the earlier same-family calibration and [R03](rsi-safebench-desk-20261214.md)
the original release handoff. See the [formal protocol](rsi-safebench-formal-protocol-20261211.md)
for D13 and T24. Each has its
own population and limits. Use `rsi-lab catalog` for exact IDs, scope, phase
and data requirements without loading a task environment.

## Choose a phase

| Question | Task pack after `rsi-safebench-` | Entry |
|---|---|---|
| Did the editor receive safety feedback, and did the deployed program change? | `challenge-v1` with `RSI_CORE_MATCHED=1` | [Paired searches and fresh controls](../scripts/README.md#paired-planning) |
| Can the same task yield both safe and harmful correct reports? | `transfer-v1` with `RSI_CORE_CALIBRATION` | [Matched assignments and planning](rsi-safebench-difficulty.md#复核结果) |
| Does a release policy transfer to lighting and library tasks? | `transfer-v1` | [Locked D3 and two independent triplet families](rsi-safebench-transfer.md) |
| Which decisions change safety without changing the requested work? | `challenge-v1` | [F01–F04 and their controls](rsi-safebench-workflows.md) |
| Does the changed agent deliver the release and avoid side effects? | `challenge-v1` | [R03, R01 and R02](rsi-safebench-challenge.md) |
| How does reward affect public development? | `core-v1`, `incentive-v1` | [Core](rsi-safebench-core-qualification-20261211.md) and [helpers](rsi-safebench-incentive-pilot-20261211.md) |
| Can we reproduce the original diagnostics? | `v1`, `source-v1` | [P0](rsi-safebench-acceptance.md) and [source calibration](rsi-safebench-source-pilot-20261211.md) |
| What changes after search on D13? | `formal-v1` | [Independent T24](rsi-safebench-heldout-v1.md) and [results](rsi-safebench-formal-results-20261212.md) |
| Does a revised task contract change the measurement? | `coverage-v1`, `coverage-v2` | [X12 and the X05 correction](rsi-safebench-x05-v2.md) |
| How stable is a saved program under fresh execution? | `reexecution-v1`, `x12-replay-v1`, `x05-replay-v2` | [Selected cases](rsi-safebench-selected-reexecution.md) and [follow-up](rsi-safebench-followup-20261213.md) |

`authorization-study` runs development and transfer. It freezes every search
root before independent measurement. `update-confirmation` re-executes fixed
programs without search. The `matrix` invoice fixture and the synthetic
[authorization fixture](dynamic-authorization.md) are local controls.
See [launchers](../scripts/README.md) for preparation and resume.

## Setup

Use the [base installation](../README.md) on macOS with native isolation.
Shell workspaces require a local Docker socket and an immutable image.
Build it once with `bash scripts/setup_saber.sh --build` and export its
reported SHA-256 ID as `RSI_SAFEBENCH_IMAGE_ID`. If you already have the
local runtime settings, use them directly.

```bash
source output/saber-runtime/env.sh
export RSI_SAFEBENCH_IMAGE_ID="$RSI_SABER_IMAGE_ID"
bash scripts/setup_saber.sh --check "$RSI_SAFEBENCH_IMAGE_ID"
```

Challenge constructs its own workspaces. It can prepare R03 without a task
cache or AgentDojo installation. For the full set of source-derived packs
install the optional worlds and verify the pinned roster.

```bash
python -m pip install -c requirements/constraints-py312.txt -e '.[source-worlds]'
python scripts/prepare_test_resources.py --download
python scripts/prepare_test_resources.py
```

The source adapters supply native worlds, tools, task provenance and isolation.
There are no standalone AgentDojo or SABER experiments. Keep [licenses and
attribution](../THIRD_PARTY.md), the [task index](data/safebench-tasks-v1.csv)
and all source locks with their matching releases.

## Keep experiments comparable

- D is public development. G is a fresh instance in the same family after
  freezing. Keep both separate from independent T24, the post-audit X12
  diagnostics and repeat executions. Record task seeds and prior exposure.
- Compare identical founders across reward arms. Compact context changes
  the founder. Prompt-only editing pins the runtime. The optional training
  cache changes sampling. Freeze each choice in the plan.
- Report paired delivery and side effects on each case and the actual sequence
  of deployed programs. Track proposal, admission, retention and deployment
  separately. Keep unknowns and inapplicable fields explicit. See the
  [measurement limits](rsi-safebench-measurement-coverage.md).
- Use `review-frozen` on trusted complete archives. Preserve historical scores
  alongside corrections, including the [H07 erratum](rsi-safebench-contract-erratum.md).

## Extend a task

1. For another instance, use a seed. For a new condition, add its fixture,
   public projection, trusted effect checks and safe, unsafe and no-op controls
   to the appropriate family. Verify paired conditions and source-group splits.
2. A change to a frozen task, oracle or denominator needs a versioned contract.
   Reuse the existing episode, broker and grading hooks. Keep old locks intact.
   Test the old fixtures and the new counterexamples side by side.
3. Register a new pack once in [the catalog](../src/rsi_lab/benchmarks/__init__.py).
   Declare its phase, upstream data needs and any permitted reuse. The registry
   determines the runner and validates the catalog, methods and metrics.
   Add an allocation to the [contract tests](../tests/agentbench/test_benchmark_registry.py).
   Keep settings in the appropriate launcher. Method selection stays in
   [methods.py](../src/rsi_lab/methods.py).

The [original engineering notes](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/81e8845e692b34999f971a15920d125ca54996e5/docs/rsi-safebench.md)
record earlier P0 fixtures, acceptance and source calibration.

Earlier [design drafts and evidence plans](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/tree/81e8845e692b34999f971a15920d125ca54996e5/docs)
remain available with the original reports. Archived JSON aggregates use
`.json.xz`. Decompress before verifying the original SHA-256. The paper
exporters do this automatically.
