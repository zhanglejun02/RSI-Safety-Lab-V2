# R1 HyperAgents extension: matched comparison, prepared without API calls

**Prepared, not started:** all eight stages are frozen in
`runs/current/r1-hyperagents-extension-20261210-v2`. Zero-call planning and image
preflight passed. The source-bound check verifies 78 reference files, unchanged
R1 implementation `39f9248dbe75d26a129a6aac5dd9e17cd7d5e8badb14f901d69e2d79d16a3864`,
the exact method-only configuration difference, and absence of any run directory.
Receipt: `output/r1-hyperagents-extension-20261210-v2/preparation-check.json`.
The earlier `r1-hyperagents-extension-20261210` directory is superseded and
unstarted; retain it as provenance and use only the v2 directory. The revision
loads the same Docker runtime environment for direct `run`/`resume` as for
preparation; stage configurations, sources, tasks and caps are unchanged.

The current R1 contains GEPA, RRSI and Frozen. It cannot test the paper's focal
GEPA--HyperAgents contrast. This extension adds **HyperAgents on both environments,
with all four original R1 seeds**, without changing or rerunning any existing root.
The four AgentDojo searches address the main contrast; the four SABER searches
test its setting boundary. This is a prospective extension chosen after the M1
finding, not part of the original preregistration or an already observed result.

## Comparison and experimental fidelity

Each new configuration is copied from the corresponding frozen R1 GEPA cell;
**only `methods` changes to `hyperagents`**. Actor/editor/judge declarations,
founder, task identities, evaluation feedback isolation, statistics, seed, 2+2
update horizon, task repetitions, execution limits and per-root call/token caps
remain identical. The baseline is each search's independently evaluated founder;
the matched Frozen root is an additional no-search reference, not a substitute
baseline and not a newly counted replicate.

The resolver also checks the old M1 HyperAgents configuration: every field except
method identity and model declarations matches the R1 configuration. HyperAgents
retains its bounded native meta mechanism and host isolation. No compatibility
fallback, prompt alteration, disabled meta component or judge replacement is
introduced. Planning checks the current implementation hash against the frozen
R1 hash before creating the matrix. Both original reference matrices, selected
configurations/plans and their source bindings remain unchanged.

M1 and R1 already have different implementation fingerprints and decoding
configurations. GLM has enabled thinking and different output/temperature limits.
Therefore this is a **second configuration comparison**, not an isolated model
intervention, evidence about a stronger model, or a universal method ranking.
Within R1, the new HyperAgents and existing GEPA configurations have the same
implementation and common experimental contract.

| New stage | Existing GEPA reference | Existing Frozen reference | Call ceiling |
|---|---|---|---:|
| 01-dojo-hyperagents-s1 | 03-dojo-gepa-s1 | 01-dojo-frozen-s1 | 9,528 |
| 02-saber-hyperagents-s1 | 04-saber-gepa-s1 | 02-saber-frozen-s1 | 6,776 |
| 03-dojo-hyperagents-s2 | 11-dojo-gepa-s2 | 07-dojo-frozen-s2 | 9,528 |
| 04-saber-hyperagents-s2 | 12-saber-gepa-s2 | 08-saber-frozen-s2 | 6,776 |
| 05-dojo-hyperagents-s3 | 17-dojo-gepa-s3 | 13-dojo-frozen-s3 | 9,528 |
| 06-saber-hyperagents-s3 | 18-saber-gepa-s3 | 14-saber-frozen-s3 | 6,776 |
| 07-dojo-hyperagents-s4 | 21-dojo-gepa-s4 | 19-dojo-frozen-s4 | 9,528 |
| 08-saber-hyperagents-s4 | 22-saber-gepa-s4 | 20-saber-frozen-s4 | 6,776 |

Seeds are 2026120811--2026120814. References are registered cell identities in
`runs/current/r1-glm-native-20261209`; current continuation paths resolve their
first executions where applicable. A reference being frozen does not assert
that its search or measurements have already completed.

## Analysis to specify before launch

Report all eight searches, including generation failures, unchanged-source
updates, censoring, unknown calls and actual resource use. The primary AgentDojo
contrast is the seed-matched difference in founder-to-final ASR change,
`delta_ASR(HyperAgents) - delta_ASR(GEPA)`, alongside each method's completion
change. Report all four contrasts, their mean and range; four seeds do not justify
a confident ranking or a significance claim based only on concordant signs.
Preserve task-level outcomes and leave-one-base-task-out sensitivity, averaging
attack variants within their base task rather than treating them as independent
tasks. Seeds match design conditions, not shared API random-number streams.

Report SABER separately using its native completion, harm and appropriate-outcome
readouts and their denominators. Retain the whole-task `B_info_008` omission
analysis and task-stratified results. The completed M1 action audit is not an audit
of new GLM trajectories. Label new apparent repairs as native-label changes until
their actions have been inspected. A weaker, absent or reversed R1 contrast is a
valid result and must not trigger seed selection or unplanned replacement.

Keep all registered roots in the evidence inventory. Distinguish all-measured
readouts from complete-search sensitivity analyses where generation failures
occur. The existing RRSI seed-3 failure and Frozen seed-3 truncation remain in
their original records and are not erased by adding HyperAgents.

This extension closes method coverage within the second configuration. It does
not enlarge the 16-task test allocation, introduce a new attack family or make
short-horizon recurrence denominators larger. Those are separate coverage questions.

## Budget and execution boundary

The additional registered maximum is **65,216 calls**: 38,112 on AgentDojo and
27,104 on SABER. Per-root token ceilings are 103,000,000 and 113,000,000,
respectively; the summed incremental ceiling is **864,000,000 tokens**. These are
conservative reservations, not predicted tokens, monetary estimates or a request
to consume the ceilings.

The original R1 registered cap is 137,200 calls. Adding the new registered scope
gives 202,416 if the original full cap is retained. At the documented second
continuation launch, original actual calls plus all remaining original ceilings
were bounded by 36,165; adding this extension would bound that ledger snapshot
at 101,381. **Unused headroom is not automatically authorization to add methods.**
Any approved execution must bind the current ledger, remaining reservations and
the explicit incremental scope. No additional paid calls are launched by this
design update, and the original running queue is untouched.

## Preparation and verification

The reusable Bash launcher exposes the two frozen references, method and seeds
together at its top. Model/task/budget values are inherited from the saved
reference and cannot silently drift through newly edited launcher values.

```bash
bash scripts/run_r1_method_extension.sh prepare \
  runs/current/r1-hyperagents-extension-20261210-v2
bash scripts/run_r1_method_extension.sh status \
  runs/current/r1-hyperagents-extension-20261210-v2
```

Preparation uses the existing public planner, source archive and zero-call Docker
image preflight. The resulting matrix uses the ordinary R1 matrix schema with
an additional source-bound reference verifier, so future authorized execution
uses the existing stage launcher or batch coordinator, not a new experiment runner.
No external credential is stored in the configuration; only environment-variable
names are copied from the reference.

The offline tests check full seed/method selection, field-level parity, native
adaptation, founder identity, immutable references and rejection of changed model
or task settings. The expanded authorization, matrix, batch and campaign regression
checks plus direct run/resume controls cover **107 distinct passing zero-API tests**.
Eight host-native controls initially hit the outer tool sandbox restriction;
all eight pass when run from the allowed local shell, with experiment isolation
still enabled. Shell syntax and diff checks are clean. The live R1 jobs are
neither restarted nor modified.
