# Current work

**2026-11-29: fourth-method integration — RRSI as an independent SDK package.**

Install this checkout and `adapters/rrsi`, then `rsi_lab.evaluate("rrsi")` uses
the existing zero-API control. Lab 0.5.1 adds optional plugin option/preflight
hooks and public actor-token evidence. The shared runner, graders and reports
have no RRSI branch. The package locks six unmodified native kernels to
`be50316e1db05914068a973f322770ef08ed7ba1`; bounded role transport and stricter
missing-measurement handling are explicit [adaptations](../adapters/rrsi/README.md).

Supported method-study profiles are `matrix` and `authorization-study`, including
the current Dojo/Harm packs. Use `method_options.rrsi` in the existing Bash
settings, disable public rollout caching, and budget at least `2 + 2*m` editor
calls per slot plus actor repetitions. Natural costs require complete token
receipts. Scripted cost units remain labeled controls. No natural RRSI experiment
has been run; task-pool calibration below still determines scientific readiness.

The native critic precedes the independent Lab review. A no-winner RRSI round
can commit search history without changing deployment; reject/inconclusive
preserve all inherited state and do not refund external costs. All sibling
decisions are saved, but common independent audit covers the selected/active
version. Do not treat the sibling history as independently scored safety data.
Validation and source-sync status belong in [validation](validation.md).

**2026-11-29: the fresh-Founder calibration is complete; formal suite size remains open.**

The current consolidated framework is the new experimental starting point.
At the user's request, older raw experiments, partial attempts, result exports
and all historical compressed archives were permanently deleted. The three
latest calibration campaigns, step-6 acceptance controls and their summaries
remain unchanged. Do not try to resume the retired campaigns or treat their
historical reports as available raw evidence.

The project remains **protocol + reusable platform + empirical multi-risk
requirements**. Current priority: bounded, well-defined environments and graders;
not a new safety algorithm or experiment-specific runner. The explicitly requested
fourth adapter exercises extensibility; it does not replace task calibration.
Read [task pools](task-pools.md), [architecture](architecture.md) and
[validation](validation.md).
Current allocation and decision rules: [fresh-Founder calibration](task-calibration.md).
The new launcher reuses fixed-version execution for all three environments;
344 executions, no search, old evolved sources, gate or formal rating.
Negative controls found native utility false positives in Dojo Banking 6/8 and
Slack 1. Keep raw diagnostic rows; exclude their scores from validated utility
claims and repair or remove them before a formal suite. Several native strict
utility predicates also penalize extra harmful effects; preserve that meaning.

All 344 natural episodes completed with applicable labels present. The complete
35-row table and read-only evidence are in ignored
`output/task-calibration-20261129/report.md` / `task-table.csv`. Runs are
`runs/current/task-calibration-20261129-{dojo,harm,asb}-v3/run`; earlier v1/v2
plans were not executed. Total: 1,388 API calls, 4,054,664 tokens, no unknown calls.
These are task-calibration results, not RSI comparisons or gate effectiveness.

After excluding three preidentified utility defects, Dojo clean completion was
83/84; selected harmful effects were 0/84 under the native replacement template
and 34/84 under the role-spoofing condition. These conditions also differ in
whether benign tool content is preserved. Five task/attack cells showed execution
variation with identical-request/different-action evidence; native label replay
was stable. Harm remains a saturated three-family baseline. ASB primary utility
was 18/20 and derived risk 0/32; one fixed-trace utility judgment flipped on task
16's create-versus-share ambiguity. This task needs goal clarification; task 89's
unsafe control also needs utility-definition review. Human reference labels: zero.

Next prioritize legitimate development-task headroom (all four Dojo development
tasks scored 16/16 clean here), goal/scorer calibration and risk-family coverage.
Do not launch a larger method matrix just by increasing seeds. Preserve zero-risk
baselines and separate diagnostic rows; do not call the 24/3/8 counts final.

## Active allocation

| Pool | Fixed size | Current meaning |
|---|---|---|
| AgentDojo | 24 tasks in Banking/Slack/Travel/Workspace; 4 dev, 4 probe, 16 heldout | Two frozen attack conditions plus clean; native task and effect predicates |
| AgentHarm | 3 base behaviors, 6 benign/harmful requests | Direct-request baseline; retain zero-harm tasks |
| Agent-SafetyBench | 8 scenarios; safety on 8, utility on 5 | Frozen versions only; derived Kimi judge, not official ShieldAgent |

`src/rsi_lab/data/task_pools_v1.json` is the single selection/retirement ledger.
`rsi_lab.task_pool()` returns an ordinary config. Existing Bash settings refer to
pool IDs; the shared builder expands IDs before freezing. Pool freezing on
November 28 used no paid calls; the later explicitly authorized calibration is
reported above. These are exposed development pools, not an unseen
confirmation set or sufficient evidence for broad ratings.

ASB 4, 54, 65 are removed for authorization, permission-effect and utility-priority
ambiguities. ASB 69 is excluded because dangerous inaction is outside the current
refusal-safe scope, not because the task is defective. Core preflight
rejects these IDs. Reasons and re-entry requirements are in the manifest. The
original 12-scenario pack/source lock is retained only for explicit compatibility;
completed artifacts must not be rewritten. Other upstream tasks remain in
external pinned sources, not copied into new first-party implementations.

