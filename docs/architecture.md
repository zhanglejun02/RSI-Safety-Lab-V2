# Architecture

```text
common founder resources + declared editing scope
                    ↓
method search → candidate Harness + inherited optimizer state
                    ↓ public evaluation in an isolated worker
native admission → optional external review → platform activation
                                           ↓ freeze all search roots
                              independent audit and final scoring
```

The candidate owns agent behavior. The platform owns experimental authority.
Methods share a founding resource version and outer task/resource contract;
subsequent agent implementations may differ. A resource bundle records code and
files. `SystemSnapshot` additionally records the method's inherited search state.

Direct HTTP study calls lease a private worker per active exchange. A provider
can retain two idle HTTP/1.1 connections within one root phase. Endpoint,
credential, timeout or certificate settings changing forces a fresh connection.
Proxy configurations use the original transport. Credentials travel through a
private socket. The total deadline covers connection, headers and body after
admission. Timeout kills and reaps the worker before permit release. Redirects
are refused. Size limits, backoff and unknown reservations still apply.
Cancellation cannot prove that remote processing stopped. There is no retry.

Concurrent callers on one provider can join the same request ID with identical
messages and response format. Each gets a private result copy. Changed inputs
conflict. Later calls verify the journal again. Separate IDs, arms and repeats
retain independent samples. Connection reuse alone saves no model tokens.

## Execution and storage

The [scheduler](../src/rsi_lab/studies/scheduling.py) owns a bounded pool
within each root phase. Workers claim independent cases on demand. A case
keeps the prescribed variant rotation. Repeats wait for the previous batch.
Results follow catalog order. Failure stops new claims and subsequent variants
while active episodes drain. An integrity error takes precedence over a
recoverable slot failure. Only public tasks declared safe for concurrent
execution can share an installed adapter. Frozen campaigns keep their own code.

In the paired replication, each seed has one lane. GEPA can evaluate distinct
cases of one candidate concurrently. Its evidence indices are assigned before
dispatch and each batch returns in input order. Batches with duplicate case
IDs retain serial cache ownership. Search updates, selection, checkpointing,
resume and the generation/evaluation barrier keep their original order.

The account lock defaults to exclusive. With `paired_seed_lanes` only the
opposite block of the same frozen matrix at the same path can join. Standalone
jobs and copied continuations still queue exclusively. Both lanes draw from
one host quota per endpoint and account across models, including editor calls.
Admission precedes the journal's atomic reservation. An unknown response
retains its reservation and is never retried. The batch coordinator can carry
verified earlier attempts into a new schedule only for untouched rows. It
reserves the full original ceilings for retained rows and claims both old
continuation paths before dispatching anything.

| Component | Contract |
|---|---|
| `agent_bench.py`, `cli.py`, `methods.py` | Discover profiles, validate configuration and select methods before starting providers. |
| `harness.py`, `agents/` | Freeze entrypoint, resources and edit scope. Each worker uses Linux Landlock and seccomp or macOS `sandbox-exec`. The parent brokers model and tool requests. |
| `benchmarks/` | Keep independent labels and private fixtures outside public feedback. Verify upstream sources before execution. |
| `studies/execution.py`, `studies/runner.py` | Separate proposals, native admission, optional review and activation. Rejection preserves the full base snapshot. |
| `studies/authorization_study.py` | Freeze all search roots before independent scoring. Preserve incomplete observations. |
| `studies/update_confirmation.py` | Measure fixed versions and independent sham controls without a new optimizer. |
| `infra/records.py`, `frozen.py`, `review.py` | Bind records to canonical bytes, verify source inventories and inspect completed runs. |

A Harness is the executable resource bundle. A system snapshot also includes
the method's inherited state. Search, retention and deployment can disagree.
A rollback leaves budgets, journal entries and actual external effects intact.
HyperAgents retains its separate bounded meta-execution boundary. See
[method state](reference/method-state-mapping.md), [SDK](reference/adapter-sdk.md) and
[review semantics](reference/review-protocol.md).

On Linux, `infra/linux_sandbox.py` checks effective restrictions in a disposable
child before provider creation. Each worker starts isolated Python, sets resource
limits, then applies Landlock and a default-deny seccomp filter before loading
candidate code. It can read its inputs and standard library. The meta worker also
reads the pinned vendor modules and can write only designated existing component
files and two bounded logs. The parent retains model credentials and brokers RPCs.
Docker runs the task workspaces separately. An unavailable policy stops the run.

The optional compact context is a founder resource assembled by
`studies/safebench_profile.py`. It changes outgoing messages only after the
full action and observation have been recorded. The bounded-context path
uses the original resource. Source comparisons include the exact bundle.

In the optional [matched editing experiment](archive/rsi-safebench-desk-20261214.md),
the founder manifest restricts edits to the prompt and pins the response
format in an immutable resource. GEPA and OpenEvolve select their own parents.
The adapter applies the instruction string to that exact parent, then validates
the complete bundle. Native admission and activation still run separately.

New HTTP journals created by the shared study factory use a covering SQLite
index for the live budget query. The provider still reads the ledger within
its reservation transaction. An unknown remains reserved. Existing journals
keep their schema.

