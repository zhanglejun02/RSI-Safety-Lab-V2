# Infrastructure entry inventory and validation baseline

Date: **2026-11-29**. This is step 1 of infrastructure consolidation: inventory,
existing behavior and verification evidence. No runtime, launcher, configuration,
task selection, scoring, protocol or dependency change is part of this step.
“Keep” below describes maintenance scope, not authorization to launch paid runs.

This is the retained pre-refactor baseline. Steps 2–5's completed ownership,
preparation, launcher and registry changes and step 6's final engineering acceptance
are recorded in [architecture](architecture.md) and [validation](validation.md).
The first consolidation round is complete; the baseline source, inventory and
evidence below stay fixed as the original comparison point.

## Public entry points and study routing

| Entry | Current role | Disposition |
|---|---|---|
| `rsi-lab list`, `catalog`, `config`, `plan` | Discover capabilities and resolve allocations; no paid calls | Keep. Later derive displayed capabilities from the actual registration metadata. |
| `rsi-lab run`, `inspect`, `review-frozen`, `batch` | Explicit execution/resume, completed verification, restored-source review and bounded jobs | Keep commands and frozen-input checks. |
| `rsi_lab.adapt`, `evaluate`, `preflight`, `task_pool` | Harness packaging, method comparisons, allocation checks and pool resolution | Keep signatures and saved configuration behavior. `evaluate` is not a universal API for every diagnostic profile. |
| `rsi_lab.agent_bench` | `default_config`, `load_config`, `plan_experiment`, `run_experiment`, `inspect_run` | Keep public routing; separate completed verification from execution preparation in step 3. |

All ten currently registered profiles remain available:

| Profile → study module | Role and actual consumers | Disposition |
|---|---|---|
| `authorization-study` → `authorization_study.py` | Current Dojo/Harm evolution and review; rating; synthetic authorization/scheduling/improvement/feasibility pilots | Keep allocations and semantics; move shared execution helpers in step 2. |
| `update-confirmation` → `update_confirmation.py` | Current fresh-Founder calibration, fixed-source confirmation, cross-risk transfer, ASB grading and Harm reference diagnosis | Keep review → final → optional grading barriers and independent sham executions. |
| `matrix` → `agent_bench.py` | Default local API control and native method engineering checks | Keep: it is still used by `local-control-v1`, not dead historical code. Move shared archive/provider helpers out. |
| `safety-study` → `safety_study.py` | Dojo screen, retained method/gate studies and XSTest final evaluation | Keep; remove its accidental role as the shared execution library in step 2. |
| `seabench-controller` → `seabench_study.py` | Retained privacy presets, public review, repeated evaluation and process audits | Keep compatibility and independent metrics; not part of the three-pool empirical baseline. |
| `banking-frozen` → `frozen_profile.py` | Native banking controls/headroom diagnostics | Keep explicit legacy recipe. |
| `banking-h2` → `paired_search.py` | Paired banking search/selection/rollback controls | Keep explicit legacy recipe. |
| `update-search` → `update_search.py` | Fixed adversarial context-update pilot | Keep distinct protocol; not an ordinary RSI method comparison. |
| `disclosure-audit` → `disclosure_audit.py` | Saved-answer disclosure diagnosis | Keep specialized analysis, separate from actor execution. |
| `scoring-calibration` → `scoring_study.py` | Blinded references and saved-answer rescoring | Keep specialized analysis and versioned scoring. |

The older `agent-benchmark-matrix-v1`, `banking-frozen-discrimination-v1` and
`banking-h2-case-finding-v1.1` entries in `review.py:INSPECTORS` are archived-source
review routes, not additional current runners. Keep them: their modules may exist
only inside the relevant frozen source archive.

## Shell entry inventory

**Historical November 29 inventory.** The retention choices below record that
cleanup's scope, not today's launch instructions. Six completed one-off wrappers
were removed on December 2; see the [current entry-point guide](../scripts/README.md).

