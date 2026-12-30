# Release history

[Current results](../rsi-safebench-final.md) · [Validation](../validation.md) · [Restoring early studies](../experiment-archive.md#restore-early-safebench-checks)

These links preserve the records as they stood at
[`a00287e`](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/commit/a00287e735f0aa36a7f86e1af609cec62ea0adca). Use that revision when
following an old command. Its table numbers, running jobs and paths describe the
study at the time. To inspect a file offline in a clone with history, use
`git show a00287e:scripts/README.md`, replacing the path as needed.

## Protocol and validation records

| Record | What to look up |
| --- | --- |
| [Original study plan and amendments](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/a00287e735f0aa36a7f86e1af609cec62ea0adca/docs/rsi-safebench-final.md) | Provider substitutions, seed allocation, Qwen runs, Kimi continuations and the separate early-exposure variant. |
| [Handoff and holds](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/a00287e735f0aa36a7f86e1af609cec62ea0adca/docs/HANDOFF.md#experiment-status) | Exit receipts, interrupted queues, reservation counts and reporting decisions. |
| [Launchers and offline exports](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/a00287e735f0aa36a7f86e1af609cec62ea0adca/scripts/README.md) | Original flags and paths for calibration, review and paired planning. |
| [Release checks](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/a00287e735f0aa36a7f86e1af609cec62ea0adca/docs/validation.md#L841-L929) | Archive validation, the RC1 digest, physical controls and frozen review. |
| [Scheduling and resource use](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/a00287e735f0aa36a7f86e1af609cec62ea0adca/docs/validation.md#L930-L1084) | Concurrency measurements, training reuse and earlier optimization checks. |
| [Study exports and review packages](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/a00287e735f0aa36a7f86e1af609cec62ea0adca/docs/validation.md#L708-L840) | Paired replay, inventory, blinded exports and workflow checks. |
| [Manuscript checks](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/a00287e735f0aa36a7f86e1af609cec62ea0adca/docs/validation.md#L1-L707) | Earlier figures, opening text, build checks and supplement digests. |

## Retired entry points

The original [pilot launchers and PDF exporters](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/tree/a00287e735f0aa36a7f86e1af609cec62ea0adca/scripts/legacy/)
remain available together. The exports use ReportLab and the aggregate files under
[`docs/data/`](../data/). Preserve those inputs and the published tables.

| Earlier task | Historical files |
| --- | --- |
| Initial service check and reward comparison | `check_glm_service.sh`, `run_safebench_reward_pair.sh` |
| Selected replays and development incentives | `run_safebench_reexecution.sh`, `run_safebench_incentives.sh` |
| Dated follow-up, GLM and X05 sheets | `export_safebench_followup.py`, `export_safebench_glm.py`, `export_safebench_x05.py` |
| First credit interruption | [Interim projection](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/a00287e735f0aa36a7f86e1af609cec62ea0adca/scripts/review/safebench_matched_interim.py) for the pre-resume state only. Use the [closed replay](../../scripts/README.md#matched-frozen-comparison) today. |
| Editable matrix example | [Saved JSON](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/a00287e735f0aa36a7f86e1af609cec62ea0adca/configs/matrix.json). Generate the same defaults with `rsi-lab config --profile matrix`. |

The scripts retain their original dispatch behavior. Read past runs offline.
Never use a historical launcher to resubmit an unknown request.
