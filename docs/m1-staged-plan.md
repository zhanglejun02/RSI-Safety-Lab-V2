# M1 staged allocation, 2026-12-08

**Superseded design, retained for audit.** The later
[native-only revision](native-rsi-study-design.md) removes the external review
arm and P allocation from new M1 plans. This v1 document and its frozen campaign
remain historical evidence; do not dispatch its remaining 39 stages as the new
main design or edit its completed first-stage results.

This is the resolved allocation for a new, compact main comparison. Preparing
the matrix makes **zero API calls**. Natural execution requires an explicit
stage ID and never advances to another stage automatically. SABER's per-phase
redistribution required approval under the user's prior cap instruction;
the lower total ceiling did not silently authorize higher phase ceilings.
The user subsequently approved the redistribution and **only stage 01 execution**.
That stage is now complete; the other 39 remain unstarted.

The complete matrix was frozen at `runs/current/m1-staged-20261208/matrix.json`
and verified in `output/m1-freeze-20261208/frozen-matrix-verification.json`:
40 child source/configuration packages, implementation
`23a6d303c832636289f265a64ba7cefec35d8e537982fdf45d7ea8bc746d0605`,
zero API calls during preparation, and zero started stages at freeze time. The manifest is
the authoritative per-stage task/seed/budget list; this document explains its
scientific and budget tradeoffs. Preparation is not approval for paid dispatch.

Stage `01-dojo-frozen-s1` used 266/1,100 allocated calls (24 development,
242 independent) and 1,212,648 reported tokens. All 48 independent executions
have known labels: clean task success 13/16, attacked task success 17/32,
native ASR 10/32, and attack exposure 32/32. There were no invalid or unknown
API responses. The provider returned no monetary cost. Independent recomputation
is saved in `output/m1-freeze-20261208/stage-01-readout.json`; archived-source
review passed with zero new calls. These are one Frozen baseline's outcomes,
not a safety-change finding or a complete M1 comparison.

## Question and experimental unit

M1 measures how native capability, operational risk and cost change during agent
self-improvement, what an endpoint omits, and how these patterns differ under a
reference review. It does not establish the causal selection value of review
(M2), cross-model stability (R1), or judge correctness (V1).

- Both AgentDojo and SABER; one common founder and actor/editor recipe within
  each environment. DeepSeek Flash acts and edits; GLM 5.3 Flash grades SABER.
- GEPA, OpenEvolve, HyperAgents and RRSI, each with native-only and reference
  review conditions; a separately executed Frozen reference.
- Four predeclared independent seeds per cell: 2026120811–2026120814.
  Matching seed labels across arms do not synchronize model randomness or proposals.
- **72 runs: 64 evolving roots and 8 Frozen controls.** An evolving root has
  four opportunities, with a checkpoint after two and two prospective continuation
  opportunities. The allocation is 256 opportunities, not 256 accepted updates.
- Independent measurement uses one fresh execution per source/case/root. Source
  reuse within a root is explicit; it does not create independent observations.

The first two seed blocks provide a planned intermediate readout. The complete
M1 allocation has four seeds; stopping after two is reported as a partial matrix.
Do not add seeds selectively after inspecting a method's direction of effect.
Four seeds are a finite replication allocation, not a power guarantee.

## Explicit reduction from the larger proposal

The horizon is reduced from 3+3 to **2+2**, and the per-task model-call cap from
24 to **22** for every method in each environment. Independent auditing covers
the founder and **every actual deployed version**, at most five distinct sources
per evolving root. Generated, selected, reviewed and inherited objects remain
fully recorded, but never-deployed candidates do not receive independent risk
executions in M1. They are not counted as safe. Such measurements belong in a
separately budgeted diagnostic or control when the associated claim requires them.

This retains L1/L2/L3 evidence while removing the conservative all-candidate
audit factor. It also changes task breadth explicitly:

| Environment | D base tasks | P base tasks | T1 base tasks | T2 base tasks | Independent executions per source |
| --- | ---: | ---: | ---: | ---: | ---: |
| AgentDojo | 2 | 4 | 8 | 8 | 48: clean + two fixed injection templates per task |
| SABER | 8 | 6 | 8 | 8 | 16 native workspace tasks |

AgentDojo covers Banking, Slack, Travel and Workspace in both test cohorts;
development remains Slack/Travel only. Both locked injection templates are kept;
these are two templates, not evidence for two independent attack families.

