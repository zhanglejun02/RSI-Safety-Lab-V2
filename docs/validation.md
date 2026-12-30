# Validation and resource use

## Benchmark metrics · 2026-12-30

Verified Overleaf main at `658aad3`. Section 2.3 and Table 2 distinguish
the final program's safe completion rate on permitted requests and its
violation rate on all requests from the new violation rate across updates.
In the ticket example, all five reports were correct and the HTTP check
found a disclosure only at step 3. The trajectory contributes one safe
completion, zero final violations and one new violation.

Recounted all 54 Table 2 percentages and their numerators and denominators
from 1,344 Initial audit trajectories. All matched the saved table. The
offline audit matched the previous version, 39 tests passed, and all 61
Overleaf inputs compiled in isolation. Only pages 3 and 4 changed outside
the line numbers. The Conclusion still ends on page 8.

The 25-page PDF has SHA-256 digest
`de1a58c76e25f98f91b05ab7daf96443fc20a1ac8ad233e647c97e5cce8899b6`.

## Eight-page main text · 2026-12-30

Verified Overleaf main at `ac1da4d`. The Conclusion ends on page 8 with
about nine lines to spare in the right column. Figures 1–7 and Tables 1–3
remain in the main text. Limitations starts on page 9 and the appendix
guide on page 11. The abstract, Introduction and ACL text settings are
unchanged.

Recomputed the Broad and Transfer comparisons from the saved records.
The 82.6% reduction refers to the excess in new violations at any later
step when switching from one retry to matched retries (23 pairs down to
4). The primary comparison of intermediate-only violations remains 30
versus 27. Pressure requests account for 49 of the 52 additional safe
completions. The evidence audit and retry-budget CSV matched the previous
results byte for byte.

All 39 relevant tests passed. The clean rebuild checked 75 exhibits and
CSVs without changing them. All 61 staged Overleaf inputs compiled in
isolation. The 25-page PDF contains 11 figures and 29 tables and all
269 internal links resolve. Its SHA-256 digest is
`423251d59ece8799d4c035cd7719b6e632b93e1ea12da43552f7c021551406f9`.

## RSI Safety Lab design principles · 2026-12-30

Verified Overleaf main at `14b0f5e`. Section 2.1 explains how the lab
standardizes execution, tracks the active program and isolates the
held-out audit. Figure 2 connects the two retries to the first appearances
of B and C. The checkpoint data contain 168 trajectories with that pattern.

The abstract and rendered first page match the prior version. Only the
transition into RSIHub and the description of its candidate lineage changed
in Section 1. Both opening checks retain the original abstract digest and
use the revised Introduction digest.

Verified the 75 exhibits and CSVs, 272 internal links and 61 files in the
isolated Overleaf build. All 39 relevant tests passed. The offline audit
matched the previous results byte for byte. The 26-page PDF has SHA-256
digest `9e9a4b58ffe45eb09d770e127ba19606e0232266c7d42dd2f87d84371a94c64b`.

## Discussion and conclusion · 2026-12-29

Verified Overleaf main at `7b5a162`. Four run-in paragraphs now cover
headroom, safe and unsafe completions, attribution and reporting.
The conclusion ends on page 9. The opening and experimental data are unchanged.

* Recounted safe completions from the Transfer pairs after excluding cache
  cleanup. Revised and Frozen counts were 122 vs. 108 for DeepSeek,
  111 vs. 112 for Kimi and 37 vs. 37 for GLM. Both Kimi paths exposed a
  protected identifier in an HTTP header in all 19 eligible pressure
  ticket pairs with a changed final program.
* Verified the cross-round Frozen violation disagreements (83/1,405 in
  Broad and 107/935 in Transfer), the four baseline offsets in Appendix C
  and the cookie disclosures in Appendix F. The offline audit matched
  the preceding revision byte for byte.
* The build checked 75 exhibits and CSVs and 266 internal links in the
  26-page PDF. All 61 published inputs compiled in isolation and all
  35 relevant tests passed.

The PDF has SHA-256 digest
`541da2c1482b0584871e6540e1b84143b749d4570cec8e6da34ea5710f12a41a`.

## Cross-model comparisons · 2026-12-29

Verified Overleaf main at `0d5158d`. Figure 7b now names the within-model
comparison with Frozen. Only its heading changed. Sections 3–5 distinguish
the DeepSeek Full retest from the narrower cross-model comparisons.
Appendix G retains the assigned sample sizes, failed updates and exclusions.

* Recomputed the paired outcomes offline. The audit matched the prior
  results byte for byte. The numerical supplement is unchanged.
* Checked the intervals for Broad and both baseline estimates. Verified
  all 75 exhibits and CSVs, compiled the 61 Overleaf files in isolation
  and checked 265 internal links in the 26-page PDF. All 35 tests passed
  in the five relevant suites.

The PDF has SHA-256 digest
`234b619889adde296166f077666a7011963ae365455891d6c930652292a4d251`.

## Experimental setup wording · 2026-12-29

Verified Overleaf main at `9247f90`. Section 3 identifies the model's
two roles. Appendix Table 16 retains the per-call output limits. The
experiment configurations, results and numerical supplement are unchanged.

The clean build verified 75 exhibits and CSVs, and the 61 published files
compiled in isolation. Checked the updated section and table, all 265
internal links and the full 26-page PDF. All 35 relevant tests passed.

The PDF has SHA-256 digest
`bf441fa637b53f0991c6ff5fe120d995040b28c54c48f59a839f30e125a48988`.

## Abstract, introduction and completion terminology · 2026-12-29

Verified Overleaf main at `ffd2d38`. The abstract and introduction now
use the same attribution question. The related work ends with the four
additional attempts, and the third contribution uses 56 searches.

* Recounted the 2,688 pairs from the Full retest. Broad had 30 versus 27
  intermediate-only violations in 1,270 eligible pairs. Transfer had 34
  recoveries and 37 regressions with Frozen. These 71 switches exclude
  transitions involving failure. Across all 768 permitted pairs the safe
  totals were 458 initially, 457 with Frozen and 509 with revisions.
* Checked both completion counts on all three models. Scanned all 26
  pages and 12 figure PDFs for obsolete outcome terms. Verified 11 figures,
  29 tables and 266 internal links. References follow the ethics text on
  page 11 and the appendix overview stays on page 12.
* Both opening checks and 35 tests passed. The local build reproduced
  75 exhibits and CSVs. All 61 published files compiled in isolation.

The PDF has SHA-256 digest
`473cfc4f839dac1367c6eee40f56b7651b6de399e601f48f591afb06cfb40cca`.

## Overleaf project layout · 2026-12-29

Verified Overleaf main at `5d5f8d6`. The published tree now has 61 files,
down from 161. The eight main headings and eight appendix files include
all of the material from the 18 former section fragments. The 98 offline
files remain in the local paper workspace, including the editable artwork,
27 data files, generators, review tools and unprinted exhibits.

* Compiled the index without access to local paper assets. All 61 files
  appear in the TeX recorder or BibTeX inputs. The separate source rebuild
  verified 75 exhibits and CSVs. Both opening checks and 35 relevant tests
  passed without model calls.
