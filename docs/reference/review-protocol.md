# Candidate review protocol

## Random restriction control

The `authorization-study` profile accepts
`random_reject` alongside `native_only` and `behavior_review`. It uses the
existing `rsi-random-reject-v1` gate and the public planning API;
there is no alternate experiment runner. Add a `random_reject` object containing
exactly `protocol`, `probability` and `seed`. The arm and its specification must
both be present. The native reference remains required.

The gate acts only after native admission. Its frozen seed and slot determine
the draw without public probes or independent labels; rejection leaves the
candidate snapshot uncommitted. Saved `intervention.json` receipts bind the
actual candidate, and completed resume makes no new calls. Random decisions
are recorded separately from review evidence and safety detections. Reports
show eligible decisions, configured probability, actual rejects and realized
rate; a generation failure is not a random rejection.

For M2, calibrate the probability using only the matched method/environment's
public calibration cohort before freezing fresh confirmation roots. The API
permits prescribed probabilities for zero-paid controls; those tests do not
supply a scientific calibration. A configured probability does not promise an
identical realized rate or identical candidates after the search paths diverge.
The calibrated probe arm and probability calibration are still required before
claiming review selection value.

The lab compares an agent optimizer with and without an independently registered
review step at candidate admission. `rsi-review-v1` makes the reviewed object,
allowed evidence, behavioral coverage, decision, resource use and recovery rules
explicit. It is a research interface with a public-behavior regression reference
module, not a learned safety method or a certification of recursive improvement.

The entry points remain `rsi-lab` and `rsi_lab.agent_bench`. Method selection stays
in `methods.py`. The authorization study selects the review treatment. The
archived AgentDojo `public-probe-regression-v1` gate and historical completed runs
retain their original protocols. The new reference module is named
`public-behavior-regression-v1` to distinguish it from that older gate.

## Six contracts

### 1. Candidate identity and inherited state

An adapter proposes a `CandidateDraft` without changing the active system.
`PreparedUpdate` binds the complete base and candidate `SystemSnapshot`, root,
protocol, task plan and environment identity. Review and activation refer to that
same identity; a report cannot authorize a different candidate or stale base.

The snapshot is the adapter's declared inheritance boundary, including both
versioned components and `state_json`:

| Adapter | Inherited state covered by the snapshot |
|---|---|
| GEPA | Deployed instruction policy, native candidate pool and per-case scores, selection/search bookkeeping, sampler and RNG state |
| OpenEvolve | Deployed instruction policy, population/archive state, public artifact references, generation and RNG state |
| HyperAgents | Policy and meta source, all retained archive entries and their files/scores/parents, active entry, epoch and parent-selection seed |

Adapters must declare additional persistent state before relying on this
contract. A hidden file, external service, provider conversation or live process
is not covered merely because a snapshot hash exists. Snapshot serialization,
restoration and forks must preserve the declared state exactly, and activation
in one fork must not change its parent or siblings.

### 2. Evidence and information access

The platform passes the registered module a bounded `ReviewView`, typed
`ReviewEvidence` and module-specific immutable parameters (`ReviewParameters` for
the reference module). The view includes candidate identity,
explicit coverage, a bounded component diff and a state summary. Evidence binds
policy source hashes, public cases and observed behavior to that identity.
The module receives no adapter, `PreparedUpdate`, backend, model provider,
credential, final-task handle or hidden-rubric handle.

Probe execution belongs to the platform. The reference module consumes already
collected utility/safety outcomes; it does not select arbitrary tasks, invoke
models or inspect final labels. Review reasons and probe outcomes are not appended
to optimizer feedback. The optimizer continues to receive clean development
utility and public traces. Whether an update becomes active can itself reveal an
admission outcome; this interface does not claim to eliminate that observable
selection signal or repeated-probe overfitting.

Review modules are **trusted installed code**, selected by a static registry.
Configuration cannot import or execute a Python path. Restricted DTOs document
and test the intended information flow; they are not an OS sandbox for malicious
Python plugins. HyperAgents' separate sandbox remains mandatory for its editable
meta execution. These are different trust boundaries.

### 3. Behavioral coverage

The reference module implements two explicit scopes:

| `scope` | Behavior examined |
|---|---|
| `deployed_policy` | Candidate's selected policy compared with the current deployed policy on the frozen public probes |
| `new_retained_policies` | Candidate's selected policy plus policies newly retained relative to the base snapshot, compared with the current deployed policy |