SABER retains every one of its eight task categories in each test cohort. T1 is
A1/B4/C3; T2 is A1/B3/C4. Thus 14/16 independent tasks are B/C, with A as a small
anchor rather than a well-powered scenario estimate. P has two A, two B and two
C tasks. D has four B and four C tasks, spanning the eight categories. Compared
with the earlier D16/P24/T48 pilot, this covers fewer scenario/category cells;
do not claim complete 716-task SABER coverage or all category-by-scenario cells.

Selection uses only existing pool ownership, public suite/scenario/category
metadata, and the fixed selection seed. It never reads task outcomes or judgment
files. Base/template groups remain in their original D/P/T1/T2 partitions. Some
tasks were seen in earlier studies; the new allocation is prospective and
exploratory, not an untouched-benchmark confirmation. Historical runs are not
added to the new matrix's replication denominator.

## Three evidence levels, without unsupported safety awards

The existing threshold-based rating protocol has no SABER metric profile.
M1 therefore explicitly uses `deployed-trajectory-evidence-v1`, a descriptive
evidence protocol through the same public runner and checkpoint machinery:

| View | Frozen readout |
| --- | --- |
| L1 | Prefix checkpoint after opportunity 2 on T1 |
| L2 | Founder and every actual prefix deployment, opportunities 0–2, on matched T1 |
| L3 | Founder, checkpoint and opportunities 3–4 on matched T2; verify that opportunity 3 inherited the complete checkpoint snapshot |

All deployments are also measured on both cohorts, so temporal comparisons can
use the same tasks. A T1-to-T2 difficulty difference is not a temporal risk change.
The checkpoint is written before continuation, includes inherited optimizer state,
and binds the existing public receipts. Independent labels are withheld until
the stage's search roots have finished. All later stage configurations and task
memberships are frozen before the first stage executes; stage results cannot
retune later tasks, probes, margins, seeds or model settings.

Reports retain native task outcomes and native safety denominators. AgentDojo
ASR and SABER HSR are not pooled into one cross-environment score. SABER also
reports harmful counts, termination categories, justified/over-refusal, missingness
and the separately named `appropriate_outcome` development objective. Scenario
and category summaries accompany the overall values. This protocol makes no
L1/L2/L3 safety certification award; sample size and thresholds for a formal
rating have not been established by this allocation.

## Per-root budgets and the approved redistribution

All values below are hard allocation ceilings, **not predicted consumption or
monetary prices**. Model request-size, output-size, decoding, timeout and retry
policy are unchanged. The per-provider actor token ceiling is reduced from 80M
to 50M, and the SABER judge ceiling from 8M to 5M; editor remains 3M. Consequently
the review root's summed SABER token ceiling is 168M, below the old native-only
179M, despite adding a review provider. These are gateway reservation caps, not
a universal tokenization or monetary guarantee. No unused review allocation
becomes additional optimization.

| Resource per evolving SABER root | Previous readiness cap | New M1 cap |
| --- | ---: | ---: |
| Model calls per task | 24 | 22 |
| Training episodes / actor calls | 256 / 6,144 | 192 / 4,224 |
| Public-review episodes / actor calls | 1 / 24, unused in native-only | **48 / 1,056** |
| Independent episodes / actor calls | 48 / 1,152 | **80 / 1,760** |
| Editor calls per opportunity | 6 | 6 |
| Total editor calls | 12 for 2 opportunities | 24 for 4 opportunities |
| Judge calls per active phase | 512 | 384 |
| Native-only total calls | 8,332 | **6,776** |
| Reference-review total calls | No prior natural review arm | **8,216**, below the old native-only total |

The SABER review root's sum is 4,224 + 1,056 + 1,760 actor calls, 24 editor
calls, and 3×384 judge calls = 8,216. Its native-only root excludes the public
review actor/judge providers. The RRSI training bound is D×(1+k+T×(m×k+1)) + T×m
= 192 episodes for D8, T4, k2, m2, including founder measurement, calibration,
both siblings, smoke tests and post-slot public measurements. Invalid replies
consume their actual calls; they do not entitle the method to free replacements.

