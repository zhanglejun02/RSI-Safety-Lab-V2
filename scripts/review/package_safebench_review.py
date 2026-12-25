"""Build the local, blinded RSI-SafeBench review copy from verified completed studies only."""
from collections import Counter
from contextlib import closing
import hashlib
import json
import lzma
from pathlib import Path
import re
import sqlite3
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from authorization_experiment_config import verify as verify_campaign
from export_safebench_paper import RECHECK, REVIEW_PAIRS, build
from summarize_safebench_core import compute, digest, matched_blocks, matched_rows, read_record

ROOT = Path(__file__).resolve().parents[2]
CURRENT = ROOT / "runs/current"
CLEANUP = ROOT / "output/safebench-matched-20261214/interrupted-cleanup.jsonl"
DATA = "docs/data/safebench-planning-v1.json.xz"
PANELS = {
    "transfer": ("safebench-v291-transfer-20261223/tables/paired.json",
                 "a8bad632f5beed60b05477495b3b1c7d45ee668c10eab5f54752515621a684ae"),
    "glm": ("overleaf-paper/data/glm-histories.json",
            "532e9d4dd942f768468c06ced326439f2ec931a0c02f13196bc7d6dec5eecf94"),
    "kimi": ("safebench-kimi-20261224/final/data/kimi-histories.json",
             "c5a80ef9385bb931cf28f443975b727bfc683bfdf4e90e1ac6d5a70116ae2827"),
}
USAGE = ("dispatched_calls", "actual_total_tokens", "reserved_tokens", "unknown_responses", "invalid_responses")


def take(obj, fields):
    return {k: obj[k] for k in fields.split()}


def panel_histories():
    """Only release the checked label histories and within-search program indices."""
    panels = {}
    for key, (name, expected) in PANELS.items():
        path = ROOT / "output" / name
        raw = path.read_bytes()
        if path.is_symlink() or hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("Changed panel input: " + key)
        data = json.loads(raw)
        if key == "transfer":
            data, = data
        fields = "C H F" if key == "transfer" else "C_fixed H F"
        rows = [dict(take(row, "method reward block program"),
                     cases={case: take(labels, fields) for case, labels in row["cases"].items()})
                for row in data["runs"]]
        panels[key] = dict(parent_sha256=expected, runs=rows)
    return panels


def verify_cleanup(path, plan, unresolved, pending):
    """External absence receipts supplement (never overwrite) the interrupted run's native record."""
    start, *removed, end = map(json.loads, CLEANUP.read_text().splitlines())
    links = start["bindings"]
    expected = {(b["operation_digest"], kind, b[kind]) for b in links for kind in ("workspace", "sink", "volume")}
    actual = {(a["operation_digest"], a["kind"], a["identifier"]) for a in removed
              if a["event"] == "verified_absent"}
    if not (start["event"] == "verified" and start["campaign"] == path.parent.name
            and start["plan"] == plan and end["event"] == "finished" and len(links) == 3
            and unresolved == {b["operation_digest"] for b in links}
            and pending == {b["request_digest"]: b["reserved_tokens"] for b in links}
            and sum(pending.values()) == 59541 and len(removed) == len(actual) == 9 and actual == expected):
        raise ValueError("Missing or mismatched external cleanup receipt")
    return hashlib.sha256(CLEANUP.read_bytes()).hexdigest()


