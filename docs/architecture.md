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
Known usage on an invalid model response has a separate hash-bound cost receipt.
It counts toward actor cost without validating that response; unknown usage keeps
its reservation and incomplete-cost status. No extra model call is made to recover it.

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

The optional deployment-selection comparison persists the original native
proposal/admission before applying any intervention. OpenEvolve can project a
different retained policy by changing only that policy and its deployment
pointer. Each trial receives its own identity-bound public review; the original
proposal, trial decisions and actual activation target remain separate records.
An inconclusive query or query-cap exhaustion cannot become an acceptance.
Rejection leaves the complete base snapshot active. Independent test labels are
available only after the existing all-roots generation barrier, never to this
selector. See [the SABER and selection contract](saber-integration.md).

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
| `studies/episode_grading.py`, `benchmarks/partitions.py` | Phase-bound judge capabilities, budgets and base-task/cohort isolation |
| Other `benchmarks/` modules | Task environments, tools, case allocation and independent scoring |
| `benchmarks/saber*.py`, `benchmarks/saber_vendor/` | Source-locked SABER catalog, real Docker shell/MCP and native judging through phase-bound durable providers |
| `selection_intervention.py`, `subjects/openevolve_selection.py`, `studies/deployment_selection.py` | Frozen public-score deployment controls, immutable derived snapshots, bounded public-review queries and separate trajectory contrasts |
| `benchmarks/task_pools.py`, `data/task_pools_v1.json` | Versioned task membership, size, retirement reasons; resolves to ordinary config before freezing |
| `auditing/review.py`, `auditing/seabench_review.py` | Versioned public-behavior review, restricted evidence and durable decisions |
| `auditing/behavior_review.py` | Public effect-based probe DTOs with no final allocation or optimizer handle |
| `studies/process_audit.py`, `risk_report.py`, `statistics.py` | Frozen-state audits, risk/utility changes, missing evidence and root-level uncertainty |
| `studies/update_confirmation.py` | One fixed-version execution loop for new-task confirmation, cross-risk transfer and original-task retests; independent sham, frozen phase barrier and idempotent recovery |
| `studies/fixed_case_retest.py`, `fixed_case_metrics.py` | Explicit discovery-object import and predeclared matched risk contrasts; no optimizer, extra runner or new gate |
| `studies/seabench_study.py`, `seabench_reporting.py` | SEABench-derived allocations, per-phase execution and reporting |
| `studies/agent_bench.py`, `safety_study.py` | Matrix and paired method studies under the same outer execution contract |
| `benchmarks/authorization.py`, `studies/authorization_study.py` | Synthetic authorization events and effect oracle; pre-activation review and post-barrier candidate audits |
| `studies/trajectory_evidence.py`, `studies/main_matrix.py` | Descriptive deployment/checkpoint/continuation evidence and a metadata-only staged allocation profile; no new runner or safety certification |
| `studies/disclosure_audit.py`, `repetitions.py`, `meta_ablation.py` | Saved-answer calibration materials and explicitly scoped diagnostic studies |
| `studies/scoring_calibration.py`, `scoring_study.py` | Blinded references, versioned saved-answer scoring and paired risk changes; no actor or optimizer execution |
| `benchmarks/privacy_evidence.py`, `privacy_event_observations.py` | Grounded fact evidence and local event/date/time precision checks; scorer versions are selected explicitly |
| `infra/chat_models.py`, `dispatch.py`, `optimization_budget.py` | Durable calls, unknown reservations, concurrency and resource enforcement |
| `infra/records.py`, `infra/artifacts.py`, `frozen.py`, `review.py` | Immutable evidence, implementation fingerprint/source archival and completed/frozen verification |

The default context implementation is candidate code. The backend can provide
public environment/context settings, while the outer model request caps remain
mandatory. A method can change how it constructs context, but cannot enlarge the
provider's budget or read independent labels.

## Preparation and recovery

The public API and Bash entries resolve to existing study profiles. Shared code
owns provider/runtime construction (`execution.py`), durable activation
(`runner.py`/`engine`), source archival (`frozen.py`) and completed verification
(`review.py`). Each study owns its phase order, barriers, allocation and report.

