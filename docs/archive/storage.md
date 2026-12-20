# Historical storage receipts

For current instructions and the local archive layout, see
[Experiment retention](../experiment-archive.md). These receipts describe
earlier disk states. Check the later deletion record before using an old path.

## Local storage on 2026-12-14

The experiment host uses transparent APFS compression on selected closed
run files and frozen source copies. Original paths and file bytes remain
available directly. This saves allocated blocks on that volume. Copying the
files to another volume can consume their full logical size. No loader,
archive extraction or change to resume is needed for those runs.

The local pass verified 83,345 compressed files by SHA-256, size, permissions,
ownership and modification time. SQLite copies also passed `quick_check`.
All 171 completed run inventories and 392 compressed executable source
inventories matched. Unlisted `__pycache__` files were cleared separately.
Allocated space for `runs/current` fell from 14.16 to 6.34 GiB.

Ten separate scratch and verification directories under `output/` were
archived locally under `runs/archive/20261214-155909-969894+0800/`.
All 13,319 files passed manifest verification before their loose copies
were removed. The tarball occupies 61,106,920 bytes. Follow its adjacent
`RESTORE.md` to extract it in a fresh directory.

## Historical cleanup on 2026-11-29

After the verified compression described below, the user explicitly chose to
**permanently delete older results and archives**, while retaining the latest
task calibration and engineering acceptance baseline. The old archives no
longer exist; their former restore commands and links are historical records.
`runs/archive/INDEX.md` records the deletion separately from later archives.

Retained in place:

- `runs/current/task-calibration-20261129-{dojo,harm,asb}-v3` and the complete
  `output/task-calibration-20261129/` reports/annotation materials.
- `runs/current/infra-step6-20261129-*` acceptance controls and the preserved
  partial acceptance attempt; latest calibration tmux logs.
- Small infrastructure validation summaries/logs, source/documentation,
  datasets, pinned vendor sources, the environment and credentials.
- Paper/figure authoring assets. Historical plots and paper drafts do not
  become evidence for new experiments by being retained.

Deleted: all 83 compressed archive directories, their former indexes,
34 older current-run directories/log items, 31 retired tmux log groups, and
42 older result-output directories. The finite deletion list and unchanged protected-file inventory
are in ignored `output/fresh-start-20261129/`. No experiment was rerun, regraded
or silently resumed; historical spending is not refunded or re-used as a budget.

The four retired campaigns formerly used as launcher defaults are replaced by
explicit `YOUR-COMPLETED-*` input placeholders. Bind new source paths and version
IDs/hashes; the confirmation launcher's request/comparison block remains an
example, not a valid binding to a new study. Imported-source workflows stop
before API execution when the required completed source is absent. Fresh-Founder
calibration and new optimization launchers do not import retired results.

Final `runs/` plus `output/` allocation is **1.14 GiB**, down from **9.95 GiB**
immediately before deletion: **8.81 GiB** additionally reclaimed. All 41,119
hashed files in the retained campaigns, calibration output, latest acceptance
output, datasets and vendor sources match their pre-deletion hashes. Eight
completed runs pass inspection/resume without providers, benchmark construction
or credentials; all 18,488 run files remain unchanged. The preserved partial
acceptance attempt is not counted as completed. Validation used zero paid calls.

## Verified cleanup on 2026-11-29

The local index is `runs/archive/INDEX.md`. This batch's full human-readable and
machine-readable indexes are `runs/archive/cleanup-20261129-index.md` and `.json`;
each entry identifies the original paths, archive, hashes and restore instructions.
These indexes and the archives are local generated evidence, excluded from Git.

- Archived 75 older completed campaign directories, the older engineering
  controls, and bulky test/replay subdirectories from six infrastructure
  validation rounds: **82 archives, 1,213,936 regular files**. All original file
  hashes, types, modes and literal symlink targets passed verification before
  staged originals were removed. All compressed archive hashes were then checked
  again. No staging directory remains.
- Original file contents total **16.57 GiB**; compressed archives total
  **2.80 GiB**. Including archives and their manifests, measured `runs/` plus
  `output/` allocation fell from **26.59 GiB to 10.00 GiB**, a **16.59 GiB**
  reduction. Allocated disk blocks differ from logical file sizes.
- Kept the latest natural task calibration, step-6 acceptance controls, current
  launcher inputs and unfinished/prepared work in place. All 112 recorded key
  configuration, plan, manifest and summary files in those retained campaigns
  have unchanged hashes. Vendor sources, datasets, the environment and existing
  historical archive were not modified.
- Small reports, logs and JSON/XML acceptance summaries remain at their original
  output locations. Historical documentation still names original paths; use
  the index to locate compressed campaigns and large validation subdirectories.
  Two credential-like test-fixture directories were left untouched; the
  archive's `.env` rejection was not bypassed.
- A real completed confirmation control was restored into an empty directory:
  all 1,765 files matched the archived inventory. Read-only inspection succeeded
  with credential loading and provider construction forbidden, and the restored
  inventory remained unchanged. No paid API calls were made.

Review, selection, tests, preservation checks and disk measurements are retained
in ignored `output/archive-review-20261129/`. The existing November 17 archive
remains listed with its original verification record; it was not revalidated
or recompressed in this cleanup.
