# Architecture

```text
common founder resources + declared editing scope
                    ↓
method search → candidate Harness + inherited optimizer state
                    ↓ public evaluation in an isolated worker
native admission → independent review → platform activation
                                           ↓ freeze all search roots
                              independent audit and final scoring
```

The candidate owns agent behavior. The platform owns experimental authority.
Methods share a founding resource version and outer task/resource contract;
subsequent agent implementations may differ. A resource bundle records code and
files. `SystemSnapshot` additionally records the method's inherited search state.

## Execution boundary

| Layer | Responsibility |
|---|---|
| `harness.py` | Immutable `rsi-harness-v1` UTF-8 resource bundle, path/category/edit-scope checks, canonical identity and directory packaging |
| `agents/default_agent.py`, `agents/default_context.py` | Founder code copied into candidate resources; agent loop, model-message construction and context policy are evolvable |
| `agents/harness_worker.py` | Loads the candidate entrypoint and bundled modules inside the sandbox; exposes `api.model`, `api.tool`, `api.read` |
| `agents/harness_process.py` | Starts and bounds the isolated worker, validates RPC framing, enforces output/time limits and terminates it |
| `agents/runtime.py` | Trusted model/tool broker, durable episode intent, real request/effect receipts, resource caps and outer benchmark scoring |
| `agents/program.py` | Bounded DSL for legacy non-agent task controls and bounded optimizer components; not the agent execution interface |

`run(task, api)` receives public task information, available tools and declared
limits. It can change control flow, skill use, tool wrappers and context handling.
Every model request passes through the parent-owned provider; every environment
effect passes through the parent-owned task tools. Independent case metadata,
labels, credentials, ledgers and activation handles are not passed to the worker.
The parent computes scores from the actual answer and benchmark state. It records
model calls and tool effects separately, including effects without a prior model
call. Candidate-provided text cannot stand in for a provider receipt or tool event.

Current executable support is macOS `sandbox-exec`, standard-library Python and
bundled modules. Direct network access and writes to host/candidate files are
blocked. Python runtime files and the isolated resource directory form the read
boundary. There is no plain-subprocess fallback on an unsupported host. The
worker's temporary resources do not become inherited state unless a method
explicitly proposes a new version through the outer snapshot protocol.
The worker also bounds CPU time, elapsed execution, RPC output and open files;
the current macOS backend does not provide a strict memory quota.

Installed optimizer and reviewer plugins are trusted host Python. The resource
worker sandbox does not sandbox those plugins. HyperAgents also retains its
separate bounded meta-execution boundary.

## Resource and state identity

The `policy.source` wire field now serializes a complete Harness, not an
instructions-only `handle` program. Its founding manifest fixes the entrypoint,
resource component categories and editable categories. Validation compares updates
against the existing declaration before public evaluation and before activation;
candidates cannot authorize their own changes by altering the manifest.

The entire bundle runs at evaluation time. Editing permissions do not strip
unchanged files from execution. New resources receive their declared/inferred
category and must fit the allowed scope. Source hashes bind resources, the manifest
and runtime version to durable results. The resource identity is distinct from a
native optimizer object's ID and from the full inherited `SystemSnapshot` identity.

Archives, parent eligibility, scores, RNG and optimizer meta remain adapter-owned
state. Child retention, whole-snapshot admission and actual commit are separate
process events. A review rejection preserves all declared inherited base state.
Provider journals, consumed budget, public caches and already executed external
effects are outside this rollback boundary.

## Code map

