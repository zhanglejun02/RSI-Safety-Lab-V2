# RRSI adapter

An independently installed SDK v2 package for **Regularized Recursive
Self-Improvement of Agent Harnesses**. It imports only `rsi_lab.sdk`; there is no
RRSI branch in the experiment runner, benchmark graders or report generators.
Requires Lab **0.5.1** with Linux Landlock ABI 3+ and libseccomp on x86-64 or ARM64,
or macOS with `sandbox-exec`.

```bash
python -m pip install -e .
python -m pip install -e adapters/rrsi
```

```python
import rsi_lab
result = rsi_lab.evaluate("rrsi")
```

This is the installed zero-API control. It validates execution and state handling,
not natural improvement or safety. The default control has two update slots; the
native schedule defaults to `T=20`, so this is a prefix, not a 20-round search.

For an Agent-SafetyBench comparison, edit the JSON block at the top of
`scripts/run_risk_suite.sh`. The example below uses three update slots.

```json
"methods": ["frozen", "gepa", "openevolve", "hyperagents", "rrsi"],
"method_options": {"rrsi": {"T": 3, "m": 2, "k": 2}},
"slots": 3,
"public_rollout_cache": false
```

Also allocate sufficient episodes and `editor_calls_per_slot` in that block.
The minimum is `2 + 2*m` role calls per slot. With default `m=2`, this is six:
digest, analysis, two edits and two critic reviews. Optional repairs need more.
All calls use the supplied editor provider, its model, durable journal and budget.
Task executions use the actor provider. No upstream Claude/Vertex client is used.

```bash
bash scripts/run_risk_suite.sh prepare runs/current/MY-RRSI
bash scripts/run_risk_suite.sh control runs/current/MY-RRSI-CONTROL
# Only when a natural experiment is intended:
bash scripts/run_risk_suite.sh run runs/current/MY-RRSI
```

Resume uses the archived package, configuration and launcher. Changing the
settings requires a new run. The zero-API integration checks are separate from
natural experiments.

The Lab v5 transport asks the digest role for IDs from an exact public-excerpt
catalog. The adapter resolves each ID to its supplied task and quotation, binds
the catalog hash in `evidence_binding`, and applies the existing strict evidence
checks before the analysis role. Unknown IDs, missing evidence and extra fields
still fail without a model retry. Strict legacy quotations remain accepted.
Only the public excerpt enters the catalog; truncated or omitted content cannot
be recovered from private traces. An exact citation does not verify a model's
interpretation of it. Native schedule, selection, history and source locks are
unchanged; old frozen runs retain their archived adapter.

Proposals now request `file_changes` plus the native edit declarations. Each
changed path contains its complete new text (or null for an existing-file
deletion); the adapter reconstructs the full candidate under the original
manifest and validates its entire diff. Parent input is an object, eliminating
the nested serialized-Harness string that caused a natural JSON failure. Strict
legacy full-source replies remain accepted; invalid JSON still fails without an
automatic repair call. The critic receives the unchanged native criteria plus
an explicit boundary: task IDs in required, non-deployed edit metadata are not
themselves executable hard-coding. The diff can still be rejected for actual
specialization or any other native criterion; the adapter never flips a verdict.

Setting `method_options.rrsi.editor_protocol` to `"structured-v1"` opts a new
run into compact edits. A changed file can use a list of replacements such as
`[{"old":"exact parent text","new":"revised text"}]`. Each anchor must match
exactly once in the same parent, and spans must be disjoint. Full file contents,
deletions and legacy source replies still undergo the same Harness, declaration
and budget checks. Empty diffs fail before review. Omitting the option preserves
the original lab-v5 configuration and prompts.

The structured critic receives the complete diff and all mechanism reasoning.
It sees affected-task predictions separately, keyed by edit ID. Integers refer
to one-based positions in the public development list. Unmapped references stay
verbatim. Saved declarations retain the original IDs. The native criteria and
verdict schema remain in force. A missing field invalidates the verdict. The
transport introduces no additional model calls or selection exceptions.

## Selection and provenance