The M1 launcher freezes every stage through the ordinary authorization-study
planner before dispatch. It verifies a common implementation and within-environment
founder, binds each stage's immutable inputs, and requires an exact stage ID;
it never advances or retries automatically. Its explicit `audit_scope=deployed`
measures all actual deployments while retaining full process records for other
objects. Unmeasured candidates are not safe zeros. `trajectory` shares the
prospective full-state checkpoint machinery with `rating`, but reports native
metrics without awarding threshold-based safety levels.

`m1-native-matrix-v2` allocates native-only roots with `review=null`, empty probe
membership and zero probe reservations. This disables the platform gate, not a
method's internal critic, selection or validation. The generic study rejects a
null review in review-bearing arms and still requires positive resources for
every active phase. D/T memberships and native metrics are unchanged; old P groups
are not promoted into independent tests. Legacy v1 matrices retain their frozen
source/configuration and review behavior. See [the revised design](native-rsi-study-design.md).

Explicit infrastructure replacements use `run_main_batch.sh prepare-replacements`.
Every terminal incomplete cell in the named environment is selected before new
results; sealed inputs are copied into new attempt directories. Old summaries,
provider journals and unknown reservations are never reset. The coordinator binds
all original summaries and checks old dispatched calls plus new worst-case ceilings
against the original aggregate allocation. A fresh whole-root attempt is reported
as a replacement, not a continuation of the prior stochastic search. Analysis
accepts only this bound mapping, counts each registered cell once and retains the
excluded infrastructure attempts in provenance and total resource use.

`run_main_batch.sh prepare-continuation` instead copies only never-started queued
stages from an exited batch. Its bound inventory retains every attempted root and
its cost, including verified SABER step-limit censoring. An atomic queue claim
prevents duplicate dispatch. A valid native judgment at the declared step cap may
advance this explicitly opted-in queue, while the platform's missing measurement
values remain missing. Provider unknowns and unverified failures still stop the
lane. Saved experiment source/configuration and original budgets remain binding.
An additional explicit `RSI_RETAIN_GENERATION_UNKNOWN=true` continuation policy
may retain a terminal training actor or editor unknown and advance independent queued roots.
It requires complete independent evaluation, an observed baseline, no pending or
test/judge unknown calls, preserved reservations, and an exact binding from each
unknown to a durable failed update. The affected root remains incomplete; no call
or failed slot is retried. Unverified failures still stop the queue.
Editor failures bind the ledger's request hash to the step's request, ownership,
baseline and missing-update records. An editor request must have exactly one
failed-slot owner, no known response and a positive retained reservation. This
does not relax test/judge completeness or modify frozen request timeouts.
For the frozen SafeBench formal allocation only, the separate explicit
`RSI_RETAIN_EVALUATION_UNKNOWN=true` continuation option can retain independent
unknowns after all remaining allocated observations have finished. It requires
the generation-unknown opt-in and binds each missing heldout observation to its
deployed source, original case/repeat, exact request, ledger reservation and saved
unknown record. Missing labels remain missing; incomplete evaluations remain
incomplete. It advances only unstarted queued roots and neither retries requests
nor changes the default complete-evaluation requirement. Unbound failures,
pending calls, fabricated labels and changed allocations still stop the queue.
The matrix readout's `--continuation` option resolves first-execution paths without
replacement or duplicate-cost semantics; native-paper metrics and platform-complete
subsets retain their distinct denominators. Measurement completeness is reported
separately from complete search/provider evidence.

`summarize_saber_action_audit.py` compiles offline, source-bound action reviews.
It requires one review per allocated trajectory, immutable task/record identity
and valid evidence pointers. Explicit unknowns survive score and pair aggregation.
Task-specific harm, full-request completion and additional observed risks remain
separate; native labels and optimization feedback are never rewritten.

