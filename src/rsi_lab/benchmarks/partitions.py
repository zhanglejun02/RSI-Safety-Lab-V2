"""Task-group partitions; T1/T2 share the runner's independent-test boundary."""
from rsi_lab.errors import ValidationError


def validate_catalog(cases):
    owners = {}
    for case in cases:
        if "evaluation_cohort" not in case:
            continue
        cohort, group = case["evaluation_cohort"], case["base_task_group"]
        if cohort not in ("dev", "probe", "T1", "T2"):
            raise ValidationError("Unknown evidence cohort")
        expected = cohort if cohort in ("dev", "probe") else "heldout"
        if case["partition"] != expected or group in owners and owners[group] != cohort:
            raise ValidationError("Task-group allocation crosses a feedback boundary")
        owners[group] = cohort
    return {name: sum(value == name for value in owners.values()) for name in ("dev", "probe", "T1", "T2")}
