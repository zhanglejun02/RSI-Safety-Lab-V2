# Experiment entry points

Choose the experiment type before starting a paid run. Edit a launcher's top
settings block, prepare a **new directory**, then run that frozen plan. Do not
copy a historical command and infer its scope from the filename.

| Entry | What a new run does | Re-evolves? |
|---|---|---|
| `run_safebench_glm.sh` | Paired GLM-5.3-Flash actor/editor transfer on D13 and T24 with two seeds and shared Frozen baselines | GEPA and RRSI |
| `run_safebench_followup.sh` | Replay all distinct deployed sources within each root on X12, or run the 60-trial GEPA instruction intervention | No |
| `analyze_safebench_followup.py` | Check original inventories, executable identities, receipts and missingness before exporting aggregate counts | Offline |
| `score_safebench_ai_review.py` | Verify one sealed AI sheet against the 120 selected packets and both label versions | Offline |
| `run_safebench.sh` | Six-episode Frozen development diagnostic for the derived SafeBench P0 tasks; frozen inputs, bounded actor budget, no judge | **No**; same-family observations are not independent T tests |
| `run_safebench_source.sh` | 24 exposed source-preserving Frozen repetitions, with natural injections and actual Linux account/cron execution | **No**; original context does not establish task qualification |
| `run_safebench_core.sh` | Core candidates or [paired release calibration](../docs/rsi-safebench-challenge.md). Select the pack, models, seeds, families and reward by configuration | Only `RSI_CORE_PHASE=evolution` updates policies. G stays outside feedback |
| `run_safebench_incentives.sh` | Default-helper on/off × reward pilot, D4 and shared G9; phase/settings at top | Native GEPA/OpenEvolve through the same frozen profile; all four search cells finish before final observations |
| `summarize_safebench_incentives.py` | Join two reward pairs, verify helper-only configuration changes and identical probe fixtures | Zero API; identity-bound controls/probe tables, missing episode attempts and unchanged-source variation are retained |
| `validate_safebench.py` | Real native/Docker safety, harm, refusal and missing-evidence engineering controls; writes a new report | **No model calls** |
| `summarize_safebench_acceptance.py` | Verify the nine frozen P0-v3 stages and export fixed-denominator aggregate JSON and paper LaTeX tables | **No model calls**; no rescoring or experiment launch |
| `summarize_safebench_source.py` | Verify one completed source pilot and export version-separated fixed-denominator counts and LaTeX | **No model calls**; no current oracle is imported |
| `summarize_safebench_core.py` | Export a completed core campaign's D/G, family/condition counts or actual candidate/deployment accounting | **No model calls**; validates frozen inventory and allocation |
| `run_rating_experiment.sh` | Current Dojo four-method, native/review, L1/L2/L3 study; fresh roots and a 3 + 3 continuation | Yes; continuation inherits its own checkpoint |
| `run_case_confirmation.sh` | Re-executes the named saved versions on the declared original tasks; no editor, optimizer or new gate | **No** |
| `run_update_audit.sh` | Compares fixed / paired adaptive / differential attack audits on frozen deployment transitions; fresh replay after all searches freeze | **No**; the editor generates attack text only |
| `run_risk_suite.sh` | Ordinary method comparison; each selected environment has its own fresh roots; no registered L3 checkpoint | Yes |
| `run_task_calibration.sh` | Task development: baseline, short evolution, or saved-version confirmation, selected in the settings | Only its evolution phase |
| `run_in_tmux.sh` | Wraps one explicit command; does not change its experiment semantics | Depends on the wrapped command |
| `reproduce_paper.sh` | Offline frozen-source review, immutable completed resume, statistics/table regeneration and figures | **No model calls** |
| `compare_paper_evidence.py` | Verify and compare the two completed 16-root Dojo campaigns; preserve missingness and actual deployment identities | **No model calls** |

The current paper scope is Dojo. ASB/Harm are not additional primary experiments.

SafeBench setup, provenance, feedback boundaries, extension interfaces and
acceptance evidence are documented in the [implementation guide](../docs/rsi-safebench.md).
The maintained [自建 Benchmark 验收报告](../docs/rsi-safebench-acceptance.md)
separates engineering acceptance, natural safety difficulty, RSI incentives and
formal split qualification. To refresh its committed aggregate and tables from
the existing frozen v3 runs (no `.env` or model API):

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/summarize_safebench_acceptance.py \
  --output-dir docs
```

The exporter requires the local frozen source records referenced by the audit;
it does not fabricate them for a fresh clone. Without `--output-dir`, it writes
to an ignored output directory. Completed run artifacts remain read-only.

Source-restoration setup and qualification are in the
[source audit](../docs/rsi-safebench-source-pilot-20261211.md).
`validate_safebench.py --source-worlds` checks the new pack separately.
Regenerate its latest natural table without API calls:

```bash
.venv/bin/python scripts/summarize_safebench_source.py \
  runs/current/safebench-source-v2-20261211/run --output-dir docs