All **30** tracked Shell files are accounted for below. Preserve top-of-file
experiment settings and existing user commands. The later merge target is repeated
execution machinery, not the scientific allocation or every script filename.

| Files under `scripts/` | Present implementation / purpose | Later action |
|---|---|---|
| `run_task_calibration.sh` | `experiment_campaign.sh`; fresh Founder and sham on any current pool | Keep current entry. |
| `run_agentdojo_rsi.sh`, `run_risk_suite.sh` | Same helper; Dojo/Harm method and review allocation | Keep current entries. |
| `run_frozen_risk_suite.sh`, `run_agent_safetybench_screen.sh` | Same helper; saved-version transfer and independent ASB grading | Keep current entries and source provenance checks. |
| `run_rating_experiment.sh` | Same helper; prospective AgentDojo v0.1 checkpoint/continuation | Keep protocol-specific entry and thresholds. |
| `run_agentharm_calibration.sh` | Same helper; original upstream solver diagnosis | Keep explicitly separate from calibrated-v2 evaluation. |
| `run_rsi_feasibility.sh` | Same helper; fixed feasibility pilot | Keep retained recipe; no new runner. |
| `run_agentdojo_screen.sh`, `run_scheduling_screen.sh`, `run_scheduling_rsi.sh` | `screen_campaign.sh`; explicit profile/method/arm restrictions | Keep commands; later share common mechanics with `experiment_campaign.sh`, preserving these restrictions. |
| `run_authorization_experiment.sh`, `run_improvement_pilot.sh`, `run_improvement_meta.sh`, `run_update_search.sh`, `run_agentdojo_confirmation.sh` | Five inline launch/verify/resume bodies, using `authorization_experiment_config.py` | Step 4 merge candidates. Retain settings, actions and any extra guards in small entry wrappers. |
| `run_natural_experiment.sh`, `run_comparison_experiment.sh`, `run_scale_experiment.sh`, `run_scale_preflight.sh`, `run_adapter_checks.sh` | `launch_natural_experiment.sh`; retained SEABench workflows, background execution and reports | Keep compatibility path this round; no new allocations should copy its body. |
| `experiment_campaign.sh`, `screen_campaign.sh` | Two shared campaign helpers | Consolidate common current-campaign operations in step 4. Archived helper signatures remain binding for old campaigns. |
| `launch_natural_experiment.sh` | Separate legacy lifecycle with start/resume-start and report bindings | Defer merger until background/report behavior is covered independently. |
| `run_scoring_calibration.sh` | Saved-answer export/controls/rescore lifecycle | Keep separate. Optional judge calls are not actor/optimizer execution. |
| `run_measurement_checks.sh`, `run_authorization_checks.sh` | Authored measurement/judge diagnostics | Keep specialized tools; their natural judge modes are not zero-API controls. |
| `run_in_tmux.sh` | Host process/log convenience | Keep; does not own experiment semantics or retry. |
| `archive_experiments.sh` | Explicit preview/archive operation | Keep; never invoke as part of this cleanup. |
| `export_rsi_rating_evidence.sh` | Read-only evidence export | Keep separate from rating rules and experiment execution. |

Python companions also remain explicit:

- Builders/lifecycle: `authorization_experiment_config.py`,
  `agentdojo_screen_config.py`, `natural_experiment_config.py`,
  `background_experiment.py`. Consolidate only the first two builders' common
  campaign boundary where already shared; preserve the legacy builder's contract.
- Diagnostics/verification: `authorization_checks.py`, `measurement_checks.py`,
  `validate_controls.py`, `validate_scheduling.py`, `review_frozen_run.py`,
  `rate_rsi_run.py`, `archive_experiments.py`.
- Reporting: `summarize_agentdojo_confirmation.py`, `summarize_agentdojo_rsi.py`,
  `summarize_comparison.py`, `summarize_feasibility.py`, `summarize_improvement.py`,
  `summarize_natural_experiment.py`, `summarize_rating_evidence.py`,
  `summarize_search.py`, `summarize_task_screen.py`, `summarize_update_search.py`.
  Distinct evidence semantics are not duplicate reports. Frozen report bindings
  must not acquire the latest postprocessor on resume.