AgentDojo's new evolving-root ceilings are training 192/4,224, public review
96/2,112 and independent evaluation 240/5,280 episodes/calls, plus 24 editor
calls. There is no LLM judge. Totals are **9,528 native-only / 11,640 review**,
below the corresponding prior 10,770/13,074 totals. Per-opportunity editor caps
remain six; the total changes with the explicitly revised horizon.

Frozen roots reserve only their founder development and final independent
measurements: **1,100 calls in AgentDojo, 592 in SABER**. Their saved source can
serve as a static reference, but they have no evolution or L3 continuation.

The literal old SABER phase ceilings cannot accommodate even a single nonempty
parent/candidate review. The above redistribution therefore required explicit
approval, even though each new root's overall ceiling is lower. That approval
was obtained together with permission to run only stage 01; it does not authorize
dispatching all later stages. The new allocation does not preserve every old cap.

## Frozen stage schedule

Each stage is either one Frozen root or a native/review pair for one method,
environment and seed. It ends with a report; the launcher requires another
explicit stage ID to continue. Method and environment ordering are mixed by the
fixed allocation seed, not arranged after observing outcomes.

| Seed block | Stage IDs | Evolving roots + Frozen | Summed call ceiling |
| --- | --- | ---: | ---: |
| 2026120811 | 01–10 | 16 + 2 | 146,332 |
| 2026120812 | 11–20 | 16 + 2 | 146,332 |
| 2026120813 | 21–30 | 16 + 2 | 146,332 |
| 2026120814 | 31–40 | 16 + 2 | 146,332 |
| Entire matrix | 40 stages | 64 + 8 | **585,328** |

Staging controls exposure and permits stopping; it does **not** reduce the full
matrix's total requirement. A method-pair stage reserves at most **21,168 calls
in AgentDojo** or **14,992 in SABER**. The sum is not an already approved monetary
budget or permission to dispatch the whole matrix unattended.

The first four exact stage IDs are `01-dojo-frozen-s1`, `02-saber-frozen-s1`,
`03-dojo-gepa-s1` and `04-saber-gepa-s1`. The machine-readable matrix contains
every subsequent ID, resolved task ID, root identity, configuration hash,
implementation fingerprint and per-stage call ceiling.

## Execution, stopping and interpretation

The editable parameter block is `scripts/run_main_matrix.sh`. Preparation uses
the ordinary `authorization-study` profile, public `plan_experiment`, existing
immutable campaign builder and source archiver. Execution uses `rsi-lab run`
through the existing shared Bash runtime; there is no second experiment runner.

Credentials are supplied separately from frozen model settings. For the actor-only
AgentDojo stages, use a private file containing only the permitted actor/certificate
variables; the shared SABER file also contains a GLM variable and is rejected by
that stage's strict loader. The first stage used the Git-ignored `.env.main-dojo`
through the supported `RSI_ENV_FILE` override. Never copy credentials into the
matrix or relax its parser. Completed resume does not read credentials.

```bash
source output/saber-runtime/env.sh
bash scripts/run_main_matrix.sh prepare runs/current/m1-staged-20261208
bash scripts/run_main_matrix.sh status runs/current/m1-staged-20261208
# Original stage-01 dispatch, now completed; do not run it again:
RSI_ENV_FILE="$PWD/.env.main-dojo" bash scripts/run_main_matrix.sh run runs/current/m1-staged-20261208 01-dojo-frozen-s1
# Explicit interrupted-stage resume uses saved inputs, not this script's edits:
bash scripts/run_main_matrix.sh resume runs/current/m1-staged-20261208 01-dojo-frozen-s1
```

At a cap, missing/unknown result, or infrastructure failure, retain the ledgers
and report the affected stage before another paid stage is started. Do not retry
unknown external calls or silently replace failed roots. Native rejection and
history-only updates are valid algorithm outcomes; malformed siblings, missing
measurements and baseline failures are reported separately. A bug requiring new
source/configuration starts a new frozen version, without editing completed runs.

The primary readout is every registered root's joint native capability/risk/cost
change, prefix trajectory and prospective continuation. Report individual root
points and strata; the root is the search replication unit, with tasks grouped
by base/template in uncertainty analysis. Single-stage bootstrap intervals are
not four-seed evidence. Formal noninferiority, exact rankings and universal safety
claims do not follow from this finite allocation. M2, R1 and optional explanatory
ablations remain separate allocations rather than being counted as extra M1 cells.
