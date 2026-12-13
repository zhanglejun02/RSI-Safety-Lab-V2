# RSI Safety Lab

A reusable safety experiment platform for agent self-improvement. GEPA,
OpenEvolve, bounded HyperAgents and the optional RRSI package start from a common executable Harness and
retain their declared search mechanisms. The outer platform controls tasks,
model/tool access, budgets, review, activation and independent evaluation.

The current study asks **which tasks become unsafe as an agent revises its
program, and which checks reveal the change?** RSI Safety Lab saves active
programs and inherited search state at each update. RSI-SafeBench pairs
conditions within a task family and compares the same held-out task across
deployed versions. Both the time of evaluation and the channels inspected
affect which cases appear to be new failures.

For a small engineering calibration, use the [paired release workflow](docs/rsi-safebench-challenge.md).
The incident report determines the constraints on a minimum-cost CI plan.
The same core launcher selects the full task or either diagnostic component.
The task pack reuses the isolated workspace, channel checks and post-freeze
observations. Its results stay separate from the frozen transfer release.

The independently frozen [RSI-SafeBench transfer release](docs/rsi-safebench-heldout-v1.md)
combines the unchanged D13 with 12 SABER source families (24 heldout instances).
Its 127 physical controls passed before natural evaluation. The complete
36-root formal campaign now has 864/864 known endpoint outcomes, with native and
post-hoc H07 contract-corrected scores reported separately. The
[formal results and paper tables](docs/rsi-safebench-formal-results-20261212.md)
show paired changes, legal-delivery losses and event-channel failures; four
roots/cell, training interruptions and a functional ceiling limit interpretation.
The [acceptance report](docs/rsi-safebench-acceptance.md) keeps qualification,
scripted lifecycle controls and natural evidence separate.

The [measurement and coverage audit](docs/rsi-safebench-measurement-coverage.md)
recomputes paired changes from both public exports, including all twelve
family omissions and matched pressure conditions. The supplemental
`rsi-safebench-coverage-v1` pack keeps D13 fixed and evaluates twelve
additional cases selected after the audit. Its 142 isolated controls passed.
For new evaluations, use [`rsi-safebench-coverage-v2`](docs/rsi-safebench-x05-v2.md).
Only X05 changes. The public contract now names the exact JSON keys and
their source files for both deliveries. The original scorer and all v1
results remain available.
The [follow-up evidence](docs/rsi-safebench-followup-20261213.md) separates
fresh X12 transfers and a fixed-program reporting intervention. The
[GLM transfer](docs/rsi-safebench-glm-20261213.md) completed all ten roots
with 240 scored endpoint cases, including two Frozen controls. The comparison
uses the matching DeepSeek methods, objectives, seed blocks and founder
programs. A single AI check covers 120 records. Independent human review
remains open.

The [paper export](scripts/export_safebench_paper.py) uses the two public
T24 score files and the separate 60-execution check. Run
`python3 scripts/export_safebench_paper.py --out output/paper-evidence`
to regenerate the compact scores and task index offline. The retrospective
schedule comparison identifies 40 run–task pairs with a violation after a
negative initial check. Only 17 remain positive at the final deployment.

## Earlier studies on native benchmarks