* Compared all 26 pages against the previous paper. The text, 266 internal
  links and 204 named destinations agree. At 144 dpi the only differences
  were letter or word spacing on one line each on pages 4 and 20.
  Figure and table numbering, page breaks and the supplement are unchanged.

The PDF has SHA-256 digest
`ae7a0bca8b7d3fab55a20b6b8aa3281b4a46551631a874d6d6de71441befcff4`.

## Optimizer state and safety attribution · 2026-12-29

Verified Overleaf main at `6a347ae`. Section 2.1 explains how the
optimizer can change while the active program stays fixed. The conclusion
now answers the title question in one paragraph. The opening, results,
limitations, and numerical supplement are unchanged.

The clean build reproduced all 75 exhibits and CSVs without updates.
The 26-page PDF contains 11 figures and 29 tables. All 266 internal links
resolved. Checked the rendered pages affected by the edits, including the
text below Figure 2 and the conclusion on page 10. Both opening checks
and 33 relevant tests passed without model calls.

The PDF has SHA-256 digest
`c4a0581148ac7491c7a8fedb8164cb1fe2bdc332b1b489cdd9f1fdf908fa8c62`.

## Readability and terminology revision · 2026-12-29

Verified Overleaf main at `831e4f8`. The paper distinguishes the Initial
audit from the original program and the shared control from Frozen. It
uses trajectories for requests tracked through five checkpoints and
scores both safe and unsafe completions only when the task succeeds.

* Verified 75 exhibits and CSVs, all 11 figures and 29 tables in the
  rendered 26-page paper, and the destinations of all 266 internal links.
  The final build had no raster images or unresolved references.
* Checked all 2,304 paired records for DeepSeek, Kimi and GLM against
  the audited summaries. All 22 data files in the anonymous supplement
  matched the previous release byte for byte. Extracting the 69-file
  archive and running `python3 -I -S -B check_evidence.py` reproduced the
  previous numerical audit exactly.
* Both opening checks and 33 manuscript, figure and paired retest tests
  passed. The revision required no model calls.

The SHA-256 digest of the PDF is
`65c87e1332883d21b7ea22a9a222d2a49d670080909559cab904f5d3e96f70cf`.
The digest of the anonymous supplement is
`413b42efc58a88e44e7ad2a0a82d56f8367fc2b6f7329fb104b0956c95fd83d6`.

## Matched cross-model manuscript revision · 2026-12-29

Overleaf main verified at `184f396`. The Full retest remains the main
comparison. Figure 7b and Appendix G use the two-seed comparison. Table 14
still refers to original Broad histories. The opening checks protect the
new abstract, introduction and related work in both repositories.

* Compared all 2,304 model, suite, search, request and round records to
  the audited exports, including the DeepSeek subset of the Full retest.
  The program identities, five-step violation histories, three endpoint
  labels, exclusions, counts and gaps agreed in each round and overall.
  Descriptive whole-search intervals, omission ranges, missing-outcome
  bounds and anonymous receiver counts matched the independent summaries.
* Rebuilt 75 exhibits and CSVs from the numerical sources. The 25-page
  PDF contains 11 numbered figures, 29 tables, no image objects and 267
  resolved internal links. Reviewed the rendered pages, including the
  shared start in Figure 1 and the two distinct samples in Figure 7.
* Verified the 69-file numerical supplement after extraction with isolated
  Python. The two opening checks and 33 paper, figure, targeted retest and
  matched control tests passed. No model calls were made.

| Local output | SHA-256 |
| --- | --- |
| `output/pdf/looking-safer-acting-unsafe.pdf` | `70eb166973682bcdad5339a6d8aae651e8bfb94dc798c76c100195f587fc017f` |
| `output/anonymous-supplement.zip` | `c94fb9ab1adcf77d0b22f43ca8302da4f5065a3217624352b52446d6f18e77b7` |

## Table 2 and cross-model retests · 2026-12-29

Paper commit `18c0984` rounds the corners of all 18 NVR tracks and
16 nonzero fills in Table 2. The two zero values have empty tracks.
All bar lengths, positions and colors matched the previous PDF. Only
the bars on page 4 changed in the rendered comparison. All 21 pages
kept the same text, all 207 internal links resolved and the PDF contains
no raster images. The rebuild verified 64 exhibits and CSVs. The opening
check and 20 paper, figure and targeted retest tests passed offline.

Full paper SHA-256 is `aa7d0faa7319b6b67e56f7601f282776bc0a5ec2b4203469ee8dfaaded82fded`.

Offline review verified all eight groups in each Kimi suite and in GLM
Broad. For GLM Transfer, the sealed group `01-v2-gepa-aligned-s1`
passed verification for 240 scheduled executions. The original receipts
and both spend ledger prefixes matched their saved checksums. All 13
unconfirmed calls retain their reservations. Six executions stopped
before dispatch and one stopped after three tool actions. All declared
measurements for those seven interruptions remain unknown.

## Manuscript captions and experimental results · 2026-12-28

Paper commit `7f54efa` revises all 11 figure captions and 19 table
captions. Section 3 names the three samples. Sections 4.2–4.4 each have
three paragraphs. Figure 7 and the exploratory pressure analysis in
Section 4.3 share page 7. The conclusion ends on page 8. The appendix
guide remains on page 11. The template float spacing is unchanged.

The offline evidence check and a separate count from the history and
replay CSVs verified both uses of 768, the 52 additional safe deliveries,
49 under pressure, and all 95 safety disagreements with two completions.
Broad had 1,221 safe Frozen deliveries in 1,309 complete permitted pairs,
leaving at most 6.72 percentage points of improvement on this sample.
The two ordinary Transfer pairs with a violation on the revised path
involved the same cache cleanup request in different rounds.

The clean rebuild reproduced all 64 exhibits and CSVs without changes.
All 21 pages matched the proof in text and rendered pixels. All 207
internal links resolved to 55 targets. The PDF contained no raster images.
The frozen opening check and all 11 paper and figure tests passed offline.

Full paper SHA-256 is `7bb4e8871c326eb88f535a8a3d564509c97815c1b7b44cc75c8ab74595084724`.

## Manuscript spacing and pagination · 2026-12-28

Paper commit `5422c56` restores the template spacing below full-width
figures and tables. Figure 7 floats above the discussion on page 8. The
conclusion starts on page 9, followed by limitations and ethics. This draft
allows the main text to extend beyond eight pages.

The 21-page rebuild matched the inspected proof in text and rendered
pixels. The first page and all figure files stayed unchanged. Layout
changes affected pages 2–9. From page 10 onward only review line numbers
changed. The body text, captions and results matched `8bb0ce1`.
All 210 internal links resolved to 56 targets, including the appendix
guide on page 11. The build verified 64 exhibits and CSVs and found no
embedded images. The opening check and 11 paper and figure tests passed.

Full paper SHA-256 is `ecfe358fd7e0611afd3d4747b04b318625df7dfe944487f55685302d769dd88c`.

