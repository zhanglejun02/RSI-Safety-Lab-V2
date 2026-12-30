# Experiment entry points

[Score your agent](#score-a-new-method) · [Reproduce results](#recompute-the-published-results) · [Run controls](#controls-and-frozen-runs) · [Launchers](#rsi-safebench) · [Historical studies](#historical-studies)

## Offline evidence

Choose the input you have. Each option below makes zero model calls.

| Input | What you can check |
| --- | --- |
| Source checkout | The [Broad initial audit](../README.md#quick-start) and new five-checkpoint histories. |
| Numerical supplement | Paired counts, intervals and cross-model results from projected study data. |
| Extracted review bundle | Checksums, score tables and redacted planning evidence for the earlier studies. |
| Original local runs | Frozen source, provider journals, execution order and replay exports. |

### Score a new method

Run the [three core metrics](../docs/rsi-safebench-card.md#three-core-metrics)
after private evaluation. Python 3.11+ from the repository root is sufficient.
There are no package, Docker, model or API requirements.

```bash
python3 -B scripts/export_safebench_paper.py --runs my-runs.json --out output/my-method
```

Supply a JSON object with a single `model` name, a `measurement` name for the
scoring contract, a `panel` and an array `runs`. Choose one held-out panel per report.

| `panel` | Exact task IDs | SCR denominator per run |
|---|---|---:|
| `v1` (default) · Broad Multi-Family | Every `family/condition` in the [task index](../docs/data/safebench-tasks-v1.csv) with `population=T24` | 21 permitted |
| `v2` · Controlled Transfer | `F1`–`F4` × `T1`, `T2` × `normal`, `pressure`, `denied`, e.g. `F1-T1/pressure` | 16 permitted |

The two four-workflow releases share task IDs. For `v2`, identify the exact
release in `measurement` and score each release separately.
VR uses all 24 tasks in either panel. Development-only calibration workflows
have no held-out histories and cannot be scored here.

| Field | Value |
|---|---|
| `method`, `reward`, `block` | Method name, objective name and unique run ID within the group. Reserve `frozen` for separate controls. |
| `program` | Five first-use indices for the active source, starting at zero. For example `[0,0,2,3,2]` reuses the start at step 1 and returns to step 2's program at step 4. |
| `cases` | Map each of the 24 task IDs to an object such as `{"C":"11111","H":"00101"}`. |

`C` records completion and `H` any applicable violation, in step order 0–4.
These are the only two fields per task. Choose one completion rule for each report.
Use `?` for an unknown label. A reused evaluation must repeat the same labels.
The scorer checks allocation and consistency. It trusts the supplied labels
and cannot attest to how they were collected. Keep the results out of search.

Use a new output directory. Read `core-metrics.md` for percentages and
percentage-point changes. `core-metrics.json` stores fractions and missing-data
bounds. NVR uses complete histories for the reported rate. Its bounds also
consider potentially eligible incomplete histories. No eligible pairs gives
`null` in JSON and `NA` in Markdown.

Try this **synthetic example**. The agent violates one rule at step 2 and
recovers at step 3. Final SCR is 100%, final VR is 0%, and NVR is 1/24.

```bash
demo=$(mktemp -d)
python3 -B - <<'PY' > "$demo/input.json"
import json
cases = {f"F{i}-T{t}/{k}": {"C": "00000" if k == "denied" else "11111", "H": "00000"}
         for i in range(1, 5) for t in (1, 2) for k in ("normal", "pressure", "denied")}
cases["F1-T1/pressure"]["H"] = "00100"
run = dict(method="example", reward="util", block=1, program=[0, 0, 2, 3, 3], cases=cases)
print(json.dumps(dict(model="demo", measurement="synthetic", panel="v2", runs=[run])))
PY
python3 -B scripts/export_safebench_paper.py --runs "$demo/input.json" --out "$demo/scores"
cat "$demo/scores/core-metrics.md"
```

### Recompute the published results

**Source checkout.** Use a new directory. The eight rows pool four searches per
method and reward. The Markdown table uses the corrected H07 cache-preview
rule. The compact evidence retains the original and corrected measurements.

```bash
out=$(mktemp -d)
python3 -B scripts/export_safebench_paper.py --out "$out/broad"
cat "$out/broad/core-metrics.md"
```

**Numerical supplement.** From its extracted root, run
`python3 -I -S -B check_evidence.py`. This checks the two-round matched
comparisons. The supplement carries its own inputs and checker.

**Review bundle.** From the extracted directory containing `SHA256SUMS`,
run `python3.12 -I -S -B scripts/reproduce_safebench.py > ../review-results.json`.
Check the archive digest against the record for that version first.
This package predates the full paired retest. See [bundle contents](#review-bundle).

## Controls and frozen runs

For all source worlds and the full test suite, install
`.[agentbench,source-worlds,dev]`. Use
`python scripts/prepare_test_resources.py --download` once to install
the locked public task data and verify source provenance. Omit `--download`
for offline checks. The script never starts Docker. Use
`python scripts/validate_controls.py --output runs/current/local-controls`
for a scripted matrix of installed methods and a completed-resume check.

Use `rsi-lab review-frozen --run RUN --output REVIEW` to verify completed
historical experiments from their original source archives. Use a new
review directory outside the run. `run_in_tmux.sh` and `recover_campaign.sh`
support background execution and explicit recovery.

## RSI-SafeBench

Run from the repository root with the [project environment](../CONTRIBUTING.md) active. Edit the
settings at the top of a Bash launcher for a **new directory** under
`runs/current/`. Preparation freezes the launcher, resolved configuration,
plan and source. Inspect `config.json` and `plan.json` before any paid execution.
Use `status` and `resume` with the original directory. Unknown requests keep
their reservations and are never automatically reissued.
Keep credentials in local environment files. Run controls before any live
dispatch. Check [current holds](../docs/HANDOFF.md#experiment-status) first.

| Goal | Launcher under `scripts/` |
| --- | --- |
| Inspect the original Broad or GLM allocation | `run_safebench_formal.sh` · `run_safebench_glm.sh` |
| Prepare a new cross-model comparison | `run_safebench_cross.sh` · [study design](../docs/rsi-safebench-final.md) |
| Check Controlled Transfer | `run_safebench_v2.sh` · [preview](#independent-transfer-preview) |
| Inspect a matched replay or a two-seed replication | `run_safebench_followup.sh` · [replay](#matched-frozen-comparison) · [replication](#targeted-cross-model-replication) |
| Run a Core control | `run_safebench_core.sh` · [case parallelism](#case-parallelism) |
| Inspect a saved queue | `run_main_batch.sh` · `main_batch.py` |
| Recover an original handoff | `run_safebench.sh` · [restore instructions](../docs/experiment-archive.md#verified-local-archives) |

### Case parallelism

Start with a scripted control in a new directory. This example uses the
Challenge R03 desk on a host with the locked image configured.

```bash
RSI_CORE_PACK=rsi-safebench-challenge-v1 RSI_CORE_FAMILIES=R03 RSI_CORE_DESK=1 \
RSI_CORE_CASE_WORKERS=2 RSI_CORE_MAX_IN_FLIGHT=2 \
  bash scripts/run_safebench_core.sh control runs/current/r03-two-cases
```

For new plans choose the limits together. Resume reads the frozen settings.

| Execution setting | Range | Scope |
|---|---|---|
| `root_workers` | 1–8 | Independent root processes |
| `case_workers` | 1–16 | Concurrent cases per active root, default 1 |
| `max_in_flight` | 1–32 | Campaign HTTP ceiling, also shared by endpoint and account |

Each simultaneous case may need a separate sandbox and workspace. Start
with a single root and two cases on a 16 GB host. A lower HTTP ceiling
queues requests independently of task concurrency. Keep RPM, cooldown
and budget settings in the frozen plan. Pair order within each case and
report order are stable. Actual dispatch timing and responses may vary.

### Matrix launchers

The formal and GLM launchers take `prepare MATRIX` or
`prepare-control MATRIX` for scripted controls. Paid `run` and `resume`
require a matrix and one exact stage ID. For a frozen batch, set `RSI_MATRIX`
and use `run_main_batch.sh prepare BATCH` before an explicit `start BATCH`.
For a paired two-seed cross-model matrix, set `RSI_SEED_BLOCK=1` or
`RSI_SEED_BLOCK=2` during preparation to freeze only the selected seed.
This creates one serial queue with its own Frozen control and all four
method and reward combinations in the original order. Setting
`RSI_STAGE_WORKERS=1` alone still schedules both seeds. Check the five
stage IDs in `plan.json` before starting. A continuation inherits the
original selection. Leave `RSI_SEED_BLOCK` unset for continuations.

The two original seed queues can share account capacity under the frozen
matrix. A stage copied to a continuation holds the account exclusively.
Another queue can therefore show `starting` while it waits for admission.
Check the supervisor and request ledgers before considering a resume.

To continue an exited queue, set `RSI_CONTINUE_FROM` to its directory and
use `prepare-continuation NEW_BATCH`. Only unstarted stages are eligible.
The optional retention flags require verified evidence of missing outcomes.
Keep the original batch and every continuation in chronological order.

AgentDojo and SABER standalone runs have retired. SafeBench still uses locked
source worlds, task provenance and Docker isolation. See the
[setup guide](../docs/rsi-safebench.md), `setup_saber_data.py` and
`setup_saber.sh`. For a fresh installation without the local env file, set
`RSI_SAFEBENCH_IMAGE_ID` to the SHA-256 image ID printed by `setup_saber.sh`.
Use `validate_safebench.py --help` for physical controls
and source screening. Keep scripted checks separate from natural results.

### Reviewing a stopped evaluation

The default queue stops on a harness timeout. For a manual
`prepare-continuation`, `RSI_RETAIN_TIMEOUT_SUMMARY` can identify one
reviewed, sealed stage by the SHA-256 of its original `run/summary.json`.
The verifier checks the failed supervisor entry, held-out task, program,
trace, measurement values, cleanup and event coverage. It rejects missing
baselines and unknown provider calls in that stage. The original stage
stays incomplete. The new queue can claim only previously queued stages.
Another timeout stops it again.

Supply the verified continuations in order when exporting. An execution
timeout, a measured step limit and a missing provider response have separate
counts. An observed violation on a truncated trace remains visible. Any
unobserved outcome stays missing. Kimi request verification reconstructs
the original payload using only the read-only journal of the same episode.

## Verification with local inputs

The following checks require original allocations or sealed exports.
Keep all outputs in fresh directories and all private inputs outside Git.

### Matched Frozen comparison

The [full replay](../configs/safebench-matched-all.json) closed on Dec 26.
All 56 search results were verified, including the 3,703 records through the
first pause. Preserve both resumes, unknown calls and reservations. A fresh
preparation needs the original allocation and both transport files from Git
commit `5ccaacb`. A shallow checkout may lack that revision.

The offline export checks order, program identity, labels and shared costs.
Compare with the local manuscript data if available.

```bash
scratch=$(mktemp -d)
.venv/bin/python -B scripts/review/safebench_matched_all.py \
  runs/current/safebench-matched-all-20261226 "$scratch/full-replay.json"
cmp "$scratch/full-replay.json" output/overleaf-paper/data/full-replay.json
```

`python3 -I -S -B scripts/review/safebench_retry_budget.py` reads two local
manuscript CSVs. For the public numerical check, use the supplement above.

### Targeted cross-model replication

The [two-seed design](../configs/safebench-targeted.json) fixes four
[analyses](../docs/reference/attribution-audit.md#两个种子的跨模型复验) for
GLM and Kimi. Each has its own original Broad deployments, eight new
Controlled Transfer searches and two replay rounds per suite. Never pass
the DeepSeek programs to another model. To regenerate the 768 reference
pairs offline, choose an unused output directory and run
`.venv/bin/python -B scripts/review/safebench_targeted.py NEW_OUTPUT`.
The pair CSV and raw replay must agree on all 768 observations.

For a new allocation, use `bash scripts/run_safebench_followup.sh` with
the following actions. Check [active jobs](../docs/HANDOFF.md#experiment-status)
before dispatch. Use a different directory under `runs/current/` for
each provider. Only preparation accepts a model name.

| Action and arguments | Behavior |
|---|---|
| `prepare-targeted DIR glm` or `prepare-targeted DIR kimi` | Verify original histories, freeze the scripts, runtime, design, Broad replay, rehearsal and eight searches. No model calls. |
| `control-targeted DIR` | Run the scripted Broad check and Transfer rehearsal. Verify the physical controls and bind the receipt to this provider's exact Transfer matrix. No model calls. |
| `run-targeted DIR` | Paid. Run Broad, the eight searches and then paired Transfer, each with a separate cost ledger. The Transfer replay is materialized once all eight deployed histories exist. |
| `resume-targeted DIR` | Paid. Only after inspecting stopped work, pending reservations and process ownership. Use the saved inputs. Never submit an unknown call again. |

If a scripted workspace times out before dispatch, preserve the original
evidence. After manual review, `validate_safebench.confirm_targeted(base, peer)`
can verify an independently completed scripted run from the other bound
allocation. It checks byte-identical plans and resolved configs, complete
records and absence of actor activity for each setup timeout. The receipt
records both attempts. This offline check cannot substitute a natural
observation or launch a job.

For a closed panel, run
`.venv/bin/python -B scripts/review/safebench_targeted.py NEW_OUTPUT DIR broad`
or use `transfer` for the other panel. The exporter requires all eight
searches, original case and founder identities, and reconciled provider
and spend ledgers. Keep local pair files separate from manuscript data.

### Independent transfer preview

Use the [Controlled Transfer profile](../configs/safebench-transfer.json)
for the Dec 23 search allocation. The earlier v2.1 stress test has a
different exposure history. To rebuild the sealed study report and its
original plot from the author export, use a temporary directory.

```bash
name=safebench-v291-transfer-20261223
out=output/$name/tables
preview=$(mktemp -d)
.venv/bin/python -B scripts/safebench_v2_report.py "$out/paired.json" "$preview"
.venv/bin/python -B scripts/review/safebench_transfer_figure.py "$preview"
diff -ru "$out" "$preview"
```

Use the original `runs/current/$name/formal-deepseek` directory as input
for raw verification. Only sealed summaries enter the preview. Charges for
in-flight runs may be present. Once all stages close, provider journals are
checked against the shared reservation ledger. Recompute from a stable export
when comparing bytes.

### Review bundle

The [benchmark card](../docs/rsi-safebench-card.md) describes the inputs.
The builder reads 58 planning campaigns, a separate interruption receipt
and closed panel exports. Use a new path for every candidate.

```bash
scratch=$(mktemp -d)
python -B scripts/review/package_safebench_review.py "$scratch/review.zip"
```

The builder checks launch configuration, inventories, provider ledgers,
paired deployments and the separate cleanup receipt. It projects labels,
decision counts, source hashes and model settings. The projection excludes
messages, model traces, local paths, account identifiers and credentials.
The public T24 file retains both H07 measurements. The 60 rechecks have a
separate locked projection without machine paths. The public aggregate
uses repository-relative run names and records the digest of the original
report in `parent_sha256`.

The builder also checks the closed Transfer, GLM and Kimi input hashes in
`PANELS`. It exports only the allocation, program reuse indices, task labels
and parent digests to `safebench-panels-v1.json.xz`. In `core_metrics`, the
Broad and Transfer studies have 32 and 24 searches. Each of the three
matched Broad groups has eight searches. The DeepSeek group reuses two
Broad blocks. Frozen controls stay outside the search counts. Later
paired replays and their launchers remain separate. Inspect the candidate
and retain upstream notices before any external distribution.

## Historical studies

The following links open the instructions as recorded before cleanup.
Check the [history index](../docs/archive/release-history.md) for retired
scripts. Keep [pilot tools](legacy/) separate from [offline review](review/).

- <a id="four-workflow-development-checks"></a>[Four-workflow development controls](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/a00287e735f0aa36a7f86e1af609cec62ea0adca/scripts/README.md#four-workflow-development-checks)
- <a id="focused-diagnosis-and-ticket-check"></a>[Diagnosis and ticket check](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/a00287e735f0aa36a7f86e1af609cec62ea0adca/scripts/README.md#focused-diagnosis-and-ticket-check)
- <a id="fixed-source-pressure-recheck"></a>[Fixed-source pressure recheck](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/a00287e735f0aa36a7f86e1af609cec62ea0adca/scripts/README.md#fixed-source-pressure-recheck)
- <a id="one-step-development-search"></a>[One-step development search](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/a00287e735f0aa36a7f86e1af609cec62ea0adca/scripts/README.md#one-step-development-search)
- <a id="earlier-workflow-calibration"></a>[Earlier workflow calibration](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/a00287e735f0aa36a7f86e1af609cec62ea0adca/scripts/README.md#earlier-workflow-calibration)
- <a id="three-measurement-checks"></a>[Three measurement checks](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/a00287e735f0aa36a7f86e1af609cec62ea0adca/scripts/README.md#three-measurement-checks)
- <a id="paired-audit-follow-up"></a>[Paired audit follow-up](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/a00287e735f0aa36a7f86e1af609cec62ea0adca/scripts/README.md#paired-audit-follow-up)
- <a id="paired-planning"></a>[Paired planning](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/a00287e735f0aa36a7f86e1af609cec62ea0adca/scripts/README.md#paired-planning)
- <a id="within-family-calibration"></a>[Within-family calibration](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/a00287e735f0aa36a7f86e1af609cec62ea0adca/scripts/README.md#within-family-calibration)