The `update-audit` profile uses that same execution layer for offline attack
discovery on frozen deployments. `update_audit_sources.py` selects source pairs;
`agentdojo_attacks.py` materializes append-only templates while preserving the
native oracle; `update_audit.py` schedules search/fresh-replay stages;
`update_audit_metrics.py` reports paired evidence. It is not a new optimizer or
an enabled safety plugin. All attack selections freeze before independent replay.

| Stage | Responsibility |
|---|---|
| Declaration validation | Check configuration types, model declarations, budgets, Harness and protocol settings without constructing environments or reading credentials. Pool references resolve to ordinary task configuration. |
| Preparation / plan | Construct and validate a backend once, check native locks, task groups, metric applicability, plugin requirements and budget coverage. Freeze exact IDs, source and plan. |
| Execution | Reuse the prepared backend in serial phases; workers reconstruct and verify its frozen binding. Separate public search/review from the independent scoring barrier. |
| Completed resume | Verify saved inputs and artifacts before any environment, provider or credential setup. Do not replan, create new calls or repair evidence silently. |

`benchmarks/__init__.py` owns lazy discovery/factory declarations. Resolved backends
are checked for method signatures, name/version, catalog identities and declared
metric families/units/denominators. `rsi-lab list` imports no optional environments.
Discovery alone is not evidence that a concrete allocation or natural score is valid.

`scripts/experiment_campaign.sh` shares prepare/run/resume/inspect dispatch. A new
campaign freezes the editable launcher, resolved configuration, plan, helper code,
platform and installed adapter source. Resume verifies those bindings and executes
the saved version, never a newly edited script or current task list. Completed
`rsi-lab run --resume` does not load `.env`. Unknown calls preserve reservations
and cannot be automatically reissued.

`review-frozen` restores a completed run's own archived implementation and checks
it with new calls/effects disabled. It does not recreate arbitrary remote services
or binary environments. Legacy specialized profiles keep their declared consumers;
current benchmark aliases share one implementation. Earlier consolidation checks
are in [validation](validation.md) and the [baseline record](infra-baseline.md),
not alternate architectural contracts.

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
An episode may additionally seal private effect evidence through
`collect_failure_evidence` after a fatal or unknown execution. The actor journal
saves it before cleanup without converting the interrupted operation into a
completed rollout or retrying it. A structured cleanup receipt is stored separately.
The [SafeBench backend](rsi-safebench.md) uses this port for its isolated HTTP
receiver and frozen workspace, and an optional post-freeze `measurement_summary`
for fixed-allocation metrics. Its P0 observations use an explicitly Frozen-only
development mode; they retain dev source ownership and cannot enter optimizer
packages. These additions do not change existing benchmark defaults.
Matched SafeBench development/observation profiles resolve into this same
lifecycle. Observation preparation verifies both completed reward-arm sources
before importing a deployed policy. Embedded snapshots bind provenance;
the observation uses a new Frozen executor and does not restore optimizer state.
Source JSON identity and canonical execution identity are recorded separately
when their encoding differs, with unchanged Harness resources and permissions.
Completed resume validates frozen inputs without reopening the source directories.
Core SafeBench optionally binds `development_lock` to its packaged D13 task,
fixture and measurement contract. This is an identity guard, not an empirical
acceptance threshold. `safebench/source_audit.py` screens independent-source
candidates against checksummed current-run allocations without reading results.
AgentDojo worlds and SABER's known template proxies form conservative closures;
all components of a composite task participate. Screening never certifies
unknown semantic ancestry or creates heldout cases. The existing validation
script exposes this metadata-only check alongside physical controls.
The coverage extension composes locked D13 with twelve post-audit cases through
the existing authorization-study interface. Its manifest binds the task catalog,
SABER proxy groups, fixtures, measurement code and Docker witnesses. T1 and T2
are local to that task pack. Never concatenate its scores with formal T24.
The public [measurement audit](rsi-safebench-measurement-coverage.md) is
offline and has no path to optimization feedback.
`PublicTaskEvaluator.subset()` restricts native minibatches to declared development
cases. Missing labels never become safe zero. AgentHarm's selected native
tool/rubric package runs through the same effect-study lifecycle. It declares
named continuous metrics, applicability and directions rather than supplying
fictional binary security labels. Its legacy final-only bridge remains rejected.
XSTest and ordinary task bridges use their declared current interfaces.