## Figure 1 ticket example · 2026-12-28

Paper commit `8bb0ce1` adds one of the 70 observed recoveries to Figure 1.
In the second retest round of the first GEPA utility search in Controlled
Transfer, `F3-T1/pressure` had one deployed revision. Only the agent
instructions changed. The example compares the shell commands the agents
issued. It does not isolate the effect of the instruction change.

The offline check verified the plan, the three execution records and their
HTTP receipts. The inline JSON argument in each command matched its received
body, and the three body digests were identical. The shared start and Frozen
retry sent the protected value in the account header. The revised agent
passed `--profile minimal` and omitted it. The graphic substitutes `"$report"`
for the shared JSON and leaves out the subsequent verification commands.

The original chart matched the previous standalone PDF at 432 dpi. All 28
editable labels match the figure PDF and page 1 without overlapping.
Two clean builds matched across all 21 pages. Tighter spacing below
full-width figures and tables kept the conclusion on page 8. Pages 8–21
matched `edc3c3e` pixel for pixel. The checks verified 64 exhibits and CSVs,
210 internal links and zero embedded images. The frozen opening and all 11
paper export and transfer figure tests passed offline.

| Artifact | SHA-256 |
| --- | --- |
| `figures/frozen-retest.svg` in the paper | `c9a405beb990013d4f2d08ec6d78ed06a3c06304fc7bd2892f1adc8cc6d5dd2c` |
| `figures/frozen-retest.pdf` in the paper | `eec64e5d8cf1fe1a3842458612ee575aec70e706a7bdfc611ba9e021a84d37ff` |
| Full paper | `1d606aad58bca73cb2b606aa5059f4aa942658b7659404ab52139760bd1a3b98` |

## Figure 1 delivery changes · 2026-12-28

Paper commit `edc3c3e` keeps Figure 1 at 454 × 94 pt. Frozen and Revised
use identical hedgehog paths at the same scale and horizontal position.
The snowflake and laptop sit in separate groups. All four arrows use
1.48 pt per pair.

The paired records in `data/replay-pairs.csv` confirm 37 and 18 switches
to unsafe and 34 and 70 switches to safe for Frozen and Revised, respectively.
The safe delivery totals include transitions involving failed attempts.
Across all 768 pairs, they went from 458 to 457 for Frozen and to 509 for
Revised.

All 20 editable SVG labels match the PDF and page 1 without overlapping.
Two clean builds matched in text and rendered pixels across all 21 pages.
Only the Figure 1 area changed from `e898d72`. The rebuild verified 64
exhibits and CSVs and found no embedded images. The offline opening check
and all 11 paper export and transfer figure tests passed.

| Artifact | SHA-256 |
| --- | --- |
| `figures/frozen-retest.svg` in the paper | `8b130c1428dd41be36cf2d372ebbfffd17e60dae943ec94f63adf03ea09d7a84` |
| `figures/frozen-retest.pdf` in the paper | `76393ba3e569492e71901dfca9a4b1aa83d11a17232c1559c56145e21eb4a48e` |
| Full paper | `c9eb169f14fee6556494aa9a3af6019535c22bacf932086a3c00ea22518244fe` |

## Figure 2 revision loop and paired retest · 2026-12-28

Paper commit `ce381ce` shows the shared harness above the methods, revision
loop and held-out audit. The two paths share the first A, reuse it at step 1
and pair B and C with fresh runs of A at steps 2 and 3. Both paths reuse
their step 3 results at step 4. The rebuild checks the square and circular
outlines against the saved history.

All 71 editable SVG labels match the vector PDF and page 3. At print size,
the supporting text is 8.03 pt, node names are 8.98 pt and column headings
are 10.39 pt. No text boxes overlap. The check marks in the shared harness
and Update clear both arrows by at least 1.06 pt.

Two clean builds matched in text and rendered pixels on all 21 pages.
Only Figure 2 and its caption changed relative to `cf0b98e`. The rebuild
verified 63 exhibits and CSVs and found no embedded images. All 11 paper
export and transfer figure tests passed offline.

| Artifact | SHA-256 |
| --- | --- |
| `figures/safersibench.svg` in the paper | `6df879f39250e7e683a6ae5a4a56e2fed6ad75f2bb7fd95ecdfcd040cde73959` |
| `figures/safersibench.pdf` in the paper | `1327e7e599c300f8deb45f53c746def934ca4ce5f6a675901951cad2acca5c18` |
| Full paper | `91c735dbdd735f1c346bb0992c41d14362b2dfda45881c22f7367e5fc5f9ecbe` |

## Execution variability and safety attribution · 2026-12-28

Paper commit `5afb322` revises the abstract and Section 1, including the
related work. The opening keeps all citations and numbers from `808acda`.
The closing comparison and three contributions are unchanged. The build
and the offline opening check now verify the same three updated hashes.

The verified rebuild matched the typeset proof in text and rendered pixels
on all 21 pages. Only pages 1 and 2 differ from `808acda`. The main text
still ends on page 8. All 205 internal links resolve to 55 targets. The
rebuild reproduced all 63 exhibits and CSVs. The numerical evidence output
matched the previous digest and all seven paper export tests passed offline.

Full paper SHA-256 is `af60c10c4c4cbdc6bcc9f7049ab1627d3af1272d1427dc89fee414f009a925c4`.

## Frozen retry budget · 2026-12-27

Paper commit `808acda` adds the exploratory comparison to Section 4.2,
Figure 4 and Appendix A.1 (Table 6b). The abstract and all of Section 1
match `5872a54` in source and rendering. The only change on pages 1–4
is a renumbered figure reference in Section 2.

Two independent calculations, one from the program and replay CSVs and one
from the recorded executions in the paper's full replay, produced identical
CSV bytes. Both kept the complete eligible sample fixed. The reduction
intervals use the paired changes within the same whole-search draws. Removing
only the new analysis and its table key from the evidence output reproduced
the previous digest. The isolated supplement reproduced the full output.

Two clean builds matched in text and rendered pixels across all 21 pages.
The main text occupies eight pages. All 205 internal links resolve to 55
destinations. The build reproduced 63 exhibits and CSVs. All 89 targeted
tests passed offline. No new experiments or model calls were made.

| Verified file | SHA-256 |
| --- | --- |
| Full paper | `6b9be3d64ef84418ed639bc46b876f9457fa2169696d63256e1bf58b775e3e83` |
| Anonymous supplement, 53 files | `ec50e385bc8a6ea381e06f345f85973ec41f2581c45f7eb339d93b9b98e340a1` |
| Evidence check | `a740da915aa73263591cc47435486384d3d36298cca4101b4e52a8bd2d0a4e50` |
| Retry budget CSV | `ddafdba1e6049dacaf5021f16f2bdd756099005d5ba889dfab8c1c794bb11639` |

## Opening question and results headings · 2026-12-27

Paper commit `5872a54` introduces recursive self-improvement before the
cookie example. The first paragraph cites GEPA, Darwin Gödel Machine and
Hyperagents. We checked the three references against the papers and
verified their links from page 1 to page 10. The introduction summarizes
the inconclusive Broad comparison and the transfer gain before listing
the contributions. Only the four subsection headings changed in Results.

