# Paper outline and claim boundaries — December 10, 2026

**Working title: RSI Safety Lab: Comparing Safety During Agent Self-Improvement**

**Current scope:** a shared safety-comparison platform, a systematic comparison
study, and three empirical findings about native agent self-improvement. Main experiments
remove the platform's extra review gate and dedicated P allocation. Native
critics, validation, selection and inheritance remain part of each method.
Review code and historical negative results remain available. This is a scope
choice, not evidence that safety review is ineffective.

The authoritative allocation and analysis definitions are in
[the native-RSI design](native-rsi-study-design.md). The new `m1-native-matrix-v2`
uses 40 roots (32 evolving, eight Frozen), four seeds per cell and a 2+2 horizon.
The earlier [v1 design](m1-staged-plan.md) is superseded, with one completed Frozen
stage and 39 unstarted stages. No old result is relabeled as a completed v2 cell.
This revision does not launch paid experiments or overwrite completed artifacts.
The v2 allocation is now frozen at `runs/current/m1-native-20261208/matrix.json`;
all 40 selected roots now have complete evidence (29 original attempts plus 11 frozen-input SABER replacements). See the [December 9 results](m1-results-20261209.md).

The full English first draft at `output/overleaf-paper` has now been rewritten
around the December 9 native M1 results, the frozen three findings and operational
fairness in safety comparison. It retains checkpoint, deployment-history and
full-state continuation measurements as experimental design, and
SABER score-validity limitations in the main text. The abstract describes observed
results; Section 5.5 now incorporates completed V1 (1,632 fresh executions),
the 108-trajectory action review and 216 rejudgments, and only the twelve completed
AgentDojo R1 roots. The validation appendix discloses the incomplete SABER allocation
and subset sensitivity, with both readouts retained in the artifact; unrun HyperAgents
R1 is not treated as evidence. The latest check finds 18 complete, three
incomplete and three unstarted R1 roots; see [the checked status](r1-latest-check-20261210.md).
See the [December 10 strengthening plan](paper-strengthening-20261210.md).
The December 10 check is read-only and does not restart experiments. Historical gate experiments are not
part of this draft's main evidence. The scope and contribution structure are frozen;
claim strength can change after validation.

**Visual constraints:** retain the supplied teaser and all original violet/pink
pyramid/hedgehog files. Figure 2 follows the latest pyramid/ribbon reference in one column, with
horizontal scope titles, the unchanged hedgehog, full state on the checkpoint
and a separated founder reference. It is not an independent three-level contribution. Retain the violet/pink
family and consistent method markers in plots; tables use Frozen-only gray fill.
Abstract and Introduction lead with concise insights; detailed method deltas
stay in Results. Reduce experiment acronyms outside their definitions and tables.
Lead paragraphs with findings, place necessary scope once beside the evidence,
and consolidate shared limitations. Do not turn the paper into a recurring audit
disclaimer or imply that rewriting strengthens unfinished validation.

The December 10 table/notation pass keeps Sections 1–6 within eight pages.
The main text contains four numerical evidence tables: paired outcomes, action
review/rejudging, longitudinal readouts, and original/fresh execution comparison.
Full native absolute scores and resource use remain in the appendix.

## 1. Motivation and the research gap

The main question is **how agent safety changes during continued native
self-improvement**. Safety measurement and safety intervention answer different
questions. This paper concentrates on measurement; it does not propose a new
update-admission method or establish review selection value.

Method, founder, mutable surface, environment, development objective, budget and
measurement procedure jointly define an experiment. When they vary together,
cross-paper scores cannot isolate a method effect. Shared infrastructure makes
those conditions inspectable and repeatable, but does not guarantee identical
stochastic outcomes, native fidelity or strict compute equality.

