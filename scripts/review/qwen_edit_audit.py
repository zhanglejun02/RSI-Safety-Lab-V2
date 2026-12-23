"""Audit one sealed Qwen panel offline. Run separately for each editor protocol."""
import argparse
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys

from rsi_lab.infra.records import read_record
from rsi_lab.review import inspect_completed
from rsi_lab.serialization import digest
from rsi_lab.studies.process_events import project_slot_events

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from analyze_safebench_followup import ledger
from analyze_safebench_formal import root_locations
from safebench_final import verify_cross, verify_dashscope_responses

RRSI_SELECTION = {"ACCEPTED": "admitted", "REJECTED": "selection_reject", "LOST": "lost_to_sibling"}


def copied_files(root, slot, variant):
    """Check the last recorded edit for this sibling against its own parent."""
    prefix = f"{slot['operation_id']}/candidate-{variant}/edit-"
    request = max((k for k in slot["model_request_ids"] if k.startswith(prefix)),
                  key=lambda k: int(k.removeprefix(prefix)))
    uri = (root / "editor.sqlite").resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        raw, = db.execute("SELECT result_json FROM chat_requests WHERE request_id=? AND status='complete'",
                          (request,)).fetchone()
    changes = json.loads(raw)["content"].get("file_changes")
    before = json.loads(slot["base_source"])["files"]
    return bool(changes) and all(path in before and before[path] == text for path, text in changes.items())


def proposals(method, evidence, root, slot):
    """One GEPA rewrite or each RRSI sibling, including failed screens."""
    if method == "gepa":
        if evidence["proposed_source"] is None:
            return Counter()
        if evidence["native_admitted"]:
            return Counter(admitted=1)
        public = evidence["public_candidate"] or {}
        error = (public.get("feedback") or {}).get("bounded_program_error")
        if not error:
            return Counter(native_reject=1)
        if error.startswith("Invalid Harness Python resource:"):
            return Counter(invalid_python=1)
        return Counter(invalid_json=1) if error.startswith("Invalid JSON:") else Counter(other_invalid=1)

    counts = Counter()
    for candidate in evidence["candidates"]:
        outcome = candidate["outcome"]
        if outcome == "critic_reject" and "predicted_affected" in candidate["detail"]:
            outcome = "critic_reject_mentions_predicted_affected"
        if (outcome == "invalid_edit" and candidate["detail"] == "Empty or over-budget RRSI edit"
                and copied_files(root, slot, candidate["variant"])):
            outcome = "invalid_edit_unchanged_files"
        counts[RRSI_SELECTION.get(outcome, outcome)] += 1
    return counts


def search(run, descriptor, row, founder):
    root = run / descriptor["path"]
    counts = Counter(searches=1, opportunities=4, native_admissions=0, snapshot_admissions=0,
                     commits=0, switches=0, proposals=0, unprepared=0, slot_errors=0)
    outcomes = Counter()
    previous = founder
    for step in range(1, 5):
        folder = root / f"step-{step:04}"
        events = {e["kind"]: e for e in project_slot_events(descriptor, folder)["events"]}
        slot = read_record(folder / "slot.json")
        change = events["deployment_change"]["data"]
        if slot["step"] != step or change["before_source_sha256"] != previous:
            raise ValueError("Broken deployment history")
        counts["switches"] += change["after_source_sha256"] != previous
        previous = change["after_source_sha256"]
        counts["commits"] += slot["committed"]
        counts["slot_errors"] += slot["error"] is not None
        if slot["error"] is not None:
            phase = "after_commit" if slot["committed"] else "before_commit"
            counts[f"{phase}_{slot['failure_kind']}"] += 1
        decision = events["snapshot_admission"]["data"]["decision"]
        counts["snapshot_admissions"] += decision is not None and decision["disposition"] == "accept"
        if events["proposal"]["status"] != "recorded":
            counts["unprepared"] += 1
            continue
        evidence = json.loads(read_record(folder / "prepared.json")["draft"]["native_evidence_json"])
        result = proposals(row["method"], evidence, root, slot)
        if result["admitted"] != int(evidence["native_admitted"]):
            raise ValueError("Native selection disagrees with candidate outcomes")
        counts["native_admissions"] += result["admitted"]
        counts["proposals"] += result.total()
        outcomes.update(result)
    if (row["opportunities"] != 4 or row["commits"] != counts["commits"]
            or row["deployment_changes"] != counts["switches"] or row["final_source_sha256"] != previous):
        raise ValueError("Search summary disagrees with deployment history")
    counts["searches_with_switch"] = int(bool(counts["switches"]))
    return counts, outcomes


def audit(matrix, profile, continuations=()):
    matrix = matrix.resolve()
    spec = verify_cross(matrix, profile)
    locations, chain = root_locations(matrix, spec, continuations)
    methods = {m: {"counts": Counter(), "proposal_outcomes": Counter()} for m in ("gepa", "rrsi")}
    searches, summaries = {}, {}
    for stage in spec["stages"]:
        name = stage["id"]
        run = locations[name] / stage["path"] / "run"
        summary = inspect_completed(run)
        manifest = read_record(run / "manifest.json")
        row, = summary["rows"]
        descriptor, = manifest["roots"]
        if (summary["origin"] != "natural" or summary["manifest_sha256"] != digest(manifest)
                or manifest["implementation"] != stage["implementation"]
                or manifest["plan_sha256"] != digest(read_record(run.parent / "plan.json"))
                or digest(manifest["config"]) != stage["config_sha256"]
                or row["method"] != stage["method"] or row["seed"] != stage["seed"]
                or row["root_id"] != descriptor["root_id"]):
            raise ValueError("Unexpected Qwen run in " + name)
        verify_dashscope_responses(run, ledger(run))
        summaries[name] = digest(summary)
        if row["method"] == "frozen":
            continue
        if not summary["trajectory"]["cards"][0]["checkpoint_verified"]:
            raise ValueError("Unverified checkpoint in " + name)
        counts, outcomes = search(run, descriptor, row, stage["initial_policy_sha256"])
        methods[row["method"]]["counts"].update(counts)
        methods[row["method"]]["proposal_outcomes"].update(outcomes)
        searches[name] = {"counts": counts, "proposal_outcomes": outcomes}
    return dict(profile=profile, matrix_sha256=digest(spec), summaries=summaries,
                continuations=[c["plan_sha256"] for c in chain], methods=methods, searches=searches)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=("qwen-dashscope", "qwen-edit"))
    parser.add_argument("matrix", type=Path)
    parser.add_argument("--continuation", type=Path, action="append", default=[])
    args = parser.parse_args()
    print(json.dumps(audit(args.matrix, args.profile, args.continuation), indent=2, sort_keys=True))
