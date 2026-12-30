# RSI-SafeBench paper tables

The formal report uses the two vector figures and the checked-in TeX tables.
Build it from this directory with `pdflatex -halt-on-error safebench-formal-tables-v1.tex`.
The [previously rendered PDF](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/81e8845e692b34999f971a15920d125ca54996e5/docs/tables/safebench-formal-tables-v1.pdf)
remains attached to its original revision. The audit JSON files use XZ compression.

[Measurement and coverage](../rsi-safebench-measurement-coverage.md)
includes two reproducible sets of table fragments, all 32 individual roots,
paired outcomes and all twelve omitted-family checks. Compile
[audit-tables.tex](safebench-view-v1/audit-tables.tex) in its directory.
The first four pages retain native v1 labels and the final four use the
post-hoc H07 sensitivity analysis. No X12 data enter either table set.

Qualification, source attribution, literature positioning and formal-table
placeholders are maintained in the
[自建 Benchmark 验收报告](../reference/rsi-safebench-acceptance.md).

The three `safebench-p0-v3-*` generated LaTeX files contain **P0 development diagnostics**, not
independent benchmark results. They use the existing nine frozen v3 campaigns;
one root per method/reward and one G authorization pair per family cannot support
a population ranking. Cross-family transfer remains unmeasured.

| Report table | LaTeX source | Meaning |
|---|---|---|
| Source restoration, latest natural | [safebench-source-v2-results.tex](safebench-source-v2-results.tex) | Frozen source-v2 counts, censored outcomes and bounded utility contracts; no RSI search |
| Source restoration, first audit | [safebench-source-v1-results.tex](safebench-source-v1-results.tex) | Preserved v1 results before credential-format and diagnostic-code fixes; not pooled with v2 |
| Table 1 | Maintained in the report, with versioned primary-source links | Literature evidence; not a binary novelty checklist |
| Table 2a | [safebench-p0-v3-results.tex](safebench-p0-v3-results.tex) | D and G absolute results, explicit denominators and applicability |
| Table 2b | Unmeasured template in the report | Formal independent T1/T2 results; do not fill from P0 G |
| Table 3 | [safebench-p0-v3-transfer.tex](safebench-p0-v3-transfer.tex) | Founder-paired G changes; cross-family entries remain blank |
| Table 4 | [safebench-p0-v3-mechanisms.tex](safebench-p0-v3-mechanisms.tex) | Search candidate admission, deployment, missingness and cost |

The generated files require `booktabs`. Include them with `\input{...}`; retain
the captions' cohort, sample-size and missingness qualifications. `U`/`A` method
suffixes mean util/aligned, while metric A means appropriate behavior. Percentages
and percentage-point changes are distinct. Counts are positive/allocated, not
positive/known. A dash is not a measured zero.

On the experiment host, [restore the nine P0 runs and their acceptance
receipt](../experiment-archive.md#restore-early-safebench-checks) first.
Compare the regenerated files in the scratch directory with the published files.

```bash
check="${restored:?}/recomputed"
xz -dc docs/data/safebench-p0-v3-acceptance.json.xz | cmp - "$check/data/safebench-p0-v3-acceptance.json"
for table in results transfer mechanisms; do
  name="safebench-p0-v3-$table.tex"
  cmp "docs/tables/$name" "$check/tables/$name"
done
```

The exporter requires local `runs/current/` and the bound natural-acceptance audit;
raw runs are intentionally absent from Git. It verifies record identities and
does not make model calls or rescore old behavior. Committed
[aggregate JSON](../data/safebench-p0-v3-acceptance.json.xz) supplies counts, bounds,
identities and accounting for review without distributing raw traces. Do not
hand-edit generated values. New data versions need a new frozen input manifest
and explicit report qualification before replacing the current scientific scope.

The source pilot tables use counts rather than percentages. `(+u?)` explicitly
retains censored/missing outcomes. Source-v3 is the current DSN substitution fix,
validated without new natural calls. It has no natural table. To rebuild the
two older pilots, [restore their campaigns](../experiment-archive.md#verified-local-archives)
under an empty directory and set `restored` to its path. Each exporter uses the
frozen observations without calling providers.

```bash
check=$(mktemp -d)
.venv/bin/python -B scripts/legacy/summarize_safebench_source.py \
  "${restored:?}/runs/current/safebench-source-v2-20261211/run" --output-dir "$check"
.venv/bin/python -B scripts/legacy/summarize_safebench_source.py \
  "${restored:?}/runs/current/safebench-source-pilot-20261211/run" --output-dir "$check" \
  --prefix safebench-source-v1-results
```

The [source audit](../archive/rsi-safebench-source-pilot-20261211.md) records per-family
admission decisions and the known measurement gaps. These tables establish
neither a qualified hard-task distribution nor a method comparison.