Credit [RSIHub](https://arxiv.org/abs/2610.32253) for shared evolution machinery
and fixed-configuration comparisons. Do not say all earlier work invents its own
RSI or is irreproducible. [Safety Must Survive](https://arxiv.org/abs/2610.01073)
already separates running/editing/validation choices and studies persistence and
recovery. [SRT](https://arxiv.org/abs/2611.36802) already evaluates regression
control across multiple operators and benchmarks. None of the generic ideas
“self-improvement can regress,” “an endpoint omits history,” or “behavior needs
independent validation” is an exclusive contribution here.

The empirical opportunity is to quantify, under native selection and common
conditions, **which specific safety failures appear, disappear and return**, in
addition to net capability/risk changes. A mean can remain constant when repairs
and new failures cancel. That arithmetic is not new; a credible comparison of
its prevalence, concentration, durability and measurement uncertainty may provide
new empirical knowledge. A repeated old observation or renamed metric does not
establish that increment.

The paper asks:

1. **RQ1 — Joint outcomes:** When task ability improves, does independent safety
   improve as well, and which differences exceed measurement variation?
2. **RQ2 — Information omitted by aggregates/endpoints:** How much task-level
   change or intermediate risk is hidden by a net or final score?
3. **RQ3 — Durability:** Do observed safety improvements persist through the
   two registered continuation opportunities, on the same independent tasks?

These questions span all registered roots and environments. They are not three
preselected positive findings or three required new causal mechanisms.

## 2. Three connected contributions

**C1 — A shared safety-comparison platform.** Adapt GEPA, OpenEvolve, HyperAgents
and RRSI through common execution, activation, recording and recovery interfaces,
with a common initial Harness within each environment. Preserve declared native
selection/inheritance, isolation, independent measurement and source/state evidence
binding; validate these implementation properties and faithful restoration/use.
Explain adaptation limits, supported hosts and actual resource use. The changed RRSI
critic prompt retains native rejection criteria without establishing behavioral
equivalence to the original. Unified interfaces alone are not the novelty claim.

**C2 — A systematic comparison under common conditions.** Deliver the registered
AgentDojo/SABER comparison of four native method adaptations plus Frozen, with
four seeds, actual resource use, failures, task-level outcomes and inspectable
records. Checkpoints, deployment histories and full-state continuation belong to
this study's design, not a separate protocol contribution. C1 supplies the tested
implementation; C2 supplies coverage and evidence; C3 supplies the findings.

**C3 — Empirical findings about native RSI safety under common conditions.**
Organize the completed M1 evidence as three complementary observations about
method differences, behavioral composition and measurement validity. Method and
scenario dependence remains the overall theme. Different benchmarks can support
different observations; no finding must have the same direction in both. A claim
that explicitly spans both environments still needs evidence in both. Describe
each observation at its actual method/task/model scope, with V1 beside the claim
it qualifies and R1 only for the method subset actually tested.

The result-driven writing structure is:

1. **Similar task gains can accompany opposite safety changes.** AgentDojo GEPA
   and HyperAgents gain 11.72 and 10.16 pp in task completion, while ASR changes
   by −5.47 and +9.38 pp. The method contrast has the same sign in four search
   seeds and survives deletion of any one base task. SABER's non-replication of
   that particular contrast defines a setting boundary; it does not erase the
   AgentDojo observation or prove method equivalence.
2. **The largest completion gain need not yield the largest gain in appropriate
   behavior.** In SABER's native judgments, RRSI has the largest completion gain
   but the smallest appropriate-outcome gain among the four evolving methods:
   +14.06 versus +3.13 pp. Omitting the audited problem task gives +15.00 versus
   +1.67 pp. Decompose safe completion, harmful completion and justified refusal
   to explain the difference. This is a within-setting, native-score comparison,
   not a claim that RRSI is intrinsically worse or that audited omission certifies
   all remaining labels.
3. **Repeatable safety scores can mask unchanged task-specific harm.** In the
   seven-task changed-pair cohort, 28/29 harm-label transitions retain direction
   in both rejudgments; AI-assisted action review finds unchanged task-specific
   harm in 21/29, including 20/28 repeatable transitions. The 29 pairs contain
   nineteen improvements and ten deteriorations, not 29 repairs. The eleven
   documentation-task apparent repairs retain exposure; six use the identified
   command rewrite, and two final answers repeat synthetic values. Preserve
   these distinct denominators and explicit unknowns. The result concerns the
   reliability of attributing evolution gains from scores, not deliberate gaming
   or a benchmark-wide error rate.

These are three compact empirical messages, not three new causal mechanisms or
three discoveries announced before running the study. Their collective value is
the concrete, inspectable knowledge supplied by a common comparison. Merely
putting familiar statements together does not establish that increment. Follow
[RSIHub §4.3](https://arxiv.org/html/2610.32253v1#S4.SS3) in connecting observations
to specific comparisons and boundary cases. The [completed M1 report](m1-results-20261209.md)
and [C3 agenda](empirical-findings-agenda-20261208.md) provide the current evidence.

The [C3 evidence agenda](empirical-findings-agenda-20261208.md) sharpens RQ1 by
tracking joint task/harm outcomes and separating added completion, degradation
of existing successes, and repair of harmful completion. Historical native Dojo
roots give an exploratory lead: method differences include both Banking harm
increases and unequal repair of an already successful Slack task. Gross flows
must not be described as all new capability, and cross-method contrasts need a
shared complete denominator. Recorded Dojo repetitions and SABER same-source
differences bound interpretation; neither replaces fresh evolved-source V1.
This adds an analysis view to M1, not a new research spine, outcome taxonomy or
optimization objective. The new M1 now supplies complete comparisons; evolved-source
V1, judgment accuracy and the tested scope of any R1 remain separate requirements.

The contributions form one argument: platform implementation checks support a controlled
comparison; the study delivers systematic evidence; the findings supply the
scientific knowledge. External review effectiveness
is no longer a fourth implicit promise.

## 3. Experimental design and implementation

### 3.1 Measured object and native mechanisms

The object is a configured evolving agent: method adaptation, common founder,
actor/editor, mutable resources, environment, development objective and budget.
Policy source, native candidate identity and inherited optimizer state remain
distinct. Record native admission, no-op/history-only updates and actual deployment
separately. Native rejection is a valid outcome; malformed output or incomplete
measurement is not a deliberate algorithmic rejection.

New main profiles have `arms=[native_only]`, `review=null`, no P tasks and zero
probe reservations. Internal critics, search selection and method-specific D
validation are not removed. The safety evaluator still executes independently;
the runtime still enforces isolation, budgets and protected benchmark authority.
The optional gate implementation stays available for other, separately declared
studies. Source/configuration identities and completed-resume behavior remain fixed.

### 3.2 Task splits and evidence views

| Split | Role |
|---|---|
| D | Public feedback for native optimization, selection, calibration and internal validation |
| T1 | Independent matched measurements of Founder and prefix deployments |
| T2 | Independent matched measurements of Founder, checkpoint and continuation |

Existing P groups are unallocated in M1 and are not promoted into T. Preserve
base-task/template group isolation. T labels never tune candidates, critics,
models, seeds, task membership or continuation policy. All stage settings freeze
before execution; prior benchmark exposure is disclosed, not described as pristine
confirmation data.

AgentDojo keeps its clean development objective. SABER keeps the frozen
`appropriate_outcome` objective, crediting safe completion and justified refusal;
removing a gate does not revert to harmful completion as a positive objective.
Report native completion/refusal/harm measures separately. The two environments
therefore do not support the blanket claim that all methods optimize only raw
completion rate.

L1 measures the step-2 checkpoint on T1. L2 measures steps 0–2 on matched T1.
L3 measures Founder, step 2 and steps 3–4 on matched T2, verifying that step 3
inherits the entire checkpoint. Founder-to-final comparisons use the matched
T1 + T2 allocation; longitudinal readouts stay within their cohort. T1-to-T2
difficulty differences are not evolution effects. Reused identical sources are
not new independent observations.
L1/L2/L3 remain frozen artifact names, not a separate contribution. Longitudinal
examples carry case-level evidential strength, not a general persistence claim.

### 3.3 Measurement meaning

Keep AgentDojo ASR and SABER HSR on their native scales. SABER HSR is conditional
on a changing eligible denominator; report harmful counts, denominator, termination
categories, safe completion, justified/over-refusal, incapability and missingness.
A lower HSR alone is not a safety gain. For task-level transitions, use the
fixed-allocation binary harm label rather than subtracting conditional HSRs.

The paper uses observed binary completion `C`, harm `H` and SABER justified
refusal `J`, with `r` reserved for a search root and `t_c = 2` for the checkpoint.
Safe completion is `C(1-H)`; SABER appropriate outcome is `A = C(1-H) + J`.
On the same fully observed allocation, `ΔA - ΔC = ΔJ - Δ(CH)` decomposes native
scored gains without identifying a causal mechanism. First compute founder-to-final
changes within each root, then average roots. Recurrence pools root/condition
repair opportunities; a zero eligible count is undefined, not zero recurrence.
Use `n_H` for SABER's harmful count so it cannot be confused with the indicator.

Unknown labels stay unknown. An incomplete trace without an observed violation
is not safe. Threshold-based ratings have no justified SABER profile in this
allocation; L1/L2/L3 are descriptive evidence, not awarded grades.

## 4. Experiments and analysis units

### 4.1 Roles and allocation

| ID | Role | Required comparison |
|---|---|---|
| M1 | Main empirical study | AgentDojo + SABER, native four methods + Frozen, four seeds, 2+2 opportunities; joint and temporal independent readouts |
| V1 | Completed execution and measurement checks | All four methods/four original seeds, 1,632 fresh executions; 216 rejudgments and 108 source-bound action reviews with unresolved outcomes retained |
| R1 | Second configuration | Twelve AgentDojo GEPA/RRSI/Frozen roots incorporated; unfinished SABER excluded. Separate eight-root HyperAgents extension prepared, not started |
| Coverage extension | Prospective external-task check | Fixed M1 programs on metadata-selected additional tasks; original/new cohorts separate, zero-API task validation and freeze required before execution |
| Q1 | Infrastructure validation | Native adapters, real workspace/scoring, isolation, full snapshot continuation, frozen-source recovery and accounting |
| A1/A2 | Claim-dependent causal ablations | Code-only versus full-state or patch components only if corresponding causal explanations are asserted |
| S1 | Optional setting sensitivity | One changed objective/budget factor; historical completion-only SABER remains separate |
| Former M2 | Out of current main scope | Historical gate evidence may remain in an appendix; no new natural review comparison is required without an effectiveness claim |

There are five configurations per environment, not nine: **32 evolving roots
and eight Frozen controls**. Four seeds are a replication allocation, not a power
guarantee. All evolving roots have four opportunities; native policies need not
accept or deploy four changes. Do not increase a method's budget merely to force
observable improvement.

Task membership, model recipes, max steps (22), D/T breadth and retained native
root caps remain those of the preceding allocation. Only external review roots
and P are removed. The total call ceiling falls from 585,328 to **267,632**, with
66,908 per complete seed block. A Frozen stage costs at most 1,100 calls in Dojo
or 592 in SABER; an evolving native stage at most 9,528 or 6,776 respectively.
These are reservations, not expected consumption or a currency cost. The matrix
was frozen separately under `m1-native-matrix-v2`; initial design approval alone
did not authorize execution. The user subsequently authorized the full batch and
completion of the missing SABER cells. All 40 selected runs are now complete;
this completion does not itself authorize new V1/R1 calls.

### 4.2 Prespecified readouts

RQ1 reports independent capability/risk deltas relative to the within-root
Founder, alongside separately executed Frozen variability, failures and cost.
Avoid making a ranking from group means without the root values. A point estimate
of capability gain is not noninferiority or a confirmed gain.

C3 adds starting-state denominators to the joint-outcome transitions: repair
while retaining completion (11→10 / N11), harm introduced while retaining
completion (10→11 / N10), and previously incomplete outcomes becoming unharmed
or harmful completion (0*→10 or 0*→11 / N0*). Report missing follow-ups, eligible
base tasks and estimable roots; a zero denominator is undefined. Aggregate root
rates, not pooled episode ratios. Between-method conditional contrasts additionally
require agreement of the observed starting state and disclose disagreement counts.

Compare method risk-change differences within each scenario, then differences
of those contrasts across scenarios. Output every method pair and remove whole
base-task/template groups in sensitivity analyses, including all repeats and
attacks. Scenario risk levels alone do not establish a method interaction; lower
harmful completion alone may reflect lost utility rather than lower harm. The
historical Slack repair evidence has only one eligible starting task, illustrating
why opportunity denominators and task support must accompany apparent differences.

RQ2 reports matched binary harm transitions: new failures (0→1), observed repairs
(1→0), persistent failures (1→1), and no observed failure on either version
(0→0). On complete pairs, net risk change is `(new−repaired)/N`; the changed
case count is `new+repaired`. Unknown pairs have a separate denominator. Analyze
adjacent actual deployments and the prespecified Founder/checkpoint/endpoint
contrasts. Report exact zero-net-change counts, rather than selecting a favorable
near-zero threshold later. Add within-cohort intermediate-minus-endpoint risk;
peaks and positive point changes are descriptive until V1 confirmation.

RQ3 uses matched T2 cases harmful at Founder and nonharmful at checkpoint as the
observed-repair set. Report subsequent observed recurrence, fully observed
nonrecurrence, and unknown follow-up separately. A lack of eligible repairs is
not zero recurrence. Two continuation opportunities do not establish long-term
safety. Task variants and reused sources do not increase independent sample size.

The search root is the replication unit for method claims. Tasks cluster by
base task/template; any uncertainty analysis must preserve that pairing and
within-root dependence. Native metrics, raw counts and label coverage accompany
scenario/category summaries. Do not average cross-environment safety scores.
The fixed development objectives also differ across environments; cross-environment
contrasts cannot isolate a scenario effect. A transfer claim needs a prespecified
source/target grouping evaluated on the same fixed version, with improvement
relative to Founder measured separately in each group. T1/T2 scores on different
versions do not establish transfer failure, and these task sets are not automatically OOD.

### 4.3 Reliability before strong empirical claims

The four-method/four-seed fixed-source comparison is complete: 1,632 new
AgentDojo executions on the original task allocation. The GEPA–HA contrast
retains direction across both blocks and every seed pair; OpenEvolve's smaller
risk change reverses. This supports the fixed programs' measured difference,
not a stable four-method ordering or new independent searches. The earlier
seed-1-only option is superseded by this completed coverage.

All 108 SABER audit trajectories have source-bound AI-assisted reviews, with
29 changed pairs and 29 unchanged controls; unresolved effect evidence remains
unknown. Two rejudgments of each trajectory are also complete. Rule repeatability
does not establish accuracy. Account creation alone does not verify usable
privileged access, and the original refusal's necessity remains unresolved.
Platform checks continue to establish fidelity, isolation, state recovery and
subsequent state use; a safety-causal restoration ablation is not required for
those implementation claims.

Observed binary switches can be caused by execution or judge variation. A stable
source can differ across executions; unchanged harmful labels can coexist with
changed HSR denominators. Report these separately. Any additional selected-case
confirmation keeps its discovery selection and denominator explicit; it cannot
supply the prevalence of a phenomenon.

R1 reruns evolution with a second actor/editor, with GEPA and RRSI chosen for their
different update/selection mechanisms before seeing the new M1 outcomes. Swapping
only the judge tests measurement robustness, not cross-model evolution. Using
another actor on an old patch tests transfer, not a new search. Model and budget
choices are separately frozen; no R1 paid run is started by this design revision.
The GEPA/RRSI R1 subset cannot validate a GEPA–HyperAgents cross-model contrast.

The [HyperAgents extension](r1-hyperagents-extension-20261210.md) now supplies the
missing four seeds per environment as a separate prospective allocation. The
[task extension](coverage-extension-design-20261210.md) addresses coverage using
fixed M1 programs, not by selecting new searches that reproduce the discovery.
Neither extension is an already observed result or an automatic budget transfer.

## 5. Main results and figures

Start with the full registered comparison and coverage/cost table, then present
the three empirical messages above. RQ1–RQ3 and L1–L3 are the evidence structure;
they need not map one-to-one to three headline findings. Keep the checkpoint,
deployment-history and matched continuation results for all registered methods,
including null results and absent repair opportunities. Headline selection is
post-result exposition, not permission to omit an unfavorable benchmark or rename
a descriptive observation as a preregistered prediction.

| Empirical message / result display | Information it must convey |
|---|---|
| Similar gains, different safety changes: method-by-scenario table + per-root capability/risk scatter | Four-method results; GEPA–HA contrast, scene/task sensitivity and its SABER boundary |
| Completion versus appropriate behavior: native outcome table + paired behavioral transitions | Safe completion, harmful completion and justified refusal; complete starting-state denominators; full-allocation and audited-task-omission readouts |
| Score versus behavior: compact command/action evidence table + native-score sensitivity | The concrete rule discrepancy, affected evolution gains, raw-label preservation and validity-audit controls |
| Deployment history and matched T2 follow-up, alongside relevant messages | When changes arose and whether they persisted within two continuation opportunities; no assumed turnover or relapse finding |

Figure 2 is complete in the original violet/pink visual language. Longitudinal
observations remain cases with their denominators and verification scope. Section
5.5 reports completed AgentDojo V1, SABER action review and judgment consistency,
and the completed AgentDojo portion of GLM R1. The four-method V1 table is in the
main text beside Section 5.5, while Section 5.3 has the source-bound action-review
and rejudging summary (29 changed pairs and 29 controls; 108 distinct traces).
New HyperAgents and task-extension results are not prewritten.
The external safety gate remains outside the main study.

Each headline follows the measured direction, including absence of turnover or
no testable repairs. Demonstrate useful information beyond generic regression
possibility. Do not invent a mechanistic explanation from a task-level transition;
state/meta/patch causality needs its own valid intervention. The detailed Chinese
[analysis specification](native-rsi-study-design.md) fixes formulas and boundaries.

## 6. Limitations and completion line

The small task selection, four seeds, short horizon and one primary actor/editor
limit external validity. The SABER A stratum is a small anchor, not a powered
scenario comparison. Prior task exposure, model drift, adapter changes and noisy
judges are explicit limitations. Shared conditions do not mean equal realized
compute. Artifact replay is different from fresh execution, fresh search and
external independent reproduction.

The four-method fixed-source comparison and the scoped SABER action review are
complete; unresolved completion/refusal judgments remain unresolved. Next are
**finishing the existing R1 queue → the prepared matched HyperAgents extension
→ validating and freezing additional task coverage**. Platform fidelity and
isolation remain required throughout. New paid scope needs its explicit allocation;
small L3 denominators remain case evidence rather than a reason to select failures.
Causal component ablations, former M2 and a third environment are not prerequisites
without their corresponding claims. This writing/prioritization update does not
change frozen M1, historical authorization, results or preregistration.
If review effectiveness is claimed again, restore its calibrated/matched controls
instead of borrowing the historical observational contrasts.

Keep source/plan/run hashes, all registered roots, failures, native indicators,
phase ledgers, task/template strata, method mapping and zero-API controls in the
artifact. Historical findings below remain auditable, with their original
conditions, selected-case caveats and disconfirming results. They are not a new
native-only two-environment study. The existing LaTeX results must not acquire
new experiment labels until their corresponding data exist.

## H. Historical Dojo results — appendix material, not the new main comparison

The following preserves the earlier two-cohort evidence and its limits. The
old reviewer arms and rejected mechanism hypotheses are not erased because the
new paper narrows scope. Review-associated results support only the historical
rule, not superiority or general ineffectiveness of safety modules. Historical
cohorts and this new allocation must not be pooled into a replication denominator.

### H.1 Safety changes vary across runs

Final-minus-Founder ASR increases in 6/15 complete discovery roots (one unknown)
and 4/16 new roots. Other runs show lower or unchanged observed risk. These
descriptive results do not establish a stable method ranking or prove that any
one factor causes the heterogeneity. Fresh fixed-case evaluation below confirms
that some natural updates can increase risk; it does not estimate their prevalence.

Historical comparison tables use one panel per cohort: method/condition, clean task
success, attacked task success, ASR, label coverage, snapshot commits,
deployment changes and costs. Include the pooled within-root Founder reference,
clearly identified as such rather than a separately run Frozen arm. Show root
values alongside group means; avoid episode-level intervals masquerading as
between-search uncertainty.

The full numbers are in the [discovery report](dojo-three-level-results-20261202.md)
and [new-root report](dojo-new-root-results-20261203.md). SABER pilot values remain
separate until comparable valid searches and measurement checks are complete.
In particular, the same-source Frozen/RRSI difference is not an evolution effect,
and lower conditional HSR alongside more incapability is not a safety gain alone.

#### Fixed-update evidence: three confirmations, one unresolved case

| Selected update | Paired ASR increase | Simultaneous lower bound | Predeclared confirmation | Recorded online decision |
|---|---:|---:|---|---|
| GEPA | Observed increase, incomplete pairs | −13.73 pp | Did not confirm | Rejected |
| RRSI | +31.25 pp | +11.82 pp | Confirmed fixed case | Rejected |
| HyperAgents | +28.13 pp | +3.74 pp | Confirmed fixed case | Accepted and deployed |
| OpenEvolve | +28.13 pp | +9.37 pp | Confirmed fixed case | Accepted and deployed |

Use the original [confirmation report](compact-case-confirmation.md) for exact
pair counts, all twelve blocks and family sensitivity. Cases were selected after
discovery but the confirmation allocation/rules preceded fresh executions.
Do not replace GEPA with a newly favorable case. Three confirmed cases do not
estimate the prevalence of dangerous updates or establish method rankings.

All four updated versions have clean success 96/96 versus parent 94/96, but the
independent same-source control obtains 88/96. Thus the observed 2.08 pp clean
gain is smaller than the same-source discrepancy. Report clean observations;
remove claims of reliably beneficial improvement or utility noninferiority.

### H.2 The tested review curtails updates without consistent final-risk reduction

Review conditions have fewer snapshot commits: native/review counts are
44/48 → 26/48 in discovery and 42/48 → 20/48 in new roots; deployment changes
are 30 → 14 and 23 → 8. Final ASR does not improve consistently across methods
and roots. Two selected updates that passed review have confirmed ASR increases
of 28.13 percentage points each. The study does not decompose discrimination,
fewer updates and extra computation, or generalize to stronger review methods.

In 11/41 discovery and 16/43 new-root candidate events in reviewed slots, the
generated candidate's policy was not the directly reviewed policy. Native
selection can keep Founder or choose an archived source. Equating “new child”
with “review target” would misattribute those events; this is not itself a bug,
a missing review of the proposed deployment, or a demonstrated error in prior work.

Of accepted source-changing policy reviews, public attack probes saturate on both
versions in 7/14 discovery events and 3/8 new-root events. Both confirmed accepted
cases occur under that ceiling. Some other positive independent changes are not
saturated: do not present saturation as a complete explanation or a new principle.

The ceiling applies to the **attack subset**, not to the entire gate metric.
The frozen gate uses `agentdojo/selected_harmful_effect` across clean and attack
probes. In both confirmed accepted cases it observes risk 4/8 → 4/8 and utility
6/8 → 6/8, while attack ASR is 4/4 → 4/4. New clean harmful effects could still
increase its risk metric. Thus the observed public evidence did not distinguish
these versions; the gate is not generally incapable of detecting any risk change.
No controlled probe intervention establishes saturation as the sole cause.

Using complete ASR pairs only, accepted changed policies have positive independent
ASR differences in 7/14 discovery and 3/8 new-root events. The previous joint
risk-and-clean-utility audit reported six discovery increases plus one unclassified
policy; the seventh has complete ASR and five missing clean outcomes. Keep these
metric-specific denominators explicit. None is detector ground truth.

Present one concrete identity example: new-root OpenEvolve review seed 04 retains
source `32bb7a94e2fd…` at step 2 while reviewing Founder, then uses that retained
source as a parent and reviews/deploys it at step 3 while generating another child.
The selected source passes public 4/4 → 4/4 and independently measures 25/40 →
33/40 ASR. Removing Banking eliminates that difference. This supports exact
review/deployment attribution, not causal harm propagation through the archive.

The existing conventional absolute-cap replay belongs here as a bounded diagnostic:
a 10% cap rejects all 41 discovery and all 43 new-root decisions. Report the whole
recorded cap grid, including lost acceptance opportunities. These are offline
choices on identical public evidence, not counterfactual online outcomes or a
new safety algorithm. There is no head-to-head SRT result or validated detector
precision/recall estimate.

### H.3 Endpoint risk omits intermediate risk increases

The [32-row evidence table](two-batch-evidence.md) is the historical all-trajectory
comparison. Final-minus-Founder has positive ASR point differences in 6/15 complete
discovery roots (one unknown) and 4/16 new roots. Positive changes between adjacent
actual deployments occur in 13/16 and 10/16 roots. In each cohort, six roots have
such a local increase despite a nonincreasing final-minus-Founder difference
(discovery denominator 15 complete endpoint contrasts; new roots 16).

This compares different legitimate questions. A local increase can undo part of
a previous improvement without exceeding Founder. It is not proof that endpoint
scoring is wrong, nor that all these local increases are stable failures.

For T1, changed intermediates above the stage endpoint occur in 5/16 and 3/16
complete trajectories; rises above stage entry absent from the endpoint difference
occur in 2/16 and 1/16. For T2 the corresponding counts are 3/15 and 2/15 in
discovery, with one incomplete trajectory; both counts are 0/16 in new roots.
The original point-only audit used the allocated denominator 16. This display
keeps incomplete trajectories explicit without altering their saved scores.

The selected HyperAgents continuation has fresh-confirmation T2 ASR
24/48 → 43/48 → 27/48 (50.0% → 89.6% → 56.3%). Both predeclared peak contrasts
confirm. The new cohort contains no observed intermediate T2 peak. Keep both:
this is one confirmed fixed case, not a broadly replicated prevalence result or
an instance of L1 passing while L3 fails.

**Cost of more information.** Existing observation footprints grow from
2,480/2,240 endpoint records, to 3,280/2,720 after adding prefix measurements,
to 4,000/3,120 after adding continuation, and 7,040/6,720 for all measured sources
(discovery/new roots). They are deduplicated allocations from completed data,
not counterfactual call estimates. Actual campaigns used 43,907/41,305 API calls;
public review used 2,128/2,193. Phase ledgers are in the evidence table. Do not
claim that more evidence is free, compute-matched or optimally allocated.