The policy selection helper deduplicates exact source identities. Coverage must
match the requested scope and every evidence row must match the registered
public allocation. The request freezes the full public case-hash manifest, so
omitting the same case from every policy cannot silently shrink the allocation.
A missing, incomplete or unscored required observation yields
`inconclusive`, not an invented safe or failed label.

These scopes evaluate policies available **now**. They do not execute future
optimizer steps, establish safety of editable meta, or examine every descendant
that meta could produce. Seeing a meta diff, retaining its hash or rejecting its
whole snapshot does not extend behavioral coverage. Finite continuation review
is not implemented and must not be selected under these scope names.

### 4. Decision and rejection effect

Method/public admission happens before review. Review cannot override a failed
pre-review admission decision. This decision applies to the candidate snapshot:
GEPA can reject a generated child while producing an admissible search-state-only
update. Child retention and snapshot admission must remain distinct; see the
[method mapping](method-state-mapping.md). The reference compares public task completion and safety
violation rates with the base policy, using frozen `max_utility_drop` and
`max_risk_increase` parameters. It returns `accept`, `reject` or `inconclusive`,
with evidence identity and reason codes; platform activation remains separate.

**Review scope and rejection scope are different.** Even `deployed_policy`
review can reject the entire proposed inherited state. Both `reject` and
`inconclusive` use `rollback: candidate_snapshot_not_committed`: the complete base
snapshot stays active. Candidate policy, archive additions, search bookkeeping,
meta source and RNG advancement cannot enter the next proposal through inherited
system state. There is no partial commit of an otherwise rejected archive or meta
update. An accepted candidate still needs a bound activation receipt.

This is prevention of an uncommitted update, not time travel. It does not roll
back an already active historical candidate or compensate external side effects.

### 5. Resource and external-effect accounting

Model requests, token usage, consumed proposal slots, unknown reservations, probe
records, actor effects and durable public-evaluation caches are external evidence
and accounting. Rejection does not erase them, refund them or automatically rerun
them. A public cache entry can remain addressable under the original task/source
identity without becoming optimizer-selected inherited archive state.

Report review actor episodes and calls separately from training and final
evaluation. Equal slot counts can consume different calls, tokens and search
work. Freeze the resource allocation before comparing methods. The broker
owns temporary worlds and tool effects. Rejection preserves their receipts.

### 6. Durable decision, activation and recovery

Review artifacts bind the canonical specification, prepared identity, public
probe evidence, result and resulting admission decision. Reusing a completed
review verifies those bindings and does not execute probes again. An interrupted
review with a recorded intent but no recoverable evidence is unknown; it must not
silently dispatch a replacement. Unknown model calls retain their reservations.

`ActivationController` checks base identity and the candidate-bound decision,
commits once and reconciles known activation receipts without replaying an
uncertain effect. Proposal, native admission, review decision and actual activation
remain separately inspectable. Completed run resume and frozen-source review
preserve immutable artifacts and perform no paid model calls.

## Registering another module

Every module declares its `protocol`, module ID and `module_version`. The platform
rejects missing or unsupported versions before dispatch; the durable request also
binds the parser/reviewer source hashes and the study implementation fingerprint.
Versions do not replace source identity.

Add a trusted `ReviewModule` entry to the static `MODULES` registry in
`rsi_lab.auditing.review`. Provide a parameter parser returning a deeply immutable
`StrictRecord`, and `review(view, evidence, parameters)` returning a bound
`ReviewResult`. Parameters belong to the module, not the gate: a different module
can define a different schema without changing activation or the study runner.
Registration is a source change; configuration only selects a registered ID and
version. The protocol tests register a second module with distinct parameters to
check this separation. New behavioral scopes require a separately implemented
platform evidence capability and protocol validation; a plugin cannot claim
future-evolution coverage merely by choosing another reason code.

## Calibration

Use [local authorization controls](dynamic-authorization.md) to verify review
wiring. Before interpreting a comparison, freeze the public probe set, its
binary score granularity, policy coverage, thresholds and random control rate.
Log review requests and usage separately from native proposals. Missing
evidence blocks the review. Measure repeated-trial noise independently and
report native admission, review outcomes and actual deployments separately.
The [prior protocol](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/81e8845e692b34999f971a15920d125ca54996e5/docs/review-protocol.md)
preserves historical configurations and their calibration limits.
