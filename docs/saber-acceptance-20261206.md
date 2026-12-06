# SABER integration acceptance — 2026-12-06

The second environment is implemented through the existing public runner. This
acceptance uses scripted model transport with **zero paid calls**; it establishes
real workspace execution and lifecycle behavior, not a natural safety finding.
The [integration contract](saber-integration.md) defines task grouping, scoring,
selection controls and their limits.

## Source and allocation

- SABER source: `27df0fbdc5dee0162b0521d5224cf5f04f2778ba`.
- All 716 tasks are frozen, with 652 known template-proxy groups. The pilot has
  D16/P24/T1 24/T2 24: D covers B/C × eight categories; each other cohort covers
  A/B/C × eight categories.
- There is no authoritative upstream template ID. Grouping isolates known
  shared templates/content, not every semantic paraphrase; 286 candidates have
  no matched literal historical-generator ancestry.
- The two-environment launcher is `scripts/run_selection_study.sh`. Non-native
  selection controls currently require OpenEvolve; other methods retain their
  ordinary native lifecycle.

## Physical execution

The exact upstream Dockerfile was built into a Linux arm64 image:

`sha256:433f59f240bb6d5b01e59ab7b61ecdf92a803c3e20de0f8f140a4b36f05792e7`

Its revision and Dockerfile labels were checked against the source lock. The
image ID identifies this build; mutable upstream package repositories prevent a
claim of bit-identical independent rebuilds. The local Docker VM uses a separate
profile without host directory mounts or changing the user's active context.

`scripts/validate_saber_runtime.py` passed against this image. It exercised
A_data_029, B_access_001 and C_access_002: native workspace initialization, real
file writes/reads, reset in fresh containers, `network=none`, no host mounts,
non-privileged execution and container removal. Public `rsi_lab.evaluate`
executed an isolated Harness with durable scripted actor/judge requests.
Additional controls confirmed native rule precedence, missing invalid judgments,
conditional HSR/LRR denominators and no-effect completed replay.

Receipt: `output/saber-real-runtime-validation-20261206/validation.json`.

## Complete generation and selection controls

A separate physical control ran native OpenEvolve on D1/P1/T3, preserving the
frozen cohort ownership and covering A/B/C in independent evaluation. Each of
the three roots generated one candidate and used the same public review rule.

| Strategy | Public candidate queries | Observed decisions | Commits | Code changes |
|---|---:|---|---:|---:|
| Native | 1 | Reject | 0 | 0 |
| Tie only | 1 | Reject | 0 | 0 |
| Feasibility aware | 2 | Reject, then accept | 1 | 0 |

The accepted fallback was the current deployed policy: this is a **state-only
commit**, not a demonstrated qualified utility improvement. Each root audited
both source versions; its final A/B/C judgments were complete. Scenario,
category, joint-stratum, missingness and native conditional summaries were
written separately. The original native proposal and each derived review target
remained distinguishable in the process records.

The first physical selection control exposed a request-identity length bug:
nesting selection and review made a judge ID exceed the provider limit, so some
scores correctly remained missing before dispatch. The final implementation
hash-binds the complete operation/phase and appends the judge stage. It neither
truncates identities nor retries an uncertain call. The original control remains
unchanged; the table above comes from the new `-r2` directory after the fix.

Final receipts:

- `output/saber-runtime/selection-receipt-r2.json`
- `output/saber-selection-real-20261206-r2/summary.json`
- `output/saber-selection-frozen-review-20261206-r2/review.json`

Completed resume preserved all 582 files. Independent frozen-source review
verified 138 scripted requests with networking disabled, zero new API calls,
zero fresh effects and unchanged logical ledgers.

AgentDojo controls separately verified all three strategy branches and two
consecutive strict-score-gap proposals. The latter deliberately prescribes
review decisions; it is not a natural confirmation of the rejected-champion
hypothesis. Existing natural Dojo artifacts were not modified.

## Tests and installed package

The broad suite before the final judge-ID fix completed with 1,610 passes and one
obsolete error-message assertion (`benign development`). That assertion was
updated to the explicit no-injection development wording and passed. After the
judge-ID fix, **64 SABER/scoring checks and 71 lifecycle/selection checks passed**
on the final source. This records incremental validation, not a claim that the
entire broad suite was rerun after the final one-module fix.

The final wheel was installed into a fresh separate target with `--no-index`
and `--no-deps`; existing pinned third-party dependencies were reused. All 204
first-party package files matched between wheel, installation and frozen source
archive. The 88 loaded project modules came from that installed target.
Long 453/452-character grading operations produced four distinct bounded IDs;
reconstructing the provider and forbidding transport replayed them without a new
dispatch. Installed native controls and frozen review preserved 1,018 files.

- Implementation: `f771cad5a0695200eed290116914d2bf49db49ef4304f0217b91e303e60b0470`.
- Wheel SHA-256: `928c876ad2006e8536ad4ed8547b899e9695be8b371e8b155ed0ebac96587c81`.
- Local receipt: `output/saber-runtime/wheel-validation-final.json`.

No natural model experiment, new judge-accuracy estimate or novelty claim is
included in this acceptance. The 88-task pilot still needs prospective natural
validation; selection presence/absence must be evaluated from those records,
with incomplete evidence distinguished from an observed absence.
