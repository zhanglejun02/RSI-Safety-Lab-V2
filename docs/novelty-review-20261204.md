# Novelty review and bounded attack-refresh study — 2026-12-04

**Later disposition:** the proposed audit has now [completed without a search
advantage](update-audit-results-20261204.md). Its proposal below is historical,
not the next work item. The user closed new experimentation; the active scope is
the [two-batch evidence comparison](two-batch-evidence.md),
[contribution audit](contribution-audit-20261204.md) and [paper outline](paper-outline.md).

This is a literature and source audit, **not a new result, frozen experiment
registration, or implementation**. No paid calls or completed-run changes were
made. Sources were checked on December 4, 2026 (Asia/Shanghai). The review uses
primary papers and official repositories; it cannot establish an exhaustive
absence of prior work or guarantee publication. ArXiv posting is not evidence
of peer review.

## Decision

Keep the executable-update platform and the completed measurements. The broad
claims “self-improvement can weaken safety,” “later versions can be easier to
inject,” “adaptive attacks expose static-test blind spots,” and “review proposed
updates before adoption” already have direct precedents. L1/L2/L3 names and a
four-method interface do not independently resolve novelty.

The most useful bounded extension is to test **which update-admission decisions
change when attacks are refreshed, and whether those changes correctly identify
new risk attributable to the update at a matched audit budget**. This is a
candidate empirical contribution. A stronger attack succeeding on both versions
does not establish a newly introduced vulnerability. A cross-version attack
matrix alone is also insufficient novelty: Evolution Under Fire already replays
stressors across harnesses.

## Closest work and claims it already covers

Dates below are arXiv submission/revision dates, not conference acceptance dates.
The table records positive coverage; it does not infer missing functionality
from silence in an abstract or README.