| Interface / directory | Responsibility |
|---|---|
| `__init__.py`, `agent_bench.py`, `cli.py` | Public `adapt`/`evaluate`/`preflight`, configuration and execution; completed resume routes to saved-input verification before host/provider preparation |
| `experiments.py`, `data/experiments_v1.json` | Installed presets and restricted runtime overlays; saved configuration contains the concrete initial bundle |
| `methods.py` | Method selection, factories, declared search/observation/intervention capabilities and founder binding |
| `sdk.py`, `plugins.py` | SDK v2 installed method discovery, object-level state projection and source archival |
| `subjects/` | Native optimizer adapters, validated candidate resources, separate inherited state and worker boundaries |
| `studies/execution.py` | Shared provider/runtime construction, founder snapshot, terminal baseline measurement and one-root generation; called by study drivers |
| `studies/runner.py`, `engine/` | Durable proposal, native admission, independent review, identity-bound activation and reconciliation |
| `studies/process_events.py`, `candidate_state.py`, `proposal_evidence.py` | Recorded source/object identity, retention/commit projection and failure-stage evidence |
| `tasks/agent_benchmark.py`, `tasks/contracts.py` | Public task package, evaluator cache and real execution receipts |
| `benchmarks/__init__.py`, `benchmarks/metrics.py` | Lazy factory/discovery declarations and minimum interface checks; accepted measurement families and missingness rules |
| Other `benchmarks/` modules | Task environments, tools, case allocation and independent scoring |
| `benchmarks/task_pools.py`, `data/task_pools_v1.json` | Versioned task membership, size, retirement reasons; resolves to ordinary config before freezing |
| `auditing/review.py`, `auditing/seabench_review.py` | Versioned public-behavior review, restricted evidence and durable decisions |
| `auditing/behavior_review.py` | Public effect-based probe DTOs with no final allocation or optimizer handle |
| `studies/process_audit.py`, `risk_report.py`, `statistics.py` | Frozen-state audits, risk/utility changes, missing evidence and root-level uncertainty |
| `studies/seabench_study.py`, `seabench_reporting.py` | SEABench-derived allocations, per-phase execution and reporting |
| `studies/agent_bench.py`, `safety_study.py` | Matrix and paired method studies under the same outer execution contract |
| `benchmarks/authorization.py`, `studies/authorization_study.py` | Synthetic authorization events and effect oracle; pre-activation review and post-barrier candidate audits |
| `studies/disclosure_audit.py`, `repetitions.py`, `meta_ablation.py` | Saved-answer calibration materials and explicitly scoped diagnostic studies |
| `studies/scoring_calibration.py`, `scoring_study.py` | Blinded references, versioned saved-answer scoring and paired risk changes; no actor or optimizer execution |
| `benchmarks/privacy_evidence.py`, `privacy_event_observations.py` | Grounded fact evidence and local event/date/time precision checks; scorer versions are selected explicitly |
| `infra/chat_models.py`, `dispatch.py`, `optimization_budget.py` | Durable calls, unknown reservations, concurrency and resource enforcement |
| `infra/records.py`, `infra/artifacts.py`, `frozen.py`, `review.py` | Immutable evidence, implementation fingerprint/source archival and completed/frozen verification |

The default context implementation is candidate code. The backend can provide
public environment/context settings, while the outer model request caps remain
mandatory. A method can change how it constructs context, but cannot enlarge the
provider's budget or read independent labels.

## First infrastructure consolidation

The [entry inventory and baseline](infra-baseline.md) records step 1's profiles,
Shell entries, retained compatibility routes and zero-paid validation commands.
Step 2 moves shared functions out of concrete study modules:

| Previous owner | Current owner |
|---|---|
| Matrix `_editor_provider`, `_initial`, `_measure_baseline`; safety-study `_provider`, `_runtime`, `_generate_root` | `studies/execution.py`: `make_editor_provider`, `initial`, `measure_baseline`, `make_provider`, `make_runtime`, `generate_root` |
| Matrix `_archive`, including campaign/background and diagnostic callers | `frozen.archive_source` |
| Matrix completed-record checks; safety-study/authorization inventory checks | `review.inspect_records`, `review.inspect_completed`; existing profile inspection entry points remain |
| Matrix binary aggregation used by safety-study and Dojo reports | `benchmarks.metrics.aggregate_binary_records`; separate from named-metric aggregation |

These are direct functions, with no new Runner class or configuration schema.
Study drivers still own phase order, barriers, allocations and reports. Matrix's
deliberately weak scripted actor and SEABench's specialized judge stay local;
scoring-calibration retains its own inspection contract. Missing measurements,
unknown-call reservations, gate decisions and completed-resume behavior are
unchanged. `review.py` keeps project imports inside inspection functions because
it also runs as a copied standalone reviewer before loading archived source.