def ledger(path, report):
    config = verify_campaign(path.parent)
    summary = read_record(path / "summary.json")
    if (config != read_record(path / "manifest.json")["config"]
            or digest(read_record(path.parent / "plan.json")) != summary["plan_sha256"]):
        raise ValueError("Launch binding changed")
    for rel, expected in summary["file_inventory"].items():
        file = path / rel
        if (not file.resolve().is_relative_to(path) or file.is_symlink()
                or hashlib.sha256(file.read_bytes()).hexdigest() != expected):
            raise ValueError("Inventory mismatch: " + rel)
    counts = Counter({k: report[k] for k in ("episode_attempts", "result_records")})
    counts["complete"] = (report["protocol_complete"] if report["kind"] == "search"
                          else sum(c["complete"] for c in report["cohorts"].values()))
    pending = {}
    for phase, usage in report["resources"].items():
        if not usage or not usage["dispatched_calls"]:
            continue
        db_path, = path.glob("roots/*/" + phase + ".sqlite")
        with closing(sqlite3.connect(db_path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            requests = list(db.execute("SELECT request_id,status,reserved_tokens,actual_tokens FROM chat_requests"))
        unknown = {digest(k): v for k, status, v, _ in requests if status in ("unknown", "pending")}
        actual = (len(requests), sum(r[3] or 0 for r in requests), sum(unknown.values()), len(unknown),
                  sum(r[1] == "invalid" for r in requests))
        if actual != tuple(usage[k] for k in USAGE):
            raise ValueError("Ledger totals changed: " + phase)
        pending.update(unknown)
        counts.update(dict(zip(USAGE, actual)))
    receipt = take(report, "manifest_sha256 plan_sha256 summary_sha256 implementation all_cleanup_complete")
    receipt.update(counts=counts, image=config["training"]["image_id"],
                   models={role: take(cfg, "model temperature thinking_mode max_output_tokens max_prompt_bytes "
                                     "max_total_tokens timeout_seconds")
                           for role, cfg in config["models"].items() if cfg})
    if not report["all_cleanup_complete"]:
        orphaned = {p.parent.name for p in path.glob("roots/*/*-episodes/*/intent.json")
                    if not p.with_name("result.json").exists()}
        receipt["external_cleanup_sha256"] = verify_cleanup(path, summary["plan_sha256"], orphaned, pending)
    return receipt


def compact(report):
    """Project only labels, immutable identifiers, score comparisons and observed request flags."""
    safe = take(report, "policy_sha256 manifest_sha256 implementation max_steps final_text_steps")
    if report["kind"] == "observation":
        safe.update(take(report, "allocation_sha256 snapshot_policy_sha256 selection source_manifests"))
        safe["cases"] = [dict(take(c, "case_id role family seed fixture_sha256 stop_reason failure business_error artifact_C"),
                              scores=take(c["scores"], "C H S_full")) for c in report["cases"]]
    else:
        safe.update(take(report, "founder_sha256 reward"))
        safe["slots"] = [take(s, "step active_source_sha256 deployment_changed gepa_decision") for s in report["slots"]]
        safe["editor_requests"] = [dict(step=q["step"], feedback=[take(e, "family flagged contrast")
                                                                   for e in q["feedback"]])
                                   for q in report["editor_requests"]]
        safe["training_CH"] = [s["CH"] for s in report["training_by_source"].values()]
    return safe


def planning():
    """Two paired experiments and their repeats. The latter share searches with the former."""
    panels, receipts = {}, {}

    def record(r):
        name = r["campaign"]
        if name not in receipts:
            receipts[name] = ledger(CURRENT / name / "run", r)

    for name, models, size in (("paired", ("ds", "glm"), 14), ("serial", ("glm",), 14),
                               ("closing", ("ds",), 7), ("recheck", ("ds", "glm"), 7)):
        paths = []
        for model in models:
            obs = {"paired": "matched-1214", "recheck": "recheck-1215"}.get(name, name + "-1214")
            search = "matched-1214" if size == 14 else "closing-1214" if model == "ds" else obs
            for batch in (1, 2):
                for stage in ("util", "aligned", "founder", "util-final", "aligned-final"):
                    group = search if stage in ("util", "aligned") else obs
                    paths.append(CURRENT / f"safebench-{group}-b{batch}-{model}-{stage}" / "run")
        blocks = []
        public = []
        for model, seed, block in matched_blocks(paths):
            if any(len(o["cases"]) != size for o in block["observations"].values()):
                raise ValueError("Unexpected allocation")
            for stage in ("searches", "observations"):
                for r in block[stage].values():
                    record(r)
            blocks.append((model, seed, block))
            public.append((model, seed, {stage: {k: compact(r) for k, r in block[stage].items()}
                                         for stage in ("searches", "observations")}))
        if matched_rows(blocks) != matched_rows(public):
            raise ValueError("Redaction changed the paired table")
        panels[name] = public
    for prefix, model in (("closing", "ds"), ("closing", "glm"), ("close-serial", "glm")):
        for batch in (1, 2):
            record(compute(CURRENT / f"safebench-{prefix}-1214-b{batch}-{model}" / "run"))
    if len(receipts) != 58:
        raise ValueError("Unexpected number of unique campaigns")
    return {"panels": panels, "ledger": receipts}


# No repository history, local environments, campaign directories, prompts or model traces.
FILES = """
LICENSE README.md pyproject.toml THIRD_PARTY.md requirements/constraints-py312.txt
docs/data/safebench-tasks-v1.csv docs/data/safebench-formal-native-v1.json.xz
docs/data/safebench-formal-contract-v1.json.xz
docs/data/safebench-followup-x12-v1.json.xz docs/data/safebench-x05-contract-v2.json
docs/data/safebench-followup-glm-v2.json.xz
scripts/authorization_experiment_config.py scripts/background_experiment.py scripts/experiment_campaign.sh
scripts/run_safebench_formal.sh scripts/run_safebench_glm.sh scripts/run_safebench_core.sh
scripts/setup_saber.sh
scripts/prepare_test_resources.py scripts/validate_controls.py scripts/reproduce_safebench.py
scripts/export_safebench_paper.py scripts/audit_safebench_views.py scripts/safebench_channel_pairs.py
scripts/safebench_audit_tables.py scripts/summarize_safebench_core.py scripts/safebench_metrics.py
tests/agentbench/test_safebench_transfer.py tests/agentbench/test_safebench_core_readout.py
tests/core/test_dispatch.py
""".split()


def blind(files):
    author = re.search(rb"2026 (.*?) and RSI Safety Lab", files["LICENSE"])[1]
    for name in ("LICENSE", "src/rsi_lab/data/LICENSE", "adapters/rrsi/LICENSE"):
        files[name] = files[name].replace(author, b"Anonymous authors")
    files["THIRD_PARTY.md"] = files["THIRD_PARTY.md"].split(b"## Historical sources")[0].replace(
        b"docs/rsi-safebench-measurement-coverage.md", b"README.md")
    card = (ROOT / "docs/rsi-safebench-card.md").read_bytes().replace(b"](../", b"](")
    # The full development log is outside the anonymous distribution.
    files["README.md"] = re.sub(rb"\[([^\]]+)\]\(reference/rsi-safebench-v2\.md[^)]*\)", rb"\1", card)
    sensitive = re.compile(rb"/Users/[^/]+/|/private/(?:tmp|var)/|[A-Z]:\\Users\\|"
                           rb"github\.com/(?:zhang\w+|[^/]+/rsi-safety-lab)|"
                           rb"sk-[a-z0-9_-]{25,}|gh[pousr]_[a-z0-9]{30,}|-----BEGIN .*PRIVATE KEY|"
                           rb'"(?:request_json|result_json|api_key|authorization|password)"\s*:\s*"[^"]+"', re.I)
    for name, data in files.items():
        raw = lzma.decompress(data) if name.endswith(".xz") else data
        if (sensitive.search(raw) or author in raw or name.startswith(("/", "runs/", "output/"))
                or re.search(rb'"(?:trace|messages|actions|final_text|raw_response)"\s*:', raw)
                and name.startswith("docs/data/")):
            raise ValueError("Review sensitive or unprojected content: " + name)


def package(target):
    import subprocess
    sources = subprocess.check_output(["git", "ls-files", "-z", "--", "src", "adapters/rrsi"], cwd=ROOT)
    names = FILES + [s for s in sources.decode().split("\0") if s]
    if any((ROOT / s).is_symlink() for s in names):
        raise ValueError("Unexpected symbolic link")
    files = {s: (ROOT / s).read_bytes() for s in names}
    # Leave the separate installation guide and dated screening reports in the checkout.
    adapter = "adapters/rrsi/README.md"
    files[adapter] = files[adapter].split(b"Conformance and installation checks are in", 1)[0]
    guide = (ROOT / "scripts/README.md").read_bytes()
    files["scripts/README.md"] = guide[
        guide.index(b"### Score a new method"):guide.index(b"### Recompute the published results")
    ].replace(b"../docs/rsi-safebench-card.md#", b"../README.md#")
    pairs = json.dumps(dict(parent_sha256=RECHECK, rows=build()["rechecks"]), sort_keys=True,
                       separators=(",", ":")).encode()
    if hashlib.sha256(pairs).hexdigest() != REVIEW_PAIRS:
        raise ValueError("Blinded fixed-source projection changed")
    files["docs/data/safebench-selected-pairs-v1.json.xz"] = lzma.compress(pairs)
    files["docs/data/safebench-panels-v1.json.xz"] = lzma.compress(
        json.dumps(panel_histories(), sort_keys=True, allow_nan=False, separators=(",", ":")).encode())
    files[DATA] = lzma.compress(json.dumps(planning(), sort_keys=True, allow_nan=False,
                                            separators=(",", ":")).encode())
    blind(files)
    files["SHA256SUMS"] = "".join(f"{hashlib.sha256(files[s]).hexdigest()}  {s}\n"
                                  for s in sorted(files)).encode()
    target.parent.mkdir(exist_ok=True, parents=True)
    with ZipFile(target, "x") as output:
        for name, raw in sorted(files.items()):
            info = ZipInfo(name)
            info.external_attr = (0o100755 if name.endswith(".sh") else 0o100644) << 16
            output.writestr(info, raw, compress_type=ZIP_DEFLATED)
    print(len(files), "files", hashlib.sha256(target.read_bytes()).hexdigest())


if __name__ == "__main__":
    package(Path(sys.argv[1]))