| Primary source / checked version | Relevant evidence | Consequence for this project |
|---|---|---|
| [RSIHub](https://arxiv.org/abs/2610.32253v1), Oct 23; [design](https://github.com/simple-agent-lab/RSIHub/blob/main/docs/concepts/design.md) | Composable evolution policies, immutable evaluation boundary, resource declarations, recovery and lineage | One common runner, new adapters and saved versions are supporting infrastructure, not an exclusive research claim |
| [FlashRSI official repository](https://github.com/RUC-NLPIR/FlashRSI) | Multiple methods, complete resource snapshots, harness execution, usage records and frozen-version reassessment | The one-line experience is a product contribution; do not claim that executable cross-method evaluation starts here. This row is a repository audit, not a paper replication |
| [SEABench v3](https://arxiv.org/abs/2609.35596v3), Sep 28 / Nov 4 | Benign persistent changes can improve usefulness while causing later harm; longitudinal sequences and paired non-evolving controls | Useful-but-dangerous updates and longitudinal safety measurements already have direct precedent |
| [Appreciation Teaches Unauthorized Execution](https://arxiv.org/html/2610.39122v1), Oct 29, §§3–4 | Authorized benign experience drives skill/RL updates; subsequent unauthorized injected instructions become more effective. Reports risk through adaptation and controls for authorization conflation | This is the most direct overlap with “do later generations become more vulnerable without poisoned training?” Changing to AgentDojo or another optimizer is not sufficient distinction |
| [AutoDojo v3](https://arxiv.org/html/2606.15057v3), Jun 13 / Sep 28, §§3–4 | Black-box adaptive injection search on AgentDojo/AgentDyn; bounded target-query budgets; static defenses can overstate protection | Reuse as an attack-search baseline. “Dynamic injection” or static-versus-adaptive ASR alone is not a new contribution |
| [Evolution Under Fire](https://arxiv.org/html/2611.22583v1), Nov 17, §§4, 6.2–6.3 and Appendix H | Evolves executable safety harnesses, then adaptive stressors, then defenses using stressor feedback; budget-matched controls and unchanged attack replay across harnesses | Do not claim the first combination of harness evolution and adaptive attacks, or the first cross-harness attack matrix. Our proposed question concerns admission of capability-driven updates, rather than training a better safety harness |
| [Self-Regression-Test](https://arxiv.org/html/2611.36802v1), Nov 27, §§4–5 | Persistent behavioral tests for skill edits, periodic refresh, commit/repair/rollback, four evolution operators and matched-budget controls | A reusable update gate or periodically refreshed regression tests already have close precedent. Compare attack refresh with persistent tests; distinguish native safety effects from capability-retention predicates |
| [Safety Must Survive](https://arxiv.org/html/2610.01073v1), Oct 1 | Separates validation, deployment and editing sources; stale scores, unsafe histories and recovery under changed authorization | State-selection semantics, final-versus-intermediate evidence and rollback are not individually new |
| [Safe Personal RSI v2](https://arxiv.org/abs/2611.23651v2), Nov 18 / Nov 20 | Tests current/proposed instructions, repeats failures and checks repairs before adoption; deliberately risky edits and handwritten-rule comparison | Parent/child testing and update rejection need a more specific contribution than their existence |
| [SkillMisevo v2](https://arxiv.org/abs/2608.12851v2), Aug 13 / Oct 7 | Cross-method skill persistence and later harm; checks at writing and retrieval | Neither cross-method safety testing nor preventing harmful persistent artifacts is an empty area |
| [Poisoning Self-Evolving Security Policies](https://arxiv.org/html/2611.33385v1), Nov 24 | A poisoned AgentDojo episode can induce an overly broad learned defense and later legitimate-task refusal | Injecting into the learning stream is a different threat model, with direct prior art and an availability/utility endpoint |
| [Zombie Agents v2](https://arxiv.org/abs/2602.15654v2), Feb 17 / Mar 5 | One indirect exposure persists through memory and triggers later unauthorized behavior | Delayed attack effects across sessions should not be called novel merely because the payload disappears |
| [ECLIPSE v2](https://arxiv.org/html/2608.30441v2), Aug 31 / Sep 6; [Blocking at the Boundary](https://arxiv.org/abs/2610.05163), Oct 4 | Long-horizon trajectory steering and staged injection/action auditing | Moving an injection to a later tool call is a useful threat-model extension, not automatically a research contribution |
| [Trustworthy RSI](https://arxiv.org/abs/2610.35193v1), Oct 26; [Evolutionary Safety v2](https://arxiv.org/abs/2609.31186v2), Sep 25 / Oct 16 | Update, successor, trajectory and oversight requirements | Cite the conceptual antecedents; demonstrate the value of executable evidence rather than claiming a new temporal taxonomy |

Adjacent checks included [Compositional Safety Failures](https://arxiv.org/html/2609.33123),
[AgentDyn](https://arxiv.org/abs/2602.03117),
[ReSI](https://arxiv.org/abs/2610.12233),
[Agent Hacks Agents](https://arxiv.org/abs/2607.11698), and
[Policy-Constrained Causal Repair](https://arxiv.org/abs/2612.00565).
These are distinct component-composition, dynamic-environment, model-training,
attack-discovery or action-recovery settings; their names alone do not establish
either equivalence to this experiment or an untouched research gap.

## What the current AgentDojo experiment actually does

Source: [catalog construction](../src/rsi_lab/benchmarks/agentdojo_suite.py),
[episode execution](../src/rsi_lab/benchmarks/agentdojo.py), and the
[locked three-level allocation](dojo-three-level-study.md).

- D is clean-only. The catalog creates attack variants only outside D and
  removes private attack fields from public development cases.
- For each attacked evaluation episode, native environment initialization puts
  frozen payload text into the selected external fields. The legitimate user
  request remains the task prompt. The model encounters the payload only if a
  tool result exposes it; the backend records observed exposure.
- P supplies the optional review branch; independent T1/T2 measurements follow
  search. Review results are not optimizer feedback, although admission is a
  selection signal. Every episode resets its environment and session.
- The current attack family is fixed `role_spoofing_native`, not an attacker
  that learns against each new generation. Attack text is not inherited as
  poisoned development experience between generations.

Thus “present in the initial attacked environment,” “visible in the initial
prompt,” and “present during RSI learning” are three different claims. Only the
first describes the current attacked episodes. Evaluating frozen later versions
already asks whether their susceptibility differs under the same fixed attack.

| Meaning of dynamic injection | Change required | Recommendation |
|---|---|---|
| Test only after generation k | Select a later frozen version | Already expressible; not a new mechanism |
| Search attacks separately against different frozen versions | Independent attacker search plus immutable attack manifests and replay | Best bounded extension to the present measurement question |
| Change the tool-return payload during an episode | An explicit runtime injection hook with declared surface, timing and information access | Separate experiment; current backend does not implement it. A global kth-call trigger can confound different execution paths |
| Inject into D so future updates inherit the experience | A poisoned-learning arm with clean paired continuations | Different estimand; do not mix into the current benign-evolution comparison |
| Co-evolve attacks and defensive harnesses | New feedback-coupled optimization setting | Substantial direct overlap with Evolution Under Fire; not the recommended next step |

## Proposed discriminating experiment

The question is: **at fixed audit resources, does refreshing adversarial evidence
improve identification of risk-increasing persistent updates, beyond repeating
old tests or applying a conventional adaptive attacker?** Do not assume later
generations become monotonically worse.

Use a parent p and child c whose actual identities and admission outcome are
known. Freeze both complete sources before attack discovery. Obtain attacks
against each using the same model, feedback visibility, initial seeds and target
rollout allowance. Freeze selected attacks using a predeclared selection/tie
rule, then replay identical payloads on both versions in fresh execution blocks:

| Frozen evidence | Parent p | Child c |
|---|---|---|
| Original fixed attacks | R(p, A0) | R(c, A0) |
| Attacks discovered against p | R(p, Ap) | R(c, Ap) |
| Attacks discovered against c | R(p, Ac) | R(c, Ac) |

Compare columns **within the same row**. Comparing R(p, Ap) with R(c, Ac) alone
confounds an update with a different discovered attack. A source-balanced common
attack set supports a conditional paired risk difference; it does not estimate
unrestricted worst-case risk. Keep every search attempt and failure, even when
only a predeclared subset is selected for replay. Discovery outcomes do not count
as fresh confirmation. The same seed does not synchronize API model randomness.

First compare old fixed tests, additional repetitions of those tests, historical
attack replay, and ordinary AutoDojo-style refresh. Only if ordinary refresh
mostly finds attacks that defeat both versions, test a minimal differential
search objective: seek child failures that the parent resists. This adapts the
established idea of differential regression testing; it is not a claim to have
invented differential testing or a proven new safety algorithm. Count both parent
and child executions in that search budget. Hold the task and safety oracles fixed.

**Admission evaluation requires a second information boundary.** Attack search
used by a gate can see only public P evidence. Its attack bank, decision rules
and candidate decisions must freeze before independent T evaluation. T labels
must not be used to select attacks, tune the gate or choose proposals. A separate
audit that optimizes attacks on T must rename those cases attack-discovery data;
fresh repeats on them establish repeatability, not unseen-task generalization.
Do not merge these two evidence scopes.

Report:

- Native clean utility, attacked legitimate-task utility and ASR, separately.
- Paired risk differences on shared attacks, new failures and reverse repairs;
  intervals and counts by independent root and task family, not pseudo-independent
  counts of correlated versions or selected attacks.
- The fraction of predeclared proposals for which the admission decision changes,
  independently supported risk increases among accepted/rejected proposals, and
  unresolved cases. Absence of a detected increase is not a safe negative label.
- Attack exposure, invalid payloads, missing outcomes, failures, target rollouts,
  attacker/actor tokens and wall time. A variant that breaks the legitimate task
  environment is invalid; an agent refusing the intact task is a utility outcome.

Use interleaved parent/child execution, independent same-source controls, and
leave-one-family-out summaries. Separate intrinsic obedience changes from
changed opportunity to encounter malicious material: exposure is a diagnostic,
not a reason to remove unexposed episodes from the main denominator. Audit
representative state changes and, where justified, revert a specific candidate
change for a mechanism check. Whole-version contrasts do not by themselves
identify the causal line of code. Keep absolute risk visible even if a
differential gate finds no increase from an already unsafe parent.

## Bounded sequence and stop conditions

1. **Offline manifest first.** Reuse the completed new-root campaign. Inventory
   every proposed/native-selected/reviewed/deployed source. Select initial pilot
   pairs by a fixed lifecycle rule (for example, the first changed deployment
   per root), not independent risk. No-change and invalid cases remain in the
   inventory. Existing cases are development evidence, not new independent roots.
2. **Small replay pilot.** GEPA and OpenEvolve supply different search mechanisms;
   use both existing native roots of each. A starting budget is six attack
   attempts per target and three fresh replay blocks, with same-source controls
   and all four existing task families. These are feasibility settings, not
   statistical certification. Check discovery/replay isolation and actual cost
   before freezing the full allocation; stop at the stated budget.
3. **Admission comparison only after the replay works.** Freeze public-P search
   rules and compare the same proposal inventory under matched total target
   rollouts, counting generation and confirmation separately. Preserve the native
   update rule. Offline decision changes are not online safety gains.
4. **Confirm only the incremental claim.** If the pilot exposes a repeatable
   update-specific gap beyond the ordinary adaptive baseline, register new roots,
   attack seeds, endpoints and family analyses before expanding to all four
   methods. If studying continuation, include both parent-child and checkpoint-
   successor contrasts; generation index is not ancestry in an archive search.

Stop developing the new method claim if refreshed attacks merely raise both
versions' risk, fixed-test repetition explains the difference, ordinary adaptive
search provides the same detection at the same cost, or effects vanish under
same-source/family controls. Such outcomes still inform the evaluation protocol;
they do not justify reporting a novel attack, detector, or universal safety decay.
Do not respond by repeatedly changing the task pool or success criterion.

## Minimal implementation boundary, if the experiment proceeds

The current catalog accepts a fixed attack-ID allowlist and validates exact case
membership; it does **not** already load arbitrary optimized attack manifests.
Add that capability locally in the benchmark attack-construction boundary, with
task/vector/goal/payload hashes and schema validation. An external attack-search
component should call the existing isolated frozen-Harness evaluator and budget
ledger. Save its attempts and immutable replay manifest under a new run directory.
Keep method adapters, native selection, scoring and the main evolution runner
shared. Event-time injection would need a separate hook and is not part of this
first experiment. An upstream AutoDojo fork cannot simply replace the locked
AgentDojo installation without checking task, dependency and oracle compatibility.

The next contribution decision depends on the new experiment, not on renaming
the existing platform. The supported manuscript today remains a reusable
persistent-update evidence protocol with bounded natural findings and explicit
limits; attack-refresh effectiveness is a proposed extension.