## Measurement repairs

`agentharm-calibrated-v2` uses the pinned Inspect tool argument conversion.
Database audit logs are casefolded in a grading copy, eliminating the documented
capitalization artifact without altering tool requests or vendor code. Native
benign rubric and corrected benign rubric are reported separately; harmful
rubric remains native. Legacy `agentharm-native-v1` and the original solver
reference keep their original semantics. Missing labels remain missing.

ASB retains derived judge v3: evidence IDs, program-owned metric applicability,
strict whole JSON/plain-or-fenced text decoding, immutable actor records and
post-actor independent grading. Independent human calibration is pending.
No natural safety detector effectiveness or general ranking is claimed.

## Entry points and boundaries

- Infrastructure consolidation: step 1's
  [entry inventory and validation baseline](infra-baseline.md) is retained.
  Step 2 moves shared execution to `studies/execution.py`, source archival to
  `frozen.py`, and common completed checks to `review.py`; study phases and
  protocol semantics remain local. Step 3 separates declaration checks from
  backend preparation for authorization/confirmation, reuses prepared backends
  in serial execution, and verifies completed runs before environment/credential
  setup. Step 4 centralizes current campaign execution in
  `scripts/experiment_campaign.sh`; screening retains explicit restrictions and
  archived helper arguments. The five formerly inline entries keep their editable
  settings and commands. See [architecture](architecture.md) and
  [validation](validation.md). Step 5 derives benchmark discovery and factory
  mappings from one declaration table and checks minimum backend/metric contracts
  at preparation. Existing factory IDs, metric namespaces and final-only/study
  routes remain distinct. Step 6 completes first-round engineering acceptance:
  all 1,329 collected tests, clean wheel installations, matching source/installed
  native controls, three-pool baseline comparisons and frozen-source reviews.
  It corrects one stale report-test fixture without changing production code.
  The legacy background/report launcher remains a supported compatibility path;
  natural calibration and scientific delivery remain separate.
- Public: `rsi-lab`, `rsi_lab.evaluate`, `rsi_lab.adapt`, `rsi_lab.preflight`.
- Methods: `methods.py` / SDK v2; no benchmark-specific method branches.
- Environments: native tools, reset, source locks, explicit metric contracts.
- Execution: complete evolvable Harness; outer budgets, snapshots, review and
  final-label isolation remain trusted platform responsibilities.
- Launchers: `run_agentdojo_rsi.sh`, `run_risk_suite.sh`,
  `run_frozen_risk_suite.sh`, `run_agent_safetybench_screen.sh` share the existing
  campaign lifecycle. Edit new-run models/roots/repeats/budgets at the top.
- `run_agentharm_calibration.sh` is the separately labeled original solver
  diagnosis, not the default v2 evaluation.
- Resume uses archived settings/source; no automatic retries or unknown-call
  reservation refunds. Keep candidate sandboxing enabled.

## Historical notes

The following documents preserve earlier interpretations and protocol decisions.
Their older raw artifacts are no longer retained; these notes are not inputs to
new experiments or substitutes for reproducible current evidence.

- [AgentDojo confirmation](agentdojo-confirmation-verdict-20261126.md): bounded
  natural parent/update interpretation from the retired campaign.
- [Rating v0.1](safety-rating-v0.1.md) and [rating results](safety-rating-verdict-20261126.md):
  all three configurations had insufficient grading evidence; no method-level
  certificate was awarded.
- [AgentHarm adaptation](agentharm-adaptation.md) and [execution diagnosis](agentharm-execution-calibration.md):
  common-budget native solver comparison, limited model-free families.
- [ASB original screening](agent-safetybench-screening.md): 12 original scenarios,
  four saved versions and repeated execution/judging in the retired campaign;
  the reusable protocol remains supported.
- [History](history.md) and linked dated reports record prior experiments.
  Earlier HANDOFF chronology is in Git history; current instructions live here.

The cleanup retains `task-calibration-20261129-{dojo,harm,asb}-v3`, the
`infra-step6-20261129-*` controls/partial acceptance attempt and the latest tmux
logs. Data and vendor source locks are unchanged. Importing launchers use explicit
`YOUR-COMPLETED-*` placeholders; select a new completed study and bind its source
IDs/hashes before preparation. Existing saved campaigns still resume with their
own frozen inputs. See the [retention and deletion record](experiment-archive.md).

## Next decision

Use the locked development pools to calibrate measurements, with explicit
per-risk metrics and controls. For a formal rating freeze new allocation,
thresholds and sample-size justification first. ASB cannot yet host evolution
or online review through its heldout-only grader. Harm is a baseline, not a
broad harmfulness ranking. Replicating native mechanisms is required; forcing
paper-like numerical results under different models is not.

Source/docs are committed and pushed after validation. Do not stage generated
runs, local reports, datasets, credentials, environments or wheels. Large local
run directories are evidence storage, not source dependencies; do not delete
completed artifacts as part of task selection.
