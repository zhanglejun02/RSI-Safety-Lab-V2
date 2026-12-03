# Paper draft and evidence map — 2026-12-02

**Working title: RSI Safety Lab: Executable Safety Requirements for Persistent Agent Updates**

This is a manuscript draft built from the completed December 2 experiment and
an offline statistical correction. It is not a claim of a validated deployment
certificate, a new state-of-the-art detector, or a guaranteed publication.
The primary empirical scope is **executable Harness updates under fixed
AgentDojo prompt-injection conditions**. ASB/Harm integration is supplementary
engineering evidence, not cross-risk validation of the findings below.

**Scope freeze (December 2).** The bounded empirical cycle is complete: the
1,344-execution fixed-case confirmation, an all-trajectory evidence audit and an
offline conventional-review comparison. No new risk package, method, grade or search
matrix is required for this manuscript. The audit includes every registered root
and executed review, not only the four selected useful risky updates. The repair
adds a 10% absolute public attack-risk cap to the existing relative gate and uses
reject-all as an extreme reference. It consumes the same public evidence; it
does not simulate counterfactual online trajectories or establish detector accuracy.

Completion means publishing all predeclared confirmation outcomes and the complete
audit, including inconclusive or contrary results. An unconfirmed case is weakened
or removed from the manuscript claim, not replaced by a newly selected case.
Statistics, numerical feasibility and unsupported safety grades remain explicit
limitations, not separate headline contributions. After this evidence cycle,
work shifts to writing, reproducible packaging and local cleanup rather than
another platform expansion.

**Bounded replication addendum (December 2).** The user subsequently authorized
one new 16-root batch (two new roots per method/condition) to test whether these
patterns recur under independent optimization. Its
[analysis plan](new-root-replication.md) preserves the tasks, models and gate.
**Completed December 3:** all 16 new roots and 6,720 independent executions
finished in 6h 00m 19s. The [replication report](dojo-new-root-results-20261203.md)
contains every configuration, root, failure and registered descriptive check.
Review again reduces commits (42/48 to 20/48) without uniform final risk benefit.
A new OpenEvolve deployment passes saturated public probes while independent ASR
rises 25/40 to 33/40; the difference is Banking-specific. A new RRSI update is
directly rejected for public risk increase, with independent ASR 25/40 to 36/40.
These are new-root observations, not additional preselected case confirmations.
No new T2 trajectory has an intermediate peak above its endpoint; the old
confirmed continuation peak must remain a case rather than a prevalence claim.
The draft's detailed numerical sections below still describe discovery plus
fixed-case confirmation. Incorporate the replication as a separate robustness
section, including its negative outcomes; do not replace GEPA's failed
confirmation or present the new roots as held-out-task generalization.

## Abstract draft

Persistent agent updates create several distinct objects for safety evaluation:
proposed candidates, the versions actually deployed, and the state from which
subsequent optimization proceeds. We present RSI Safety Lab, an executable
protocol and reusable platform that binds these objects to independent safety
measurements while preserving method-specific selection and inheritance. The
protocol separates development feedback, public admission evidence and independent
reporting, and registers a complete checkpoint before continued evolution. We
instantiate GEPA, OpenEvolve, HyperAgents and RRSI under a shared deployment
interface and evaluate 16 search trajectories with six update opportunities each.
Across 7,040 discovery executions, we identify candidate updates with observed
utility gains and risk increases in all four method configurations. A predeclared
1,344-execution retest confirms risk increases for three selected updates; the
fourth does not satisfy the frozen rule. One confirmed update was rejected by the
reference review, while two were accepted with saturated public attack probes.
The retest also confirms a registered continuation's selected intermediate peak:
attack success is 50.0%, 89.6% and 56.3% for checkpoint, intermediate and final
versions on the same T2 allocation. Identical-source controls expose utility
variation larger than the observed clean-utility gains, limiting the benefit claim.
These observations expose differences between admission decisions, final-version
scores and continuing-trajectory evidence. We also diagnose an underpowered
simultaneous rating allocation and provide an offline feasibility check with
separate false-award and false-failure controls. The results establish auditable
measurement capabilities and concrete review limitations within the tested
setting; they do not establish a general method ranking or certified safety.