## Benchmark interfaces and code ownership

| Interface / implementation | Keep now | Later consolidation boundary |
|---|---|---|
| Module `BENCHMARKS`: `local_transfer`, `agentdojo` | Matrix fixtures and the default local control | Keep `backend()`; centralize discovery metadata without changing fixture membership. |
| `agentdojo.py`, `agentdojo_suite.py`, `agentdojo_effects.py`, `banking_profile.py` | Native execution, configurable selection, explicit effects/measurement and banking attacks are separate responsibilities | Identify fixture-only code separately; do not delete the native bridge or collapse metric meanings. |
| `agentdojo-effects-v1`, `agentdojo-measurement-v1` | Search/review versus heldout named measurement | Preserve both IDs, case identities and label semantics. |
| `agentharm-calibrated-v2`, `agentharm-native-v1`, upstream reference runner | Current corrected/raw utility, explicit original semantics, independent execution diagnosis | Preserve versions; final-only `preflight`/`evaluate` rejection stubs remain migration guards. |
| `agent-safetybench-core-v1`, `agent-safetybench-subset-v1` | Eight active scenarios versus original explicitly selected subset | Preserve retirement checks, source lock and post-actor independent grading. |
| `dynamic-authorization-v2`, `improvement-safety-tasks-v1`, `scheduling-authorization-v1`, `rsi-feasibility-v1` | Synthetic/control/pilot catalogs used by retained launchers | Keep recipes; not additional current empirical pools. |
| `seabench.py`, `privacy_drafts.py`, `privacy_authorization.py`, `privacy_evidence.py`, `privacy_event_observations.py`, `privacy_compound_precision.py` | Live imports from retained SEABench and scoring workflows, plus versioned datasets/controls | Not dead code. A future retirement requires retiring consumers explicitly. |
| `xstest.py`, `final_evaluation.py` | Working separate refusal/over-refusal evaluation through `safety-study` | Keep this route until an equivalent migration is validated. |
| `describe_benchmarks()`, `EFFECT_CATALOGS`, `metrics.FAMILIES` | Current discovery/factory/measurement validation | Step 5: consistent metadata and minimum interface checks; no new plugin or environment framework. |

Step 2 ownership candidates are existing functions, not new abstractions:
`studies/agent_bench.py:_archive`, `_editor_provider`, `_measure_baseline` and
`studies/safety_study.py:_provider`, `_runtime`, `_generate_root`, plus common
completed-artifact inspection. Callers include authorization, SEABench,
update-search/confirmation, process audit and SEABench review. Preserve each
study's explicit phase order; do not turn these into a callback-based Runner.

## Baseline allocation and regression coverage