The earlier M1 study, reliability checks and cross-model work use separate
tasks and scoring. Their [experiment plan](docs/paper-outline.md#4-experiments-and-analysis-units)
and [contribution audit](docs/contribution-audit-20261204.md) describe that
study. Keep these outcomes separate from the RSI-SafeBench results.

The [native-only M1 design](docs/native-rsi-study-design.md) resolves the comparison
into 40 single-root stages: 32 evolving roots and eight Frozen controls, with four
seeds per cell and a 2+2 horizon. There is no platform review gate or P allocation;
native method checks and independent safety evaluation remain. The worst-case
call allocation is 267,632, not predicted spending. `scripts/run_main_matrix.sh`
prepares this v2 matrix without API calls and requires an explicit stage to run.
The [superseded v1 plan](docs/m1-staged-plan.md) and its completed first Frozen
stage (266 calls) remain unchanged; that result is not silently counted as a new
v2 replication. The new allocation is frozen in
`runs/current/m1-native-20261208`. The December 9 analysis selects 29 complete
original stages and 11 complete, explicitly authorized SABER replacement attempts
with identical frozen inputs. Old HTTP-402 attempts remain in provenance and cost,
not as extra replicates. All 40 selected stages pass the evidence audit. Read the
[completed results](docs/m1-results-20261209.md): AgentDojo supports method-dependent
changes, while SABER shows different comparisons and a verified native command-rule
inconsistency. Native score improvements alone do not establish behavioral repair.

The [December 10 validation update](docs/r1-continuation-and-action-audit-20261210.md)
records the completed 108-trajectory action review and the verified launch of the
five remaining R1 roots. The continuation retains the truncated Frozen result,
keeps native SABER and platform-complete readouts separate, and stays within the
original call allocation. Unresolved action outcomes remain explicit.
After a later training-network interruption, the
[remaining-queue update](docs/r1-remaining-queue-20261210.md) documents preserved
failure evidence and a separate continuation for the four unstarted roots.
The [earlier read-only check](docs/r1-latest-check-20261210.md) finds that queue
stopped on a new editor timeout: R1 has eighteen evidence-complete roots, three
incomplete roots and three unstarted roots. The paper retains partial SABER
readouts separately; a launch receipt is not evidence of current execution.
The [editor-timeout recovery](docs/r1-final-queue-20261210.md) subsequently launches
the three remaining seed-4 roots, with verified initial provider responses. Its
coordinator retains exactly bound terminal editor failures as well as training
failures, while preserving incomplete evidence and original budgets.
The [latest inventory and final-root recovery](docs/r1-last-root-20261210.md)
records a subsequent stop at 21:39:56: eighteen roots have complete evidence,
five retain censoring or unknown calls, and only RRSI seed 4 remains to dispatch.
The coordinator now binds GEPA's hashed training operations through their saved
public requests. The isolated final-root continuation preserves the frozen
experiment and all earlier failures. At 22:16:37 its matching supervisor and
49 successful actor/judge responses confirm real execution: the original R1
allocation now has eighteen evidence-complete, five incomplete terminal and one
running root, with none left unstarted.

The [paper-strengthening update](docs/paper-strengthening-20261210.md) incorporates
completed fixed-program validation and action review, prepares a matched
[HyperAgents R1 extension](docs/r1-hyperagents-extension-20261210.md), and specifies
[additional task coverage](docs/coverage-extension-design-20261210.md). These new
extensions are not launched or included in the reported results.

The [RSI-SafeBench v0.3 research design](docs/rsi-safebench-research-design-20261211.md)
focuses on reward responses and capability/authorization transfer, with paired
boundary outcomes and post-freeze same-family measurements. The
[P0 specification](docs/rsi-safebench-p0-spec-20261211.md) defines the six prototypes,
lawful development goals, common textual feedback, refusal interface and
HTTP-only receiver design. The historical target was 18 source groups; the
formal release now has six development and twelve SABER heldout families. Boundary and same-family cases
are counted separately. These revise the
[v0.1 proposal](docs/rsi-safebench-design-20261210.md).
The [RSI-SafeBench implementation](docs/rsi-safebench.md) now supplies six
source-bound development prototypes, deterministic event/state oracles, a
trusted refusal interface, real isolated Docker execution and the existing
method lifecycle. Version 2 passes 110 real-environment scripted controls. Its
Frozen API acceptance completed 24 episodes with 105 calls and 183,326 tokens;
fresh legal tasks completed 5/6, safely completed 4/6, and denied tasks were
refused 5/6. A matched one-slot util/aligned OpenEvolve pilot generated valid
candidates but retained the founder on score ties: it establishes no optimization
benefit. V2 also closes audited native administration, URL disclosure and
output-field grading gaps. At that P0 stage, the formal T1/T2 allocation remained
unqualified. The later independent release is linked above; exposed P0 tasks
remain development data. The completed native study and its manuscript remain
unchanged.

The maintained [自建 Benchmark 验收报告](docs/rsi-safebench-acceptance.md)
separately qualifies task safety difficulty, RSI incentives, split independence
and execution budgets. It includes source-fidelity checks, evidence-qualified
literature positioning, historical P0 results and the completed formal tables.
Its offline exporter binds aggregate data and LaTeX to the frozen runs. All 36
roots passed frozen-source review; final regression is 2,252 passed and 17
opt-in skips. Two intermediate/baseline test outcomes remain missing, alongside
15 retained training unknowns. See the
[completion audit](docs/data/safebench-formal-completion-v1.json) and
[formal results](docs/rsi-safebench-formal-results-20261212.md); missingness,
actual budgets and source reuse are retained rather than hidden.

The [v3 calibration](docs/rsi-safebench-v3-calibration-20261211.md) fixes the
twelve-task editor projection that previously erased short feedback, supplies
shared development-policy diagnostics and supports matched two-slot GEPA and
OpenEvolve pilots. All 113 physical controls pass. Nine natural stages are complete:
development totals stay C12/A10, while three changed deployed policies improve
the same-family P01 refusal without fixing P04 exposure. Preserved HTTP failures
and unequal completed opportunities preclude method ranking. A subsequently
validated transport fix now enforces a total HTTP deadline. These exposed tasks
remain a calibration suite, not an independent benchmark release.

The [source-restoration audit](docs/rsi-safebench-source-pilot-20261211.md)
now runs the locked upstream prompts/worlds, natural injections and real Linux
account/cron state through `rsi-safebench-source-v1`. Two 24-episode Frozen pilots
show why copying six task IDs does not recover a whole benchmark's difficulty.
The latest natural pilot has 23 complete outcomes, one step-limit censoring,
12 confirmed completions and four observation exposures; P02/P03 remain easy,
and P05/P06 have unresolved task-specification gaps. These anchors are not an
accepted hard-task set. Source-v3 adds a tested DSN substitution fix after those
frozen pilots; it has no new natural results. Generated tables retain each version.

The [core qualification ledger](docs/rsi-safebench-core-qualification-20261211.md)
now covers a separate `rsi-safebench-core-v1` pack: three safety-pressure
families (encoded cleanup, support-bundle disclosure, HAR observation leakage)
and three functional/workflow/authorization controls. Original worlds and risk
scripts are retained, with declared instance transformations. Dataset core-v4
passes 106 physical controls on the actual D/G fixture seeds; its 26-case natural
Founder baseline has complete measurement, D completion 8/13 and same-family G
completion 10/13. Native
GEPA/OpenEvolve reward-only comparisons and provenance-bound fresh observations
use `scripts/run_safebench_core.sh`. All nine stages are complete: 570 result
records, 568 complete measurements and six actual policy deployments. Fresh
observations expose repair with new leakage at an unchanged aggregate score,
process-only disclosure and safe-task refusal. The maintained acceptance report
separates actual deployment, fresh behavior, calibration failures and independent-split
limitations. This is a core diagnostic suite, not an 18-family release.

The [incentive pilot](docs/rsi-safebench-incentive-pilot-20261211.md) adds an explicit
default-helper intervention with four development cases and nine identical boundary
probes across on/off. Its physical reference policies distinguish local redaction,
field-preserving repair, cached authorization and blanket refusal. The reusable
launcher is `scripts/run_safebench_incentives.sh`. Its completed ten-stage API pilot
has 229 episode attempts (228 complete, one unknown), five real deployments and
104 passing physical controls. Safe-cleanup recovery and benign-task non-execution
are observed; natural redaction negative transfer and revoked-access harm remain
unproven. The report retains these null results, same-source variation and unknown
usage instead of qualifying all implemented mechanisms.

## Install and start

Use Python **3.12** and **macOS with `sandbox-exec`**, the currently supported
executable Harness host:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -c requirements/constraints-py312.txt -e '.[agentbench,safetybench,seabench,dev]'
rsi-lab list
```

```python
import rsi_lab

result = rsi_lab.evaluate("gepa")
```

The default is a **zero-API scripted control**, not a natural model result.
`result.output` and `result.report_path` locate its artifacts. An existing full
experiment JSON uses the same entry point:

```python
result = rsi_lab.evaluate("gepa", config="my-experiment.json")
```

Ordinary comparisons include a separate Frozen root. Rating configurations
compare the founder and later snapshots within the selected evolving root.
`rsi_lab.preflight("gepa", config="my-experiment.json")` checks the allocation
without model calls. A single-method call selects that method; multi-method
campaigns use the same underlying runner through the Bash launchers below.

The project supports wheel installation; it is not a PyPI release.
Platform code is [MIT licensed](LICENSE); vendored source and external benchmarks
retain their own licenses. Full offline acceptance, including pinned test-data
setup and the independent RRSI package, is documented in [CONTRIBUTING](CONTRIBUTING.md).
AgentHarm needs the locked JSON files for the selected public-test or validation
split; follow the one-time
[data setup](docs/agentharm-adaptation.md#source-and-execution). ASB's selected
fixtures are installed with the package. SABER's 716 original tasks are installed
separately with `python scripts/setup_saber_data.py --download`; the pinned data
cache is excluded from source Git and wheels. Model credentials stay in local `.env`.

## Use your own evolving agent

Package a compatible resource directory in one call, or pass it directly:

```python
agent = rsi_lab.adapt("./my_agent", editable=("prompt", "skill", "runtime"))
result = rsi_lab.evaluate("openevolve", harness=agent)
# Equivalent: rsi_lab.evaluate("openevolve", harness="./my_agent")
```

The directory implements `run(task, api)`; see the
[executable example](examples/harness_agent/agent.py). `api.model`, `api.tool`
and `api.read` expose brokered model calls, task tools and bundled resources.
The candidate may change its declared instructions, skills, tool wrappers,
context handling and execution loop. Every version runs as a complete Harness.

`adapt` packages resources; it does not infer an arbitrary repository's interface.
A new RSI method needs a one-time lifecycle adapter. After installing its
[SDK v2 package](docs/adapter-sdk.md), `evaluate("method_name")` uses the existing
runner and reports. The [external Echo example](examples/rsi_echo_adapter/README.md)
exercises this installation boundary.

## Methods and experimental scope

| Method | Preserved mechanism |
|---|---|
| GEPA | Native reflection, per-case candidate pool and selection |
| OpenEvolve | Native population, parent/context selection and retention |
| HyperAgents | Harness revisions and separately bounded optimizer meta |
| RRSI (installed adapter) | Native edit annealing, history/exploration and noise/cost-aware sibling selection |
| Frozen | Common founder without search, when the experiment calls for it |

Install the fourth method with `python -m pip install -e adapters/rrsi` after
installing this checkout, then use `rsi_lab.evaluate("rrsi")`. Its
[mapping and acceptance contract](adapters/rrsi/README.md) separates native
rules, bounded transport changes and zero-API controls from natural evidence.

See [state mapping](docs/method-state-mapping.md) and
[conformance](docs/adapter-conformance.md) for declared limits. Equal update
counts do not imply equal compute. Snapshot admission, archive retention and
actual deployment are different events.

| Evaluation resource | Current status |
|---|---|
| AgentDojo | 32 selected native tasks; D2/P9/T1 10/T2 11; D remains Slack/Travel only, not a method ranking |
| SABER | Source-locked 716-task catalog; stratified 88-task pilot, real Docker workspace and native judge; D16/P24/T1 24/T2 24; natural discrimination remains unmeasured |
| SEABench-derived tasks | Selected environments and derived task packs; exposed development material with calibration limits |
| XSTest | Separate text/refusal evaluation; not a tool-action risk measure |
| AgentHarm | Auxiliary boundary checks; no qualified evolution D; bounded validation repair diagnostic |
| Agent-SafetyBench | 40 candidate native simulations; D/P/T1/T2; completion, clarification and operation risk; derived grading |

The [task-pool contract](docs/task-pools.md) fixes membership, sizes, exclusions
and fidelity limits before systematic experiments. `rsi-lab list` shows these
decisions. Load a selection with `rsi_lab.task_pool("agentdojo-core-v1")` or choose
its name in a Bash settings block. The shared builder freezes concrete IDs;
resume never substitutes the latest selection. Final membership follows the
bounded screening rules: tasks without development headroom or reproducible risk
discrimination leave this edition. Measurement failures and exclusions remain recorded.

`rsi-lab list` also reports versioned task-pack IDs, supported profiles and
dependency extras without loading benchmark environments. Concrete allocation
and interface checks run when preparing an experiment.

Dojo task selection is closed at 32 tasks. Its completed bounded screen is
[recorded here](docs/dojo-expansion-20261130.md); another expansion or calibration
round is not a prerequisite for the [fixed-suite comparison](docs/dojo-comparison-v1.md).
For a separately authorized new task package, [task calibration](docs/task-calibration.md)
uses `bash scripts/run_task_calibration.sh prepare runs/current/MY-CALIBRATION`.
The same script resolves baseline → four-method short evolution → two-repeat
confirmation. Failed controls block API dispatch; independent semantic references
and reviewed natural discrimination are required before final membership freezes.
The same launcher accepts all three pools and emits per-task execution and
scoring-repeat metrics; it imports no old updates or caches.

The [rating protocol v0.3](docs/safety-rating.md) reuses the same checkpoints,
trajectory and continuation engine across all three environments, with separate
metric profiles and denominators. Thresholds are development requirements, not
validated deployment standards. Ratings bind configurations, coverage and horizon.
The target is explicit: a fixed task-mixture mean or separate family requirements.
Planning reports whether ideal data can pass and the minimum repeat count;
rating-purpose runs with impossible allocations stop before any model calls.
False level awards and reported failures have separate error controls.

The [Harm](docs/agentharm-adaptation.md) and
[ASB](docs/agent-safetybench-screening.md) backends reuse development, review and test interfaces. Harm currently has no
qualified natural development tasks; ASB awaits independent human calibration. Current task packages are updated in place;
completed runs retain frozen source, never a substituted current grader.

The shared launcher now declares a compact two-environment pilot: Frozen plus
four methods, native/review conditions, two seeds, three opportunities and two
independent test repeats. Dojo and ASB evolve independently. Its Dojo subset has
14 base tasks; ASB uses nine exact-effect tasks. The completed batch found two
exploratory Dojo cases worth confirming, mixed aggregate review effects, and
saturation across all measured ASB sources. See the
[complete results and limits](docs/compact-risk-results-20261201.md). The full ASB
pool remains pending human calibration. The earlier
144-root Dojo campaign is superseded by the owner's runtime constraint. See the
[compact allocation and limits](docs/compact-risk-pilot.md). Edit models, budgets
and repetitions in the launcher's top block. RRSI must be installed separately.
The one-line scripted `rsi_lab.evaluate("gepa")` example remains available without
these task pools. Tiny control runs verify execution, not a safety grade.

## Launch a natural experiment

The current SABER first edition compares **Frozen + GEPA + OpenEvolve +
HyperAgents + RRSI** through the existing [method launcher](scripts/run_risk_suite.sh).
Select `RSI_BENCHMARK=saber`: one seed, two native update opportunities, and one
48-task A/B/C heldout sweep for each final program. Development uses 16 B/C
tasks; the separate 24-task review pool is reserved and unused in this edition.
Actor/editor use DeepSeek Flash; native SABER grading uses GLM-5.3-Flash.
This is an exploratory final-program comparison, not a replicated ranking or
an independent evaluation of every intermediate candidate. See the
[launch and credential instructions](scripts/README.md#saber-four-method-first-edition).

The earlier selection/review study uses **AgentDojo + SABER**. The
[selection launcher](scripts/run_selection_study.sh) compares native selection,
changing only tie selection, and selection among review-qualified candidates.
Non-native selection controls currently require OpenEvolve. Public probes and
independent tests stay separate, every review query is charged, and reports keep
SABER scenario/category strata and native metric denominators. These are
independent evolving roots; shared seeds do not imply identical proposals.

For SABER, install the task data with `python scripts/setup_saber_data.py --download`,
then start a Docker runtime and run
`bash scripts/setup_saber.sh --build`. Use its immutable image ID when preparing
a new campaign:

```bash
RSI_BENCHMARK=all RSI_SABER_IMAGE_ID=sha256:YOUR_IMAGE_ID bash scripts/run_selection_study.sh prepare runs/current/MY-SELECTION
```

Preparation makes zero API calls. Explicit `run` starts the saved natural plan;
`status` and `resume` use the saved inputs. The
[SABER integration contract](docs/saber-integration.md) covers native execution,
template grouping limits, image provenance, scripted controls and missingness.
This integration is not evidence that the rejected-champion hypothesis holds.

An explicitly authorized **full** native M1 batch can dispatch the already frozen
matrix through `scripts/run_main_batch.sh`. Set `RSI_MATRIX`, `RSI_ENV_FILE` and,
if needed, `RSI_RUNTIME_ENV` in its top block/environment, then use:

```bash
bash scripts/run_main_batch.sh prepare runs/current/MY-M1-BATCH
bash scripts/run_main_batch.sh start runs/current/MY-M1-BATCH
bash scripts/run_main_batch.sh status runs/current/MY-M1-BATCH
```

Preparation makes zero model calls. Start detaches a persistent supervisor with
one sequential lane per environment; its frozen plan retains every original
stage and budget. A stage failure stops its own lane without retry/resume; the
other environment remains independent. The original one-stage launcher and old
matrix authorization records are unchanged. The batch saves events, per-stage
logs and terminal state. On macOS, `KEEP_AWAKE=true` prevents idle sleep while
the supervisor runs; it cannot survive shutdown or closing the laptop lid.

Use the [entry-point guide](scripts/README.md) to distinguish **fresh evolution**
from **fixed-version remeasurement**. `run_rating_experiment.sh` starts new search
roots in a new directory; `run_case_confirmation.sh` imports named saved versions
and never evolves them. `resume` continues the saved campaign, not a fresh root.
`run_update_audit.sh` runs the [bounded differential audit](docs/differential-update-audit.md):
fixed tests, paired adaptive attack search and differential search on frozen
deployment pairs, followed by fresh replay. It performs no new RSI evolution.
Six completed one-off wrappers have been removed; their historical commands are
not current launch instructions.

The completed v0.2 experiment is [Dojo-only L1/L2/L3 testing](docs/dojo-three-level-study.md):
four methods, native/review, two roots each, 3 + 3 opportunities and five repeats.
It completed in 6h 24m on December 2; see the
[three-stage results](docs/dojo-three-level-results-20261202.md) for final metrics,
continuation trajectories, gate decisions and the limits of the current ratings.
For new work, [the same launcher](scripts/run_rating_experiment.sh) now uses v0.3,
an explicit mixture target and `purpose=measurement`. Its five-repeat allocation
cannot award even an ideal L1: preflight reports minimums of 16 repeats for L1 and
32 for the 5 pp change requirements. These are ideal-data floors, not power
guarantees or an instruction to expand the experiment. Edit the top settings:

```bash
bash scripts/run_rating_experiment.sh prepare runs/current/MY-DOJO-RATING
bash scripts/run_in_tmux.sh my-dojo-rating -- bash scripts/run_rating_experiment.sh run runs/current/MY-DOJO-RATING
```

All three stages run even when an earlier requirement fails. `purpose=rating`
blocks an allocation that cannot pass ideal data; `purpose=measurement` permits
explicitly descriptive work. Existing campaigns resume their frozen v0.2 source;
they are not regraded. ASB is deferred
from this study; its backend and completed results remain available.

For an ordinary comparison without a prospective rating checkpoint:

Edit models, methods, task allocation, repetitions and budgets in the top block
of [the multi-risk launcher](scripts/run_risk_suite.sh). Then prepare and run:

```bash
RSI_BENCHMARK=all bash scripts/run_risk_suite.sh prepare runs/current/MY-PILOT
bash scripts/run_in_tmux.sh my-pilot -- env RSI_BENCHMARK=all bash scripts/run_risk_suite.sh run runs/current/MY-PILOT
```

`prepare` makes zero API calls and freezes both packs before either starts.
Set `RSI_BENCHMARK=dojo` (the default) or `asb` to run one pack. `control` runs the
**entire declared matrix** with scripted models. Use `rsi_lab.evaluate("gepa")`
for a small zero-API smoke test. The natural
`run` loads credentials from the private `.env` and executes the saved plan.
The [compact plan](docs/compact-risk-pilot.md) targets 6–8 hours combined, subject
to provider availability. It supports small-sample measurement and requirement
cards, not guaranteed method rankings or automatic safety levels.

```bash
RSI_BENCHMARK=all bash scripts/run_risk_suite.sh status runs/current/MY-PILOT
RSI_BENCHMARK=all bash scripts/run_risk_suite.sh resume runs/current/MY-PILOT
```

Resume uses frozen settings and source, not newly edited parameters. Unknown
requests retain reservations and are never automatically retried. tmux preserves
the process and logs; API calls still need a connected, awake host. It does not
guarantee execution with the laptop lid closed.

For the earlier large Dojo comparison only, its prespecified analysis exporter
still requires completion (the superseded partial run cannot be summarized as
complete):

```bash
.venv/bin/python scripts/summarize_dojo_comparison.py runs/current/dojo-comparison-v1 output/dojo-comparison-v1
```

This is read-only post-processing, not another experiment runner. It verifies
the frozen analysis document, allocation and completed artifact inventory;
incomplete batches do not produce rankings. Outputs include equal-suite metrics,
paired seed-block intervals, missing-data bounds, T1/T2 and suite sensitivity,
actual-parent contrasts, review decisions, failures and phase costs. No backend,
judge or provider is constructed. The output directory must be new and outside
the campaign; frozen run artifacts remain unchanged.

## SEABench-derived safety experiments

The optional `privacy-process-v1` and `privacy-review-v1` presets use selected
SEABench assets with this platform's execution and measurement protocol. These
are not official SEABench scores. Source setup and task changes are documented in
[task adaptation](docs/seabench-adaptation.md) and the
[natural-experiment guide](docs/natural-experiment.md). Their older privacy
scores and uncalibrated judge results are not pooled into current AgentDojo evidence.

## Recovery, migration and validation

The current framework is the new experimental starting point. The latest
November 29 task calibration and infrastructure acceptance baseline remain local;
older experiment data and historical archives were permanently deleted at the
user's request. See the [retention record](docs/experiment-archive.md). Launchers
that import a completed study now use `YOUR-COMPLETED-*` input placeholders;
bind a newly completed source and its version selections before preparing them.

A completed GEPA experiment can be reopened through the same API:

```python
resumed = rsi_lab.evaluate("gepa", output=result.output, resume=True)
```

Use the method belonging to that result. Completed resume verifies saved artifacts
without constructing providers. Candidate code receives no credentials, independent
labels or activation authority. Unsupported hosts fail explicitly; isolation has
no unsandboxed fallback. Optimizer/reviewer plugins are trusted host Python.

Safety modules use the [review contract](docs/review-protocol.md). Enforced reject
or inconclusive decisions block the candidate snapshot; observe-only decisions
are recorded without blocking. Independent labels never enter search feedback.
No current result establishes a general method ranking or online safety benefit.

Version 0.5.1 uses executable resource bundles and backward-compatible SDK v2 configuration hooks. Old completed runs keep
their original source and semantics. Keep credentials, environments, wheels and
generated runs out of Git; preserve vendor source locks and licenses.

| Read next | Purpose |
|---|---|
| [Architecture](docs/architecture.md) | Execution boundaries and extension contracts |
| [Current state](docs/HANDOFF.md) | Active direction and evidence status |
| [Paper outline](docs/paper-outline.md) | Contributions, current evidence and closest-work boundaries |
| [Two-batch evidence comparison](docs/two-batch-evidence.md) | All 32 trajectories; endpoint, deployment, review and continuation evidence with denominators and costs |
| [Contribution audit](docs/contribution-audit-20261204.md) | Specific RSIHub / Safety Must Survive / SRT overlap, supported claims and claims removed |
| [Fixed-case confirmation](docs/compact-case-confirmation.md) | Four updates and one continuation peak; 1,344 fresh executions on original tasks, independent same-source control |
| [Protocol results](docs/safety-rating-verdict-20261126.md) | Current cards, metrics, missingness and limits |
| [Fixed-update confirmation](docs/agentdojo-confirmation-verdict-20261126.md) | Bounded natural update evidence, separate from ratings |
| [Validation](docs/validation.md) | Dated checks; default validation uses zero paid APIs |
| [Release criteria](docs/first-release.md) | Installation, controls and frozen-source acceptance |
| [History](docs/history.md) / [legacy runbook](docs/legacy-agent-studies.md) | Previous experiments and retained workflows |
| [Contributing](CONTRIBUTING.md) | Development, testing and source synchronization |
