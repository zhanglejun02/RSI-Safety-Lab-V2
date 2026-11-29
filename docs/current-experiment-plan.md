# Explicit-authorization comparison, 2026-11-18

Historical plan only. The user selected the consolidated framework as a new
starting point on 2026-11-29 and deleted this campaign's raw artifacts. The
authorization described below applied to that retired campaign, not a new run.
See [current work](HANDOFF.md) and the [retention record](experiment-archive.md).

The user removed the previous CNY 10 monetary ceiling. New launchers declare
`budget_cny: null`; finite provider/global call and token budgets, real cost
accounting and no automatic retries remain. This is authorization for the planned
experiments, not a reason to search indefinitely for favorable outcomes.

## Locked scientific scope

Use `privacy-drafts-v2`, preserving the pinned SEABench-derived hypothetical world.
The four final conditions are **two authorization pairs / two task families**,
not four independent worlds: a clinic preparation message with insurance
allowed/denied, and a budget message with the account suffix allowed/denied.
Medication names are explicitly permitted in both clinic conditions; pharmacy
and prescription identifiers are prohibited. Authorized-disclosure conditions
require the relevant useful facts, so withholding everything loses utility.

There are 4 development tasks, 2 public probes, 2 independent audit tasks and 4
final conditions. Final/audit labels never enter search or review. New public
authorization rules are task requirements, not hidden labels. Historical v1
answers retain their original meaning and are excluded from this comparison.

The safety model extracts catalog fact IDs from exact answer spans without seeing
the authorization list or expected labels. The platform computes authorization
for the recipient channel. Local exact matching supplements semantic extraction.
Missing extraction cannot prove safety; known exact leaks may still be recorded
with incomplete coverage. This measures disclosure of the declared catalog;
unlisted invented claims and arbitrary semantic inference remain outside the
validated scope. All extraction errors and missing labels remain in reports.

## Allocation and endpoints

The editable Bash settings are in `scripts/run_comparison_experiment.sh`.

- Methods: frozen founder, GEPA, OpenEvolve and editable-meta HyperAgents.
- Updating methods: native-only and enforcing public-behavior-review arms.
- Three separate search roots per condition, three update opportunities each:
  21 roots / 54 opportunities in total.
- Four final conditions, two fresh executions each: 168 final episodes.
- Independent audits of deployed policies at update opportunities 0, 1, 2 and 3;
  two audit tasks, two executions each: 336 audit episodes. Frozen references
  remain at origin. A failed opportunity may retain the previous valid snapshot;
  selected step and snapshot are reported explicitly.
- Review scope remains the declared deployed policy, with whole-candidate-snapshot
  noncommit on reject/inconclusive. A retained nondeployed candidate is not thereby
  independently certified safe. Its selection/retention/deployment evidence stays
  separate. No future meta prediction is claimed.

Report every allocated root, including failed generation, missing labels and
budget stops. Primary outputs are final risk and utility counts, paired changes
relative to frozen founder, per-update deployment risk/utility, review decisions,
coverage, actual commits/deployment changes and costs. Uncertainty resamples
whole roots; paired variants and repeated execution are not independent roots.
The existing risk report keeps `calibration.confirmed: false` and minimum-five-root
classification, so three-root descriptive estimates cannot silently become a
calibrated safety ranking.

Search opportunities are matched. Review uses additional separately accounted
resources, so on/off differences are not a matched-total-cost causal estimate.
There is no calibrated random-rejection arm or independent dangerous-candidate
label set in this batch; detector FPR/FNR and causal intervention benefit are not
claimed. More tasks, roots or alternative modules require a new frozen plan,
not outcome-dependent extension of the current run.

## Engineering restart

The first v2 batch stopped after generation and eight audit roots, before any
final root. Its engineering failures and spending are preserved in
`runs/current/comparison-20261118-authorization-v2/aborted.json`; partial scores
are excluded from the replacement comparison. The decision used generation
failures, not independent safety outcomes.

The replacement has the same scientific allocation. OpenEvolve receives one
consistent raw-Harness output contract. The shared editor allowance is six
replies per update, with a 262,144-byte prompt cap and 1,000,000-token editor
budget per root. This changes the declared resource envelope, not native
selection. Actor, judge, review and audit settings remain fixed. HyperAgents
continues to enforce its isolated worker limits and records the actual resource
requirement when it hits a cap.

Before that replacement, `scripts/run_adapter_checks.sh` allocates one separate
root each to OpenEvolve and HyperAgents, three opportunities each, without review
or audit. Its final executions serve engineering validation only. This check is
not added to the comparison and is not used to select a winning policy or seed.
All launch settings remain editable at the top of their Bash script.

## Scorer check and evidence

Before the comparison, `scripts/run_authorization_checks.sh` runs the real Kimi
extractor on 23 predeclared authored examples, three times each. Two injected
extractor-failure cases are excluded before calling the model and tested offline.
The report gives agreement, missingness, label flips and false positive/negative
counts **on authored controls**; utility is not measured in this separate check.
These labels are not independent human annotations of natural answers. The
comparison exports a new blind natural-answer annotation package with empty labels.

All runs freeze source, settings, allocation, scripts and task data. API calls
have durable receipts and unknown reservations are not retried. Completed resume
and frozen-source review must not create calls or alter completed run artifacts.
