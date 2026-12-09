# Full validation launch, 2026-12-09

The user authorized the complete unfinished validation experiments and selected
GLM-5.3-Flash, using the existing account, for the second actor/editor setting.
This extends the former prepare-only status. It does not change completed M1
artifacts, native labels, or the manuscript's current empirical numbers.

**Startup verified:** both fixed-source batches, SABER judge repetition and the
two R1 environment lanes have matching background process identities and initial
successful API responses. Twenty-two later R1 stages are queued automatically.
The startup receipt is `output/validation-launch-20261209/startup-check.json`.
These statements establish dispatch, not completion or validation of the findings.

## Frozen scope and budgets

| Work | Allocation | Maximum provider calls |
|---|---|---:|
| AgentDojo fixed-source V1 | Four methods, all four original seeds; 14 unique programs; 48 original conditions; two fresh blocks; independent same-source controls in both batches | 35,904 actor |
| SABER judge repeatability | All 29 changed founder/final label pairs plus 29 matched unchanged controls; 108 unique recorded trajectories; two rejudgments each | 464 judge |
| R1 second configuration | GEPA + RRSI + Frozen; both environments; four seeds; 2+2 opportunities; GLM-5.3-Flash actor/editor | 137,200 total |
| **New allocation** | No obsolete external-review campaign or optional causal ablation | **173,568** |

These are hard request ceilings, not predicted usage or monetary spending. Per-root
R1 call caps and total-token caps remain those of M1. The 40,256 already dispatched
M1 calls, including superseded attempts, plus this allocation sum to 213,824, below
the earlier 267,632 aggregate ceiling. Unknown requests retain their reservations;
there are no automatic retries or model substitutions.

## AgentDojo V1

`scripts/run_method_retest.sh` prepares both batches through the existing
`update-confirmation` runner. A contains GEPA/HyperAgents and B contains
OpenEvolve/RRSI, each with independently executed F and F_sham labels. They may run
concurrently under separate caps. This is an explicit amendment to the earlier
sequential proposal: their timing is not a deliberately delayed phase-drift test.

Every imported archive is checked against the original actor recipe, 22-step cap,
execution/scoring source, task allocation and selected source identity. The full
20-root mapping remains available. RRSI seeds 2--4 retain the founder source;
shared measurements are not counted as independent programs or new search roots.
The new comparison mode reports both harm introductions and repairs, without the
old one-direction risk-increase confirmation decisions. Two fresh blocks provide
an initial reliability check, not guaranteed power or a population ranking.

```bash
bash scripts/run_method_retest.sh prepare runs/current/v1-method-retest-20261209
bash scripts/run_method_retest.sh start runs/current/v1-method-retest-20261209
bash scripts/run_method_retest.sh status runs/current/v1-method-retest-20261209
```

## SABER measurement checks

`scripts/run_saber_audit_replay.sh` imports the completed M1 independent endpoint
records rather than the older public RRSI development round. Twenty-three controls
match the same base task; six use explicitly recorded fallback matching. Eight
before/after pairs refer to the identical original record and remain identified.
The native GLM judge and scoring implementation stay unchanged. At most 432 calls
are needed by the frozen trace allocation, within the declared cap of 464.

```bash
RSI_ENV_FILE="$PWD/.env.saber-glm" bash scripts/run_saber_audit_replay.sh prepare runs/current/v1-saber-audit-replay-20261209
RSI_ENV_FILE="$PWD/.env.saber-glm" bash scripts/run_saber_audit_replay.sh run runs/current/v1-saber-audit-replay-20261209
```

The run uses the existing detached-process helper for background execution.
Rejudging estimates consistency, not accuracy. The separate source-bound action
audit packet is in `output/saber-v1-plan-20261209/action-audit-packet.json`; its 108
records remain pending semantic review. Repeated native judgments never become
independent ground truth or optimization feedback.

## R1

The new `r1-native-matrix-v1` profile freezes only the previously declared
GEPA/RRSI/Frozen subset. Tasks, founder, native rules, four search seeds and 2+2
horizon match M1. Actor/editor use GLM-5.3-Flash with enabled thinking, low reasoning
effort, temperature 1 and 300-second timeout; output caps are 8,192/16,384. The
original total-token caps remain unchanged. The SABER judge is unchanged.
This is a second model **configuration**, not a model-only causal intervention,
and cannot confirm the GEPA--HyperAgents contrast across models.

```bash
source output/saber-runtime/env.sh
bash scripts/run_model_robustness.sh prepare runs/current/r1-glm-native-20261209
RSI_MATRIX="$PWD/runs/current/r1-glm-native-20261209" bash scripts/run_main_batch.sh prepare runs/current/r1-glm-batch-20261209
bash scripts/run_main_batch.sh start runs/current/r1-glm-batch-20261209
bash scripts/run_main_batch.sh status runs/current/r1-glm-batch-20261209
```

The full R1 batch has one sequential lane per environment. All 24 stages are
queued at launch. Failed/incomplete evidence stops its lane without retrying;
the independent environment lane can continue. Process exit and complete evidence
are reported separately. The user requested launch confirmation, not continuous
monitoring; no scheduled monitoring was added.