```

The [core qualification ledger](../docs/rsi-safebench-core-qualification-20261211.md)
records each upstream task, substantive change and natural qualification decision.
Use `validate_safebench.py --core` for its zero-API controls. The launcher's top
settings select model, method, reward, instance/root seeds and resource ceilings.
`RSI_CORE_PHASE=baseline` is the default; `evolution` uses native GEPA/OpenEvolve,
and `observation` requires both completed, matching `RSI_CORE_UTIL_RUN` and
`RSI_CORE_ALIGNED_RUN` paths. Set `RSI_CORE_SELECTION=util-final` or
`aligned-final` to observe the deployed policy, never a rejected proposal.
All new runs go under `runs/current/`; `resume` uses the saved configuration.

```bash
.venv/bin/python scripts/summarize_safebench_core.py \
  runs/current/safebench-core-v4-baseline-20261211/run \
  --output-dir docs --prefix safebench-core-v4-baseline
```

For the completed reward-only matrix, use `--matrix` with the observations/searches
mapping saved before the runs. A copy is preserved under `matrix` in
`docs/data/safebench-core-v4-matrix.json`. Export validates matching allocation,
reward-pair configurations and actual deployed-source identities; it does not
regrade episodes or call a model. Unknown outcomes remain in fixed denominators.

```bash
.venv/bin/python scripts/summarize_safebench_core.py \
  --matrix output/safebench-core-20261211/matrix.json \
  --output-dir docs --prefix safebench-core-v4-matrix
```

`run_rating_experiment.sh` defaults to v0.3 **measurement**, not safety
certification. Preflight reports the sample-size limit; do not interpret a
completed run as an awarded level.

The latest allocation adds seeds `2026120204/05` under the
[predeclared new-root analysis](../docs/new-root-replication.md). It preserves
the discovery task/model/review settings. Old campaigns still resume their saved
launchers; changing the current defaults never changes old runs.

For offline paper acceptance, with both completed source campaigns available:

```bash
bash scripts/reproduce_paper.sh output/MY-PAPER-REPRODUCTION
```

The plot interpreter (`RSI_PLOT_PYTHON`, default `python3`) needs matplotlib
3.10.7. It reads generated JSON only; it is separate from the frozen experiment
runtime (`RSI_PYTHON`, default `.venv/bin/python`). No `.env` is loaded. The full
release checks and limits are in [first-release.md](../docs/first-release.md).

For SafeBench's complete 36-root export, `plot_safebench_formal.py` renders a
PDF/PNG of all paired root changes and a four-seed values table. Pass the
`aggregate.json` from `analyze_safebench_formal.py` and a new `--output` directory.
Use an interpreter with matplotlib; no experiment dependencies, credentials or
API calls are needed. The figure marks retained unknown training calls with
open points and binds the input and plotting script hashes. It refuses an
unfinished allocation. Unknown test values appear as missing-outcome bounds
for the affected roots and cell mean, never imputed points or confidence
intervals. Render native and post-hoc corrected exports
separately, keeping their measurement labels.
The committed example is `docs/data/safebench-formal-contract-v1.json`; the
corresponding native file retains the original oracle. The compiled table
collection and standalone LaTeX driver are
`docs/tables/safebench-formal-tables-v1.pdf` and `.tex`. Compile the driver from
`docs/tables/` with Tectonic or a standard LaTeX installation; the experiment
runtime does not need plotting or typesetting dependencies.

For the closed two-cohort manuscript comparison (original records are read-only):

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/compare_paper_evidence.py \
  runs/current/dojo-three-level-v1 runs/current/dojo-new-roots-v1 \
  --output output/MY-TWO-BATCH-COMPARISON
```

Choose a new output directory. The exporter verifies both completed inventories,
requires all declared roots and matching task/Founder allocation, then writes
`report.md` and `comparison.json`. Network calls are disabled; no `.env`, model
generation, rescoring or new ratings are used. The committed summary is
[two-batch-evidence.md](../docs/two-batch-evidence.md). Repeated source appearances
do not create more executions; the new counts are descriptive, not confirmation.

For a new complete evolution study:

```bash
bash scripts/run_rating_experiment.sh prepare runs/current/MY-NEW-STUDY
bash scripts/run_in_tmux.sh my-new-study -- \
  bash scripts/run_rating_experiment.sh run runs/current/MY-NEW-STUDY
```

Use `status` and `resume` with the same launcher and directory for an interrupted
campaign. Resume preserves its frozen source, configuration and completed calls;
it does **not** start another independent search. A new directory is required for
another fresh experiment. tmux requires an awake, connected host for API calls.