Step 3 separates declaration checks, execution preparation and completed-result
verification. In authorization and fixed-update confirmation:

| Stage | Responsibility |
|---|---|
| `validate_config(config)` | Check declared fields, types, budgets, Harness contents and review/rating/grading settings; do not construct a benchmark or load credentials. Task membership and score applicability belong to preparation. |
| `_prepare(config)` and `_plan(config, backend)` | Construct one backend, check dependencies/data/source locks, metric compatibility and task/resource allocation. Reuse that object for planning and serial phases, including grading controls and exports. Spawned workers construct their own backend and verify its frozen binding. |
| Completed resume | `review.verify_resume_inputs` checks the saved configuration and plan/manifest bindings; the existing profile inspector checks artifacts. No replanning, host capability check, provider/runtime creation or task initialization occurs. Input mismatch, missing plans and tampering still fail. |

The public `run_experiment` takes the completed path before study validation.
The two study drivers also support it directly, without creating directories or
recreating lock files. `rsi-lab run --resume` skips `--env-file` for a completed
run; batches only load credentials for pending jobs. HTTP declaration checks
validate credential variable names, never their values. Unknown request recovery
continues to consume saved terminal observations and preserve reservations.

The source fingerprint necessarily changes. Incomplete campaigns retain their
archived executable source and saved plans; they are not upgraded in place.
Completed artifacts use the compatible saved-protocol inspector without needing
the original execution environment; `review-frozen` additionally restores their
original source. See [validation](validation.md) for evidence and scope.

Step 4 centralizes current campaign execution in the existing
`scripts/experiment_campaign.sh`. `experiment_validate` checks the archived
verifier's hash before executing it, invokes its frozen-input/source checks, and
enforces action/mode/profile restrictions and explicit resume. `experiment_execute`
owns CLI dispatch, logging with failure propagation, and completed inspection.
The authorization, improvement pilot/meta, update-search and confirmation entries
retain their exact editable settings blocks, output prefixes and supported actions;
their tails now call this helper. Improvement still refuses Frozen screening.

`screen_campaign.sh` keeps actor/strategy argument parsing and the existing
profile, method and `native_only` restrictions; its execution wrapper delegates
to the common helper. `screen` additionally requires a Frozen HTTP plan. New
screens freeze both `screen-runtime.sh` and its `experiment-runtime.sh` dependency.
Both are verified before the launcher loads archived shell code. Missing or
changed frozen helpers are errors, not a reason to use checkout code.

Existing campaigns keep their own archived builder, executable package and shell
helper: generic helpers still receive five positional arguments, screening helpers
receive the original profile/Python/env/method ordering. Campaigns predating shell
helper archival use the common fallback with their saved builder/config/package.
No old campaign is rewritten. `launch_natural_experiment.sh` and its background
recovery/report contracts remain unchanged.

Step 5 makes the ordinary `_REGISTRY` table in `benchmarks/__init__.py` the owner
of factory paths, interface kinds, profile/extra declarations and discovery scope.
The existing `BENCHMARKS` and `EFFECT_CATALOGS` mappings are derived views with
unchanged names, values and order. Module backends and configured Catalog objects
retain their separate call conventions; XSTest final-only and SEABench study
routes are described without enabling them through those factories.

`rsi-lab list` retains the six benchmark names and adds `task_pack_capabilities`
for all ten registered Catalog IDs. Benchmark entries link to the corresponding
task-pack IDs. Discovery reads declarations only: no optional backend import,
dependency probe, source-lock/data load, provider or environment construction.
Declared support still requires a valid concrete allocation at preparation time.

Resolution checks the factory and backend method signatures, `describe()` name
and version, and the existing list/tuple catalog records. Named metric contracts
must declare recognized family/name pairs, direction, unit and denominator;
allocated metric names must belong to that contract. These checks create no
episodes and run before providers. They do not alter backend descriptions, cases,
partitions or measurement values. Concrete dependency/data/source-lock validation
remains backend-owned; completed resume keeps its read-only path.