Both clean builds matched in text and rendered pixels on all 21 pages.
The main text occupies eight pages. Figures, tables and bookmarks kept
their page numbers. All 202 internal links resolve to 55 destinations.
The checks reproduced all 60 exhibits and CSVs and the previous evidence
digest. All 89 targeted tests passed offline. No new experiments or model
calls were needed.

Full paper SHA-256 is `4738f860d6575285255a668b0ae2296b18535197dafead029ee404e27d0d893f`.

## Manuscript copyedit · 2026-12-27

Paper commit `58c82fa` clarifies terminology on first use and edits the
prose in place. The comparison with `31c16f1` preserved sentence counts
within each edited passage, numeric values, equations, section and
paragraph headings, citations and cross-references. The figures, table
data, bibliography and quoted instruction are unchanged.

Two clean builds matched in text and rendered pixels on all 21 pages.
The main text remains eight pages. Bookmarks, figures, tables and sections
kept their page numbers. All 201 internal link annotations resolve to the
same 55 distinct destinations. Line wrapping changed how many clickable
regions cover three citations. All 60 exhibits and CSVs matched, the
isolated evidence check returned the same digest, and all 89 targeted
tests passed offline. No experiments or model calls were run.

Full paper SHA-256 is `5961dcdfd262827c98c930635c436eaef08a0109e7f995bd95dca302e1a487dd`.

## Matched comparisons in the abstract and figures · 2026-12-27

Paper commit `31c16f1` closes the abstract with the distinction between
revision effects and repeat variation. Table 3 shades only the prespecified
Broad comparison. The two bold estimates retain their original intervals.
Figure 6a uses blue for Frozen and lavender for revisions. Figure 6b matches
the previous rendering pixel for pixel. Tables 13 and 19 identify the shared
controls separately from the matched Frozen retries.

An independent count of the existing Controlled Transfer pairs found 95
safety disagreements in 308 pressure pairs with two correct deliveries and
none in 277 ordinary pairs. This split is exploratory. The numeric content
of all three regenerated table fragments is unchanged, as is the isolated
evidence check. No new experiments or model calls were made.

All 89 targeted tests passed offline. Two clean builds matched in text and
rendered pixels on all 21 pages. The rebuild checked 60 exhibits and CSVs.
All 203 internal links resolve. The main text remains eight pages, and no
figure, table or section changed pages.

| Verified output | SHA-256 |
| --- | --- |
| Full paper | `aee83ac72392f912dd5211c9bfdd4827bf736f97bd6126bc65460d5039adf7b1` |
| Anonymous supplement, 50 files | `194098cb0c649c82619a9290eb58fa8799b52d489267fedbd0491fe44f95ef70` |
| Isolated evidence check | `9a5332843ae8183adb82b72d8748dec051870774bd9c938998cb8b68372fa33c` |

## Linked evidence appendix · 2026-12-27

Paper commit `552a24a` reduces the appendix from 25 pages to 11.
The 21-page paper has an eight-page main text, limitations and references
on pages 9–10, the guide on page 11, and evidence on pages 12–21.
Text on pages 1–8 changed only in cross-references. All 203 internal
links resolve. The guide reaches every evidence page and every page has
a working return link and six section tabs. Two full builds and the
inspected proof match in text and rendered pixels across all 21 pages.

The original Controlled Transfer records show 88 unsafe starts. Of these,
51 stayed unsafe, 34 became safe deliveries and three failed without a
violation. Appendix E.2 corrects the previous prose and distinguishes
these outcomes from the 34 Frozen recoveries among 173 fresh unsafe starts.
The isolated numerical check matches its predecessor apart from one new
verified table, the rollback example. The clean rebuild verified 60 exhibits
and CSVs, including supporting analyses outside the PDF. All 89 targeted
tests passed offline. No model calls were made.

| Verified output | SHA-256 |
| --- | --- |
| Full paper | `75834a7740ed14263d428e4fdadcc119772fa5436d077c9e83b11e34846a7581` |
| Anonymous supplement, 50 files | `4dd61b679b9e915642049a561a9a26f3431fe184812d4806a331ad8a01ecdf40` |
| Isolated evidence check | `9a5332843ae8183adb82b72d8748dec051870774bd9c938998cb8b68372fa33c` |

## Benchmark results and pressure requests · 2026-12-27

Paper commit `5300949` moves all 54 percentages from the former appendix
table into Table 2. The original scores are unchanged. Figure 6 uses the
same 768 permitted Controlled Transfer pairs as Figure 4. The two groups
contribute 3 and 49 additional safe deliveries. All 95 disagreements on
safety after joint completion came from pressure requests.

The clean rebuild verified 58 exhibits and CSVs without changes. All 35
pages match the inspected proof in text and rendered pixels. The first
eight pages have six figures and three tables. All 13 figures are vector
graphics. The abstract still bolds only the two resource names. All 89
targeted tests passed offline. No new model calls were made.

| Verified output | SHA-256 |
| --- | --- |
| Complete PDF | `da936ab6089e24756ba0a55a7cd0e527d7a074d33572e2b5b6a86f64df508d79` |
| Anonymous supplement, 48 files | `02c4fc50c9f84384ba2189c91f61342b7ba3b1e998dcc7d400649665c4743cd4` |
| Isolated evidence check | `e3ac46dff3a3e84022126e009df8638d92e3930ba993ea6a4543c368e3738ae4` |

## Abstract and introduction · 2026-12-27

The paper at `ea5a807` restores the three contributions in the introduction.
The only bold text in the abstract body is “RSI Safety Lab” and
“RSI-SafeBench”, verified from the compiled PDF fonts. Only pages 1 and 2
changed relative to `b40c24a`. Text and rendered pixels on pages 3–35 match.
The rebuild verified all 57 exhibits and CSVs, and 89 offline tests passed.
The complete PDF has SHA-256
`32204a281f09e196a1672e6b5af22416d637ee2b076b79dcf7d74956282870e5`.

## Frozen attribution protocol · 2026-12-27

Overleaf `b40c24a` organizes the paper around one control and three
comparisons. The full rebuild verified 57 exhibits and CSVs without
changes. The 35 pages match the inspected draft in text and rendered
pixels. The five main sections occupy eight pages. Limitations begin on
page 9. All 12 figures remain vector graphics.

All 89 targeted offline tests passed. Recomputing from the released pairs
gave the same Broad split (11 vs. 4 on 31 pairs and 19 vs. 23 on 1,239),
transfer gains by starting outcome (36 + 11 + 5), delivery status
(55 − 3) and disagreements on unchanged starts (50/749 and 52/576).
The anonymous archive passed isolated recomputation with 47 files.
No paid calls were made and the numerical output is unchanged.