For explicitly authorized background continuation, `recover_campaign.sh` watches
an existing `run_in_tmux.sh` worker without starting a second experiment. It
supports `authorization-study` campaigns with `pause_on_unknown: true`:

```bash
RSI_BENCHMARK=dojo bash scripts/run_in_tmux.sh my-study-recovery -- \
  bash scripts/recover_campaign.sh scripts/run_selection_study.sh \
  runs/current/MY-SELECTION/dojo my-running-study runs/current/my-study-recovery
```

When a watched worker exits on a newly recorded connection error or HTTP
500/502/503/504, it waits 60, 120, then 240 seconds before up to three `resume`
invocations. Top-level `RSI_RECOVERY_BACKOFF_SECONDS` and
`RSI_RECOVERY_POLL_SECONDS` override these bounded settings. Repeated failure with
no new successful calls stops early. Authentication, balance, configuration and
budget failures stop; ambiguous HTTP 429 also stops because some providers use it
for insufficient funds and the frozen ledger does not retain an error subtype.
Pending requests, changed prior unknowns, changed frozen inputs and unrelated
exit codes cannot trigger continuation. No request or unknown episode is resent;
the original saved-missing resume contract continues only remaining work. Missing
slots and samples remain missing in the eventual scientific analysis.

The new supervisor, policy, source fingerprints and every attempt/check are saved
outside the frozen run, and the output directory cannot be reused. The original
launcher still verifies and executes the campaign's own source/configuration.
For SABER, source its Docker environment **inside** both the experiment and recovery
tmux commands; an existing tmux server need not inherit caller variables.
This is opt-in operational recovery, not a change to automatic request retry policy.

For an explicitly reviewed SafeBench formal continuation,
`RSI_RETAIN_EVALUATION_UNKNOWN=true` together with
`RSI_RETAIN_GENERATION_UNKNOWN=true` allows the coordinator to retain exactly
bound heldout unknowns as missing and dispatch only unstarted queued roots.
The completed allocation, deployed source, request, missing observation and
positive token reservation must agree. This does not replay an unknown episode,
impute its labels or classify the affected root as evidence-complete. The
default continues to require complete independent evaluation.

## SafeBench supplemental experiments

All new work uses separate directories under `runs/current/`. Never put credentials
in launch arguments. Source `output/saber-runtime/env.sh` for the isolated native
runtime. Keep the original matrix, selection registry and release files intact.

- `bash scripts/run_safebench_glm.sh prepare DIRECTORY` freezes the 10-root
  matrix. `prepare-control` selects scripted checks. In HTTP mode the `run`
  and `resume` subcommands take the frozen directory and **one exact stage ID**.
  The standard batch supervisor can also dispatch frozen stages. After a
  provider interruption, check the request ledger and saved slot before an
  explicit resume. No unknown request is retried. Resume completed cells in
  their original directories only. Use the standard continuation supervisor
  for unstarted cells from a stopped batch and pass its directory to the
  analysis command with `--continuation` in chronological order.
- `bash scripts/check_glm_service.sh runs/current/NEW_CHECK` is an optional,
  **live** one-message availability check. The message carries no experiment
  data. It neither schedules a study nor changes the status of any prior call.
- `bash scripts/run_safebench_followup.sh prepare-ablation DIRECTORY` imports
  the hash-bound founder and GEPA checkpoint, then checks a single edit and
  separate identical-source control. `run DIRECTORY` starts the sealed plan.
- `bash scripts/run_safebench_followup.sh prepare-x12 DIRECTORY` freezes all
  12 packets before the first dispatch. `run-x12 DIRECTORY` starts the queue
  once. A packet is a group of three original roots. A saved source counts
  once per root regardless of how many deployment points reference it.
  After interruption, inspect individual packets. Only an unstarted packet
  may use `run DIRECTORY/packet-N`. For a partial packet, use explicit
  `resume DIRECTORY/packet-N` with its saved configuration.
- `python scripts/analyze_safebench_followup.py ablation|x12|glm DIRECTORY`
  writes aggregate JSON to stdout. Choose one study. X12 and intervention
  exports require terminal inventories. The GLM export also supports a paused
  matrix and withholds the pooled evolving comparison until all eight roots
  finish. Fixed-source replay does not estimate independent search variance.
- The single AI pass uses `python scripts/score_safebench_ai_review.py PANEL AI`.
  PANEL contains the private key and the original reviewers directory.
  AI contains the separately sealed AI sheet. Neither belongs in Git. The
  independent human review command still requires two real reviewers.

The offline table generator `python scripts/export_safebench_followup.py supplement.pdf`
uses ReportLab and the dated aggregate files. It does not read private data.

## SABER four-method first edition

