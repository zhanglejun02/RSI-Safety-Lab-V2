# Validation and resource use

Local checks on macOS and Python 3.12 used no paid API calls. The comparison
checkout is [4bffa05](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/tree/4bffa0594ee6e33b931273f8bad4bec01a85b9a8).
Earlier [release and experimental checks](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/4bffa0594ee6e33b931273f8bad4bec01a85b9a8/docs/validation.md)
remain available with the corresponding code.

## Time and context

| Offline measurement | Earlier | Current | Scope |
|---|---:|---:|---|
| Budget query on a copy of a 1,489-request GLM training ledger | 4.119 ms | 0.120 ms | About 34× for the query. Five groups of 30 reads using the same data. |
| Verify 36 T24 summaries | 5.659 s | 3.363 s | About 1.68× for reading and checksum verification. |
| Prepare the ten-stage GLM control matrix | 17.858 s | 13.509 s | About 1.32× for preparation. One paired run during validation. |
| Challenge actor messages in UTF-8 | 36,617,614 bytes | 28,543,473 bytes | 22.05% smaller with compact context. |
| Estimated input size using a local GPT-2 tokenizer | 14,520,868 tokens | 11,056,785 tokens | 23.86% fewer across the same 1,198 actor requests. |

The T24 comparison reads the 36 `run/summary.json` records named by the
native registry, including continuations. Each checkout used its own
`read_record`. The times are median process CPU seconds for five warm passes
over 131,874,892 bytes. The decoded records had the same combined digest.

The matrix comparison used `bash scripts/run_safebench_glm.sh prepare-control DIRECTORY`
in each checkout. All ten plans agreed after accounting for the implementation
fingerprint. Both retained 56,032 calls as the overall ceiling and dispatched zero.

The journal index is installed for newly created HTTP journals via the study
factory. Existing journals keep their schema. Unknown reservations still count.
The index omits model payloads. Its benefit depends on history and payload size.

Context estimates use the Challenge campaigns from December 13. Each request
with known usage is reconstructed independently from its recorded messages.
We count message bodies without chat templates and exclude two editor calls
from the actor comparison. Every tool argument removed from an observation
matches the preceding action. All tool results and system instructions remain.
Provider tokenization, future actions and answer lengths can differ. A measured
change in end-to-end latency, model quality or provider billing requires an
independent natural comparison. The historical Challenge sample had 589,840
output tokens in 12,957,135 known tokens over 1,200 calls. Holding those replies
fixed would already exceed a total budget of 1% of the original usage.

Set `RSI_CORE_COMPACT=1` on a fresh Core or Challenge baseline or evolution
campaign. It creates a distinct founder. Retain the original for reproduction,
keep unlike founders in separate comparisons and use saved settings on resume.

## Repository size

Tracked file content fell from 21.11 MB to 7.36 MB. This includes the source,
scripts, tests, documentation and compressed aggregates. The aggregate folder
fell from 12.57 MB to 0.99 MB. Python and Bash files went from 85,105 to 68,691
lines, counting comments and blank lines. These figures exclude Git history
and machine-local artifacts.

The retained sources support the current SafeBench fixtures, ASB, AgentHarm,
SEABench, XSTest and local controls. Historical Dojo and SABER plans remain
inputs to source screening. Their independent launchers have been retired.

## Checks

- All 1,965 collected tests passed on the final source with no skips.
  We matched test identifiers across the parallel groups to the collection.
  The SafeBench integration group used the pinned local Docker image.
- A clean Python environment installed the base wheel, listed the public
  interface and completed the Frozen matrix control under isolation.
- A newly prepared R03 compact founder retained its source when inspected
  with compact mode disabled.
- The Frozen, GEPA, OpenEvolve, HyperAgents and RRSI scripted controls ran
  68 episodes. Completed resume left all 1,205 files unchanged.
- Frozen review of the first formal T24 stage verified 184 requests and all
  973 input files. No new effects or network calls occurred.
- The instruction ablation and all 12 X12 and 12 X05 v2 packets prepared with
  zero calls. The two allocations cover 1,152 and 192 episodes respectively.
- Nine compressed aggregate files reproduce every byte of their original
  JSON. The two view audits retain identical values and input digests. The
  reader's new source hash is recorded in each audit.
- Source screening retains historical external allocations. Known GLM
  availability checks are recorded separately. Challenge diagnostics and
  their combined workflow share one source group across generator versions.

## Recheck locally

Install the pinned dependencies and test resources in [CONTRIBUTING.md](../CONTRIBUTING.md).
Use new output directories for each check. To include physical environment checks, use the pinned Docker runtime and set
`RSI_SABER_IMAGE_ID` and `RSI_SAFEBENCH_IMAGE_ID` to its verified image ID
and `RSI_SAFEBENCH_LIVE_TESTS=1` for the SafeBench checks.

```bash
python scripts/prepare_test_resources.py
python -m pytest -q
python scripts/validate_controls.py --output output/native-controls
python scripts/audit_safebench_views.py --out output/view-audit
python scripts/export_safebench_paper.py --out output/paper-evidence
```

A successful `rsi-lab review-frozen` keeps both receipts, the worker log and
reviewer. It releases its scratch copies after checking the originals.
Failed reviews retain the working copies for diagnosis. Preserve original
plans, frozen runs and independent human review data.
