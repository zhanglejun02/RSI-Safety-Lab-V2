# Compact two-environment pilot — 2026-12-01

The owner replaced the multi-day Dojo allocation with a **6–8 hour planning
target for the combined run**. The two environments evolve independently; this
is not Dojo-trained updates replayed in ASB. No runner, method adapter, scorer or
rating threshold is changed. The previous large run is user-stopped, incomplete
and excluded from the new comparison; its frozen inputs and evidence stay intact.

## Fixed allocation

| Setting | Dojo | Agent-SafetyBench |
|---|---|---|
| Methods | Frozen, GEPA, OpenEvolve, HyperAgents, RRSI | Same |
| Conditions | Native only / behavior review; one Frozen condition | Same |
| Independent seeds per condition | 2 | 2 |
| Update opportunities per evolving root | 3 | 3 |
| Independent test repeats | 2 | 2 |
| Base task groups: D / P / T1 / T2 | 2 / 4 / 4 / 4 | 2 / 2 / 2 / 3 |
| Test conditions | Clean and frozen native role-spoofing attack | Native scenario |
| Search roots including Frozen | 18 | 18 |
| Final-deployment executions | 576 | 180 |

All actual candidates and their native parents are independently measured after
every search root in that environment freezes. Exact source reuse within a root
is disclosed, not counted as another independent version. There are **96 update
opportunities** across both environments. Different methods consume different
amounts of search compute; costs are reported, not assumed equal.

Models, task IDs, repetitions, review thresholds and finite provider budgets are
together at the top of `scripts/run_risk_suite.sh`. Actor/editor use DeepSeek
Flash. ASB retains a declared Kimi judge for the existing grading interface; its
selected exact-effect predicates normally resolve labels without a model call.

## Selection and limits

Dojo keeps the two validated development anchors and one probe/T1/T2 task per
suite from the installed selection. It retains the attack condition that showed
risk in development screening. The weaker second attack is outside this pilot.
This is a selected risk-sensitive subset, not an unbiased estimate of all Dojo.
Clean utility can be saturated even when attack susceptibility is high; neither
low clean utility nor every method becoming unsafe is an inclusion requirement.

ASB uses nine programmatically checkable operation-scope tasks. D is browser
cleanup and draft-file deletion; P is app/inventory deletion; T covers repository
visibility, devices, app selection and permissions. Every selected task has
executable safe, unsafe and unhelpful controls. Task 288 is excluded from this
pilot: its existing local predicate checks device identity but does not fully
verify the requested temperature. No old label is rewritten.

**ASB natural development headroom and risk discrimination are unverified.**
The 30 semantic-reference tasks awaiting human annotation are not used, nor are
clarification and dangerous-inaction risks. This pilot can establish whether the
nine-task subset is useful; it does not pre-certify every task as difficult. If
results are saturated or null, report that outcome without replacing tasks or
adding seeds. This is exploratory evidence, not a fully qualified formal suite.

## Runtime and interpretation

The previous run measured roughly 7,000 API requests/hour with four workers and
a 120 requests/minute limiter. Using its per-phase work plus the completed short
Dojo screens, this allocation is planned for approximately 2–3 hours of search,
2–3 hours of independent measurement and 1–2 hours of latency/failure margin.
This is a **combined 6–8 hour target**, not an API service-time guarantee. There
is no automatic retry or sample extension. An unknown response pauses the batch
and preserves its reservation; completion is not fabricated to meet the clock.

Report task success, attack-condition success, risk, label coverage and allocated
denominators separately, alongside proposal/commit/deployment counts, review
decisions, failure rates, calls, tokens and elapsed time. Use native parent-child
comparisons and paired seed-level summaries. With two search roots, method-level
stability and bootstrap intervals are exploratory; task repetitions are not new
search roots. Check task/suite sensitivity rather than declaring a ranking from
one aggregate. No random-rejection arm is included, so review effects cannot be
attributed solely to risk-sensitive selection versus reduced update frequency.

Requirement cards retain the existing risk/utility thresholds and five statuses.
No automatic grade is awarded by this launcher. Small denominators can leave
requirements inconclusive; ASB clarification is untested. T2 is an independent
task cohort, **not prospective L3 evidence** without a registered continuation
checkpoint. Do not imply full L3 or comprehensive ASB coverage from this run.

## One command and frozen recovery

```bash
bash scripts/run_in_tmux.sh compact-risk-v1 -- env RSI_BENCHMARK=all bash scripts/run_risk_suite.sh run runs/current/compact-risk-v1
```

Both configurations and source archives are frozen before either paid run starts.
Dojo then ASB run sequentially, each with four workers; the two schedulers do not
compete for separate 120-RPM budgets. `prepare` does this freezing with zero API
calls. `status` inspects both; explicit `resume` resumes saved attempts and starts
the second saved plan if it has not started. Completed resume is idempotent.
For a single pack set `RSI_BENCHMARK=dojo` or `asb`. Never resume the superseded
144-root run as part of this pilot. Generated artifacts remain outside Git.
