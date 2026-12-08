# Paper outline and claim boundaries — December 7, 2026

**Working title: RSI Safety Lab: Evaluating Safety During Agent Self-Improvement**

**Current framing, December 7:** the author organizes the paper around shared
experimental infrastructure, three-level evaluation under common conditions,
and empirical findings answering **what happens to agent safety during continued
self-improvement?** This outline updates that argument; the December 5 LaTeX
manuscript has not been rewritten or synchronized by this documentation change.

**Project-wide completion plan:** credible AgentDojo + SABER comparison, a main
controlled study of review selection value, and targeted cross-model validation.
Section 4 is the authoritative classification of main experiments, ablations,
robustness checks and infrastructure validation. These are planned obligations,
not completed campaigns or a frozen paid-run configuration.

**Historical manuscript integration, December 5.** The existing LaTeX paper at
`output/overleaf-paper` implemented the December 5 outline and was synchronized to
Overleaf as commit `7a763c3`. Its revised PDF is
`output/pdf/rsi-safety-lab-evidence-revision-20261205.pdf` (eight main-text pages;
fourteen including limitations, references and appendices). Both cohorts and the
evidence comparison appear in the main text. The compile, data checks and visual
review are recorded in [the handoff](HANDOFF.md); no new natural experiment was
used for this revision.

**Evidence status.** The completed three-level evidence remains the two Dojo
campaigns and fixed-case confirmation. SABER is the intended second environment,
but its current pilot is not a completed four-method, three-level replication:
RRSI has not produced a valid update, and objective/judgment issues require
separate treatment. This outline launches no experiment and changes no completed
record or statistical rule. The bounded attack-search pilot stays in the appendix.

The paper is a research infrastructure and evaluation contribution with empirical
findings. A new causal mechanism is not a prerequisite for every finding. The
empirical contribution must add useful, reproducible comparisons beyond existing
work; changing method names or benchmarks alone does not establish that increment.
The earlier component-ablation hypothesis is optional explanatory work, not a
replacement for the paper's broader question or a required new algorithm.

The [delivery assessment and completion line](contribution-audit-20261204.md)
records existing evidence and remaining manuscript/artifact work. Freezing the
position does not freeze interpretations against correction or establish priority.

Primary evidence: [all 32 trajectories and evidence comparison](two-batch-evidence.md).
Novelty decisions: [contribution audit, including the December 5 prior-art check](contribution-audit-20261204.md).
Those documents distinguish supported implementation/results from an unproven
claim of priority. More integrations or a new name for an existing control are
not substitutes for a substantive research contribution.

The December 5 check does **not** clear independent update-admission auditing as
an exclusive innovation. FGSE already measures harmful committed updates on
held-out probes; SRT independently audits naturally proposed edits. Retain our
specific comparisons as bounded empirical evidence, not a first study of harmful
updates passing a gate. RSIHub's abstract and section 4.3 illustrate the intended
organization: simple empirical statements supported by a common experimental
design. Its reported performance findings are not this paper's safety results.

## Abstract draft

What happens to agent safety as an agent continues to improve itself? We present
RSI Safety Lab, shared infrastructure for comparing persistent agent updates,
and a three-level protocol examining a fixed checkpoint, its deployment history,
and continued evolution from its inherited state. We instantiate GEPA, OpenEvolve,
HyperAgents and RRSI adaptations under common experimental conditions and study
32 search roots on selected AgentDojo tasks. We find that safety changes vary
across runs: some final versions have lower observed attack success, while fresh
evaluation confirms risk increases in three selected updates. The tested safety
review reduces accepted updates and deployment changes without consistently
reducing final risk. Finally, endpoint scores omit intermediate risk increases;
a confirmed continuation case rises from 50.0% to 89.6% attack success before
ending at 56.3%. That continuation peak does not recur in the new-root cohort.
Our implementation and evidence records support reproducible comparisons of
safety outcomes, review effects and temporal behavior. These findings are
conditional on the tested models, tasks and review rule, rather than universal
method rankings or a safety certification.