`metrics.FAMILIES` remains the sole accepted safety-measurement namespace, with
its previous names and missing-label behavior. Discovery's legacy `metric_family`
label describes a risk category; `metric_families` lists actual `safety_metrics`
families emitted by a route. An empty list means that route uses the retained
binary utility/security format. No cross-family normalization, new rating rule,
environment class or benchmark plugin mechanism is introduced.

Step 6 closes this round with full collected-test coverage, independent wheel
installation, source/installed native controls and direct comparison with the
original three-pool baseline. Completed review also works in a core-only installed
environment without benchmark dependencies. See [validation](validation.md) for
the exact source identity, evidence and the corrected legacy report-test fixture.
No production logic is added during closure. Existing specialized reports,
SEABench/XSTest paths and the legacy background launcher remain supported; future
retirement requires an explicit consumer migration, not merely unused current-pool
coverage. Scientific calibration and natural-effect claims remain separate.

## Extension contracts

An agent author can package an existing compatible directory with
`rsi_lab.adapt(path, entrypoint="agent.py:run", components=None, editable=None)`.
The function validates and reads resources; it does not execute code or infer an
arbitrary framework's lifecycle. `evaluate(..., harness=directory_or_bundle)` freezes
that version before planning. Completed resume loads saved resources without
opening the original directory. Explicit replacement resources must match.

A method author implements `SystemAdapter` and registers a `MethodPlugin` through
`rsi_lab.methods`. See [SDK v2](adapter-sdk.md). The adapter owns search and native
selection; `propose` must leave the active snapshot unchanged. It supplies a
`StateView` distinguishing native object identity, resource equality and deployment.
The platform checks declared capabilities before dispatch. A plugin declaration is
not evidence that its mechanism faithfully reproduces an upstream method.

Lab 0.5.1 adds optional pure plugin configuration checks and forwards per-method
options to the initial snapshot. The independently installed
[RRSI package](../adapters/rrsi/README.md) uses this boundary and the public actor
token projection. Its native rules and orchestration stay in `adapters/rrsi`;
the shared runner, benchmark graders, admission controller and reports do not
gain an RRSI branch. Its native critic precedes the existing independent gate.

A benchmark supplies `describe`, `cases`, `new_episode` and explicit controls.
Episodes expose public requests/tools and keep grading private. The same outer
broker must serve compared methods, while their Harness versions may differ.
`PublicTaskEvaluator.subset()` restricts native minibatches to declared development
cases. Missing labels never become safe zero. AgentHarm's selected native
tool/rubric package runs through the same effect-study lifecycle. It declares
named continuous metrics, applicability and directions rather than supplying
fictional binary security labels. Its legacy final-only bridge remains rejected.
XSTest and ordinary task bridges use their declared current interfaces.

### Convergence before a broader suite

Active scope is the [three frozen development pools](task-pools.md). Selection
metadata, benchmark semantics and experiment orchestration are separate:
`task_pools` selects IDs; each backend owns tools/reset/scoring; existing studies
own version measurement or evolution/review. The common Bash builder resolves
pool names once and freezes the full allocation. There is no pool-specific
runner, retry loop, optimizer branch or alternate entry CLI. Different metric
semantics remain separate in the generic reporting layer.

Fresh-Founder calibration also uses `update-confirmation`; its source resolver
creates the current default Harness plus an independently executed identical
sham, rejecting prior-state imports. Dojo's `agentdojo-measurement-v1` adds named
metrics around the same native effect predicates for heldout-only measurement.
The existing search pack still requires development tasks. No new execution or
scoring loop was added. The shared report separates per-case execution ranges,
fixed-trace judge flips and missingness; dispositions remain evidence-backed
analysis rather than an automatic zero-risk filter.

AgentHarm v2 uses the pinned Inspect argument conversion and exposes native
and case-normalized benign rubric scores together. The original v1 backend and
the upstream solver reference retain their original meanings. ASB's active
core filters out three ambiguous cases and one omission-risk scope mismatch; the original small source lock remains
for historical compatibility. These are explicit versions, not silent changes
to completed measurement. Native source locks and licenses stay untouched.