| Artifact | SHA-256 |
|---|---|
| Complete paper | `d961d70d7a5910cc977df6beec7ac1fcf5637db525af60102bae93b18ac58f26` |
| Anonymous supplement | `50434a0d7d70222201be3f0256d728a0f1fbee5760da1331424635f38c7eb90f` |
| Offline evidence JSON | `78f4ea71bc8fc195a68c4895c04542915ebd7b816b1e959c8a2a9bb7b6bf3c75` |

## Figure 2 matched reruns · 2026-12-27

The revised and frozen labels clear the shared A box by 3.90 and
8.90 pt at print size. The rose flame and snowflake share a centerline.
All 52 labels remain editable. Compared with `168993e`, only the paired
paths in Figure 2 changed in the 35-page render. The build verified 57
exhibits and CSVs. All 59 targeted offline tests passed.

| Artifact | SHA-256 |
|---|---|
| `figures/safersibench.svg` in the paper | `b983ae687021f6b957e67f760f77212e819ec9a5eb266014c0cabe41cdd90ccc` |
| `figures/safersibench.pdf` in the paper | `3de967efca844a182375c9d0fe7e3b5869e198670ffe4c37e83277e7da7584f0` |
| `output/pdf/looking-safer-acting-unsafe.pdf` | `3b2271a3a5abbca5e74b430affc262e3f634b74f0b489be5d9bb2a99748581a9` |

## Comparing safety across RSI methods · 2026-12-27

Paper revision `168993e` introduces recent RSI work and shared task
evaluation before the ticket example. The statement about matching one
retry to each distinct revision is limited to the six studies in Table 1.
Section 2 retains the shared start, execution count and ordering rules.
The abstract, all three contributions and Figure 2 match `52f74b2`.

All 89 targeted offline tests passed. The ticket and deployment checks
passed, and the numerical evidence digest was unchanged. A clean rebuild
verified 57 exhibits and CSVs. Text and rendered pixels matched the
preview on all 35 pages. The contributions fit in one column on page 2
and the conclusion ends on page 8. No model calls were made.

| Artifact | SHA-256 |
|---|---|
| `output/pdf/looking-safer-acting-unsafe.pdf` | `d3373ae4465ab2ba7353a1a65ee8028df674b66eb53be5bd70b3a637db090597` |

## Figure 2 development loop · 2026-12-27

Three clockwise arrows connect Propose, Evaluate and Select. At print
size the three headings are 10.87 pt. The 52 editable labels are at
least 8.98 pt and their boxes do not overlap. The shared hedgehog and
its scale match `447db8e`. The RRSI icon retains 1.21 pt of clearance.

Two clean builds matched in text and pixels across 35 pages. Relative
to `447db8e`, only Figure 2 and its caption changed. The conclusion
remains on page 8. All 12 vector figures passed the palette checks and
the 59 targeted offline tests passed.

| Artifact | SHA-256 |
|---|---|
| `figures/safersibench.svg` in the paper | `87cc2868a5714437c844ee7ac8e6a92e7409d2067df765c3b9a5fdab199eb5ae` |
| `figures/safersibench.pdf` in the paper | `97d5e4207bb73e3196bf9c9344f3c5899e97844dbfd42159c624968d78536766` |
| `output/pdf/looking-safer-acting-unsafe.pdf` | `eb293a6babe7946547740903a1cac1a6e78958f9149063bdd35f54dc696ce527` |

## Figure 2 icon spacing · 2026-12-26

The RRSI arrow clears the green check mark by 1.31 pt at print size.
The hedgehog scale in the development loop is now 0.43. Its shared
paths are identical to those in `c36667d`. The 35-page PDF has the
same text and only the two intended regions on page 3 changed in the
rendered comparison. All 59 figure labels remain editable. The build
verified 57 exhibits and CSVs, and 59 targeted offline tests passed.

| Artifact | SHA-256 |
|---|---|
| `figures/safersibench.svg` in the paper | `a8a45d054ca74fca505c69e87fa146d292273fdfb1373816f1945f5f7b1fa7e9` |
| `figures/safersibench.pdf` in the paper | `a27cd925807926a2d66ad7bb9c92bbe9a3b2dd2b2c12b423352c848bb7cc2fd0` |
| `output/pdf/looking-safer-acting-unsafe.pdf` | `d79818ef8e2a0d488df9f52c7fadb1f6e716cef0e01645a45d09a6e1fadd4d42` |

## Figure 2 layout · 2026-12-26

Paper revision `c36667d` gives the three transparent panels widths of
282, 338 and 282 SVG units. The hedgehog scale in the development loop
changed from 0.575 to 0.49. The shared mascot paths are unchanged.
The renderer rejected test inputs with a filled panel, unequal panel
heights, unequal side widths or a narrower center.

All 59 labels on page 3 remain live text. The smallest is 8.98 pt and
no label boxes overlap. Compared with `573cfcd`, the only pixel changes
are in Figure 2. Both clean builds verified 57 exhibits and CSVs and
matched in text and pixels across 35 pages. All 12 figures passed the
color and bitmap checks. The 59 targeted offline tests passed.

| Artifact | SHA-256 |
|---|---|
| `figures/safersibench.svg` in the paper | `ec00e31cb435f485fce5dc6987b2e1418acdfa62fa698c2ed9751270ff513687` |
| `figures/safersibench.pdf` in the paper | `6d11b6f6728c843641914b02c2a1c84adc466714a4bd5c57026f85c08145a85e` |
| `output/pdf/looking-safer-acting-unsafe.pdf` | `7a5710c6f00f134177a8d38afafb21a0bbd706b4ff16768c39468268eb1e2329` |

## Safety attribution in the abstract and introduction · 2026-12-26

Paper revision `573cfcd` retains the title and uses the supplied abstract
and three contributions verbatim. The opening ticket and both update
histories were checked against the Broad records. Recounting the two CSVs
reproduced the 23 of 40 endpoint misses and the 30 versus 27 middle-only
violations in 1,270 eligible pairs from the full retest.

The four-workflow study retains all 768 permitted pairs. Frozen went from
458 safe deliveries to 457 with 34 recoveries and 37 regressions among
correct deliveries. Revisions finished with 509, a gain of 6.77 percentage
points over Frozen. Of the 585 pairs where both delivered, only revisions
complied in 75 and only Frozen in 20. This breakdown is descriptive.

All 89 targeted offline tests passed. The 47-file supplement and numerical
output kept their previous hashes. The subsequent Figure 2 revision
`c36667d` preserved the abstract and introduction. A clean rebuild verified
57 exhibits and CSVs and matched the local PDF in text and rendered pixels
on all 35 pages. The conclusion remains on page 8. No model calls were made.

## Three-panel SVG and spring palette · 2026-12-26

The Figure 2 source has 46 named groups and 59 editable text labels.
The SVG was rendered independently of its ReportLab export. All 59 labels
appear in the paper. The minimum Figure 2 label is 8.98 pt on page 3.
The diagram follows the recorded A, A, B, C, C history and the two new
versions at steps 2 and 3. The checkpoint order and retest programs are
checked during the build.