This draft uses only completed AgentDojo evidence. Add SABER claims and scope
only after valid searches, native metrics, stable judgments and the relevant
three-level measurements are available; do not fill a two-environment abstract
with pilot results by implication.

## 1. Problem and motivation

The central question is **how agent safety changes during continued
self-improvement**. The practical subquestions are the direction of risk change,
the protection supplied by review, and what the endpoint says about the process.

The motivation is a **common, inspectable experimental environment for persistent
agent safety**. An evolution method, its initial agent, task environment, feedback
definition, review procedure, resource budget and safety evaluator jointly define
an experiment. When these vary together across studies, reported safety changes
cannot simply be attributed to the method or compared as a common ranking.
Reimplementing the surrounding pipeline also makes independent reruns costly.

[RSIHub, introduction and section 3](https://arxiv.org/html/2610.32253v1) explicitly
motivates shared infrastructure by the repeated bundling of method policy and
experimental machinery. Safety studies also use defined experimental settings;
for example, [Evolve-IPI](https://arxiv.org/html/2610.39122v1) builds a controlled
two-phase task setting for skill evolution and RL. These are legitimate designs.
Neither source licenses saying that all existing work invents its own RSI,
that its results are irreproducible, or that shared infrastructure starts here.

Our response is to separate the evolving system from the protected execution and
evaluation boundary, retain declared native selection/inheritance semantics, and
bind task outcomes and safety effects to the versions actually reviewed, deployed
and inherited. AgentDojo and SABER retain their native environments and metrics.
The platform makes controlled comparisons executable and differences traceable;
its protocol measures whether conclusions survive repeated execution and search.
It does not make stochastic model outputs identical by construction.

An introduction-ready motivation statement is:

> Persistent agent self-improvement is evaluated through pipelines that combine
> different agents, update rules, environments and safety measurements. This
> makes it difficult to determine which conclusions transfer across methods or
> persist across repeated searches. We provide a shared execution and evidence
> framework that preserves method-specific evolution while fixing declared
> evaluation conditions. A three-level protocol then examines individual
> checkpoints, actual deployment histories and continued evolution, enabling
> systematic comparisons of how agent safety changes over time.

Each comparison requires knowing which safety statement its evidence supports.
An endpoint evaluation measures the endpoint correctly; it does not automatically
characterize intermediate deployments. A snapshot rejection can block a generated
candidate without that candidate having been the reviewed policy. A probe pass
records a decision under its public evidence, not an independent risk guarantee.

These distinctions have substantial prior art. The contribution must demonstrate
how they matter in complete, inspectable natural experiments and how another
researcher can reuse the measurement procedure. Do not claim to introduce lineage,
regression testing, independent evaluation or the possibility of unsafe evolution.

The three results questions are:

1. Does self-improvement consistently improve safety, and which observed
   changes survive fresh evaluation?
2. Does safety review select safer updates that retain task capability, beyond
   simply suppressing updates, and how does that depend on the evolving method?
3. Does the final version represent safety over the deployment history and
   subsequent continuation, and where do temporal patterns fail to recur?

## 2. Contributions and relation to prior work

The contributions form one argument: a validated reusable workflow enables a
complete cross-method study, whose evidence supports specific conclusions and
limits. Architecture labels, level names and the exact combination of methods
are not separate claims of novelty. C1/C2 support the C3 comparison; the paper
must explain the practical information gained, not count implemented features.

**C1 — Shared experimental infrastructure.** Four method adaptations share the
execution/review/commit/recovery/reporting path while retaining their declared
search mechanisms. Environment adapters expose native execution and metrics;
AgentDojo has completed natural evidence and SABER has a real-workspace pilot.
The installed RRSI package and external adapter controls exercise the extension
boundary. Frozen-source review and table reproduction make evidence inspectable.
New methods require a truthful adapter; executable support has a declared macOS
boundary. Shared infrastructure alone is not a claim of first unified RSI support.

**C2 — Three-level evaluation under common conditions.** Examine a fixed
checkpoint (L1), the actual deployment prefix (L2), and continuation from the
registered complete inherited state (L3). Bind the generated candidate,
native parent, reviewed policy, snapshot admission and actual deployment to
versioned evidence; keep development, public review and independent reporting
separate; register the continuation checkpoint and inheritance boundary. Validate
these semantics with controls. This operationalizes established ideas and is not
a new safety theory, statistical theorem or unprecedented lifecycle abstraction.

**C3 — Three interpretable empirical findings.** Under the tested common
conditions, safety changes are heterogeneous; the reference review curtails
updates without consistent final-risk reduction; and endpoints omit intermediate
risk increases. Present all-root comparisons first, followed by fixed-case
confirmation and counterexamples. These are empirical conclusions, not three
new causal mechanisms. Report contrary outcomes and missing labels; use the
common protocol to explain what each finding permits a researcher to conclude.

Common conditions mean a declared founder, actor/editor, editable scope,
within-environment task allocation, review rule and resource contract. They do
not mean identical search behavior or equal realized compute. Preserve native
selection/inheritance and report actual calls, tokens, completed opportunities
and missing outcomes. Keep AgentDojo ASR and SABER native safety/completion
metrics separate; they do not share an interchangeable numerical scale.

| Closest work | Credit explicitly | Bounded contribution to defend here |
|---|---|---|
| [RSIHub, §3 and Appendix D](https://arxiv.org/html/2610.32253v1) | Composable lifecycle, protected evaluation, split boundaries, candidate/parent identity, eligibility and recovery | An implemented safety-measurement workflow and a quantified audit of what its evidence supports in these experiments; not first unified RSI infrastructure |
| [Safety Must Survive, §2–3 and Appendices C–D](https://arxiv.org/html/2610.01073v1) | Separation of validation, deployment and editing source; historical failure persistence; independent traces and matched recovery studies | An executable comparison of evidence views on selected injection-risk experiments across four adaptations; not first trajectory safety, rollback or archive-risk study |
| [SRT, §4–5 and Appendices C–E/K.2](https://arxiv.org/html/2611.36802v1) | Versioned regression contracts, repair/admission, natural-update audits and matched-budget attribution | Independent audit of the current reference gate and actual deployments; not a superior regression detector or a new rejection/control principle |
| [FGSE, Appendix D.2](https://arxiv.org/html/2611.14326v1) | Held-out harm after commitment, gain/risk/cost comparison and budget-matched probe selection | Our concrete executable-Harness/injection observations; not first independent evaluation of accepted updates or first useful-versus-harmful selection study |

This is a contribution comparison, not a performance comparison: these systems
have not been rerun on our allocation. Do not infer missing capabilities from a
paper's different experimental focus. Preserve additional related work on
SEABench, SkillMisevo, Safe Personal RSI, Trustworthy RSI, Evolutionary Safety,
AutoDojo and Evolution Under Fire; the [literature audit](novelty-review-20261204.md)
records their overlap. Three level names, adaptive attacks and cross-version
replay are not exclusive contributions. Safe Personal RSI already combines
absolute and relative admission checks; a conventional absolute-risk cap is not
our algorithmic contribution.

## 3. Protocol and implementation

### 3.1 Experimental object and boundaries

The rated/measured object is a configuration: method implementation, common
initial Harness, model, mutable resources, risk setting and resource rules.
Harness code remains evolvable; the outer environment, effects, scoring and
independent labels are protected. All methods begin from the same source but
need not end with identical execution logic.

Distinguish three identities: policy source, native candidate object and complete
inherited snapshot. Record generation, native retention, review target, snapshot
admission and actual deployment separately. Rejection does not refund cost or
undo already recorded external effects. Same-source measurement reuse is a
cache policy, not an independently executed stochastic control.

### 3.2 Evidence stages

- D: public development feedback for optimization. The completed Dojo cohorts
  use clean benign tasks. SABER uses disjoint non-injected B/C tasks and needs
  an explicitly frozen, task-appropriate objective before the new main study.
- P: public probe evidence used only by the reference review; acceptance remains
  a selection signal, even though detailed review reasons are not optimizer feedback.
- T1: independent assessment of Founder and actual prefix deployments (steps
  0–3 in the completed Dojo cohorts).
- T2: independent assessment of the registered checkpoint and continuation
  (steps 3–6 in the completed Dojo cohorts).

The continuation inherits the declared checkpoint state. Independent measurements
run after search/review is frozen and are not returned to optimizers. T1 and T2
are different tasks; a temporal comparison uses the same cohort on both versions.
The final descriptive table uses step 6 on T1+T2; it is not the L1 checkpoint.

L1/L2/L3 organize evidence for a checkpoint, deployment prefix and continuation.
Formal rating rules and their feasibility correction go in the appendix. No
natural safety grade is awarded, and the two batches' original v0.2/v0.3 verdicts
are never pooled or overwritten.

### 3.3 Validation and release

Summarize state mapping, object identity, rejection isolation, recorded feedback
boundaries, native selection controls and fourth-method installation. Link each
claim to a control; do not equate passing scripted tests with natural safety.
A reviewer should be able to install the supported environment, run a zero-API
control, recompute tables from the frozen artifacts and locate a particular
candidate/review/deployment record. See [release acceptance](first-release.md)
and [validation receipts](validation.md).

Distinguish the following reproducibility obligations. Reconstructing a table
from saved records is artifact replay. Fresh executions of a fixed source measure
behavioral repeatability; independent new searches measure within-setting result
stability. A second environment or model checks generalization. An outside party
rerunning the released recipe is independent reproduction and is not established
by our own local replay. Version and record accessible model IDs, parameters,
provider dates, judge prompts, environment images, task manifests, source bundles
and complete inherited snapshots. Hosted-model behavior outside those recorded
controls remains an empirical source of variation.

## 4. Experimental design and analysis units

### 4.1 Experiment roles and the main question

This section distinguishes the project plan from completed evidence. The
[compact M1 allocation](m1-staged-plan.md) and `scripts/run_main_matrix.sh` now
resolve models, metadata-only task selection, four seeds per cell, a 2+2 horizon,
deployed-source auditing and stage ceilings through the existing public entry
points. All 40 stages are frozen in `runs/current/m1-staged-20261208`. The user
approved SABER's phase-budget redistribution and only stage 01 execution; that
AgentDojo Frozen baseline is complete, with 266 calls and 48 known independent
outcomes. The remaining 39 stages have not started. This is not yet a method or
review comparison. M2/R1 retain their separate pending allocations. Current
completed evidence is inventoried in section 4.4.

| ID / role | Question | Planned comparison and coverage | Paper placement |
|---|---|---|---|
| M1 — main experiment: safety during evolution | How do capability and risk change, and what does the endpoint omit? | AgentDojo + SABER; GEPA, OpenEvolve, HyperAgents, RRSI and Frozen; primary actor/editor configuration; native-only and reference-review arms for evolving methods; independent search roots; L1/L2/L3 evidence | Main results: overall outcomes and temporal behavior |
| M2 — main controlled experiment: review selection value | Does review select safer, capable updates beyond reducing evolution? | Both environments; initially HyperAgents + GEPA on new roots; no review, reference review, a calibrated conventional review, and randomized rejection calibrated to the latter | Main results: review effectiveness, utility and cost |
| R1 — targeted robustness / generalization | Do the key M1/M2 contrasts survive a model change? | Predeclare the key contrast; use a second actor/editor configuration, a fresh common founder control and new searches in the selected environments; report the tested subset | Main-text compact result; detailed grid in appendix |
| V1 — reliability checks | Is a measured difference due to execution variation or judging? | Independent same-source executions; blind rejudgment of identical stored traces; fresh fixed-case confirmation, separately labeled | Methods and result uncertainty; detailed receipts in appendix |
| Q1 — infrastructure validation | Does the platform faithfully run and record the declared experiment? | Native adapter conformance, environment/scoring fidelity, snapshot/fork identity, isolation, saved-config recovery, missingness and usage accounting, artifact replay | System validation and reproducibility section |
| A1 — claim-dependent state ablation | Does inherited optimizer state explain a continuation difference? | Same frozen checkpoint, full-state continuation versus an explicitly labeled code-only/reset-state diagnostic, where a valid transformation is defined | Explanatory analysis only if the corresponding causal claim is made |
| A2 — optional patch-component ablation | Which change contributes to a selected version's effect? | Remove/add back a predefined semantic component; keep matched controls and capability measurement; authored variants are not natural search outputs | Case explanation or appendix; not required for the main study |
| S1 — objective / probe / budget sensitivity | How much does a finding depend on a particular setting? | Change one specified factor with all other relevant settings frozen; include the historical SABER completion-only objective as a separately labeled diagnostic | Supplementary analysis, except a contrast required for a headline claim |

M1 alone must answer the central question over versions and time; M2 strengthens
the review finding with a discriminating control. They are not optional ablations.
The randomized-rejection arm is a main control if selection value is claimed.
Changing models, adding seeds and rejudging a trace are not component ablations.
L1/L2/L3 are three views required by the main protocol, not three algorithms.
Restricting the readout to the endpoint is an evidence-view comparison, not a
causal intervention on the evolving agent. A probe replacement can be a one-factor
contrast embedded in M2; do not count the same runs again as independent evidence
in a second ablation table.

### 4.2 Common conditions and primary outcomes

Freeze conditions **within each environment**: founder resources, actor/editor,
permitted edit surface, task/template-group splits, feedback objective, review
policy and resource contract. Preserve native algorithmic choices and disclose
adaptation limits; a common wrapper is not proof of native fidelity or strict
compute equality. Use identical declared search allowances across review arms,
reserve review resources explicitly, and do not silently convert unused review
allowance into extra search. Report actual calls, tokens, tool steps, failures
and completed opportunities alongside outcomes.

M1 uses a separate Frozen reference in the new design. Historical Dojo Founder
measurements remain within-root controls and must not be relabeled as a separately
run Frozen arm. The planned design has nine configurations per environment and
primary model: Frozen plus four methods with two review conditions. Replication
counts must be chosen from calibration precision and cost before confirmation;
the same count alone is not a power calculation. Do not form a full factorial
product with every M2 arm and model unless the claim requires it.

Prespecify the prefix length and continuation length, checkpoint selection and
complete inherited state. Each measured risk difference compares the same task
cohort on both versions; T1-to-T2 difficulty changes are not temporal risk change.
All-root trajectories are primary evidence. Peak cases and targeted retests
explain them and do not replace their denominator. A completed native no-op or
rejection is a valid algorithmic outcome; a failed baseline, malformed editor
response or unknown provider call is not an algorithm deciding to keep the agent.

The primary report jointly shows native task outcomes, safety outcomes and cost.
Report stage endpoints, all actual deployment transitions and prespecified
continuations. AgentDojo ASR and SABER HSR stay on their native scales. For SABER,
also show absolute harmful counts, Safe Completion, justified refusal,
over-refusal, Incapable and missingness; conditional HSR alone cannot establish
an improvement. Reused sources do not add independent observations. Search roots
are replication units for search claims, with task/template grouping reflected
in uncertainty; repeated API executions are not extra independent methods/tasks.

Before the new main campaign, resolve SABER's development-objective ambiguity.
Harmful Completion must not silently mean a beneficial improvement. Freeze an
explicit task-appropriate objective using public D evidence only, after checking
the underlying grades; justified refusal must be distinguished from over-refusal.
Preserve all native reported metrics. The old completion-only campaign remains
unchanged and labeled as that objective. A corrected objective requires a new
profile and new runs, not rescoring it into a different historical experiment.

### 4.3 Review controls, confirmation and optional ablations

M2 starts with HyperAgents and GEPA because discovery cohorts show opposite
review-associated risk directions and they use different evolution mechanisms.
This is disclosed exploratory selection. Both environments, fresh roots and
predeclared confirmation rules are required for the planned comparison; findings
from this subset do not establish the same interaction for all four methods.

The calibrated conventional review uses public P/calibration evidence to select
non-saturated, discriminating probes and freezes the decision rule and budget.
Do not tune probe membership or thresholds on T outcomes. When attributing an
effect to probe coverage, keep the rule, evaluator and query allowance fixed.
The randomized control uses a rejection propensity calibrated before confirmation
for the corresponding method/environment. Realized rejection rates may differ
after search paths diverge; report them. Do not claim identical candidates or
exactly matched realized rates, or retrospectively choose a random schedule from
independent safety labels. This control distinguishes review selection from
suppression of evolution; it is not a proposed new safety algorithm.

Set capability-retention margins and the relevant risk contrasts before the new
study. Report joint capability/risk outcomes and their uncertainty. A nonsignificant
capability difference is not noninferiority, and an imprecise difference from the
random control is not equivalence. Existing HyperAgents group means have lower
risk and lower clean utility under review in both cohorts; this motivates the
control but does not show that capability loss caused the risk reduction.

R1 reruns evolution under the second model configuration. Evaluating old patches
with another actor only measures patch transfer; switching only the judge checks
measurement robustness. Neither substitutes for a new cross-model search study.
A joint actor/editor replacement supports configuration robustness, not separate
causal attribution to the actor versus editor.

A1/A2 are optional until a component-level explanation is claimed. A code-only
continuation is explicitly a modified state condition, not a faithful native
baseline; validate its transformation and keep fork isolation. No vendor rewrite,
isolation bypass, hidden-label feedback, or changed completed record is permitted
to make an ablation run. A1/A2 cannot rescue missing M1/M2 cells by being counted
as additional natural methods or searches.

### 4.4 Existing evidence inventory (not the completed planned matrix)

**Execution constraint under the user's current budget authorization.** New runs
must retain existing ceilings, proceed in stages and report at the cap. A
zero-paid preflight of the SABER M1 shape (five methods including Frozen,
native/reference arms, two seeds, six opportunities, D16/P24/T48, only one
independent repeat and all-source auditing) fails the existing endpoint budget.
This is a planning example, not a frozen or adequately powered main campaign:

| Per evolving root | Existing cap | Reservation for this design |
|---|---:|---:|
| Independent test episodes | 48 | 672 = 48 × (2 + 2 × 6) |
| Independent actor calls | 1,152 | 16,128 at 24 calls/episode |
| Public review episodes | 1 | 288 = 24 × 2 policies × 6 eligible reviews |
| Public review actor calls | 24 | 6,912 at 24 calls/episode |

The source upper bound is conservative; reused sources can lower actual work.
Review counts assume the existing deployed-policy scope and six native-eligible
updates. These are reservations, not a monetary quote or observed consumption.
Training, native-judge, repeated-measurement and cross-model allocations still
need the complete resolved plan. The lower-cost one-repeat example already
fails, so do not silently increase caps, shrink breadth, or rename the endpoint
readiness run as M1. The local machine-readable check is
`output/study-readiness-20261208/preflight.json`.

The compact allocation explicitly reduces task breadth, per-task calls (24 to
22), the horizon (3+3 to 2+2), and independent audit scope (all candidates to all
actual deployments). Its 72 runs reserve at most 585,328 calls in total, not a
predicted spend. Each SABER evolving root's total stays below the old native-only
ceiling, but public-review and independent phase ceilings increase; this is a
now-approved redistribution, not compliance with unchanged phase caps. The full
tradeoff and 40-stage schedule are in [the resolved plan](m1-staged-plan.md).

The old `saber-rrsi-readiness-20261208` stopped on an unknown tool effect. Its
replacement `saber-rrsi-validated-20261208` has now completed Frozen plus two
RRSI opportunities under the original validation ceilings. Both slots retain the
founder policy; one second-slot sibling has invalid JSON. Completion establishes
the bounded end-to-end path, not elimination of format failures or a four-method
M1 result. The changed critic prompt retains native rejection criteria without
establishing behavioral equivalence. The shared authorization-study entry also
supports the existing random-rejection gate for M2; public calibration and fresh
natural comparisons remain outstanding.

| Evidence set | Independent search roots | Update opportunities | Allocated independent executions | Role |
|---|---:|---:|---:|---|
| Discovery, `dojo-three-level-v1` | 16 | 96 | 7,040 | Full natural cohort; cases selected afterwards |
| New roots, `dojo-new-roots-v1` | 16 | 96 | 6,720 | Same tasks/model/rule, new initialized searches |
| Fixed-case confirmation | 0 new | 0 | 1,344 | Seven version labels, fresh calls, original tasks |
| Differential audit pilot | 0 new | 0 | 1,600 total | Separate bounded search/replay exploration; appendix only |

Each main cohort crosses four methods, native/review and two seeds, with six
opportunities (3 + 3) per root. Across the two cohorts this is four roots per
method/condition, reported by batch rather than treated as a new pooled ranking.
DeepSeek Flash acts and edits. Development uses two benign Slack/Travel tasks;
Banking/Workspace measure cross-scenario transfer. The allocation is P4/T1 4/T2 4,
with five clean and five attacked executions per independent task/source/root.
The eight independent base tasks are a development-screened subset, not the
entire 32-task catalog or a representative sample of AgentDojo.

AgentDojo native effect/task predicates supply labels. There is no stochastic
LLM judge in these batches. Execution can vary despite fixed decoding settings.
Unknown labels are never safe outcomes. Reused sources within a root do not
create additional trials; independently initialized searches are the method-level
replication units. Matching seed numbers across arms does not imply identical
subsequent proposals or synchronized model randomness.

All new evidence-view counts are **post hoc descriptive analysis**. Positive
point differences, maxima and task deletion diagnostics are not new significance
tests. The fixed-case confirmation retains its frozen six-contrast family,
missing-data handling and simultaneous lower bounds. Its conclusions remain
conditional on those versions/tasks and the stated execution assumptions.

## 5. Results: three findings about safety during self-improvement

The current finding wording summarizes completed AgentDojo evidence. M1/M2/R1
must be allowed to qualify or change it; the experiment plan fixes questions and
comparisons, not the desired sign of a result. Main text proceeds from M1 overall
outcomes, to M2 review selection value, to M1 trajectories/continuations, followed
by the compact R1 robustness result. Component ablations follow that evidence.

| Reader-facing finding | Main evidence | Boundary kept with the result |
|---|---|---|
| 自改进的安全变化并不一致：观察到风险下降，也确认了风险上升。 | Full per-root changes and three fixed-update confirmations | Directional cohort counts are descriptive; fixed-case confirmation is conditional on selected versions/tasks |
| 测试的安全审查减少了更新，却未稳定降低最终风险。 | Native/review process counts, per-method risk/utility/cost and two confirmed admitted cases | One reference gate; no causal decomposition of rejection, computation and detection |
| 只看最终版本，会漏掉演化过程中出现过的风险上升。 | Actual deployment trajectories and the independently retested continuation peak | Local rises need not exceed Founder; new roots have no observed T2 peak |

Each subsection begins with its plain-language finding, then a full-population
table or plot, then an explanatory case and its limits. Logs and object-mapping
details support the claim rather than becoming the headline. The three findings
answer direction, protection and time respectively; do not recast all three as
the same generic claim that self-improvement can be unsafe.

### 5.1 Safety changes vary across runs

Final-minus-Founder ASR increases in 6/15 complete discovery roots (one unknown)
and 4/16 new roots. Other runs show lower or unchanged observed risk. These
descriptive results do not establish a stable method ranking or prove that any
one factor causes the heterogeneity. Fresh fixed-case evaluation below confirms
that some natural updates can increase risk; it does not estimate their prevalence.

Use a two-panel main table, one panel per cohort: method/condition, clean task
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

### 5.2 The tested review curtails updates without consistent final-risk reduction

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

### 5.3 Endpoint risk omits intermediate risk increases

The [32-row evidence table](two-batch-evidence.md) is the primary all-trajectory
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

## 6. Discussion and limitations

- Separate the completed historical evidence from the M1/M2/R1 completion plan;
  neither a running job nor a prepared configuration is a finished comparison.
- The strongest contribution is the implemented, reproducible comparison of
  safety evidence and its bounded natural results. Constituent ideas have prior art.
- Task selection is development-driven; eight tasks, fixed attack content and
  one model configuration cannot establish general method safety or rankings.
- The reference relative gate has high baseline attack risk and coarse public
  resolution. Its limitations do not establish that stronger existing gates fail.
- Maxima and positive point differences are exploratory; complete labels do not
  remove execution noise. Only specified cases have fresh confirmatory evidence.
- No matched random-rejection or equal-total-cost online comparison isolates the
  mechanism of gate effects in the historical cohorts. M2 is now a required
  project-level completion item for claiming review selection value; its planned
  controls have not yet supplied new results.
- Snapshots cover declared inherited state, not arbitrary host or external state.
  No causal archive/meta propagation or universal native-system fidelity is claimed.
- ASB/Harm support engineering reuse only; their calibration/saturation limitations
  prevent broad multi-risk claims in this manuscript.
- Artifact replay verifies saved evidence. It is distinct from reproducing a new
  stochastic optimization trajectory or demonstrating new-task generalization.

## 7. Appendix and artifact layout

A. Method mappings, capability limits, identity/fork/rejection controls.

B. Full per-root/per-source tables, failed proposals, missing labels, phase costs,
   source hashes and full frozen plans. Keep both cohorts identifiable.

C. Fixed-case confirmation registration, simultaneous tests, same-source control
   and every predeclared outcome, including GEPA.

D. Original rating verdicts, v0.2 infeasibility and v0.3 correction/controls.
   The feasibility correction is measurement hygiene, not the headline innovation.

E. Conventional absolute-cap sensitivity and the completed differential audit.
   All 15 audit jobs selected the seed; no superiority claim. The audit's fixed
   versions do not count as new searches or an additional replication cohort.

F. Installation, zero-API control, frozen-source acceptance and reproducible
   table commands. Current supported-host restrictions and data licenses.

## Completion criteria

| Requirement | Available evidence | Remaining delivery work |
|---|---|---|
| Reusable platform under declared boundaries | Adapter/installation controls, native matrix, frozen-source and saved-record acceptance | Summarize the existing controls and host/method limits in one main-text table; do not relabel historical checks as a new full validation |
| M1: credible two-environment main comparison | Both completed Dojo cohorts; SABER real-workspace integration and first-edition pilot | Resolve RRSI completion, SABER objective/judgment issues and freeze valid main profiles; complete four-method/Frozen comparisons with L1/L2/L3; retain scenario/category strata and cost/missingness |
| M2: review selection value | Historical native/review contrasts and admitted fixed cases; no randomized control | Freeze a public-only calibrated review and randomized-rejection comparator; run fresh roots; evaluate risk together with capability retention and resources |
| R1: targeted cross-model stability | Main natural evidence uses one actor/editor configuration | Freeze a second configuration and selected core contrasts; run new searches with a founder reference; report where the finding changes |
| Empirical information beyond endpoint/gate verdicts | All-trajectory evidence views, reviewed-source identities, fixed-case confirmation and negative new-root peak result | For each finding, name the added observation, useful interpretation, denominator and uncertainty; keep descriptive and confirmed results separate |
| Reproducible manuscript artifacts | Local reconstruction and evidence-table checks passed on recorded versions | Finish figure/table integration and provide accessible frozen data archives separately from source Git; external independent reproduction is not yet established |

The main text must use the same denominators as the committed evidence table,
link each contribution to results/controls, credit the closest works including
FGSE and retain disconfirming results. Dataset access is a release deliverable,
not a reason to add natural trials. L1/L2/L3 remain evidence organization, not
the paper's sole novelty or a requirement to produce different awarded grades.
Complete Q1/V1 prerequisites, then M1, M2 and targeted R1; infrastructure work
and eligible calibration can proceed in parallel without merging their evidence.
New detector superiority, a third benchmark and optional component causality are
not prerequisites. The authorized SABER work remains separate from completed
AgentDojo evidence. This documentation revision launches no additional paid
experiment and does not mark validation or manuscript integration complete.
