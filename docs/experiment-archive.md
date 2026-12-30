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

## Local layout

| Path | Purpose |
|---|---|
| `runs/current/NAME/` | One new allocation and its original attempts. Leave active work, holds, failed attempts, plans and audit dependencies in place. |
| `runs/current/.exposure/` | Checksummed copies of allocation plans only. Source screening uses their original paths and never reads results from the archive. |
| `runs/archive/ID/` | Verified historical evidence, restoration instructions and the original path list. Excluded from new analyses. |
| `output/overleaf-paper/`, `output/pdf/` | Sole paper working tree and latest complete PDF. Rebuild in temporary storage with the paper's `rebuild.py`. |
| `output/saber-runtime/` | Local Docker tools and environment referenced by the launchers. Keep available. |
| `docs/data/`, `docs/tables/`, `docs/figures/` | Published benchmark inputs and comparison fixtures with stable URLs, independent of the manuscript. |

Use a temporary directory for tests, plots and previews. A model or seed
change belongs in the existing launcher and configuration. Keep the current
decision in [HANDOFF](HANDOFF.md) and historical context in [the archive](archive/).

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

Explicit selection leaves every unnamed path in place. You cannot select
`runs/current/` as a whole, retained plans, archives, vendor sources, datasets,
the paper, its PDF or the Docker runtime. The tool rejects paths outside
`runs/`, `output/` and `exports/`, overlapping inputs and symlink parents.
It stores a selected symlink literally. Keep current launcher inputs,
unfinished work and the latest analysis results unpacked.

For a completed single campaign, select its whole directory. Before moving
it, the tool verifies both plan copies and each file in the sealed inventory.
For a fixed-program replay (`saved-update-confirmation-v1`), it verifies the
summary's manifest digest, the manifest's plan digest and the exact root
allocation. The manifest must itself appear in the sealed inventory.
It preserves those plans under `runs/current/.exposure/<digest>/` using the
original relative paths. The directory name binds every plan path and hash.
Missing records, edits or a conflicting reuse of a restored name stop the
source audit. An identical restored plan counts once. Archiving the same
selection again reuses its verified plans. Keep the index in place together
with matrix and partial allocations.
Confirm that downstream readers no longer require the live run before archiving.

Keep the Kimi 20261224 and both Qwen 20261223 pause receipts with their
original matrices and allocation plans. The source audit checks each set
of relative names and byte hashes, then verifies the frozen stage plans.
These 20 scheduling records add no allocations. A missing, changed or extra
receipt in a retained set stops the check. Controlled Transfer v2.9.1
maps to the same upstream sources as the corresponding T1 and T2 tasks.

For a settled four-workflow **baseline** only, explicitly select each complete
`runs/current/NAME/baseline-deepseek` or `baseline-glm` directory. Check for
readers first. The tool checks the dev-only allocation, frozen matrix inputs,
all listed stages, both plan copies per stage, sealed files and the spend
ledger. Active SQLite sidecars, unsettled charges or additional stages stop
archival. Search, focused and held-out matrices remain in place. Keep each
version's compact reports in `output/`. Restore the matching matrix before
following historical instructions that read raw runs.

Compare this digest before and after archiving on the same checkout with
the pinned SABER data available. If it changes, keep both sets of records
and investigate the difference before using the inventory.

```bash
.venv/bin/python -B - <<'PY'
from rsi_lab.benchmarks.saber_catalog import source_lock
from rsi_lab.benchmarks.safebench.source_audit import inventory
from rsi_lab.serialization import digest

_, manifest = source_lock()
print(digest(inventory("runs/current", manifest)))
PY
```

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

## Restore early SafeBench checks

The Dec 30 archive holds the nine P0 v3 runs, the GEPA instruction ablation,
the GLM reward pair and the scripted and natural selected-case replays. The
unsuccessful first launch remains in place. The P0 acceptance receipt is
still under `output/`. Use a fresh directory on the experiment host.

```bash
archive=runs/archive/20261230-174633-568551+0800/experiments.tar.gz
echo '15ac6fa29214c68b03c31c143f8971c80d2106f742a708c2b00e278acd0e5620'"  $archive" | shasum -a 256 -c - &&
restored=$(mktemp -d) &&
tar -xzf "$archive" -C "$restored"
```

For the [P0 tables](tables/README.md), copy the original acceptance
receipt into the scratch tree and supply its root to the exporter.

```bash
receipt=output/safebench-p0-v3-20261211/natural-acceptance.json
mkdir -p "${restored:?}/$(dirname "$receipt")"
cp "$receipt" "$restored/$receipt"
.venv/bin/python -B scripts/legacy/summarize_safebench_acceptance.py \
  --root "$restored" --output-dir "$restored/recomputed"
```

For the other four checks, set `RUN="${restored:?}/runs/current"` and use
the original directory names below it. Keep the original control report.
The current exporter also shows the HTTP column introduced for the natural
replay. All original control fields were checked separately.

## Verified local archives

For a historical name, find the corresponding entry in `archive-plan.json`.
Use the adjacent `RESTORE.md` in a new directory. The archive ID is local to
the experiment host.

| Archive ID | Contents |
|---|---|
| `20261230-174633-568551+0800` | 13 closed campaigns, 24,828 files, 26 indexed plan copies. Restored to an empty directory. The 13 summaries and 12 offline exports matched the pre-archive checks. The full source inventory stayed `7e6ff5b65c790bedfc40d5496bb7dfd7198fd70284d2ce990e7ab7641380062e`. |
| `20261222-005547-692546+0800` | Ten closed development baselines from v2.3–2.6 and v2.8–2.9. Verified 60 stages and 34,975 files. All 120 plan copies were indexed. The full source inventory digest stayed `0f1280a8a76bd049a6c9c62e67ea5eaf26f066a983286de091b0a88f2facba83`. |
| `20261220-163726-769058+0800` | 157 closed calibration and pilot campaigns, 144,676 files. All 1,574 plan paths and hashes and the complete source inventory matched before and after archival. |
| `20261220-162629-301518+0800` | 123 historical output paths, including previous drafts, logs, old build checks and previews. All 3,495 files passed SHA-256 verification. |
| `20261214-155909-969894+0800` | Ten earlier scratch and verification trees. |

On the original host, a separate APFS compression pass checked 378,425 files
across 225 sealed runs. Of these, 54,461 files occupied fewer blocks with
the same bytes, paths, modes, owner and modification time. The 3,379 compressed
SQLite files passed `quick_check`. These counts overlap the archived pilots.
Allocated space for `runs/current/`, `runs/archive/` and `output/` combined fell
from 15.78 GiB to 10.72 GiB, including archives and manifests. The local
`runs/archive/INDEX.md` links to the compression receipt and restore guides.
See [earlier receipts](archive/storage.md) for the November deletion record.
