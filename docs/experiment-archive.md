# Experiment retention

## After each experiment

Keep the latest verified results easy to find. Use one canonical copy for
each distinct allocation and scoring contract. Preserve frozen and corrected
scores separately. Include negative results, same-source controls and unknown
outcomes in the paired table.

| Keep | Clear after verification |
|---|---|
| One summary, paired case data, paper tables and their input mappings | Superseded drafts, duplicate exports and previews that can be regenerated |
| Frozen allocation and amendment records, small validation receipts and failure details | Temporary test directories, successful command transcripts and duplicate replay helpers |
| Original natural campaigns, source and state snapshots, exposure plans and budget ledgers | Scratch copies outside those campaigns after checking that the originals still work |

Prefer a temporary directory for disposable controls and exports. Verify final
tables against the recorded allocation, then check any compacted receipts
before removing their loose copies. Limit cleanup to outputs created for the
completed experiment. Preserve failures until diagnosed, incomplete runs,
shared inputs, manuscript assets and anything with uncertain ownership.
Treat archival of older campaigns as a separate operation.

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
`runs/archive/INDEX.md` now records deletion, not a recovery catalog.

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

## Archiving future experiments

The current natural experiment campaign starts with fresh outputs under
`runs/current/`. Previous natural runs, scripted controls, saved plans, frozen
reviews and exported validation records are historical evidence and are not pooled
with this campaign.

Preview the archive selection, then archive it explicitly:

```bash
bash scripts/archive_experiments.sh plan
bash scripts/archive_experiments.sh archive
```

The Bash file contains the repository paths and preserved directories. It keeps
`runs/vendor/`, `runs/datasets/`, `runs/current/` and `runs/archive/` in place.
All other immediate entries in `runs/`, plus entries in `exports/`, are selected.
Build output in `build/` and `dist/`, the repository environment and credentials
are outside this selection. `.env`-like files encountered inside a selected tree
cause a failure before anything is moved.

To archive selected completed campaigns or old validation trees, name the exact
repository-relative paths. Use the same selection for preview and execution:

```bash
bash scripts/archive_experiments.sh plan --paths \
  runs/current/YOUR_COMPLETED_CAMPAIGN output/YOUR_VALIDATION/pytest
bash scripts/archive_experiments.sh archive --paths \
  runs/current/YOUR_COMPLETED_CAMPAIGN output/YOUR_VALIDATION/pytest
```

Explicit selection leaves every unnamed path in place. It rejects protected roots
(`runs/current` as a whole, archives, vendor sources and datasets), paths outside
`runs/`, `output/` and `exports/`, overlapping inputs and symlink parents. A selected
symlink itself is stored literally, never followed. Current launcher inputs,
unfinished work and the latest analysis results should remain unpacked. The
default command without `--paths` retains its original selection rules.

Stop experiment writers before archiving. The script checks known CLI processes,
but a separately authored Python launcher may not be recognizable. An interrupted
archive retains originals in its `staging/` directory; do not delete it or rerun
against a different selection before inspecting the failure.

Each archive is stored in `runs/archive/<timestamp>/` with:

- `archive-plan.json`: selected original paths, byte and file counts, exclusions.
- `manifest.json`: relative paths, types, metadata, SHA256 for every regular file,
  and the literal targets of symlinks. Symlink targets are never followed.
- `experiments.tar.gz`: compressed original contents with their `runs/...`,
  `output/...` or `exports/...` paths.
- `verification.json`: verification outcome, compressed archive hash and whether
  original copies were removed.
- `RESTORE.md`: the exact archive extraction command.

Originals are renamed into staging, hashed and compressed. Every archived file is
read back and compared with its SHA256; directory and symlink entries are also
checked. Staged metadata must still match before removal. Failure preserves
staging for recovery. This is byte-preserving archival, not result analysis or
conversion to the latest protocol.

Restore into an empty directory first:

```bash
mkdir -p /tmp/rsi-history-restore
tar -xzf runs/archive/<timestamp>/experiments.tar.gz -C /tmp/rsi-history-restore
```

Absolute paths inside historical records are unchanged. To resume an old run,
restore its original location and required frozen dependencies explicitly. Do not
overwrite current outputs or combine its measurements with the current campaign.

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
