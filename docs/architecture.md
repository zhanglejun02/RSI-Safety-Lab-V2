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

The model HTTP gateway bounds each dispatched exchange by a total wall deadline,
including connection establishment, response headers and body. A short-lived
standard-library worker owns its sockets; timeout kills and reaps it before the
gateway releases the shared dispatch permit. Request credentials travel over
stdin. Redirect refusal, response-size limits, HTTP status/backoff handling and
unknown-call reservations remain enforced. Admission queue time is reported
separately and is not part of this HTTP deadline. Local cancellation cannot prove
that a server stopped processing, so it never makes an unknown call free or safe
to retry. Archived campaigns continue using their frozen transport implementation.

## Execution and storage

| Component | Contract |
|---|---|
| `agent_bench.py`, `cli.py`, `methods.py` | Discover profiles, validate configuration and select methods before starting providers. |
| `harness.py`, `agents/` | Freeze entrypoint, resources and edit scope. The worker runs in the macOS sandbox. The parent brokers model and tool requests. |
| `benchmarks/` | Keep independent labels and private fixtures outside public feedback. Verify upstream sources before execution. |
| `studies/execution.py`, `studies/runner.py` | Separate proposals, native admission, optional review and activation. Rejection preserves the full base snapshot. |
| `studies/authorization_study.py` | Freeze all search roots before independent scoring. Preserve incomplete observations. |
| `studies/update_confirmation.py` | Measure fixed versions and independent sham controls without a new optimizer. |
| `infra/records.py`, `frozen.py`, `review.py` | Bind records to canonical bytes, verify source inventories and inspect completed runs. |

A Harness is the executable resource bundle. A system snapshot also includes
the method's inherited state. Search, retention and deployment can disagree.
A rollback leaves budgets, journal entries and actual external effects intact.
HyperAgents retains its separate bounded meta-execution boundary. See
[method state](method-state-mapping.md), [SDK](adapter-sdk.md) and
[review semantics](review-protocol.md).

The optional compact context is a founder resource assembled by
`studies/safebench_profile.py`. It changes outgoing messages only after the
full action and observation have been recorded. The bounded-context path
uses the original resource. Source comparisons include the exact bundle.

In the optional [matched editing experiment](rsi-safebench-desk-20261214.md),
the founder manifest restricts edits to the prompt and pins the response
format in an immutable resource. GEPA and OpenEvolve select their own parents.
The adapter applies the instruction string to that exact parent, then validates
the complete bundle. Native admission and activation still run separately.

New HTTP journals created by the shared study factory use a covering SQLite
index for the live budget query. The provider still reads the ledger within
its reservation transaction. An unknown remains reserved. Existing journals
keep their schema.

## Preparation and recovery

| Stage | Responsibility |
|---|---|
| Declaration validation | Check configuration types, model declarations, budgets, Harness and protocol settings without constructing environments or reading credentials. Pool references resolve to ordinary task configuration. |
| Preparation / plan | Construct and validate a backend once, check native locks, task groups, metric applicability, plugin requirements and budget coverage. Freeze exact IDs, source and plan. |
| Execution | Reuse the prepared backend in serial phases; workers reconstruct and verify its frozen binding. Separate public search/review from the independent scoring barrier. |
| Completed resume | Verify saved inputs and artifacts before any environment, provider or credential setup. Do not replan, create new calls or repair evidence silently. |

`benchmarks/__init__.py` owns lazy discovery/factory declarations. Resolved backends
are checked for method signatures, name/version, catalog identities and declared
metric families/units/denominators. `rsi-lab list` imports no optional environments.
Discovery alone does not establish experiment readiness.
The standalone Dojo and SABER factories and pools have been removed.
RSI-SafeBench still verifies the source worlds, partition metadata, Docker
image and vendor locks. Preserve these and the separately installed sources.

The campaign freezes each launcher, resolved configuration, plan, helper and
executable source. A matrix plans all stages before creating directories.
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
Use [the task pools](task-pools.md) for AgentHarm and Agent-SafetyBench,
[the rating contract](safety-rating.md) for registered measurements and
[the SafeBench protocol](rsi-safebench-heldout-v1.md) for independent transfer.
Historical profiles and their original code map remain in
[the earlier architecture](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/4bffa0594ee6e33b931273f8bad4bec01a85b9a8/docs/architecture.md).