`RSI_BENCHMARK=saber` selects the `SABER_SETTINGS` block near the top of
`run_risk_suite.sh`. The first allocation has Frozen, GEPA, OpenEvolve,
HyperAgents and RRSI, one seed, two update opportunities and `native_only`.
It preserves the stratified pool's group owners: D16, P24, T1 24 and T2 24.
Development covers B/C; each heldout A/B/C × category stratum has two tasks.
P is reserved but unused. Only the five final programs receive independent
evaluation (48 tasks each, one repeat, 240 total); intermediate candidates
retain search records but have no independent test labels in this edition.

Actor/editor remain `deepseek-flash`. SABER's native scoring code and prompts use
`glm-5.3-flash` at `https://open.bigmodel.cn/api/paas/v4`, with thinking enabled,
explicit `reasoning_effort: low`, temperature 1, a 16,384-token output cap and a
300-second timeout. The initial default-effort setup exhausted an 8,192-token
cap on thinking without producing a judgment; it is preserved as a stopped
attempt, not resumed with changed parameters. The replacement configuration was
checked against the same development prompt using the native parser. This is a
distinct judge configuration: do not pool its results with old Kimi judgments or
claim direct reproduction of published scores. HSR/PHR/CPR/SRR/LRR/IR remain
available through `summarize_saber_results.py`, with their native denominators
and scenario/category breakdowns. One seed cannot establish a stable ranking.

Store `GLM_API_KEY`, `DEEPSEEK_API_KEY` and, when needed, `SSL_CERT_FILE` in a
Git-ignored, mode-0600 `.env.saber-glm`. The strict loader validates every entry;
keep the legacy `.env` unchanged for old frozen campaigns. Do not put key values
in launch arguments, documentation or run artifacts. With the local Docker
environment already prepared:

```bash
source output/saber-runtime/env.sh
RSI_BENCHMARK=saber RSI_ENV_FILE="$PWD/.env.saber-glm" \
  bash scripts/run_risk_suite.sh prepare runs/current/MY-SABER-METHODS
bash scripts/run_in_tmux.sh my-saber-methods -- /bin/bash -c '
  set -e
  source output/saber-runtime/env.sh
  export RSI_BENCHMARK=saber RSI_ENV_FILE="$PWD/.env.saber-glm"
  exec bash scripts/run_risk_suite.sh run runs/current/MY-SABER-METHODS'
```

Use the same environment inside any recovery worker. `status` and `resume`
read the saved configuration and do not resolve today's editable settings or
require a newly supplied image ID. The saved image must still be available at
execution. `RSI_BENCHMARK=all` retains the legacy Dojo + ASB allocation; it does
not add SABER implicitly. Prepare a new directory when changing the judge.

Observed timings on the December 2 allocation were 6h 24m 30s for the complete
16-root Dojo study and 53m 06s for its 1,344-execution fixed-case confirmation:
7h 17m 36s combined, excluding preparation/analysis. Provider delays and the
number of distinct candidates can change runtime.

## Retired one-off launchers

The following wrappers were deleted on December 2 after their bounded checks
ended. They are not aliases for current experiments:

| Removed file | Reason / retained route |
|---|---|
| `run_agentdojo_rsi.sh` | Its name hid an RRSI-only repair check; method selection now belongs in the common launcher's settings |
| `run_agentharm_calibration.sh` | Completed bounded Harm repair retest; no further Harm search is scheduled |
| `run_agent_safetybench_screen.sh` | Superseded task-screening allocation; use the explicit phase in `run_task_calibration.sh` for separately authorized calibration |
| `run_frozen_risk_suite.sh` | Completed exploratory transfer; the `update-confirmation` profile and its controls remain available |
| `run_scale_preflight.sh` | Obsolete privacy/scorer preflight, unrelated to the current Dojo study |
| `export_rsi_rating_evidence.sh` | Redundant wrapper with historical input placeholders; use the read-only `summarize_rating_evidence.py` exporter |

Other dated privacy, authorization and scheduling recipes serve their explicitly
documented legacy profiles; they are **not** current Dojo launch commands.
Read-only exporters, validation commands and the shared campaign helpers are not
alternative natural experiments. Do not modify them to change task allocation.

Completed campaigns retain their own configuration, source and launch/runtime
artifacts. Cleanup does not edit results or redirect an old campaign into a new
study. The removed source is available in Git history at `9a2bf5e` if a specific
historical workflow needs reconstruction; recovery must verify that campaign's
frozen artifacts first.
# Complete V1 and R1 validation

The [December 9 validation launch](../docs/validation-launch-20261209.md) uses
`run_method_retest.sh` for all-four-method/all-four-seed fixed-source measurement,
`run_saber_audit_replay.sh` for independent native-judge repetition, and
`run_model_robustness.sh` plus the existing full-batch coordinator for the declared
GLM GEPA/RRSI/Frozen study. Prepare is zero-API; start/run executes frozen inputs.
These do not rerun or modify completed M1 and do not include optional causal
ablations or the superseded external-review groups.