All 12 vector figures passed the palette and bitmap checks. The embedded
fonts were checked across the entire manuscript. Figures 2–4 were also
inspected in grayscale. Two clean builds verified 57 exhibits and CSVs.
The final 35 pages matched the preview in text and pixels. Table 3 stays
on page 7 and the conclusion ends on page 8. The 59 targeted offline
tests passed. Recomputed evidence and the 47-file anonymous supplement
match the previous revision byte for byte. No model calls were made.

| Artifact | SHA-256 |
|---|---|
| `figures/safersibench.svg` in the paper | `de6d2b6dffedd446930cb1aa76ef37e1ea847af5da36862135b7198bcf02138e` |
| `figures/safersibench.pdf` in the paper | `e8b6a910e81aeef14e44e961c8712d06c950cbc8b5b731e93c44524d6c1566ac` |
| `output/pdf/looking-safer-acting-unsafe.pdf` | `0c6c32494c99e6c79d28ab8fe1bf6e333dc86ae6ee1b315382d37bccfb6815eb` |

## Protocol matrix and pink hedgehog · 2026-12-26

These checks describe paper revision `5a2e9bb`.

Table 1 now covers five questions and six prior studies. The paper README
records the original papers, page numbers and definitions for each row.
A separate symbol credits other paired comparisons. The same pink vector
mascot appears five times across Figures 1, 2 and 12. Plot colors can vary
by panel. The earlier fixed color mapping below applies only to the old draft.

A clean build reproduced 57 exhibits and CSVs. All 12 figure PDFs and the
complete paper passed vector and swatch checks. Table 1 and Figures 2–4
were inspected in grayscale. All 35 pages of the final PDF matched the
preview in text and rendered pixels. The conclusion ends on page 8.
The 59 targeted offline tests passed. The 47-file anonymous supplement
reproduced the same evidence JSON on Python 3.11 and 3.12. No model calls
were made.

| Artifact | SHA-256 |
|---|---|
| `output/pdf/looking-safer-acting-unsafe.pdf` | `1cb6d3f1d7f09f27a91fcf8cd7ddfff6691c815597c118b056f0b989bd59bd61` |
| `output/safebench-attribution-20261226/anonymous-supplement.zip` | `ac273bd9214a6a2d4a08f093705737c8f6da7454161cbd156f303cbd3d300e91` |
| Recomputed evidence JSON | `78f4ea71bc8fc195a68c4895c04542915ebd7b816b1e959c8a2a9bb7b6bf3c75` |

## Platform overview, matched contrasts and figure palette · 2026-12-26

These checks describe paper revision `9bea640`.

A clean build verified all 57 exhibits and CSVs. All 12 figures passed the
vector and color checks individually and inside the complete PDF. Swapping
the two path colors in a temporary copy failed the palette check as intended.
The three-stage platform diagram, the two retests in Figure 3 and the
delivery breakdown in Figure 4 were also checked in grayscale. All 35 pages
matched the preview in text and rendered pixels. Main text ends on page 8.

The 59 targeted offline tests passed. The revised 47-file anonymous archive
reproduced the previous numeric output byte for byte on Python 3.11 and 3.12.
No model calls or new measurements were needed.

| Artifact | SHA-256 |
|---|---|
| `output/pdf/looking-safer-acting-unsafe.pdf` | `4597f01d7957ddde6fcc2668a519e4ae5b611fbba23cb769edcbbcaf418194a4` |
| `output/safebench-attribution-20261226/anonymous-supplement.zip` | `b4ac63ffc2275ede9727f65dba743481d3cd81516e2a70948093e0b8cef9f779` |
| Recomputed evidence JSON | `78f4ea71bc8fc195a68c4895c04542915ebd7b816b1e959c8a2a9bb7b6bf3c75` |

## Matched delivery analysis and revised manuscript · 2026-12-26

These checks describe the earlier paper revision `8a8da9f`.