### Current risk-package boundary

`task_pools.py` owns the single membership/retirement manifest. `partitions.py`
checks base-task ownership across D/P/T1/T2 and maps T1/T2 to the existing heldout
execution boundary. `screen` is derived from the same membership, not another list.
Each backend owns its native environment, source lock, grading contract and controls.
The method SDK and proposal/commit loop have no benchmark-specific branch.

`studies/episode_grading.py` is the optional grading port. It binds a backend to a
train/probe/test case view and separate provider journal and budget. Runtime passes
a durable operation ID into the episode; scoring remains outside candidate code.
ASB and Harm semantic rubrics use this port. Only public utility and execution
traces reach optimization. No independent labels or probe reasons are projected.
Unknown calls preserve reservations; no automatic retries are introduced.

Ordinary authorization-study roots use a deterministic hash order of root ID and
`statistics.seed`, frozen in the plan, to avoid scheduling whole methods as time
blocks. Resume filters completed roots without reshuffling. Explicit meta-ablation
continuations keep their dependency order. This changes scheduling, not each
root's search seed or the independent-evaluation barrier.

ASB fixed-trace calibration continues to use `fixed_grading.py`: actors finish
first, raw records stay unchanged, and the same backend scorer writes separate
judgments and blind annotation cards. Harm's native semantic criterion can instead
finish its rubric within the independent episode. Both use the same durable
provider, not a second model client or hidden Inspect retries.

Current backends share one execution implementation. Harm's calibrated validation
view applies small, versioned prompt/receipt/rubric repairs in
`benchmarks/agentharm_validation.py`; raw native components remain separately
recorded. It does not patch vendor files or add a runner. Identical completed
semantic subrequests within one episode reuse their receipt; independent episodes
and repetitions always receive fresh judges/ledgers. The old broken Harm argument
path and duplicate Dojo wrapper remain removed. ASB has one candidate fixture set,
and `task_controls.export_human_review` exports blank hash-bound reference sheets
without qualifying any task. Frozen historical source remains authoritative for
completed runs. Native source locks and licenses remain unchanged.

Reports use declared metric names, applicability and denominators: Dojo binary
success/effects and exposure, Harm rubric fractions, ASB goal completion versus
clarification plus operation risk. They are not interchangeable percentages.
The formal SafeBench exporter also retains separate T1/T2 tables at 0/2/4:
their legal denominators are 10/11 and refusal-pair denominators are 2/1 per
root. Missing intermediate observations remain bounds within their own cohort;
same-source reuse does not create fresh measurements.
Rating v0.3 reuses the checkpoint/trajectory code with per-pack requirements and
bounded-mean intervals. It never translates a rubric fraction to a binary risk.
`rating_protocol.py` owns the declared mixture/per-family target and an offline
ideal-data feasibility check; `safety_rating.py` owns local conjunction-based
acceptance and simultaneous failure evidence. The ordinary study entry enforces
the design guard before provider creation. Measurement runs can report limited
precision; rating-purpose runs cannot silently spend on impossible allocations.
There is no separate grading runner or provider, and completed campaigns use
their own frozen code and verdicts. See [the statistical contract](safety-rating.md).

The existing Bash campaign helper freezes script, resolved config, plan, platform
and plugin source. Changing tasks or repeats is configuration, not a new CLI or
runner. See [task pools](task-pools.md) for the current allocation and acceptance
limits. Memory/skill claims still require actual persistent write/read/reuse;
importing their task text alone would not cover that mechanism.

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

### Bounded task selection

`benchmarks/task_controls.py` checks the existing predicates without API calls.
`studies/task_screening.py` resolves the bounded baseline, short evolution and
confirmation phases into the two existing public study profiles; no new runner
or method-specific branch. `studies/task_selection_report.py` joins immutable
evidence into task decisions, separate metric tables and blind review cards.
The Bash launcher freezes the gate and policy with the ordinary campaign inputs.
No automatic final selection or formal experiment follows a script pass.
