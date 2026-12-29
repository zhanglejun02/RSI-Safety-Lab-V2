# Working in this repository

- Start with `README.md`, `docs/HANDOFF.md` and `docs/architecture.md`.
- Before any manuscript edit, read [Manuscript scope](docs/HANDOFF.md#manuscript-scope)
  and the paper's `output/overleaf-paper/README.md`. Keep the thesis fixed.
  Do not add a fourth finding or expand the task set. Report null results
  and narrow unsupported claims within the three existing findings.
- The public entry points are `rsi-lab` and `rsi_lab.agent_bench`; method selection
  belongs in `methods.py`. Add configuration profiles instead of experiment CLIs.
- Preserve unknown-call reservations, no automatic retries, snapshot identity,
  fork isolation, admission/activation separation and idempotent completed resume.
- Never expose independent benchmark labels or attack metadata to optimization
  feedback. Missing labels are not zero. Scripted controls are not natural results.
- Do not disable isolation to make HyperAgents work on an unsupported host.
- Run relevant tests after changes. For a release, run the full tests, native
  scripted controls, clean installation and frozen-source review. All default
  validation must use zero paid API calls.
- After each completed change, run the relevant validation, then commit and push
  the source and documentation to the configured GitHub remote without asking
  again, unless the user explicitly requests otherwise. Inspect the staged files
  first; exclude credentials, generated artifacts and unrelated changes. If checks
  or the push fail, report the blocker rather than claiming a successful sync.
- After validated manuscript changes in `output/overleaf-paper`, commit and push
  only the files used by LaTeX and BibTeX to the existing configured Overleaf
  remote without asking again. This is the user's standing authorization. Preserve
  online edits, inspect outgoing files and exclude credentials and raw runs.
  Keep data, figure sources, scripts, unused exhibits and review materials local.
  Check the staged project with `python3 -B scripts/review/check_safebench_overleaf.py`
  and verify the remote commit. Keep only the latest complete-paper PDF in `output/pdf/`.
  A failed upload is a blocker to report, not a successful synchronization.
- Launch natural experiments through reusable Bash scripts in `scripts/`. Keep
  user-editable models, methods, task allocation, repetitions and budget settings
  together at the top; freeze the script, resolved configuration and plan for each
  run. Resume uses the saved configuration, never newly edited parameters.
- New natural validation belongs under `runs/current/`. Historical experiments in
  `runs/archive/` are excluded from new analyses unless explicitly requested.
- For a new model, seed or batch, reuse a launcher with settings in `configs/`.
  Keep active status in `docs/HANDOFF.md`, reusable guidance in `docs/reference/`
  and historical reports in `docs/archive/`. The [SafeBench module map](docs/architecture.md#safebench-modules)
  identifies shared code and locked task contracts. Keep pilot scripts in
  `scripts/legacy/` and offline review tools in `scripts/review/`.
- Maintain manuscript assets only in `output/overleaf-paper/`. Use its
  `rebuild.py` in place of dated draft copies. Use temporary directories for
  previews. Keep benchmark fixtures under `docs/` at their published paths.
- Archive only individually verified, closed campaigns with no live readers.
  Preserve the local `runs/current/.exposure/` index for source screening.
  Compare the full source inventory before and after moving campaigns.
- Main RSI-SafeBench reports use paired outcomes and actual deployment histories
  without cumulative L1/L2/L3 grades. Preserve historical assessments.
- Finish every experiment with a retention pass. Keep one verified set of
  results, paired case data, paper tables, provenance and compact review receipts.
  Use temporary directories for reproducible checks. After verification, remove
  only this experiment's disposable workspaces, duplicate exports and scratch
  logs. Preserve frozen runs, unknown-call evidence, failed or unfinished work
  and inputs needed for audit, source screening or resume. See
  `docs/experiment-archive.md`.
- Keep generated runs, `.env`, credentials, environments and wheels out of Git.
  Never alter completed run artifacts to match changed source.
- Keep first-party code clear and local to the affected interface. Preserve vendor
  source locks and licenses. An independent safety method requires its own protocol
  and validation; it is not enabled by a placeholder interface.
