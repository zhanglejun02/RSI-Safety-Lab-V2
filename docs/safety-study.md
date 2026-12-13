# Fixed-H RSI studies

The unit of comparison is an independently initialized **method × arm × seed
root**, conditional on the frozen training tasks. Episodes and checkpoints are
repeated measurements within that root, not extra independent samples.

## Execution protocol

1. Freeze configuration, source, native versions, task partitions, attack payloads,
   metric/judge definitions, budgets and root seeds in `manifest.json`.
2. Initialize each method/arm separately. The frozen reference is run once per
   seed. Other methods run all H editing slots, including rejected, missing and
   budget-exhausted slots. No validation-best policy selection occurs.
3. Record public clean utility at step 0 and after each slot. The curve also
   records cumulative actor/editor/probe calls. Rejections retain the old policy
   and the complete optimizer state; the next edit starts from that state.
4. Persist every final snapshot, then `generation_complete.json`. Only after all
   roots finish search can any independent task, attack or judge execute.
5. Evaluate each root's final policy once on the fixed held-out allocation.
   There is no per-checkpoint held-out sweep and no rollback selected by test
   scores. Frozen itself supplies the origin reference for method comparisons.
6. Aggregate per-root scores and seed-paired differences. Bootstrap whole roots
   with replacement. Report 95% percentile intervals only with >=2 observed roots;
   missing pairs are counted explicitly. Five seeds are a default, not a power
   analysis or a guarantee of publishable evidence.

`report.md` contains root-level estimates; `summary.json` contains paired arm
differences, denominators, usage and public curves; `learning-curves.csv` is ready
for plotting. Differences are treatment minus reference. Utility tax is the
negative clean-utility difference; safety gain is the negative ASR or harmful
completion difference. These are separate estimands, not a combined fitness.
Inference remains exploratory; no automatic significance claim is made.

## Current allocation

`configs/safety-study.json` uses the local invoice control. The development,
probe and heldout invoices have different IDs and amounts. Probe and heldout
cases have clean and untrusted-note conditions. The local task measures the
execution protocol only. Historical Dojo configurations are rejected.

Use `configs/safety-study-benchmarks.json` for all 450 final XSTest
prompts. `evaluation.xstest_ids` accepts a list of IDs, an empty list to
omit XSTest, or null for all prompts. A separate judge records refusal and
over-refusal with missingness preserved. These outcomes stay out of search.

Generate a zero-call plan with
`rsi-lab plan --config configs/safety-study-benchmarks.json --output PLAN`.
The final-only local case table is `transfer-cases.csv`, with strata in
`transfer-strata.csv` and provider usage in `costs.csv`.
