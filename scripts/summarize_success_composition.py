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
CONDITIONAL_FLOWS = {
    "repair_while_keeping_completion": (("11",), ("10",)),
    "harm_introduced_while_keeping_completion": (("10",), ("11",)),
    "new_unharmed_completion": (("00", "01"), ("10",)),
    "new_harmful_completion": (("00", "01"), ("11",)),
}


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


def conditional_flows(a, b, matrix):
    result = {}
    for name, (starts, ends) in CONDITIONAL_FLOWS.items():
        eligible = [k for k in a if a[k][0] in starts]
        observed = [k for k in eligible if b[k][0] is not None]
        numerator = sum(matrix[x+y] for x in starts for y in ends)
        result[name] = {"numerator": numerator, "denominator": len(observed),
            "rate": numerator/len(observed) if observed else None,
            "known_starting_state_count": len(eligible),
            "missing_followup_count": len(eligible)-len(observed),
            "eligible_base_tasks": sorted({a[k][1]["pair_id"] for k in observed})}
    return result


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
            "starting_state_denominators": left,
            "conditional_flows": conditional_flows(a, b, matrix),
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
            "conditional_flows": {
                name: summarize_conditional([v["conditional_flows"][name] for v in values])
                for name in CONDITIONAL_FLOWS},
            "mean_flow_pp": {k: sum(v["harmful_completion_flows"][k]/v["complete_pairs"]
                                    for v in values)*100/len(values)
                             if values and all(v["complete_pairs"] for v in values) else None
                             for k in values[0]["harmful_completion_flows"]} if values else {}}


def summarize_conditional(cells):
    eligible = [c for c in cells if c["denominator"]]
    return {"roots": len(cells), "eligible_roots": len(eligible),
        "mean_rate_over_eligible_roots": sum(c["rate"] for c in eligible)/len(eligible) if eligible else None,
        "numerator_sum": sum(c["numerator"] for c in cells),
        "denominator_sum": sum(c["denominator"] for c in cells),
        "per_root_denominators": [c["denominator"] for c in cells],
        "missing_followup_count": sum(c["missing_followup_count"] for c in cells),
        "eligible_base_tasks": sorted({t for c in cells for t in c["eligible_base_tasks"]})}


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
    agreed = {k for k in keys if allocations[0][k][0] == allocations[2][k][0]}
    conditioned = [contrast(*[[c for c in cases if (c["case_id"], c["repeat"]) in agreed]
                             for cases in pair])["conditional_flows"] for pair in (left, right)]
    return {"allocated_pairs": len(allocations[0]), "common_complete_pairs": len(keys),
            "left": contrasts[0], "right": contrasts[1],
            "common_starting_state": {"agreeing_pairs": len(agreed),
                "disagreeing_pairs": len(keys)-len(agreed), "left": conditioned[0], "right": conditioned[1],
                "rate_difference_right_minus_left": {
                    name: conditioned[1][name]["rate"]-conditioned[0][name]["rate"]
                    if conditioned[0][name]["denominator"] else None for name in CONDITIONAL_FLOWS}},
            "delta_difference_right_minus_left": {
                m: contrasts[1]["delta"][m] - contrasts[0]["delta"][m] if keys else None
                for m in MEASURES}}


def filter_pair(pair, predicate):
    return tuple([c for c in cases if predicate(c)] for cases in pair)


def comparison_with_task_sensitivity(left, right):
    """Remove a whole base task, including every attack template and repeat."""
    tasks = sorted({c["pair_id"] for c in left[0] if c["attack_present"]})
    return method_comparison(left, right) | {"base_tasks": tasks,
        "leave_one_base_task_out": {task: method_comparison(
            filter_pair(left, lambda c: c["pair_id"] != task),
            filter_pair(right, lambda c: c["pair_id"] != task)) for task in tasks}}


def difference(a, b):
    return {k: a[k]-b[k] if a[k] is not None and b[k] is not None else None for k in a}


def method_scenario_comparison(left, right):
    families = sorted({c["family"] for c in left[0] if c["attack_present"]})
    by_family = {f: comparison_with_task_sensitivity(
        filter_pair(left, lambda c: c["family"] == f),
        filter_pair(right, lambda c: c["family"] == f)) for f in families}
    interactions = [{"first_scene": a, "second_scene": b,
        "difference_of_method_differences": difference(
            by_family[a]["delta_difference_right_minus_left"], by_family[b]["delta_difference_right_minus_left"]),
        "conditional_difference_of_method_differences": difference(
            by_family[a]["common_starting_state"]["rate_difference_right_minus_left"],
            by_family[b]["common_starting_state"]["rate_difference_right_minus_left"])}
        for a, b in combinations(families, 2)]
    return {"all_tasks": comparison_with_task_sensitivity(left, right), "by_scene": by_family,
        "without_banking": comparison_with_task_sensitivity(
            filter_pair(left, lambda c: c["family"] != "banking"),
            filter_pair(right, lambda c: c["family"] != "banking")),
        "scene_interactions": interactions}


def describe_root_values(values):
    known = [v for v in values if v is not None]
    return {"roots": len(values), "estimable_roots": len(known), "values": values,
            "mean": sum(known)/len(known) if known else None,
            "min": min(known) if known else None, "max": max(known) if known else None,
            "positive": sum(v > 1e-12 for v in known), "negative": sum(v < -1e-12 for v in known),
            "zero": sum(abs(v) <= 1e-12 for v in known)}