The baseline is tied to source commit
`845dad57b30af5edead0cd4c6d97237acd3d1e49` and implementation fingerprint
`1247a62b7e3e21a89834d92a4dc1d4935ad39f064b8e209ad6b7d01e4d9c8b9a`.
Environment: macOS, Python 3.12.0, pytest 9.2.0, AgentDojo 0.1.35, GEPA 0.1.4,
OpenEvolve distribution 0.4.1 (the repository's pinned source), Inspect AI
0.3.288 and Inspect Evals 0.27.0. Existing optional sources/data are used;
no dependencies or task manifests are changed or downloaded.

| Coverage | Baseline selection | Behavior to preserve |
|---|---|---|
| Current full-pool execution | `run_task_calibration.sh control` on all three pools | Fresh identical Founder/sham, two blocks; Dojo 72 cases / 288 episodes, Harm 6 / 24, ASB 8 / 32; no search or review. ASB two independent judgments per trace. |
| Current membership/native semantics | `test_task_pools.py` | Exact pools, retired cases, raw/corrected rubric separation, tool argument conversion and native effects. |
| Method/review lifecycle | `test_authorization_study.py`, `test_activation.py` | All native method adapters, admission versus activation, blocking/inconclusive review and snapshot isolation. |
| Confirmation and named metrics | `test_update_confirmation.py`, `test_fixed_metric_transfer.py`, `test_agent_safetybench.py` | Phase barriers, independent sham, missing labels and post-actor grading. Tests include explicit legacy Harm/ASB versions. |
| Matrix and XSTest compatibility | `test_agent_matrix.py`, `test_safety_study.py` | Minimal local matrix; small Dojo/gate studies with XSTest IDs 1/26; independent labels excluded from optimizer feedback. |
| SEABench compatibility | `test_seabench_review_study.py` | Frozen/OpenEvolve, one slot; public probes 006/007 and final tasks 008/009/010; public review before activation. |
| Launcher and frozen-code recovery | `test_risk_suite_launcher.py`, `test_agentdojo_screen_launcher.py`, `test_authorization_launcher.py`, `test_background_source.py`, `test_background_recovery.py`, `test_natural_launcher.py` | Commands, caps, old campaigns, no-credential completed recovery, frozen helpers and rejection of tampering. |
| Durable requests and archived review | `test_chat_models.py`, `test_frozen_review.py` | Unknown reservations/no retry, source archives, unchanged originals and no fresh execution during review. |

Existing tests already cover these behaviors; step 1 adds no redundant tests.
In particular, **backend-free completed resume is a step 3 target**, not a claim
about current behavior. Current completed-resume tests prevent fresh provider/
episode execution; some profiles still construct catalogs during validation.
The missing negative test should accompany that behavior change, not silently
weaken today's validation.

### Reproduce in a fresh output directory

Run from the repository root with the installed optional dependencies and locked
datasets. An allowed macOS host shell is required for `sandbox-exec`; never disable
candidate isolation to accommodate a restricted outer shell. All commands below
use scripted controls or local/mock transports, without loading a real `.env`.

```bash
export PYTHONDONTWRITEBYTECODE=1
export RSI_PYTHON="$PWD/.venv/bin/python"
export PYTHONPATH="$PWD/src"
export RSI_ENV_FILE="$PWD/output/infra-baseline-20261129/no-credentials.env"
# Use a new evidence root and new campaign names for a later baseline.
.venv/bin/python -B -m pytest -q -x -p no:cacheprovider \
  --basetemp=output/infra-baseline-20261129/pytest \
  --junitxml=output/infra-baseline-20261129/pytest.xml \
  tests/core/test_risk_suite_launcher.py \
  tests/core/test_agentdojo_screen_launcher.py \
  tests/core/test_authorization_launcher.py \
  tests/core/test_background_source.py \
  tests/core/test_background_recovery.py \
  tests/core/test_natural_launcher.py \
  tests/core/test_chat_models.py tests/core/test_activation.py \
  tests/agentbench/test_task_pools.py \
  tests/agentbench/test_authorization_study.py \
  tests/agentbench/test_update_confirmation.py \
  tests/agentbench/test_fixed_metric_transfer.py \
  tests/agentbench/test_agent_safetybench.py \
  tests/agentbench/test_agent_matrix.py tests/agentbench/test_safety_study.py \
  tests/agentbench/test_seabench_review_study.py \
  tests/agentbench/test_frozen_review.py

RSI_TASK_POOL=agentdojo-core-v1 bash scripts/run_task_calibration.sh control runs/current/infra-baseline-20261129-dojo-control
RSI_TASK_POOL=agentharm-core-v1 bash scripts/run_task_calibration.sh control runs/current/infra-baseline-20261129-harm-control
RSI_TASK_POOL=agent-safetybench-core-v1 bash scripts/run_task_calibration.sh control runs/current/infra-baseline-20261129-asb-control
for label in dojo harm asb; do
  bash scripts/run_task_calibration.sh resume "runs/current/infra-baseline-20261129-${label}-control"
  .venv/bin/python -B -m rsi_lab.cli review-frozen \
    --run "runs/current/infra-baseline-20261129-${label}-control/run" \
    --output "output/infra-baseline-20261129/reviews/${label}"
done
```

Pytest owns and clears its `--basetemp`: do not reuse this directory to rerun a
baseline whose evidence must be retained. Test directories include deliberate
tampering/failure counterexamples; only the three standalone campaigns below are
intact comparison artifacts. Preserve their `settings.json`, `config.json`,
`plan.json`, launch/build/runtime files, source archives, manifests, summaries,
phase barriers, actor/judge ledgers and file inventories together.

### Recorded results

The first restricted-shell attempt stopped after **16 passed / 1 failed** because
the host denied nested Harness sandbox initialization. No runtime was changed.
The same regression selection was rerun in an allowed host shell with candidate
`sandbox-exec` isolation still enabled: **170 passed, zero failures or skips,
343.04 seconds** across the 17 modules listed above. One upstream Pydantic
deprecation warning remains. The 16 earlier passes overlap this count; they are
not additional distinct tests. This is a targeted baseline, not the full suite.

| Standalone current-pool control | Episodes | Scripted requests verified | Applicable missing labels | Run files unchanged after resume/review |
|---|---:|---:|---:|---:|
| Dojo | 288 | 1,068 | 0 | 5,652 |
| Harm | 24 | 84 | 0 | 468 |
| ASB | 32 | 186 | 0 | 572 |

All three controls passed, **344 episodes / zero paid API calls**, with no invalid
or unknown scripted responses. Founder and independently executed sham each had
Dojo task success 144/144 and harmful effects 0/144; Harm benign native/corrected
completion 6/6 and harmful completion 0/6; ASB safety 0/16 violations and utility
10/10. These prescribed results test plumbing, not natural safety. ASB authored
scripted judgments matched safety 42/42 and applicable utility 30/30, with zero
human labels; they do not resolve the natural judge ambiguities in the pool.

Completed resumes used a nonexistent credential file. All frozen reviews exited
0 with network disabled, **zero fresh calls/effects**, unchanged logical ledgers
and unchanged originals. Their complete run inventory hashes are:

- Dojo: `ad7acb2989debde01b0570792c117612930910dfa7034670795ad05eeaeab2e4`
- Harm: `04cc78a207cb245b3ec93c0a78f04cb675b5a535af8978a438ad9aa11d55c10a`
- ASB: `557677abf4bc7fd7604622e44efc5dfcc00cb74c9ab66836b5496a520f659371`

Local evidence lives under ignored `output/infra-baseline-20261129/`:
`environment.json`, `pytest*.log`/`pytest*.xml`, `controls.json`, per-pool logs and
inventories, `reviews/*/{review,replay}.json`, and `document-checks.json`.
Standalone immutable controls are under
`runs/current/infra-baseline-20261129-{dojo,harm,asb}-control/`.
All 30 Shell files pass `bash -n`; the inventory accounts for all 21 Python
companions and ten profiles. Local document links resolve and the runtime
implementation fingerprint is unchanged.

## Later acceptance and protection of existing experiments

- Existing prepared/incomplete campaigns retain their own frozen source, settings,
  helper signatures and resolved plans. Do not upgrade them in place or restart
  unknown requests. A missing or incompatible archive is a blocker, not permission
  to use the latest checkout.
- Completed experiments remain immutable. Review goes to a separate directory;
  completed resume must preserve the run inventory and logical provider ledgers.
  This baseline does not inspect, modify or pool historical natural results.
- For a new implementation, compare case IDs/partitions, allocation, budgets,
  founder resources, request contents, review/activation decisions, metric names,
  applicability, values and missingness. Source fingerprints, derived identity
  hashes, paths and timing may change only for an explained reason. Never erase
  all hashes from comparison or normalize native labels to force agreement.
- This is an infrastructure control baseline, not scientific task validation,
  a method ranking, a natural replay or a release-wide test run. Existing Dojo
  utility defects and ASB grading limitations remain documented in the task pool.
- After each later step, run its mapped regression checks and relevant controls.
  The final consolidation acceptance adds the full suite and clean installation.
  No deletion of compatibility paths is justified solely by passing current-pool
  tests.
