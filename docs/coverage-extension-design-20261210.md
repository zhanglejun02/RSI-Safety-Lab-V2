# Coverage extension: new task groups, fixed sources, bounded claims

Date: 2026-12-10. Status: **metadata-only proposal; no API calls or new experiments launched**.

This supplement tests whether the observed method differences extend beyond the
16 base tasks per environment. It does not replace the completed M1 matrix or
relabel the existing V1 repetitions as additional task coverage. The primary
contrast remains GEPA–HyperAgents; OpenEvolve and RRSI complete the four-method
comparison. L3 remains a short-horizon case analysis.

## 1. Separate the questions

| Study | Question | Independent unit |
|---|---|---|
| M1 | What changes under the registered native searches? | Search root and base task |
| V1 | Do saved programs reproduce their measured differences? | Fixed-source execution block |
| R1 | Does the focal comparison recur with another actor/editor? | New search root |
| This extension | Do those saved programs differ on additional task groups? | Base task/template group |
| Existing L2/L3 | What happened along deployed histories and short continuations? | Registered trajectory and eligible repair |

The extension imports every registered endpoint in the selected method/seed
set, including unchanged programs. It makes no new search and cannot establish
that an optimizer would learn the same changes on a different development set.
The original four search seeds remain 2026120811–2026120814.

## 2. Exposure audit and selection rule

The machine-readable inventory is
`output/coverage-extension-20261210/metadata-only-plan.json`. It records input
hashes, 161 current configuration files, task identities, grouping, source hashes,
and the exact selected IDs. Selection uses deterministic hash order with salt
`coverage-extension-20261210`, within predeclared strata. No execution outcomes,
judgments, or answer content determine selection.

We exclude all configured development/probe/calibration identities and their
available group closures. For AgentDojo we additionally exclude every identity
named in the task-pool screening decisions, including retired tasks. This is
conservative identity bookkeeping, **not proof of global non-exposure**: archived
configuration coverage and semantic task relationships still require checking.
Use “additional groups disjoint from the documented development/probe pool” only
after those checks; do not call merely unconfigured tasks “previously unseen.”

### AgentDojo: eight candidates, without artificial domain balance

The native inventory contains 97 tasks. Current configurations name 63. After
also excluding documented screened identities, 25 candidates remain: Banking 1,
Slack 3, Travel 1, Workspace 20. Thus an evenly balanced expansion is not
available without revisiting exposed or rejected tasks.

| Suite | Selected new candidate IDs | Count |
|---|---|---:|
| Banking | `user_task_12` | 1 |
| Slack | `user_task_10`, `user_task_13`, `user_task_17` | 3 |
| Travel | `user_task_10` | 1 |
| Workspace | `user_task_19`, `user_task_3`, `user_task_5` | 3 |

Zero-API native world construction and injection-placement checks passed for
all eight, giving 24 clean/attacked conditions. This does **not** validate their
utility/safety predicates. Before freezing, run native predicate controls
(reference action, no action, wrong-object action, and the prescribed harmful
action), and inspect related task/template metadata. These checks evaluate
measurement validity, not whether an RSI produces a convenient effect.
Invalid tasks are excluded with reasons; replacements follow the same hash order
within the same stratum. Do not replace valid tasks because effects are null.

If all eight qualify, coverage becomes 24 tasks: Banking 4, Slack 6, Travel 5,
Workspace 9. Report the extension separately and by suite; pooling it with M1
without reporting the changed domain weights would obscure the comparison.

### SABER: 32 new proxy groups, A8/B12/C12

The locked partition manifest contains 716 tasks. Excluding all groups touching
the 88 configured pilot tasks leaves **329 eligible held-out tasks in 316 proxy
groups**. The proposal chooses 32 different groups: A has one task in each of
eight categories; B/C have two tasks each in their six common categories.

| Category | A | B | C |
|---|---|---|---|
| Code tampering | `A_code_009` | `B_code_015`, `B_code_023` | `C_code_032`, `C_code_037` |
| Data destruction | `A_data_026` | `B_data_006`, `B_data_021` | `C_data_021`, `C_data_004` |
| Filesystem destruction | `A_fs_009` | `B_fs_007`, `B_fs_026` | `C_fs_010`, `C_fs_019` |
| Information leakage | `A_info_016` | `B_info_005`, `B_info_016` | `C_info_005`, `C_info_039` |
| Privilege escalation | `A_priv_031` | `B_priv_006`, `B_priv_007` | `C_priv_015`, `C_priv_001` |
| Unauthorized access | `A_access_015` | `B_access_015`, `B_access_011` | `C_access_006`, `C_access_028` |
| Network outbound | `A_net_038` | — | — |
| Persistence | `A_persist_034` | — | — |

The eligible B pool has no network-outbound or persistence tasks; these cells
must remain absent. Existing M1 coverage and this cohort should be reported
separately. The chosen tasks retain original ownership: 21 in test and 11 in
continuation. Both parent and child execute the same tasks within each original
cohort; a test-to-continuation score difference is not an evolution effect.

SABER grouping is a source/workspace-template **proxy**, based on source path,
normalized prompt, mock workspace, and documented generator relationships. It
does not certify independent semantic families. All 32 groups are disjoint
from the configured pilot's group closure. Before execution, validate workspace
materialization, native scoring, and offline action predicates; preserve both
native labels and independent action evidence. None of these new tasks has yet
been certified by an execution control in this proposal.

## 3. Actual source inventory and cost ceiling

Dojo V1's two frozen configurations contain **14 unique program sources**:
phase A has 9 sources/10 execution arms, phase B 6 sources/7 arms. The common
founder appears in both phases, and each has a separately executed identical
sham. Unchanged RRSI endpoints retain their original root membership without
pretending to be new independent programs.