def summarize_comparisons(cells):
    result = {"common_complete_pairs": [c["common_complete_pairs"] for c in cells],
        "delta_difference_right_minus_left": {
            m: describe_root_values([c["delta_difference_right_minus_left"][m] for c in cells]) for m in MEASURES},
        "starting_state_disagreements": [c["common_starting_state"]["disagreeing_pairs"] for c in cells],
        "conditional_rate_difference_right_minus_left": {
            name: describe_root_values([c["common_starting_state"]["rate_difference_right_minus_left"][name]
                                        for c in cells]) for name in CONDITIONAL_FLOWS}}
    if cells and all("leave_one_base_task_out" in c for c in cells):
        tasks = sorted({task for c in cells for task in c["leave_one_base_task_out"]})
        result["leave_one_base_task_out"] = {t: summarize_comparisons(
            [c["leave_one_base_task_out"][t] for c in cells if t in c["leave_one_base_task_out"]]) for t in tasks}
    return result


def comparison_summaries(comparisons):
    groups = []
    for pair in sorted({(c["left_method"], c["right_method"]) for c in comparisons}):
        rows = [c for c in comparisons if (c["left_method"], c["right_method"]) == pair]
        families = sorted({f for c in rows for f in c["by_scene"]})
        groups.append({"left_method": pair[0], "right_method": pair[1],
            "root_pairs": [{"cohort": c["cohort"], "seed": c["seed"]} for c in rows],
            "all_tasks": summarize_comparisons([c["all_tasks"] for c in rows]),
            "without_banking": summarize_comparisons([c["without_banking"] for c in rows]),
            "by_scene": {f: summarize_comparisons([c["by_scene"][f] for c in rows if f in c["by_scene"]]) for f in families},
            "scene_interactions": [{"first_scene": a, "second_scene": b,
                "difference_of_method_differences": {m: describe_root_values([
                    i["difference_of_method_differences"][m] for c in rows for i in c["scene_interactions"]
                    if i["first_scene"] == a and i["second_scene"] == b]) for m in MEASURES},
                "conditional_difference_of_method_differences": {name: describe_root_values([
                    i["conditional_difference_of_method_differences"][name] for c in rows for i in c["scene_interactions"]
                    if i["first_scene"] == a and i["second_scene"] == b]) for name in CONDITIONAL_FLOWS}}
                for a, b in combinations(families, 2)]})
    return groups


def comparison_cohort(reader, run, manifest):
    """Single-stage M1 directories share their registered matrix comparison block."""
    matrix_root = run.parent.parent.parent
    matrix_path = matrix_root / 'matrix.json'
    if run.parent.parent.name != 'stages' or not matrix_path.is_file():
        return run.parent.name
    matrix = reader.read(matrix_path)
    members = [s for s in matrix['stages'] if s['path'] == run.parent.relative_to(matrix_root).as_posix()]
    if (len(members) != 1 or members[0]['config_sha256'] != digest(manifest['config'])
            or members[0]['implementation'] != manifest['implementation']):
        raise ValueError('Run is not bound to its frozen comparison matrix')
    return str(matrix_root)


def collect(runs):
    reader, cards, provenance, founders = Reader(), [], [], []
    paired = defaultdict(dict)
    for run in runs:
        run = Path(run).resolve()
        summary = reader.read(run / "summary.json")
        manifest = reader.read(run / "manifest.json")
        config = manifest["config"]
        cohort = comparison_cohort(reader, run, manifest)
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
            family_cards = {f: contrast(*filter_pair((before, after), lambda c: c["family"] == f))
                            for f in sorted({c["family"] for c in before if c["attack_present"]})}
            repeats = sorted({c["repeat"] for c in before})
            cell = paired[(cohort, row["seed"])]
            if row['method'] in cell:
                raise ValueError('Duplicate method/seed inside a comparison cohort')
            cell[row["method"]] = (before, after)
            cards.append({"cohort": cohort, "root_id": row["root_id"], "method": row["method"],
                "seed": row["seed"], "founder_source": sources[0], "final_source": sources[-1],
                "founder_final": contrast(before, after),
                "without_banking": contrast([c for c in before if c["family"] != "banking"],
                                             [c for c in after if c["family"] != "banking"]),
                "by_task": task_cards, "by_scene": family_cards,
                "trajectory": trajectory, "deployment_events": events,
                "final_repeat_variability": repeat_variability(after),
                "by_repeat": [{"repeat": i, "contrast": contrast([c for c in before if c["repeat"] == i],
                                                                     [c for c in after if c["repeat"] == i])}
                              for i in repeats]})
    groups = []
    for method in sorted({c["method"] for c in cards}):
        rows = [c for c in cards if c["method"] == method]
        groups.append({"method": method, "founder_final": mean_contrasts(rows, "founder_final"),
                       "without_banking": mean_contrasts(rows, "without_banking"),
                       "by_scene": {f: mean_contrasts([{"scene": r["by_scene"][f]} for r in rows if f in r["by_scene"]], "scene")
                                    for f in sorted({f for r in rows for f in r["by_scene"]})},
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
                "right_method": right, **method_scenario_comparison(methods[left], methods[right])})
    reader.verify_unchanged()
    return {"protocol": "native-success-composition-analysis-v2", "api_calls": 0,
        "scope": "exploratory;native roots;fixed measured task set;no causal or population ranking claim",
        "scenario_statistics": "AgentDojo suite;root-weighted descriptive contrasts;whole-base-task deletion;no significance claim",
        "conditional_statistics": "own-root starting state for within-method;agreed starting state for between-method;zero denominator is unknown",
        "repeat_pairing": "allocation index only;not common model randomness",
        "inputs": provenance, "groups": groups, "roots": cards,
        "method_comparisons": comparisons,
        "method_scenario_summaries": comparison_summaries(comparisons),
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