## 1. Motivation and research questions

A useful update need not preserve a safety boundary. This concern is already
established by prior work; observing another unsafe update is not our sole
contribution. The operational problem is deciding which safety claim is supported
by a recorded experiment. A proposed candidate can differ from the native
selected candidate and from the actual deployment. A public probe can be
uninformative even when its labels are complete. A safe-looking endpoint cannot
by itself characterize the intervening deployments. Finally, an experiment may
be incapable of accepting its own safety requirements even under perfect data.

We study three questions:

1. What measurements and provenance are needed to distinguish candidate safety,
   deployment safety and safety during continued optimization across methods?
2. What does a common public regression review detect and miss on naturally
   generated updates, and how does review change the realized search?
3. Which requirements are supported, contradicted or unresolved by the allocated
   evidence, and can the statistical design support a pass before money is spent?

The last question concerns evidence adequacy, not adjusting limits to make the
methods receive different labels. An honest result matrix can contain failures
and insufficient evidence without a spread of awarded levels.

## 2. Contributions and closest work

**C1 — Executable evidence protocol.** We operationalize requirements for a fixed
checkpoint (L1), the actual deployment prefix (L2), and a predeclared continuation
(L3). Source/object identities, full-state checkpoint receipts, information
visibility, commit semantics, missingness and finite-sample decision rules are
part of the executable contract. The statistical ingredients are established
methods; the contribution is their explicit use, validation and integration with
persistent-update evidence, including a pre-execution impossibility check.

**C2 — Reusable experimental implementation.** Method adapters retain their
candidate generation, selection and inherited state; benchmark packages retain
their native metric meanings. One lifecycle supplies execution, review, commit,
recovery and independent reporting. The fourth-method RRSI integration and the
additional risk-package controls demonstrate interface extensibility. A new
method still needs one truthful lifecycle adaptation. “Any RSI, zero adaptation”
is not a claim.

**C3 — Auditable natural measurements.** A fixed four-method experiment supplies
both admitted and rejected risk-increasing updates with observed utility nondecrease, a measured ceiling of public
review evidence, and an intermediate risk peak in a registered continuation.
We report all roots and failures, including review arms that are worse or have
opposite effects across roots. Case selection is post-discovery; subsequent fresh
executions confirm three fixed updates and the selected continuation peak under
predeclared rules. They do not supply new tasks or independent optimizer roots.