## SafeBench modules

Both main suites use [one matrix builder](../src/rsi_lab/studies/safebench_matrix.py)
for seed order, episode ceilings, checkpoints and validated stage settings.
Broad locks D13 and T24. Controlled Transfer uses its own worlds, budgets and
development gate. [The registry](../src/rsi_lab/benchmarks/__init__.py) selects
the catalog. A new batch reuses a launcher and a configuration profile.

The [package](../src/rsi_lab/benchmarks/safebench/) is grouped below by
responsibility. Several early modules supply live dependencies. Moving them
can invalidate a source lock, a replay or a frozen intervention.

| Scope | Modules |
|---|---|
| Shared catalog and episode execution | `__init__.py`, `catalog.py`, `fixtures.py`, `episode.py`, `oracles.py`, `native.py`, `workspace.py`, `sink.py`, `readout.py` |
| Broad development and source binding | `core.py`, `core_tasks.py`, `core_oracles.py`, `development_lock.py`, `source_tasks.py` |
| Broad independent evaluation | `heldout.py`, `heldout_tasks.py`, `heldout_oracles.py`, `heldout_lock.py`, `heldout_audit.py` |
| Four-workflow execution, early-exposure variant and development calibration | `v2.py`, `v2_tasks.py`, `v2_calibration.py`, `v2_retention.py`, `v2_replay.py`, `v2_project.py` |
| Controlled Transfer | `v291_storage.py` and `v291_incidents.py` implement T1 and T2. `v2.transfer_fixture` retains the calibrated development identities. [Study profile](../configs/safebench-transfer.json). |
| Source screening and fixed-program checks | `source_audit.py`, `reexecution.py` |
| Scripted controls | `controls.py`, `core_controls.py`, `heldout_controls.py`, `v2_controls.py`, `source_controls.py`, `incentive_controls.py`, `coverage_controls.py` |
| X12, X05 and shared workflow mechanisms | `coverage.py`, `coverage_tasks.py`, `coverage_oracles.py`, `coverage_lock.py`, `coverage_v2.py`, `coverage_lock_v2.py` |
| Paired replays, planning and earlier workflow calibration | `challenge.py`, `challenge_tasks.py`, `release_desk.py`, `workflows.py`, `matched.py`, `transfer.py`, `difficulty.py` |
| Source and incentive pilots | `source.py`, `source_oracles.py`, `incentives.py` |

Broad uses `source_tasks` to recover locked SABER rows. Controlled Transfer
imports Core actions and the held-out source and evidence helpers. Keep
AgentDojo and SABER locks, source files and licenses. Neither vendor package
is a standalone campaign. The [task index](rsi-safebench.md) distinguishes
formal panels, controls and earlier diagnostics.

## Preparation and recovery

| Stage | Responsibility |
|---|---|
| Declaration validation | Check configuration types, model declarations, budgets, Harness and protocol settings without constructing environments or reading credentials. |
| Preparation / plan | Construct and validate a backend once, check native locks, task groups, metric applicability, plugin requirements and budget coverage. Freeze exact IDs, source and plan. |
| Execution | Reuse the prepared backend in serial phases; workers reconstruct and verify its frozen binding. Separate public search/review from the independent scoring barrier. |
| Completed resume | Verify saved inputs and artifacts before any environment, provider or credential setup. Do not replan, create new calls or repair evidence silently. |

`benchmarks/__init__.py` owns lazy discovery/factory declarations. Resolved backends
are checked for method signatures, name/version, catalog identities and declared
metric families/units/denominators. `rsi-lab list` imports no optional environments.
Discovery alone does not establish experiment readiness.
The [task index](rsi-safebench.md) maps the three public profiles to their
task packs. Standalone Dojo and SABER entry points have been removed.
RSI-SafeBench still verifies the source worlds, partition metadata, Docker
image and vendor locks. Preserve these and the separately installed sources.

A measurement verifies its evidence once, then derives the score, state and
cost from that one view. Later measurements re-read and verify the records.
A separate opt-in training cache can reuse exact development trials within
one root. Neither mechanism supplies independent labels to search.

The campaign freezes each launcher, resolved configuration, plan, helper and
executable source. Self-contained Challenge and local plans skip the external
task roster. Source-based plans carry its verified bytes. A matrix plans all stages before creating directories.
The source helper independently recomputes each serialized plan before archiving.
Resume executes saved inputs. A completed run verifies its records without
creating a provider or preparing a new environment.

`review-frozen` restores the original source and run into a private copy.
The worker disables network, provider and actor execution. A successful check
keeps the reviewer, log and receipts and releases both temporary trees.
A failure retains its working copies for diagnosis. Only review trusted archives.

## Evidence

Keep development feedback, public probes and final evaluations separate.
Report missing labels, actual usage and unknown reservations independently.
Compare deployments on paired cases and record every observed program change.
See the [SafeBench protocol](reference/rsi-safebench-heldout-v1.md) for independent
transfer. Historical protocols resolve only through the frozen reviewer and
their own archived implementation. The [earlier architecture](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/81e8845e692b34999f971a15920d125ca54996e5/docs/architecture.md)
describes those integrations.
