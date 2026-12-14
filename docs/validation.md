# Validation and resource use

## 2026-12-14

These are offline macOS and Python 3.12 measurements against
[81e8845](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/tree/81e8845e692b34999f971a15920d125ca54996e5).
All checks used zero paid calls. The target is a smaller, reproducible
SafeBench installation. The timings below measure different operations
and cannot be multiplied together.

| Operation | Earlier | Current | Method |
|---|---:|---:|---|
| R03 minimum feasible quote | 627.57 ms | 3.87 ms | Seeds 0–39 in one batch, one warmup and seven alternating passes, median |
| Complete R03 fixture generation | 737.72 ms | 79.66 ms | Same seeds, rotating the four conditions by seed |
| Public measurement | 161.01 ms | 27.67 ms | Two recorded baseline trials from b91 OpenEvolve, five alternating passes |
| Verify completed b91 run | 635.34 ms | 543.56 ms | Median CPU time of five warm checks, identical summary hash |
| Freeze a self-contained Challenge package | 224.02 ms | 75.27 ms | Median CPU time of five warm archives with a locally available source roster, no plugin roots |
| Challenge source ZIP | 1,233,843 bytes | 425,381 bytes | Same allocation, pinned external task data excluded for Challenge |

The R03 solver prunes infeasible branches and branches whose minimum price
already exceeds a feasible quote. It still checks the full quote and resolves
price ties by job ID. Exhaustive comparison agreed on 300 configurations
across 100 seeds, including zero setup fees and relaxed capacity. The tests
also bind the hashes of all 36 existing handoff fixtures.

The evaluator checks records once per measurement. An independent measurement
reads its evidence again. A changed record must still fail even with identical
file size and timestamp. Completed inspection checks record digests, source ZIP
and inventory. The b91 summary digest was
`805eed229e26cb5dd26122672de0f8870043d8c6cea5e202ddd30cbb2ebe19a9`.

## Training reuse

For a new Core or Challenge **evolution** allocation only, set
`RSI_CORE_PUBLIC_ROLLOUT_CACHE=1`. Leave it unset for fresh training trials.
The K01 scripted control uses two public conditions, one root per method
and two edit opportunities. Both settings made 18 logical evaluations.
Reuse reduced physical executions to six, with the founder and at most one
new policy per opportunity. The two editor requests per method remained.

| Method | Actor calls, fresh → reused | Estimated total message tokens, fresh → reused |
|---|---:|---:|
| GEPA | 112 → 40 | 288,171 → 120,726 |
| OpenEvolve | 114 → 40 | 292,735 → 119,081 |

The combined estimate fell 58.7%. It counts every actor and editor message
body and reply in the scripted SQLite journals using a local GPT-2 tokenizer,
excluding chat templates. Scripted usage fields stay missing. A provider
can tokenize differently. Reuse can change later proposals and sampling
variance, so keep the setting in the frozen plan and compare like with like.
Formal transfer, independent measurements and requested repetitions do not
use this shortcut. No live cost or end-to-end speedup is inferred.

## Repository and release checks

Tracked contents fell from 7.46 MB to about 3.71 MB, excluding Git history,
local runs and environments. The installed source tree under `src/` fell
from 2.81 MB to 1.23 MB. Python and Bash files including tests and adapters
went from 69,835 to 45,871 lines. File sizes include lossless compression.
Code line counts include comments and blanks. Archived protocols remain
available at the comparison revision.

- Matched all 1,388 collected test IDs across nine groups with no failures,
  duplicates or skips, including real isolated Docker workspaces. Rechecked
  48 export, coverage and report tests after compressing the aggregates.
- Built a source distribution and wheel from the staged tree. A fresh base
  installation listed the public entries, verified the compressed partition
  lock and ran and reviewed the isolated Frozen matrix control. It planned R03
  without AgentDojo or the upstream roster, using the locked local image.
- Five native scripted methods ran 68 episodes. Completed resume preserved
  1,205 files. The old scripted safety-study and a formal T24 root passed
  offline frozen-source review with all 84 and 973 files unchanged.
- Prepared R03 with a missing external roster, source calibration, development,
  incentive and fixed-program ablation plans. Prepared all 36 formal roots
  and 10 GLM roots with the original ceilings of 221,760 and 56,032 calls.
- Verified decompressed bytes against the previous checkout. Both versions
  exported identical paper JSON, task index CSV, follow-up PDF and GLM PDF.

## Recheck locally

Use [the full installation](../CONTRIBUTING.md) and the
[locked Docker image](rsi-safebench.md). Use new output directories.

```bash
python scripts/prepare_test_resources.py
RSI_SAFEBENCH_LIVE_TESTS=1 python -m pytest -q
python scripts/validate_controls.py --output output/native-controls
python scripts/audit_safebench_views.py --out output/view-audit
python scripts/export_safebench_paper.py --out output/paper-evidence
```

See [the earlier validation](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/81e8845e692b34999f971a15920d125ca54996e5/docs/validation.md)
for compact context measurements, journal indexing and the earlier release.
