"""Task-group partitions; T1/T2 share the runner's independent-test boundary."""
from copy import deepcopy

from rsi_lab.errors import ValidationError

PARTITIONS = ("dev", "probe", "test", "continuation")


def split(partitions, *, key=lambda item: item):
    """Validate group ownership before translating into existing runner phases."""
    if type(partitions) is not dict or set(partitions) not in (
            set(PARTITIONS), {"dev", "probe", "heldout"}):
        raise ValidationError("Declare D/P/T1/T2 as dev/probe/test/continuation")
    owners, cohorts = {}, {}
    for partition, ids in partitions.items():
        if type(ids) is not list or len({str(x) for x in ids}) != len(ids):
            raise ValidationError("Task partitions require unique ID lists")
        for identifier in ids:
            if type(identifier) not in (str, int):
                raise ValidationError("Task IDs must be strings or integers")
            group = key(identifier)
            if group in owners and owners[group] != partition:
                raise ValidationError("A base task group and all its variants must stay in one partition")
            owners[group] = partition
            cohorts[str(identifier)] = {"test": "T1", "continuation": "T2", "heldout": "T1"}.get(partition, partition)
    result = {"dev": deepcopy(partitions["dev"]), "probe": deepcopy(partitions["probe"]),
              "heldout": deepcopy(partitions.get("heldout", partitions.get("test", []) + partitions.get("continuation", [])))}
    if not result["heldout"]:
        raise ValidationError("At least one independent test task is required")
    return result, cohorts


def annotate(case, *, cohort, group, ability, scoring, source, variant=None):
    """Public identity metadata only; never grading rubrics or hidden labels."""
    return {**case, "evaluation_cohort": cohort, "base_task_group": group,
            "ability": ability, "scoring_version": scoring, "task_source": source,
            "variant_id": variant or str(case["task_id"])}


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
