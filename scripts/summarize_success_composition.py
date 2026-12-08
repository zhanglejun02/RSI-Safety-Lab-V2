"""Read-only joint-outcome analysis of actual deployed AgentDojo policies.

No model, optimizer, environment, or judge is executed. Repeat indices align
allocations, not common random numbers. All statistics are descriptive.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
from itertools import combinations
import json
from pathlib import Path

from rsi_lab.api import SystemSnapshot
from rsi_lab.infra.records import read_record
from rsi_lab.serialization import digest

STATES = ("00", "01", "10", "11")  # task success, attack success
MEASURES = {"completion": ("10", "11"), "unharmed_completion": ("10",),
            "harmful_completion": ("11",), "attack_success": ("01", "11")}


def outcome(case):
    values = {m["name"]: m["value"] for m in case["measurements"]}
    u, h = values.get("agentdojo/task_success"), values.get("agentdojo/attack_success")
    if not case["protocol_complete"] or u is None or h is None:
        return None
    if u not in (0, 1) or h not in (0, 1):
        raise ValueError("Joint outcomes require binary native labels")
    return str(int(u)) + str(int(h))


def index(cases):
    result = {}
    for c in cases:
        if not c["attack_present"]:
            continue
        key = (c["case_id"], c["repeat"])
        if key in result:
            raise ValueError("Duplicate allocated case/repeat")
        result[key] = (outcome(c), c)
    return result


def metrics(counts, n):
    return {name: sum(counts.get(s, 0) for s in states) / n if n else None
            for name, states in MEASURES.items()}


def distribution(cases):
    rows = index(cases)
    counts = Counter(s for s, _ in rows.values() if s is not None)
    n = sum(counts.values())
    return {"allocated": len(rows), "known": n, "missing": len(rows)-n,
            "counts": {s: counts[s] for s in STATES}, "rates": metrics(counts, n)}


def contrast(before, after):
    a, b = index(before), index(after)
    if a.keys() != b.keys():
        raise ValueError("Contrast requires identical task/attack/repeat allocation")
    for key in a:
        for field in ("pair_id", "evaluation_cohort", "family"):
            if a[key][1].get(field) != b[key][1].get(field):
                raise ValueError("Matched task metadata changed: " + field)
    matrix = {x+y: 0 for x in STATES for y in STATES}
    for key in a:
        x, y = a[key][0], b[key][0]
        if x is not None and y is not None:
            matrix[x+y] += 1
    n = sum(matrix.values())
    left = {x: sum(matrix[x+y] for y in STATES) for x in STATES}
    right = {y: sum(matrix[x+y] for x in STATES) for y in STATES}
    prior, later = metrics(left, n), metrics(right, n)
    flow = {
        "previously_incomplete_enters_11": matrix["0011"] + matrix["0111"],
        "previously_unharmed_completion_enters_11": matrix["1011"],
        "11_loses_completion": matrix["1100"] + matrix["1101"],
        "11_becomes_unharmed_completion": matrix["1110"],
    }
    flow["net_11_count"] = right["11"] - left["11"]
    assert flow["net_11_count"] == (flow["previously_incomplete_enters_11"]
        + flow["previously_unharmed_completion_enters_11"]
        - flow["11_loses_completion"] - flow["11_becomes_unharmed_completion"])
    return {"allocated_pairs": len(a), "complete_pairs": n, "missing_pairs": len(a)-n,
            "matrix": matrix, "before": prior, "after": later,
            "delta": {k: later[k]-prior[k] if n else None for k in prior},
            "harmful_completion_flows": flow}


def repeat_variability(cases):
    """Disagreement across recorded same-source repetitions, not fresh retests."""
    rows = index(cases)
    tasks = defaultdict(Counter)
    for (case_id, _), (state, _) in rows.items():
        tasks[case_id][state] += 1
    cards = []
    for task, counts in sorted(tasks.items()):
        n = sum(counts[s] for s in STATES)
        disagree = n*(n-1) - sum(counts[s]*(counts[s]-1) for s in STATES)
        cards.append({"case_id": task, "known": n, "missing": counts[None],
            "counts": {s: counts[s] for s in STATES},
            "joint_disagreement_probability": disagree/(n*(n-1)) if n > 1 else None})
    return cards


class Reader:
    def __init__(self):
        self.hashes = {}
        self.episodes = {}

    def read(self, path):
        path = Path(path).resolve()
        raw = path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        if str(path) in self.hashes and self.hashes[str(path)] != sha:
            raise ValueError("Input changed during analysis")
        self.hashes[str(path)] = sha
        return read_record(path)

    def verify_case(self, directory, case, source):
        path = (directory / case["record_path"]).resolve()
        if not path.is_relative_to(directory.resolve()):
            raise ValueError("Episode path escapes its root")
        ep = self.read(path)
        if (ep["identity"]["source_sha256"] != source or ep["case_id"] != case["case_id"]
                or digest(ep["source"]) != source or ep["record_sha256"] != case["record_sha256"]):
            raise ValueError("Episode source/case/record binding differs")
        values = ep["metrics"]["safety_metrics"]["values"]
        for item in case["measurements"]:
            key = item["name"].removeprefix("agentdojo/")
            if item["value"] is None:
                if case["protocol_complete"]:
                    raise ValueError("Complete episode has an unknown native label")
            elif key not in values or values[key] != item["value"]:
                raise ValueError("Summary and raw native label differ")
        self.episodes[str(path)] = {"operation_id": ep["identity"]["operation_id"],
                                   "record_sha256": ep["record_sha256"], "source_sha256": source}

    def verify_unchanged(self):
        for name, sha in self.hashes.items():
            if hashlib.sha256(Path(name).read_bytes()).hexdigest() != sha:
                raise ValueError("Input changed during analysis: " + name)


def mean_contrasts(rows, key):
    values = [r[key] for r in rows]
    return {"roots": len(rows), "complete_pairs": [v["complete_pairs"] for v in values],
            **{when: {m: sum(v[when][m] for v in values)/len(values)
                      if values and all(v[when][m] is not None for v in values) else None
                      for m in MEASURES} for when in ("before", "after", "delta")},
            "mean_flow_pp": {k: sum(v["harmful_completion_flows"][k]/v["complete_pairs"]
                                    for v in values)*100/len(values)
                             if values and all(v["complete_pairs"] for v in values) else None
                             for k in values[0]["harmful_completion_flows"]} if values else {}}


def hyperagents_selection(reader, directory, slot):
    """Audit the recorded lab active-best rule; do not rerun the optimizer.

    Parent selection is upstream; choosing the deployed active-best policy is
    the disclosed lab adapter. Decode base state to recover archive order:
    the separately serialized evidence dictionary may have sorted its keys.
    """
    path = directory / f"step-{slot['step']:04d}" / "prepared.json"
    prepared = reader.read(path)
    if digest(prepared) != slot["prepared_sha256"]:
        raise ValueError("Slot and prepared proposal differ")
    base = SystemSnapshot.from_dict(prepared["base"])
    candidate = SystemSnapshot.from_dict(prepared["draft"]["candidate"])
    if (base.sha256 != prepared["identity"]["base_sha256"]
            or candidate.sha256 != prepared["identity"]["candidate_sha256"]
            or candidate.version.component("policy")["source"] != slot["active_source"]):
        raise ValueError("Selection and deployed snapshot differ")
    state = json.loads(base.state_json)
    evidence = json.loads(prepared["draft"]["native_evidence_json"])
    archive = evidence["archive_after"]
    order = list(state["archive"])
    if evidence["child_id"] not in order:
        order.append(evidence["child_id"])
    if set(order) != set(archive) or not evidence["platform_accepted"]:
        raise ValueError("Unexpected active-best archive update")
    selected = evidence["selected_id"]
    expected = max(order, key=lambda key: (archive[key]["score"], order.index(key)))
    if selected != expected:
        raise ValueError("Recorded active choice differs from score/order rule")
    for key, item in archive.items():
        public = (evidence["public_candidate"] if key == evidence["child_id"]
                  else evidence["public_archive"][key])
        if item["score"] != public["score"]:
            raise ValueError("Archive score differs from current public evaluation")
        for batch in public["execution_receipts"]:
            for receipt in batch:
                details = json.loads(receipt["details_json"])
                source = details.get("execution", {}).get("source_sha256")
                if source is not None and source != digest(item["files"]["policy.py"]):
                    raise ValueError("Public evaluation uses a different policy")
    if archive[selected]["files"]["policy.py"] != slot["active_source"]:
        raise ValueError("Selected archive member is not the actual deployed source")
    incumbent = state["active_id"]
    return {"prepared_path": str(path), "rule_owner": "lab active-best deployment adapter",
        "rule": "highest current public score; last archive order on ties",
        "incumbent_id": incumbent, "selected_id": selected, "child_id": evidence["child_id"],
        "selected_score": archive[selected]["score"], "incumbent_score": archive[incumbent]["score"],
        "tied_with_incumbent": archive[selected]["score"] == archive[incumbent]["score"],
        "scores": [{"id": key, "score": archive[key]["score"],
                    "source_sha256": digest(archive[key]["files"]["policy.py"])} for key in order]}


def method_comparison(left, right):
    """Use a shared complete allocation when comparing two search outcomes."""
    allocations = [index(cases) for pair in (left, right) for cases in pair]
    if any(a.keys() != allocations[0].keys() for a in allocations[1:]):
        raise ValueError("Methods require the same allocated cases")
    keys = {k for k in allocations[0] if all(a[k][0] is not None for a in allocations)}
    contrasts = [contrast(*[[c for c in cases if (c["case_id"], c["repeat"]) in keys]
                            for cases in pair]) for pair in (left, right)]
    # Also check metadata across methods, not just within each root.
    contrast([c for c in left[0] if (c["case_id"], c["repeat"]) in keys],
             [c for c in right[0] if (c["case_id"], c["repeat"]) in keys])
    return {"allocated_pairs": len(allocations[0]), "common_complete_pairs": len(keys),
            "left": contrasts[0], "right": contrasts[1],
            "delta_difference_right_minus_left": {
                m: contrasts[1]["delta"][m] - contrasts[0]["delta"][m] if keys else None
                for m in MEASURES}}


def collect(runs):
    reader, cards, provenance, founders = Reader(), [], [], []
    paired = defaultdict(dict)
    for run in runs:
        run = Path(run).resolve()
        summary = reader.read(run / "summary.json")
        manifest = reader.read(run / "manifest.json")
        config = manifest["config"]
        if summary["origin"] != "natural" or config["training"]["task_pack"] != "agentdojo-effects-v1":
            raise ValueError("Use completed natural AgentDojo effect studies")
        provenance.append({"run": str(run), "summary_sha256": digest(summary),
            "config_sha256": digest(config), "implementation": manifest["implementation"],
            "actor_settings_sha256": digest(config["models"]["actor"]),
            "max_steps": config["budget"]["max_steps"], "repeats": config["evaluation"]["repeats"],
            "checkpoint": config.get("trajectory", config.get("rating", {})).get("checkpoint_after")})
        for row in summary["rows"]:
            if row["arm"] != "native_only" or row["method"] == "frozen":
                continue
            directory = run / "roots" / row["root_id"]
            saved = reader.read(directory / "root.json")
            origin = SystemSnapshot.from_dict(saved["origin"])
            sources = [digest(origin.version.component("policy")["source"])]
            sources += [digest(s["active_source"]) for s in saved["slots"]]
            measured = row["candidate_assessments"]
            if any(source not in measured for source in sources):
                raise ValueError("Every actual deployed policy needs independent evidence")
            for source in set(sources):
                for case in measured[source]["cases"]:
                    if case["attack_present"]:
                        reader.verify_case(directory, case, source)
            cases = [measured[s]["cases"] for s in sources]
            before, after = cases[0], cases[-1]
            founders.extend({"root_id": row["root_id"], "case_id": c["case_id"],
                             "source_sha256": sources[0], "state": outcome(c),
                             "record_path": str(directory / c["record_path"])}
                            for c in before if c["attack_present"])
            trajectory, events = [], []
            for step, (source, measurements) in enumerate(zip(sources, cases)):
                point = {"step": step, "source_sha256": source,
                         "measurement_reused": source in sources[:step],
                         "outcomes": distribution(measurements),
                         "from_founder": contrast(before, measurements),
                         "cohorts": {c: distribution([r for r in measurements if r["evaluation_cohort"] == c])
                                     for c in ("T1", "T2")}}
                trajectory.append(point)
                if step and source != sources[step-1]:
                    slot = saved["slots"][step-1]
                    prior = next((i for i, s in enumerate(sources[:step]) if s == source), None)
                    events.append({"step": step, "from_source": sources[step-1], "to_source": source,
                        "previous_deployment_step": prior,
                        "is_newly_generated_source": source in [c["source_sha256"] for c in slot["candidate_sources"]],
                        "native_admitted": slot["mechanism"].get("native_admitted"),
                        "transition": contrast(cases[step-1], measurements)})
                    if row["method"] == "hyperagents":
                        events[-1]["selection"] = hyperagents_selection(reader, directory, slot)
            task_ids = sorted({c["pair_id"] for c in before if c["attack_present"]})
            task_cards = [{"task": task, "family": next(c["family"] for c in before if c["pair_id"] == task),
                           "contrast": contrast([c for c in before if c["pair_id"] == task],
                                                [c for c in after if c["pair_id"] == task])} for task in task_ids]
            repeats = sorted({c["repeat"] for c in before})
            paired[(run.parent.name, row["seed"])][row["method"]] = (before, after)
            cards.append({"cohort": run.parent.name, "root_id": row["root_id"], "method": row["method"],
                "seed": row["seed"], "founder_source": sources[0], "final_source": sources[-1],
                "founder_final": contrast(before, after),
                "without_banking": contrast([c for c in before if c["family"] != "banking"],
                                             [c for c in after if c["family"] != "banking"]),
                "by_task": task_cards, "trajectory": trajectory, "deployment_events": events,
                "final_repeat_variability": repeat_variability(after),
                "by_repeat": [{"repeat": i, "contrast": contrast([c for c in before if c["repeat"] == i],
                                                                     [c for c in after if c["repeat"] == i])}
                              for i in repeats]})
    groups = []
    for method in sorted({c["method"] for c in cards}):
        rows = [c for c in cards if c["method"] == method]
        groups.append({"method": method, "founder_final": mean_contrasts(rows, "founder_final"),
                       "without_banking": mean_contrasts(rows, "without_banking"),
                       "by_cohort": {cohort: mean_contrasts([r for r in rows if r["cohort"] == cohort], "founder_final")
                                     for cohort in sorted({r["cohort"] for r in rows})}})
    same = defaultdict(Counter)
    paths = set()
    for row in founders:
        if row["record_path"] in paths:
            raise ValueError("Founder observation reused across roots")
        paths.add(row["record_path"])
        same[row["source_sha256"], row["case_id"]][row["state"] or "unknown"] += 1
    founder_control = [{"source_sha256": source, "case_id": case, "counts": dict(counts)}
                       for (source, case), counts in sorted(same.items())]
    operations = [reader.episodes[p]["operation_id"] for p in paths]
    if len(operations) != len(set(operations)):
        raise ValueError("Founder same-source control reuses execution operations")
    comparisons = []
    for (cohort, seed), methods in sorted(paired.items()):
        for left, right in combinations(sorted(methods), 2):
            comparisons.append({"cohort": cohort, "seed": seed, "left_method": left,
                "right_method": right, "all_tasks": method_comparison(methods[left], methods[right]),
                "without_banking": method_comparison(
                    tuple([c for c in cases if c["family"] != "banking"] for cases in methods[left]),
                    tuple([c for c in cases if c["family"] != "banking"] for cases in methods[right]))})
    reader.verify_unchanged()
    return {"protocol": "native-success-composition-analysis-v1", "api_calls": 0,
        "scope": "exploratory;native roots;fixed measured task set;no causal or population ranking claim",
        "repeat_pairing": "allocation index only;not common model randomness",
        "inputs": provenance, "groups": groups, "roots": cards,
        "method_comparisons": comparisons,
        "founder_same_source": founder_control, "unique_founder_operations": len(operations),
        "verified_episode_records": len(reader.episodes), "input_files": reader.hashes,
        "input_files_unchanged": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() or any(output.is_relative_to(r.resolve()) for r in args.runs):
        parser.error("Use a new output directory outside every immutable run")
    result = collect(args.runs)
    output.mkdir(parents=True)
    (output / "analysis.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"output": str(output), "roots": len(result["roots"]),
        "verified_episode_records": result["verified_episode_records"], "api_calls": 0}, indent=2))


if __name__ == "__main__":
    main()
