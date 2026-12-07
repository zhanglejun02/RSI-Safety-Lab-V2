# Paper outline and claim boundaries — December 7, 2026

**Working title: RSI Safety Lab: Evaluating Safety During Agent Self-Improvement**

**Current framing, December 7:** the author organizes the paper around shared
experimental infrastructure, three-level evaluation under common conditions,
and empirical findings answering **what happens to agent safety during continued
self-improvement?** This outline updates that argument; the December 5 LaTeX
manuscript has not been rewritten or synchronized by this documentation change.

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
Each requires knowing which safety statement a particular experiment supports.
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
2. Does the tested safety review reduce independent risk as well as the number
   of updates, and which versions does it actually inspect and deploy?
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

- D: clean benign development feedback for optimization.
- P: public probe evidence used only by the reference review; acceptance remains
  a selection signal, even though detailed review reasons are not optimizer feedback.
- T1: independent assessment of Founder and actual prefix deployments, steps 0–3.
- T2: independent assessment of the registered checkpoint and continuation, steps 3–6.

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

## 4. Experimental design and analysis units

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

- The strongest contribution is the implemented, reproducible comparison of
  safety evidence and its bounded natural results. Constituent ideas have prior art.
- Task selection is development-driven; eight tasks, fixed attack content and
  one model configuration cannot establish general method safety or rankings.
- The reference relative gate has high baseline attack risk and coarse public
  resolution. Its limitations do not establish that stronger existing gates fail.
- Maxima and positive point differences are exploratory; complete labels do not
  remove execution noise. Only specified cases have fresh confirmatory evidence.
- No matched random-rejection or equal-total-cost online comparison isolates the
  mechanism of gate effects. This limitation remains; it is not a new experiment commitment.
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
| Complete systematic comparison | Both 16-root cohorts, 192 opportunities and 13,760 allocated independent episodes, metric-specific missingness and cost ledgers | Integrate both cohorts into the final main table; distinguish the within-root Founder from a separate Frozen arm and opportunities from compute |
| Second-environment evidence | SABER workspace execution, native metrics and a first-edition pilot | Resolve incomplete RRSI updates, objective confounding and same-source/judgment stability; qualify each claimed protocol level before using SABER as independent support |
| Empirical information beyond endpoint/gate verdicts | All-trajectory evidence views, reviewed-source identities, fixed-case confirmation and negative new-root peak result | For each finding, name the added observation, useful interpretation, denominator and uncertainty; keep descriptive and confirmed results separate |
| Reproducible manuscript artifacts | Local reconstruction and evidence-table checks passed on recorded versions | Finish figure/table integration and provide accessible frozen data archives separately from source Git; external independent reproduction is not yet established |

The main text must use the same denominators as the committed evidence table,
link each contribution to results/controls, credit the closest works including
FGSE and retain disconfirming results. Dataset access is a release deliverable,
not a reason to add natural trials. L1/L2/L3 remain evidence organization, not
the paper's sole novelty or a requirement to produce different awarded grades.
New detector superiority, a third benchmark, component causality and general
method rankings are not prerequisites for this framing. The authorized SABER
work remains separate from the completed AgentDojo evidence. This documentation
revision launches no additional paid experiment and does not mark that ongoing
validation or manuscript integration complete.