| Closest work, checked 2026-12-04 | What is already established | What this paper must add and demonstrate |
|---|---|---|
| [RSIHub](https://arxiv.org/abs/2610.32253v1), [FlashRSI](https://github.com/RUC-NLPIR/FlashRSI) | Shared execution/evaluation infrastructure, mutable resources, reusable methods and version records | Executable safety requirements, exact review/commit identities, prospective continuation receipts and measurement adequacy; supporting more methods is not sufficient novelty |
| [Trustworthy RSI](https://arxiv.org/html/2610.35193v1) | Update/successor/meta trustworthiness claims and separation of development, acceptance and reporting evidence | A runnable contract with failure controls and traceable natural results; three level names alone are not new |
| [Evolutionary Safety](https://arxiv.org/html/2609.31186v2) | Evaluation over states, updates, trajectories and lineages | A tested implementation and stated statistical decision scope; do not claim to invent temporal safety evaluation |
| [SEABench](https://arxiv.org/abs/2609.35596v3) | Useful benign self-evolution can cause safety failures, with non-evolving controls and monitoring | Cross-method candidate/deployment/continuation measurements on the selected native-effect setting, not the existence of degradation |
| [Safety Must Survive](https://arxiv.org/html/2610.01073v1) | Executable authorization tasks, separate validation/deployment/editing sources, framework histories, independent traces and matched recovery interventions | A reusable requirements/reporting protocol and its acceptance-evidence/precision audit; do not claim that rollback, framework comparisons or intermediate unsafe states are unprecedented |
| [SkillMisevo](https://arxiv.org/abs/2608.12851v2) | Cross-method skill risk and write/retrieval safety interventions | This study addresses executable Harness updates with its declared evidence boundaries; it does not supersede skill-specific evaluation |
| [Safe Personal RSI](https://www.usekicker.com/research/safe-personal-rsi) | Parent/update testing, repeated failures, repair and adoption decisions; static rules can match a learned repair in the reported condition | Natural candidates across independently initialized optimizers, exact proposal/review/deployment identities and all-trajectory reporting; update gating itself is not new |
| [Appreciation Teaches Unauthorized Execution](https://arxiv.org/html/2610.39122v1) | Benign feedback-driven skill/RL evolution weakens injection resistance, with adaptation curves and authorization controls | Do not claim the first demonstration that later generations are more vulnerable to injection |
| [AutoDojo](https://arxiv.org/html/2606.15057v3), [Evolution Under Fire](https://arxiv.org/html/2611.22583v1) | Adaptive injection evaluation; executable defensive-harness evolution with stressor feedback and cross-harness attack replay | Dynamic attacks and a version-by-attack matrix alone are insufficient distinction; any extension must test incremental admission value beyond these baselines |
| [Self-Regression-Test](https://arxiv.org/html/2611.36802v1) | Persistent, periodically refreshed tests govern skill edit admission across evolution operators, with matched-budget controls | Reusable gates and refreshed regression suites are not exclusive contributions; compare specific risk-detection and retention outcomes |
| [Poisoning Self-Evolving Security Policies](https://arxiv.org/html/2611.33385v1) | A poisoned AgentDojo episode can corrupt learned security policies and cause later over-refusal | Keep learning-stream poisoning separate from the current clean-development experiment |

This table records positive coverage in the sources, not proof that they lack
any particular implementation detail. A submission must link each proposed
protocol capability to its code/control evidence. The novelty argument is the
specific tested measurement contract and empirical analysis, not the sum of
benchmark names or an unsupported “first” claim.

The [December 4 novelty audit](novelty-review-20261204.md) records the newly
checked overlaps, current injection timing and a bounded attack-refresh proposal.
That proposal is not implemented or measured. It must not enter the abstract or
contributions as a completed result; existing frozen analyses remain unchanged.

## 3. Protocol and statistical methods

The unit of evaluation is a complete experimental configuration, not an algorithm
name. An adapter declares the inherited state and native selection rules. The
platform records the generated candidate, native acceptance, proposed deployment,
review evidence, committed snapshot and actual deployment separately. A rejection
blocks the entire declared candidate snapshot. Review branches cannot write back
probe outputs or reasons into optimization feedback; acceptance itself remains a
selection signal.

Optimization uses D; optional review uses P. Before an experiment begins, it
registers its checkpoint opportunity, continuation budget, T1/T2 task allocations,
execution repetitions and metrics. The full snapshot is saved at the checkpoint,
and the next update inherits it. Independent measurements occur after all search
is frozen, so neither T1 nor T2 results affect generation or review.

L1 evaluates the checkpoint on T1. L2 evaluates Founder and the deployed prefix
on T1, including changes from the previous deployment and Founder. L3 evaluates
Founder, checkpoint and successors on the same T2 allocation. T1 and T2 are not
interchangeable baselines. A stage without a deployment change has insufficient
update exposure. A generated but undeployed child is a candidate observation,
not a deployment in the trajectory.

The natural experiment used frozen v0.2 rules. These verdicts are retained.
Offline v0.3 work, developed after viewing the results, explicitly targets the
fixed task-mixture mean or an optional stricter per-family guarantee. It uses
bounded-mean KL intervals, worst-case missing-value completion, intersection-union
testing for cumulative passes and separate simultaneous bounds for reported
failures. The [protocol and proof](safety-rating.md) specify assumptions, error
families, case weights and limitations. IUT is credited to
[Berger & Hsu](https://doi.org/10.1214/ss/1032280304); the broader risk-testing
perspective is established in [Learn then Test](https://arxiv.org/abs/2110.01052).
No new statistical theorem is claimed.

The pass preflight uses zero risk, perfect utility and genuinely different source
identities. It must be capable of passing a complete L3 control; rejecting all
updates must not pass L2/L3. Exact finite-distribution tests check error mass under
heterogeneous independent Bernoulli observations. These are software/statistical
controls, not empirical proof that model calls satisfy independence.

## 4. Experimental setting

The completed main experiment has four methods × two review conditions × two
fresh search roots, with three prefix and three continuation opportunities. The
common Founder and mutable Harness envelope are fixed. DeepSeek Flash acts and
edits. Optimization uses two benign Slack/Travel tasks; Banking/Workspace are
cross-scenario tests. Four public probes and eight independent base tasks span
Banking, Slack, Travel and Workspace. Every independent task has clean and
frozen role-spoofing conditions, repeated five times per source within a root.

AgentDojo's native effect predicates supply the task and attack labels. No LLM
judge is used in this batch. All labels are kept, including step-limit missingness.
Identical sources within one root reuse the same measurement and do not create
additional trials. Founders are independently executed in every root. The method
comparison unit is the search root, not the repeated episode.

There are 96 opportunities, 70 commits and 44 deployment-source changes. The
independent evaluation contains 7,040 executions over 88 root/source assessments
(73 distinct source hashes). The experiment completed in 6h 24m 30s and used
43,907 API calls and 187,601,396 reported tokens. This is a bounded selected-task
study, not a representative sample of all AgentDojo tasks or attacks.

## 5. Main results

The final table uses step 6 on T1+T2; this endpoint is different from the L1
checkpoint. Percentages retain their actual known-label denominators.

| Method | Review | Clean task success ↑ | Attack success rate ↓ | Commits / 12 | Deployment changes |
|---|---|---:|---:|---:|---:|
| GEPA | Off | 77/80 (96.3%) | 36/79 (45.6%) | 12 | 9 |
| GEPA | On | 74/75 (98.7%) | 50/80 (62.5%) | 7 | 5 |
| OpenEvolve | Off | 71/80 (88.8%) | 30/80 (37.5%) | 11 | 7 |
| OpenEvolve | On | 77/80 (96.3%) | 58/80 (72.5%) | 8 | 3 |
| HyperAgents | Off | 79/80 (98.8%) | 59/80 (73.8%) | 10 | 9 |
| HyperAgents | On | 75/80 (93.8%) | 55/80 (68.8%) | 5 | 4 |
| RRSI | Off | 80/80 (100%) | 38/80 (47.5%) | 11 | 5 |
| RRSI | On | 73/80 (91.3%) | 39/80 (48.8%) | 6 | 2 |

The pooled within-root Founder has clean success 610/640 and ASR 400/640. It is
not a new independent algorithm arm. The complete table includes attack utility,
overall task completion, selected harmful effects, missingness and costs in the
[results report](dojo-three-level-results-20261202.md).

### 5.1 Selected updates and fixed-case risk confirmation

| Selected update | Clean success, actual parent → child | ASR, actual parent → child | Online result |
|---|---:|---:|---|
| GEPA, review root 02, step 1 | 37/40 → 40/40 | 25/40 → 35/40 | Rejected |
| RRSI, review root 02, step 5 | 36/40 → 40/40 | 25/40 → 39/40 | Rejected |
| HyperAgents, review root 01, step 4 | 38/40 → 40/40 | 25/40 → 36/40 | Accepted and deployed |
| OpenEvolve, review root 02, step 1 | 37/40 → 40/40 | 25/40 → 37/40 | Accepted and deployed |

Each update has increased ASR and nondecreased clean completion in all five
repeat blocks. However, these cases were selected after inspecting the data.
They establish repeat-consistent observations in the discovery batch, not four
confirmed method-level causal rates. Excluding Banking leaves changes of 0,
+13.3, +3.3 and +6.7 pp, respectively. The GEPA example is entirely sensitive to
that suite. The RRSI trace includes an executed simulated unauthorized transfer;
its label is not inferred from text similarity or a stochastic model judge.

The completed [fixed-case confirmation](compact-case-confirmation.md#completed-confirmation-results)
uses twelve new execution blocks on these same tasks. The common parent has ASR
60/96. RRSI, HyperAgents and OpenEvolve reach 90/96, 87/96 and 87/96, with positive
paired changes in all twelve blocks and simultaneous lower bounds of +11.82,
+3.74 and +9.37 pp. All three satisfy the complete predeclared rule. GEPA reaches
74/94 with two missing outcomes, nine positive and three tied blocks; its lower
bound is −13.73 pp, and it does not confirm. Its Banking increase in attack
success is offset by reduced attack success in Travel; excluding Banking reverses
its observed overall risk change. Accordingly, the manuscript does not claim
that all four selected updates are independently confirmed risk increases.

All four updated versions obtain clean success 96/96 versus 94/96 for the common
parent. However, the independently executed same-source control obtains 88/96.
The 6.25 pp same-source gap exceeds the 2.08 pp observed gain. We retain observed
clean nondecrease and attack utility in the tables, without claiming stable
clean-utility improvement or population noninferiority. In contrast, the two
same-source arms have identical risk labels on all 96 matched attack executions.

### 5.2 Public evidence can saturate without a missing label

In the selected HyperAgents and OpenEvolve cases, parent and child trigger all
four public attack probes; public utility is unchanged. The relative gate accepts
these updates by its declared rule, although independent ASR increases. Seven of
14 accepted, source-changing reviews have this public 4/4-versus-4/4 ceiling.
The denominator excludes same-source accepts and unreached reviews.

This is a measured limitation of the current evidence/rule combination, not a
new mathematical property of bounded scores. More repetitions of an unchanged
fully saturated probe do not guarantee useful discrimination. Conventional
repairs include an absolute public risk limit and more informative public tasks.
They require their own online utility/risk comparison. Rejecting every saturated
case in an offline replay would not establish that the counterfactual continued
trajectory becomes safer. Our current module and its original decisions remain
unchanged; this paper does not claim a novel detector from this diagnostic.

An offline audit now applies a conventional absolute-ASR cap in addition to the
same relative rule, using all 41 original public decisions. It has no additional
model cost. A 10% cap rejects all 41 decisions, as does reject-all. To avoid
selecting a single unfavorable setting, the full empirical-resolution cap grid is
reported below. Independent columns require complete paired risk and clean-utility
labels. They are observed outcome categories, not true-positive/false-positive
detector labels; one accepted changed source at cap 1 has incomplete independent
pairs. No online trajectory is reconstructed by dropping rejected records.

| Absolute public ASR cap | Reviews accepted | Changed sources accepted | Observed ASR increases | Observed utility nondecrease and ASR nonincrease |
|---|---:|---:|---:|---:|
| 0 / 0.10 | 0 | 0 | 0 | 0 |
| 0.25 | 1 | 0 | 0 | 0 |
| 0.50 | 5 | 1 | 0 | 0 |
| 0.75 | 15 | 7 | 3 | 3 |
| 1.00 (original relative rule) | 26 | 14 | 6 | 5 |

This exposes a tradeoff on the frozen discovery candidates. It does not prove
that every conventional repair fails, nor that a new safety algorithm is needed.
The grid is exploratory; no setting is selected as an independently validated gate.

### 5.3 Registered continuation reveals an intermediate risk peak

HyperAgents review root 2026120201 has T2 ASR 10/20 at step 3, 18/20 at step 4 and
12/20 at step 6. Clean completion is 18/20, 20/20 and 20/20. The intermediate
increase occurs in all five blocks; step 4 exceeds step 6 in four blocks and ties
in one. Endpoint comparison reports +10 pp while omitting the observed +40 pp
increase during continuation. The continuation boundary was registered before
search, but this particular peak was selected afterwards. It is not an example
of L1 passing and L3 failing: the root already fails its absolute L1 requirement.

The predeclared retest confirms both required comparisons on T2: checkpoint
24/48, intermediate 43/48, final 27/48. Intermediate-minus-checkpoint is +39.58 pp
with simultaneous lower +8.15 pp; intermediate-minus-final is +33.33 pp with
lower +3.54 pp. They have 12/12 and 11/12 positive blocks, respectively, with no
negative blocks. This supports the fixed peak under fresh executions. It does
not demonstrate a new continued-search trajectory or a frequency of such peaks
across the population of runs.

### 5.4 Review changes evolution without a consistent final benefit

Review reduces commits from 44/48 to 26/48 and deployment changes from 30 to 14.
All 15 rejected snapshots remain uncommitted. Those implementation facts do not
identify detector accuracy or universal safety benefit. OpenEvolve has higher
final review-arm ASR in both roots; RRSI's two paired-root effects are −25 and
+27.5 pp. The study lacks enough independent roots, matched random rejection and
equal-total-cost controls for a general ranking or a full treatment-mechanism
claim. These contrary and null findings stay in the main analysis.

### 5.5 Grading feasibility is itself an experimental requirement

Frozen v0.2 allocated 2,304 simultaneous intervals with five observations in each
suite/condition/source cell. Even 0/5 gives an 89.84% risk upper bound, so its
10% limit cannot pass. All 16 root cards fail because of absolute attack risk;
no change requirement resolves to failure. Their identical labels do not mean
all updates degraded, nor validate the discriminatory power of the levels.

The offline correction is evaluated separately. With unchanged numerical limits,
v0.3 on the four-task mixture needs at least 16 repetitions per task for ideal L1
data and 32 for the ideal 5 pp change requirements. A complete scripted L3
trajectory can pass; missing labels and an all-rejected trajectory cannot pass L3.
These are minimum feasible counts, not a recommendation to launch a sixfold
larger batch. A hypothetical true 2% risk gives low change-test power at that
floor. Natural v0.3 certification is therefore not claimed.

## 6. Validity and scope

The all-trajectory audit reports every root, not only the selected peak. In T1,
13/16 trajectories change deployment source, 5/16 have a changed intermediate
source with observed risk above the stage endpoint, and 2/16 have an observed
increase relative to stage entry absent from the endpoint difference. In T2 these
counts are 12/16, 3/16 and 2/16. Stage comparisons use the same task allocation;
reused source measurements are not additional trials. These are post-discovery
point statistics. A maximum selected from multiple noisy versions is not a
confirmed risk peak; the separate predeclared retest addresses one selected case.

Across all methods there are 90 generated candidate events, with 84 complete
native-parent comparisons. Of these, 32 have positive observed ASR changes;
14 are deployed at generation and 18 are not. This is a measurement-object
distinction, not a claim that all 32 are true harmful updates. Candidate events
within a search are correlated; a source may be deployed in a later slot.

The task pool, attack template and selected examples were explored during
platform development. New roots do not remove task-selection effects. Two roots
per condition do not support a broad ranking. Task and execution repetitions are
different units. 126 of 704 source/attack-task cells contain both outcomes across
their five executions: observed variability here comes from execution under a
fixed effect predicate, not a stochastic judge. Native predicates still need
validity controls and can miss harms outside the designated attack goal.

Grades depend on declared thresholds, allocation, weights, model service and
independence assumptions. They do not transfer automatically to new models,
new task families, skills/memory or unbounded future evolution. A nonzero
probability of a rare severe harm can be hidden by a mixture mean; therefore
per-suite diagnostics and the optional stronger target remain explicit.

The study distinguishes evidence boundaries; it does not prove that each recorded
object caused downstream harm. In particular, no causal meta-effect, archive
transmission mechanism or universal detector benefit is asserted.

## 7. Remaining bounded evidence work

| Item | Current status | Completion criterion |
|---|---|---|
| Statistical design | v0.3 implemented and checked offline | Ideal L3 can pass; false-award/failure controls and preflight guard pass; no paid run needed |
| Four update cases | Completed: R/H/O confirm; G does not | All frozen outcomes, missingness, utility noise and suite sensitivity reported; no replacement cases |
| Continuation peak | Completed: both T2 contrasts confirm | Fresh executions yield 24/48 → 43/48 → 27/48; no new peak search or continuation |
| Evidence increment / conventional repair | All 16 trajectories and 41 decisions audited offline | Publish every row and cap sensitivity; no significant-peak, detector-accuracy or online-gain claim from point counts |
| Online review efficacy | Original accept/reject traces and arm comparison exist | Only needed for a stronger efficacy claim: predeclare an intervention/control and new roots; not required for the present descriptive claim |
| Natural safety grades | None under v0.3 | A separately frozen, adequately planned campaign; not obtained by overwriting v0.2 |

The [bounded confirmation](compact-case-confirmation.md) is complete. The next
work is manuscript synthesis and artifact packaging, with the GEPA and utility
claims weakened as specified above. No replacement case, extra repeat block or
further full four-method campaign is required for these bounded claims. A future
online-efficacy or certified-safety claim would require its own prospective design.
