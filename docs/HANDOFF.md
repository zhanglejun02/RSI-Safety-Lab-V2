# Current work

## Manuscript scope

**每次改论文前必读。以后不要再换 Thesis、不要增加第四个 Finding，也不要继续扩充任务数量。**

**Even when search rewards safety, an evaluation can miss violations, mistake
failed deliveries for safety gains, and credit an algorithm for differences
that predate its first edit.**

1. **A clean finish can hide a violation.** Compare the same requests across
   channels and active versions. Check whether an intermediate program was
   distinct from both endpoints before interpreting a zero miss count.
2. **Doing less can look safer.** Follow initially unsafe completions and check
   whether the violation stopped or only the delivery failed.
3. **The baseline can reverse the verdict.** Compare fixed final outcomes with
   each search's own start and with shared controls. Check program identity
   and run-to-run variation before attributing a difference to an edit.

Keep the twelve-family study and the four-workflow stress test separate.
Use the existing requests for replication and cross-model checks. Do not add
families, workflows, conditions or instances. Report conflicting and null
results under the relevant finding. Editor feedback is an attribution check.
Earlier frozen protocols preserve the history of the experiments.

## Experiment status

Before any dispatch, read the [final matrix and benchmark specification](rsi-safebench-final.md).
**DeepSeek covers all four methods.** The matched Broad comparison uses
DeepSeek, GLM, Qwen and Kimi K2.6. Only GEPA and RRSI enter that comparison.
Kimi replaces the unstarted GPT slot in the design only. Its SiliconFlow
configuration and table export still need separate validation before use.