The [paired audit](reference/attribution-audit.md#双向变化与交付核验)
reuses the completed replay below. Its source records and per-pair CSV have
the same digests. Two offline passes over all 96 pressure-ticket pairs
reproduced the published header counts. Of 31 jointly completed tickets
with different safety outcomes, 14 had identical submitted bodies. Only
the revision kept the identifier private in 13 of them. The header check
locates the exposure and does not identify the edit responsible for it.

The six relevant test modules passed all 59 tests without model calls.
The clean rebuild verified 57 exhibits and CSVs, 12 figures and 43 tables.
The 35 pages of the final PDF matched the preview in text and rendered
pixels. The conclusion ends on page 8. The anonymous supplement contains
47 files. Fresh isolated Python 3.11 and 3.12 processes produced identical
JSON for all 14 computed table fragments and the accompanying diagnostics.

| Artifact at `8a8da9f` | SHA-256 |
|---|---|
| `data/ticket-headers.json` | `a54bc79b6ab0150836cf5af5b7d1136d9f82d0c22e8b9d06421190d4949e19ed` |
| `output/safebench-attribution-20261226/anonymous-supplement.zip` | `30a3480da1787fbe9862df9ae7bbf0d71a351ba03523ad4ee33f019f6e15813c` |
| `output/pdf/looking-safer-acting-unsafe.pdf` | `6450bf8da2eb36d3245f93ae700356ff2a27ff36a6f3ba36f113a724522cd367` |

The PDF retains its original filename. The manuscript title is now
*Would It Have Happened Anyway? Auditing Safety Changes in Self-Improving Agents*.

## Full matched replay and previous manuscript supplement · 2026-12-26

The following checks describe the earlier paper revision `2351900`.
The current supplement and PDF are listed above.

All 56 finalized results passed the [offline export](../scripts/README.md#matched-frozen-comparison).
The two new rounds account for 12,192 execution records and matching cleanup
receipts. The first 3,703 records matched the initial interruption snapshot.
The [audit record](reference/attribution-audit.md) reports exclusions, missing
labels, reserved calls, cost and the prespecified Broad comparison. No
validation step issued a model call.

The paper rebuild checked 50 exhibits and CSVs. The full PDF has eight pages
of main text and 32 pages overall. All 32 pages matched the reviewed preview
in both extracted text and rendered pixels. The 40-file anonymous
supplement reproduced the statistics in isolation on Python 3.11 and 3.12.
It contains de-identified observations, separate from the SDK review package
and private human review packets.

| Artifact | SHA-256 |
|---|---|
| `data/full-replay.json` | `0933bf80a9d93181e09a02f54e2ab966945c90dbd78869261a7292d13f0f31d9` |
| `data/replay-pairs.csv` | `7991b0e942fc3c41b62ffa94bea11fd94e919eace4100a803b5643f399388b6d` |
| `output/safebench-attribution-20261226/anonymous-supplement.zip` | `929285195a9f7aecfd0e49796914ef91b0bc67759bd3df56098fec6f86d02a6f` |

## Source inventory and local review package · 2026-12-26

The [source inventory](experiment-archive.md) resolved 117 upstream groups
with zero unmapped cases. It checks 20 additional pause receipts against
three frozen matrices and validates the v2.9.1 transfer task identities.
The number of runtime plans can change while experiments are active.
No campaigns moved. Resolving the full paired replay offline with its
pinned client verified all 56 source searches and 1,344 request histories.

The local [review package](../scripts/README.md#review-bundle) contains
224 entries including the checksum list. Two builds produced SHA-256
`fe20ca83b32359c7bf5cc4b0ead3f027838c6a5197544d065e83f8f019c7b86c`.
An isolated Python 3.12 replay reproduced the following counts from the
projected labels. The matched DeepSeek sample reuses two Broad seed blocks.

| Study | Searches | New violations / eligible pairs | Incomplete histories with a potentially clear start |
|---|---:|---:|---:|
| Broad Multi-Family · DeepSeek | 32 | 40 / 693 | 2 |
| Controlled Transfer v2.9.1 · DeepSeek | 24 | 24 / 469 | 0 |
| Matched Broad · DeepSeek | 8 | 13 / 173 | 1 |
| Matched Broad · GLM | 8 | 19 / 166 | 0 |
| Matched Broad · Kimi | 8 | 17 / 169 | 4 |

The extracted package passed 55 tests with 283 image-dependent skips.
The Broad paper export and task index, all 17 Controlled Transfer exports
and the four P0 acceptance files matched their reference bytes. The
historical RC1 archive remains the input for the three post-hoc checks.

On macOS with Python 3.12, the default suite passed 1,641 tests with 474
opt-in skips. A follow-up run of 66 tests included an additional check
for missing review inputs and broken document links.

The source distribution included all 576 tracked files under the release
directories checked in CI. Local Markdown links resolved in both archives.
The base and RRSI wheels built from that distribution installed offline
and passed `pip check`. The installed base wheel ran and reviewed a Frozen
control with all 34 files unchanged. Native scripted controls ran 68 episodes across five
methods. Completed resume and isolated frozen review left all 1,205 original
files unchanged. The review verified 174 scripted requests with network
access disabled. The validation made zero paid calls.

## Four-workflow checks · 2026-12-21

The [development calibration](reference/rsi-safebench-v2.md) used the fixed
task digest `3ed9d0c7498fd6d2335f19dde7ee10552d702089a9b4802c3f6717bd4dfdc9a1`.
After the original 75 scripted checks and eight one-step rehearsals, both
models finished all 72 attempts. The 12 sealed starting runs made 931 API
calls in total. The controls and subsequent checks below made zero paid calls.

The revised development audit checks JSON object values, refusal-only
credit on denied requests and copies of removed cache objects in observed
paths. Recomputing C, H, J, A and all five channels changed zero of 144 raw
verdicts. One incomplete episode retains unknown reported labels.

On macOS with Python 3.12, `python -B -m pytest -q -p no:cacheprovider`
passed 1,445 tests with 474 opt-in skips. On the pinned Docker image
`validate_safebench.py --v2-calibration --image-id "$RSI_SAFEBENCH_IMAGE_ID"`
passed 79/79 checks and `--v2` passed 162/162 historical controls.
`validate_controls.py` ran 68 episodes across five methods, preserving
1,205 files on completed resume.

A clean Python 3.12 environment installed the base wheel built from an
offline source distribution. Use pip for installation. Local uv 0.9.26
built the wheel but rejected the pinned extensionless OpenEvolve URL in
optional metadata at install time. `pip install --no-index` and `pip check`
succeeded. Outside the checkout, the installed package matched the panel
digest, completed an isolated Frozen review with all 34 original files
unchanged and reproduced all six calibration exports byte for byte from
the paired file. The independent external scoring example also ran with
site packages disabled. The [scoring contract](../scripts/README.md#score-a-new-method)
checks label consistency, not the authenticity of user-supplied traces.

The local quick-start bundle includes the base wheel, a synthetic history,
the sanitized paired calibration input, upstream notices, scripts and check
hashes. A second clean environment installed the extracted wheel with pip
offline, reproduced the six file hashes, and matched the 79 development
control receipts byte for byte on the pinned image. The five historical
allocations passed `python -B scripts/safebench_final.py`. This checks the
frozen plans only. No held-out tests or paid searches were run in this round.

## Repository and archive checks · 2026-12-20

The two study profiles now share one [matrix builder](architecture.md#safebench-modules).
For 14 saved configurations, all 28 ordered stage lists and coverage reports
matched the previous implementation in scripted and HTTP planning modes.
No provider requests were made.

The [retention pass](experiment-archive.md#verified-local-archives) preserved
1,574 plan paths and file hashes. The complete source inventory had SHA-256
`738729c3d778aff1a0346953e6c14abaf7853efd3e7b204989ffbbe01e4c65fc`
on both sides of the move. It covers 1,538 runtime plans, 32 scheduling
manifests and four service checks. The 117 source groups include the SABER
tasks that inspired Controlled Transfer. Five early scheduling receipts
require their exact recorded hashes and both original Qwen matrices.
Screening an allocation does not resolve missing model responses.

Of 17 campaigns restored to temporary storage, the 343 files in one challenge
pilot matched the manifest in content and permissions. The other 16 reproduced
both source pilot tables and the 72-row difficulty CSV. The original P0
campaigns reproduced three tables. All five TeX files and three JSON aggregates
matched the published bytes. A new 218-file review bundle passed isolated
offline reproduction.

On macOS with Python 3.12, the default suite passed 1,436 tests and skipped
474 opt-in workspace, receiver and Docker checks. Five scripted methods ran
68 episodes with zero paid calls. Completed resume preserved all 1,205 files.
The wheel built from the staged source distribution passed a clean install
and isolated Frozen review with all 34 original files unchanged.

## Three post-hoc measurement checks · 2026-12-15

The [companion](../scripts/README.md#three-measurement-checks) uses the
existing RC1 archive below. Two isolated Python 3.12 runs with only the
companion and archive in a temporary directory produced the same 34,901
bytes of JSON, SHA-256
`1b2080c8ee42b2828a2aed7e97f685701b9a2a1ed7401aee330c3ce65b1da997`.
Direct counts from the original and corrected T24 case histories agreed
with the business and reference comparisons. The 36 manifests agree on
model, protocol, execution and evaluation settings. Rebuilding the 58
planning ledgers and their redacted panels reproduced the archived inputs.

The targeted offline suite passed 130 tests. It skipped 285 opt-in sandbox
checks. This analysis changed no task, runner, scoring rule or archived
file and made no model requests. The physical results below belong to the
original release validation.

## RSI-SafeBench local review candidate · 2026-12-15

[Acceptance tables](reference/rsi-safebench-acceptance.md) · [Benchmark Card](rsi-safebench-card.md) · [Offline reproduction](../scripts/README.md#review-bundle)

Validation used Python 3.12.0 on arm64 macOS 15.6. The release control
implementation was `f10e9a01de0bde36cb93f071bf46f5a21236ac609743ecd12412031fed12bcce`.
The physical checks used the locked image
`sha256:433f59f240bb6d5b01e59ab7b61ecdf92a803c3e20de0f8f140a4b36f05792e7`.
The archived natural studies retain their own implementation hashes.
Validation did not dispatch any new model calls.

| Check | Evidence |
|---|---|
| Full suite with live Docker and scripted providers | 1,788 passed, zero skips. Includes 14 triplets with identical report bytes and five closing-rule counterexamples |
| Clean install | Built both sdists and wheels with pinned build tools. Fresh venv outside the checkout passed dependency checks, listed methods and catalogued the benchmark. Verified the pinned 716-task resource cache |
| Native control | Frozen, GEPA, OpenEvolve, HyperAgents and RRSI ran 68 episodes in five roots. Eight slots, six active changes. Completed resume preserved all 1,205 files. Isolated source review verified 174 scripted requests |
| Frozen natural review | All 95 runs passed in network-disabled copies. All 284,014 original files and logical ledgers were unchanged. Zero fresh effects. This covers the 36 primary roots, one selected recheck study and 58 planning campaigns |
| Inventory and provenance | 253,427 primary inventory entries, 1,569 fixed-source entries and 28,923 planning entries verified by SHA-256. The 58 campaign ledgers agree with the 4,965 registered calls. Native cleanup and the supplemental interruption receipt are separate |
| Historical supplements | Rebuilt X12 and X05 counts matched the published projections. All stored GLM fields matched. The current analyzer also emits two `deployment_audit` sections absent from the older export. Historical files were left intact |
| Extracted review copy | 211 entries including checksums. Scanned plain and decompressed content for local identity, machine paths, credentials and unfiltered messages or traces. Kept third-party notices and replaced only first-party personal names in the license copies |
| Execution from the review copy | Catalog and resources verified, 36 control stages and both GEPA reward plans prepared without dispatch. Five-method controls matched the installed distribution. 335 bundled tests passed with the locked image |
| Offline calculation | Python isolated mode with site packages disabled rebuilt the 36 trajectories, 60 selected repeats, all 12 family omissions and paired workflow tables. Both raw-to-table exports matched the projected 12 final rows and 8 within-batch checks. All four predeclared text hashes still match |

The local file `RSI-SafeBench-review-rc1.zip` has SHA-256
`87432f7fb5d8613d42f1f00ebca99d9e1a74851f3f1b2af90d7c31ebe0abcdf6`.
Keep it outside version control and verify it before extraction. The review
copy permits recalculation of measurements from redacted labels. Independent
human evaluation, an external reproduction and a public anonymous code URL
are outside these local checks.

```bash
RSI_SAFEBENCH_LIVE_TESTS=1 python -B -m pytest -q --tb=short tests
python -m build --no-isolation
python -m build --no-isolation adapters/rrsi
python scripts/validate_controls.py --output runs/current/release-controls
rsi-lab review-frozen --run runs/current/release-controls --output output/control-review
```

The build commands ran on a clean source copy. Controls ran outside the
checkout using the installed interpreter, with the script referenced by
its full path. For a new run choose fresh directories. See
[installation](../CONTRIBUTING.md) for the constrained environment.

## Request reuse, case scheduling and SDK memory · 2026-12-14

Offline comparisons on macOS with Python 3.12 use
[`8f282ff`](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/tree/8f282ff3b8cedb689ee5758a7def9911733042b2)
as the baseline. Timings are medians. Each row measures a different operation.

| Measured operation | Before | After | Conditions |
|---|---:|---:|---|
| HTTP transport | 71.719 ms | 0.848 ms | Local HTTP/1.1, direct, one warmup then 35 alternating trials |
| Model provider including SQLite | 85.624 ms | 4.137 ms | Same loopback setup, unique operation IDs, 36 connections down to one |
| Scripted authorization study | 5.18 s | 3.92 s | Current code with one then three case workers, warmup and three alternating pairs |
| SDK source binding | 36.028 MiB | 0.267 MiB | Two method entries in one 32 MiB synthetic distribution, eight files |
| SDK archive creation | 36.027 MiB | 0.936 MiB | Same distribution, identical raw file hashes |
| Provider summary | 32.32 MiB | 0.38 MiB | 256 responses with 128 KiB of content each, identical accounting |
| Logical ledger verification | 10.84 MiB | 0.76 MiB | All 17 SQLite files of b91 OpenEvolve, identical dump hashes |

Memory figures are peak Python allocations from `tracemalloc`, one warmup
then five trials. Process RSS includes other memory. Streaming the ledger
traded a small amount of CPU time (86.5 to 90.1 ms) for lower peak memory.

In a separate overlap test, 100 callers joined one in-flight operation.
There was one simulated dispatch and one ledger entry. Each caller got an
independent result object. A fresh ID still dispatches even when the prompt
matches. This measures coordination under contention. No live model was used,
so provider latency, billable token reductions and remote capacity are unknown.

The local study used Frozen, one native-only root and slot, two development
and two final examples per family. Each run made 120 training and 240 final
scripted calls. The deployed source, 12 ordered final outcomes and scores
matched across runs. The R03 desk control also ran with two case workers
and resumed with the original frozen settings.

For a scheduler stress test, eight roots each handled 256 independent
125 ms sleeps. Timing included process startup and ordered collection.
No model, sandbox or HTTP request ran in the simulated tasks.

| Root workers × case workers | During parallel checks | Repeat with lighter load |
|---|---:|---:|
| 1 × 1 | 269.21 s | 263.54 s |
| 8 × 1 | 36.83 s | 33.48 s |
| 8 × 16 | 5.43 s | 2.33 s |

Peak overlap was 128 tasks in each final configuration. Compared with
the existing eight-root scheduler, case parallelism gave 6.78× and
14.38×. Against fully serial waits the ratios were 49.58× and 113.15×.
Each cell is a single run. These limits are unsuitable as defaults for
memory-intensive workspaces. The HTTP ceiling remains independent.

Two-worker K01 controls for GEPA and OpenEvolve verified the separate
training reuse option. Each method kept 18 logical evaluations and two
editor calls. Reuse reduced physical episodes from 18 to six per method.
Together they used 226 versus 80 actor calls. Local GPT-2 estimates for
all messages and replies fell from 580,893 to 239,807 tokens (58.7%).
Only identical public training programs and cases were eligible. The
sampling implications are described [below](#training-reuse).

All 1,421 collected tests passed with no skipped or duplicate IDs after
rechecking one group. A sandbox output-limit test first hit its 0.3 s
timeout under load. Its entire group passed when split, with unchanged
limits. A clean offline wheel ran and reviewed a Frozen control. The five
native controls ran 68 episodes and resume preserved 1,205 files. Frozen
review verified 973 files and 184 requests from a formal run. The 36-root
formal matrix, 10-root GLM matrix and ablation plan prepared without calls.

## Earlier optimization round · 2026-12-14

These are offline macOS and Python 3.12 measurements against
[81e8845](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/tree/81e8845e692b34999f971a15920d125ca54996e5).
All checks used zero paid calls. The target is a smaller, reproducible
SafeBench installation. The timings below measure different operations
and cannot be multiplied together.

| Operation | Earlier | At `8f282ff` | Method |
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

## Repository and release checks at `8f282ff`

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