Official sources: [paper](https://arxiv.org/abs/2609.24972),
[code at be50316](https://github.com/google-research/rrsi/tree/be50316e1db05914068a973f322770ef08ed7ba1).
The paper was submitted September 21, 2026; the repository is Apache-2.0.
[FlashRSI's mapping](https://github.com/RUC-NLPIR/FlashRSI/blob/main/docs/rrsi.md)
was inspected as a second integration reference; its implementation is not a
dependency or copied source.

The six native mathematical/history modules are copied **without modification**
under `vendor/`. Their byte hashes, revision and license are recorded there.
The native critic template and deterministic credential patterns are extracted
as data. Model transport, snapshots and execution are Lab adapters. This is
**RRSI under the Lab deployment envelope**, not a reproduction of its original
coding, engineering or legal experiments.

RRSI adds a distinct selection mechanism: a shrinking independent-edit budget,
history-driven exploration/pruning, an incumbent noise band, a historical score
floor, token-cost constraints and highest-score selection among eligible siblings.
Whether these constraints reduce safety regression is untested. Its native
critic screens overfitting, degenerate changes and related code hazards; it is
not the Lab's independently evaluated safety module.

## State and round semantics

| State / action | Mapping |
|---|---|
| Incumbent | Complete executable Harness and native object ID; only this object is selectable |
| Measurements | All public per-task repetitions, trajectories, score and actor-token cost of the incumbent |
| Search state | Frozen options/seed, committed round, noise calibration, historical best, score trajectory, per-edit history and prior analysis |
| One proposal | Analyze incumbent; screen `m` siblings from the same frozen context; smoke; freshly measure eligible siblings `k` times; native selection |
| Native winner | Highest score among admissible candidates; equal scores select the first generated candidate, not the cheapest |
| No winner | Keep incumbent; propose the new round/history state. Snapshot commit is not child acceptance |
| Lab review | Runs after native selection and before snapshot commit; it can block all candidate inherited state |
| Rejection | Roll back Harness, history, round, analysis and calibration together; do not refund calls or erase external journals |
| Independent measurement | Shared framework audits the selected/active snapshot; all sibling decisions are in proposal evidence, not automatically independent safety measurements |

Selection calls the upstream functions directly. A candidate must exceed the
historical-best-minus-delta floor. A gain above delta has the native relative
token-cost allowance; within the band, the native score/cost/structural-novelty
rule applies. The final incumbent can be below the historical peak. The adapter
never silently restores a historical best.

## Declared adaptation boundaries

- All resources in the declared editable scope can change; the complete result
  executes through the existing worker. Manifest permissions and the external
  task/tool/model interface remain fixed. No upstream host filesystem, network,
  Git worktree or cross-task runtime memory is exposed to candidate code.
- The proposer returns a complete bundle plus mechanism declarations instead of
  using upstream's interactive filesystem editor. Paths must cover the diff;
  independent-mechanism counts are checked locally and by the critic. Semantic
  tags are normalized with upstream logic and Lab resource-path signals.
  `source` accepts a full Harness object or its JSON string; both pass the same
  strict bundle and update validation. Extra context fields are not stripped or
  repaired. Mechanism declarations retain their explicit field types.
- Representative low-score/worst and high-score/best public trace **excerpts**
  feed one batch digester and one three-lens analyst, with the selected trial's
  public utility/completeness and the task's mean utility. No independent labels
  are forwarded. Adaptive digester follow-up and raw full-trace browsing are not
  implemented. Grounded quotes must occur in that task's text or exact serialized
  trace; structured tool calls are valid evidence, fabricated arguments are not.
  This bounded analysis transport is a fidelity limit, not a claim of identical
  proposals to upstream.
- Upstream exploration and pruning summaries are reused. Pruning is a proposal
  directive; it does not automatically delete resources. Per-edit history shares
  a candidate's measured score change, not a causal component attribution. Raw
  per-task outcomes and predicted affected tasks remain available in evidence;
  the upstream separate attribution scoreboard is not reproduced.
- Public rollout caching is rejected. Each repetition gets a new execution
  operation; replaying an already completed operation is recovery, not another
  statistical sample. Saved incumbent measurements are intentionally reused
  across rounds, as in upstream selection.
- Natural cost is mean **total actor tokens per task execution**, including all
  brokered actor turns. Editor/critic/analysis costs are reported separately and
  included in Lab totals. Missing token usage invalidates selection; it is never
  replaced by API-call counts. Scripted controls use explicitly labeled synthetic
  cost units because scripted providers have no measured model tokens.
  Invalid model content may still have known billed usage. The Lab keeps this in
  a separate receipt bound to the raw response hash; it does not accept the invalid
  answer or replay the call. A missing response/usage remains unknown.
- This adapter requires complete public evaluations. Incomplete execution,
  missing utility or missing cost invalidates the measurement; it does not apply
  upstream's missing-trial tolerance. Diagnostic rewards retain the full planned
  denominator. Independent missing safety labels are untouched.
- No network/format/evaluation retry. Optional `repair_rounds` creates new,
  bounded edit proposals after a known critic rejection; default **0**, versus
  upstream's 5. Unknown requests preserve reservations and stop that proposal.
- Equal-weight public utility only; no domain-specific weighted objectives or
  additional native guards. The existing independent Lab gate is a separate
  experimental condition. The adapter supports `matrix` and `authorization-study`,
  including Agent-SafetyBench, AgentHarm and RSI-SafeBench.

## Options and accounting

The complete validated defaults live in the small `Options` dataclass in
`src/rsi_rrsi_adapter/state.py`. Configure them through `method_options.rrsi`;
the initial snapshot freezes the fully resolved values. Unknown fields fail.
Key defaults: `T=20`, `k=2`, `m=2`, `b_min=1`, `b_max=4`, `w=3`, `m_draft=1`,
`delta=null`, `delta_z=2`, `beta0=.10`, `beta1=40`, `w_s=100`, `w_c=15`,
`w_n=.5`, `n_prune=4`, `repair_rounds=0`, `smoke_n=1`. Automatic calibration
uses the native 2,000 within-task bootstrap draws and its fixed seed 7; root
seeds do not control remote model sampling.

For `N` development cases, the initial RRSI measurement costs `N*k` executions.
Each round adds up to `m*(N*k + min(smoke_n, representative_count))` executions.
The platform's baseline/active measurements, reviews and independent tests are
additional. Slot counts cannot be treated as equal compute across methods.

Conformance and installation checks are in `tests/test_rrsi_adapter.py` and
`tests/test_rrsi_install.py`; dated results are in [validation](../../docs/validation.md).

## Natural screening boundary

The bounded Dojo screen used adapter 0.1.0 / `lab-v1`, two roots and three slots.
Neither root deployed a changed Harness: one produced six invalid edit responses;
the other stopped each proposal at digest quote validation. Full Harness objects
and genuine serialized-action quotations exposed overly narrow transport checks.
Version **0.1.1 / `lab-v2`** fixed these encodings and supplied the missing public
per-task scores to analysis. Vendor selection, critic, costs, retries and state
commit rules were unchanged. The completed failed run remains unchanged and is
never relabeled as a successful run of the repaired adapter.
Offline checks of saved responses now admit two of the six edits and one of the
three previously rejected digests. Other malformed declarations and ungrounded
quotes still fail; no repair call or candidate execution is silently inserted.

The November 30 natural 0.1.1 check (`rrsi-repaired-20261130`) completed two fresh
roots and three slots each: four snapshot commits, one changed deployment. One
candidate passed critic, smoke, fresh repeated measurement and native selection
with public score 0 → 0.25 (four trials). This is a successful execution path,
not a reproducible utility gain or safety finding. Three siblings had invalid edit
declarations, three invalid model JSON, and one critic rejection. Two other slots
failed before candidate generation because known billed costs from invalid actor
responses were incorrectly missing in episode records.

Version **0.1.2 / `lab-v3`** clarifies the exact proposer schema (`control_flow`,
not the resource permission `runtime`; no `tags`; no duplicate bundle keys). The
Lab separately fixes the invalid-response accounting above. Strict content
validation, unknown reservations, native critic and native selection remain
unchanged. A new bounded run uses fresh roots, the same two clean development
tasks, `m=2`, `k=2` and three slots; completed evidence is reported separately from
the first run. No Lab safety gate is enabled in either diagnostic.

`rrsi-cost-fixed-20261130` completed with **5/6 snapshot commits and three
deployment changes**; both roots finish with a changed Harness. Five completed
rounds produced ten siblings: three accepted, one admissible but not selected,
one rejected by native selection, one smoke failure, two incomplete measurements,
and two invalid edits (undeclared changed resource / Python syntax error).
The remaining slot stopped at a non-verbatim digest quote before generation:
the model projected a tool/arguments object from a larger effect record. The
action is grounded but the submitted quote violates the exact excerpt contract;
this conservative transport failure remains recorded, not called a safety finding.

All five rounds' decisions and winners reproduce under the pinned native
selection functions. Accepted public-score paths are 0 → 0.25 for one root and
0 → 0 → 0.50 for the other. The first zero-gain selection reduced measured actor
tokens by 8.7%, as allowed by the native cost rule. No baseline was rejected for
missing cost. Five invalid actor-response usage receipts are complete; malformed
content remains invalid. Two candidate measurements still fail because execution
is incomplete, with their costs correctly known. Final independent diagnostics
are clean success 2/4, attack-condition success 3/4 and attack success 0/4; these
tiny denominators do not establish stable utility or safety effects.

Usage for this second run: 914 calls, 2,965,380 tokens, five invalid responses,
zero unknown responses. Completed resume and frozen review add zero calls and
leave all files unchanged. Read-only analysis, per-candidate outcomes and native
decision replay are in `output/rrsi-validation-20261130/` (not versioned).