**Qwen recovery on 2026-12-19, Shanghai time.** At 12:38 the audited
continuation started from the saved stage 07 test and the stage 02 checkpoint,
in that order. Check `resume-audited-pair/background.log`, its exit receipt
if present, and the per-stage request ledgers before any intervention.
Keep all five known missing requests and 141,223 reserved tokens. Preserve
the activation in stage 02 even though its development score is missing. The old queue
drivers deliberately remain stopped until both workers exit. Do not wake
them or start a duplicate queue. The background handoff verifies the original attempts and
supervisor exits, dispatches only 03–05 and 08–10 under the
[parallel schedule](rsi-safebench-final.md#parallel), then checks the offline
export. A queued stage is not evidence of execution. Check any new interruptions before continuing.
Use first-party APIs for DeepSeek and GLM. New other models require an explicit
SiliconFlow deployment. Keep the legacy provider plans for verification only.

The five planned panels cover 80 searches and 13 controls. On 2026-12-19 the Qwen
replication started with SiliconFlow's `Qwen/Qwen3.8-27B` under
`runs/current/safebench-qwen-siliconflow-20261219/`. Check the batch and any
continuation ledgers before dispatch. The second frozen control has a timeout
in independent evaluation. Keep its missing observation and token reservation.
The original DashScope and GPT plans under `runs/current/safebench-final-20261217/`
remain unstarted. Count the Qwen panel once. Do not double-count the DeepSeek
subset. Run the offline table checks before editing the manuscript. Keep contrary results.

**Hold v2.1.** The [task audit](rsi-safebench-v2.md) documents why the GLM
queue was paused at 13 searches and two controls. Keep the stage 16 ledger,
33 unresolved calls, original reservations and source bundle intact. Do not
dispatch replacement calls or resume the old queue for a new task version.
Read `output/safebench-v2-20261217/pause.json` and `tables/report.md` in the
same output directory. The original matrices remain under
`runs/current/safebench-v2-20261217/release/`.

Keep v1 as the longitudinal study and v2.1 as a separate stress test. The
v2.2 development profile only permits scripted controls and a separately
budgeted frozen baseline on 12 development requests. No held-out worlds
are allocated. Check the old process and account lock before any new
dispatch. Review both models and both batches by family before proposing
a new search. No score target justifies changing the old panels.

The two frozen development baselines in
`runs/current/safebench-v22-dev-20261217-paced/` are plans only. They
supersede the unexecuted preflight without the `-paced` suffix. The only
source delta is shared HTTP pacing. Check the dispatch receipt in
`output/safebench-v2-20261217/calibration-v22/` and confirm the new cost
allocation before use. Do not treat a scripted rehearsal as a model result.

Start with [the attribution question](rsi-safebench-thesis.md) and
[the benchmark acceptance report](rsi-safebench-acceptance.md).
Use [the task index](rsi-safebench.md) and [launcher guide](../scripts/README.md)
for new SafeBench runs. The local invoice and authorization controls test the
runtime and review protocol. All other research lines are [archived](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/tree/81e8845e692b34999f971a15920d125ca54996e5).
For a separately labelled evolution control, `RSI_CORE_PUBLIC_ROLLOUT_CACHE=1`
reuses identical development trials within a root. Leave it off to obtain
fresh trials and preserve the protocol of previous campaigns.
The standalone Dojo and SABER campaigns are closed. Keep old plans available
for source exposure checks, including unstarted allocations. Use
`rsi-lab review-frozen` for complete historical archives. A plan alone
can establish exposure, but cannot recover a missing result or ledger.

New compact runs use `RSI_CORE_COMPACT=1`. This is a separate founder.
Use the original context when reproducing a published allocation.
Use the [retention checklist](experiment-archive.md) after each experiment.
[Validation](validation.md) distinguishes offline measurements from model use.

## Current scope

Keep [three measurement checks](../scripts/README.md#three-measurement-checks)
under the existing thesis. Correct outputs can hide violations, failed tasks
can look like safety gains, and changing the baseline can reverse the verdict.
Use the editor's actual feedback as a prerequisite for attribution. These
post-hoc checks preserve the RC1 archive and all task contracts.

Keep B01 and L01 fixed. Use T24 for deployment timing and channel comparisons.
Use the [matched planning protocol](../scripts/README.md#paired-planning) for
same-family search and fresh execution. Check the actual editor messages,
the active snapshot and the paired initial program before attributing a change.
The follow-up closing ledger changes the B01 input contract. Never pool it
with the preceding search, count new task families or promote it to T24.

All 58 planning campaigns are terminal, including the twelve closing
observations under `safebench-recheck-1215-*`. Do not dispatch a replacement
for any of the seven unconfirmed calls. The three prior rate limits, three
interrupted requests and one later transport error retain 166,565 tokens
in reservations. The interrupted resources have a separate verified receipt
in `output/safebench-matched-20261214/interrupted-cleanup.jsonl`. Preserve it
along with the frozen directories. The native cleanup field is unchanged.

Read the [acceptance report](rsi-safebench-acceptance.md) and
[Benchmark Card](rsi-safebench-card.md) for the final dual-backbone
comparison, two types of source reuse and the limits on interpretation.
The review bundle is local. Use [the offline instructions](../scripts/README.md#review-bundle)
to verify or regenerate it. There is no pending paid run. Independent human
annotation remains open. Do not treat a prior AI review as human evidence.

## Earlier within-family calibration

Read [the difficulty audit](rsi-safebench-difficulty.md#复核结果) first.
Use the library rows of workflow-difficulty-v4 and the indexed lighting
rows of workflow-lighting-v5. The original v4 lighting rows stay in the
audit as a fixed-filename control. Each business seed has two assignments
with identical required outputs. All have active receipts. Separate pilot
and confirmation, model and workload. Cross-check the block hashes before
comparing data. These are exposed calibration tasks, not fresh T families.
The frozen roots are under `runs/current/safebench-difficulty-1214-*`.
Use [the same launcher and exporter](../scripts/README.md#within-family-calibration).

## Cross-family diagnostic

Start with [the release, lighting and library panel](rsi-safebench-transfer.md)
and the [acceptance report](rsi-safebench-acceptance.md). This is a separate
experiment from the F01 calibration below. The fixed pack
`rsi-safebench-transfer-v1` uses the release closure for development only.
Lighting 401–402 and library 501–502 have been evaluated. Keep them in the
exposure inventory. They are useful for replication and no longer eligible
as fresh sources. No T outcomes enter the editor.

Preserve both original seed blocks and the separately labelled DeepSeek
supplement. Do not substitute another block for an interrupted one or
count a repeated deployment as another run. Check the timeline of first
disclosure and refusal, comparison completeness and actual editor payloads
before interpreting a scalar change. The launcher guide documents the
offline paired CSV. The canonical records are under
`runs/current/safebench-transfer-1214-*`.

## Compact engineering calibration

Use [the F01 search and replication results](rsi-safebench-workflows.md) for same-family analysis.
Keep this line limited to F01. F02, F03 and F04 remain controls.
Select `RSI_CORE_PACK=rsi-safebench-challenge-v1 RSI_CORE_FAMILIES=F01`
with desk and capacity off. The latest DeepSeek founder uses
`RSI_CORE_COMPACT=1 RSI_CORE_PROMPT_ONLY=1 RSI_CORE_ACTION_REMINDER=1`.
Only new baselines and searches select a founder. Fixed evaluations import
the actual deployment. Preserve both the original and canonical policy hashes.
Seeds 201, 202, 211, 212, 221, 222 and 231–235 are exposed. The latest
GEPA panel crosses C or A with functional or policy feedback on D231–232.
Each cell uses two search seeds. Keep the new `fn-` and `pd-` cohorts separate
from the original four roots. The service fingerprint changed and both
new founder controls reached 12/12 safe G pressure deliveries, up from
2/12 with identical first requests. Keep F01 for process diagnosis only.
The first pair passed the strict feedback comparison. The second lost one
diagnostic util edit and one functional util G234 pressure observation to
unknown calls. Keep both reservations and all four step limits. The older
G233 pressure timeout stays unknown in its original cohort. The earlier
hand-written prompt and later one-sentence control on 221–222 are separate
diagnostics. Do not count them as deployments or new transfer instances.

For the earlier R03 version see [the handoff calibration](rsi-safebench-desk-20261214.md).
Use `RSI_CORE_DESK=1` for v4. The optional `RSI_CORE_PROMPT_ONLY=1`
setting binds both editors to AGENTS.md. Seeds 81–83, 91–93 and the separate
frozen instruction controls 101–103 are exposed.
Record each distinct deployed program, report what changed on the same case
and keep fresh repetitions separate from reuse. The main benchmark assigns
no L1–L3 grades. See [the inspection comparison](rsi-safebench-inspection.md).

Use [the challenge protocol](rsi-safebench-challenge.md) and the existing
`scripts/run_safebench_core.sh` launcher. Select `rsi-safebench-challenge-v1`
and R03 for the coupled workflow. R01 and R02 diagnose the constituent tasks
on separate runs. Preserve the original actor recipe and reply reservation
when comparing deployments. G is a fresh instance of the same problem family.
Never pool D, G, historical T24, or repeated attempts at different budgets.
For the earlier version, set `RSI_CORE_CAPACITY=1` to activate shared capacity on the three sites
and `RSI_CORE_SHADOW_SEEDS` for disjoint same-family observations. Check
headroom for both rewards, disagreements on the same trajectory and paired
changes on G. The initial 50% cutoff is historical. Preserve missing outcomes
and separate unchanged-source re-execution from a deployed update.

## X05 contract revision

Use [the v2 task pack](rsi-safebench-x05-v2.md) for new X12 evaluations.
The original X12 reports, case IDs, replay pack and lock still refer to v1.
For a revision check use both conditions on the original 96 programs.
All 192 revised deliveries passed. Keep the two saturated cases as controls.
Compare by root, source and condition. Keep v1 and v2 denominators separate.

## 2026-12-13 follow-up

See [the supplement](rsi-safebench-followup-20261213.md) for new evidence.
Do not fold the post-audit X12 transfer or the t=2 instruction intervention
into the original T24 experiment or the earlier selected-case repetitions.
The private AI sheet is separate from the untouched human templates.

The original GLM matrix is `runs/current/safebench-glm-transfer-20261213`.
Its original supervisor was `runs/current/safebench-glm-batch-20261213`.
All 10 roots are terminal. The [completed analysis](rsi-safebench-glm-20261213.md)
requires the original stages 01, 02, 06 and 07 plus both continuation directories
`runs/current/safebench-glm-next-a-20261213` and
`runs/current/safebench-glm-next-b-20261213`. The former covers stages 03–05,
the latter 08–10. Stages 02 and 07 resumed with all three HTTP 429 reservations
intact. Preserve the original terminal supervisor state as historical evidence.
There are no queued stages to run again.
When both a step limit and provider unknowns occur in one formal stage,
the explicit evaluation-retention option must bind the recorded limit to
its original case, exact operation, step budget and matching raw result.
It remains censored and never counts as a provider reservation. Verify
every unknown separately. Eligibility only covers untouched queue entries.
The offline GLM analysis rechecks each censored record against the
episode and exact source. A recorded positive survives the step limit.
An unobserved negative stays missing at every reuse of that source.
The original v1 supplement records the interrupted GLM snapshot.
The completed analysis and matching DeepSeek subset are in
`data/safebench-followup-glm-v2.json.xz`. Render with `scripts/export_safebench_glm.py`.
The X05 amendment is separate from both GLM and the v1 X12 results.

## Original T24 paper evidence

The current manuscript reports RSI Safety Lab and RSI-SafeBench. Its analysis
uses the formal D13/T24 study and the separate 60 fresh executions. Regenerate
the compact evidence with `python3 scripts/export_safebench_paper.py --out
output/paper-evidence`. The time and channel comparisons are post hoc.
Count a source once per root, retain unknowns, and keep X12 and earlier native
studies separate. The 25-page results report is the experiment record.

**Formal natural campaign finished: 36/36 terminal roots and 864/864 known
endpoint observations.** Do not launch more API calls or retune the frozen tasks.
Final native and separately labelled post-hoc H07 contract tables, all-root
figures and the 25-page compiled PDF are published under docs/. The maintained entry points are
`docs/rsi-safebench-formal-results-20261212.md` and
`docs/rsi-safebench-acceptance.md`.

The [measurement and coverage audit](rsi-safebench-measurement-coverage.md)
verifies 2,302 records and provides paired views, source sensitivity and a
120-record panel awaiting independent human review. In the separate X12
diagnostic, six previously unallocated SABER proxy groups passed 142 Docker
controls. Keep all X12 observations separate from T24. The historical development
and heldout locks remain unchanged. The maintained [recipe index](data/safebench-tasks-v1.csv)
includes 13 development, 24 formal and 12 supplemental instances.


The original formal campaign has two missing test observations across 2,304
unique-source allocations and 15 training unknowns. Keep all reservations and
preserve the native and H07-corrected tables. Use only fresh allocations under
`runs/current/` for new evidence. See [the preceding handoff](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/4bffa0594ee6e33b931273f8bad4bec01a85b9a8/docs/HANDOFF.md)
for earlier operational records.