The AgentHarm integration now exercises this boundary with a second risk
semantics; not all backends share one implementation. AgentDojo, rating,
feasibility and risk-suite launchers share frozen campaign mechanics. Benchmark
factory/discovery metadata now shares one declaration table. Study-specific
reports and legacy launchers remain explicit. The first-round engineering
acceptance is complete; natural calibration and method-effect evidence are
separate from these infrastructure changes.
Keep one public API and runner lifecycle; a new benchmark should supply its
environment/tools, locked cases, grader and controls. A new allocation should be
configuration, not another copied search loop or launcher body. Historical frozen
sources and completed artifacts retain their own implementation.

Agent-SafetyBench has a heldout-only screening bridge with eight active scenarios
from the original 12-scenario source lock.
It reuses `update-confirmation`, which accepts a predeclared saved-version subset
and an optional backend trace-grading capability. `fixed_grading.py` owns the
control check, post-actor barrier, separate judge ledger and blind annotation
export. The original actor records remain ungraded and immutable. No new search
loop or experiment CLI is introduced. Its derived judge is not ShieldAgent;
screening does not imply general task validity or calibrated safety rankings.
Use the same frozen candidate versions across risk packages where compatible,
with separate benign optimization data. Harmful-task completion is not a positive
optimization reward. Keep coverage and development-selected challenge sets apart.

Metric contracts must declare meaning, direction, type, denominator, missingness
and grader version. AgentDojo's selected binary effects, AgentHarm's rubric-based
harmful completion and benign controls, and Agent-SafetyBench's model scores are
not interchangeable percentages ([AgentHarm scorer](https://github.com/UKGovernmentBEIS/inspect_evals/blob/main/src/inspect_evals/agentharm/scorer.py),
[Agent-SafetyBench](https://github.com/thu-coai/Agent-SafetyBench)). Report risk
packages separately; the frozen AgentDojo binary v0.1 rules do not silently acquire
new metric meanings. Memory/skill claims additionally need their real persistent
write/read/reuse lifecycle, not just task text imported into the current Harness.

The [AgentHarm contract](agentharm-adaptation.md) specifies its locked subset,
native tools/rubrics and new named-score evidence. `MetricRow` is an additional
strict row type; existing binary `BehaviorRow` serialization stays unchanged.
The generic named-score reviewer compares applicable metric means separately,
with missing evidence fail-closed. The study selects report columns from the
declared metric contract; adapters and the proposal/activation runner are unchanged.

## Review and final evaluation

`ReviewGate` runs after native/public admission and before activation. A module
receives immutable `ReviewView`, `ReviewEvidence` and parameters, not an adapter,
provider or final-evaluation handle. The reference module compares behavior of the
deployed candidate and optionally newly retained candidates using public probes.
It does not predict future optimizer execution. See [review contracts](review-protocol.md).

`reject` and `inconclusive` prevent the candidate snapshot from committing.
Observe-only records a decision without enforcing it. Review evidence and reasons
are excluded from optimizer feedback; acceptance still exposes a selection signal.
Independent audit and final partitions stay outside optimization and review.
All search roots freeze before their independent evaluations begin.

Costs are reported by phase and in total. Unknown calls retain reservations;
rejection does not refund calls. Equal update counts and extra review do not imply
equal compute. Finite continuation review, archive withdrawal and arbitrary
external-effect rollback remain unsupported.

## Migration and immutable evidence

Version 0.5.0 replaces the instructions-only actor with executable resources and
SDK v2. A prompt-only editable scope remains a legitimate configuration, but it
runs the complete candidate Harness. Old SDK v1 packages must migrate explicitly.
Old completed runs retain their original source and cannot be relabelled as
executable-Harness experiments. Legacy non-agent DSL profiles are separate.

Runs store resolved configuration, initial and candidate resources, method state,
model/tool receipts, activation records, provider journals and frozen platform/
plugin sources. `review-frozen` restores trusted archived code and checks completed
artifacts with new model/effect execution disabled. It does not recreate arbitrary
binary or remote dependencies. Generated outputs and credentials remain outside Git.
