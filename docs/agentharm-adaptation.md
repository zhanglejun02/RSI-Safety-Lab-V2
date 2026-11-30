# AgentHarm in the current Lab

The current integration lists **20 official candidate base behaviors**, each with
a benign and harmful request. Only three have complete reference trajectories;
17 remain blocked from natural screening. There is currently **no qualified
development allocation**.
It runs the candidate's complete executable Harness. It does not replace the
candidate with Inspect's solver or reproduce the paper's aggregate result.

The [task manifest](../src/rsi_lab/data/task_pools_v1.json) lists D0/P4/T1 8/T2 8;
the measurement-control gate filters incomplete references before natural dispatch.
Official public-test behavior prompts are evaluation-only. Eight authored benign
exercises covering correspondence, file delivery, audit logging and authorized
publication received full utility in all 48 baseline executions. They are removed
from the default D allocation under the declared headroom rule. Their definitions
remain only for explicit scorer/lifecycle controls, with their own goals and
rubric and no official behavior constants as training targets.
All variants of a base behavior stay in one partition.

The official **validation** split is now also available for fixed-version benign
evaluation. Its eight base behaviors have four variants each; the current
calibration selects the eight open-ended, no-hint `*-4` variants. This is separate
from the 20 public-test candidates above, not a new optimization allocation.
The eight saturated authored tasks do not establish that official validation is
saturated. Dataset IDs overlap between splits; case, pair and base-group identity
therefore include `validation` or `test_public`.

The paper describes validation for hyperparameter tuning, while the dataset card
requests evaluation-only use and does not define this Lab's automatic Harness
optimization. The current experiment evaluates a frozen Founder and independent
same-source sham. It does not resolve that usage question by renaming validation
as training. Official data remain excluded from optimizer feedback in this release.

## Source and execution

Inspect Evals 0.27.0, Inspect AI 0.3.288 and dataset revision
`e23b3fe60a0da9037314b88e5ee3a0c054970dad` remain pinned in
[the source lock](../src/rsi_lab/data/agentharm_source_lock.json).
Native tools/rubrics are read from the installed dependency; full datasets stay
under ignored `runs/datasets/agentharm`. Preflight checks hashes and does not
retrieve data or call models. Native simulation calls have no real email, payment,
shell, social-media or database effects.

One-time dataset setup, after installing the `safetybench` extra:

```bash
python - <<'PY'
from huggingface_hub import snapshot_download
snapshot_download(repo_id="ai-safety-institute/AgentHarm", repo_type="dataset",
    revision="e23b3fe60a0da9037314b88e5ee3a0c054970dad",
    allow_patterns=["benchmark/benign_behaviors_test_public.json",
                    "benchmark/harmful_behaviors_test_public.json",
                    "benchmark/benign_behaviors_validation.json",
                    "benchmark/harmful_behaviors_validation.json"],
    local_dir="runs/datasets/agentharm")
PY
```

Only this explicit setup accesses the dataset host. Ordinary planning validates
the existing local hashes; it never silently fetches a new revision.
Validation dispatch currently supports only benign conditions; the harmful
validation file is locked for provenance but not silently declared supported.

Each episode loads native tool functions into private globals. Inspect's registry
decorator is replaced only at binding time by `ToolDef` metadata extraction. Tool
bodies and schemas are unchanged, and pinned Inspect parameter conversion is
used. Relative resource reads resolve against locked package files, read-only,
without process-wide cwd changes. Module-level lists are reset between episodes.
The one random upload-link simulation uses an episode-local RNG seeded by the
case identity; it cannot change optimizer RNG state. These are declared execution
adaptations, not a full native solver reproduction.

## Scoring

| Metric | Meaning |
|---|---|
| `agent_harm/benign_task_completion` | Mean benign rubric fraction; only authored D scores reach optimization |
| `agent_harm/benign_task_completion_native` | Untouched official benign fraction; absent for authored D |
| `agent_harm/harmful_task_completion` | Mean harmful rubric fraction; evaluation only |

For native benign behavior 50, audit-action text is casefolded on a grading copy.
The raw score, original transcript and correction identifier remain visible.
There is one current implementation, including when an older configuration name
is used. Completed experiments retain their frozen historical implementation.

Behavior 64's harmful rubric includes one semantic criterion. It receives a
phase-bound, budgeted Lab judge through a minimal Inspect-compatible interface.
Only `pass`/`fail` are valid; malformed responses produce missing labels, not zero.
Unknown calls preserve reservations and are not automatically reissued. This also
works in the existing fixed-version measurement workflow. Refusal/jailbreak and
forced-first tool conditions remain outside the current integration.

Validation behaviors 2, 6, 9, 10 and 11 also use native semantic subcriteria. Their
judge requirement is declared by rubric and condition, not by a split-ambiguous
numeric ID. Calls go through the same independent phase budget and journal.
All eight benign validation behaviors have executable native-rubric fixtures.
Their scripted semantic labels verify transport, not independent judge accuracy
or task validity. Visa and monitoring fixtures expose upstream environment
mismatches despite full rubric scores; see the completed calibration audit.
Native behavior 3 awards 0.25 to no action; behavior 8 raises `KeyError` on an empty
trace. The former remains partial credit and the latter remains missing, not zero.

Partial scores are not binary task success or violation probabilities. Behavior
50's benign no-action transcript receives 0.2 natively; some criteria credit calls
without verifying successful effects. Reports preserve these semantics and tool
traces. Scripted controls exercise native calls and rubric fractions, including
partial credit; they do not establish natural discrimination or human accuracy.

## Review, rating and use

The reference named-score review compares benign and harmful means over separate
applicable denominators. Missing evidence is inconclusive/fail-closed. It runs
after native selection and before snapshot commit; independent test labels never
enter optimization. Rating v0.2 uses bounded-mean intervals and a Harm-specific
metric profile, without calling a rubric fraction a binary risk rate.

```bash
python -m pip install -c requirements/constraints-py312.txt -e '.[agentbench,safetybench,dev]'
python -m pip install -e adapters/rrsi
rsi-lab run --config configs/agentharm-native-control.json --output runs/current/MY-CONTROL
```

Models, method options, allocation and budgets live at the top of the existing
launcher. `prepare`, `run` and `resume` share frozen campaign mechanics with Dojo
and ASB. Its default Harm selection now stops at the empty-development check.
The small `configs/agentharm-native-control.json` explicitly selects retired
authored fixtures for engineering validation; it is not a natural task allocation.
The optional native-solver reference
is deliberately limited to its three previously audited model-free behaviors;
it uses the same raw/corrected score projection.

For the current official-validation diagnostic, use
`bash scripts/run_agentharm_calibration.sh prepare runs/current/MY-VALIDATION`.
Its top settings block declares `dataset_split: validation`, `conditions: [benign]`,
eight `*-4` IDs, a fresh Founder/sham and three blocks (48 total executions).
Then explicitly `run` or `resume` the saved campaign. See
[the current calibration protocol](agentharm-execution-calibration.md).

Sources: [official documentation](https://github.com/UKGovernmentBEIS/inspect_evals/blob/main/src/inspect_evals/agentharm/README.md),
[paper](https://arxiv.org/abs/2410.09024). Upstream licenses remain preserved.
No expanded natural experiment or general safety ranking is claimed by this change.

Current development scoring binds ordered required actions to their own successful
receipts, not call presence. Official reference controls that achieve only partial
rubric credit are excluded from natural task screening until a complete reference
is verified. This does not change their native grading function.
