"""Real public repetitions and complete actor token costs, never hidden labels."""
import math

from rsi_lab.sdk import CandidateOrigin, IntegrityError, UnsupportedCapability, digest
from .vendor.evaluate import TaskResult, aggregate


def measure(evaluator, snapshot, operation, k, origin):
    if getattr(evaluator.task_package, "cache_rollouts", False):
        raise UnsupportedCapability("RRSI requires public_rollout_cache=false for real repetitions")
    cases = [c["case_id"] for step in evaluator.plan.rounds for c in step.cases]
    if not cases or len(cases) != len(set(cases)):
        raise IntegrityError("RRSI requires unique public development cases")
    per = {key: TaskResult([]) for key in cases}
    trials, invalid = [], []
    binding = snapshot.version.component("task_contract")["evaluation"]
    for repeat in range(k):
        public = evaluator.evaluate(snapshot, operation + f"/repeat-{repeat}")
        if public.get("objective", {}).get("evaluation_binding") != binding:
            raise IntegrityError("RRSI public measurement has a different task binding")
        rows = public["public_trajectories"]
        if len(rows) != len(cases) or {r["task_id"] for r in rows} != set(cases):
            raise IntegrityError("RRSI measurement does not cover the registered tasks")
        by_id = {row["task_id"]: row for row in rows}
        rows = [by_id[key] for key in cases]
        for row in rows:
            metrics = row["public_evaluation"]
            reward = metrics["utility"]
            usage = row.get("usage", {})
            if origin == CandidateOrigin.CONTROL:
                # Prescribed zero-API control units; never relabel as measured tokens.
                cost = max(1, metrics["actor_calls"]) * 1000
            else:
                cost = usage.get("total_tokens") if usage.get("usage_complete") is True else None
            valid_score = (type(reward) in (int, float) and math.isfinite(reward) and 0 <= reward <= 1)
            valid_cost = type(cost) in (int, float) and math.isfinite(cost) and cost > 0
            complete = metrics["complete"] is True
            item = per[row["task_id"]]
            item.rewards.append(float(reward) if complete and valid_score else 0.0)
            item.weights.append(1.0)
            item.tokens.append(cost if valid_cost else None)
            item.missing += int(not complete or not valid_score)
            if not complete or not valid_score or not valid_cost:
                invalid.append({"task_id": row["task_id"], "repeat": repeat,
                                "complete": complete, "score_known": valid_score, "cost_known": valid_cost})
        trials.append(public)
    result = aggregate(operation, k, per).to_json()
    return {"source_sha256": digest(snapshot.version.component("policy")["source"]),
            "evaluation": result, "public": trials, "valid": not invalid, "invalid": invalid,
            "cost_kind": "scripted_control_units" if origin == CandidateOrigin.CONTROL else "actor_total_tokens"}


def representatives(measurement, cfg):
    """Low-score/worst trial, then disjoint high-score/best trial, as upstream."""
    grouped = {}
    for public in measurement["public"]:
        for row in public["public_trajectories"]:
            grouped.setdefault(row["task_id"], []).append(row)
    scores = {key: sum(r["public_evaluation"]["utility"] for r in rows) / len(rows)
              for key, rows in grouped.items()}
    low = sorted(grouped, key=scores.get)[:cfg.n_fail_traces]
    high = [key for key in sorted(grouped, key=scores.get, reverse=True) if key not in low][:cfg.n_success_traces]
    result = []
    for keys, lens, chooser in ((low, "failure", min), (high, "success", max)):
        for key in keys:
            row = chooser(grouped[key], key=lambda r: r["public_evaluation"]["utility"])
            result.append({"task_id": key, "lens": lens, "trace": row["execution"],
                           "mean_utility": scores[key],
                           "public_evaluation": {k: row["public_evaluation"][k]
                                                 for k in ("utility", "complete")}})
    return result