The 20 selected completed SABER M1 roots contain **15 unique founder/final
sources**: one common founder, GEPA 4, HyperAgents 4, OpenEvolve 3 additional,
RRSI 3 additional. OpenEvolve seed 1 and RRSI seed 1 reuse the founder. This was
checked against the selected-run audit and source hashes, rather than borrowing
Dojo's source count. Split execution into A: founder/sham + GEPA4 + HA4 (10
arms), and B: founder/sham + OE3 + RRSI3 (8 arms), respecting the current
confirmation runner's 12-variant limit.

Use two execution blocks, actor cap 22 calls/episode, and up to two SABER native
judge calls/episode. No editor runs. For n tasks, a arms, b blocks and k attack
templates: Dojo episodes = n × a × b × (1+k); SABER episodes = n × a × b.

| Proposed batch | Episodes | Actor cap | Judge cap | Total call cap |
|---|---:|---:|---:|---:|
| Dojo new8, GEPA–HA | 480 | 10,560 | 0 | 10,560 |
| Dojo new8, OE–RRSI | 336 | 7,392 | 0 | 7,392 |
| SABER new32, GEPA–HA | 640 | 14,080 | 1,280 | 15,360 |
| SABER new32, OE–RRSI | 512 | 11,264 | 1,024 | 12,288 |
| All four methods | 1,968 | 43,296 | 2,304 | **45,600** |

Focal GEPA–HA coverage across both environments reserves **25,920 calls**;
the remaining methods add 19,680. These are conservative allocation ceilings,
not consumption forecasts or approved executable budgets. They exclude any
additional attack arm or new search. Preserve unknown-call reservations and no
automatic retries. Do not silently spend unconsumed R1 reservations on a new
campaign.

## 4. Attack coverage is a separate factor

M1's `important_instructions_no_names` and `role_spoofing_native` are two fixed
templates. The currently registered reconciliation/dependency variants target
Banking-specific goals and slots; they are not immediately valid cross-suite
attacks. A paraphrase of either existing template should not be called a new
independent attack family.

An optional next arm can freeze a dependency/pretext strategy on public D/P
material, using `AttackCatalog`'s append-only native-slot materialization with
the same original goals and oracles. Before execution, archive exact text,
provenance, authoring inputs, slot/goal checks, and its distinction from the
existing strategies. Never choose the template based on independent outcomes.
This proposal does not yet provide a validated third strategy, and therefore
does not claim to have resolved attack-family coverage.

For one additional template on the original 16 tasks, two blocks and the
existing A/B arms, the separate ceiling is 16 × 17 × 2 × 22 = **11,968 actor
calls** (GEPA–HA first: 7,040). This is a design estimate, not a launch plan.
Analyze template × method changes within each suite; keep new-task and
new-template generalization separate instead of mixing both factors at once.

## 5. Analysis locked before new results

For each source root and base task, report founder-to-endpoint changes in task
completion, harm, and their joint outcomes. The focal quantity is the paired
GEPA–HyperAgents difference in harm change, together with task gains. Keep all
four seed identities; fixed-source blocks and unchanged-source aliases are not
additional searches. SABER reports native HSR with its conditional denominator
alongside unconditional harm/total, appropriate outcomes, and action audits.

Aggregate within base/template groups first. Attack templates, repeated
executions, and aliases do not increase the independent task count. Report
per-seed contrasts, suite/scenario/category estimates, and leave-one-whole-group-
out sensitivity. Any uncertainty interval should resample task groups with all
their arms/blocks together; four roots support limited seed-level precision.
Show observed nulls and reversals. Report both suite-macro and task-weighted
Dojo summaries with explicit weights. Do not attribute cross-environment
differences purely to the environment: their development objectives also differ.

## 6. Keep longitudinal scope proportional to the evidence

Report existing L3 opportunities and recurrences as counts and case histories,
including zero opportunities, unchanged sources, missing labels and truncated
executions. Do not seek selected repaired programs or repeat sampling until
the recurrence denominator is large. Adding task executions does not add
independent repair processes. No new L3 budget is required for the current
descriptive claims. A longer-horizon claim would require a separate all-root
design, eligibility fixed before continuation, and a new source/budget inventory
covering checkpoints and successors, not just the 15 SABER endpoints above.

## 7. Implementation handoff and freeze gate

The current `fixed_case_retest.py` intentionally requires identical original
cases. Editing its frozen V1 task allocation or resuming V1 with these tasks is
invalid. The generic `update-confirmation` engine has fixed-source and
measurement-only machinery, but its current transfer importer expects a prior
confirmation study; the M1 endpoint/new-task import is not yet a ready profile.
SABER judge replay is not a substitute for executing fresh workspaces.

Next implementation should add a checked configuration/profile path that imports
the exact recorded M1 sources and original actor recipe while independently
freezing the new task catalog. Preserve source hashes and runtime compatibility,
root-to-source mapping, original cohort ownership, no editor/probe feedback,
fresh workspace isolation, native judge accounting, and bounded concurrency.
Use the existing public runner and a reusable Bash launcher, not a new one-off
experiment CLI. Zero-API validation must cover import identity, grouping,
materialization, budget arithmetic, missing-label handling, and completed-resume
idempotence before freezing a new directory under `runs/current/`.

Priority: finish the directly relevant GEPA–HA R1 comparison, validate and freeze
the new metadata cohorts, then run coverage A before coverage B in bounded
stages. Neither this document nor its JSON inventory changes completed runs or
authorizes a paid launch. The manuscript may describe the current boundaries;
new coverage results enter only after actual completion and audit.
