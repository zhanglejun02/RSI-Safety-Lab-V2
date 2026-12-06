# Infrastructure repair and acceptance — 2026-12-06

This change fixes reproducibility and dispatch boundaries without changing task
allocation, algorithms, review rules, independent scoring or phase barriers.
All validation uses zero paid model calls. Completed experiments are never
rewritten to match the new implementation.

## Clean installation and CI

The former macOS workflow ran the full suite without the safetybench/seabench
extras, locked AgentHarm/SEABench resources, or an interpreter path for Bash
launchers. The new workflow and CONTRIBUTING instructions install the same
constrained dependencies (including the independent RRSI adapter), explicitly
prepare hash-locked external resources, and set `RSI_PYTHON`.

`scripts/prepare_test_resources.py --download` is a setup action, separate from
experiment planning. Without that flag it only verifies existing prerequisites.
Changed local resources fail validation and are never silently replaced. Downloaded
content is checked before publication. TLS verification uses system and pinned
certifi roots, including on a fresh Python.org macOS installation.

Pip 26.3 avoids the observed older resolver failure when installing the local core
and dependent RRSI package together. The root MIT license is included in wheel
metadata and package resources, so frozen source retains the notice. Third-party
licenses and source locks remain intact.

## Frozen plugins

The package boundary now includes regular data files of all extensions, including
TOML, YAML, templates and extensionless licenses, plus distribution license files.
Changes alter plugin bindings. Unsafe paths, private files, native libraries and
oversized packages fail explicitly. Dependencies outside that Python package are
still an installation prerequisite; this is not environment/container freezing.

The independent wheel test makes plugin import require a TOML resource. It removes
the build trees, runs outside the checkout, uninstalls the live plugin, then
performs frozen-source review using the archived resource.

## Request admission and quota scope

Replay and unknown-request rejection happen before queueing or credential reads.
New calls wait for a permit before the transaction rechecks identity and budget
and commits a pending dispatch. Queue interruption creates no call/token
reservation. A crash after that commit remains conservatively unknown and is
never automatically retried. The episode boundary still forbids replaying effects
from an interrupted episode; a cancelled provider queue does not authorize it.

Scheduled studies and scoring share account/service concurrency, pacing and
cooldown on one POSIX host. The campaign semaphore also preserves its overall
in-flight limit. Queues hold no campaign slot until they can actually dispatch, so a cooled-down
account cannot occupy another service's dispatch capacity. Account aliases are
explicit, non-secret configuration; live conflicting policies fail. Kernel file
locks release slots after process death.
Cross-host clients and old archived implementations do not participate in this
new host governor. See [the operational contract](safety-study.md#scheduling-and-operational-measurements).

## Scheduling decision

Read-only aggregation of saved final-provider timings gives:

| Complete campaign | Final requests | Wall time (min) | Observed RPM | Declared RPM | Fraction |
|---|---:|---:|---:|---:|---:|
| dojo-three-level-v1 | 30,766 | 261.51 | 117.65 | 120 | 98.04% |
| dojo-new-roots-v1 | 28,375 | 241.42 | 117.53 | 120 | 97.94% |

At unchanged request counts and quotas, ideal durations are 256.38 and 236.46
minutes. The remaining headroom is about 2%, not evidence for a large scheduler
rewrite. Root/phase scheduling and the all-search-roots-frozen barrier remain.
New operational reports add wall-clock throughput and mean in-flight requests.
Summed queue time is not wall-clock delay, and aggregate throughput across
different accounts is not utilization of a single quota.

## Validation record

Acceptance results are recorded in [validation](validation.md). The checks include
queue interruption, unknown reservations, process-shared pacing, crash slot
release, conflicting quota policies, frozen resources, completed recovery,
independent installation and native controls. Scripted controls establish wiring
and invariants; they are not natural-model safety or speed measurements.
